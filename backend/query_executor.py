
import os
import sqlite3
import time
import pandas as pd

from pathlib import Path
from urllib.parse import quote

from backend.database import get_database_path, TABLE_NAME


MAX_RESULT_ROWS = 500
QUERY_TIMEOUT_SECONDS = 10


def execute_query(session_id: str, sql_query: str):

    db_path = Path(get_database_path(session_id)).resolve()

    if not db_path.is_file():
        raise ValueError("Uploaded dataset database not found.")

    # Open SQLite in read-only mode
    db_uri = f"file:{quote(db_path.as_posix(), safe='/')}?mode=ro"

    connection = sqlite3.connect(
        db_uri,
        uri=True,
        timeout=5
    )

    try:
        # Enable SQLite query-only mode
        connection.execute("PRAGMA query_only = ON")

        # SQLite authorizer: allow only SELECT-related operations
        def authorize(action, arg1, arg2, database, trigger):

            allowed_actions = {
                sqlite3.SQLITE_SELECT,
                sqlite3.SQLITE_READ,
                sqlite3.SQLITE_FUNCTION
            }

            if hasattr(sqlite3, "SQLITE_RECURSIVE"):
                allowed_actions.add(sqlite3.SQLITE_RECURSIVE)

            if action not in allowed_actions:
                return sqlite3.SQLITE_DENY

            # Only allow reading the uploaded_data table
            if action == sqlite3.SQLITE_READ:
                if arg1.lower() != TABLE_NAME.lower():
                    return sqlite3.SQLITE_DENY

            return sqlite3.SQLITE_OK

        connection.set_authorizer(authorize)

        # Limit query execution time
        deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS

        connection.set_progress_handler(
            lambda: 1 if time.monotonic() > deadline else 0,
            10000
        )

        # Execute the query
        cursor = connection.execute(sql_query)

        columns = [
            description[0]
            for description in cursor.description
        ]

        # Fetch one extra record to determine truncation
        rows = cursor.fetchmany(MAX_RESULT_ROWS + 1)

        truncated = len(rows) > MAX_RESULT_ROWS

        if truncated:
            rows = rows[:MAX_RESULT_ROWS]

        # Convert SQL results into a Pandas DataFrame
        df = pd.DataFrame(
            rows,
            columns=columns
        )

        return {
            "dataframe": df,
            "row_count": len(df),
            "truncated": truncated
        }

    except sqlite3.Error as e:

        if "interrupted" in str(e).lower():
            raise TimeoutError(
                "SQL query exceeded the execution time limit."
            )

        raise ValueError(
            f"SQL execution failed: {str(e)}"
        )

    finally:
        connection.close()
