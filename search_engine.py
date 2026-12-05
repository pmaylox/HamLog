"""Read-only query engine for local HamLog databases."""
import sqlite3
from pathlib import Path

def search_sql(database, query, parameters=(), limit=1000):
    if not isinstance(limit, int) or not 1 <= limit <= 10000:
        raise ValueError("Limit must be between 1 and 10000")
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        connection.execute("PRAGMA query_only=ON")
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
        def authorize(action, arg1, arg2, database_name, source):
            if action not in allowed:
                return sqlite3.SQLITE_DENY
            if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() == "load_extension":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        connection.set_authorizer(authorize)
        budget = 5000
        def progress():
            nonlocal budget
            budget -= 1
            return int(budget <= 0)
        connection.set_progress_handler(progress, 1000)
        cursor = connection.execute(query, parameters)
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(limit + 1)
        return columns, rows[:limit], len(rows) > limit
    finally:
        connection.close()
