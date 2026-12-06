import os
import uuid
import pandas as pd

from sqlalchemy import create_engine, inspect

UPLOAD_DIR = "uploads"
TABLE_NAME = "uploaded_data"


def get_dataset_context(session_id: str):

    engine = get_engine(session_id)

    inspector = inspect(engine)

    if not inspector.has_table(TABLE_NAME):
        raise ValueError("Uploaded dataset not found.")

    schema = get_table_schema(session_id)

    sample_df = pd.read_sql_query(
        f"SELECT * FROM {TABLE_NAME} LIMIT 5",
        engine
    )

    sample_df = sample_df.astype(object).where(
        pd.notna(sample_df), None
    )

    sample_data = sample_df.to_dict(orient="records")

    with engine.connect() as connection:
        total_rows = connection.exec_driver_sql(
            f"SELECT COUNT(*) FROM {TABLE_NAME}"
        ).scalar_one()

    return {
        "table_name": TABLE_NAME,
        "total_rows": total_rows,
        "schema": schema,
        "sample_data": sample_data
    }


def get_database_path(session_id: str):
    # Validate session ID before constructing a file path
    try:
        uuid.UUID(session_id)
    except ValueError:
        raise ValueError("Invalid session ID")

    os.makedirs(UPLOAD_DIR, exist_ok=True)

    return os.path.join(UPLOAD_DIR, f"{session_id}.db")


def get_engine(session_id: str):
    db_path = get_database_path(session_id)

    return create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False}
    )


def create_table_from_dataframe(df, session_id: str):
    engine = get_engine(session_id)

    df.to_sql(
        TABLE_NAME,
        con=engine,
        if_exists="replace",
        index=False
    )

    return engine


def get_table_schema(session_id: str):
    engine = get_engine(session_id)

    inspector = inspect(engine)

    columns = inspector.get_columns(TABLE_NAME)

    schema = []

    for column in columns:
        schema.append({
            "column_name": column["name"],
            "data_type": str(column["type"])
        })

    return schema
