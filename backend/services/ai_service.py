from datetime import datetime, timezone
from sqlalchemy import extract
from sqlalchemy.orm import Session
from backend.models.expense import Expense
from backend.models.budget import Budget

def build_financial_context(user_id: int, month: str, db: Session) -> dict:
    year_str, month_str = month.split("-")

    txs = db.query(Expense).filter(
        Expense.user_id == user_id,
        extract("year", Expense.created_at) == int(year_str),
        extract("month", Expense.created_at) == int(month_str),
    ).all()

    incomes = [t for t in txs if t.type == "income"]
    expenses = [t for t in txs if t.type == "expense"]

    total_income = sum(t.amount for t in incomes)
    total_expense = sum(t.amount for t in expenses)
    savings_rate = round(((total_income - total_expense) / total_income) * 100, 1) if total_income > 0 else 0.0

    # Group spending by category
    by_category = {}
    for e in expenses:
        by_category[e.category] = by_category.get(e.category, 0.0) + e.amount

    sorted_categories = sorted(by_category.items(), key=lambda x: x[1], reverse=True)

    # Detect unusual spending spikes (> 2x average expense amount)
    avg_expense = (total_expense / len(expenses)) if expenses else 0.0
    unusual_spikes = [
        {"title": e.title, "amount": e.amount, "category": e.category}
        for e in expenses
        if avg_expense > 0 and e.amount > (avg_expense * 2)
    ]

    # Check budget alerts
    budgets = db.query(Budget).filter(Budget.user_id == user_id, Budget.month == month).all()
    budget_alerts = []
    for b in budgets:
        spent = by_category.get(b.category, 0.0)
        pct = round((spent / b.monthly_limit) * 100, 1) if b.monthly_limit > 0 else 0
        if pct >= 80:
            budget_alerts.append(f"{b.category} is at {pct}% (₹{spent:,.0f} of ₹{b.monthly_limit:,.0f})")

    return {
        "month": month,
        "total_income": total_income,
        "total_expense": total_expense,
        "savings_rate": savings_rate,
        "top_categories": sorted_categories,
        "unusual_spikes": unusual_spikes,
        "budget_alerts": budget_alerts,
        "tx_count": len(txs),
    }

def generate_financial_answer(question: str, context: dict) -> str:
    q = question.lower()

    if context["tx_count"] == 0:
        return f"You don't have any recorded transactions for {context['month']} yet. Add a few expenses or import a CSV so I can analyze your spending!"

    top_cat_text = (
        ", ".join([f"{cat} (₹{amt:,.0f})" for cat, amt in context["top_categories"][:3]])
        if context["top_categories"]
        else "none"
    )

    # Targeted responses grounded in real SQL numbers
    if any(word in q for word in ["unusual", "spike", "anomaly", "high", "big"]):
        if not context["unusual_spikes"]:
            return (
                f"Good news! None of your expenses in {context['month']} exceeded 2x your average transaction size. "
                f"Your top spending categories are {top_cat_text}."
            )
        spikes = "; ".join([f"{s['title']} (₹{s['amount']:,.0f} in {s['category']})" for s in context["unusual_spikes"]])
        return f"I spotted {len(context['unusual_spikes'])} unusually large expense(s) in {context['month']}: {spikes}."

    if any(word in q for word in ["budget", "limit", "alert", "overspend"]):
        if not context["budget_alerts"]:
            return (
                f"All of your set budgets for {context['month']} are safely below 80%. "
                f"Total spent so far is ₹{context['total_expense']:,.0f}."
            )
        return f"Budget Watch for {context['month']}: " + " | ".join(context["budget_alerts"]) + "."

    if any(word in q for word in ["save", "saving", "reduce", "tip", "advice"]):
        top_cat = context["top_categories"][0][0] if context["top_categories"] else "top categories"
        top_amt = context["top_categories"][0][1] if context["top_categories"] else 0
        return (
            f"Your current savings rate for {context['month']} is {context['savings_rate']}% "
            f"(₹{context['total_income']:,.0f} income vs. ₹{context['total_expense']:,.0f} expenses). "
            f"Your biggest outflow is {top_cat} at ₹{top_amt:,.0f}—cutting {top_cat} by 15% would save you ₹{top_amt * 0.15:,.0f} this month."
        )

    # Default comprehensive grounded summary
    alert_note = (
        f" Alerts: {', '.join(context['budget_alerts'])}."
        if context["budget_alerts"]
        else " All tracked budgets are currently in the safe zone."
    )
    return (
        f"In {context['month']}, you earned ₹{context['total_income']:,.0f} and spent ₹{context['total_expense']:,.0f} "
        f"(a {context['savings_rate']}% savings rate). Your top spending categories are {top_cat_text}.{alert_note}"
    )