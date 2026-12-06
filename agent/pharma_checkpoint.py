"""
PostgreSQL checkpoint management for PharmaSovereign-TN.
"""

from contextlib import contextmanager

import psycopg

from django.db import connections

from psycopg.rows import dict_row

from langgraph.checkpoint.postgres import PostgresSaver


@contextmanager
def pharma_checkpoint_store(*, thread_id=None):

    database = connections["default"].settings_dict

    if database["ENGINE"] != "django.db.backends.postgresql":
        raise RuntimeError(
            "PostgreSQL checkpoint storage required"
        )

    with psycopg.connect(
        dbname=database["NAME"],
        user=database["USER"],
        password=database["PASSWORD"],
        host=database.get("HOST") or "localhost",
        port=database.get("PORT") or 5432,
        autocommit=True,
        row_factory=dict_row,
        prepare_threshold=0,
    ) as connection:

        if thread_id is not None:
            if not isinstance(thread_id, str) or not thread_id:
                raise ValueError("Invalid checkpoint thread")
            locked = connection.execute(
                "SELECT pg_try_advisory_lock(hashtextextended(%s, 0)) AS locked",
                (thread_id,),
            ).fetchone()["locked"]
            if not locked:
                raise ValueError("Checkpoint workflow already in progress")
        # PostgreSQL releases the session lock when the connection closes.
        saver = PostgresSaver(connection)

        yield saver


def initialize_checkpoint_store():

    with pharma_checkpoint_store() as saver:

        saver.setup()


def anchor_thread_id(user_id, request_id):

    for value in (user_id, request_id):

        if type(value) is not int or value <= 0:
            raise ValueError(
                "Invalid checkpoint identity"
            )

    return (
        f"pharma:anchor:v1:"
        f"user:{user_id}:request:{request_id}"
    )
