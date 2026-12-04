import csv
import hashlib
import io
from datetime import datetime, timezone
from typing import Optional
import jwt
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import extract, func
from sqlalchemy.orm import Session
from backend.database import engine, get_db, Base
from backend.models.user import User
from backend.models.expense import Expense
from backend.models.budget import Budget
from backend.services.auth_service import (
    SECRET_KEY, ALGORITHM, hash_password, verify_password, create_access_token
)
from backend.services.ai_service import build_financial_context, generate_financial_answer

Base.metadata.create_all(bind=engine)

app = FastAPI(title="SpendWise API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

class UserRegister(BaseModel):
    full_name: str
    email: str
    password: str

class TransactionCreate(BaseModel):
    title: str = Field(..., min_length=1)
    amount: float = Field(..., gt=0)
    category: str = Field(..., min_length=1)
    type: str = "expense"

class BudgetCreate(BaseModel):
    category: str = Field(..., min_length=1)
    monthly_limit: float = Field(..., gt=0)
    month: str = Field(default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m"))

def make_row_hash(user_id: int, title: str, amount: float, category: str, tx_type: str, date_str: str = "") -> str:
    raw = f"{user_id}|{title.strip().lower()}|{float(amount):.2f}|{category.strip().lower()}|{tx_type.strip().lower()}|{date_str.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_error
    except jwt.PyJWTError:
        raise credentials_error

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise credentials_error
    return user

@app.get("/")
def home():
    return {"message": "SpendWise backend is running!"}

@app.post("/auth/register")
def register_user(user_data: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == user_data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = User(
        full_name=user_data.full_name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"id": new_user.id, "full_name": new_user.full_name, "email": new_user.email}

@app.post("/auth/login")
def login_user(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    token = create_access_token(user.id)
    return {"access_token": token, "token_type": "bearer", "full_name": user.full_name}

@app.post("/expenses")
def add_transaction(
    tx: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if tx.type not in ("income", "expense"):
        raise HTTPException(status_code=400, detail="Type must be 'income' or 'expense'")

    new_tx = Expense(
        user_id=current_user.id,
        title=tx.title.strip(),
        amount=tx.amount,
        category=tx.category.strip(),
        type=tx.type,
    )
    db.add(new_tx)
    db.commit()
    db.refresh(new_tx)
    return new_tx

@app.get("/expenses")
def list_transactions(
    search: Optional[str] = None,
    category: Optional[str] = None,
    type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Expense).filter(Expense.user_id == current_user.id)
    if search:
        query = query.filter(Expense.title.ilike(f"%{search}%"))
    if category:
        query = query.filter(Expense.category.ilike(category))
    if type:
        query = query.filter(Expense.type == type)
    return query.order_by(Expense.created_at.desc()).all()

@app.put("/expenses/{expense_id}")
def update_transaction(
    expense_id: int,
    tx_update: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tx = db.query(Expense).filter(
        Expense.id == expense_id, Expense.user_id == current_user.id
    ).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if tx_update.type not in ("income", "expense"):
        raise HTTPException(status_code=400, detail="Type must be 'income' or 'expense'")

    tx.title = tx_update.title.strip()
    tx.amount = tx_update.amount
    tx.category = tx_update.category.strip()
    tx.type = tx_update.type
    db.commit()
    db.refresh(tx)
    return tx

@app.delete("/expenses/{expense_id}")
def delete_transaction(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tx = db.query(Expense).filter(
        Expense.id == expense_id, Expense.user_id == current_user.id
    ).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    db.delete(tx)
    db.commit()
    return {"message": f"Transaction {expense_id} deleted"}

@app.post("/expenses/import-csv")
async def import_transactions_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")

    content = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))

    imported_count = 0
    duplicate_count = 0
    invalid_rows = []

    for row_num, row in enumerate(reader, start=2):
        try:
            validated = TransactionCreate(
                title=row.get("title", ""),
                amount=float(row.get("amount", 0)),
                category=row.get("category", "Other"),
                type=row.get("type", "expense").strip().lower(),
            )
            if validated.type not in ("income", "expense"):
                raise ValueError("Invalid type")

            date_val = row.get("date", "")
            fingerprint = make_row_hash(
                current_user.id, validated.title, validated.amount, validated.category, validated.type, date_val
            )

            already_exists = db.query(Expense).filter(
                Expense.user_id == current_user.id, Expense.row_hash == fingerprint
            ).first()

            if already_exists:
                duplicate_count += 1
                continue

            db.add(Expense(
                user_id=current_user.id,
                title=validated.title,
                amount=validated.amount,
                category=validated.category,
                type=validated.type,
                row_hash=fingerprint,
            ))
            imported_count += 1
        except Exception as err:
            invalid_rows.append({"row": row_num, "error": str(err)})

    db.commit()
    return {
        "imported": imported_count,
        "duplicates_skipped": duplicate_count,
        "invalid_rows": invalid_rows,
    }

# --- SMART BUDGETS ---
@app.post("/budgets")
def set_budget(
    budget_data: BudgetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = db.query(Budget).filter(
        Budget.user_id == current_user.id,
        Budget.category.ilike(budget_data.category.strip()),
        Budget.month == budget_data.month,
    ).first()

    if existing:
        existing.monthly_limit = budget_data.monthly_limit
        db.commit()
        db.refresh(existing)
        return existing

    new_budget = Budget(
        user_id=current_user.id,
        category=budget_data.category.strip(),
        monthly_limit=budget_data.monthly_limit,
        month=budget_data.month,
    )
    db.add(new_budget)
    db.commit()
    db.refresh(new_budget)
    return new_budget

@app.get("/budgets")
def get_budgets_with_progress(
    month: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    target_month = month or datetime.now(timezone.utc).strftime("%Y-%m")
    year_str, month_str = target_month.split("-")

    budgets = db.query(Budget).filter(
        Budget.user_id == current_user.id, Budget.month == target_month
    ).all()

    results = []
    for b in budgets:
        spent = (
            db.query(func.coalesce(func.sum(Expense.amount), 0.0))
            .filter(
                Expense.user_id == current_user.id,
                Expense.type == "expense",
                Expense.category.ilike(b.category),
                extract("year", Expense.created_at) == int(year_str),
                extract("month", Expense.created_at) == int(month_str),
            )
            .scalar()
        )
        percent_used = round((spent / b.monthly_limit) * 100, 1) if b.monthly_limit > 0 else 0
        alert_status = "exceeded" if percent_used >= 100 else ("warning" if percent_used >= 80 else "safe")
        results.append({
            "id": b.id,
            "category": b.category,
            "month": b.month,
            "monthly_limit": b.monthly_limit,
            "spent": float(spent),
            "percent_used": percent_used,
            "status": alert_status,
        })
    return results

# --- ANALYTICS DASHBOARD SUMMARY ---
@app.get("/analytics/summary")
def get_analytics_summary(
    month: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    target_month = month or datetime.now(timezone.utc).strftime("%Y-%m")
    year_str, month_str = target_month.split("-")

    month_txs = db.query(Expense).filter(
        Expense.user_id == current_user.id,
        extract("year", Expense.created_at) == int(year_str),
        extract("month", Expense.created_at) == int(month_str),
    ).all()

    total_income = sum(t.amount for t in month_txs if t.type == "income")
    total_expense = sum(t.amount for t in month_txs if t.type == "expense")
    savings_rate = round(((total_income - total_expense) / total_income) * 100, 1) if total_income > 0 else 0.0

    budgets = db.query(Budget).filter(
        Budget.user_id == current_user.id, Budget.month == target_month
    ).all()
    total_budget = sum(b.monthly_limit for b in budgets)

    category_breakdown = {}
    for t in month_txs:
        if t.type == "expense":
            category_breakdown[t.category] = category_breakdown.get(t.category, 0.0) + t.amount

    return {
        "month": target_month,
        "total_income": total_income,
        "total_expense": total_expense,
        "total_budget": total_budget,
        "savings_rate": savings_rate,
        "category_breakdown": category_breakdown,
    }
class AIQuestion(BaseModel):
    question: str = Field(..., min_length=2)
    month: Optional[str] = None

@app.post("/ai/ask")
def ask_ai_assistant(
    payload: AIQuestion,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    target_month = payload.month or datetime.now(timezone.utc).strftime("%Y-%m")
    context = build_financial_context(current_user.id, target_month, db)
    answer = generate_financial_answer(payload.question, context)
    return {"answer": answer, "data_used": context}