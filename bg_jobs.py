import uuid, json, threading
from datetime import datetime
from app import get_db
def _ensure_jobs_tbl(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS bg_task_jobs (job_id TEXT PRIMARY KEY, status TEXT, pct INTEGER DEFAULT 10, message TEXT, redirect_url TEXT, created_at TEXT)")
    conn.commit()
def start_bg_job(fn, init_msg='⏳ Inachakata nyuma ya pazia...'):
    jid = uuid.uuid4().hex[:12]
    conn = get_db(); _ensure_jobs_tbl(conn)
    conn.execute("DELETE FROM bg_task_jobs WHERE job_id=?", (jid,))
    conn.execute("INSERT INTO bg_task_jobs (job_id, status, pct, message, redirect_url, created_at) VALUES (?,?,?,?,?,?)", (jid, 'RUNNING', 15, init_msg, '', datetime.now().strftime('%H:%M:%S')))
    conn.commit(); conn.close()
    def _runner():
        c2 = get_db()
        try:
            url = fn(lambda p, m: (c2.execute("UPDATE bg_task_jobs SET pct=?, message=? WHERE job_id=?", (p, m, jid)), c2.commit()))
            c2.execute("UPDATE bg_task_jobs SET status='DONE', pct=100, message='✅ Imekamilika!', redirect_url=? WHERE job_id=?", (url or '', jid)); c2.commit()
        except Exception as ex:
            c2.execute("UPDATE bg_task_jobs SET status='ERROR', pct=100, message=? WHERE job_id=?", (f"⚠️ Hitilafu: {ex}", jid)); c2.commit()
        finally: c2.close()
    threading.Thread(target=_runner, daemon=True).start()
    return jid
def get_job_status(jid):
    conn = get_db(); _ensure_jobs_tbl(conn)
    r = conn.execute("SELECT status, pct, message, redirect_url FROM bg_task_jobs WHERE job_id=?", (jid,)).fetchone()
    conn.close()
    return dict(r) if r else {'status':'ERROR','pct':100,'message':'Kazi haikupatikana','redirect_url':''}
