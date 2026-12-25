import os
import psycopg
from psycopg.rows import dict_row

def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)

def init():
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS linkbox_links (
            id BIGSERIAL PRIMARY KEY,
            url TEXT NOT NULL UNIQUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            sent_at TIMESTAMPTZ,
            attempts INTEGER NOT NULL DEFAULT 0,
            next_attempt TIMESTAMPTZ NOT NULL DEFAULT now(),
            lease_until TIMESTAMPTZ,
            last_error TEXT
        )""")

def save_links(urls):
    with connect() as conn:
        return sum(conn.execute(
            "INSERT INTO linkbox_links(url) VALUES (%s) ON CONFLICT(url) DO NOTHING",
            (url,)).rowcount for url in urls)

def claim():
    with connect() as conn:
        return conn.execute("""UPDATE linkbox_links
            SET lease_until=now()+interval '5 minutes', attempts=attempts+1
            WHERE id=(SELECT id FROM linkbox_links WHERE sent_at IS NULL
              AND next_attempt<=now() AND (lease_until IS NULL OR lease_until<now())
              ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1)
            RETURNING id,url,attempts""").fetchone()

def finish(item, success):
    with connect() as conn:
        if success:
            conn.execute("""UPDATE linkbox_links SET sent_at=now(),lease_until=NULL,last_error=NULL
                WHERE id=%s AND attempts=%s""", (item["id"],item["attempts"]))
        else:
            delay=min(3600,30*2**min(item["attempts"],7))
            conn.execute("""UPDATE linkbox_links SET lease_until=NULL,
                next_attempt=now()+%s*interval '1 second',last_error='Delivery failed'
                WHERE id=%s AND attempts=%s""",(delay,item["id"],item["attempts"]))

def recent():
    with connect() as conn:
        return conn.execute("""SELECT id,url,created_at,sent_at,attempts
            FROM linkbox_links ORDER BY id DESC LIMIT 200""").fetchall()
