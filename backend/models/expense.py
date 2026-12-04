from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from backend.database import Base

class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    category = Column(String, nullable=False)
    type = Column(String, default="expense", nullable=False)  # "income" or "expense"
    row_hash = Column(String, index=True, nullable=True)  # Fingerprint to block CSV duplicates
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))