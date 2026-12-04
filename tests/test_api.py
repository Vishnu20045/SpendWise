import uuid
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def get_auth_headers():
    unique_email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    password = "TestPassword123!"

    reg = client.post("/auth/register", json={
        "full_name": "Test User",
        "email": unique_email,
        "password": password,
    })
    assert reg.status_code == 200

    login = client.post("/auth/login", data={
        "username": unique_email,
        "password": password,
    })
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def test_health_check():
    res = client.get("/")
    assert res.status_code == 200
    assert res.json() == {"message": "SpendWise backend is running!"}

def test_unauthorized_access_blocked():
    res = client.get("/expenses")
    assert res.status_code == 401

def test_transaction_and_budget_flow():
    headers = get_auth_headers()

    # 1. Add income and expense
    inc = client.post("/expenses", headers=headers, json={
        "title": "Freelance Project",
        "amount": 10000,
        "category": "Income",
        "type": "income",
    })
    assert inc.status_code == 200

    exp = client.post("/expenses", headers=headers, json={
        "title": "Team Lunch",
        "amount": 900,
        "category": "Food",
        "type": "expense",
    })
    assert exp.status_code == 200

    # 2. Set a Food budget of 1000 -> 900 spent = 90% ("warning")
    bud = client.post("/budgets", headers=headers, json={
        "category": "Food",
        "monthly_limit": 1000,
    })
    assert bud.status_code == 200

    budgets_res = client.get("/budgets", headers=headers)
    assert budgets_res.status_code == 200
    food_budget = budgets_res.json()[0]
    assert food_budget["status"] == "warning"
    assert food_budget["percent_used"] == 90.0

    # 3. Ask AI Assistant grounded question
    ai_res = client.post("/ai/ask", headers=headers, json={
        "question": "How can I save more this month?"
    })
    assert ai_res.status_code == 200
    assert "91.0%" in ai_res.json()["answer"]