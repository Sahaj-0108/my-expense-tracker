# My Expense Tracker

**Personal Expense Management & Statement System**

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Sahaj-0108/my-expense-tracker)

A fully working personal finance web application with integrated SQLite database, user authentication (Login/Register/Demo mode), interactive Chart.js donut analytics, date/month navigation, transaction statements, category management, and CSV export.

---

## ✨ Features

- **Pixel-Perfect Modern UI**: Accurately styled with gradient cards, sidebar navigation, custom SVG payment icons (UPI, Card, Bank Transfer, Cash), and category tags.
- **Integrated Database**: SQLite database storing users, transactions, and categories with automatic running balance calculations.
- **User Authentication**:
  - Secure Login & Registration with password hashing (`werkzeug.security`)
  - 1-Click Instant Demo Login as **Sahaj Bhimani** with preloaded August 2026 data.
- **Dashboard & Analytics**:
  - **Total Credit (This Month)**, **Total Debit (This Month)**, and **Net Balance** cards.
  - **Expense by Category Donut Chart** (powered by Chart.js) with dynamic center cutout metrics and detailed percentage legends.
  - **Selected Date Summary**: Select any date to see exact credits and debits for that specific day.
- **Transaction Statement & Management**:
  - Full CRUD operations: Add Expense, Add Income, Edit, Delete transactions.
  - Real-time search by description, category, or notes.
  - Chronological pagination with running balance calculation.
- **Category & Currency Settings**:
  - Add/delete custom categories with color swatch pickers.
  - Change user currency symbol (`₹`, `$`, `€`, `£`, `¥`, `AED`).
  - Reset to default demo data anytime.
- **Statement Exporting**: Export professional financial statements to **PDF for any custom date range** (or quick presets: This Month, Last 30 Days, Last 3 Months, Year 2026, All Time) including Executive Summary, Category Breakdown, and chronological transaction records.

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

4. You can log in using:
   - **1-Click Demo Login** button (preloaded as Sahaj Bhimani)
   - Or create your own new account with any currency and initial transactions!
