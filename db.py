import os
import psycopg2

def connect():
    # PGPASSWORD supplies the password separately.
    return psycopg2.connect(os.environ["DATABASE_URL"])

