from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = Field(None, max_length=255)
    price: float = Field(..., gt=0)
    quantity: int = Field(0, ge=0)
    category: str = Field(..., min_length=1, max_length=50)
    is_available: bool = True


# POST body
class ProductCreate(ProductBase):
    pass


# PUT body: full replacement, so every required field must be sent
class ProductUpdate(ProductBase):
    pass


# PATCH body: every field optional, only send what you want to change
class ProductPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = Field(None, max_length=255)
    price: float | None = Field(None, gt=0)
    quantity: int | None = Field(None, ge=0)
    category: str | None = Field(None, min_length=1, max_length=50)
    is_available: bool | None = None


# What the API returns (includes the id)
class ProductResponse(ProductBase):
    id: int

    model_config = ConfigDict(from_attributes=True)  # lets Pydantic read SQLAlchemy objects