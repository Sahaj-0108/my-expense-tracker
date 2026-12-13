// Hybrid Storage Engine (supports Flask SQLite REST API & GitHub Pages Client-side Storage)
const isStaticHost = window.location.hostname.includes("github.io") || window.location.protocol === "file:";

// Global State
let currentUser = null;
const _initDate = new Date();
const _initYr = _initDate.getFullYear();
const _initMo = String(_initDate.getMonth() + 1).padStart(2, "0");
const _initDay = String(_initDate.getDate()).padStart(2, "0");
let currentMonth = `${_initYr}-${_initMo}`;
let selectedDate = `${_initYr}-${_initMo}-${_initDay}`;
let currentPage = 1;
const pageLimit = 10;
let searchQuery = "";
let chartInstance = null;
let userCategories = [];

// Available months for navigation
const MONTH_NAMES = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun", 
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
];

const FULL_MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"
];

// Payment Method Icons (SVG)
const METHOD_ICONS = {
  "UPI": `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2.5"><path d="M4 17l6-6-6-6M12 19h8"/></svg>`,
  "Card": `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#0284c7" stroke-width="2"><rect x="1" y="4" width="22" height="16" rx="2" ry="2"/><line x1="1" y1="10" x2="23" y2="10"/></svg>`,
  "Bank Transfer": `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#0f766e" stroke-width="2"><path d="M3 21h18M3 10h18M5 10v11M19 10v11M9 10v11M14 10v11M12 2L2 7h20L12 2z"/></svg>`,
  "Cash": `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#059669" stroke-width="2"><rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2"/></svg>`
};

// Pastel badge colors for categories
const CATEGORY_STYLES = {
  "Money given by parents": { bg: "#d1fae5", text: "#065f46" },
  "Money back by friend": { bg: "#cffafe", text: "#0e7490" },
  "Gifts & Pocket Money": { bg: "#fce7f3", text: "#be185d" },
  "Salary": { bg: "#dcfce7", text: "#15803d" },
  "Freelance": { bg: "#e0f2fe", text: "#0369a1" },
  "Investments": { bg: "#ede9fe", text: "#6d28d9" },
  "Other Income": { bg: "#f3f4f6", text: "#374151" },
  "Food & Dining": { bg: "#ffedd5", text: "#c2410c" },
  "Transportation": { bg: "#cffafe", text: "#0e7490" },
  "Shopping": { bg: "#fce7f3", text: "#be185d" },
  "Rent & Housing": { bg: "#ede9fe", text: "#6d28d9" },
  "Bills & Utilities": { bg: "#f1f5f9", text: "#475569" },
  "Entertainment": { bg: "#fae8ff", text: "#86198f" },
  "Health & Medical": { bg: "#fee2e2", text: "#b91c1c" },
  "Education & Courses": { bg: "#dbeafe", text: "#1d4ed8" },
  "Travel": { bg: "#ccfbf1", text: "#0f766e" },
  "Other Expenses": { bg: "#f1f5f9", text: "#475569" }
};

// Default clean categories for new users
const DEFAULT_CATEGORIES = [
  { id: 1, name: "Money given by parents", type: "income", color: "#10b981", icon: "heart" },
  { id: 2, name: "Money back by friend", type: "income", color: "#06b6d4", icon: "users" },
  { id: 3, name: "Salary", type: "income", color: "#059669", icon: "briefcase" },
  { id: 4, name: "Freelance", type: "income", color: "#0284c7", icon: "code" },
  { id: 5, name: "Investments", type: "income", color: "#6366f1", icon: "trending-up" },
  { id: 6, name: "Gifts & Pocket Money", type: "income", color: "#ec4899", icon: "gift" },
  { id: 7, name: "Other Income", type: "income", color: "#8b5cf6", icon: "plus-circle" },
  { id: 8, name: "Food & Dining", type: "expense", color: "#f97316", icon: "coffee" },
  { id: 9, name: "Transportation", type: "expense", color: "#06b6d4", icon: "navigation" },
  { id: 10, name: "Shopping", type: "expense", color: "#ec4899", icon: "shopping-bag" },
  { id: 11, name: "Rent & Housing", type: "expense", color: "#8b5cf6", icon: "home" },
  { id: 12, name: "Bills & Utilities", type: "expense", color: "#64748b", icon: "file-text" },
  { id: 13, name: "Entertainment", type: "expense", color: "#a855f7", icon: "film" },
  { id: 14, name: "Health & Medical", type: "expense", color: "#ef4444", icon: "activity" },
  { id: 15, name: "Education & Courses", type: "expense", color: "#3b82f6", icon: "book-open" },
  { id: 16, name: "Travel", type: "expense", color: "#14b8a6", icon: "map-pin" },
  { id: 17, name: "Other Expenses", type: "expense", color: "#475569", icon: "more-horizontal" }
];

// Initialize Application
document.addEventListener("DOMContentLoaded", () => {
  checkAuth();
  
  // Close profile dropdown on outside click
  document.addEventListener("click", (e) => {
    const userCard = document.getElementById("user-card-btn");
    const dropdown = document.getElementById("profile-dropdown");
    if (userCard && dropdown && !userCard.contains(e.target) && !dropdown.contains(e.target)) {
      dropdown.classList.remove("open");
    }
  });
});

// Auth Check
async function checkAuth() {
  if (isStaticHost) {
    const stored = localStorage.getItem("expense_user");
    if (stored) {
      try {
        currentUser = JSON.parse(stored);
        updateUserUI();
        await loadCategories();
        loadDashboard();
        return;
      } catch (e) {}
    }
    openModal("auth-modal");
    return;
  }

  try {
    const res = await fetch("/api/auth/me");
    const data = await res.json();
    if (data.user) {
      currentUser = data.user;
      updateUserUI();
      await loadCategories();
      loadDashboard();
    } else {
      openModal("auth-modal");
    }
  } catch (err) {
    console.warn("Backend not detected, falling back to client mode:", err);
    const stored = localStorage.getItem("expense_user");
    if (stored) {
      currentUser = JSON.parse(stored);
      updateUserUI();
      await loadCategories();
      loadDashboard();
    } else {
      openModal("auth-modal");
    }
  }
}

function updateUserUI() {
  if (!currentUser) return;
  const nameEl = document.getElementById("sidebar-user-name");
  const avatarEl = document.getElementById("sidebar-user-avatar");
  if (nameEl) nameEl.textContent = currentUser.full_name || currentUser.username;
  if (avatarEl) avatarEl.textContent = (currentUser.full_name || currentUser.username).charAt(0).toUpperCase();
  
  const settingsName = document.getElementById("settings-name");
  const settingsMobile = document.getElementById("settings-mobile");
  const settingsCurrency = document.getElementById("settings-currency");
  const settings2fa = document.getElementById("settings-2fa");
  const settingsPw = document.getElementById("settings-new-password");
  if (settingsName) settingsName.value = currentUser.full_name || "";
  if (settingsMobile) settingsMobile.value = currentUser.mobile_number || "";
  if (settingsCurrency) settingsCurrency.value = currentUser.currency || "₹";
  if (settings2fa) settings2fa.checked = currentUser.two_factor_enabled !== false;
  if (settingsPw) settingsPw.value = "";
}

// Load Dashboard Data (Summary + Transactions)
async function loadDashboard() {
  await Promise.all([
    fetchSummary(),
    fetchTransactions()
  ]);
}

// Format Currency (supports negative balances with clear sign and formatting)
function formatAmount(val) {
  const curr = (currentUser && currentUser.currency) ? currentUser.currency : "₹";
  const numVal = parseFloat(val) || 0;
  const isNegative = numVal < 0;
  const num = Math.abs(numVal).toLocaleString("en-IN", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0
  });
  return isNegative ? `- ${curr} ${num}` : `${curr} ${num}`;
}

// Format Date for display
function formatDateDisplay(dateStr) {
  if (!dateStr) return "";
  const parts = dateStr.split("-");
  if (parts.length < 3) return dateStr;
  const year = parts[0];
  const monthIdx = parseInt(parts[1], 10) - 1;
  const day = parseInt(parts[2], 10);
  return `${day} ${MONTH_NAMES[monthIdx]} ${year}`;
}

// Registered Users & Cryptographic Hash Table Storage Helpers (Client / GitHub Pages mode)
let pendingOtpChallenge = null;
let otpTimerInterval = null;

function bytesToHex(bytes) {
  return Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
}

function hexToBytes(hex) {
  const arr = new Uint8Array(hex.length / 2);
  for (let i = 0; i < arr.length; i++) {
    arr[i] = parseInt(hex.substr(i * 2, 2), 16);
  }
  return arr;
}

function randomHex(byteLen = 16) {
  const bytes = new Uint8Array(byteLen);
  if (window.crypto && window.crypto.getRandomValues) {
    window.crypto.getRandomValues(bytes);
  } else {
    for (let i = 0; i < byteLen; i++) bytes[i] = Math.floor(Math.random() * 256);
  }
  return bytesToHex(bytes);
}

async function sha256Hex(text) {
  if (window.crypto && window.crypto.subtle) {
    const buf = new TextEncoder().encode(text);
    const hashBuf = await window.crypto.subtle.digest("SHA-256", buf);
    return bytesToHex(new Uint8Array(hashBuf));
  }
  // Fallback deterministic mixing hash if non-secure context
  let h1 = 0x811c9dc5;
  let h2 = 0x9e3779b9;
  for (let i = 0; i < text.length; i++) {
    const ch = text.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 0x01000193);
    h2 = Math.imul(h2 ^ (ch + i), 0x85ebca6b);
  }
  return ((h1 >>> 0).toString(16).padStart(8, "0") + (h2 >>> 0).toString(16).padStart(8, "0")).repeat(4);
}

async function derivePasswordHash(password, saltHex, iterations = 100000) {
  if (window.crypto && window.crypto.subtle) {
    const enc = new TextEncoder();
    const baseKey = await window.crypto.subtle.importKey(
      "raw",
      enc.encode(password),
      { name: "PBKDF2" },
      false,
      ["deriveBits"]
    );
    const derivedBits = await window.crypto.subtle.deriveBits(
      {
        name: "PBKDF2",
        salt: hexToBytes(saltHex),
        iterations,
        hash: "SHA-256"
      },
      baseKey,
      256
    );
    return bytesToHex(new Uint8Array(derivedBits));
  }
  let acc = `${saltHex}:${password}`;
  for (let i = 0; i < 64; i++) acc = await sha256Hex(`${acc}:${i}`);
  return acc;
}

function getPasswordHashTable() {
  try {
    const raw = localStorage.getItem("expense_password_hash_table");
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return parsed;
    }
  } catch (e) {}
  return {};
}

function savePasswordHashTable(table) {
  localStorage.setItem("expense_password_hash_table", JSON.stringify(table));
}

async function storeClientPasswordInHashTable(username, plainPassword) {
  const bucketKey = await sha256Hex(`auth-bucket:${username.toLowerCase()}`);
  const salt = randomHex(24);
  const password_hash = await derivePasswordHash(plainPassword, salt, 100000);
  const table = getPasswordHashTable();
  table[bucketKey] = {
    salt,
    password_hash,
    algorithm: "PBKDF2-HMAC-SHA256",
    iterations: 100000,
    updated_at: new Date().toISOString()
  };
  savePasswordHashTable(table);
  return bucketKey;
}

async function verifyClientPasswordFromHashTable(userObj, plainPassword) {
  const table = getPasswordHashTable();
  const bucketKey = userObj.hash_key || (await sha256Hex(`auth-bucket:${userObj.username.toLowerCase()}`));
  const entry = table[bucketKey];

  if (entry && entry.salt && entry.password_hash) {
    const candidate = await derivePasswordHash(plainPassword, entry.salt, entry.iterations || 100000);
    return candidate === entry.password_hash;
  }

  // Transparently migrate any legacy plain-text record into the encrypted hash table
  if (userObj.password && userObj.password === plainPassword) {
    await storeClientPasswordInHashTable(userObj.username, plainPassword);
    const users = getRegisteredUsers().map(u => {
      if (u.username.toLowerCase() === userObj.username.toLowerCase()) {
        const cleaned = { ...u, hash_key: bucketKey };
        delete cleaned.password;
        return cleaned;
      }
      return u;
    });
    saveRegisteredUsers(users);
    return true;
  }

  return false;
}

function getRegisteredUsers() {
  try {
    const raw = localStorage.getItem("expense_registered_users");
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed;
    }
  } catch (e) {}
  return [];
}

function saveRegisteredUsers(users) {
  localStorage.setItem("expense_registered_users", JSON.stringify(users));
}

function getClientTransactions() {
  if (!currentUser) return [];
  const key = `expense_transactions_${currentUser.username.toLowerCase()}`;
  try {
    return JSON.parse(localStorage.getItem(key) || "[]");
  } catch (e) {
    return [];
  }
}

function saveClientTransactions(txs) {
  if (!currentUser) return;
  const key = `expense_transactions_${currentUser.username.toLowerCase()}`;
  localStorage.setItem(key, JSON.stringify(txs));
}

// Fetch and render summary
async function fetchSummary() {
  let data;
  if (isStaticHost) {
    data = computeClientSummary();
  } else {
    try {
      const url = `/api/summary?month=${currentMonth}&date=${selectedDate}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error("Failed to load summary");
      data = await res.json();
    } catch (err) {
      data = computeClientSummary();
    }
  }

  // 1. Header Month Label
  const [y, m] = currentMonth.split("-");
  const mIdx = parseInt(m, 10) - 1;
  document.getElementById("header-month-label").textContent = `${FULL_MONTH_NAMES[mIdx]} ${y}`;
  
  // 2. Render Month Navigation Pills Bar
  renderMonthPills(currentMonth);

  // 3. Top Metrics Cards
  document.getElementById("total-credit-display").textContent = formatAmount(data.total_credit);
  document.getElementById("income-sublabel").textContent = `Income: ${formatAmount(data.total_credit)}`;
  
  document.getElementById("total-debit-display").textContent = formatAmount(data.total_debit);
  document.getElementById("spent-sublabel").textContent = `Spent: ${formatAmount(data.total_debit)}`;
  
  const netEl = document.getElementById("net-balance-display");
  const netCard = document.querySelector(".metric-card.net");
  const isNetNegative = Number(data.net_balance) < 0;
  if (netEl) {
    netEl.textContent = formatAmount(data.net_balance);
    netEl.classList.toggle("negative", isNetNegative);
  }
  if (netCard) {
    netCard.classList.toggle("negative", isNetNegative);
  }

  // Sub-balances for Wallet and Bank (indicate negative if any balance is below 0)
  const subWallet = document.getElementById("sub-wallet-balance");
  const subBank = document.getElementById("sub-bank-balance");
  if (subWallet) {
    subWallet.textContent = formatAmount(data.wallet_balance);
    subWallet.classList.toggle("negative", Number(data.wallet_balance) < 0);
  }
  if (subBank) {
    subBank.textContent = formatAmount(data.bank_balance);
    subBank.classList.toggle("negative", Number(data.bank_balance) < 0);
  }

  // 4. Donut Total Spent
  document.getElementById("donut-total-spent").textContent = formatAmount(data.total_debit);

  // 5. Selected Date Summary
  document.getElementById("selected-date-label").textContent = formatDateDisplay(selectedDate);
  document.getElementById("date-credit-amount").textContent = formatAmount(data.selected_date_summary.credit);
  document.getElementById("date-debit-amount").textContent = formatAmount(data.selected_date_summary.debit);

  // 6. Donut Chart & Category Legend
  renderCategoryChart(data.categories, data.total_debit);
  renderCategoryLegend(data.categories);
}

function computeClientSummary() {
  const allTxs = getClientTransactions();
  
  let total_credit = 0, total_debit = 0;
  let credit_wallet = 0, credit_bank = 0;
  let debit_wallet = 0, debit_bank = 0;
  let wallet_balance = 0, bank_balance = 0;
  let date_credit = 0, date_debit = 0;
  const catSums = {};

  allTxs.forEach(t => {
    const amt = parseFloat(t.amount) || 0;
    const isCredit = t.type === "credit";
    const acct = t.account_type || "Bank";

    if (acct === "Wallet") {
      wallet_balance += isCredit ? amt : -amt;
    } else {
      bank_balance += isCredit ? amt : -amt;
    }

    if (t.date && t.date.startsWith(currentMonth)) {
      if (isCredit) {
        total_credit += amt;
        if (acct === "Wallet") credit_wallet += amt; else credit_bank += amt;
      } else {
        total_debit += amt;
        if (acct === "Wallet") debit_wallet += amt; else debit_bank += amt;
        catSums[t.category] = (catSums[t.category] || 0) + amt;
      }
    }

    if (t.date === selectedDate) {
      if (isCredit) date_credit += amt; else date_debit += amt;
    }
  });

  const categories = Object.keys(catSums).map(catName => {
    const amount = catSums[catName];
    const percentage = total_debit > 0 ? Math.round((amount / total_debit) * 1000) / 10 : 0;
    const catObj = userCategories.find(c => c.name === catName);
    const color = catObj ? catObj.color : "#6366f1";
    return { category: catName, amount, percentage, color };
  }).sort((a, b) => b.amount - a.amount);

  return {
    month: currentMonth,
    selected_date: selectedDate,
    total_credit,
    total_debit,
    net_balance: total_credit - total_debit,
    wallet_balance,
    bank_balance,
    selected_date_summary: { credit: date_credit, debit: date_debit },
    categories
  };
}

// Render Month Navigation Pills
function renderMonthPills(activeMonthStr) {
  const container = document.getElementById("month-pills-track");
  container.innerHTML = "";

  const [activeYear, activeMonth] = activeMonthStr.split("-").map(Number);
  
  for (let offset = -2; offset <= 2; offset++) {
    const d = new Date(activeYear, activeMonth - 1 + offset, 1);
    const yr = d.getFullYear();
    const mo = String(d.getMonth() + 1).padStart(2, "0");
    const ym = `${yr}-${mo}`;
    const label = `${MONTH_NAMES[d.getMonth()]} ${yr}`;
    
    const pill = document.createElement("button");
    pill.className = `month-pill ${ym === activeMonthStr ? "active" : ""}`;
    if (ym === activeMonthStr) {
      pill.innerHTML = `<span>📅</span> ${label}`;
    } else {
      pill.textContent = label;
    }
    pill.onclick = () => selectMonth(ym);
    container.appendChild(pill);
  }
}

function selectMonth(ym) {
  currentMonth = ym;
  const now = new Date();
  const currentYM = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  if (ym === currentYM) {
    selectedDate = now.toISOString().split("T")[0];
  } else {
    selectedDate = `${ym}-01`;
  }
  currentPage = 1;
  loadDashboard();
}

function shiftMonth(step) {
  const [yr, mo] = currentMonth.split("-").map(Number);
  const d = new Date(yr, mo - 1 + step, 1);
  const newYr = d.getFullYear();
  const newMo = String(d.getMonth() + 1).padStart(2, "0");
  selectMonth(`${newYr}-${newMo}`);
}

function handleDateSelect(dateVal) {
  if (!dateVal) return;
  selectedDate = dateVal;
  const ym = dateVal.substring(0, 7);
  if (ym !== currentMonth) {
    currentMonth = ym;
  }
  currentPage = 1;
  loadDashboard();
}

// Render Category Donut Chart
function renderCategoryChart(categories, totalSpent) {
  const ctx = document.getElementById("categoryDonutChart").getContext("2d");
  
  const labels = categories.map(c => c.category);
  const data = categories.map(c => c.amount);
  const colors = categories.map(c => c.color);

  const chartLabels = labels.length ? labels : ["No Expenses"];
  const chartData = data.length ? data : [1];
  const chartColors = colors.length ? colors : ["#e2e8f0"];

  if (chartInstance) {
    chartInstance.destroy();
  }

  chartInstance = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: chartLabels,
      datasets: [{
        data: chartData,
        backgroundColor: chartColors,
        borderWidth: 2,
        borderColor: "#ffffff",
        hoverOffset: 4
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "74%",
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: function(context) {
              const val = context.raw;
              const pct = totalSpent > 0 ? ((val / totalSpent) * 100).toFixed(1) : 0;
              return ` ${context.label}: ${formatAmount(val)} (${pct}%)`;
            }
          }
        }
      }
    }
  });
}

// Render Category Legend List
function renderCategoryLegend(categories) {
  const container = document.getElementById("category-legend-list");
  container.innerHTML = "";

  if (!categories || categories.length === 0) {
    container.innerHTML = `<div style="color:#94a3b8; font-size:13px; text-align:center; padding:20px;">No expenses recorded this month</div>`;
    return;
  }

  categories.forEach(cat => {
    const row = document.createElement("div");
    row.className = "category-legend-item";
    row.innerHTML = `
      <div class="category-item-left">
        <span class="category-bullet" style="background-color: ${cat.color};"></span>
        <span class="category-name">${cat.category}</span>
      </div>
      <div class="category-item-right">
        <span class="category-val">${formatAmount(cat.amount)}</span>
        <span class="category-pct">${cat.percentage}%</span>
      </div>
    `;
    container.appendChild(row);
  });
}

// Fetch and render transactions table
async function fetchTransactions() {
  if (isStaticHost) {
    const all = getClientTransactions();
    let filtered = all.filter(t => t.date && t.date.startsWith(currentMonth));
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      filtered = filtered.filter(t => 
        (t.description && t.description.toLowerCase().includes(q)) ||
        (t.category && t.category.toLowerCase().includes(q))
      );
    }
    filtered.sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id);

    // Compute running balance
    const chrono = [...all].sort((a, b) => a.date.localeCompare(b.date) || a.id - b.id);
    const balMap = {};
    let run = 0;
    chrono.forEach(t => {
      run += t.type === "credit" ? parseFloat(t.amount) : -parseFloat(t.amount);
      balMap[t.id] = run;
    });

    const total = filtered.length;
    const start = (currentPage - 1) * pageLimit;
    const paged = filtered.slice(start, start + pageLimit).map(t => ({
      ...t,
      balance_after: balMap[t.id] || 0
    }));

    renderTransactionsTable(paged);
    renderPagination({
      page: currentPage,
      limit: pageLimit,
      total_count: total,
      total_pages: Math.max(1, Math.ceil(total / pageLimit)),
      has_next: currentPage < Math.ceil(total / pageLimit),
      has_prev: currentPage > 1
    });
    return;
  }

  try {
    let url = `/api/transactions?month=${currentMonth}&page=${currentPage}&limit=${pageLimit}`;
    if (searchQuery) {
      url += `&search=${encodeURIComponent(searchQuery)}`;
    }
    const res = await fetch(url);
    if (!res.ok) throw new Error("Failed to load transactions");
    const data = await res.json();

    renderTransactionsTable(data.transactions);
    renderPagination(data.pagination);
  } catch (err) {
    console.error("fetchTransactions error:", err);
  }
}

// Render Transactions Table rows
function renderTransactionsTable(transactions) {
  const tbody = document.getElementById("transactions-tbody");
  tbody.innerHTML = "";

  if (!transactions || transactions.length === 0) {
    tbody.innerHTML = `<tr class="tx-empty-row"><td colspan="8" style="text-align:center; padding:30px; color:#94a3b8;">No transactions found for this period. Click <b>+ Add Transaction</b> to record one!</td></tr>`;
    return;
  }

  transactions.forEach(tx => {
    const tr = document.createElement("tr");
    const catStyle = CATEGORY_STYLES[tx.category] || { bg: "#f1f5f9", text: "#475569" };
    const methodIcon = METHOD_ICONS[tx.payment_method] || METHOD_ICONS["UPI"];

    const acct = tx.account_type || "Bank";
    const acctBadge = acct === "Wallet" 
      ? `<span class="tx-account-badge wallet">👛 Wallet</span>` 
      : `<span class="tx-account-badge bank">🏦 Bank</span>`;

    const isDebit = tx.type === "debit";
    const amountSign = isDebit ? "- " : "+ ";
    const amountClass = isDebit ? "debit" : "credit";

    tr.innerHTML = `
      <td class="tx-date">${formatDateDisplay(tx.date)}</td>
      <td class="tx-desc">
        <div style="font-weight:700; color:#1e293b;">${escapeHtml(tx.description)}</div>
        <div style="display:flex; align-items:center; gap:6px; margin-top:3px; flex-wrap:wrap;">
          <span class="tx-category-badge" style="background-color: ${catStyle.bg}; color: ${catStyle.text}; font-size:11px; padding:2px 8px;">
            ${escapeHtml(tx.category)}
          </span>
          ${tx.notes ? `<span style="font-size:11px; color:#64748b; font-style:italic;">• ${escapeHtml(tx.notes)}</span>` : ''}
        </div>
      </td>
      <td class="tx-cat-col">
        <span class="tx-category-badge" style="background-color: ${catStyle.bg}; color: ${catStyle.text};">
          ${escapeHtml(tx.category)}
        </span>
      </td>
      <td class="tx-acct-col">${acctBadge}</td>
      <td class="tx-method-col">
        <div class="tx-type-cell">
          <span class="tx-type-icon">${methodIcon}</span>
          <span>${tx.payment_method}</span>
        </div>
      </td>
      <td class="tx-amount-col">
        <span class="tx-amount ${amountClass}">
          ${amountSign}${formatAmount(Math.abs(tx.amount))}
        </span>
      </td>
      <td class="tx-balance ${Number(tx.balance_after) < 0 ? 'negative' : ''}">${formatAmount(tx.balance_after)}</td>
      <td class="tx-actions-col">
        <div class="tx-row-actions">
          <button class="icon-action-btn" title="Edit" onclick="editTransaction(${JSON.stringify(tx).replace(/"/g, '&quot;')})">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
              <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
            </svg>
          </button>
          <button class="icon-action-btn delete" title="Delete" onclick="deleteTransaction(${tx.id})">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="3 6 5 6 21 6"/>
              <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
            </svg>
          </button>
        </div>
      </td>
    `;
    tbody.appendChild(tr);
  });
}

// Render Pagination Controls
function renderPagination(pagination) {
  const infoEl = document.getElementById("pagination-info");
  const buttonsEl = document.getElementById("pagination-buttons");

  if (!pagination || pagination.total_count === 0) {
    infoEl.textContent = "Showing 0 transactions";
    buttonsEl.innerHTML = "";
    return;
  }

  const start = (pagination.page - 1) * pagination.limit + 1;
  const end = Math.min(pagination.page * pagination.limit, pagination.total_count);
  infoEl.textContent = `Showing ${start} – ${end} of ${pagination.total_count} transactions`;

  buttonsEl.innerHTML = "";

  const prevBtn = document.createElement("button");
  prevBtn.className = "page-btn";
  prevBtn.innerHTML = "‹";
  prevBtn.disabled = !pagination.has_prev;
  prevBtn.onclick = () => {
    if (currentPage > 1) {
      currentPage--;
      fetchTransactions();
    }
  };
  buttonsEl.appendChild(prevBtn);

  for (let i = 1; i <= pagination.total_pages; i++) {
    const pageBtn = document.createElement("button");
    pageBtn.className = `page-btn ${i === pagination.page ? "active" : ""}`;
    pageBtn.textContent = i;
    pageBtn.onclick = () => {
      currentPage = i;
      fetchTransactions();
    };
    buttonsEl.appendChild(pageBtn);
  }

  const nextBtn = document.createElement("button");
  nextBtn.className = "page-btn";
  nextBtn.innerHTML = "›";
  nextBtn.disabled = !pagination.has_next;
  nextBtn.onclick = () => {
    if (currentPage < pagination.total_pages) {
      currentPage++;
      fetchTransactions();
    }
  };
  buttonsEl.appendChild(nextBtn);
}

// Search debounce
let searchTimer = null;
function handleSearch(val) {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchQuery = val.trim();
    currentPage = 1;
    fetchTransactions();
  }, 250);
}

// Categories loader & helper
async function loadCategories() {
  if (isStaticHost) {
    const key = currentUser ? `expense_categories_${currentUser.username.toLowerCase()}` : "expense_categories";
    const stored = localStorage.getItem(key);
    userCategories = stored ? JSON.parse(stored) : [...DEFAULT_CATEGORIES];
    if (!userCategories.some(c => c.name.toLowerCase() === "money back by friend")) {
      userCategories.splice(1, 0, { id: Date.now(), name: "Money back by friend", type: "income", color: "#06b6d4", icon: "users" });
      localStorage.setItem(key, JSON.stringify(userCategories));
    }
    if (!stored) localStorage.setItem(key, JSON.stringify(userCategories));
    renderCategoriesManagement();
    return;
  }

  try {
    const res = await fetch("/api/categories");
    const data = await res.json();
    userCategories = data.categories || [];
    renderCategoriesManagement();
  } catch (err) {
    const key = currentUser ? `expense_categories_${currentUser.username.toLowerCase()}` : "expense_categories";
    const stored = localStorage.getItem(key);
    userCategories = stored ? JSON.parse(stored) : [...DEFAULT_CATEGORIES];
    if (!userCategories.some(c => c.name.toLowerCase() === "money back by friend")) {
      userCategories.splice(1, 0, { id: Date.now(), name: "Money back by friend", type: "income", color: "#06b6d4", icon: "users" });
      localStorage.setItem(key, JSON.stringify(userCategories));
    }
    renderCategoriesManagement();
  }
}

function selectAccountType(type) {
  const input = document.getElementById("tx-account-type");
  if (input) input.value = type;

  const bankBtn = document.getElementById("acc-opt-bank");
  const walletBtn = document.getElementById("acc-opt-wallet");
  if (bankBtn) bankBtn.classList.toggle("active", type === "Bank");
  if (walletBtn) walletBtn.classList.toggle("active", type === "Wallet");
}

function adjustCategoriesForType() {
  const type = document.getElementById("tx-type").value;
  const catSelect = document.getElementById("tx-category");
  catSelect.innerHTML = "";

  const filtered = userCategories.filter(c => c.type === (type === "credit" ? "income" : "expense"));
  
  if (filtered.length === 0) {
    const opt = document.createElement("option");
    opt.value = type === "credit" ? "Money given by parents" : "Other Expenses";
    opt.textContent = opt.value;
    catSelect.appendChild(opt);
  } else {
    filtered.forEach(cat => {
      const opt = document.createElement("option");
      opt.value = cat.name;
      opt.textContent = cat.name;
      catSelect.appendChild(opt);
    });

    if (type === "credit") {
      const parentsOpt = filtered.find(c => c.name.toLowerCase().includes("parents"));
      if (parentsOpt) {
        catSelect.value = parentsOpt.name;
      }
    }
  }

  const acctLabel = document.getElementById("account-selector-label");
  if (acctLabel) {
    acctLabel.firstElementChild.textContent = type === "credit" ? "Deposit Into (Account)" : "Paid From (Account)";
  }
}

function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add("open");
}

function closeModal(id) {
  if (id === "auth-modal" && !currentUser) {
    showToast("Please sign in or create an account to access the dashboard!", "error");
    return;
  }
  const el = document.getElementById(id);
  if (el) el.classList.remove("open");
}

function toggleProfileDropdown() {
  const dd = document.getElementById("profile-dropdown");
  if (dd) dd.classList.toggle("open");
}

function openAddTransactionModal(defaultType = 'debit') {
  const isIncome = defaultType === 'credit';
  document.getElementById("modal-tx-title").textContent = isIncome ? "Add Income" : "Add Expense";
  document.getElementById("tx-edit-id").value = "";
  document.getElementById("tx-type").value = defaultType;
  document.getElementById("tx-amount").value = "";
  document.getElementById("tx-desc").value = isIncome ? "Pocket money / Allowance" : "";
  document.getElementById("tx-notes").value = "";
  document.getElementById("tx-date").value = selectedDate || new Date().toISOString().split("T")[0];
  document.getElementById("tx-submit-btn").textContent = isIncome ? "Add Income" : "Add Expense";
  
  selectAccountType("Bank");
  adjustCategoriesForType();
  openModal("transaction-modal");
}

function editTransaction(tx) {
  document.getElementById("modal-tx-title").textContent = "Edit Transaction";
  document.getElementById("tx-edit-id").value = tx.id;
  document.getElementById("tx-type").value = tx.type;
  document.getElementById("tx-amount").value = tx.amount;
  document.getElementById("tx-desc").value = tx.description;
  document.getElementById("tx-date").value = tx.date;
  document.getElementById("tx-method").value = tx.payment_method;
  document.getElementById("tx-notes").value = tx.notes || "";
  document.getElementById("tx-submit-btn").textContent = "Update Transaction";

  selectAccountType(tx.account_type || "Bank");
  adjustCategoriesForType();
  document.getElementById("tx-category").value = tx.category;

  openModal("transaction-modal");
}

async function saveTransaction(e) {
  e.preventDefault();
  const editId = document.getElementById("tx-edit-id").value;
  const payload = {
    type: document.getElementById("tx-type").value,
    account_type: document.getElementById("tx-account-type").value || "Bank",
    amount: parseFloat(document.getElementById("tx-amount").value),
    description: document.getElementById("tx-desc").value.trim(),
    category: document.getElementById("tx-category").value,
    payment_method: document.getElementById("tx-method").value,
    date: document.getElementById("tx-date").value,
    notes: document.getElementById("tx-notes").value.trim()
  };

  if (isStaticHost) {
    const list = getClientTransactions();
    if (editId) {
      const idx = list.findIndex(t => t.id == editId);
      if (idx !== -1) {
        list[idx] = { ...list[idx], ...payload };
      }
    } else {
      payload.id = Date.now();
      list.push(payload);
    }
    saveClientTransactions(list);
    closeModal("transaction-modal");
    showToast("Transaction saved successfully!", "success");
    loadDashboard();
    return;
  }

  try {
    const url = editId ? `/api/transactions/${editId}` : "/api/transactions";
    const method = editId ? "PUT" : "POST";
    const res = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Save failed");

    closeModal("transaction-modal");
    showToast(data.message || "Transaction saved successfully!", "success");
    
    const txMonth = payload.date.substring(0, 7);
    if (txMonth !== currentMonth) {
      currentMonth = txMonth;
    }
    selectedDate = payload.date;
    loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function deleteTransaction(id) {
  if (!confirm("Are you sure you want to delete this transaction?")) return;
  if (isStaticHost) {
    const list = getClientTransactions().filter(t => t.id != id);
    saveClientTransactions(list);
    showToast("Transaction deleted", "success");
    loadDashboard();
    return;
  }

  try {
    const res = await fetch(`/api/transactions/${id}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Delete failed");
    showToast("Transaction deleted", "success");
    loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

// Categories Management
function openCategoriesModal() {
  renderCategoriesManagement();
  openModal("categories-modal");
}

function renderCategoriesManagement() {
  const box = document.getElementById("categories-list-box");
  if (!box) return;
  box.innerHTML = "";

  userCategories.forEach(cat => {
    const item = document.createElement("div");
    item.style.cssText = "display: flex; justify-content: space-between; align-items: center; padding: 6px 10px; background: #f8fafc; border-radius: 8px; border: 1px solid #e2e8f0; font-size: 13px;";
    item.innerHTML = `
      <div style="display:flex; align-items:center; gap:8px;">
        <span style="width:12px; height:12px; border-radius:50%; background:${cat.color}"></span>
        <span style="font-weight:600;">${cat.name}</span>
        <span style="color:#64748b; font-size:11.5px;">(${cat.type})</span>
      </div>
      <button class="icon-action-btn delete" onclick="deleteCategory(${cat.id})">&times;</button>
    `;
    box.appendChild(item);
  });
}

async function addCategory(e) {
  e.preventDefault();
  const name = document.getElementById("new-cat-name").value.trim();
  const color = document.getElementById("new-cat-color").value;
  const type = document.getElementById("new-cat-type").value;

  if (isStaticHost) {
    const newCat = { id: Date.now(), name, color, type };
    userCategories.push(newCat);
    const key = currentUser ? `expense_categories_${currentUser.username.toLowerCase()}` : "expense_categories";
    localStorage.setItem(key, JSON.stringify(userCategories));
    document.getElementById("new-cat-name").value = "";
    showToast("Category added!", "success");
    renderCategoriesManagement();
    adjustCategoriesForType();
    return;
  }

  try {
    const res = await fetch("/api/categories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, color, type })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to add category");

    document.getElementById("new-cat-name").value = "";
    showToast("Category added!", "success");
    await loadCategories();
    adjustCategoriesForType();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function deleteCategory(id) {
  if (isStaticHost) {
    userCategories = userCategories.filter(c => c.id != id);
    const key = currentUser ? `expense_categories_${currentUser.username.toLowerCase()}` : "expense_categories";
    localStorage.setItem(key, JSON.stringify(userCategories));
    showToast("Category deleted", "success");
    renderCategoriesManagement();
    adjustCategoriesForType();
    return;
  }

  try {
    const res = await fetch(`/api/categories/${id}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to delete");
    showToast("Category deleted", "success");
    await loadCategories();
    adjustCategoriesForType();
  } catch (err) {
    showToast(err.message, "error");
  }
}

// Settings & Profile
function openSettingsModal() {
  updateUserUI();
  openModal("settings-modal");
}

async function saveSettings(e) {
  e.preventDefault();
  const full_name = document.getElementById("settings-name").value.trim();
  const mobile_number = (document.getElementById("settings-mobile")?.value || "").replace(/[^\d+]/g, "").trim();
  const currency = document.getElementById("settings-currency").value;
  const newPassword = document.getElementById("settings-new-password")?.value || "";
  const two_factor_enabled = document.getElementById("settings-2fa") ? document.getElementById("settings-2fa").checked : true;

  if (mobile_number) {
    const digits = mobile_number.replace(/\D/g, "");
    if (digits.length < 10 || digits.length > 15) {
      showToast("Please enter a valid 10 to 15 digit mobile number.", "error");
      return;
    }
  }
  if (newPassword && newPassword.length < 6) {
    showToast("New password must be at least 6 characters.", "error");
    return;
  }

  if (isStaticHost) {
    if (newPassword) {
      await storeClientPasswordInHashTable(currentUser.username, newPassword);
    }
    const users = getRegisteredUsers().map(u => {
      if (u.username.toLowerCase() === currentUser.username.toLowerCase()) {
        return { ...u, full_name, mobile_number, currency, two_factor_enabled };
      }
      return u;
    });
    saveRegisteredUsers(users);
    currentUser = { ...currentUser, full_name, mobile_number, currency, two_factor_enabled };
    localStorage.setItem("expense_user", JSON.stringify(currentUser));
    updateUserUI();
    closeModal("settings-modal");
    showToast("Profile & security settings updated!", "success");
    loadDashboard();
    return;
  }

  try {
    const payload = { full_name, currency, mobile_number, two_factor_enabled };
    if (newPassword) payload.password = newPassword;

    const res = await fetch("/api/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to update profile");

    currentUser = data.user;
    updateUserUI();
    closeModal("settings-modal");
    showToast("Profile & security settings updated!", "success");
    loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

// PDF Statement Export for Range of Dates
function openExportPdfModal() {
  const [yr, mo] = currentMonth.split("-").map(Number);
  const startDate = `${currentMonth}-01`;
  const lastDay = new Date(yr, mo, 0).getDate();
  const endDate = `${currentMonth}-${String(lastDay).padStart(2, "0")}`;

  const startInput = document.getElementById("pdf-start-date");
  const endInput = document.getElementById("pdf-end-date");
  if (startInput) startInput.value = startDate;
  if (endInput) endInput.value = endDate;

  document.querySelectorAll(".preset-pill").forEach(p => p.classList.remove("active"));
  const firstPreset = document.querySelector(".preset-pill");
  if (firstPreset) firstPreset.classList.add("active");

  openModal("export-pdf-modal");
}

function openStatementsModal() {
  openExportPdfModal();
}

function openMonthPicker() {
  openExportPdfModal();
}

function setPdfPresetRange(preset, el) {
  document.querySelectorAll(".preset-pill").forEach(p => p.classList.remove("active"));
  if (el) el.classList.add("active");

  const startInput = document.getElementById("pdf-start-date");
  const endInput = document.getElementById("pdf-end-date");
  const today = new Date();
  const todayStr = today.toISOString().split("T")[0];

  if (preset === "this_month") {
    const [yr, mo] = currentMonth.split("-").map(Number);
    const lastDay = new Date(yr, mo, 0).getDate();
    startInput.value = `${currentMonth}-01`;
    endInput.value = `${currentMonth}-${String(lastDay).padStart(2, "0")}`;
  } else if (preset === "last_30_days") {
    const past30 = new Date(today);
    past30.setDate(today.getDate() - 30);
    startInput.value = past30.toISOString().split("T")[0];
    endInput.value = todayStr;
  } else if (preset === "last_3_months") {
    const past90 = new Date(today);
    past90.setMonth(today.getMonth() - 3);
    startInput.value = past90.toISOString().split("T")[0];
    endInput.value = todayStr;
  } else if (preset === "year_2026") {
    startInput.value = "2026-01-01";
    endInput.value = "2026-12-31";
  } else if (preset === "all") {
    startInput.value = "2025-01-01";
    endInput.value = "2027-12-31";
  }
}

function onCustomDateRangeChange() {
  document.querySelectorAll(".preset-pill").forEach(p => p.classList.remove("active"));
}

function getValidatedDateRange() {
  const startDate = document.getElementById("pdf-start-date").value;
  const endDate = document.getElementById("pdf-end-date").value;

  if (!startDate || !endDate) {
    showToast("Please select both Start and End dates", "error");
    return null;
  }
  if (startDate > endDate) {
    showToast("Start date cannot be after End date", "error");
    return null;
  }
  return { startDate, endDate };
}

function downloadPdfStatement() {
  const range = getValidatedDateRange();
  if (!range) return;

  if (isStaticHost) {
    // Generate clean printable PDF view in new window on static host
    generateClientPdfView(range.startDate, range.endDate);
    closeModal("export-pdf-modal");
    return;
  }

  const url = `/api/export/pdf?start_date=${range.startDate}&end_date=${range.endDate}`;
  showToast("Generating PDF Statement...", "success");
  
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", `Expense_Statement_${range.startDate}_to_${range.endDate}.pdf`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);

  setTimeout(() => {
    closeModal("export-pdf-modal");
  }, 600);
}

function previewPdfStatement() {
  const range = getValidatedDateRange();
  if (!range) return;

  if (isStaticHost) {
    generateClientPdfView(range.startDate, range.endDate);
    return;
  }

  const url = `/api/export/pdf?start_date=${range.startDate}&end_date=${range.endDate}&inline=1`;
  window.open(url, "_blank");
}

function generateClientPdfView(start, end) {
  const allTxs = getClientTransactions();
  const filtered = allTxs.filter(t => t.date >= start && t.date <= end).sort((a,b) => a.date.localeCompare(b.date));
  
  let openWallet = 0, openBank = 0;
  allTxs.filter(t => t.date < start).forEach(t => {
    const amt = parseFloat(t.amount) || 0;
    const sign = t.type === 'credit' ? 1 : -1;
    if (t.account_type === 'Wallet') openWallet += sign * amt; else openBank += sign * amt;
  });

  let crWallet = 0, crBank = 0, drWallet = 0, drBank = 0;
  filtered.forEach(t => {
    const amt = parseFloat(t.amount) || 0;
    if (t.type === 'credit') {
      if (t.account_type === 'Wallet') crWallet += amt; else crBank += amt;
    } else {
      if (t.account_type === 'Wallet') drWallet += amt; else drBank += amt;
    }
  });

  const curr = currentUser.currency || "₹";
  const fmtP = v => {
    const n = Number(v) || 0;
    return n < 0 ? `- ${curr} ${Math.abs(n).toLocaleString()}` : `${curr} ${n.toLocaleString()}`;
  };
  const closeTot = openWallet + openBank + (crWallet + crBank) - (drWallet + drBank);
  const closeWal = openWallet + crWallet - drWallet;
  const closeBnk = openBank + crBank - drBank;

  const w = window.open("", "_blank");
  w.document.write(`
    <html>
      <head>
        <title>Expense Statement - ${start} to ${end}</title>
        <style>
          body { font-family: system-ui, sans-serif; padding: 30px; color: #1e293b; max-width: 900px; margin: auto; }
          .header { border-bottom: 2px solid #5c4ce6; padding-bottom: 15px; margin-bottom: 20px; }
          .title { font-size: 22px; font-weight: 800; color: #171836; }
          .cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 20px 0; }
          .card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; }
          .card-title { font-size: 11px; font-weight: 700; color: #64748b; margin-bottom: 4px; }
          .card-val { font-size: 16px; font-weight: 800; }
          .card-sub { font-size: 11px; color: #64748b; margin-top: 4px; }
          table { width: 100%; border-collapse: collapse; margin-top: 15px; font-size: 12.5px; }
          th { background: #171836; color: #fff; padding: 8px 10px; text-align: left; }
          td { padding: 8px 10px; border-bottom: 1px solid #e2e8f0; }
          tr:nth-child(even) { background: #f8fafc; }
          .print-btn { background: #5c4ce6; color: #fff; padding: 10px 18px; border: none; border-radius: 8px; cursor: pointer; font-weight: bold; margin-bottom: 20px; }
          @media print { .print-btn { display: none; } body { padding: 0; } }
        </style>
      </head>
      <body>
        <button class="print-btn" onclick="window.print()">🖨️ Print / Save as PDF</button>
        <div class="header">
          <div class="title">MY EXPENSE TRACKER • FINANCIAL STATEMENT</div>
          <p style="color:#64748b; font-size:13px; margin-top:4px;">Account: <b>${currentUser.full_name}</b> | Range: <b>${start} to ${end}</b></p>
        </div>
        <div class="cards">
          <div class="card">
            <div class="card-title">OPENING BALANCE</div>
            <div class="card-val">${fmtP(openWallet + openBank)}</div>
            <div class="card-sub">👛 ${fmtP(openWallet)}<br>🏦 ${fmtP(openBank)}</div>
          </div>
          <div class="card">
            <div class="card-title" style="color:#059669;">TOTAL CREDIT (+)</div>
            <div class="card-val" style="color:#059669;">+${curr} ${(crWallet + crBank).toLocaleString()}</div>
            <div class="card-sub">👛 +${curr} ${crWallet.toLocaleString()}<br>🏦 +${curr} ${crBank.toLocaleString()}</div>
          </div>
          <div class="card">
            <div class="card-title" style="color:#dc2626;">TOTAL DEBIT (−)</div>
            <div class="card-val" style="color:#dc2626;">−${curr} ${(drWallet + drBank).toLocaleString()}</div>
            <div class="card-sub">👛 −${curr} ${drWallet.toLocaleString()}<br>🏦 −${curr} ${drBank.toLocaleString()}</div>
          </div>
          <div class="card" style="${closeTot < 0 ? 'background:#fff1f2; border-color:#fecdd3;' : ''}">
            <div class="card-title" style="color:${closeTot < 0 ? '#e11d48' : '#4f3ee0'};">CLOSING BALANCE</div>
            <div class="card-val" style="color:${closeTot < 0 ? '#e11d48' : '#4f3ee0'};">${fmtP(closeTot)}</div>
            <div class="card-sub">👛 ${fmtP(closeWal)}<br>🏦 ${fmtP(closeBnk)}</div>
          </div>
        </div>
        <table>
          <thead>
            <tr><th>Date</th><th>Description</th><th>Category</th><th>Account</th><th>Method</th><th>Amount</th></tr>
          </thead>
          <tbody>
            ${filtered.map(t => `
              <tr>
                <td>${t.date}</td>
                <td>
                  <div style="font-weight:700; color:#171836;">${escapeHtml(t.description)}</div>
                  <div style="margin-top:2px;">
                    <span style="font-size:11px; color:#5c4ce6; background:#ede9fe; padding:2px 8px; border-radius:10px; font-weight:600;">Category: ${escapeHtml(t.category)}</span>
                    ${t.notes ? `<span style="font-size:11px; color:#64748b; font-style:italic; margin-left:6px;">(${escapeHtml(t.notes)})</span>` : ''}
                  </div>
                </td>
                <td><span style="background:#f1f5f9; color:#475569; padding:3px 8px; border-radius:12px; font-size:11.5px; font-weight:600;">${escapeHtml(t.category)}</span></td>
                <td>${t.account_type === 'Wallet' ? '👛 Wallet' : '🏦 Bank'}</td>
                <td>${t.payment_method}</td>
                <td style="color:${t.type === 'credit' ? '#059669' : '#dc2626'}; font-weight:bold;">
                  ${t.type === 'credit' ? '+' : '−'} ${curr} ${parseFloat(t.amount).toLocaleString()}
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </body>
    </html>
  `);
  w.document.close();
}

// Auth Handlers (Encrypted Hash Table + 2-Factor Same OTP on Email & Mobile)
function maskEmailClient(email) {
  if (!email || !email.includes("@")) return "***";
  const [local, domain] = email.split("@");
  if (local.length <= 2) return `${local[0] || "*"}*@${domain}`;
  return `${local.slice(0, 2)}${"*".repeat(Math.max(2, local.length - 2))}@${domain}`;
}

function maskMobileClient(mobile) {
  if (!mobile) return "Not registered";
  const clean = mobile.replace(/\s+/g, "");
  if (clean.length <= 4) return "*".repeat(clean.length);
  return "*".repeat(clean.length - 4) + clean.slice(-4);
}

function generateSixDigitOtp() {
  if (window.crypto && window.crypto.getRandomValues) {
    const arr = new Uint32Array(1);
    window.crypto.getRandomValues(arr);
    return String(100000 + (arr[0] % 900000));
  }
  return String(Math.floor(100000 + Math.random() * 900000));
}

function startOtpCountdown(seconds = 300) {
  if (otpTimerInterval) clearInterval(otpTimerInterval);
  let remaining = seconds;
  const timerEl = document.getElementById("otp-timer");
  const updateDisplay = () => {
    if (!timerEl) return;
    const mins = String(Math.floor(remaining / 60)).padStart(2, "0");
    const secs = String(remaining % 60).padStart(2, "0");
    timerEl.textContent = remaining > 0 ? `${mins}:${secs}` : "Expired";
    timerEl.style.color = remaining <= 30 ? "#dc2626" : "#5c4ce6";
  };
  updateDisplay();
  otpTimerInterval = setInterval(() => {
    remaining -= 1;
    updateDisplay();
    if (remaining <= 0) {
      clearInterval(otpTimerInterval);
      otpTimerInterval = null;
    }
  }, 1000);
}

function showOtpVerificationStep(payload) {
  const tabsBar = document.getElementById("auth-tabs-bar");
  const loginForm = document.getElementById("login-form");
  const regForm = document.getElementById("register-form");
  const otpForm = document.getElementById("otp-verify-form");

  if (tabsBar) tabsBar.style.display = "none";
  if (loginForm) loginForm.style.display = "none";
  if (regForm) regForm.style.display = "none";
  if (otpForm) otpForm.style.display = "block";

  const maskedEmailEl = document.getElementById("otp-masked-email");
  const maskedMobileEl = document.getElementById("otp-masked-mobile");
  if (maskedEmailEl) maskedEmailEl.textContent = payload.masked_email || "--";
  if (maskedMobileEl) maskedMobileEl.textContent = payload.masked_mobile || "Not registered";

  const simBox = document.getElementById("otp-simulated-box");
  if (simBox) {
    if (payload.simulated_otp) {
      simBox.style.display = "block";
      simBox.innerHTML = `<b>Simulated Dual-Channel OTP:</b> <span style="font-size:15px; letter-spacing:3px; color:#047857; font-weight:800;">${escapeHtml(payload.simulated_otp)}</span><br><span style="font-size:11px; color:#065f46;">Same OTP dispatched for Email &amp; Mobile verification (no live SMS/SMTP gateway active here).</span>`;
    } else {
      simBox.style.display = "none";
      simBox.innerHTML = "";
    }
  }

  const otpInput = document.getElementById("otp-input");
  if (otpInput) {
    otpInput.value = "";
    setTimeout(() => otpInput.focus(), 60);
  }
  startOtpCountdown(payload.expires_in_seconds || 300);
}

function cancelOtpStep() {
  pendingOtpChallenge = null;
  if (otpTimerInterval) {
    clearInterval(otpTimerInterval);
    otpTimerInterval = null;
  }
  const tabsBar = document.getElementById("auth-tabs-bar");
  const otpForm = document.getElementById("otp-verify-form");
  if (tabsBar) tabsBar.style.display = "flex";
  if (otpForm) otpForm.style.display = "none";
  switchAuthTab("login");
}

function switchAuthTab(tab) {
  const tabsBar = document.getElementById("auth-tabs-bar");
  const otpForm = document.getElementById("otp-verify-form");
  if (tabsBar) tabsBar.style.display = "flex";
  if (otpForm) otpForm.style.display = "none";
  document.getElementById("tab-login").classList.toggle("active", tab === "login");
  document.getElementById("tab-register").classList.toggle("active", tab === "register");
  document.getElementById("login-form").style.display = tab === "login" ? "block" : "none";
  document.getElementById("register-form").style.display = tab === "register" ? "block" : "none";
}

async function completeLoginSuccess(userObj, welcomeMsg) {
  pendingOtpChallenge = null;
  if (otpTimerInterval) {
    clearInterval(otpTimerInterval);
    otpTimerInterval = null;
  }
  const tabsBar = document.getElementById("auth-tabs-bar");
  const otpForm = document.getElementById("otp-verify-form");
  if (tabsBar) tabsBar.style.display = "flex";
  if (otpForm) otpForm.style.display = "none";

  currentUser = {
    id: userObj.id,
    username: userObj.username,
    full_name: userObj.full_name,
    email: userObj.email,
    mobile_number: userObj.mobile_number || "",
    currency: userObj.currency || "₹",
    two_factor_enabled: userObj.two_factor_enabled !== false
  };
  if (isStaticHost) {
    localStorage.setItem("expense_user", JSON.stringify(currentUser));
  }
  updateUserUI();
  const modal = document.getElementById("auth-modal");
  if (modal) modal.classList.remove("open");
  showToast(welcomeMsg || `Welcome back, ${currentUser.full_name}!`, "success");
  await loadCategories();
  loadDashboard();
}

async function handleLogin(e) {
  e.preventDefault();
  const identifier = document.getElementById("login-identifier").value.trim();
  const password = document.getElementById("login-password").value;

  if (isStaticHost) {
    const users = getRegisteredUsers();
    const foundUser = users.find(u => 
      u.username.toLowerCase() === identifier.toLowerCase() || 
      u.email.toLowerCase() === identifier.toLowerCase()
    );

    if (!foundUser) {
      showToast("Account not found! Please check your username/email or click 'Create Account'.", "error");
      return;
    }

    const passwordMatches = await verifyClientPasswordFromHashTable(foundUser, password);
    if (!passwordMatches) {
      showToast("Incorrect password! Please try again.", "error");
      return;
    }

    if (foundUser.two_factor_enabled === false) {
      await completeLoginSuccess(foundUser, `Welcome back, ${foundUser.full_name}!`);
      return;
    }

    // Step 2: Generate same 6-digit OTP for Email & Mobile verification
    const otpCode = generateSixDigitOtp();
    const challengeId = randomHex(16);
    const otpHash = await sha256Hex(`${challengeId}:${otpCode}`);
    pendingOtpChallenge = {
      mode: "static",
      challenge_id: challengeId,
      otp_hash: otpHash,
      expires_at: Date.now() + 5 * 60 * 1000,
      attempts: 0,
      user: foundUser
    };

    showOtpVerificationStep({
      masked_email: maskEmailClient(foundUser.email),
      masked_mobile: maskMobileClient(foundUser.mobile_number),
      expires_in_seconds: 300,
      simulated_otp: otpCode
    });
    showToast("Same 6-digit OTP generated for Email & Mobile!", "success");
    return;
  }

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier, password })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Login failed");

    if (data.requires_2fa) {
      pendingOtpChallenge = {
        mode: "server",
        challenge_id: data.challenge_id
      };
      showOtpVerificationStep(data);
      showToast(data.message || "Same 6-digit OTP sent to Email & Mobile!", "success");
      return;
    }

    await completeLoginSuccess(data.user, `Welcome back, ${data.user.full_name}!`);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleVerifyOtp(e) {
  e.preventDefault();
  if (!pendingOtpChallenge) {
    showToast("OTP session expired. Please sign in again.", "error");
    cancelOtpStep();
    return;
  }

  const otp = (document.getElementById("otp-input")?.value || "").replace(/\D/g, "").trim();
  if (otp.length !== 6) {
    showToast("Please enter the 6-digit OTP.", "error");
    return;
  }

  if (pendingOtpChallenge.mode === "static") {
    if (Date.now() > pendingOtpChallenge.expires_at) {
      showToast("OTP expired! Click 'Resend Same OTP' for a new code.", "error");
      return;
    }
    if (pendingOtpChallenge.attempts >= 5) {
      showToast("Too many wrong OTP attempts. Please sign in again.", "error");
      cancelOtpStep();
      return;
    }
    const candidateHash = await sha256Hex(`${pendingOtpChallenge.challenge_id}:${otp}`);
    if (candidateHash !== pendingOtpChallenge.otp_hash) {
      pendingOtpChallenge.attempts += 1;
      const left = 5 - pendingOtpChallenge.attempts;
      showToast(`Invalid OTP. ${left} attempt(s) left.`, "error");
      return;
    }
    const verifiedUser = pendingOtpChallenge.user;
    await completeLoginSuccess(verifiedUser, `2FA verified! Welcome, ${verifiedUser.full_name}!`);
    return;
  }

  try {
    const res = await fetch("/api/auth/verify-otp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ challenge_id: pendingOtpChallenge.challenge_id, otp })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "OTP verification failed");

    await completeLoginSuccess(data.user, `2FA verified! Welcome, ${data.user.full_name}!`);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleResendOtp() {
  if (!pendingOtpChallenge) {
    cancelOtpStep();
    return;
  }

  if (pendingOtpChallenge.mode === "static") {
    const u = pendingOtpChallenge.user;
    const otpCode = generateSixDigitOtp();
    const challengeId = randomHex(16);
    const otpHash = await sha256Hex(`${challengeId}:${otpCode}`);
    pendingOtpChallenge = {
      mode: "static",
      challenge_id: challengeId,
      otp_hash: otpHash,
      expires_at: Date.now() + 5 * 60 * 1000,
      attempts: 0,
      user: u
    };
    showOtpVerificationStep({
      masked_email: maskEmailClient(u.email),
      masked_mobile: maskMobileClient(u.mobile_number),
      expires_in_seconds: 300,
      simulated_otp: otpCode
    });
    showToast("New 6-digit OTP resent to Email & Mobile!", "success");
    return;
  }

  try {
    const res = await fetch("/api/auth/resend-otp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ challenge_id: pendingOtpChallenge.challenge_id })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Could not resend OTP");

    pendingOtpChallenge.challenge_id = data.challenge_id;
    showOtpVerificationStep(data);
    showToast(data.message || "Same OTP resent to Email & Mobile!", "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleRegister(e) {
  e.preventDefault();
  const full_name = document.getElementById("reg-name").value.trim();
  const username = document.getElementById("reg-username").value.trim();
  const email = document.getElementById("reg-email").value.trim();
  const mobile_number = (document.getElementById("reg-mobile")?.value || "").replace(/[^\d+]/g, "").trim();
  const password = document.getElementById("reg-password").value;
  const currency = document.getElementById("reg-currency").value;

  const mobileDigits = mobile_number.replace(/\D/g, "");
  if (mobileDigits.length < 10 || mobileDigits.length > 15) {
    showToast("Please enter a valid 10 to 15 digit mobile number.", "error");
    return;
  }
  if (!password || password.length < 6) {
    showToast("Password must be at least 6 characters.", "error");
    return;
  }

  if (isStaticHost) {
    const users = getRegisteredUsers();
    const exists = users.find(u => 
      u.username.toLowerCase() === username.toLowerCase() || 
      u.email.toLowerCase() === email.toLowerCase() ||
      (u.mobile_number && u.mobile_number === mobile_number)
    );
    if (exists) {
      showToast("Account with this username, email, or mobile already exists! Please Sign In.", "error");
      return;
    }

    // Store encrypted salted PBKDF2-HMAC-SHA256 hash inside hash table (no plain password stored!)
    const hashKey = await storeClientPasswordInHashTable(username, password);
    const newUser = {
      id: Date.now(),
      full_name,
      username,
      email: email.toLowerCase(),
      mobile_number,
      currency: currency || "₹",
      two_factor_enabled: true,
      hash_key: hashKey
    };
    users.push(newUser);
    saveRegisteredUsers(users);

    localStorage.setItem(`expense_categories_${newUser.username.toLowerCase()}`, JSON.stringify(DEFAULT_CATEGORIES));
    await completeLoginSuccess(newUser, "Account created! Password encrypted & 2FA enabled.");
    return;
  }

  try {
    const res = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ full_name, username, email, mobile_number, password, currency })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Registration failed");

    await completeLoginSuccess(data.user, "Account created! Password encrypted & 2FA enabled.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleLogout() {
  localStorage.removeItem("expense_user");
  currentUser = null;

  // Clear UI displays
  const nameEl = document.getElementById("sidebar-user-name");
  const avatarEl = document.getElementById("sidebar-user-avatar");
  if (nameEl) nameEl.textContent = "Please Sign In";
  if (avatarEl) avatarEl.textContent = "?";

  document.getElementById("total-credit-display").textContent = "₹ 0";
  document.getElementById("total-debit-display").textContent = "₹ 0";
  const netEl = document.getElementById("net-balance-display");
  const netCard = document.querySelector(".metric-card.net");
  if (netEl) {
    netEl.textContent = "₹ 0";
    netEl.classList.remove("negative");
  }
  if (netCard) netCard.classList.remove("negative");
  const subWallet = document.getElementById("sub-wallet-balance");
  const subBank = document.getElementById("sub-bank-balance");
  if (subWallet) {
    subWallet.textContent = "₹ 0";
    subWallet.classList.remove("negative");
  }
  if (subBank) {
    subBank.textContent = "₹ 0";
    subBank.classList.remove("negative");
  }

  const tbody = document.getElementById("transactions-tbody");
  if (tbody) tbody.innerHTML = `<tr class="tx-empty-row"><td colspan="8" style="text-align:center; padding:30px; color:#94a3b8;">Please sign in to view and manage transactions.</td></tr>`;

  if (chartInstance) {
    chartInstance.destroy();
    chartInstance = null;
  }
  const leg = document.getElementById("category-legend-list");
  if (leg) leg.innerHTML = `<div style="color:#94a3b8; font-size:13px; text-align:center; padding:20px;">Please sign in</div>`;

  if (!isStaticHost) {
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } catch (e) {}
  }

  const loginPwEl = document.getElementById("login-password");
  if (loginPwEl) loginPwEl.value = "";
  cancelOtpStep();
  showToast("Logged out successfully. Please sign in to continue.", "success");
  openModal("auth-modal");
}

function switchView(view) {
  if (view === "dashboard") {
    document.querySelectorAll(".nav-link").forEach(l => l.classList.remove("active"));
    document.getElementById("nav-dashboard").classList.add("active");
  }
}

let toastTimeout = null;
function showToast(message, type = "success") {
  const toast = document.getElementById("toast-message");
  if (!toast) return;
  toast.textContent = message;
  toast.className = `toast show ${type}`;
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => {
    toast.className = "toast";
  }, 3200);
}

function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
