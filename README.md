# SpendWise — Full-Stack Personal Finance & Budget SaaS

SpendWise is a multi-user personal finance, smart budgeting, and grounded AI analytics web application built with **FastAPI**, **PostgreSQL**, **SQLAlchemy**, and vanilla **HTML/CSS/JavaScript**.

## Key Features
- **JWT Authentication & Multi-User Isolation:** Secure registration and login using Argon2id password hashing (`pwdlib`) and Bearer JWT tokens (`pyjwt`), scoping all data strictly by `user_id`.
- **Full Transaction Management & CSV Import:** Create, edit, delete, search, and filter income/expense records, plus bulk CSV import with row-level Pydantic validation and SHA-256 fingerprint duplicate blocking.
- **Smart Category Budgets & Analytics:** Monthly category spending limits with automatic 80% warning / 100% exceeded progress bars, KPI cards (Income, Expenses, Savings Rate), and `Chart.js` category breakdowns.
- **Grounded AI Financial Assistant:** Queries live PostgreSQL aggregates and flags unusual spending spikes (>2x average expense) to answer user questions without hallucinating figures.
- **Automated API Testing:** End-to-end `pytest` suite covering auth guards, CRUD operations, budget threshold alerts, and AI responses.

## Tech Stack
- **Backend:** Python, FastAPI, Uvicorn, SQLAlchemy, Pydantic, `pwdlib[argon2]`, `pyjwt`
- **Database:** PostgreSQL
- **Frontend:** HTML5, CSS3, JavaScript (ES6+), Chart.js
- **Testing:** `pytest`, FastAPI `TestClient`

## Local Setup
1. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate