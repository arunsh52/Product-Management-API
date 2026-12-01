from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), index=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    price: Mapped[float]
    quantity: Mapped[int] = mapped_column(default=0)
    category: Mapped[str] = mapped_column(String(50), index=True)
    is_available: Mapped[bool] = mapped_column(default=True)