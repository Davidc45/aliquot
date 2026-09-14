from datetime import datetime

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Customer(db.Model):
    
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(db.String(120), nullable=False)
    email: Mapped[str] = mapped_column(db.String(120), nullable=False, unique=True)
    external_ref: Mapped[str | None] = mapped_column(db.String(50), unique=True)
    kit_orders: Mapped[list["KitOrder"]] = db.relationship(back_populates="customer")



class KitOrder(db.Model):

    __tablename__ = "kit_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    external_order_id: Mapped[str] = mapped_column(db.String(120), nullable=False, unique=True)
    customer_id: Mapped[int] = mapped_column(db.ForeignKey("customers.id"), nullable=False)
    ordered_at: Mapped[datetime] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(db.String(30), default="pending", nullable=False)
    raw_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)

    customer: Mapped["Customer"] = db.relationship(back_populates="kit_orders")