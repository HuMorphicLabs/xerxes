"""Durable folder batches, isolated per-member transactions and expired memory cleanup."""

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from .adaptive import enroll, folder


def submit(db, req):
    names = req["folders"]
    if (
        not isinstance(names, list)
        or not 1 <= len(names) <= 500
        or req["action"] not in ("skip", "preview", "update", "reenroll")
    ):
        raise ValueError("Invalid batch")
    batch = str(uuid4())
    for name in dict.fromkeys(names):
        member, _ = folder(name)
        db.execute(
            "INSERT INTO odin_admin.jobs(batch,folder,action,code) VALUES(%s,%s,%s,%s)",
            (batch, name, req["action"], member.member_code),
        )
    return {"batch": batch}


def process_one(dsn):
    with psycopg.connect(dsn, row_factory=dict_row) as db:
        job = db.execute("""SELECT * FROM odin_admin.jobs WHERE state='queued'
    ORDER BY created,batch,folder FOR UPDATE SKIP LOCKED LIMIT 1""").fetchone()
        if not job:
            return False
        try:
            with db.transaction():
                if not db.execute(
                    "SELECT pg_try_advisory_xact_lock(hashtext(%s)) AS ok", (job["code"],)
                ).fetchone()["ok"]:
                    return False
                member, _ = folder(job["folder"])
                if member.member_code != job["code"]:
                    raise ValueError("Folder changed")
                result = enroll(db, job)
                state = "failed" if result["status"].startswith("Incomplete") else "done"
        except Exception as exc:
            state = "failed"
            result = {
                "status": str(exc)
                if type(exc) is ValueError
                else "Check folder, consent and database."
            }
        db.execute(
            "UPDATE odin_admin.jobs SET state=%s,result=%s WHERE batch=%s AND folder=%s",
            (state, json.dumps(result), job["batch"], job["folder"]),
        )
        return True


def worker(dsn):
    while True:
        try:
            if process_one(dsn):
                continue
        except Exception:
            pass
        time.sleep(3)


def main():
    from dotenv import load_dotenv

    load_dotenv(".env.odin")
    if os.getenv("XERXES_WORKER_PARENT")=="studio":
        import sys,threading
        def watchdog():
            sys.stdin.buffer.read()
            os._exit(0)
        threading.Thread(target=watchdog,daemon=True).start()
    dsn = os.environ["XERXES_DATABASE_URL"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for _ in range(max(1, min(3, int(os.getenv("XERXES_ODIN_WORKERS", "1"))))):
            pool.submit(worker, dsn)
        while True:
            try:
                with psycopg.connect(dsn) as db:
                    db.execute(
                        "DELETE FROM odin_admin.conversation_memory WHERE kind='temporary' AND expires_at<=now()"
                    )
                    db.execute(
                        "DELETE FROM odin_admin.jobs WHERE state<>'queued' AND created<now()-interval '30 days'"
                    )
            except psycopg.Error:
                pass
            time.sleep(3600)


if __name__ == "__main__":
    main()
