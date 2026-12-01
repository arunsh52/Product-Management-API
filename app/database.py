from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = "sqlite:///./products.db"

# check_same_thread=False is needed only for SQLite with FastAPI
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


# Dependency: gives each request its own DB session, then closes it
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()