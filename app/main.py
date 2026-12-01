from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session

from . import crud, models, schemas
from .database import engine, get_db

# Creates the tables if they don't exist yet
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Product Management API")

@app.get("/")
def root():
    return {"message": "Welcome to the Product Management API!"}


def get_product_or_404(product_id: int, db: Session) -> models.Product:
    product = crud.get_product(db, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with id {product_id} not found",
        )
    return product


@app.post("/products", response_model=schemas.ProductResponse,
          status_code=status.HTTP_201_CREATED)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    return crud.create_product(db, product)


@app.get("/products", response_model=list[schemas.ProductResponse])
def list_products(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_products(db, skip=skip, limit=limit)


@app.get("/products/{product_id}", response_model=schemas.ProductResponse)
def read_product(product_id: int, db: Session = Depends(get_db)):
    return get_product_or_404(product_id, db)


@app.put("/products/{product_id}", response_model=schemas.ProductResponse)
def replace_product(product_id: int, product: schemas.ProductUpdate,
                    db: Session = Depends(get_db)):
    db_product = get_product_or_404(product_id, db)
    return crud.update_product(db, db_product, product.model_dump())


@app.patch("/products/{product_id}", response_model=schemas.ProductResponse)
def patch_product(product_id: int, product: schemas.ProductPatch,
                  db: Session = Depends(get_db)):
    db_product = get_product_or_404(product_id, db)
    # exclude_unset=True -> only fields the client actually sent
    changes = product.model_dump(exclude_unset=True)
    return crud.update_product(db, db_product, changes)


@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    db_product = get_product_or_404(product_id, db)
    crud.delete_product(db, db_product)