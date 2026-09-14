from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class StorageLocation(db.Model):
    __tablename__ = "storage_locations"

    id:Mapped[int] = mapped_column(primary_key=True)
    freezer: Mapped[str] = mapped_column(db.String(20), nullable=False)
    rack: Mapped[str] = mapped_column(db.String(20), nullable=False)
    box: Mapped[str] = mapped_column(db.String(20), nullable=False)
    position: Mapped[str] = mapped_column(db.String(20), nullable=False)

    __table_args__ = (
        db.UniqueConstraint("freezer", "rack", "box", "position", name="uq_storage_location"),
    )