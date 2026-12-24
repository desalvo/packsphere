"""Private per-test schemas prevent reconciliation from observing unrelated tenants."""

from contextlib import contextmanager
import os
import uuid

from sqlalchemy import create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from packsphere.db import Base


@contextmanager
def isolated_metering_db(tmp_path):
    url = os.getenv("PACKSPHERE_TEST_POSTGRES_URL")
    if url:
        schema = "meter_" + uuid.uuid4().hex
        engine = create_engine(url, connect_args={"options": "-csearch_path=" + schema})
    else:
        engine = create_engine(f"sqlite:///{tmp_path / 'meter.db'}")
    try:
        if url:
            with engine.begin() as connection:
                connection.execute(CreateSchema(schema))
        try:
            Base.metadata.create_all(engine)
            yield engine
        finally:
            if url:
                with engine.begin() as connection:
                    connection.execute(DropSchema(schema, cascade=True))
    finally:
        engine.dispose()
