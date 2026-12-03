from typing import Any, Callable, TypeVar

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, MappedAsDataclass, sessionmaker
from sqlalchemy.orm.session import Session as SessionType

from src.constants import CONN_STR

engine = create_engine(CONN_STR)

Session = sessionmaker(bind=engine)
Result = TypeVar("Result")


def run_transaction(
    session_factory: Any, callback: Callable[[SessionType], Result]
) -> Result:
    """Run a database operation in a standard SQLAlchemy transaction."""
    with session_factory.begin() as session:
        return callback(session)


# Only for type hints, doesn't enable slots
# Mirror to avoid intermediate commits to DB
class Base(MappedAsDataclass, DeclarativeBase):
    pass


def create_schema() -> None:
    """Create missing tables without deleting or altering existing data."""
    Base.metadata.create_all(engine)


def clean_db() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(engine)
