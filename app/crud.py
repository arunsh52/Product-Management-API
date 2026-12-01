from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models, schemas


def create_product(db: Session, product: schemas.ProductCreate) -> models.Product:
    db_product = models.Product(**product.model_dump())
    db.add(db_product)
    db.commit()
    db.refresh(db_product)   # loads the generated id
    return db_product


def get_products(db: Session, skip: int = 0, limit: int = 100):
    stmt = select(models.Product).offset(skip).limit(limit)
    return db.scalars(stmt).all()


def get_product(db: Session, product_id: int) -> models.Product | None:
    return db.get(models.Product, product_id)


def update_product(db: Session, db_product: models.Product, data: dict) -> models.Product:
    for field, value in data.items():
        setattr(db_product, field, value)
    db.commit()
    db.refresh(db_product)
    return db_product


def delete_product(db: Session, db_product: models.Product) -> None:
    db.delete(db_product)
    db.commit()