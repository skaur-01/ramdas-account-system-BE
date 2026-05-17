from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        Index("ix_ledger_business_date", "business_id", "transaction_date"),
        Index("ix_ledger_business_party", "business_id", "party_name"),
        Index("ix_ledger_business_type_date", "business_id", "entry_type", "transaction_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), nullable=False, index=True)
    entry_type: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # credit/debit
    party_type: Mapped[str] = mapped_column(String(20), nullable=False)  # customer/supplier/expense/other
    party_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_mode: Mapped[str | None] = mapped_column(String(30))  # cash/upi/bank/cheque
    reference_number: Mapped[str | None] = mapped_column(String(80))

    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    creator = relationship("User", lazy="joined")
