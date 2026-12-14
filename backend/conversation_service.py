
import sqlite3
import json

from datetime import datetime, timezone

from backend.database import get_database_path


def get_connection(session_id):

    db_path = get_database_path(session_id)

    connection = sqlite3.connect(db_path)

    return connection


def create_conversation_table(session_id):

    connection = get_connection(session_id)

    try:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS conversation_history (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                user_question TEXT NOT NULL,

                sql_query TEXT,

                explanation TEXT,

                results_json TEXT,

                columns_json TEXT,

                row_count INTEGER DEFAULT 0,

                status TEXT,

                created_at TEXT
            )
        """)

        connection.commit()

    finally:
        connection.close()


def save_conversation(
    session_id,
    user_question,
    sql_query,
    explanation,
    results,
    columns,
    row_count,
    status
):

    create_conversation_table(session_id)

    connection = get_connection(session_id)

    try:

        connection.execute("""
            INSERT INTO conversation_history (
                user_question,
                sql_query,
                explanation,
                results_json,
                columns_json,
                row_count,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_question,
            sql_query,
            explanation,
            json.dumps(results, default=str),
            json.dumps(columns, default=str),
            row_count,
            status,
            datetime.now(timezone.utc).isoformat()
        ))

        connection.commit()

    finally:
        connection.close()


def get_recent_conversation(session_id, limit=6):

    create_conversation_table(session_id)

    connection = get_connection(session_id)

    try:

        cursor = connection.execute("""
            SELECT
                user_question,
                sql_query,
                explanation,
                results_json,
                columns_json,
                row_count,
                status,
                created_at
            FROM conversation_history
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))

        rows = cursor.fetchall()

        history = []

        for row in reversed(rows):

            history.append({
                "user_question": row[0],
                "sql_query": row[1],
                "explanation": row[2],
                "results": json.loads(row[3] or "[]"),
                "columns": json.loads(row[4] or "[]"),
                "row_count": row[5],
                "status": row[6],
                "created_at": row[7]
            })

        return history

    finally:
        connection.close()


def clear_conversation(session_id):

    create_conversation_table(session_id)

    connection = get_connection(session_id)

    try:

        connection.execute(
            "DELETE FROM conversation_history"
        )

        connection.commit()

    finally:
        connection.close()
