from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class ChatCostBudget(Base):
    __tablename__ = "chat_cost_budgets"
    __table_args__ = {"schema": "public"}

    tenant_id: Mapped[str] = mapped_column(Text, primary_key=True)
    month_start: Mapped[date] = mapped_column(Date, primary_key=True)
    origin: Mapped[str] = mapped_column(Text, primary_key=True)
    amount_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_key_id: Mapped[str] = mapped_column(Text)
