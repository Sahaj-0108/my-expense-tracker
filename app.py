import os
import sqlite3
import datetime
import calendar
import io
from flask import Flask, request, jsonify, session, send_from_directory, render_template_string, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas

app = Flask(__name__, static_folder="static", template_folder="static")
app.secret_key = os.environ.get("SECRET_KEY", "expense-tracker-secret-key-992384")
DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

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
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            currency TEXT DEFAULT '₹',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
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
        # Income categories - includes "Money given by parents"
        ("Money given by parents", "income", "#10b981", "heart"),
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

# --- API ROUTES ---

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    full_name = data.get("full_name", "").strip() or username
    currency = data.get("currency", "₹").strip() or "₹"
    
    if not username or not email or not password:
        return jsonify({"error": "Username, email, and password are required"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT id FROM users WHERE username = ? OR email = ?", (username, email))
        if cursor.fetchone():
            return jsonify({"error": "User with this username or email already exists"}), 409
            
        hashed_pw = generate_password_hash(password)
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, full_name, currency) VALUES (?, ?, ?, ?, ?)",
            (username, email, hashed_pw, full_name, currency)
        )
        user_id = cursor.lastrowid
        conn.commit()
        
        # Seed standard clean categories (ZERO past dummy transactions)
        seed_default_categories(user_id)
        
        session['user_id'] = user_id
        session['username'] = username
        
        return jsonify({
            "message": "Account created successfully! Welcome to My Expense Tracker.",
            "user": {
                "id": user_id,
                "username": username,
                "email": email,
                "full_name": full_name,
                "currency": currency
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
        return jsonify({"error": "Identifier (username/email) and password are required"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ? OR email = ?", (identifier, identifier.lower()))
    user = cursor.fetchone()
    conn.close()
    
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid username/email or password"}), 401
        
    session['user_id'] = user["id"]
    session['username'] = user["username"]
    
    return jsonify({
        "message": "Login successful",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "full_name": user["full_name"],
            "currency": user["currency"]
        }
    })

@app.route("/api/auth/demo-login", methods=["POST"])
def demo_login():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM users WHERE username = 'demo'")
    user = cursor.fetchone()
    
    if not user:
        hashed_pw = generate_password_hash("demo123")
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, full_name, currency) VALUES (?, ?, ?, ?, ?)",
            ("demo", "demo@example.com", hashed_pw, "Demo User", "₹")
        )
        user_id = cursor.lastrowid
        conn.commit()
        seed_default_categories(user_id)
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        
    conn.close()
    
    session['user_id'] = user["id"]
    session['username'] = user["username"]
    
    return jsonify({
        "message": "Signed in as Demo User",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "full_name": user["full_name"],
            "currency": user["currency"]
        }
    })

@app.route("/api/auth/me", methods=["GET"])
def get_current_user():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({"user": None}), 200
        
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, email, full_name, currency FROM users WHERE id = ?", (user_id,))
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
            "full_name": user["full_name"],
            "currency": user["currency"]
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
    new_password = data.get("password")
    
    conn = get_db()
    cursor = conn.cursor()
    
    if full_name:
        cursor.execute("UPDATE users SET full_name = ? WHERE id = ?", (full_name.strip(), user_id))
    if currency:
        cursor.execute("UPDATE users SET currency = ? WHERE id = ?", (currency.strip(), user_id))
    if new_password and len(new_password) >= 6:
        cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new_password), user_id))
        
    conn.commit()
    cursor.execute("SELECT id, username, email, full_name, currency FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    
    return jsonify({
        "message": "Profile updated successfully",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "full_name": user["full_name"],
            "currency": user["currency"]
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
        return f"{currency} {val:,.2f}"
        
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
            Paragraph(f"<font color='#4338ca'>{fmt_amt(close_total)}</font>", card_val_style),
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
                Paragraph(fmt_amt(running_balance), cell_num_style)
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

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    print(f"Server starting on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=True)
