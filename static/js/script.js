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
  try {
    const res = await fetch("/api/auth/me");
    const data = await res.json();
    if (data.user) {
      currentUser = data.user;
      updateUserUI();
      await loadCategories();
      loadDashboard();
    } else {
      // Show Sign In & Sign Up Window
      openModal("auth-modal");
    }
  } catch (err) {
    console.error("Auth check failed:", err);
    openModal("auth-modal");
  }
}

function updateUserUI() {
  if (!currentUser) return;
  const nameEl = document.getElementById("sidebar-user-name");
  const avatarEl = document.getElementById("sidebar-user-avatar");
  if (nameEl) nameEl.textContent = currentUser.full_name || currentUser.username;
  if (avatarEl) avatarEl.textContent = (currentUser.full_name || currentUser.username).charAt(0).toUpperCase();
  
  // Settings form values
  const settingsName = document.getElementById("settings-name");
  const settingsCurrency = document.getElementById("settings-currency");
  if (settingsName) settingsName.value = currentUser.full_name;
  if (settingsCurrency) settingsCurrency.value = currentUser.currency || "₹";
}

// Load Dashboard Data (Summary + Transactions)
async function loadDashboard() {
  await Promise.all([
    fetchSummary(),
    fetchTransactions()
  ]);
}

// Format Currency
function formatAmount(val) {
  const curr = (currentUser && currentUser.currency) ? currentUser.currency : "₹";
  const num = Math.abs(val).toLocaleString("en-IN", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0
  });
  return `${curr} ${num}`;
}

// Format Date for display (e.g. "21 Aug 2026")
function formatDateDisplay(dateStr) {
  if (!dateStr) return "";
  const parts = dateStr.split("-");
  if (parts.length < 3) return dateStr;
  const year = parts[0];
  const monthIdx = parseInt(parts[1], 10) - 1;
  const day = parseInt(parts[2], 10);
  return `${day} ${MONTH_NAMES[monthIdx]} ${year}`;
}

// Fetch and render summary
async function fetchSummary() {
  try {
    const url = `/api/summary?month=${currentMonth}&date=${selectedDate}`;
    const res = await fetch(url);
    if (!res.ok) throw new Error("Failed to load summary");
    const data = await res.json();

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
    
    document.getElementById("net-balance-display").textContent = formatAmount(data.net_balance);

    // Sub-balances for Wallet and Bank
    const subWallet = document.getElementById("sub-wallet-balance");
    const subBank = document.getElementById("sub-bank-balance");
    if (subWallet) subWallet.textContent = formatAmount(data.wallet_balance);
    if (subBank) subBank.textContent = formatAmount(data.bank_balance);

    // 4. Donut Total Spent
    document.getElementById("donut-total-spent").textContent = formatAmount(data.total_debit);

    // 5. Selected Date Summary
    document.getElementById("selected-date-label").textContent = formatDateDisplay(selectedDate);
    document.getElementById("date-credit-amount").textContent = formatAmount(data.selected_date_summary.credit);
    document.getElementById("date-debit-amount").textContent = formatAmount(data.selected_date_summary.debit);

    // 6. Donut Chart & Category Legend
    renderCategoryChart(data.categories, data.total_debit);
    renderCategoryLegend(data.categories);

  } catch (err) {
    console.error("fetchSummary error:", err);
  }
}

// Render Month Navigation Pills (e.g. Jun 2026, Jul 2026, Aug 2026 [active], Sep 2026, Oct 2026)
function renderMonthPills(activeMonthStr) {
  const container = document.getElementById("month-pills-track");
  container.innerHTML = "";

  const [activeYear, activeMonth] = activeMonthStr.split("-").map(Number);
  
  // Show 5 months: -2, -1, current, +1, +2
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
  // Check if month matches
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

  // Fallback if no expenses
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
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:30px; color:#94a3b8;">No transactions found for this period.</td></tr>`;
    return;
  }

  transactions.forEach(tx => {
    const tr = document.createElement("tr");

    // Category styling
    const catStyle = CATEGORY_STYLES[tx.category] || { bg: "#f1f5f9", text: "#475569" };

    // Method icon
    const methodIcon = METHOD_ICONS[tx.payment_method] || METHOD_ICONS["UPI"];

    // Account badge (Wallet vs Bank)
    const acct = tx.account_type || "Bank";
    const acctBadge = acct === "Wallet" 
      ? `<span class="tx-account-badge wallet">👛 Wallet</span>` 
      : `<span class="tx-account-badge bank">🏦 Bank</span>`;

    // Amount format
    const isDebit = tx.type === "debit";
    const amountSign = isDebit ? "- " : "+ ";
    const amountClass = isDebit ? "debit" : "credit";

    tr.innerHTML = `
      <td class="tx-date">${formatDateDisplay(tx.date)}</td>
      <td class="tx-desc">${escapeHtml(tx.description)}</td>
      <td>
        <span class="tx-category-badge" style="background-color: ${catStyle.bg}; color: ${catStyle.text};">
          ${escapeHtml(tx.category)}
        </span>
      </td>
      <td>${acctBadge}</td>
      <td>
        <div class="tx-type-cell">
          <span class="tx-type-icon">${methodIcon}</span>
          <span>${tx.payment_method}</span>
        </div>
      </td>
      <td>
        <span class="tx-amount ${amountClass}">
          ${amountSign}${formatAmount(tx.amount)}
        </span>
      </td>
      <td class="tx-balance">${formatAmount(tx.balance_after)}</td>
      <td>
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

  // Prev Button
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

  // Numbered pages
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

  // Next Button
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
  try {
    const res = await fetch("/api/categories");
    const data = await res.json();
    userCategories = data.categories || [];
    renderCategoriesManagement();
  } catch (err) {
    console.error("loadCategories error:", err);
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

    // If adding income, highlight/preselect "Money given by parents"
    if (type === "credit") {
      const parentsOpt = filtered.find(c => c.name.toLowerCase().includes("parents"));
      if (parentsOpt) {
        catSelect.value = parentsOpt.name;
      }
    }
  }

  // Update account selector label
  const acctLabel = document.getElementById("account-selector-label");
  if (acctLabel) {
    acctLabel.firstElementChild.textContent = type === "credit" ? "Deposit Into (Account)" : "Paid From (Account)";
  }
}

// Modals management
function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add("open");
}

function closeModal(id) {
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
    
    // Ensure active month matches transaction date if necessary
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
  openModal("settings-modal");
}

async function saveSettings(e) {
  e.preventDefault();
  const full_name = document.getElementById("settings-name").value.trim();
  const currency = document.getElementById("settings-currency").value;
  const password = document.getElementById("settings-new-password").value;

  try {
    const res = await fetch("/api/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ full_name, currency, password })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to update profile");

    currentUser = data.user;
    updateUserUI();
    closeModal("settings-modal");
    showToast("Profile settings updated!", "success");
    loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function resetSampleData() {
  if (!confirm("This will clear all transactions and reset categories to clean defaults. Proceed?")) return;
  try {
    const res = await fetch("/api/reset-data", { method: "POST" });
    const data = await res.json();
    closeModal("settings-modal");
    showToast("All transactions cleared. Fresh clean account ready!", "success");
    await loadCategories();
    loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

// PDF Statement Export for Range of Dates
function openExportPdfModal() {
  // Default range based on current active month
  const [yr, mo] = currentMonth.split("-").map(Number);
  const startDate = `${currentMonth}-01`;
  const lastDay = new Date(yr, mo, 0).getDate();
  const endDate = `${currentMonth}-${String(lastDay).padStart(2, "0")}`;

  const startInput = document.getElementById("pdf-start-date");
  const endInput = document.getElementById("pdf-end-date");
  if (startInput) startInput.value = startDate;
  if (endInput) endInput.value = endDate;

  // Set 'This Month' preset as active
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
  // If user edits custom date, unhighlight preset buttons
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

  const url = `/api/export/pdf?start_date=${range.startDate}&end_date=${range.endDate}`;
  showToast("Generating PDF Statement...", "success");
  
  // Create temporary invisible link for instant download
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

  const url = `/api/export/pdf?start_date=${range.startDate}&end_date=${range.endDate}&inline=1`;
  window.open(url, "_blank");
}

// Auth Handlers
function switchAuthTab(tab) {
  document.getElementById("tab-login").classList.toggle("active", tab === "login");
  document.getElementById("tab-register").classList.toggle("active", tab === "register");
  document.getElementById("login-form").style.display = tab === "login" ? "block" : "none";
  document.getElementById("register-form").style.display = tab === "register" ? "block" : "none";
}

async function handleLogin(e) {
  e.preventDefault();
  const identifier = document.getElementById("login-identifier").value.trim();
  const password = document.getElementById("login-password").value;

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier, password })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Login failed");

    currentUser = data.user;
    updateUserUI();
    closeModal("auth-modal");
    showToast(`Welcome back, ${currentUser.full_name}!`, "success");
    await loadCategories();
    loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleRegister(e) {
  e.preventDefault();
  const full_name = document.getElementById("reg-name").value.trim();
  const username = document.getElementById("reg-username").value.trim();
  const email = document.getElementById("reg-email").value.trim();
  const password = document.getElementById("reg-password").value;
  const currency = document.getElementById("reg-currency").value;

  try {
    const res = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ full_name, username, email, password, currency })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Registration failed");

    currentUser = data.user;
    updateUserUI();
    closeModal("auth-modal");
    showToast("Account created successfully!", "success");
    await loadCategories();
    loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleDemoLogin() {
  try {
    const res = await fetch("/api/auth/demo-login", { method: "POST" });
    const data = await res.json();
    currentUser = data.user;
    updateUserUI();
    closeModal("auth-modal");
    showToast("Logged in as Sahaj Bhimani (Demo Mode)", "success");
    await loadCategories();
    loadDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleLogout() {
  try {
    await fetch("/api/auth/logout", { method: "POST" });
    currentUser = null;
    showToast("Logged out successfully", "success");
    openModal("auth-modal");
  } catch (err) {
    console.error(err);
  }
}

function switchView(view) {
  // If user clicks sidebar dashboard
  if (view === "dashboard") {
    document.querySelectorAll(".nav-link").forEach(l => l.classList.remove("active"));
    document.getElementById("nav-dashboard").classList.add("active");
  }
}

// Toast helper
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

// Simple HTML escaping helper
function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
