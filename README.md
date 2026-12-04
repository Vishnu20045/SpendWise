# SpendWise — Full-Stack Personal Finance, Budgeting & AI Analytics SaaS

SpendWise is an end-to-end, multi-user personal finance and budget management web application built with **FastAPI**, **PostgreSQL**, **SQLAlchemy**, and vanilla **HTML/CSS/JavaScript**. It enables users to securely track income and expenses, bulk-import bank CSV files with duplicate protection, monitor monthly category budgets with live threshold alerts, and query a grounded AI financial assistant backed by real SQL analytics.

---

## Project Architecture

```text
SpendWise/
├── backend/
│   ├── main.py                  # FastAPI application, CORS, JWT dependency & REST API endpoints
│   ├── database.py              # SQLAlchemy engine, PostgreSQL connection & session management
│   ├── models/
│   │   ├── user.py              # Users table (id, full_name, email, hashed_password, created_at)
│   │   ├── expense.py           # Expenses table (user_id FK, title, amount, category, type, row_hash)
│   │   └── budget.py            # Budgets table (user_id FK, category, monthly_limit, month)
│   └── services/
│       ├── auth_service.py      # Argon2id password hashing & JWT token creation/verification
│       └── ai_service.py        # Grounded SQL aggregation, anomaly detection & AI Q&A logic
├── frontend/
│   ├── index.html               # Auth screen & multi-view SaaS dashboard shell
│   ├── style.css                # Responsive emerald/slate SaaS UI, KPI cards & progress bars
│   └── app.js                   # Fetch API client, JWT localStorage handling, Chart.js & DOM logic
├── tests/
│   ├── __init__.py
│   └── test_api.py              # Automated pytest suite using FastAPI TestClient
├── .env                         # Local database credentials & JWT secret (ignored by Git)
├── .gitignore                   # Excludes .env, .venv/, __pycache__/, and .pytest_cache/
├── requirements.txt             # Frozen Python dependencies
└── sample_expenses.csv          # Sample CSV file for testing bulk import & duplicate detection