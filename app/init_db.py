from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app import models  # noqa: F401
from app.database import Base, engine


def initialize_database(bind: Engine = engine) -> None:
    Base.metadata.create_all(bind=bind)
    with bind.begin() as connection:
        columns = {
            column["name"]
            for column in inspect(connection).get_columns("flexible_tasks")
        }
        if "scheduled_at" in columns:
            return

        column_types = {
            "postgresql": "TIMESTAMP WITH TIME ZONE",
            "sqlite": "DATETIME",
        }
        column_type = column_types.get(bind.dialect.name)
        if column_type is None:
            raise RuntimeError(
                f"Cannot add scheduled_at for database dialect {bind.dialect.name}"
            )
        connection.execute(
            text(
                "ALTER TABLE flexible_tasks "
                f"ADD COLUMN scheduled_at {column_type}"
            )
        )


if __name__ == "__main__":
    initialize_database()
