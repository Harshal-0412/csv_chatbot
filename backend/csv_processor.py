
import re
from io import BytesIO

import pandas as pd

from backend.database import create_table_from_dataframe, TABLE_NAME


def clean_column_names(columns):
    cleaned_columns = []
    used_names = set()

    for index, column in enumerate(columns):
        name = str(column).strip().lower()

        # Replace spaces and special characters with underscores
        name = re.sub(r"[^a-z0-9]+", "_", name)
        name = name.strip("_")

        if not name:
            name = f"column_{index + 1}"

        # Ensure unique column names
        original_name = name
        counter = 1

        while name in used_names:
            name = f"{original_name}_{counter}"
            counter += 1

        used_names.add(name)
        cleaned_columns.append(name)

    return cleaned_columns


def read_csv_file(file_bytes):
    try:
        df = pd.read_csv(BytesIO(file_bytes), encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(BytesIO(file_bytes), encoding="cp1252")

    if df.empty and len(df.columns) == 0:
        raise ValueError("CSV file does not contain any columns.")

    if len(df.columns) == 0:
        raise ValueError("CSV file does not contain any columns.")

    # Preserve original column names
    original_columns = [str(col) for col in df.columns]

    # Normalize column names
    df.columns = clean_column_names(original_columns)

    if len(df.columns) != len(set(df.columns)):
        raise ValueError("Duplicate column names detected.")

    return df, original_columns


def get_data_profile(df, original_columns):
    schema = []

    for index, column in enumerate(df.columns):
        schema.append({
            "column_name": column,
            "original_name": original_columns[index],
            "data_type": str(df[column].dtype),
            "missing_values": int(df[column].isna().sum()),
            "unique_values": int(df[column].nunique())
        })

    # Replace missing values with None for JSON serialization
    sample_df = df.head(5).astype(object).where(
        pd.notna(df.head(5)), None
    )

    sample_data = sample_df.to_dict(orient="records")

    return {
        "table_name": TABLE_NAME,
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "schema": schema,
        "sample_data": sample_data
    }


def process_csv(file_bytes, session_id):
    df, original_columns = read_csv_file(file_bytes)

    # Store the CSV data in SQLite
    create_table_from_dataframe(df, session_id)

    # Extract dataset information
    profile = get_data_profile(df, original_columns)

    return profile
