import os
from functools import lru_cache

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    Text,
    create_engine,
)

metadata = MetaData()

products = Table(
    "products",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", Text, unique=True, nullable=False),
)

store_prices = Table(
    "store_prices",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("product_id", Integer, ForeignKey("products.id"), nullable=False),
    Column("retailer", Text, nullable=False),
    Column("price", Float, nullable=False),
    Column("promo_price", Float, nullable=True),
    Column("fetched_at", DateTime, nullable=False),
)

shopping_lists = Table(
    "shopping_lists",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("device_id", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("items", JSON, nullable=False),
    Column("plan", JSON, nullable=True),
    Column("time_value_per_hour", Float, nullable=True),
    Column("updated_at", DateTime, nullable=False),
)


@lru_cache(maxsize=1)
def get_engine():
    return create_engine(os.getenv("DATABASE_URL", "sqlite:///shopscout.sqlite"))
