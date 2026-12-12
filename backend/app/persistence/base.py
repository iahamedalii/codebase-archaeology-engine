from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# A private schema, not "public": Supabase exposes "public" through its Data API to anyone holding
# the browser's publishable key. Tables here are reachable only through a database connection.
SCHEMA = "app"

NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(schema=SCHEMA, naming_convention=NAMING_CONVENTION)
