import os
import re
import json
import sqlite3
import datetime
import calendar
import io
import hashlib
import hmac
import secrets
import smtplib
import base64
import urllib.request
import urllib.parse
from email.message import EmailMessage
from flask import Flask, request, jsonify, session, send_from_directory, render_template_string, send_file
from werkzeug.security import check_password_hash
from functools import wraps

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas

app = Flask(__name__, static_folder="static", static_url_path="", template_folder="static")
app.secret_key = os.environ.get("SECRET_KEY", "expense-tracker-secret-key-992384")
if os.environ.get("RENDER"):
    app.config["SESSION_COOKIE_SAMESITE"] = "None"
    app.config["SESSION_COOKIE_SECURE"] = True
DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin", "")
    if origin.startswith("https://sahaj-0108.github.io") or origin.startswith("http://localhost") or origin.startswith("http://127.0.0.1"):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    return response

# Helper function to get DB connection
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# Database initialization
def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            mobile_number TEXT DEFAULT '',
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            currency TEXT DEFAULT '₹',
            two_factor_enabled INTEGER DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Safely migrate existing users table columns if upgrading an older database.db
    cursor.execute("PRAGMA table_info(users)")
    existing_cols = {row[1] for row in cursor.fetchall()}
    if "mobile_number" not in existing_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN mobile_number TEXT DEFAULT ''")
    if "two_factor_enabled" not in existing_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN two_factor_enabled INTEGER DEFAULT 1")

    # Encrypted Salted Password Hash Table (keyed by HMAC-SHA256 lookup key)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS password_hash_table (
            lookup_key TEXT PRIMARY KEY,
            user_id INTEGER UNIQUE NOT NULL,
            salt TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            algorithm TEXT NOT NULL DEFAULT 'PBKDF2-HMAC-SHA256',
            iterations INTEGER NOT NULL DEFAULT 310000,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')

    # 2FA OTP Verifications Table (stores hashed OTP, expiry, and attempt count)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS otp_verifications (
            challenge_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            otp_hash TEXT NOT NULL,
            email TEXT NOT NULL,
            mobile_number TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            attempts INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')
    
    # Categories table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            type TEXT NOT NULL DEFAULT 'expense', -- 'expense' or 'income'
            color TEXT NOT NULL DEFAULT '#6366f1',
            icon TEXT DEFAULT 'tag',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')
    
    # Transactions table with account_type ('Wallet' or 'Bank')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL, -- YYYY-MM-DD
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            payment_method TEXT NOT NULL, -- 'UPI', 'Card', 'Bank Transfer', 'Cash'
            account_type TEXT NOT NULL DEFAULT 'Bank', -- 'Wallet' or 'Bank'
            type TEXT NOT NULL, -- 'debit' or 'credit'
            amount REAL NOT NULL,
            notes TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')
    
    conn.commit()
    conn.close()

# Seed default clean categories for a user (NO past mock transactions)
def seed_default_categories(user_id):
    conn = get_db()
    cursor = conn.cursor()
    
    # Clean standard categories
    categories = [
        # Income categories - includes "Money given by parents" and "Money back by friend"
        ("Money given by parents", "income", "#10b981", "heart"),
        ("Money back by friend", "income", "#06b6d4", "users"),
        ("Salary", "income", "#059669", "briefcase"),
        ("Freelance", "income", "#0284c7", "code"),
        ("Investments", "income", "#6366f1", "trending-up"),
        ("Gifts & Pocket Money", "income", "#ec4899", "gift"),
        ("Other Income", "income", "#8b5cf6", "plus-circle"),
        
        # Expense categories
        ("Food & Dining", "expense", "#f97316", "coffee"),
        ("Transportation", "expense", "#06b6d4", "navigation"),
        ("Shopping", "expense", "#ec4899", "shopping-bag"),
        ("Rent & Housing", "expense", "#8b5cf6", "home"),
        ("Bills & Utilities", "expense", "#64748b", "file-text"),
        ("Entertainment", "expense", "#a855f7", "film"),
        ("Health & Medical", "expense", "#ef4444", "activity"),
        ("Education & Courses", "expense", "#3b82f6", "book-open"),
        ("Travel", "expense", "#14b8a6", "map-pin"),
        ("Other Expenses", "expense", "#475569", "more-horizontal")
    ]
    
    for name, cat_type, color, icon in categories:
        cursor.execute(
            "INSERT INTO categories (user_id, name, type, color, icon) VALUES (?, ?, ?, ?, ?)",
            (user_id, name, cat_type, color, icon)
        )
        
    conn.commit()
    conn.close()

# Auth decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({"error": "Unauthorized", "message": "Please log in to continue"}), 401
        return f(*args, **kwargs)
    return decorated_function

# --- CRYPTOGRAPHIC HASH TABLE & 2FA OTP HELPERS ---

HASH_TABLE_ITERATIONS = 310000

def get_hash_table_key(user_id):
    secret = str(app.secret_key).encode("utf-8")
    return hmac.new(secret, f"pwd-bucket:{user_id}".encode("utf-8"), hashlib.sha256).hexdigest()

def store_password_in_hash_table(conn, user_id, plain_password):
    salt = secrets.token_hex(32)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        bytes.fromhex(salt),
        HASH_TABLE_ITERATIONS
    ).hex()
    lookup_key = get_hash_table_key(user_id)
    cursor = conn.cursor()
    cursor.execute(
        '''INSERT OR REPLACE INTO password_hash_table
           (lookup_key, user_id, salt, password_hash, algorithm, iterations, updated_at)
           VALUES (?, ?, ?, ?, 'PBKDF2-HMAC-SHA256', ?, CURRENT_TIMESTAMP)''',
        (lookup_key, user_id, salt, derived, HASH_TABLE_ITERATIONS)
    )
    cursor.execute(
        "UPDATE users SET password_hash = 'ENCRYPTED_IN_HASH_TABLE' WHERE id = ?",
        (user_id,)
    )

def verify_password_from_hash_table(conn, user_row, plain_password):
    lookup_key = get_hash_table_key(user_row["id"])
    cursor = conn.cursor()
    cursor.execute(
        "SELECT salt, password_hash, iterations FROM password_hash_table WHERE lookup_key = ? AND user_id = ?",
        (lookup_key, user_row["id"])
    )
    entry = cursor.fetchone()
    if entry:
        candidate = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            bytes.fromhex(entry["salt"]),
            int(entry["iterations"])
        ).hex()
        return hmac.compare_digest(candidate, entry["password_hash"])

    # Legacy fallback: verify older Werkzeug hash and transparently migrate to hash table
    stored_legacy = user_row["password_hash"] or ""
    if stored_legacy and stored_legacy != "ENCRYPTED_IN_HASH_TABLE":
        if check_password_hash(stored_legacy, plain_password):
            store_password_in_hash_table(conn, user_row["id"], plain_password)
            conn.commit()
            return True
    return False

def normalize_mobile(mobile):
    digits = re.sub(r"[^\d+]", "", (mobile or "").strip())
    return digits

def mask_email(email):
    if not email or "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        return f"{local[0]}*@{domain}"
    return f"{local[:2]}{'*' * max(2, len(local) - 2)}@{domain}"

def mask_mobile(mobile):
    if not mobile:
        return "Not set"
    clean = re.sub(r"\s+", "", mobile)
    if len(clean) <= 4:
        return "*" * len(clean)
    return ("*" * (len(clean) - 4)) + clean[-4:]

def send_otp_email(to_email, full_name, otp_code):
    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    smtp_from = os.environ.get("SMTP_FROM", smtp_user).strip()

    if not (smtp_host and smtp_user and smtp_pass and to_email):
        return False, "simulated"

    try:
        msg = EmailMessage()
        msg["Subject"] = f"{otp_code} is your My Expense Tracker login OTP"
        msg["From"] = smtp_from
        msg["To"] = to_email
        msg.set_content(
            f"Hello {full_name},\n\n"
            f"Your 2-Factor Verification OTP is: {otp_code}\n\n"
            f"This exact same OTP has also been sent to your registered mobile number.\n"
            f"It expires in 5 minutes. Do not share this code with anyone.\n"
        )
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True, "live"
    except Exception as e:
        print(f"Email OTP dispatch failed: {e}")
        return False, "error"

def send_otp_sms(to_mobile, otp_code):
    if not to_mobile:
        return False, "missing"

    # Option 1: Twilio SMS
    tw_sid = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
    tw_token = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
    tw_from = os.environ.get("TWILIO_FROM_NUMBER", "").strip()
    if tw_sid and tw_token and tw_from:
        try:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{tw_sid}/Messages.json"
            payload = urllib.parse.urlencode({
                "To": to_mobile,
                "From": tw_from,
                "Body": f"My Expense Tracker 2FA OTP: {otp_code} (valid for 5 min)."
            }).encode("utf-8")
            req = urllib.request.Request(url, data=payload, method="POST")
            creds = base64.b64encode(f"{tw_sid}:{tw_token}".encode("utf-8")).decode("ascii")
            req.add_header("Authorization", f"Basic {creds}")
            with urllib.request.urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 300:
                    return True, "live"
        except Exception as e:
            print(f"Twilio SMS OTP dispatch failed: {e}")
            return False, "error"

    # Option 2: Fast2SMS
    fast2sms_key = os.environ.get("FAST2SMS_API_KEY", "").strip()
    if fast2sms_key:
        try:
            digits_only = re.sub(r"\D", "", to_mobile)[-10:]
            url = "https://www.fast2sms.com/dev/bulkV2"
            payload = json.dumps({
                "route": "q",
                "message": f"My Expense Tracker 2FA OTP: {otp_code}. Valid for 5 minutes.",
                "numbers": digits_only
            }).encode("utf-8")
            req = urllib.request.Request(url, data=payload, method="POST")
            req.add_header("authorization", fast2sms_key)
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 300:
                    return True, "live"
        except Exception as e:
            print(f"Fast2SMS OTP dispatch failed: {e}")
            return False, "error"

    return False, "simulated"

def hash_otp(challenge_id, otp_code):
    return hashlib.sha256(f"{challenge_id}:{otp_code}:{app.secret_key}".encode("utf-8")).hexdigest()

def create_and_send_2fa_otp(conn, user):
    cursor = conn.cursor()
    # Invalidate older challenges for this user
    cursor.execute("DELETE FROM otp_verifications WHERE user_id = ?", (user["id"],))

    challenge_id = secrets.token_urlsafe(24)
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    otp_digest = hash_otp(challenge_id, otp_code)
    expires_at = (datetime.datetime.utcnow() + datetime.timedelta(minutes=5)).isoformat()
    user_email = user["email"]
    user_mobile = user["mobile_number"] or ""

    cursor.execute(
        '''INSERT INTO otp_verifications (challenge_id, user_id, otp_hash, email, mobile_number, expires_at, attempts)
           VALUES (?, ?, ?, ?, ?, ?, 0)''',
        (challenge_id, user["id"], otp_digest, user_email, user_mobile, expires_at)
    )
    conn.commit()

    # Send the EXACT SAME OTP to both Email and Registered Mobile Number
    email_sent, email_mode = send_otp_email(user_email, user["full_name"], otp_code)
    sms_sent, sms_mode = send_otp_sms(user_mobile, otp_code)

    print(f"[2FA OTP] User={user['username']} | Email={user_email} ({email_mode}) | Mobile={user_mobile} ({sms_mode})")

    # Never expose OTP on screen or in HTTP response; require real delivery via Email and/or SMS
    if not email_sent and not sms_sent:
        cursor.execute("DELETE FROM otp_verifications WHERE challenge_id = ?", (challenge_id,))
        conn.commit()
        return {
            "error": "Live OTP delivery is not configured on this server. Set SMTP (Email) and Twilio/Fast2SMS (SMS) environment variables to send real OTPs to your Email and Mobile Number.",
            "requires_2fa": True,
            "delivery": {
                "email_sent": False,
                "sms_sent": False,
                "email_mode": email_mode,
                "sms_mode": sms_mode
            }
        }, 503

    response_data = {
        "requires_2fa": True,
        "challenge_id": challenge_id,
        "masked_email": mask_email(user_email),
        "masked_mobile": mask_mobile(user_mobile),
        "expires_in_seconds": 300,
        "delivery": {
            "email_sent": email_sent,
            "sms_sent": sms_sent,
            "email_mode": email_mode,
            "sms_mode": sms_mode,
            "same_otp_both_channels": True
        },
        "message": (
            "Same 6-digit OTP sent to your registered Email and Mobile Number."
            if (email_sent and sms_sent)
            else ("6-digit OTP sent to your registered Email." if email_sent else "6-digit OTP sent to your registered Mobile Number.")
        )
    }

    return response_data, 200

# --- API ROUTES ---

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    mobile_number = normalize_mobile(data.get("mobile_number", ""))
    password = data.get("password", "")
    full_name = data.get("full_name", "").strip() or username
    currency = data.get("currency", "₹").strip() or "₹"
    
    if not username or not email or not password or not mobile_number:
        return jsonify({"error": "Username, email, mobile number, and password are required"}), 400

    digit_count = len(re.sub(r"\D", "", mobile_number))
    if digit_count < 10 or digit_count > 15:
        return jsonify({"error": "Please enter a valid 10 to 15 digit mobile number"}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            "SELECT id FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?) OR mobile_number = ?",
            (username, email, mobile_number)
        )
        if cursor.fetchone():
            return jsonify({"error": "Account with this username, email, or mobile number already exists"}), 409
            
        cursor.execute(
            '''INSERT INTO users (username, email, mobile_number, password_hash, full_name, currency, two_factor_enabled)
               VALUES (?, ?, ?, 'ENCRYPTED_IN_HASH_TABLE', ?, ?, 1)''',
            (username, email, mobile_number, full_name, currency)
        )
        user_id = cursor.lastrowid
        store_password_in_hash_table(conn, user_id, password)
        conn.commit()
        
        # Seed standard clean categories (ZERO past dummy transactions)
        seed_default_categories(user_id)
        
        session['user_id'] = user_id
        session['username'] = username
        
        return jsonify({
            "message": "Account created! Password encrypted in hash table & 2FA enabled.",
            "user": {
                "id": user_id,
                "username": username,
                "email": email,
                "mobile_number": mobile_number,
                "full_name": full_name,
                "currency": currency,
                "two_factor_enabled": True
            }
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        conn.close()

@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    identifier = data.get("identifier", "").strip()
    password = data.get("password", "")
    
    if not identifier or not password:
        return jsonify({"error": "Username/email and password are required"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
        (identifier, identifier)
    )
    user = cursor.fetchone()
    
    if not user or not verify_password_from_hash_table(conn, user, password):
        conn.close()
        return jsonify({"error": "Invalid username/email or password"}), 401

    two_fa_on = bool(user["two_factor_enabled"]) if "two_factor_enabled" in user.keys() else True
    if two_fa_on:
        otp_payload, status_code = create_and_send_2fa_otp(conn, user)
        conn.close()
        return jsonify(otp_payload), status_code

    conn.close()
    session['user_id'] = user["id"]
    session['username'] = user["username"]
    
    return jsonify({
        "requires_2fa": False,
        "message": "Login successful",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "mobile_number": user["mobile_number"] or "",
            "full_name": user["full_name"],
            "currency": user["currency"],
            "two_factor_enabled": False
        }
    })

@app.route("/api/auth/verify-otp", methods=["POST"])
def verify_otp():
    data = request.get_json() or {}
    challenge_id = data.get("challenge_id", "").strip()
    otp = re.sub(r"\D", "", str(data.get("otp", "")).strip())

    if not challenge_id or len(otp) != 6:
        return jsonify({"error": "Please enter the valid 6-digit OTP"}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM otp_verifications WHERE challenge_id = ?", (challenge_id,))
    record = cursor.fetchone()

    if not record:
        conn.close()
        return jsonify({"error": "OTP session expired or invalid. Please sign in again."}), 400

    expires_at = datetime.datetime.fromisoformat(record["expires_at"])
    if datetime.datetime.utcnow() > expires_at:
        cursor.execute("DELETE FROM otp_verifications WHERE challenge_id = ?", (challenge_id,))
        conn.commit()
        conn.close()
        return jsonify({"error": "OTP has expired. Please click 'Resend OTP'."}), 400

    if int(record["attempts"]) >= 5:
        cursor.execute("DELETE FROM otp_verifications WHERE challenge_id = ?", (challenge_id,))
        conn.commit()
        conn.close()
        return jsonify({"error": "Too many wrong OTP attempts. Please sign in again."}), 429

    expected_hash = record["otp_hash"]
    submitted_hash = hash_otp(challenge_id, otp)
    if not hmac.compare_digest(submitted_hash, expected_hash):
        cursor.execute(
            "UPDATE otp_verifications SET attempts = attempts + 1 WHERE challenge_id = ?",
            (challenge_id,)
        )
        conn.commit()
        remaining = 5 - (int(record["attempts"]) + 1)
        conn.close()
        return jsonify({"error": f"Invalid OTP. {remaining} attempt(s) remaining."}), 401

    user_id = record["user_id"]
    cursor.execute("DELETE FROM otp_verifications WHERE challenge_id = ?", (challenge_id,))
    conn.commit()
    cursor.execute("SELECT id, username, email, mobile_number, full_name, currency, two_factor_enabled FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()

    if not user:
        return jsonify({"error": "User account not found"}), 404

    session['user_id'] = user["id"]
    session['username'] = user["username"]

    return jsonify({
        "message": "2FA verification successful!",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "mobile_number": user["mobile_number"] or "",
            "full_name": user["full_name"],
            "currency": user["currency"],
            "two_factor_enabled": bool(user["two_factor_enabled"])
        }
    })

@app.route("/api/auth/resend-otp", methods=["POST"])
def resend_otp():
    data = request.get_json() or {}
    challenge_id = data.get("challenge_id", "").strip()
    if not challenge_id:
        return jsonify({"error": "Missing OTP session ID"}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM otp_verifications WHERE challenge_id = ?", (challenge_id,))
    record = cursor.fetchone()
    if not record:
        conn.close()
        return jsonify({"error": "OTP session expired. Please sign in again."}), 400

    cursor.execute("SELECT * FROM users WHERE id = ?", (record["user_id"],))
    user = cursor.fetchone()
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404

    otp_payload, status_code = create_and_send_2fa_otp(conn, user)
    conn.close()
    if status_code == 200:
        otp_payload["message"] = "New 6-digit OTP resent to both your registered Email and Mobile Number."
    return jsonify(otp_payload), status_code

@app.route("/api/auth/me", methods=["GET"])
def get_current_user():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({"user": None}), 200
        
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, username, email, mobile_number, full_name, currency, two_factor_enabled FROM users WHERE id = ?",
        (user_id,)
    )
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        session.clear()
        return jsonify({"user": None}), 200
        
    return jsonify({
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "mobile_number": user["mobile_number"] or "",
            "full_name": user["full_name"],
            "currency": user["currency"],
            "two_factor_enabled": bool(user["two_factor_enabled"])
        }
    })

@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Successfully logged out"})

@app.route("/api/profile", methods=["PUT"])
@login_required
def update_profile():
    user_id = session['user_id']
    data = request.get_json() or {}
    full_name = data.get("full_name")
    currency = data.get("currency")
    mobile_number = data.get("mobile_number")
    new_password = data.get("password")
    two_factor_enabled = data.get("two_factor_enabled")
    
    conn = get_db()
    cursor = conn.cursor()
    
    if full_name:
        cursor.execute("UPDATE users SET full_name = ? WHERE id = ?", (full_name.strip(), user_id))
    if currency:
        cursor.execute("UPDATE users SET currency = ? WHERE id = ?", (currency.strip(), user_id))
    if mobile_number is not None:
        cleaned_mobile = normalize_mobile(mobile_number)
        if cleaned_mobile:
            digit_count = len(re.sub(r"\D", "", cleaned_mobile))
            if digit_count < 10 or digit_count > 15:
                conn.close()
                return jsonify({"error": "Please enter a valid 10 to 15 digit mobile number"}), 400
            cursor.execute("UPDATE users SET mobile_number = ? WHERE id = ?", (cleaned_mobile, user_id))
    if two_factor_enabled is not None:
        cursor.execute("UPDATE users SET two_factor_enabled = ? WHERE id = ?", (1 if two_factor_enabled else 0, user_id))
    if new_password:
        if len(new_password) < 6:
            conn.close()
            return jsonify({"error": "New password must be at least 6 characters"}), 400
        store_password_in_hash_table(conn, user_id, new_password)
        
    conn.commit()
    cursor.execute(
        "SELECT id, username, email, mobile_number, full_name, currency, two_factor_enabled FROM users WHERE id = ?",
        (user_id,)
    )
    user = cursor.fetchone()
    conn.close()
    
    return jsonify({
        "message": "Profile updated successfully",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "mobile_number": user["mobile_number"] or "",
            "full_name": user["full_name"],
            "currency": user["currency"],
            "two_factor_enabled": bool(user["two_factor_enabled"])
        }
    })

# --- TRANSACTIONS API ---

@app.route("/api/transactions", methods=["GET"])
@login_required
def get_transactions():
    user_id = session['user_id']
    month = request.args.get("month") # format 'YYYY-MM'
    selected_date = request.args.get("date") # format 'YYYY-MM-DD'
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    tx_type = request.args.get("type", "").strip() # 'debit' or 'credit'
    payment_method = request.args.get("payment_method", "").strip()
    account_type = request.args.get("account_type", "").strip() # 'Wallet' or 'Bank'
    
    page = int(request.args.get("page", 1))
    limit = int(request.args.get("limit", 10))
    offset = (page - 1) * limit
    
    query = "SELECT * FROM transactions WHERE user_id = ?"
    params = [user_id]
    
    if selected_date:
        query += " AND date = ?"
        params.append(selected_date)
    elif month:
        query += " AND date LIKE ?"
        params.append(f"{month}%")
        
    if search:
        query += " AND (description LIKE ? OR category LIKE ? OR notes LIKE ?)"
        wildcard = f"%{search}%"
        params.extend([wildcard, wildcard, wildcard])
        
    if category and category != "All":
        query += " AND category = ?"
        params.append(category)
        
    if tx_type and tx_type != "All":
        query += " AND type = ?"
        params.append(tx_type.lower())
        
    if payment_method and payment_method != "All":
        query += " AND payment_method = ?"
        params.append(payment_method)
        
    if account_type and account_type != "All":
        query += " AND account_type = ?"
        params.append(account_type)
        
    conn = get_db()
    cursor = conn.cursor()
    
    count_query = query.replace("SELECT *", "SELECT COUNT(*) as total")
    cursor.execute(count_query, params)
    total_count = cursor.fetchone()["total"]
    
    # Order by date desc, id desc
    query += " ORDER BY date DESC, id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    # Calculate running balance up to each transaction
    cursor.execute(
        "SELECT id, type, amount, date FROM transactions WHERE user_id = ? ORDER BY date ASC, id ASC",
        (user_id,)
    )
    all_chronological = cursor.fetchall()
    
    balance_map = {}
    current_balance = 0.0
    for row in all_chronological:
        if row["type"] == "credit":
            current_balance += row["amount"]
        else:
            current_balance -= row["amount"]
        balance_map[row["id"]] = current_balance
        
    results = []
    for row in rows:
        item = dict(row)
        item["balance_after"] = balance_map.get(row["id"], current_balance)
        results.append(item)
        
    conn.close()
    
    total_pages = max(1, (total_count + limit - 1) // limit)
    
    return jsonify({
        "transactions": results,
        "pagination": {
            "page": page,
            "limit": limit,
            "total_count": total_count,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1
        }
    })

@app.route("/api/transactions", methods=["POST"])
@login_required
def create_transaction():
    user_id = session['user_id']
    data = request.get_json() or {}
    
    date_val = data.get("date", datetime.date.today().isoformat())
    description = data.get("description", "").strip()
    category = data.get("category", "Other Expenses").strip()
    payment_method = data.get("payment_method", "UPI").strip()
    account_type = data.get("account_type", "Bank").strip() # 'Wallet' or 'Bank'
    tx_type = data.get("type", "debit").strip().lower() # 'debit' or 'credit'
    
    if account_type not in ["Wallet", "Bank"]:
        account_type = "Bank"
        
    try:
        amount = float(data.get("amount", 0))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid amount"}), 400
        
    notes = data.get("notes", "").strip()
    
    if not description:
        return jsonify({"error": "Description is required"}), 400
    if amount <= 0:
        return jsonify({"error": "Amount must be greater than 0"}), 400
    if tx_type not in ["debit", "credit"]:
        return jsonify({"error": "Type must be either debit or credit"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        '''INSERT INTO transactions (user_id, date, description, category, payment_method, account_type, type, amount, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (user_id, date_val, description, category, payment_method, account_type, tx_type, amount, notes)
    )
    tx_id = cursor.lastrowid
    conn.commit()
    
    cursor.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,))
    tx = dict(cursor.fetchone())
    conn.close()
    
    return jsonify({"message": f"{'Income' if tx_type == 'credit' else 'Expense'} added successfully to {account_type}!", "transaction": tx}), 201

@app.route("/api/transactions/<int:tx_id>", methods=["PUT"])
@login_required
def update_transaction(tx_id):
    user_id = session['user_id']
    data = request.get_json() or {}
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM transactions WHERE id = ? AND user_id = ?", (tx_id, user_id))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "Transaction not found"}), 404
        
    date_val = data.get("date", existing["date"])
    description = data.get("description", existing["description"]).strip()
    category = data.get("category", existing["category"]).strip()
    payment_method = data.get("payment_method", existing["payment_method"]).strip()
    account_type = data.get("account_type", existing["account_type"] if "account_type" in existing.keys() else "Bank").strip()
    tx_type = data.get("type", existing["type"]).strip().lower()
    amount = float(data.get("amount", existing["amount"]))
    notes = data.get("notes", existing["notes"])
    
    if account_type not in ["Wallet", "Bank"]:
        account_type = "Bank"
        
    cursor.execute(
        '''UPDATE transactions 
           SET date = ?, description = ?, category = ?, payment_method = ?, account_type = ?, type = ?, amount = ?, notes = ?
           WHERE id = ? AND user_id = ?''',
        (date_val, description, category, payment_method, account_type, tx_type, amount, notes, tx_id, user_id)
    )
    conn.commit()
    cursor.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,))
    tx = dict(cursor.fetchone())
    conn.close()
    
    return jsonify({"message": "Transaction updated successfully", "transaction": tx})

@app.route("/api/transactions/<int:tx_id>", methods=["DELETE"])
@login_required
def delete_transaction(tx_id):
    user_id = session['user_id']
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM transactions WHERE id = ? AND user_id = ?", (tx_id, user_id))
    conn.commit()
    conn.close()
    return jsonify({"message": "Transaction deleted successfully"})

# --- SUMMARY & DASHBOARD STATS API (With Wallet vs Bank breakdown) ---

@app.route("/api/summary", methods=["GET"])
@login_required
def get_summary():
    user_id = session['user_id']
    today = datetime.date.today().isoformat()
    month = request.args.get("month", today[:7])
    selected_date = request.args.get("date", today)
    
    conn = get_db()
    cursor = conn.cursor()
    
    # 1. Monthly Credit & Debit (Overall, in Wallet, in Bank)
    cursor.execute(
        '''SELECT 
            COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 0) as total_credit,
            COALESCE(SUM(CASE WHEN type = 'debit' THEN amount ELSE 0 END), 0) as total_debit,
            COALESCE(SUM(CASE WHEN type = 'credit' AND account_type = 'Wallet' THEN amount ELSE 0 END), 0) as credit_wallet,
            COALESCE(SUM(CASE WHEN type = 'credit' AND account_type = 'Bank' THEN amount ELSE 0 END), 0) as credit_bank,
            COALESCE(SUM(CASE WHEN type = 'debit' AND account_type = 'Wallet' THEN amount ELSE 0 END), 0) as debit_wallet,
            COALESCE(SUM(CASE WHEN type = 'debit' AND account_type = 'Bank' THEN amount ELSE 0 END), 0) as debit_bank
           FROM transactions 
           WHERE user_id = ? AND date LIKE ?''',
        (user_id, f"{month}%")
    )
    month_totals = cursor.fetchone()
    total_credit = float(month_totals["total_credit"])
    total_debit = float(month_totals["total_debit"])
    net_balance = total_credit - total_debit
    
    # 2. Lifetime Balances (Wallet & Bank)
    cursor.execute(
        '''SELECT 
            COALESCE(SUM(CASE WHEN account_type = 'Wallet' AND type = 'credit' THEN amount WHEN account_type = 'Wallet' AND type = 'debit' THEN -amount ELSE 0 END), 0) as wallet_balance,
            COALESCE(SUM(CASE WHEN account_type = 'Bank' AND type = 'credit' THEN amount WHEN account_type = 'Bank' AND type = 'debit' THEN -amount ELSE 0 END), 0) as bank_balance,
            COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE -amount END), 0) as lifetime_balance
           FROM transactions WHERE user_id = ?''',
        (user_id,)
    )
    lifetime_row = cursor.fetchone()
    wallet_balance = float(lifetime_row["wallet_balance"])
    bank_balance = float(lifetime_row["bank_balance"])
    lifetime_balance = float(lifetime_row["lifetime_balance"])
    
    # 3. Selected Date Summary
    cursor.execute(
        '''SELECT 
            COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 0) as date_credit,
            COALESCE(SUM(CASE WHEN type = 'debit' THEN amount ELSE 0 END), 0) as date_debit,
            COALESCE(SUM(CASE WHEN type = 'credit' AND account_type = 'Wallet' THEN amount ELSE 0 END), 0) as date_credit_wallet,
            COALESCE(SUM(CASE WHEN type = 'credit' AND account_type = 'Bank' THEN amount ELSE 0 END), 0) as date_credit_bank,
            COALESCE(SUM(CASE WHEN type = 'debit' AND account_type = 'Wallet' THEN amount ELSE 0 END), 0) as date_debit_wallet,
            COALESCE(SUM(CASE WHEN type = 'debit' AND account_type = 'Bank' THEN amount ELSE 0 END), 0) as date_debit_bank
           FROM transactions 
           WHERE user_id = ? AND date = ?''',
        (user_id, selected_date)
    )
    date_totals = cursor.fetchone()
    date_credit = float(date_totals["date_credit"])
    date_debit = float(date_totals["date_debit"])
    
    # 4. Category Breakdown (debit/expenses in this month)
    cursor.execute(
        '''SELECT category, SUM(amount) as total_amount
           FROM transactions 
           WHERE user_id = ? AND date LIKE ? AND type = 'debit'
           GROUP BY category
           ORDER BY total_amount DESC''',
        (user_id, f"{month}%")
    )
    category_rows = cursor.fetchall()
    
    color_map = {
        "Money given by parents": "#10b981",
        "Money back by friend": "#06b6d4",
        "Salary": "#059669",
        "Freelance": "#0284c7",
        "Investments": "#6366f1",
        "Gifts & Pocket Money": "#ec4899",
        "Food & Dining": "#f97316",
        "Transportation": "#06b6d4",
        "Shopping": "#ec4899",
        "Rent & Housing": "#8b5cf6",
        "Bills & Utilities": "#64748b",
        "Entertainment": "#a855f7",
        "Health & Medical": "#ef4444",
        "Education & Courses": "#3b82f6",
        "Travel": "#14b8a6"
    }
    fallback_colors = ["#f97316", "#06b6d4", "#ec4899", "#8b5cf6", "#64748b", "#a855f7", "#ef4444", "#3b82f6", "#14b8a6", "#10b981"]
    
    cursor.execute("SELECT name, color FROM categories WHERE user_id = ?", (user_id,))
    for c_row in cursor.fetchall():
        color_map[c_row["name"]] = c_row["color"]
        
    categories_data = []
    for idx, row in enumerate(category_rows):
        cat_name = row["category"]
        amount = float(row["total_amount"])
        percentage = round((amount / total_debit * 100), 1) if total_debit > 0 else 0
        color = color_map.get(cat_name, fallback_colors[idx % len(fallback_colors)])
        categories_data.append({
            "category": cat_name,
            "amount": amount,
            "percentage": percentage,
            "color": color
        })
        
    cursor.execute(
        '''SELECT DISTINCT SUBSTR(date, 1, 7) as ym 
           FROM transactions 
           WHERE user_id = ? 
           ORDER BY ym ASC''',
        (user_id,)
    )
    available_months = [r["ym"] for r in cursor.fetchall()]
    if month not in available_months:
        available_months.append(month)
        available_months.sort()
        
    conn.close()
    
    return jsonify({
        "month": month,
        "selected_date": selected_date,
        "total_credit": total_credit,
        "total_debit": total_debit,
        "credit_wallet": float(month_totals["credit_wallet"]),
        "credit_bank": float(month_totals["credit_bank"]),
        "debit_wallet": float(month_totals["debit_wallet"]),
        "debit_bank": float(month_totals["debit_bank"]),
        "net_balance": net_balance,
        "wallet_balance": wallet_balance,
        "bank_balance": bank_balance,
        "lifetime_balance": lifetime_balance,
        "selected_date_summary": {
            "date": selected_date,
            "credit": date_credit,
            "debit": date_debit,
            "net": date_credit - date_debit,
            "credit_wallet": float(date_totals["date_credit_wallet"]),
            "credit_bank": float(date_totals["date_credit_bank"]),
            "debit_wallet": float(date_totals["date_debit_wallet"]),
            "debit_bank": float(date_totals["date_debit_bank"])
        },
        "categories": categories_data,
        "available_months": available_months
    })

# --- CATEGORIES API ---

@app.route("/api/categories", methods=["GET"])
@login_required
def get_categories():
    user_id = session['user_id']
    conn = get_db()
    cursor = conn.cursor()
    # Ensure "Money back by friend" exists for this user
    cursor.execute("SELECT id FROM categories WHERE user_id = ? AND LOWER(name) = 'money back by friend'", (user_id,))
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO categories (user_id, name, type, color, icon) VALUES (?, ?, ?, ?, ?)",
            (user_id, "Money back by friend", "income", "#06b6d4", "users")
        )
        conn.commit()
    cursor.execute("SELECT * FROM categories WHERE user_id = ? ORDER BY type DESC, name ASC", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return jsonify({"categories": [dict(r) for r in rows]})

@app.route("/api/categories", methods=["POST"])
@login_required
def add_category():
    user_id = session['user_id']
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    cat_type = data.get("type", "expense").strip()
    color = data.get("color", "#6366f1").strip()
    icon = data.get("icon", "tag").strip()
    
    if not name:
        return jsonify({"error": "Category name is required"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO categories (user_id, name, type, color, icon) VALUES (?, ?, ?, ?, ?)",
        (user_id, name, cat_type, color, icon)
    )
    cat_id = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM categories WHERE id = ?", (cat_id,))
    cat = dict(cursor.fetchone())
    conn.close()
    
    return jsonify({"message": "Category created successfully", "category": cat}), 201

@app.route("/api/categories/<int:cat_id>", methods=["DELETE"])
@login_required
def delete_category(cat_id):
    user_id = session['user_id']
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM categories WHERE id = ? AND user_id = ?", (cat_id, user_id))
    conn.commit()
    conn.close()
    return jsonify({"message": "Category deleted successfully"})

# Reset user data (cleans all transactions, restores standard clean categories)
@app.route("/api/reset-data", methods=["POST"])
@login_required
def reset_data():
    user_id = session['user_id']
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM transactions WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM categories WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()
    seed_default_categories(user_id)
    return jsonify({"message": "All past transactions wiped! Fresh clean account ready."})

# --- PDF EXPORT FOR RANGE OF DATES (WITH WALLET & BANK BREAKDOWN) ---

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.75)
        self.line(36, 38, A4[0] - 36, 38)
        
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748b"))
        self.drawString(36, 24, "My Expense Tracker • Confidential Personal Financial Statement")
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(A4[0] - 36, 24, page_str)
        self.restoreState()

@app.route("/api/export/pdf", methods=["GET"])
@login_required
def export_pdf():
    user_id = session['user_id']
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    inline = request.args.get("inline", "0") in ["1", "true", "True"]
    
    today = datetime.date.today()
    if not start_date:
        start_date = today.replace(day=1).isoformat()
    if not end_date:
        _, last_day = calendar.monthrange(today.year, today.month)
        end_date = today.replace(day=last_day).isoformat()
        
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id, username, email, full_name, currency FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    currency = user["currency"] or "₹"
    user_name = user["full_name"] or user["username"]
    
    # 1. Opening Balances prior to start_date (Total, Wallet, Bank)
    cursor.execute(
        '''SELECT 
            COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE -amount END), 0) as open_total,
            COALESCE(SUM(CASE WHEN account_type = 'Wallet' AND type = 'credit' THEN amount WHEN account_type = 'Wallet' AND type = 'debit' THEN -amount ELSE 0 END), 0) as open_wallet,
            COALESCE(SUM(CASE WHEN account_type = 'Bank' AND type = 'credit' THEN amount WHEN account_type = 'Bank' AND type = 'debit' THEN -amount ELSE 0 END), 0) as open_bank
           FROM transactions 
           WHERE user_id = ? AND date < ?''',
        (user_id, start_date)
    )
    open_row = cursor.fetchone()
    open_total = float(open_row["open_total"])
    open_wallet = float(open_row["open_wallet"])
    open_bank = float(open_row["open_bank"])
    
    # 2. Transactions within date range
    cursor.execute(
        '''SELECT * FROM transactions 
           WHERE user_id = ? AND date >= ? AND date <= ?
           ORDER BY date ASC, id ASC''',
        (user_id, start_date, end_date)
    )
    tx_rows = cursor.fetchall()
    
    # 3. Totals in range (Total, Wallet, Bank)
    cursor.execute(
        '''SELECT 
            COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 0) as range_credit_total,
            COALESCE(SUM(CASE WHEN type = 'credit' AND account_type = 'Wallet' THEN amount ELSE 0 END), 0) as range_credit_wallet,
            COALESCE(SUM(CASE WHEN type = 'credit' AND account_type = 'Bank' THEN amount ELSE 0 END), 0) as range_credit_bank,
            COALESCE(SUM(CASE WHEN type = 'debit' THEN amount ELSE 0 END), 0) as range_debit_total,
            COALESCE(SUM(CASE WHEN type = 'debit' AND account_type = 'Wallet' THEN amount ELSE 0 END), 0) as range_debit_wallet,
            COALESCE(SUM(CASE WHEN type = 'debit' AND account_type = 'Bank' THEN amount ELSE 0 END), 0) as range_debit_bank,
            COUNT(*) as tx_count
           FROM transactions 
           WHERE user_id = ? AND date >= ? AND date <= ?''',
        (user_id, start_date, end_date)
    )
    tot_row = cursor.fetchone()
    cr_total = float(tot_row["range_credit_total"])
    cr_wallet = float(tot_row["range_credit_wallet"])
    cr_bank = float(tot_row["range_credit_bank"])
    
    dr_total = float(tot_row["range_debit_total"])
    dr_wallet = float(tot_row["range_debit_wallet"])
    dr_bank = float(tot_row["range_debit_bank"])
    
    # 4. Closing Balances (Total, Wallet, Bank)
    close_total = open_total + (cr_total - dr_total)
    close_wallet = open_wallet + (cr_wallet - dr_wallet)
    close_bank = open_bank + (cr_bank - dr_bank)
    tx_count = tot_row["tx_count"]
    
    # 5. Category breakdown in range
    cursor.execute(
        '''SELECT category, SUM(amount) as cat_amount
           FROM transactions 
           WHERE user_id = ? AND date >= ? AND date <= ? AND type = 'debit'
           GROUP BY category 
           ORDER BY cat_amount DESC''',
        (user_id, start_date, end_date)
    )
    category_summary = cursor.fetchall()
    conn.close()
    
    try:
        sd_obj = datetime.datetime.strptime(start_date, "%Y-%m-%d")
        ed_obj = datetime.datetime.strptime(end_date, "%Y-%m-%d")
        start_fmt = sd_obj.strftime("%d %b %Y")
        end_fmt = ed_obj.strftime("%d %b %Y")
    except Exception:
        start_fmt = start_date
        end_fmt = end_date
        
    generated_at_str = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")
    
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=50
    )
    
    styles = getSampleStyleSheet()
    
    header_title_style = ParagraphStyle(
        'HeaderTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=18,
        leading=22,
        textColor=colors.HexColor('#171836')
    )
    
    header_sub_style = ParagraphStyle(
        'HeaderSub',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=colors.HexColor('#5c4ce6')
    )
    
    meta_label_style = ParagraphStyle(
        'MetaLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor('#64748b')
    )
    
    meta_val_style = ParagraphStyle(
        'MetaVal',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#1e293b')
    )
    
    card_label_style = ParagraphStyle(
        'CardLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        alignment=1
    )
    
    card_val_style = ParagraphStyle(
        'CardVal',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=15,
        alignment=1
    )
    
    card_breakdown_style = ParagraphStyle(
        'CardBreakdown',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.5,
        leading=10,
        alignment=1,
        textColor=colors.HexColor('#475569')
    )
    
    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=colors.white
    )
    
    cell_style = ParagraphStyle(
        'Cell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#334155')
    )
    
    cell_bold_style = ParagraphStyle(
        'CellBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#1e293b')
    )
    
    cell_debit_style = ParagraphStyle(
        'CellDebit',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#dc2626'),
        alignment=2
    )
    
    cell_credit_style = ParagraphStyle(
        'CellCredit',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#059669'),
        alignment=2
    )
    
    cell_num_style = ParagraphStyle(
        'CellNum',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#334155'),
        alignment=2
    )
    
    story = []
    
    # 1. Top Header Banner
    header_data = [
        [
            Paragraph("<b>MY EXPENSE TRACKER</b>", header_title_style),
            Paragraph(f"<b>STATEMENT OF ACCOUNT</b><br/><font color='#64748b' size='8'>Period: {start_fmt} – {end_fmt}</font>", ParagraphStyle('HRight', parent=styles['Normal'], alignment=2, fontName='Helvetica-Bold', fontSize=12, leading=15, textColor=colors.HexColor('#171836')))
        ],
        [
            Paragraph("Personal Expense & Multi-Account Financial Report", header_sub_style),
            Paragraph(f"<font color='#64748b' size='8'>Generated: {generated_at_str}</font>", ParagraphStyle('HRight2', parent=styles['Normal'], alignment=2))
        ]
    ]
    header_table = Table(header_data, colWidths=[290, 233])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('TOPPADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#5c4ce6"), spaceBefore=0, spaceAfter=10))
    
    # 2. Account Meta Box
    meta_data = [
        [
            Paragraph("<b>Account Holder:</b>", meta_label_style),
            Paragraph(user_name, meta_val_style),
            Paragraph("<b>Statement Range:</b>", meta_label_style),
            Paragraph(f"{start_fmt} to {end_fmt}", meta_val_style)
        ],
        [
            Paragraph("<b>Email:</b>", meta_label_style),
            Paragraph(user["email"], meta_val_style),
            Paragraph("<b>Total Transactions:</b>", meta_label_style),
            Paragraph(f"{tx_count} records", meta_val_style)
        ]
    ]
    meta_table = Table(meta_data, colWidths=[85, 175, 105, 158])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor("#e2e8f0")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#f1f5f9")),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))
    
    def fmt_amt(val):
        v = float(val or 0)
        if v < 0:
            return f"-{currency} {abs(v):,.2f}"
        return f"{currency} {v:,.2f}"
        
    close_color = '#be123c' if close_total < 0 else '#4338ca'
    # 3. 4 Executive Summary Cards with WALLET & BANK BREAKDOWN for Opening & Closing!
    summary_data = [
        [
            Paragraph("<font color='#475569'>OPENING BALANCE</font>", card_label_style),
            Paragraph("<font color='#059669'>TOTAL CREDIT (+)</font>", card_label_style),
            Paragraph("<font color='#dc2626'>TOTAL DEBIT (−)</font>", card_label_style),
            Paragraph("<font color='#5c4ce6'>CLOSING BALANCE</font>", card_label_style),
        ],
        [
            Paragraph(f"<font color='#334155'>{fmt_amt(open_total)}</font>", card_val_style),
            Paragraph(f"<font color='#047857'>{fmt_amt(cr_total)}</font>", card_val_style),
            Paragraph(f"<font color='#be123c'>{fmt_amt(dr_total)}</font>", card_val_style),
            Paragraph(f"<font color='{close_color}'>{fmt_amt(close_total)}</font>", card_val_style),
        ],
        [
            Paragraph(f"👛 Wallet: <b>{fmt_amt(open_wallet)}</b><br/>🏦 Bank: <b>{fmt_amt(open_bank)}</b>", card_breakdown_style),
            Paragraph(f"👛 Wallet: <b>+{fmt_amt(cr_wallet)}</b><br/>🏦 Bank: <b>+{fmt_amt(cr_bank)}</b>", card_breakdown_style),
            Paragraph(f"👛 Wallet: <b>−{fmt_amt(dr_wallet)}</b><br/>🏦 Bank: <b>−{fmt_amt(dr_bank)}</b>", card_breakdown_style),
            Paragraph(f"👛 Wallet: <b>{fmt_amt(close_wallet)}</b><br/>🏦 Bank: <b>{fmt_amt(close_bank)}</b>", card_breakdown_style),
        ]
    ]
    summary_table = Table(summary_data, colWidths=[130, 131, 131, 131])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
        ('BACKGROUND', (1, 0), (1, -1), colors.HexColor("#e8f9f0")),
        ('BACKGROUND', (2, 0), (2, -1), colors.HexColor("#fff1f2")),
        ('BACKGROUND', (3, 0), (3, -1), colors.HexColor("#f3f0ff")),
        ('BOX', (0, 0), (0, -1), 1, colors.HexColor("#cbd5e1")),
        ('BOX', (1, 0), (1, -1), 1, colors.HexColor("#bdf2d5")),
        ('BOX', (2, 0), (2, -1), 1, colors.HexColor("#fecdd3")),
        ('BOX', (3, 0), (3, -1), 1, colors.HexColor("#ddd6fe")),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 12))
    
    # 4. Spending by Category Breakdown
    if category_summary:
        story.append(Paragraph("<b>Expense Category Breakdown</b>", ParagraphStyle('CatTitle', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9.5, textColor=colors.HexColor('#1e1b4b'), spaceAfter=4)))
        
        cat_items = []
        for c in category_summary:
            pct = (float(c["cat_amount"]) / dr_total * 100) if dr_total > 0 else 0
            cat_items.append((c["category"], float(c["cat_amount"]), pct))
            
        cat_table_data = [
            [
                Paragraph("<b>Category</b>", table_header_style),
                Paragraph("<b>Amount</b>", ParagraphStyle('TH2', parent=table_header_style, alignment=2)),
                Paragraph("<b>Share</b>", ParagraphStyle('TH3', parent=table_header_style, alignment=2)),
                Paragraph("<b>Category</b>", table_header_style),
                Paragraph("<b>Amount</b>", ParagraphStyle('TH2', parent=table_header_style, alignment=2)),
                Paragraph("<b>Share</b>", ParagraphStyle('TH3', parent=table_header_style, alignment=2))
            ]
        ]
        
        half = (len(cat_items) + 1) // 2
        for i in range(half):
            c1 = cat_items[i]
            c2 = cat_items[i + half] if (i + half) < len(cat_items) else None
            row = [
                Paragraph(c1[0], cell_bold_style),
                Paragraph(fmt_amt(c1[1]), cell_num_style),
                Paragraph(f"{c1[2]:.1f}%", cell_num_style),
                Paragraph(c2[0] if c2 else "", cell_bold_style),
                Paragraph(fmt_amt(c2[1]) if c2 else "", cell_num_style),
                Paragraph(f"{c2[2]:.1f}%" if c2 else "", cell_num_style)
            ]
            cat_table_data.append(row)
            
        cat_tbl = Table(cat_table_data, colWidths=[110, 85, 60, 110, 93, 65])
        cat_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#475569")),
            ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor("#cbd5e1")),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ('TOPPADDING', (0, 0), (-1, -1), 3.5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
        ]))
        story.append(cat_tbl)
        story.append(Spacer(1, 12))
        
    # 5. Detailed Transactions Table (With Account: Wallet / Bank)
    story.append(Paragraph("<b>Detailed Transaction Statement</b>", ParagraphStyle('TxTitle', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9.5, textColor=colors.HexColor('#1e1b4b'), spaceAfter=4)))
    
    tx_table_data = [
        [
            Paragraph("<b>Date</b>", table_header_style),
            Paragraph("<b>Description</b>", table_header_style),
            Paragraph("<b>Category</b>", table_header_style),
            Paragraph("<b>Account</b>", table_header_style),
            Paragraph("<b>Method</b>", table_header_style),
            Paragraph("<b>Amount</b>", ParagraphStyle('THA', parent=table_header_style, alignment=2)),
            Paragraph("<b>Balance</b>", ParagraphStyle('THB', parent=table_header_style, alignment=2))
        ]
    ]
    
    running_balance = open_total
    if not tx_rows:
        tx_table_data.append([
            Paragraph("—", cell_style),
            Paragraph("<i>No transactions recorded within this date range.</i>", cell_style),
            Paragraph("—", cell_style),
            Paragraph("—", cell_style),
            Paragraph("—", cell_style),
            Paragraph("—", cell_num_style),
            Paragraph(fmt_amt(running_balance), cell_num_style)
        ])
    else:
        for r in tx_rows:
            amt = float(r["amount"])
            is_debit = r["type"] == "debit"
            if is_debit:
                running_balance -= amt
                amt_str = f"− {fmt_amt(amt)}"
                amt_p = Paragraph(amt_str, cell_debit_style)
            else:
                running_balance += amt
                amt_str = f"+ {fmt_amt(amt)}"
                amt_p = Paragraph(amt_str, cell_credit_style)
                
            try:
                d_fmt = datetime.datetime.strptime(r["date"], "%Y-%m-%d").strftime("%d %b %Y")
            except Exception:
                d_fmt = r["date"]
                
            acct = r["account_type"] if "account_type" in r.keys() else "Bank"
            acct_display = f"👛 {acct}" if acct == "Wallet" else f"🏦 {acct}"
            
            cat_name = r["category"]
            desc_text = r["description"]
            notes_str = f"<br/><font color='#64748b' size='7'><i>Note: {r['notes']}</i></font>" if (r.get("notes") and str(r.get("notes")).strip()) else ""
            desc_with_cat = f"<b>{desc_text}</b><br/><font color='#5c4ce6' size='7.5'>Category: {cat_name}</font>{notes_str}"
            
            tx_table_data.append([
                Paragraph(d_fmt, cell_style),
                Paragraph(desc_with_cat, cell_bold_style),
                Paragraph(cat_name, cell_style),
                Paragraph(acct_display, cell_style),
                Paragraph(r["payment_method"], cell_style),
                amt_p,
                Paragraph(f"<font color=\"{'#be123c' if running_balance < 0 else '#334155'}\">{fmt_amt(running_balance)}</font>", cell_num_style)
            ])
            
    # Widths sum = 62 + 138 + 85 + 55 + 55 + 65 + 63 = 523 (matches A4 printable width: 595 - 72 = 523)
    tx_table = Table(tx_table_data, colWidths=[62, 138, 85, 55, 55, 65, 63], repeatRows=1)
    tx_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#171836")),
        ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor("#cbd5e1")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(tx_table)
    
    doc.build(story, canvasmaker=NumberedCanvas)
    buf.seek(0)
    
    filename = f"Expense_Statement_{start_date}_to_{end_date}.pdf"
    
    response = send_file(
        buf,
        mimetype="application/pdf",
        as_attachment=not inline,
        download_name=filename
    )
    if inline:
        response.headers["Content-Disposition"] = f"inline; filename={filename}"
    return response

init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Server starting on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=True)
