const API_BASE = "http://127.0.0.1:8000";
let authMode = "login";
let categoryChartInstance = null;

// Default month picker to current YYYY-MM
const monthPicker = document.getElementById("month-picker");
monthPicker.value = new Date().toISOString().slice(0, 7);

function getToken() {
  return localStorage.getItem("spendwise_token");
}

function authHeaders(isJson = true) {
  const headers = { Authorization: `Bearer ${getToken()}` };
  if (isJson) headers["Content-Type"] = "application/json";
  return headers;
}

function switchAuthMode(mode) {
  authMode = mode;
  document.getElementById("tab-login").classList.toggle("active", mode === "login");
  document.getElementById("tab-register").classList.toggle("active", mode === "register");
  document.getElementById("name-group").classList.toggle("hidden", mode === "login");
  document.getElementById("auth-submit-btn").textContent = mode === "login" ? "Log In" : "Create Account";
  document.getElementById("auth-error").textContent = "";
}

document.getElementById("auth-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const email = document.getElementById("auth-email").value.trim();
  const password = document.getElementById("auth-password").value;
  const fullName = document.getElementById("auth-name").value.trim();
  const errorEl = document.getElementById("auth-error");
  errorEl.textContent = "";

  try {
    if (authMode === "register") {
      const regRes = await fetch(`${API_BASE}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: fullName || "User", email, password }),
      });
      if (!regRes.ok) {
        const err = await regRes.json();
        throw new Error(err.detail || "Registration failed");
      }
    }

    const formData = new URLSearchParams();
    formData.append("username", email);
    formData.append("password", password);

    const loginRes = await fetch(`${API_BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: formData,
    });
    if (!loginRes.ok) {
      const err = await loginRes.json();
      throw new Error(err.detail || "Invalid credentials");
    }

    const data = await loginRes.json();
    localStorage.setItem("spendwise_token", data.access_token);
    localStorage.setItem("spendwise_name", data.full_name || email);
    enterDashboard();
  } catch (err) {
    errorEl.textContent = err.message;
  }
});

function enterDashboard() {
  document.getElementById("auth-screen").classList.add("hidden");
  document.getElementById("dashboard-screen").classList.remove("hidden");
  const name = localStorage.getItem("spendwise_name") || "User";
  document.getElementById("user-display-name").textContent = name;
  document.getElementById("user-avatar").textContent = name.charAt(0).toUpperCase();
  refreshDashboard();
}

function logoutUser() {
  localStorage.removeItem("spendwise_token");
  localStorage.removeItem("spendwise_name");
  location.reload();
}

function showSection(sectionName, btnEl) {
  document.querySelectorAll(".view-section").forEach((s) => s.classList.add("hidden"));
  document.getElementById(`section-${sectionName}`).classList.remove("hidden");
  document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
  if (btnEl) btnEl.classList.add("active");
  document.getElementById("page-title").textContent = btnEl ? btnEl.textContent : "Overview";
}

async function refreshDashboard() {
  await Promise.all([loadAnalytics(), loadBudgets(), loadTransactions()]);
}

async function loadAnalytics() {
  const month = monthPicker.value;
  const res = await fetch(`${API_BASE}/analytics/summary?month=${month}`, { headers: authHeaders(false) });
  if (res.status === 401) return logoutUser();
  const data = await res.json();

  document.getElementById("kpi-budget").textContent = `₹${data.total_budget.toLocaleString()}`;
  document.getElementById("kpi-income").textContent = `₹${data.total_income.toLocaleString()}`;
  document.getElementById("kpi-expense").textContent = `₹${data.total_expense.toLocaleString()}`;
  document.getElementById("kpi-savings").textContent = `${data.savings_rate}%`;

  const usedPct = data.total_budget > 0 ? Math.round((data.total_expense / data.total_budget) * 100) : 0;
  document.getElementById("kpi-budget-sub").textContent = `${usedPct}% of monthly budget used`;

  renderCategoryChart(data.category_breakdown);
}

function renderCategoryChart(breakdown) {
  const ctx = document.getElementById("categoryChart").getContext("2d");
  const labels = Object.keys(breakdown);
  const values = Object.values(breakdown);

  if (categoryChartInstance) categoryChartInstance.destroy();
  categoryChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels: labels.length ? labels : ["No Expenses Yet"],
      datasets: [{
        label: "Spent (₹)",
        data: values.length ? values : [0],
        backgroundColor: "#0f766e",
        borderRadius: 8,
      }],
    },
    options: { responsive: true, plugins: { legend: { display: false } } },
  });
}

async function loadBudgets() {
  const month = monthPicker.value;
  const res = await fetch(`${API_BASE}/budgets?month=${month}`, { headers: authHeaders(false) });
  const budgets = await res.json();

  const html = budgets.length
    ? budgets.map((b) => {
        const width = Math.min(b.percent_used, 100);
        const cls = b.status === "exceeded" ? "exceeded" : b.status === "warning" ? "warning" : "";
        const alertTag = b.status === "exceeded" ? " (Exceeded!)" : b.status === "warning" ? " (Near Limit)" : "";
        return `
          <div class="budget-item">
            <div class="budget-header">
              <span>${b.category}${alertTag}</span>
              <span>₹${b.spent.toLocaleString()} / ₹${b.monthly_limit.toLocaleString()} (${b.percent_used}%)</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill ${cls}" style="width: ${width}%"></div>
            </div>
          </div>
        `;
      }).join("")
    : `<p class="subtitle">No category budgets set for ${month} yet.</p>`;

  document.getElementById("overview-budget-list").innerHTML = html;
  document.getElementById("full-budget-list").innerHTML = html;
}

document.getElementById("budget-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const category = document.getElementById("budget-category").value;
  const monthly_limit = parseFloat(document.getElementById("budget-limit").value);
  const month = monthPicker.value;

  await fetch(`${API_BASE}/budgets`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ category, monthly_limit, month }),
  });
  document.getElementById("budget-limit").value = "";
  refreshDashboard();
});

async function loadTransactions() {
  const search = document.getElementById("filter-search").value.trim();
  const category = document.getElementById("filter-category").value;
  const type = document.getElementById("filter-type").value;

  const params = new URLSearchParams();
  if (search) params.append("search", search);
  if (category) params.append("category", category);
  if (type) params.append("type", type);

  const res = await fetch(`${API_BASE}/expenses?${params.toString()}`, { headers: authHeaders(false) });
  const txs = await res.json();

  const tbody = document.getElementById("tx-table-body");
  tbody.innerHTML = txs.map((t) => `
    <tr>
      <td>${t.title}</td>
      <td>${t.category}</td>
      <td><span class="badge ${t.type === "income" ? "badge-income" : "badge-expense"}">${t.type}</span></td>
      <td>₹${t.amount.toLocaleString()}</td>
      <td>
        <button class="action-btn" style="color:#0f766e" onclick='startEditTx(${JSON.stringify(t)})'>Edit</button>
        <button class="action-btn" style="color:#ef4444" onclick="deleteTx(${t.id})">Delete</button>
      </td>
    </tr>
  `).join("");
}

document.getElementById("tx-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const editId = document.getElementById("edit-tx-id").value;
  const payload = {
    title: document.getElementById("tx-title").value.trim(),
    amount: parseFloat(document.getElementById("tx-amount").value),
    category: document.getElementById("tx-category").value,
    type: document.getElementById("tx-type").value,
  };

  const url = editId ? `${API_BASE}/expenses/${editId}` : `${API_BASE}/expenses`;
  const method = editId ? "PUT" : "POST";

  await fetch(url, { method, headers: authHeaders(), body: JSON.stringify(payload) });
  resetTxForm();
  refreshDashboard();
});

function startEditTx(tx) {
  document.getElementById("edit-tx-id").value = tx.id;
  document.getElementById("tx-title").value = tx.title;
  document.getElementById("tx-amount").value = tx.amount;
  document.getElementById("tx-category").value = tx.category;
  document.getElementById("tx-type").value = tx.type;
  document.getElementById("tx-form-heading").textContent = "Edit Transaction";
  document.getElementById("tx-submit-btn").textContent = "Update";
  document.getElementById("tx-cancel-btn").classList.remove("hidden");
}

function resetTxForm() {
  document.getElementById("edit-tx-id").value = "";
  document.getElementById("tx-form").reset();
  document.getElementById("tx-form-heading").textContent = "Add Transaction";
  document.getElementById("tx-submit-btn").textContent = "Save";
  document.getElementById("tx-cancel-btn").classList.add("hidden");
}

async function deleteTx(id) {
  await fetch(`${API_BASE}/expenses/${id}`, { method: "DELETE", headers: authHeaders(false) });
  refreshDashboard();
}

async function uploadCSV() {
  const input = document.getElementById("csv-file-input");
  if (!input.files.length) return;
  const formData = new FormData();
  formData.append("file", input.files[0]);

  const res = await fetch(`${API_BASE}/expenses/import-csv`, {
    method: "POST",
    headers: { Authorization: `Bearer ${getToken()}` },
    body: formData,
  });
  const result = await res.json();
  alert(`Imported: ${result.imported} | Duplicates Skipped: ${result.duplicates_skipped}`);
  input.value = "";
  refreshDashboard();
}
document.getElementById("ai-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("ai-question");
  const chatBox = document.getElementById("ai-chat-box");
  const question = input.value.trim();
  if (!question) return;

  chatBox.innerHTML += `<div class="chat-msg user">${question}</div>`;
  input.value = "";
  chatBox.scrollTop = chatBox.scrollHeight;

  const res = await fetch(`${API_BASE}/ai/ask`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ question, month: monthPicker.value }),
  });
  const data = await res.json();
  chatBox.innerHTML += `<div class="chat-msg bot">${data.answer}</div>`;
  chatBox.scrollTop = chatBox.scrollHeight;
});
// Auto-login if token already exists
if (getToken()) enterDashboard();