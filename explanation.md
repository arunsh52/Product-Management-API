# Understanding Every Line of the Product Management API

A line-by-line explanation of the FastAPI CRUD project: what each piece does and **why** we use it.

## Table of Contents

1. [The big picture: layers](#the-big-picture-layers)
2. [database.py: the connection](#1-databasepy-the-connection)
3. [models.py: the table structure](#2-modelspy-the-table-structure)
4. [schemas.py: validation with Pydantic](#3-schemaspy-validation-with-pydantic)
5. [crud.py: database operations](#4-crudpy-database-operations)
6. [main.py: routes](#5-mainpy-routes)
7. [Running the app](#6-running-it)
8. [Following one request from start to finish](#7-follow-one-request-from-start-to-finish)
9. [Self-test](#self-test)

---

## The big picture: layers

Each file has one job. This is called **layered architecture**:

```
Client (browser/curl)
   ↓  JSON
main.py      → receives the request, decides which function runs   (routes)
schemas.py   → checks the data is valid                            (validation)
crud.py      → talks to the database                               (logic)
models.py    → describes what the table looks like                 (structure)
database.py  → manages the connection to SQLite                    (connection)
   ↓
products.db
```

**Why split it up?** If everything sat in one file, changing the database (SQLite → PostgreSQL) would mean editing code everywhere. With layers, you change only one file.

---

## 1. `database.py`: the connection

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
```

We import three tools from SQLAlchemy. SQLAlchemy is an **ORM** (Object Relational Mapper). It lets you work with Python classes instead of writing raw SQL like `INSERT INTO products ...`.

```python
DATABASE_URL = "sqlite:///./products.db"
```

This is the address of the database. Read it as `dialect:///path`. `sqlite` is the database type, and `./products.db` is a file in the current folder. SQLite stores the whole database in one file, which is why it's great for learning. For PostgreSQL this would look like `postgresql://user:pass@host/dbname`.

```python
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
```

The **engine** is the core connection manager. It knows how to talk to the database. The `connect_args` part is a SQLite quirk. By default SQLite only lets the thread that created a connection use it. FastAPI handles different requests on different threads, so we turn that check off. You don't need this for other databases.

```python
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
```

`sessionmaker` is a **factory**, a machine that produces sessions. A **session** is like a conversation with the database. You add, change, and delete objects inside it, and it tracks everything you did.

- `autocommit=False`: changes are not saved until you explicitly call `db.commit()`. This lets you group several operations into one **transaction** (all succeed or none do).
- `autoflush=False`: SQLAlchemy won't send pending changes to the database automatically before each query. You stay in control.
- `bind=engine`: sessions made by this factory use our engine.

```python
class Base(DeclarativeBase):
    pass
```

This is the **parent class for all your models**. Every class that inherits from `Base` gets registered in it, which is how `create_all()` later knows which tables to create.

```python
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

This is a **dependency**, and it uses a Python **generator** (`yield`):

1. Open a new session.
2. `yield db` hands the session to the route function and pauses here.
3. The route runs and the response is sent.
4. The function resumes and `finally` closes the session, even if an error happened.

**Why?** Each request gets its own session, so requests don't mix their data, and connections never leak.

---

## 2. `models.py`: the table structure

```python
class Product(Base):
    __tablename__ = "products"
```

This class **is** the table. Each instance of `Product` is one row. `__tablename__` is the actual table name in SQLite.

```python
id: Mapped[int] = mapped_column(primary_key=True, index=True)
```

- `Mapped[int]` is a type hint that also tells SQLAlchemy the column is an INTEGER.
- `mapped_column(...)` configures the column.
- `primary_key=True` means this is the unique ID of each row. SQLite auto-increments it (1, 2, 3...), so you never set it yourself.
- `index=True` creates a database **index**, like the index at the back of a book. It makes searching by this column fast. (A primary key is already indexed, so here it's redundant but harmless.)

```python
name: Mapped[str] = mapped_column(String(100), index=True)
```

`String(100)` is a text column with max length 100. It's indexed because we'll likely search by name.

```python
description: Mapped[str | None] = mapped_column(String(255), nullable=True)
```

`str | None` means "text or nothing". That makes the column **nullable**, so description is optional. Compare this with `name: Mapped[str]`, which is `NOT NULL` (required).

```python
price: Mapped[float]
```

Just a type, so no configuration is needed. It becomes a FLOAT column. (In real shops, money is stored as `Decimal` or as integer paise/cents to avoid rounding errors. Float is fine for learning.)

```python
quantity: Mapped[int] = mapped_column(default=0)
```

`default=0` means if you don't provide a quantity when inserting, it's saved as 0.

```python
is_available: Mapped[bool] = mapped_column(default=True)
```

A true/false column that defaults to `True`.

---

## 3. `schemas.py`: validation with Pydantic

**Models vs Schemas** is the most confusing part, so here it is plainly:

| | Model (SQLAlchemy) | Schema (Pydantic) |
|---|---|---|
| Talks to | Database | Client (API users) |
| Purpose | Define tables | Validate input, shape output |

**Why both?** Say your table later gets a `cost_price` column you don't want customers to see. The model has it, the response schema doesn't. Also, clients must never be able to set the `id` themselves. Schemas give you that control.

```python
class ProductBase(BaseModel):
```

`BaseModel` is Pydantic's class. It automatically checks types and converts JSON into Python objects. If someone sends `"price": "abc"`, Pydantic rejects it with a 422 error before your code runs.

```python
name: str = Field(..., min_length=1, max_length=100)
```

`Field()` adds rules. The `...` (Ellipsis) means **required**. So `name` must be sent, must be a string, and must be 1 to 100 characters.

```python
description: str | None = Field(None, max_length=255)
```

The first argument `None` is the **default value**, so this field is optional.

```python
price: float = Field(..., gt=0)
quantity: int = Field(0, ge=0)
```

`gt=0` means greater than 0, so a price of 0 or negative is rejected. `ge=0` means greater than or equal to 0, so quantity can be zero but not negative. Quantity defaults to 0 if omitted.

```python
is_available: bool = True
```

A simple default with no extra rules.

```python
class ProductCreate(ProductBase):
    pass
```

`ProductCreate` inherits everything from `ProductBase`, which avoids repeating the same fields. `pass` means "add nothing". We make it a separate class anyway so that if create and update ever need different rules, we can change one without touching the other.

```python
class ProductUpdate(ProductBase):
    pass
```

For **PUT**. Because the fields are inherited as required, the client must send everything. That is the definition of PUT: *replace the whole thing*.

```python
class ProductPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    ...
```

For **PATCH**. Every field has `| None` and a default of `None`, so the client can send just `{"price": 74999}`. The rules (`min_length`, `gt`) still apply to whatever is sent.

```python
class ProductResponse(ProductBase):
    id: int
    model_config = ConfigDict(from_attributes=True)
```

This is the output shape: all the product fields plus `id`. The important line is `from_attributes=True`. By default Pydantic reads from dictionaries (`data["name"]`). But SQLAlchemy returns **objects** (`obj.name`). This setting tells Pydantic to read attributes from objects too. Without it, returning a database object from a route will crash.

---

## 4. `crud.py`: database operations

CRUD stands for **C**reate, **R**ead, **U**pdate, **D**elete.

```python
from . import models, schemas
```

The `.` means "from the current package (`app`)". It's a **relative import**, used because these files form a package.

### Create

```python
def create_product(db: Session, product: schemas.ProductCreate) -> models.Product:
    db_product = models.Product(**product.model_dump())
```

- `product.model_dump()` turns the Pydantic object into a dictionary: `{"name": "iPhone 17", "price": 79999, ...}`
- `**` **unpacks** that dictionary into keyword arguments. It's the same as writing `models.Product(name="iPhone 17", price=79999, ...)`.
- Now we have a `Product` model object in memory. It isn't in the database yet.

```python
    db.add(db_product)
```

Stages the object in the session. Still not in the database.

```python
    db.commit()
```

Now SQLAlchemy runs the `INSERT` and saves it permanently. Without commit, your data would vanish.

```python
    db.refresh(db_product)
    return db_product
```

After the insert, the database generated the `id`, but our Python object doesn't know it yet. `refresh` reloads the object from the database so `db_product.id` is filled in.

### Read all

```python
def get_products(db: Session, skip: int = 0, limit: int = 100):
    stmt = select(models.Product).offset(skip).limit(limit)
    return db.scalars(stmt).all()
```

- `select(models.Product)` is the same as `SELECT * FROM products`.
- `.offset(skip).limit(limit)` is **pagination**. `skip=10, limit=5` means "skip the first 10, give me the next 5". **Why?** If you have 1 million products, you never want to return them all at once.
- `db.scalars(stmt)` runs the query and returns `Product` objects. Without `scalars`, you'd get raw row tuples.
- `.all()` collects the results into a list.

### Read one

```python
def get_product(db: Session, product_id: int) -> models.Product | None:
    return db.get(models.Product, product_id)
```

`db.get` is the shortcut for looking up by primary key. It returns the object, or `None` if there's no such id. That `None` is how we detect "not found".

### Update

```python
def update_product(db, db_product, data: dict):
    for field, value in data.items():
        setattr(db_product, field, value)
```

`setattr(obj, "price", 74999)` is the dynamic version of `obj.price = 74999`. We loop over every key and value in the dictionary and set it on the object. This one function serves both PUT (all fields) and PATCH (some fields), because it only changes whatever is in `data`.

```python
    db.commit()
    db.refresh(db_product)
    return db_product
```

SQLAlchemy **tracks changes** to objects in the session, so `commit()` automatically generates the correct `UPDATE` statement. You never write it yourself.

### Delete

```python
def delete_product(db, db_product):
    db.delete(db_product)
    db.commit()
```

Marks the object for deletion, then commit runs the `DELETE`.

---

## 5. `main.py`: routes

```python
models.Base.metadata.create_all(bind=engine)
```

Looks at every class that inherits from `Base` (our `Product`) and creates its table if it doesn't exist. It does **not** modify an existing table. If you add a column later, you must delete `products.db` or use Alembic migrations.

```python
app = FastAPI(title="Product Management API")
```

Creates the application. The title appears in the `/docs` page.

### The helper

```python
def get_product_or_404(product_id: int, db: Session) -> models.Product:
    product = crud.get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product with id {product_id} not found")
    return product
```

Get, put, patch, and delete all need the "find it or return 404" logic. Writing it once follows the **DRY principle** (Don't Repeat Yourself). `HTTPException` immediately stops the function and sends an error response to the client.

### Anatomy of a route

```python
@app.post("/products", response_model=schemas.ProductResponse,
          status_code=status.HTTP_201_CREATED)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    return crud.create_product(db, product)
```

- `@app.post("/products")` is a **decorator**. It registers the function below as the handler for `POST /products`.
- `response_model=...` means FastAPI takes whatever you return and passes it through `ProductResponse`. This filters the fields, validates them, converts the SQLAlchemy object to JSON, and documents the output in `/docs`.
- `status_code=201` means "Created". Success defaults to 200, but 201 is the correct code for creating something.
- `product: schemas.ProductCreate` is magic. Because it's a Pydantic class, FastAPI knows this comes from the **request body**. It reads the JSON, validates it, and gives you a ready object. If validation fails, your function never runs.
- `db: Session = Depends(get_db)` is **dependency injection**. FastAPI calls `get_db()`, gets a session, and passes it in as `db`. You never create sessions manually in routes.

### How FastAPI decides where a parameter comes from

| Parameter | Where from | Why |
|---|---|---|
| `product_id: int` (name appears in `{product_id}` in the URL) | **Path** | It matches the URL |
| `skip: int = 0` (simple type, not in URL) | **Query string** `?skip=0` | Simple types default to query |
| `product: ProductCreate` (Pydantic model) | **Request body** | Models are body |

Types also convert and validate. `/products/abc` returns 422 automatically because `abc` isn't an `int`.

### PUT vs PATCH in code

```python
# PUT
return crud.update_product(db, db_product, product.model_dump())

# PATCH
changes = product.model_dump(exclude_unset=True)
```

`exclude_unset=True` is the key. It includes only fields the **client actually sent**. Suppose a client sends `{"price": 74999}`:

- Without it: `{"name": None, "price": 74999, "quantity": None, ...}`, which would wipe your data to None.
- With it: `{"price": 74999}`, which changes only the price.

### Delete

```python
@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(...):
    ...
    crud.delete_product(db, db_product)
```

204 means "success, and there's nothing to send back". That's why there's no `return` and no `response_model`.

### Why `def` and not `async def`?

SQLAlchemy (in the way we used it) is synchronous, so it blocks while waiting for the database. FastAPI runs plain `def` routes in a separate thread pool so they don't freeze the whole server. If you used `async def` with blocking code, you'd actually make things worse.

---

## 6. Running it

```bash
uvicorn app.main:app --reload
```

- **Uvicorn** is the server that actually listens for HTTP requests. FastAPI is only the framework. It needs a server to run on.
- `app.main:app` means "in the package `app`, file `main.py`, find the variable named `app`".
- `--reload` restarts the server whenever you save a file (development only).

Also, `__init__.py` (the empty file) tells Python that the `app/` folder is a package. That's what makes `from . import models` work.

---

## 7. Follow one request from start to finish

You send `POST /products` with the iPhone JSON:

1. **Uvicorn** receives the HTTP request and hands it to FastAPI.
2. FastAPI matches it to `create_product` in `main.py`.
3. FastAPI sees `get_db` as a dependency, so it opens a session.
4. FastAPI validates the JSON against `ProductCreate`. If it's invalid, it returns 422 and stops here.
5. Your route calls `crud.create_product(db, product)`.
6. CRUD converts the schema into a `Product` model, adds it, commits, and refreshes.
7. SQLAlchemy runs `INSERT INTO products ...` in SQLite.
8. The route returns the model object, and `ProductResponse` converts it to JSON (now including `id`).
9. FastAPI sends back status **201** and the JSON.
10. `get_db` resumes after `yield`, and the session closes.

---

## Self-test

Try answering these without scrolling up:

1. Why does `ProductResponse` need `from_attributes=True`?
2. What would happen to your data if PATCH used `model_dump()` instead of `model_dump(exclude_unset=True)`?
3. What's the difference between `db.add()` and `db.commit()`?
4. Why do we `yield` in `get_db` instead of `return`?

<details>
<summary>Answers</summary>

1. SQLAlchemy returns objects (`obj.name`), not dictionaries. `from_attributes=True` lets Pydantic read attributes from objects.
2. Fields the client didn't send would be included as `None` and would overwrite (wipe) the existing values.
3. `db.add()` only stages the object in the session. `db.commit()` actually runs the SQL and saves the change permanently.
4. `yield` lets the function pause, hand the session to the route, and then resume to close the session in `finally`. A `return` would end the function immediately, so there would be no chance to clean up.

</details>