# My Expense Tracker

**Personal Expense Management & Statement System**

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Sahaj-0108/my-expense-tracker)

A fully working personal finance web application with integrated SQLite database, user authentication (Login/Register), interactive Chart.js donut analytics, date/month navigation, transaction statements, category management, and PDF statement export.

---

## ✨ Features

- **Pixel-Perfect Modern UI**: Accurately styled with gradient cards, sidebar navigation, custom SVG payment icons (UPI, Card, Bank Transfer, Cash), and category tags.
- **Integrated Database**: SQLite database storing users, transactions, and categories with automatic running balance calculations.
- **User Authentication**:
  - Secure Login & Registration with credential verification and password hashing (`werkzeug.security`).
  - Per-user isolated transaction and category data storage.
- **Dashboard & Analytics**:
  - **Total Credit (This Month)**, **Total Debit (This Month)**, and **Net Balance** cards with Wallet and Bank sub-balances.
  - **Expense by Category Donut Chart** (powered by Chart.js) with dynamic center cutout metrics and detailed percentage legends.
  - **Selected Date Summary**: Select any date to see exact credits and debits for that specific day.
- **Transaction Statement & Management**:
  - Full CRUD operations: Add Expense, Add Income (Wallet or Bank), Edit, Delete transactions.
  - Category paired with description on every transaction row.
  - Real-time search by description, category, or notes.
  - Chronological pagination with running balance calculation.
- **Category & Currency Settings**:
  - Add/delete custom categories with color swatch pickers.
  - Change user currency symbol (`₹`, `$`, `€`, `£`, `¥`, `AED`).
- **Statement Exporting**: Export professional financial statements to **PDF for any custom date range** (or quick presets: This Month, Last 30 Days, Last 3 Months, Year 2026, All Time) including Opening & Closing balances broken down by Wallet and Bank, Category Breakdown, and chronological transaction records.

---

## 🛠️ Technology Stack

| Layer | Technology |
|---|---|
| **Backend & API** | Python 3 + Flask + SQLite3 |
| **Security & Auth** | Werkzeug Security (password hashing) + Flask Sessions |
| **Frontend** | HTML5, CSS3 (Modern Flexbox/Grid, Glassmorphism), Vanilla JavaScript |
| **Visualizations** | Chart.js 4 |
| **Database** | SQLite (`database.db`) |

---

## 🚀 How to Run the Application

1. Open your terminal / PowerShell in the project directory:
   ```powershell
   cd "C:\Users\sahaj\.gemini\antigravity\scratch\my-expense-tracker"
   ```

2. Start the web server:
   ```powershell
   python app.py
   ```

3. Open your browser and navigate to:
   ```
   http://localhost:5000
   ```

4. Sign in with your registered account or click **Create Account** to register a new profile!
