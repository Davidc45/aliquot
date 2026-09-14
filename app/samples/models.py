import enum
from datetime import datetime

from sqlalchemy import event, func
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class SampleStatus(enum.Enum):
    REGISTERED = "REGISTERED"
    RECEIVED = "RECEIVED"
    ACCESSIONED = "ACCESSIONED"
    IN_TESTING = "IN_TESTING"
    COMPLETE = "COMPLETE"
    REJECTED = "REJECTED"
    FAILED_QC = "FAILED_QC"


class Sample(db.Model):
    __tablename__ = "samples"

    id: Mapped[int] = mapped_column(primary_key=True)
    accession_id: Mapped[str] = mapped_column(db.String(50), nullable=False, unique=True)
    kit_order_id: Mapped[int] = mapped_column(db.ForeignKey("kit_orders.id"), nullable=False)
    sample_type: Mapped[str] = mapped_column(db.String(50), nullable=False)
    status: Mapped[SampleStatus] = mapped_column(
        db.Enum(SampleStatus, name="sample_status"),
        nullable=False,
        default=SampleStatus.REGISTERED,
    )
    received_at: Mapped[datetime | None] = mapped_column(nullable=True)
    storage_location_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("storage_locations.id"), nullable=True
    )
    custody_events: Mapped[list["CustodyEvent"]] = db.relationship(back_populates="sample")



class CustodyEvent(db.Model): 
    __tablename__ = "custody_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    sample_id: Mapped[int] = mapped_column(db.ForeignKey("samples.id"), nullable=False)
    from_status: Mapped[SampleStatus | None] = mapped_column(
        db.Enum(SampleStatus, name="sample_status"), nullable=True
    )
    to_status: Mapped[SampleStatus] = mapped_column(
        db.Enum(SampleStatus, name="sample_status"), nullable=False
    )
    actor: Mapped[str] = mapped_column(db.String(120), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(nullable=False, server_default=func.now())
    note: Mapped[str | None] = mapped_column(db.String(500), nullable=True)

    sample: Mapped["Sample"] = db.relationship(back_populates="custody_events")

@event.listens_for(CustodyEvent, "before_update")
def block_custody_event_update(mapper, connection, target):
    raise RuntimeError("CustodyEvent rows are append-only and cannot be updated.")


@event.listens_for(CustodyEvent, "before_delete")
def block_custody_event_delete(mapper, connection, target):
    raise RuntimeError("CustodyEvent rows are append-only and cannot be deleted.")