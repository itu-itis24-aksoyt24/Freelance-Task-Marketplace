from flask import Flask
from psycopg2 import Error
from db import connect

app = Flask(__name__)

@app.get("/")
def tasks():
    conn = None
    try:
        conn = connect()
        cur = conn.cursor()
        cur.execute("""
            SELECT task_id, title FROM tasks
            WHERE status = 'open' AND NOT is_hidden
              AND deadline > CURRENT_TIMESTAMP
            ORDER BY task_id LIMIT 20
        """)
        result = []
        for row in cur.fetchall():
            result.append({"task_id": row[0], "title": row[1]})
        cur.close()
        return {"tasks": result}
    except (Error, KeyError):
        return {"error": "Database unavailable"}, 503
    finally:
        if conn is not None:
            conn.close()

