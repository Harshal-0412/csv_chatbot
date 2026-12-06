
import sqlglot
from sqlglot import exp

ALLOWED_TABLE = "uploaded_data"


def validate_sql(sql_query):

    if not isinstance(sql_query, str) or not sql_query.strip():
        raise ValueError("SQL query is empty.")

    try:
        parsed_queries = sqlglot.parse(sql_query, read="sqlite")

        if len(parsed_queries) != 1 or parsed_queries[0] is None:
            raise ValueError("Only one SQL statement is allowed.")

        parsed = parsed_queries[0]

        # Only SELECT statements are allowed
        if not isinstance(parsed, exp.Select):
            raise ValueError("Only SELECT queries are allowed.")

        # Check all referenced tables
        tables = list(parsed.find_all(exp.Table))

        if not tables:
            raise ValueError("Query must reference the uploaded dataset.")

        for table in tables:
            if table.name.lower() != ALLOWED_TABLE:
                raise ValueError(
                    f"Access to table '{table.name}' is not allowed."
                )

            if table.db or table.catalog:
                raise ValueError("Qualified table references are not allowed.")

        return {
            "valid": True,
            "sql_query": parsed.sql(dialect="sqlite")
        }

    except ValueError:
        raise

    except Exception:
        raise ValueError("Invalid SQLite SQL query.")
