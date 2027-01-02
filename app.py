# ==============================================================================
# RAMANI KUU YA MFUMO WA SHULE (APP.PY - TABLE OF CONTENTS / INDEX) mpya
# ==============================================================================
# SEHEMU YA 1: Maktaba, Session Timeout, Database Optimization & Gzip
#   - check_session_timeout(), optimize_database(), init_advanced_exam_tables(), compress_response()
# SEHEMU YA 2: Kanzidata (SQLite / PostgreSQL Wrapper), RBAC & GPS
#   - PgRow, PgCursorWrapper, PgConnWrapper, get_db(), get_user_scope(), ensure_rbac_tables(), init_db()
# SEHEMU YA 3: Login, Logout, Usalama & Wasaidizi wa Wanafunzi
#   - landing_page(), login(), force_change_password(), set_lang(), logout(), enforce_security()
#   - normalize_form_lvl(), compute_f1_f4_statuses(), lookup_location_distance(), ensure_admission_columns()
#   - run_student_promotion(), demote_student_repeater(), check_january_auto_promotion()
# SEHEMU YA 4: Student Profile, Excel Templates & Admission Book
#   - student_profile(), build_styled_excel(), download_admission_excel(), download_admission_template()
#   - admitted_students(), admission_book() [inabeba: save_status_labels, add_admission, delete_selected,
#     bulk_status_update, bulk_fix_adm_no, update_full_student, bulk_upload_admission, confirm_bulk_duplicates,
#     upload_sis_pool, admit_from_sis, promote_smart, demote_smart, promote_all, promote_one, demote_one]
# SEHEMU YA 5: Taarifa za Shule, Matokeo ya NECTA, Super Admin & Dashboard
#   - school_info(), ensure_multischool_tables(), necta_results(), super_admin(), dashboard()
# SEHEMU YA 6: Panga Shule (School Setup) & Orodha ya Wanafunzi (Students)
#   - ensure_student_columns(), resolve_distance(), ensure_school_extra_cols(), school_setup(), students(), download_students_excel()
# SEHEMU YA 7: Walimu (Teachers), Teacher Profile, Users & Inventory
#   - ensure_teacher_columns(), teachers(), teacher_profile(), download_teachers_excel(), users(), inventory()
# SEHEMU YA 8: Ratiba ya Vipindi (Timetable) & Mitihani / Alama (Exams)
#   - format_teacher_tt(), timetable(), calc_necta_grade(), download_marks_template(), print_exam_sheet(), exams()
# SEHEMU YA 9: User Profile, SMS Gateway, Assessment Reports, Report Cards, RBAC & Backup
#   - profile(), get_division(), format_tz_phone(), send_tz_sms(), api_sms_balance(), get_necta_division()
#   - reports(), student_report_card(), users_admin(), backup_db(), restore_db()
# ==============================================================================

from flask import Flask, render_template, request, redirect, url_for, session, send_file, jsonify
import sqlite3, io, os, math, json, gzip
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from flask import request as _req

try:
    from mtaa import tanzania
except ImportError:
    tanzania = None

import jinja2
app = Flask(__name__)
app.jinja_loader = jinja2.ChoiceLoader([jinja2.FileSystemLoader("."), jinja2.FileSystemLoader("templates")])
app.permanent_session_lifetime = timedelta(minutes=15)
app.secret_key = 'kibungo_juu_secret_key_2026'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'kibungo_school.db')

_MC = [0.0, False]
def _is_maint():
    import time as _t
    if (_t.time() - _MC[0]) < 60: return _MC[1]
    try:
        c=get_db(); c.execute("CREATE TABLE IF NOT EXISTS system_settings (k TEXT PRIMARY KEY, v TEXT)"); r=c.execute("SELECT v FROM system_settings WHERE k='maint_mode'").fetchone(); c.close(); v=bool(r and str(r['v'])=='1'); _MC[:]=[_t.time(), v]; return v
    except Exception: return False
@app.route('/ping')
def _tsms_ping(): return {'ok':True,'maint':_is_maint()}
@app.route('/toggle_maintenance')
def _toggle_maint():
    if 'SUPER' not in str(session.get('role','')).upper() and session.get('user_id')!=1: return redirect(url_for('login'))
    nv = '0' if _is_maint() else '1'
    c=get_db(); c.execute("CREATE TABLE IF NOT EXISTS system_settings (k TEXT PRIMARY KEY, v TEXT)"); c.execute("INSERT OR REPLACE INTO system_settings (k,v) VALUES ('maint_mode',?)",(nv,)); c.commit(); c.close(); _MC[0]=0.0
    return redirect(request.referrer or url_for('dashboard'))
@app.context_processor
def _inject_maint():
    return {'maint_on': _is_maint()}
@app.before_request
def _tsms_t0():
    import time as _t; g._t0 = _t.perf_counter()
@app.after_request
def _tsms_t1(resp):
    import time as _t
    t0 = getattr(g, '_t0', None)
    if t0 is not None:
        sec = round(_t.perf_counter() - t0, 2)
        resp.headers['Server-Timing'] = f'py;dur={int(sec*1000)}'
    return resp
@app.before_request
def check_session_timeout():
    if request.endpoint not in ('login','static','_tsms_ping','_toggle_maint','landing') and _is_maint() and ('SUPER' not in str(session.get('role','')).upper()) and session.get('user_id')!=1:
        session.clear(); return redirect(url_for('login'))
    if 'user_id' in session:
        session.permanent = True
        now_ts = int(datetime.now().timestamp())
        last_act = session.get('last_activity', now_ts)
        if now_ts - last_act > 900:
            session.clear()
            return redirect(url_for('login', msg="Muda wako wa dakika 15 umeisha kwa sababu ya kutotumia mfumo. Ingia tena."))
        session['last_activity'] = now_ts

def optimize_database():
    try:
        conn = sqlite3.connect(DB_PATH, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA cache_size=-16000;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        for idx_sql in [
            "CREATE INDEX IF NOT EXISTS idx_students_school_form ON students(school_id, form_level, status)",
            "CREATE INDEX IF NOT EXISTS idx_students_reg ON students(school_id, reg_no)",
            "CREATE INDEX IF NOT EXISTS idx_exams_school_yr ON school_exams(school_id, exam_year, is_locked)",
            "CREATE INDEX IF NOT EXISTS idx_marks_lookup ON exam_marks(school_id, exam_id, subject_id, student_id)",
            "CREATE INDEX IF NOT EXISTS idx_marks_stu ON exam_marks(exam_id, student_id)",
            "DELETE FROM student_subjects WHERE id NOT IN (SELECT MIN(id) FROM student_subjects GROUP BY student_id, subject_id)",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_stusub_unique ON student_subjects(student_id, subject_id)",
            "CREATE TRIGGER IF NOT EXISTS trg_max10_student_subjects BEFORE INSERT ON student_subjects BEGIN SELECT RAISE(ABORT, 'MAX10_SUBS') WHERE (SELECT COUNT(DISTINCT subject_id) FROM student_subjects WHERE student_id = NEW.student_id) >= 10; END;",
            "CREATE INDEX IF NOT EXISTS idx_stusub_lookup ON student_subjects(student_id, subject_id)",
            "CREATE INDEX IF NOT EXISTS idx_users_school ON users(school_id, username)",
            "CREATE INDEX IF NOT EXISTS idx_teachers_school_st ON teachers(school_id, status)",
            "CREATE INDEX IF NOT EXISTS idx_schemes_school_st ON teacher_schemes(school_id, teacher_id, status)",
            "CREATE INDEX IF NOT EXISTS idx_scheme_rows_sid ON teacher_scheme_rows(scheme_id)",
            "CREATE INDEX IF NOT EXISTS idx_tsub_school ON teacher_subjects(school_id, teacher_id)"
        ]:
            try: conn.execute(idx_sql)
            except Exception: pass
        conn.commit()
        conn.close()
    except Exception:
        pass

optimize_database()




@app.after_request
def compress_response(response):
    if getattr(response, 'direct_passthrough', False):
        return response
    if _req.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'public, max-age=86400'
        return response
    response.headers['Cache-Control'] = 'private, max-age=20, stale-while-revalidate=60'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    if 'text/html' in (response.content_type or ''):
        html = response.get_data(as_text=True)
        if 'pwa_init.js' not in html:
            tag = chr(60)+'script src="/static/pwa_init.js" defer'+chr(62)+chr(60)+'/script'+chr(62)
            html = html + tag
            response.set_data(html)
    if (response.status_code < 200 or response.status_code >= 300 or 'Content-Encoding' in response.headers or 'gzip' not in _req.headers.get('Accept-Encoding', '').lower()):
        return response
        return response
    data = response.get_data()
    if len(data) < 500:
        return response
    gzip_data = gzip.compress(data, compresslevel=5)
    response.set_data(gzip_data)
    response.headers['Content-Encoding'] = 'gzip'
    response.headers['Content-Length'] = len(gzip_data)
    return response

MASTER_SUBJECTS = [
    ('011', 'CIVICS', 'CORE'), ('012', 'HISTORY', 'CORE'), ('013', 'GEOGRAPHY', 'CORE'),
    ('021', 'KISWAHILI', 'CORE'), ('022', 'ENGLISH LANGUAGE', 'CORE'), ('024', 'LITERATURE IN ENGLISH', 'ELECTIVE'),
    ('031', 'PHYSICS', 'SCIENCE'), ('032', 'CHEMISTRY', 'SCIENCE'), ('033', 'BIOLOGY', 'CORE'),
    ('041', 'BASIC MATHEMATICS', 'CORE'), ('042', 'ADDITIONAL MATHEMATICS', 'ELECTIVE'),
    ('061', 'COMMERCE', 'BUSINESS'), ('062', 'BOOK KEEPING', 'BUSINESS'),
    ('034', 'AGRICULTURAL SCIENCE', 'ELECTIVE'), ('036', 'INFORMATION AND COMPUTER STUDIES', 'ELECTIVE'),
    ('014', 'BIBLE KNOWLEDGE', 'RELIGIOUS'), ('015', 'ELIMU YA DINI YA KIISLAMU', 'RELIGIOUS')
]

class PgRow(dict):
    def __getitem__(self, key):
        return list(self.values())[key] if isinstance(key, int) else super().__getitem__(key)

class PgCursorWrapper:
    def __init__(self, cur): self._cur = cur
    def fetchone(self):
        r = self._cur.fetchone()
        return PgRow(r) if r is not None else None
    def fetchall(self): return [PgRow(r) for r in self._cur.fetchall()]
    @property
    def lastrowid(self):
        if getattr(self, '_cached_lastrowid', None) is not None:
            return self._cached_lastrowid
        try:
            r = self._cur.fetchone()
            return list(r.values())[0] if r else None
        except Exception:
            return None

class PgConnWrapper:
    def __init__(self, pg_conn): self._conn, self._lastrowid = pg_conn, None
    def cursor(self): return self
    @property
    def lastrowid(self): return self._lastrowid
    def _translate_sql(self, sql):
        import re
        s = sql.strip()
        if not s or s.upper().startswith("PRAGMA"): return None
        su = s.upper()
        if su.startswith(("CREATE TABLE", "ALTER TABLE", "CREATE INDEX")):
            if s in _DDL_SEEN: return None
            _DDL_SEEN.add(s)
        s = re.sub(r'INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT', 'SERIAL PRIMARY KEY', s, flags=re.IGNORECASE)
        s = re.sub(r'INSERT\s+OR\s+IGNORE\s+INTO', 'INSERT INTO', s, flags=re.IGNORECASE)
        if 'INSERT INTO' in s.upper() and 'OR IGNORE' in sql.upper() and 'ON CONFLICT' not in s.upper():
            s = s.rstrip(';') + ' ON CONFLICT DO NOTHING'
        s = re.sub(r'ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+(?!IF\s+NOT\s+EXISTS)', r'ALTER TABLE \1 ADD COLUMN IF NOT EXISTS ', s, flags=re.IGNORECASE)
        s = re.sub(r"DATE\(\s*'now'\s*\)", "CURRENT_DATE", s, flags=re.IGNORECASE)
        s = re.sub(r"DATETIME\(\s*'now'\s*\)", "CURRENT_TIMESTAMP", s, flags=re.IGNORECASE)  
        is_ign = bool(re.match(r'^\s*INSERT\s+OR\s+IGNORE\s+INTO\s+', s, re.I))
        is_rep = bool(re.match(r'^\s*INSERT\s+OR\s+REPLACE\s+INTO\s+', s, re.I))
        s = re.sub(r'^\s*INSERT\s+OR\s+(?:IGNORE|REPLACE)\s+INTO\s+', 'INSERT INTO ', s, flags=re.I)
        s = s.replace('?', '%s')
        if is_ign: s = s.rstrip(';') + ' ON CONFLICT DO NOTHING'
        elif is_rep:
            m_t = re.match(r'^INSERT\s+INTO\s+(\w+)\s*\(([^)]+)\)', s, re.I)
            if m_t:
                tbl_n, cols_s = m_t.group(1), m_t.group(2)
                cols = [c.strip() for c in cols_s.split(',')]
                self._ensure_conn(); c2 = self._conn.cursor()
                c2.execute("SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid=i.indrelid AND a.attnum=ANY(i.indkey) WHERE i.indrelid=%s::regclass AND (i.indisunique OR i.indisprimary)", (tbl_n,))
                pks = list(dict.fromkeys([r[0] for r in c2.fetchall() if r[0] != 'id']))
                upd = ', '.join([f"{c}=EXCLUDED.{c}" for c in cols if c not in pks])
                s = s.rstrip(';') + (f" ON CONFLICT ({','.join(pks)}) DO UPDATE SET {upd}" if (pks and upd) else " ON CONFLICT DO NOTHING")
        if s.upper().startswith('INSERT INTO') and 'RETURNING' not in s.upper() and 'ON CONFLICT' not in s.upper():
            s = s.rstrip(';') + ' RETURNING id'
        return s
    def _ensure_conn(self):
        import os, psycopg2
        if getattr(self._conn, 'closed', 0):
            u = os.environ.get('DATABASE_URL', '')
            if u.startswith('postgres://'): u = 'postgresql://' + u[11:]
            self._conn = psycopg2.connect(u, sslmode='require', keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=5)
    def execute(self, sql, params=()):
        import psycopg2, psycopg2.extras
        self._ensure_conn()
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        q = self._translate_sql(sql)
        if q is None: return PgCursorWrapper(cur)
        try: cur.execute(q, tuple(params) if params else ())
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            try: self._conn.close()
            except Exception: pass
            self._conn = type('C',(),{'closed':1})()
            self._ensure_conn()
            cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cur.execute(q, tuple(params) if params else ())
        except Exception as e:
            if 'RETURNING id' in q:
                self._conn.rollback()
                cur.execute(q.replace(' RETURNING id', ''), tuple(params) if params else ())
            else:
                self._conn.rollback()
                raise e
        if q.upper().startswith('INSERT INTO') and 'RETURNING id' in q:
            try:
                row = cur.fetchone()
                self._lastrowid = list(row.values())[0] if row else None
            except Exception: self._lastrowid = None
        w = PgCursorWrapper(cur)
        w._cached_lastrowid = self._lastrowid
        return w
    def executescript(self, script_sql):
        for stmt in script_sql.split(';'):
            if stmt.strip(): self.execute(stmt)
    def executemany(self, sql, seq_of_params):
        import psycopg2.extras
        rows = [tuple(p) for p in seq_of_params]
        if not rows: return
        self._ensure_conn()
        q = self._translate_sql(sql)
        if q is None: return
        cur = self._conn.cursor()
        psycopg2.extras.execute_batch(cur, q, rows, page_size=250)
    def commit(self): self._conn.commit()
    def close(self):
        if has_request_context() and getattr(g, '_tsms_db', None) is self: return
        self._real_close()
    def _real_close(self):
        try:
            self._conn.rollback()
        except Exception:
            pass
        if getattr(self, '_pool', None):
            try:
                self._pool.putconn(self._conn)
                return
            except Exception:
                pass
        try:
            self._conn.close()
        except Exception:
            pass

_PG_POOL = None
_DDL_SEEN = set()

from flask import g, has_request_context
@app.teardown_appcontext
def _close_req_db(exc=None):
    w = getattr(g, '_tsms_db', None)
    if w is not None:
        g._tsms_db = None
        try: w._real_close()
        except Exception: pass

def get_db():
    global _PG_POOL
    if has_request_context():
        cached = getattr(g, '_tsms_db', None)
        if cached is not None: return cached
    db_url = os.environ.get('DATABASE_URL', '').strip()
    if db_url:
        import psycopg2
        from psycopg2 import pool
        if db_url.startswith('postgres://'):
            db_url = db_url.replace('postgres://', 'postgresql://', 1)
        if _PG_POOL is None:
            _PG_POOL = pool.ThreadedConnectionPool(1, 6, db_url, connect_timeout=8, keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=5)
        try:
            raw_conn = _PG_POOL.getconn()
            if raw_conn.closed:
                _PG_POOL.putconn(raw_conn, close=True)
                raw_conn = _PG_POOL.getconn()
            w = PgConnWrapper(raw_conn)
            w._pool = _PG_POOL
            if has_request_context(): g._tsms_db = w
            if 'pg_idx' not in _SCHEMA_DONE:
                _SCHEMA_DONE.add('pg_idx')
                for qi in ['CREATE INDEX IF NOT EXISTS idx_pg_stu ON students(school_id,form_level,status)','CREATE INDEX IF NOT EXISTS idx_pg_att ON daily_attendance_records(school_id,att_date,person_type)','CREATE INDEX IF NOT EXISTS idx_pg_tt ON school_timetable(school_id,teacher_id)','CREATE INDEX IF NOT EXISTS idx_pg_exai ON teacher_ai_exams(school_id,id)','CREATE INDEX IF NOT EXISTS idx_pg_vlt ON academic_vault(school_id,category)','CREATE INDEX IF NOT EXISTS idx_pg_mk ON exam_marks(school_id,exam_id,subject_id,student_id)','CREATE INDEX IF NOT EXISTS idx_pg_ss ON student_subjects(student_id,subject_id)','CREATE INDEX IF NOT EXISTS idx_pg_tch ON teachers(school_id,status)','CREATE INDEX IF NOT EXISTS idx_pg_sch ON teacher_schemes(school_id,teacher_id,status)','CREATE INDEX IF NOT EXISTS idx_pg_nec ON necta_results_archive(school_id,centre_no,exam_type,exam_year)']:
                    try: w.execute(qi)
                    except Exception: pass
                try: w.commit()
                except Exception: pass
            return w
        except Exception:
            raw_conn = psycopg2.connect(db_url, connect_timeout=10)
            return PgConnWrapper(raw_conn)
    conn = sqlite3.connect('kibungo_school.db', timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
    except Exception:
        pass
    return conn

def init_advanced_exam_tables():
    try:
        conn = get_db()
        conn.execute('''CREATE TABLE IF NOT EXISTS marks (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, exam_id INTEGER, student_id INTEGER, subject_id INTEGER, score REAL, grade TEXT, remarks TEXT)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS exam_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, exam_id INTEGER,
            student_id INTEGER, candidate_no TEXT, sn INTEGER, UNIQUE(exam_id, student_id))''')
        conn.execute('''CREATE TABLE IF NOT EXISTS grade_remarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, exam_id INTEGER,
            form_level TEXT, grade_letter TEXT, class_teacher_remark TEXT DEFAULT '',
            head_teacher_remark TEXT DEFAULT '', closing_date TEXT DEFAULT '', opening_date TEXT DEFAULT '',
            UNIQUE(school_id, exam_id, form_level, grade_letter))''')
        conn.execute('''CREATE TABLE IF NOT EXISTS character_assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, exam_id INTEGER, student_id INTEGER,
            c901 TEXT DEFAULT 'B', c902 TEXT DEFAULT 'B', c903 TEXT DEFAULT 'B', c904 TEXT DEFAULT 'B',
            c905 TEXT DEFAULT 'B', c906 TEXT DEFAULT 'B', c907 TEXT DEFAULT 'B', c908 TEXT DEFAULT 'B',
            c909 TEXT DEFAULT 'B', c910 TEXT DEFAULT 'B', c911 TEXT DEFAULT 'B', UNIQUE(exam_id, student_id))''')
        conn.execute('''CREATE TABLE IF NOT EXISTS sms_settings (
            school_id INTEGER PRIMARY KEY, api_url TEXT DEFAULT '', api_key TEXT DEFAULT '', sender_id TEXT DEFAULT 'NEXTSMS')''')
        conn.execute('''CREATE TABLE IF NOT EXISTS sms_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, phone TEXT, sms_type TEXT,
            message TEXT, status TEXT, sent_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
        try: conn.execute("ALTER TABLE students ADD COLUMN admission_year INTEGER DEFAULT 2026")
        except Exception: pass
        conn.execute("UPDATE students SET admission_year=2026 WHERE admission_year IS NULL")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cand_exam ON exam_candidates(exam_id, student_id)")
        for sql_dt in ["ALTER TABLE grade_remarks ADD COLUMN closing_date TEXT DEFAULT ''", "ALTER TABLE grade_remarks ADD COLUMN opening_date TEXT DEFAULT ''"]:
            try: conn.execute(sql_dt)
            except Exception: pass
        conn.commit()
        conn.close()
    except Exception:
        pass

init_advanced_exam_tables()
try:
    from official_syllabus_engine import sync_official_json_to_db as _soj
    _c=get_db(); _soj(_c); _c.close()
except Exception: pass



def get_user_scope(conn, sid):
    import time as _t
    _sck = ('sc', sid, session.get('user_id'))
    if _sck in _NOTES_CACHE and (_t.time() - _NOTES_CACHE[_sck][0]) < 60: return _NOTES_CACHE[_sck][1]
    raw_role = str(session.get('role', 'ADMIN')).upper()
    roles = [r.strip() for r in raw_role.split(',') if r.strip()] or ['ADMIN']
    uid = session.get('user_id')
    u_row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    tid = u_row['teacher_id'] if (u_row and 'teacher_id' in u_row.keys() and u_row['teacher_id']) else 0
    if not tid and u_row:
        t_match = conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(full_name)=UPPER(?)", (sid, u_row['full_name'])).fetchone()
        if t_match:
            tid = t_match['id']
    class_duties = conn.execute("SELECT form_level, stream FROM class_teachers WHERE school_id=? AND teacher_id=?", (sid, tid)).fetchall() if tid else []
    sub_duties = conn.execute("SELECT form_level, stream, subject_id FROM teacher_subjects WHERE school_id=? AND teacher_id=?", (sid, tid)).fetchall() if tid else []
    is_full = any(r in ('ADMIN', 'HEAD', 'SUPERADMIN', 'PRINCIPAL') for r in roles) or (uid == 1)
    is_acad = ('ACADEMIC' in roles) or is_full
    _res_sc = {'roles': roles, 'is_full': is_full, 'is_acad': is_acad, 'teacher_id': tid, 'class_duties': class_duties, 'sub_duties': sub_duties}
    _NOTES_CACHE[_sck] = (_t.time(), _res_sc)
    return _res_sc

_SCHEMA_DONE = set()

def ensure_rbac_tables(conn, sid):
    if ('rbac', sid) in _SCHEMA_DONE: return
    _SCHEMA_DONE.add(('rbac', sid))
    conn.execute('''CREATE TABLE IF NOT EXISTS role_permissions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        role_name TEXT, perm_key TEXT, is_allowed INTEGER DEFAULT 1,
                        UNIQUE(school_id, role_name, perm_key))''')
    try: conn.execute("ALTER TABLE users ADD COLUMN teacher_id INTEGER DEFAULT 0")
    except Exception: pass
    conn.commit()

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS schools (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, reg_number TEXT, level TEXT DEFAULT 'O-Level',
                    region TEXT DEFAULT 'MOROGORO', district TEXT DEFAULT 'MOROGORO DC', division TEXT DEFAULT '',
                    ward TEXT DEFAULT 'KIBUNGO JUU', latitude REAL DEFAULT -6.8235, longitude REAL DEFAULT 37.6612)''')
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL, full_name TEXT NOT NULL, role TEXT NOT NULL, status TEXT DEFAULT 'Active')''')
    c.execute('''CREATE TABLE IF NOT EXISTS subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, code TEXT NOT NULL, name TEXT NOT NULL, category TEXT DEFAULT 'CORE')''')
    c.execute('''CREATE TABLE IF NOT EXISTS school_locations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, region TEXT, district TEXT, division TEXT, ward TEXT,
                    village TEXT NOT NULL, sub_village TEXT NOT NULL, latitude REAL DEFAULT 0.0, longitude REAL DEFAULT 0.0, distance_km REAL DEFAULT 0.0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS school_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, setting_type TEXT NOT NULL, value TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, reg_no TEXT UNIQUE NOT NULL, prems_number TEXT DEFAULT '',
                    first_name TEXT DEFAULT '', middle_name TEXT DEFAULT '', last_name TEXT DEFAULT '',
                    full_name TEXT NOT NULL, gender TEXT NOT NULL, dob TEXT DEFAULT '', umri TEXT DEFAULT '',
                    birth_cert_no TEXT DEFAULT '', place_of_birth TEXT DEFAULT '', form_level TEXT DEFAULT 'HAJAPANGIWA',
                    stream TEXT DEFAULT '-', combination TEXT DEFAULT 'GENERAL', is_repeater TEXT DEFAULT 'HAPANA',
                    orphan_status TEXT DEFAULT 'HAPANA', region TEXT DEFAULT '', district TEXT DEFAULT '', ward TEXT DEFAULT '',
                    village TEXT DEFAULT '', sub_village TEXT DEFAULT '', distance_km REAL DEFAULT 0.0,
                    home_address TEXT DEFAULT '', parent_name TEXT DEFAULT '', parent_phone TEXT DEFAULT '',
                    transfer_from TEXT DEFAULT '', status TEXT DEFAULT 'ACTIVE')''')
    c.execute('''CREATE TABLE IF NOT EXISTS student_subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER, subject_id INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS teachers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, nin TEXT UNIQUE, full_name TEXT NOT NULL,
                    gender TEXT NOT NULL, email TEXT DEFAULT '', phone TEXT DEFAULT '', subject TEXT DEFAULT '',
                    employment_type TEXT DEFAULT 'PERMANENT', roles TEXT DEFAULT 'SUBJECT TEACHER', status TEXT DEFAULT 'VERIFIED')''')
    c.execute('''CREATE TABLE IF NOT EXISTS class_teachers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, teacher_id INTEGER, form_level TEXT NOT NULL, stream TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS teacher_subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, teacher_id INTEGER, subject_id INTEGER, form_level TEXT NOT NULL, stream TEXT NOT NULL)''')

    if c.execute("SELECT COUNT(*) FROM schools").fetchone()[0] == 0:
        c.execute("INSERT INTO schools (name, reg_number, level, region, district, ward) VALUES ('KIBUNGO JUU SECONDARY SCHOOL', 'S.0001', 'O-Level', 'MOROGORO', 'MOROGORO DC', 'KIBUNGO JUU')")
        sid = c.lastrowid
        c.executemany("INSERT INTO users (school_id, username, password, full_name, role) VALUES (?, ?, ?, ?, ?)", [
            (sid, 'admin', '1234', 'Msimamizi Mkuu (Admin)', 'admin'),
            (sid, 'mkuu', '1234', 'Francis Kabwema (Headmaster)', 'headmaster'),
            (sid, 'mtaaluma', '1234', 'Mtaaluma wa Shule', 'academic')
        ])
        c.executemany("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?, ?, ?)", [
            (sid, 'STREAM', 'A'), (sid, 'STREAM', 'B'),
            (sid, 'COMBINATION', 'GENERAL'), (sid, 'COMBINATION', 'SCIENCE'), (sid, 'COMBINATION', 'ARTS')
        ])
    conn.commit()
    conn.close()

def calculate_gps_distance(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return round(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)

init_db()
# ==============================================================================
# SECTION YA 3: LOGIN, LOGOUT, USALAMA & WASAIDIZI WA WANAFUNZI
# DEF ZILIZOMO HUMU:
#   - landing_page(), login(), force_change_password(), set_lang(), logout(), enforce_security()
#   - normalize_form_lvl(), compute_f1_f4_statuses(), lookup_location_distance(), ensure_admission_columns()
#   - run_student_promotion(), demote_student_repeater(), check_january_auto_promotion()
# ==============================================================================
@app.route('/health')
def health_check(): return 'OK', 200

@app.route('/sw.js')
def pwa_sw():
    from flask import send_from_directory
    return send_from_directory('static', 'sw.js', mimetype='application/javascript')

@app.route('/ping')
def health_ping():
    return 'OK', 200

@app.route('/')
def landing_page():
    if 'user_id' in session:
        return redirect(url_for('edu_officer_portal') if any(r in str(session.get('role', '')).upper() for r in ('AEK','DSEO','DPEO')) else url_for('dashboard'))
    conn = get_db()
    try:
        schools_cnt = conn.execute("SELECT COUNT(*) AS c FROM schools").fetchone()['c']
        students_cnt = conn.execute("SELECT COUNT(*) AS c FROM students WHERE status='ACTIVE'").fetchone()['c']
    except Exception:
        schools_cnt, students_cnt = 1, 0
    conn.close()
    return render_template('landing.html', schools_cnt=schools_cnt, students_cnt=students_cnt)

@app.route('/register_school', methods=['GET', 'POST'])
def register_school_public():
    conn = get_db()
    ensure_multischool_tables(conn)
    ensure_school_extra_cols(conn)
    msg, err = '', ''
    if request.method == 'POST':
        s_name = request.form.get('school_name', '').strip().upper()
        reg_no = request.form.get('reg_number', '').strip().upper()
        necta_no = request.form.get('necta_reg_no', '').strip().upper() or reg_no
        reg_str = request.form.get('region', '').strip().upper()
        dist_str = request.form.get('district', '').strip().upper()
        counc_str = request.form.get('council', '').strip().upper()
        ward_str = request.form.get('ward', '').strip().upper()
        head_name = request.form.get('head_name', '').strip().upper()
        head_phone = request.form.get('head_phone', '').strip()
        head_user = request.form.get('head_username', '').strip().lower()
        head_pass = request.form.get('head_password', '').strip()

        if not (s_name and reg_no and head_user and len(head_pass) >= 4):
            err = "⚠️ Jaza taarifa zote muhimu (Jina la Shule, Namba ya Usajili, Username, na Password yenye herufi/namba 4+)."
        if not (s_name and reg_no and head_user and len(head_pass) >= 4):
            err = "⚠️ Jaza taarifa zote muhimu (Jina la Shule, Namba ya Usajili, Username, na Password yenye herufi/namba 4+)."
        elif True:
            import re as _re
            _norm_n = lambda x: _re.sub(r'\b(SHULE|YA|SEKONDARI|SECONDARY|SCHOOL|PRIMARY|MSINGI|HIGH)\b|[^A-Z0-9]', '', str(x or '').upper())
            _norm_r = lambda x: _re.sub(r'[^A-Z0-9]', '', str(x or '').upper())
            _dup = next((r for r in conn.execute("SELECT name,reg_number,necta_reg_no FROM schools").fetchall() if (_norm_n(r['name']) and _norm_n(r['name'])==_norm_n(s_name)) or (_norm_r(r['reg_number']) and _norm_r(r['reg_number']) in (_norm_r(reg_no),_norm_r(necta_no))) or (_norm_r(r['necta_reg_no']) and _norm_r(r['necta_reg_no']) in (_norm_r(reg_no),_norm_r(necta_no)))), None)
            if _dup: err = f"⚠️ ZUIO LA USAJILI: Shule ya {_dup['name']} (Reg: {_dup['reg_number']}) TAYARI IMESAJILIWA kwenye mfumo! Tafadhali ingia kwenye akaunti yako au wasiliana na Mtaalamu wa Mfumo."
        elif conn.execute("SELECT id FROM users WHERE LOWER(username)=LOWER(?)", (head_user,)).fetchone():
            err = f"⚠️ Jina la mtumiaji (Username) '{head_user}' tayari linatumika! Chagua jingine."
            if not err:
              for col_sc in ("reg_date", "necta_reg_no", "division", "ward", "village", "sub_village", "council", "ministry_name", "owner_name", "report_title", "max_students_per_stream", "std_periods_per_teacher"):
                try:
                    conn.execute(f"ALTER TABLE schools ADD COLUMN {col_sc} TEXT DEFAULT ''")
                    conn.commit()
                except Exception:
                    try: conn._conn.rollback()
                    except Exception: pass

            cur = conn.execute("""
                INSERT INTO schools (
                    name, reg_number, necta_reg_no, level, region, district, council,
                    division, ward, village, sub_village, reg_date,
                    ministry_name, owner_name, report_title, is_active
                ) VALUES (?,?,?,'O-Level',?,?,?,'',?,'','','',
                          'PRIME MINISTER''S OFFICE, REGIONAL ADMINISTRATION AND LOCAL GOVERNMENT',
                          'SERIKALI','STUDENT ACADEMIC REPORT',1)
            """, (s_name, reg_no, necta_no, reg_str, dist_str, counc_str, ward_str))
            new_sid = cur.lastrowid

            conn.execute('''CREATE TABLE IF NOT EXISTS teachers (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, nin TEXT, full_name TEXT NOT NULL,
                gender TEXT DEFAULT 'M', email TEXT DEFAULT '', phone TEXT DEFAULT '', subject TEXT DEFAULT '',
                employment_type TEXT DEFAULT 'PERMANENT', roles TEXT DEFAULT 'HEADMASTER', status TEXT DEFAULT 'ACTIVE')''')
            conn.commit()
            ensure_teacher_columns(conn)
            for tc_new in ('studied_subjects', 'form4_index', 'college_university'):
                try: conn.execute(f"ALTER TABLE teachers ADD COLUMN {tc_new} TEXT DEFAULT ''")
                except Exception: pass
            conn.commit()

            h_full = head_name or f"MKUU WA SHULE ({s_name})"
            parts_n = [p for p in h_full.split() if p]
            fn_h = parts_n[0] if parts_n else h_full
            mn_h = parts_n[1] if len(parts_n) > 2 else ''
            ln_h = parts_n[-1] if len(parts_n) > 1 else ''
            cur_t = conn.execute("""
                INSERT INTO teachers (
                    school_id, first_name, middle_name, last_name, full_name, gender,
                    phone, work_station, role_title, status
                ) VALUES (?,?,?,?,?,'M',?,?,'HEADMASTER','ACTIVE')
            """, (new_sid, fn_h, mn_h, ln_h, h_full, head_phone, s_name))
            new_tid = cur_t.lastrowid

            for col_u, c_def in (("phone", "TEXT DEFAULT ''"), ("teacher_id", "INTEGER DEFAULT 0")):
                try:
                    conn.execute(f"ALTER TABLE users ADD COLUMN {col_u} {c_def}")
                    conn.commit()
                except Exception:
                    try: conn._conn.rollback()
                    except Exception: pass

            conn.execute("INSERT INTO users (school_id, username, password, full_name, phone, role, teacher_id) VALUES (?,?,?,?,?, 'HEAD',?)",
                         (new_sid, head_user, generate_password_hash(head_pass), h_full, head_phone, new_tid or 0))
            for s_code, s_nm, s_cat in [
                ('011', 'CIVICS', 'CORE'), ('012', 'HISTORY', 'CORE'), ('013', 'GEOGRAPHY', 'CORE'),
                ('021', 'KISWAHILI', 'CORE'), ('022', 'ENGLISH LANGUAGE', 'CORE'), ('031', 'PHYSICS', 'SCIENCE'),
                ('032', 'CHEMISTRY', 'SCIENCE'), ('033', 'BIOLOGY', 'SCIENCE'), ('041', 'BASIC MATHEMATICS', 'CORE'),
                ('061', 'COMMERCE', 'BUSINESS'), ('062', 'BOOK KEEPING', 'BUSINESS'), ('036', 'INFORMATION AND COMPUTER STUDIES', 'ELECTIVE')
            ]:
                conn.execute("INSERT INTO subjects (school_id, code, name, category) VALUES (?,?,?,?)", (new_sid, s_code, s_nm, s_cat))
            for st_v in ('A', 'B'):
                conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?,'STREAM',?)", (new_sid, st_v))
            conn.commit()
            msg = f"✅ Hongera! Shule ya {s_name} ({reg_no}) imesajiliwa kikamilifu na Mkuu wa Shule ameingizwa kwenye orodha ya Walimu. Tumia Username '{head_user}' kuingia!"
 
    conn.close()
    return render_template('register_school.html', msg=msg, err=err)

@app.route('/login', methods=['GET', 'POST'])
def login():
    conn = get_db()
    try:
        conn.execute("ALTER TABLE users ADD COLUMN must_change_password INTEGER DEFAULT 0")
        conn.commit()
    except Exception:
        pass
    err = ''
    msg = request.args.get('msg', '')
    if request.method == 'POST':
        act = request.form.get('action', 'login')
        uname = request.form.get('username', '').strip()
        if act == 'forgot_password':
            u = conn.execute("SELECT id, username FROM users WHERE LOWER(username)=LOWER(?)", (uname,)).fetchone()
            if u:
                conn.execute("UPDATE users SET password=?, must_change_password=1 WHERE id=?", (generate_password_hash('1234'), u['id']))
                conn.commit()
                msg = f"Neno la siri la '{u['username']}' limerudishwa kuwa default (1234). Ingia sasa ili ubadilishe!"
            else:
                err = "Jina la mtumiaji (Username) halikupatikana kwenye mfumo!"
        else:
            pwd = request.form.get('password', '')
            u = conn.execute("SELECT * FROM users WHERE LOWER(username)=LOWER(?)", (uname,)).fetchone()
            pwd_ok = False
            if u:
                try:
                    pwd_ok = check_password_hash(u['password'], pwd)
                except Exception:
                    pwd_ok = False
                if not pwd_ok and str(u['password']) == str(pwd):
                    pwd_ok = True
            if u and pwd_ok:
                sch_chk = conn.execute("SELECT is_active, name FROM schools WHERE id=?", (u['school_id'],)).fetchone()
                if sch_chk and 'is_active' in sch_chk.keys() and sch_chk['is_active'] == 0 and u['id'] != 1:
                    conn.close()
                    return render_template('login.html', maint_on=_is_maint(), err=f"🔒 Akaunti ya {sch_chk['name']} imefungwa kwa muda. Wasiliana na Msimamizi Mkuu (0783 58 55 57).", msg='')
                session.clear()
                session['user_id'] = u['id']
                session['school_id'] = u['school_id']
                session['username'] = u['username']
                session['full_name'] = u['full_name']
                session['role'] = u['role']
                session['user_photo'] = u['photo_url'] if 'photo_url' in u.keys() else ''
                session['assigned_ward'] = (u['assigned_ward'] if 'assigned_ward' in u.keys() else '') or ''
                session['assigned_council'] = (u['assigned_council'] if 'assigned_council' in u.keys() else '') or ''
                if u['must_change_password'] == 1 or pwd == '1234':
                    session['force_pwd_change'] = True
                    conn.close()
                    return redirect(url_for('force_change_password'))
                conn.close()
                return redirect(url_for('dashboard'))
            else:
                err = "Jina la mtumiaji au neno la siri si sahihi!"
    return render_template('login.html', maint_on=_is_maint(), err=err, msg=msg)

@app.route('/force_change_password', methods=['GET', 'POST'])
def force_change_password():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    err = ''
    if request.method == 'POST':
        new_p = request.form.get('new_password', '').strip()
        conf_p = request.form.get('confirm_password', '').strip()
        if len(new_p) < 4 or new_p == '1234':
            err = "Neno la siri lazima liwe na herufi/namba zisizopungua 4 na lisiwe 1234!"
        elif new_p != conf_p:
            err = "Maneno ya siri hayafanani! Jaribu tena."
        else:
            conn = get_db()
            conn.execute("UPDATE users SET password=?, must_change_password=0 WHERE id=?", (generate_password_hash(new_p), session['user_id']))
            conn.commit()
            conn.close()
            session.pop('force_pwd_change', None)
            return redirect(url_for('dashboard'))
    return render_template('force_change_password.html', err=err)

@app.template_filter('initials')
def initials_filter(full_name):
    parts = [p.strip() for p in str(full_name or '').replace('(', ' ').replace(')', ' ').split() if p.strip() and p.strip().upper() not in ('ADMIN', 'HEADMASTER', 'HEADMISTRESS', 'MR', 'MRS', 'MS', 'SIR', 'MADAM')]
    if not parts:
        return ''
    return '. '.join(p[0].upper() for p in parts[:3]) + '.'

@app.template_filter('fromjson')
def fromjson_filter(val):
    try:
        return json.loads(val) if val else []
    except Exception:
        return []

_NOTES_CACHE = {}
@app.context_processor
def inject_leadership_notes():
    if 'user_id' not in session or not session.get('school_id'):
        return dict(global_notes=[], latest_note_id=0, allowed_targets=[], can_send_notes=False)
    conn = None
    try:
        conn = get_db()
        from messaging_engine import load_user_inbox, get_allowed_targets
        import time as _tm
        import time as _tm
        sid, uid = session['school_id'], int(session['user_id'])
        ck = (sid, uid)
        if ck in _NOTES_CACHE and (_tm.time() - _NOTES_CACHE[ck][0]) < 60: return _NOTES_CACHE[ck][1]
        ck = (sid, uid)
        if ck in _NOTES_CACHE and (_tm.time() - _NOTES_CACHE[ck][0]) < 60: return _NOTES_CACHE[ck][1]
        rl, fn = session.get('role', ''), session.get('full_name') or session.get('username') or ''
        vis, rk = load_user_inbox(conn, sid, uid, rl, fn)
        tgts = get_allowed_targets(conn, sid, uid, rl, fn)
        res_d = dict(global_notes=vis, latest_note_id=(vis[0]['id'] if vis else 0), allowed_targets=tgts, can_send_notes=(rk > 0))
        _NOTES_CACHE[ck] = (_tm.time(), res_d)
        return res_d
    except Exception:
        return dict(global_notes=[], latest_note_id=0, allowed_targets=[], can_send_notes=False)
    finally:
        if conn: conn.close()

@app.route('/mark_notes_read', methods=['POST'])
def mark_notes_read():
    if 'user_id' in session and session.get('school_id'):
        conn = get_db()
        from messaging_engine import record_note_reads
        record_note_reads(conn, session['school_id'], int(session['user_id']), session.get('role', ''), session.get('full_name') or '')
        conn.close()
    return ('', 204)
def set_lang(lang):
    if lang in ('sw', 'en'):
        session['lang'] = lang
    return redirect(request.referrer or url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('landing_page', msg="Umetoka kwenye mfumo kikamilifu (Logged out)."))

@app.before_request
def enforce_security():
    if request.path == '/':
        return
    open_paths = ('/login', '/logout', '/register_school', '/force_change_password', '/static/', '/sw.js')
    if any(request.path.startswith(p) for p in open_paths):
        return
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session.get('force_pwd_change'):
        return redirect(url_for('force_change_password'))
# ==============================================================================
# MWENDELEZO WA SECTION YA 3: WASAIDIZI WA WANAFUNZI
# ==============================================================================
def normalize_form_lvl(raw_f):
    s = str(raw_f or '').strip().upper().replace('.', '').replace('-', ' ')
    if s in ('1', 'F1', 'FORM 1', 'FORM ONE', 'FORM I', 'KIDATO CHA KWANZA'):
        return 'Form One'
    if s in ('2', 'F2', 'FORM 2', 'FORM TWO', 'FORM II', 'KIDATO CHA PILI'):
        return 'Form Two'
    if s in ('3', 'F3', 'FORM 3', 'FORM THREE', 'FORM III', 'KIDATO CHA TATU'):
        return 'Form Three'
    if s in ('4', 'F4', 'FORM 4', 'FORM FOUR', 'FORM IV', 'KIDATO CHA NNE'):
        return 'Form Four'
    if 'COMPLET' in s or 'MALIZA' in s:
        return 'COMPLETED'
    return str(raw_f or 'Form One').strip()

def compute_f1_f4_statuses(flvl, st_code='ACTIVE'):
    fl = normalize_form_lvl(flvl)
    st = str(st_code or 'ACTIVE').strip().upper()
    if st in ('TRANSFERRED', 'DROPPED', 'DECEASED'):
        if fl == 'Form One': return (st, st, st, st)
        if fl == 'Form Two': return ('ATTENDED', st, st, st)
        if fl == 'Form Three': return ('ATTENDED', 'ATTENDED', st, st)
        if fl == 'Form Four': return ('ATTENDED', 'ATTENDED', 'ATTENDED', st)
    if fl == 'Form One': return (st, '', '', '')
    if fl == 'Form Two': return ('ATTENDED', st, '', '')
    if fl == 'Form Three': return ('ATTENDED', 'ATTENDED', st, '')
    if fl == 'Form Four': return ('ATTENDED', 'ATTENDED', 'ATTENDED', st)
    if fl == 'COMPLETED': return ('ATTENDED', 'ATTENDED', 'ATTENDED', 'COMPLETED')
    return (st, '', '', '')

def lookup_location_distance(conn, sid, vil_txt, sub_txt):
    v_clean, s_clean = str(vil_txt or '').strip().upper(), str(sub_txt or '').strip().upper()
    if s_clean:
        row_l = conn.execute("SELECT distance_km FROM school_locations WHERE school_id=? AND UPPER(TRIM(sub_village))=? LIMIT 1", (sid, s_clean)).fetchone()
        if row_l and row_l['distance_km'] is not None:
            return str(row_l['distance_km'])
    if v_clean:
        row_l = conn.execute("SELECT distance_km FROM school_locations WHERE school_id=? AND UPPER(TRIM(village))=? LIMIT 1", (sid, v_clean)).fetchone()
        if row_l and row_l['distance_km'] is not None:
            return str(row_l['distance_km'])
    return ''

def ensure_admission_columns(conn):
    if 'ensure_admission_columns' in _SCHEMA_DONE: return
    _SCHEMA_DONE.add('ensure_admission_columns')
    new_cols = [
        ("prems_number", "TEXT DEFAULT ''"), ("primary_school", "TEXT DEFAULT ''"),
        ("date_admitted", "TEXT DEFAULT ''"), ("parent_education", "TEXT DEFAULT ''"),
        ("parent_occupation", "TEXT DEFAULT ''"), ("disability_status", "TEXT DEFAULT 'HAPANA'"),
        ("sponsor_org", "TEXT DEFAULT ''"), ("f1_status", "TEXT DEFAULT ''"),
        ("f2_status", "TEXT DEFAULT ''"), ("f3_status", "TEXT DEFAULT ''"),
        ("f4_status", "TEXT DEFAULT ''"), ("admission_remarks", "TEXT DEFAULT ''"),
        ("weight_kg", "TEXT DEFAULT ''"), ("height_cm", "TEXT DEFAULT ''"),
        ("birth_cert_no", "TEXT DEFAULT ''"), ("parent_nida", "TEXT DEFAULT ''"),
        ("photo_url", "TEXT DEFAULT ''")
    ]
    for col_n, col_def in new_cols:
        try:
            conn.execute(f"ALTER TABLE students ADD COLUMN {col_n} {col_def}")
            conn.commit()
        except Exception:
            try: conn._conn.rollback()
            except Exception: pass
    conn.execute("""CREATE TABLE IF NOT EXISTS sis_form_one_pool (
        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, prems_number TEXT,
        full_name TEXT, gender TEXT, dob TEXT, primary_school TEXT, parent_name TEXT,
        parent_phone TEXT, village TEXT, sub_village TEXT, admission_year INTEGER, is_admitted INTEGER DEFAULT 0)""")
    conn.commit()

def run_student_promotion(conn, sid, target_year, specific_student_id=None):
    rows = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (specific_student_id, sid)).fetchall() if specific_student_id else conn.execute("SELECT * FROM students WHERE school_id=? AND status='ACTIVE'", (sid,)).fetchall()
    count = 0
    for s in rows:
        if (s['status'] or '').upper() != 'ACTIVE':
            continue
        lvl = normalize_form_lvl(s['form_level'])
        f1, f2, f3, f4 = (s['f1_status'] or ''), (s['f2_status'] or ''), (s['f3_status'] or ''), (s['f4_status'] or '')
        rem = s['admission_remarks'] or ''
        new_lvl, new_status = lvl, 'ACTIVE'
        if lvl == 'Form One': f1, f2, new_lvl = 'ATTENDED', 'ACTIVE', 'Form Two'
        elif lvl == 'Form Two': f2, f3, new_lvl = 'ATTENDED', 'ACTIVE', 'Form Three'
        elif lvl == 'Form Three': f3, f4, new_lvl = 'ATTENDED', 'ACTIVE', 'Form Four'
        elif lvl == 'Form Four':
            f4, new_lvl, new_status = 'COMPLETED', 'COMPLETED', 'COMPLETED'
            rem = f"Amemaliza Kidato cha Nne (Completed) mwaka {target_year}"
        else: continue
        conn.execute("UPDATE students SET form_level=?, status=?, f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?", (new_lvl, new_status, f1, f2, f3, f4, rem, s['id'], sid))
        count += 1
    conn.commit()
    return count

def demote_student_repeater(conn, sid, student_id, reason=''):
    s = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (student_id, sid)).fetchone()
    if not s: return False
    lvl = normalize_form_lvl(s['form_level'])
    prev_map = {'Form Two': 'Form One', 'Form Three': 'Form Two', 'Form Four': 'Form Three', 'COMPLETED': 'Form Four'}
    new_lvl = prev_map.get(lvl, 'Form One')
    f1, f2, f3, f4 = compute_f1_f4_statuses(new_lvl, 'ACTIVE')
    rem = f"REPEATER ({new_lvl}) {reason}".strip()
    conn.execute("UPDATE students SET form_level=?, status='ACTIVE', is_repeater='NDIYO', f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?", (new_lvl, f1, f2, f3, f4, rem, student_id, sid))
    conn.commit()
    return True

def check_january_auto_promotion(conn, sid):
    now = datetime.now()
    cur_yr = str(now.year)
    row = conn.execute("SELECT value FROM school_settings WHERE school_id=? AND setting_type='LAST_AUTO_PROMOTE_YEAR'", (sid,)).fetchone()
    last_yr = row['value'] if row else ''
    if last_yr != cur_yr:
        if not last_yr:
            conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?, 'LAST_AUTO_PROMOTE_YEAR', ?)", (sid, cur_yr))
            conn.commit()
        elif now.month >= 1 and now.day >= 1:
            conn.execute("UPDATE students SET form_level='COMPLETED', status='COMPLETED', admission_remarks='COMPLETED' WHERE school_id=? AND form_level='Form Four' AND UPPER(COALESCE(f4_status,''))='ATTENDED'", (sid,))
            run_student_promotion(conn, sid, now.year)
            conn.execute("UPDATE school_settings SET value=? WHERE school_id=? AND setting_type='LAST_AUTO_PROMOTE_YEAR'", (cur_yr, sid))
            conn.commit()
# ==============================================================================
# SECTION YA 4: STUDENT PROFILE, EXCEL TEMPLATES & ADMISSION BOOK
# DEF ZILIZOMO HUMU:
#   - student_profile(), build_styled_excel(), download_admission_excel(), download_admission_template()
#   - admitted_students(), admission_book() [inabeba: save_status_labels, add_admission, delete_selected,
#     bulk_status_update, bulk_fix_adm_no, update_full_student, bulk_upload_admission, confirm_bulk_duplicates,
#     upload_sis_pool, admit_from_sis, promote_smart, demote_smart, promote_all, promote_one, demote_one]
# ==============================================================================
@app.route('/admitted_students')
def admitted_students():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()
    ensure_student_columns(conn)

    f_year = request.args.get('year', str(datetime.now().year))
    f_form = request.args.get('form', 'ALL')
    f_stream = request.args.get('stream', 'ALL')
    f_status = request.args.get('status', 'ACTIVE')
    q_txt = request.args.get('q', '').strip().upper()

    sql = "SELECT * FROM students WHERE school_id=?"
    params = [sid]
    if f_year and f_year != 'ALL':
        sql += " AND CAST(COALESCE(admission_year, 0) AS TEXT)=?"
        params.append(str(f_year))
    if f_status and f_status != 'ALL':
        sql += " AND UPPER(TRIM(COALESCE(status,'ACTIVE')))=?"
        params.append(f_status.upper())
    if f_form and f_form != 'ALL':
        sql += " AND form_level=?"
        params.append(f_form)
    if f_stream and f_stream != 'ALL':
        sql += " AND stream=?"
        params.append(f_stream)
    if q_txt:
        sql += " AND (UPPER(full_name) LIKE ? OR UPPER(reg_no) LIKE ?)"
        params.extend([f"%{q_txt}%", f"%{q_txt}%"])

    sql += " ORDER BY form_level ASC, stream ASC, full_name ASC"
    students_list = conn.execute(sql, tuple(params)).fetchall()

    sub_counts = {}
    for r in conn.execute("SELECT student_id, COUNT(*) AS cnt FROM student_subjects WHERE school_id=? GROUP BY student_id", (sid,)).fetchall():
        sub_counts[r['student_id']] = r['cnt']

    streams = [r['stream'] for r in conn.execute("SELECT DISTINCT stream FROM students WHERE school_id=? AND stream IS NOT NULL ORDER BY stream", (sid,)).fetchall()]
    for tc_new in ('studied_subjects', 'form4_index', 'college_university'):
        try: conn.execute(f"ALTER TABLE teachers ADD COLUMN {tc_new} TEXT DEFAULT ''")
        except Exception: pass
    conn.commit()
    from attendance_calendar_engine import ensure_attendance_tables, get_term_cards, get_person_att_stats
    if 'att_tbl' not in _SCHEMA_DONE:
        ensure_attendance_tables(conn); _SCHEMA_DONE.add('att_tbl')
    _tc = get_term_cards(conn, sid)
    _rq = sum(v['elapsed_days'] for v in _tc.values())
    att_map = {st['id']: get_person_att_stats(conn, sid, 'student', st['id'], _rq) for st in students_list}
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    conn.close()
    return render_template('students.html', school=school, students=students_list, att_map=att_map,
                           sub_counts=sub_counts, streams=streams,
                           f_form=f_form, f_stream=f_stream, f_status=f_status, q_txt=q_txt)

@app.route('/student_profile/<int:stu_id>', methods=['GET', 'POST'])
def student_profile(stu_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    ensure_admission_columns(conn)
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    stu = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (stu_id, sid)).fetchone()
    if not stu:
        conn.close()
        return redirect(url_for('admission_book'))

    msg = ''
    if request.method == 'POST':
        act = request.form.get('action', '')
        if act == 'update_student_profile':
            def keep_or_val(field_name, upper_case=False, fallback=''):
                v = request.form.get(field_name, '').strip()
                if not v:
                    old_v = stu[field_name] if field_name in stu.keys() and stu[field_name] is not None else fallback
                    return str(old_v).strip()
                return v.upper() if upper_case else v

            new_photo = stu['photo_url'] if 'photo_url' in stu.keys() and stu['photo_url'] else ''
            cam_b64 = request.form.get('captured_photo_data', '').strip()
            photo_file = request.files.get('photo_file')

            if cam_b64 and cam_b64.startswith('data:image'):
                import base64
                up_dir = os.path.join('static', 'uploads', 'students')
                os.makedirs(up_dir, exist_ok=True)
                _, encoded = cam_b64.split(',', 1)
                fname_safe = f"stu_cam_{sid}_{stu_id}_{int(datetime.now().timestamp())}.jpg"
                with open(os.path.join(up_dir, fname_safe), 'wb') as img_f:
                    img_f.write(base64.b64decode(encoded))
                new_photo = f"/static/uploads/students/{fname_safe}"
            elif photo_file and photo_file.filename:
                from werkzeug.utils import secure_filename
                up_dir = os.path.join('static', 'uploads', 'students')
                os.makedirs(up_dir, exist_ok=True)
                ext = os.path.splitext(secure_filename(photo_file.filename))[1].lower() or '.jpg'
                fname_safe = f"stu_{sid}_{stu_id}_{int(datetime.now().timestamp())}{ext}"
                photo_file.save(os.path.join(up_dir, fname_safe))
                new_photo = f"/static/uploads/students/{fname_safe}"
            elif request.form.get('photo_url_input', '').strip():
                new_photo = request.form.get('photo_url_input', '').strip()

            new_flvl = keep_or_val('form_level', False, 'Form One')
            new_st = keep_or_val('status', True, 'ACTIVE')
            f1_v, f2_v, f3_v, f4_v = compute_f1_f4_statuses(new_flvl, new_st)
            raw_rem = request.form.get('admission_remarks', '').strip()
            new_rem = raw_rem if raw_rem else (new_st if new_st in ('TRANSFERRED', 'DROPPED', 'DECEASED', 'COMPLETED') else keep_or_val('admission_remarks', False, 'ACTIVE'))

            conn.execute("""
                UPDATE students SET
                    photo_url=?, date_admitted=?, gender=?, dob=?, place_of_birth=?,
                    birth_cert_no=?, primary_school=?, form_level=?, stream=?,
                    parent_name=?, parent_nida=?, parent_phone=?, parent_education=?,
                    parent_occupation=?, village=?, sub_village=?, weight_kg=?,
                    height_cm=?, distance_km=?, orphan_status=?, disability_status=?,
                    sponsor_org=?, transfer_from=?, status=?, f1_status=?, f2_status=?,
                    f3_status=?, f4_status=?, admission_remarks=?
                WHERE id=? AND school_id=?
            """, (
                new_photo, keep_or_val('date_admitted'), keep_or_val('gender', True, 'ME'),
                keep_or_val('dob'), keep_or_val('place_of_birth', True), keep_or_val('birth_cert_no', True),
                keep_or_val('primary_school', True), new_flvl, keep_or_val('stream', True, 'A'),
                keep_or_val('parent_name', True), keep_or_val('parent_nida', True),
                keep_or_val('parent_phone'), keep_or_val('parent_education'),
                keep_or_val('parent_occupation', True), keep_or_val('village', True),
                keep_or_val('sub_village', True), keep_or_val('weight_kg'), keep_or_val('height_cm'),
                keep_or_val('distance_km'), keep_or_val('orphan_status', False, 'HAPANA'),
                keep_or_val('disability_status', False, 'HAPANA'), keep_or_val('sponsor_org', True),
                keep_or_val('transfer_from', True), new_st, f1_v, f2_v, f3_v, f4_v, new_rem, stu_id, sid
            ))
            conn.commit()
            stu = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (stu_id, sid)).fetchone()
            msg = "✅ Taarifa za Profile, picha, na vidato (F1–F4) vimesasishwa kikamilifu!"
    conn.close()
    return render_template('student_profile.html', school=school, stu=stu, s=stu, msg=msg)

def build_styled_excel(headers, rows, sheet_name="Sheet1", unlock_from_col=None):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, Protection
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]
    thin_side = Side(style='thin', color='1E293B')
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    hdr_fill = PatternFill(start_color='1E3A8A', end_color='1E3A8A', fill_type='solid')
    hdr_font = Font(bold=True, color='FFFFFF', size=11)
    body_font = Font(color='0F172A', size=10.5)

    ws.append(headers)
    for col_idx, h_val in enumerate(headers, start=1):
        c = ws.cell(row=1, column=col_idx)
        c.fill, c.font, c.border = hdr_fill, hdr_font, cell_border
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.protection = Protection(locked=True)

    for r_idx, r_data in enumerate(rows, start=2):
        ws.append(list(r_data))
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=r_idx, column=col_idx)
            c.font, c.border = body_font, cell_border
            c.alignment = Alignment(vertical='center', wrap_text=True)
            is_unlocked = (unlock_from_col is not None and col_idx >= unlock_from_col)
            c.protection = Protection(locked=not is_unlocked)

    if unlock_from_col is not None:
        start_extra = len(rows) + 2
        for r_idx in range(start_extra, start_extra + 200):
            for col_idx in range(unlock_from_col, len(headers) + 1):
                ws.cell(row=r_idx, column=col_idx).protection = Protection(locked=False)

    for col_idx, h_val in enumerate(headers, start=1):
        max_len = len(str(h_val or ''))
        for r_idx in range(2, len(rows) + 2):
            val = ws.cell(row=r_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col_idx)].width = max(max_len + 6, 14)

    ws.row_dimensions[1].height = 26
    ws.protection.sheet = True
    ws.protection.enable()
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out
# ==============================================================================
# MWENDELEZO WA SECTION YA 4: ADMISSION BOOK (SEHEMU YA 1A)
# ==============================================================================
@app.route('/admission_book', methods=['GET', 'POST'])
def admission_book():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip().upper() for r in str(session.get('role', '')).split(',')]
    if not any(r in ('ADMIN', 'HEAD', 'SUPER_ADMIN') for r in u_roles):
        return redirect(url_for('dashboard'))

    conn = get_db()
    sid = session['school_id']
    ensure_admission_columns(conn)
    check_january_auto_promotion(conn, sid)
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    msg = request.args.get('msg', '')

    def verify_head_password(pwd_input):
        if not pwd_input:
            return False
        admins = conn.execute("SELECT * FROM users WHERE school_id=?", (sid,)).fetchall()
        for u in admins:
            r_list = [r.strip().upper() for r in str(u['role'] or '').split(',')]
            if any(r in ('HEAD', 'ADMIN', 'SUPER_ADMIN') for r in r_list):
                p_hash = u['password_hash'] if 'password_hash' in u.keys() else (u['password'] if 'password' in u.keys() else '')
                if not p_hash:
                    continue
                try:
                    if check_password_hash(p_hash, pwd_input):
                        return True
                except Exception:
                    pass
                if str(p_hash) == str(pwd_input):
                    return True
        return False

    default_labels = {
        'ATTENDED': 'ATTENDED', 'ACTIVE': 'ACTIVE', 'TRANSFERRED': 'TRANSFERRED',
        'DROPPED': 'DROPPED', 'DECEASED': 'DECEASED', 'COMPLETED': 'COMPLETED', 'AMEHAMIA': 'AMEHAMIA'
    }
    lbl_row = conn.execute("SELECT value FROM school_settings WHERE school_id=? AND setting_type='ADM_STATUS_LABELS'", (sid,)).fetchone()
    status_labels = default_labels.copy()
    if lbl_row and lbl_row['value']:
        try:
            status_labels.update(json.loads(lbl_row['value']))
        except Exception:
            pass

    bad_rows = conn.execute("SELECT id, form_level, status, f1_status, f2_status, f3_status FROM students WHERE school_id=?", (sid,)).fetchall()
    for br in bad_rows:
        norm_fl = normalize_form_lvl(br['form_level'])
        f1_n, f2_n, f3_n, f4_n = compute_f1_f4_statuses(norm_fl, br['status'] or 'ACTIVE')
        if br['form_level'] != norm_fl or (norm_fl in ('Form Two', 'Form Three', 'Form Four') and not br['f1_status']):
            conn.execute("UPDATE students SET form_level=?, f1_status=?, f2_status=?, f3_status=?, f4_status=? WHERE id=?",
                         (norm_fl, f1_n, f2_n, f3_n, f4_n, br['id']))
    conn.commit()
# ==============================================================================
# MWENDELEZO WA SECTION YA 4: ADMISSION BOOK (SEHEMU YA 1B - ADD & LABELS)
# ==============================================================================
    if request.method == 'POST':
        act = request.form.get('action', '')
        if act == 'save_status_labels':
            head_pwd = request.form.get('head_password', '').strip()
            if not verify_head_password(head_pwd):
                return redirect(url_for('admission_book', msg="🔒 KOSA: Password ya Mkuu wa Shule si sahihi!"))
            new_lbls = {k: (request.form.get(f'lbl_{k}', '').strip().upper() or default_labels[k]) for k in default_labels}
            lbl_json = json.dumps(new_lbls)
            if lbl_row:
                conn.execute("UPDATE school_settings SET value=? WHERE school_id=? AND setting_type='ADM_STATUS_LABELS'", (lbl_json, sid))
            else:
                conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?, 'ADM_STATUS_LABELS', ?)", (sid, lbl_json))
            conn.commit()
            return redirect(url_for('admission_book', msg="✅ Lebo za hali (Status Labels) zimesasishwa!"))

        elif act == 'add_admission':
            reg_no = request.form.get('reg_no', '').strip().upper()
            prems_no = request.form.get('prems_number', '').strip().upper()
            date_adm = request.form.get('date_admitted', '').strip()
            full_name = request.form.get('full_name', '').strip().upper()
            gender = request.form.get('gender', 'ME').strip().upper()
            dob = request.form.get('dob', '').strip()
            pob = request.form.get('place_of_birth', '').strip().upper()
            b_cert = request.form.get('birth_cert_no', '').strip().upper()
            pri_sch = request.form.get('primary_school', '').strip().upper()
            form_lvl = normalize_form_lvl(request.form.get('form_level', 'Form One'))
            stream = request.form.get('stream', 'A').strip().upper()
            transfer_from = request.form.get('transfer_from', '').strip().upper()
            parent_name = request.form.get('parent_name', '').strip().upper()
            parent_nida = request.form.get('parent_nida', '').strip().upper()
            parent_phone = request.form.get('parent_phone', '').strip()
            parent_edu = request.form.get('parent_education', '').strip()
            parent_occ = request.form.get('parent_occupation', '').strip().upper()
            village = request.form.get('village', '').strip().upper()
            sub_village = request.form.get('sub_village', '').strip().upper()
            w_kg = request.form.get('weight_kg', '').strip()
            h_cm = request.form.get('height_cm', '').strip()
            dist_km = request.form.get('distance_km', '').strip() or lookup_location_distance(conn, sid, village, sub_village)
            orphan_st = request.form.get('orphan_status', 'HAPANA').strip()
            disab_st = request.form.get('disability_status', 'HAPANA').strip()
            sponsor = request.form.get('sponsor_org', '').strip().upper()
            adm_year = int(request.form.get('admission_year') or datetime.now().year)
            f1, f2, f3, f4 = compute_f1_f4_statuses(form_lvl, 'ACTIVE')
            custom_rem = request.form.get('admission_remarks', '').strip()
            rem = custom_rem if custom_rem else ('AMEHAMIA' if transfer_from else 'ACTIVE')
            try:
                conn.execute("""
                    INSERT INTO students (
                        school_id, reg_no, prems_number, full_name, gender, form_level, stream,
                        dob, place_of_birth, birth_cert_no, primary_school, parent_name, parent_nida,
                        parent_phone, parent_education, parent_occupation, village, sub_village,
                        weight_kg, height_cm, distance_km, orphan_status, disability_status,
                        sponsor_org, transfer_from, date_admitted, admission_year,
                        f1_status, f2_status, f3_status, f4_status, admission_remarks, status
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ACTIVE')
                """, (sid, reg_no, prems_no, full_name, gender, form_lvl, stream, dob, pob, b_cert, pri_sch, parent_name, parent_nida, parent_phone, parent_edu, parent_occ, village, sub_village, w_kg, h_cm, dist_km, orphan_st, disab_st, sponsor, transfer_from, date_adm, adm_year, f1, f2, f3, f4, rem))
                conn.commit()
                return redirect(url_for('admission_book', msg=f"✅ Mwanafunzi {full_name} ({reg_no}) amesajiliwa kwenye {form_lvl}!"))
            except Exception as e:
                return redirect(url_for('admission_book', msg=f"⚠️ Hitilafu: {str(e)}"))
        elif act == 'delete_selected':
            head_pwd = request.form.get('head_password', '').strip()
            ids = [x.strip() for x in request.form.getlist('selected_ids') if str(x).strip()]
            if not verify_head_password(head_pwd):
                return redirect(url_for('admission_book', msg="🔒 KOSA: Password ya Mkuu wa Shule si sahihi!"))
            if not ids:
                return redirect(url_for('admission_book', msg="⚠️ Weka tiki kwenye checkbox za wanafunzi unaotaka kuwafuta."))
            ph = ','.join(['?'] * len(ids))
            for tbl in ['exam_marks', 'exam_candidates', 'character_assessments', 'student_subjects']:
                try:
                    conn.execute(f"DELETE FROM {tbl} WHERE student_id IN ({ph})", ids)
                except Exception:
                    pass
            conn.execute(f"DELETE FROM students WHERE school_id=? AND id IN ({ph})", [sid] + ids)
            conn.commit()
            return redirect(url_for('admission_book', msg=f"🗑️ Wanafunzi {len(ids)} wamefutwa kabisa kwenye database!"))

        elif act == 'bulk_status_update':
            ids = [x.strip() for x in request.form.getlist('selected_ids') if str(x).strip()]
            new_st = request.form.get('bulk_new_status', '').strip().upper()
            rem_note = request.form.get('bulk_status_remark', '').strip()
            if not ids:
                return redirect(url_for('admission_book', msg="⚠️ Weka tiki kwenye checkbox za wanafunzi unaotaka kuwabadilishia Status kwanza!"))
            if new_st in ('ACTIVE', 'DROPPED', 'TRANSFERRED', 'DECEASED', 'COMPLETED', 'AMEHAMIA'):
                db_status = 'ACTIVE' if new_st == 'AMEHAMIA' else new_st
                ph = ','.join(['?'] * len(ids))
                for rw in conn.execute(f"SELECT id, form_level, admission_remarks FROM students WHERE school_id=? AND id IN ({ph})", [sid] + ids).fetchall():
                    f1, f2, f3, f4 = compute_f1_f4_statuses(rw['form_level'], db_status)
                    final_rem = rem_note if rem_note else new_st
                    conn.execute(
                        "UPDATE students SET status=?, f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?",
                        (db_status, f1, f2, f3, f4, final_rem, rw['id'], sid)
                    )
                conn.commit()
                return redirect(url_for('admission_book', msg=f"✅ Status ya wanafunzi {len(ids)} imebadilishwa kuwa {new_st}!"))
            return redirect(url_for('admission_book', msg=f"⚠️ Status '{new_st}' haitambuliki."))

        elif act == 'bulk_fix_adm_no':
            head_pwd = request.form.get('head_password', '').strip()
            if not verify_head_password(head_pwd):
                return redirect(url_for('admission_book', msg="🔒 KOSA: Password ya Mkuu wa Shule si sahihi!"))
            prefix = request.form.get('adm_prefix', '').strip().upper().rstrip('/')
            suffix = request.form.get('adm_suffix', '').strip().upper().lstrip('/')
            start_num = int(request.form.get('adm_start_num') or 1)
            digits_len = int(request.form.get('adm_digits') or 4)
            sort_by = request.form.get('adm_sort_by', 'NAME').strip().upper()
            ids = [x.strip() for x in request.form.getlist('selected_ids') if str(x).strip()]
            f_filter = request.form.get('filter_form', 'ALL').strip()
            y_filter = request.form.get('filter_year', 'ALL').strip()
            if ids:
                ph = ','.join(['?'] * len(ids))
                q_fix, p_fix = f"SELECT id FROM students WHERE school_id=? AND id IN ({ph})", [sid] + ids
            elif f_filter and f_filter != 'ALL':
                q_fix, p_fix = "SELECT id FROM students WHERE school_id=? AND form_level=?", [sid, f_filter]
                if y_filter and y_filter != 'ALL':
                    q_fix += " AND CAST(COALESCE(admission_year, 2026) AS TEXT)=?"
                    p_fix.append(y_filter)
            else:
                return redirect(url_for('admission_book', msg="⚠️ Chagua Kidato au weka tiki kwanza!"))
            q_fix += " ORDER BY full_name ASC" if sort_by == 'NAME' else " ORDER BY id ASC"
            rows_fix = conn.execute(q_fix, tuple(p_fix)).fetchall()
            cur_n = start_num
            for rw in rows_fix:
                new_reg = f"{prefix}/{str(cur_n).zfill(digits_len)}/{suffix}" if suffix else f"{prefix}/{str(cur_n).zfill(digits_len)}"
                conn.execute("UPDATE students SET reg_no=? WHERE id=? AND school_id=?", (new_reg, rw['id'], sid))
                cur_n += 1
            conn.commit()
            return redirect(url_for('admission_book', msg=f"✅ ADM NO za wanafunzi {len(rows_fix)} zimerekebishwa kikamilifu!"))
               
# ==============================================================================
# MWENDELEZO WA SECTION YA 4: ADMISSION BOOK (SEHEMU YA 2A - UPDATE & BULK EXCEL)
# ==============================================================================
        elif act == 'update_full_student':
            stu_id = request.form.get('student_id')
            old = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (stu_id, sid)).fetchone()
            if old:
                def keep_or_new(field_name, upper_case=False, default_fallback=''):
                    val = request.form.get(field_name, '').strip()
                    if not val:
                        old_v = old[field_name] if field_name in old.keys() and old[field_name] is not None else default_fallback
                        return str(old_v).strip()
                    return val.upper() if upper_case else val

                n_reg = keep_or_new('reg_no', True)
                n_prems = keep_or_new('prems_number', True)
                n_date = keep_or_new('date_admitted', False)
                n_name = keep_or_new('full_name', True)
                n_sex = keep_or_new('gender', True, 'ME')
                n_dob = keep_or_new('dob', False)
                n_pob = keep_or_new('place_of_birth', True)
                n_bcert = keep_or_new('birth_cert_no', True)
                n_pri = keep_or_new('primary_school', True)
                raw_f = request.form.get('form_level', '').strip()
                n_form = normalize_form_lvl(raw_f) if raw_f else old['form_level']
                n_str = keep_or_new('stream', True, 'A')
                n_pname = keep_or_new('parent_name', True)
                n_pnida = keep_or_new('parent_nida', True)
                n_pphone = keep_or_new('parent_phone', False)
                n_pedu = keep_or_new('parent_education', False)
                n_pocc = keep_or_new('parent_occupation', True)
                n_vil = keep_or_new('village', True)
                n_sub = keep_or_new('sub_village', True)
                n_w = keep_or_new('weight_kg', False)
                n_h = keep_or_new('height_cm', False)
                n_dist = keep_or_new('distance_km', False) or lookup_location_distance(conn, sid, n_vil, n_sub)
                n_orp = keep_or_new('orphan_status', False, 'HAPANA')
                n_dis = keep_or_new('disability_status', False, 'HAPANA')
                n_spo = keep_or_new('sponsor_org', True)
                n_st = keep_or_new('status', True, 'ACTIVE')
                n_rem = keep_or_new('admission_remarks', False)
                f1, f2, f3, f4 = compute_f1_f4_statuses(n_form, n_st)

                conn.execute("""
                    UPDATE students SET
                        reg_no=?, prems_number=?, date_admitted=?, full_name=?, gender=?,
                        dob=?, place_of_birth=?, birth_cert_no=?, primary_school=?, form_level=?, stream=?,
                        parent_name=?, parent_nida=?, parent_phone=?, parent_education=?, parent_occupation=?,
                        village=?, sub_village=?, weight_kg=?, height_cm=?, distance_km=?,
                        orphan_status=?, disability_status=?, sponsor_org=?, status=?,
                        f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=?
                    WHERE id=? AND school_id=?
                """, (
                    n_reg, n_prems, n_date, n_name, n_sex, n_dob, n_pob, n_bcert, n_pri, n_form, n_str,
                    n_pname, n_pnida, n_pphone, n_pedu, n_pocc, n_vil, n_sub, n_w, n_h, n_dist,
                    n_orp, n_dis, n_spo, n_st, f1, f2, f3, f4, n_rem, stu_id, sid
                ))
                conn.commit()
                return redirect(url_for('admission_book', msg=f"✅ Taarifa za {n_name} zimesasishwa!"))
# ==============================================================================
# MWENDELEZO WA SECTION YA 4: ADMISSION BOOK (SEHEMU YA 2B - BULK EXCEL & DUPLICATES)
# ==============================================================================
        elif act in ('bulk_upload_admission', 'confirm_bulk_duplicates'):
            import pandas as pd
            pending_rows = []
            decision = request.form.get('dup_decision', 'SKIP').strip().upper()

            if act == 'bulk_upload_admission':
                f = request.files.get('excel_file')
                if f and f.filename:
                    def clean_excel_num(val):
                        s = str(val or '').strip()
                        if s.endswith('.0'):
                            s = s[:-2]
                        return '' if s.upper() in ('NAN', 'NONE', 'NAT') else s

                    def clean_excel_phone(val):
                        s = clean_excel_num(val).replace(' ', '').replace('-', '')
                        if s.isdigit() and len(s) == 9 and not s.startswith('0'):
                            return '0' + s
                        return s

                    def clean_excel_date(val):
                        if val is None or str(val).strip() in ('', 'nan', 'NaN', 'NaT', 'None'):
                            return ''
                        if isinstance(val, datetime):
                            return val.strftime('%Y-%m-%d')
                        s = clean_excel_num(val)
                        try:
                            num_d = float(s)
                            if 10000 <= num_d <= 80000:
                                dt_conv = datetime(1899, 12, 30) + timedelta(days=int(num_d))
                                return dt_conv.strftime('%Y-%m-%d')
                        except Exception:
                            pass
                        return s[:10] if len(s) >= 10 and s[4] == '-' else s

                    df = pd.read_excel(f, dtype=str).fillna('')
                    df.columns = [str(c).strip().upper() for c in df.columns]
                    for _, r in df.iterrows():
                        r_no = clean_excel_num(r.get('ADM NO', '')).upper()
                        fname = str(r.get('JINA LA MWANAFUNZI', '')).strip().upper()
                        if not r_no or not fname:
                            continue
                        vil_v = str(r.get('KIJIJI', '')).strip().upper()
                        sub_v = str(r.get('KITONGOJI', '')).strip().upper()
                        raw_kidato = str(r.get('KIDATO CHA SASA', '') or r.get('KIDATO', 'Form One')).strip() or 'Form One'
                        raw_mwaka = clean_excel_num(r.get('MWAKA SAJILIWA', '') or r.get('MWAKA', ''))
                        ayr_val = int(raw_mwaka) if raw_mwaka.isdigit() else datetime.now().year
                        w_val = clean_excel_num(r.get('UZITO (KG)', r.get('UZITO', r.get('WEIGHT', ''))))
                        h_val = clean_excel_num(r.get('UREFU (CM)', r.get('UREFU', r.get('HEIGHT', ''))))
                        d_raw = clean_excel_num(r.get('UMBALI (KM)', r.get('UMBALI', r.get('DISTANCE', ''))))
                        pending_rows.append({
                            'reg_no': r_no,
                            'prems_number': clean_excel_num(r.get('PREMS NO', '')).upper(),
                            'date_admitted': clean_excel_date(r.get('TAREHE YA KUPOKELEWA', '')),
                            'full_name': fname,
                            'gender': str(r.get('JINSI', 'ME')).strip().upper(),
                            'dob': clean_excel_date(r.get('TAREHE YA KUZALIWA', '')),
                            'place_of_birth': str(r.get('MAHALI ALIPOZALIWA', '')).strip().upper(),
                            'birth_cert_no': clean_excel_num(r.get('CHETI CHA KUZALIWA', '')).upper(),
                            'primary_school': str(r.get('SHULE YA MSINGI', '')).strip().upper(),
                            'form_level': normalize_form_lvl(raw_kidato),
                            'stream': str(r.get('MKONDO', 'A')).strip().upper(),
                            'admission_year': ayr_val,
                            'transfer_from': str(r.get('SHULE ALIYOTOKA', '')).strip().upper(),
                            'parent_name': str(r.get('JINA LA MZAZI', '')).strip().upper(),
                            'parent_nida': clean_excel_num(r.get('NIDA YA MZAZI', '')).upper(),
                            'parent_phone': clean_excel_phone(r.get('SIMU YA MZAZI', '')),
                            'parent_education': str(r.get('ELIMU YA MZAZI', '')).strip(),
                            'parent_occupation': str(r.get('KAZI YA MZAZI', '')).strip().upper(),
                            'village': vil_v, 'sub_village': sub_v,
                            'weight_kg': w_val, 'height_cm': h_val,
                            'distance_km': d_raw or lookup_location_distance(conn, sid, vil_v, sub_v),
                            'orphan_status': str(r.get('YATIMA', 'HAPANA')).strip(),
                            'disability_status': str(r.get('ULEMAVU', 'HAPANA')).strip(),
                            'sponsor_org': str(r.get('SHIRIKA', '')).strip().upper(),
                            'admission_remarks': str(r.get('REMARKS', '')).strip()
                        })
           

            else:
                try:
                    pending_rows = json.loads(request.form.get('staged_duplicates_json', '[]'))
                except Exception:
                    pending_rows = []

            existing_stus = conn.execute("SELECT id, reg_no, prems_number, full_name FROM students WHERE school_id=?", (sid,)).fetchall()
            exact_3_blocked, partial_dups, added_cnt = [], [], 0

            for item in pending_rows:
                i_reg, i_prems = item['reg_no'], item['prems_number']
                i_name = ' '.join(item['full_name'].split())
                match_type = ''
                for ex in existing_stus:
                    e_reg = str(ex['reg_no'] or '').strip().upper()
                    e_prems = str(ex['prems_number'] or '').strip().upper()
                    e_name = ' '.join(str(ex['full_name'] or '').strip().upper().split())
                    same_reg = bool(i_reg and e_reg and i_reg == e_reg)
                    same_prems = bool(i_prems and e_prems and i_prems == e_prems)
                    same_name = bool(i_name and e_name and i_name == e_name)
                    if same_reg and same_prems and same_name:
                        match_type = 'EXACT_3'
                        break
                    elif same_reg or same_prems or same_name:
                        reasons = [lbl for cond, lbl in [(same_name, "Majina Matatu"), (same_prems, "PREMS NO"), (same_reg, "ADM NO")] if cond]
                        match_type = 'PARTIAL:' + ', '.join(reasons)

                if match_type == 'EXACT_3':
                    exact_3_blocked.append(f"{i_name} ({i_reg})")
                    continue
                if match_type.startswith('PARTIAL:') and act == 'bulk_upload_admission':
                    item['dup_reason'] = match_type.replace('PARTIAL:', '')
                    partial_dups.append(item)
                    continue
                if match_type.startswith('PARTIAL:') and act == 'confirm_bulk_duplicates' and decision == 'SKIP':
                    continue

                flvl, ayr, tfrom = item['form_level'], item['admission_year'], item['transfer_from']
                rem = item['admission_remarks'] or ('AMEHAMIA' if tfrom else 'ACTIVE')
                f1, f2, f3, f4 = compute_f1_f4_statuses(flvl, 'ACTIVE')
                conn.execute("""
                    INSERT INTO students (
                        school_id, reg_no, prems_number, date_admitted, full_name, gender, dob,
                        place_of_birth, birth_cert_no, primary_school, form_level, stream, transfer_from,
                        parent_name, parent_nida, parent_phone, parent_education, parent_occupation,
                        village, sub_village, weight_kg, height_cm, distance_km,
                        orphan_status, disability_status, sponsor_org,
                        admission_year, f1_status, f2_status, f3_status, f4_status, admission_remarks, status
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ACTIVE')
                """, (
                    sid, i_reg, i_prems, item['date_admitted'], i_name, item['gender'], item['dob'],
                    item['place_of_birth'], item['birth_cert_no'], item['primary_school'], flvl, item['stream'], tfrom,
                    item['parent_name'], item['parent_nida'], item['parent_phone'], item['parent_education'], item['parent_occupation'],
                    item['village'], item['sub_village'], item['weight_kg'], item['height_cm'], item['distance_km'],
                    item['orphan_status'], item['disability_status'], item['sponsor_org'], ayr, f1, f2, f3, f4, rem
                ))
                added_cnt += 1

            conn.commit()
            if partial_dups:
                session['pending_bulk_dups'] = partial_dups
            else:
                session.pop('pending_bulk_dups', None)

            parts_msg = [f"📤 Wanafunzi {added_cnt} wamepakiwa."]
            if exact_3_blocked:
                parts_msg.append(f"⛔ WAMEKATALIWA (ADM NO, PREMS NO na Majina vyote 3 vinafanana): {', '.join(exact_3_blocked[:5])}.")
            if partial_dups:
                parts_msg.append(f"⚠️ Wanafunzi {len(partial_dups)} wana baadhi ya taarifa zinazofanana — amua chini!")
            return redirect(url_for('admission_book', msg=" ".join(parts_msg)))
# ==============================================================================
# MWENDELEZO WA SECTION YA 4: ADMISSION BOOK (SEHEMU YA 3A - SIS POOL)
# ==============================================================================
        elif act == 'upload_sis_pool':
            f = request.files.get('sis_file')
            if f and f.filename:
                import pandas as pd
                df = pd.read_excel(f).fillna('')
                cnt = 0
                for _, r in df.iterrows():
                    p_no = str(r.get('PREMS NO', '')).strip().upper()
                    fname = str(r.get('JINA LA MWANAFUNZI', '')).strip().upper()
                    if not fname:
                        continue
                    conn.execute("""
                        INSERT INTO sis_form_one_pool (
                            school_id, prems_number, full_name, gender, dob, primary_school,
                            parent_name, parent_phone, village, sub_village, admission_year, is_admitted
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,0)
                    """, (
                        sid, p_no, fname, str(r.get('JINSI', 'ME')).strip().upper(),
                        str(r.get('TAREHE YA KUZALIWA', '')).strip(),
                        str(r.get('SHULE YA MSINGI ALIYOHITIMU', '')).strip().upper(),
                        str(r.get('JINA LA MZAZI', '')).strip().upper(),
                        str(r.get('SIMU YA MZAZI', '')).strip(),
                        str(r.get('KIJIJI', '')).strip().upper(),
                        str(r.get('KITONGOJI', '')).strip().upper(),
                        int(r.get('MWAKA') or datetime.now().year)
                    ))
                    cnt += 1
                conn.commit()
                return redirect(url_for('admission_book', msg=f"🎓 Wanafunzi {cnt} wa SIS Form One wamepakiwa!"))

        elif act == 'admit_from_sis':
            pool_id = request.form.get('pool_id')
            p_row = conn.execute("SELECT * FROM sis_form_one_pool WHERE id=? AND school_id=?", (pool_id, sid)).fetchone()
            if p_row and not p_row['is_admitted']:
                yr = p_row['admission_year'] or datetime.now().year
                tot_cnt = conn.execute("SELECT COUNT(*) AS c FROM students WHERE school_id=?", (sid,)).fetchone()['c'] + 1
                reg_code = (school['reg_number'] or 'S2878').replace('.', '').upper()
                auto_adm = f"{reg_code}/{tot_cnt:04d}/{yr}"
                today_str = datetime.now().strftime('%Y-%m-%d')
                dist_v = lookup_location_distance(conn, sid, p_row['village'], p_row['sub_village'])
                rem = f"Amesajiliwa Form One ({yr}) kutoka {p_row['primary_school'] or 'Shule ya Msingi'}"
                conn.execute("""
                    INSERT INTO students (
                        school_id, reg_no, prems_number, date_admitted, full_name, gender, dob,
                        primary_school, form_level, stream, parent_name, parent_phone,
                        village, sub_village, distance_km, admission_year, f1_status, admission_remarks, status
                    ) VALUES (?,?,?,?,?,?,?,?,'Form One','A',?,?,?,?,?,?,?,'ACTIVE',?,'ACTIVE')
                """, (
                    sid, auto_adm, p_row['prems_number'], today_str, p_row['full_name'],
                    p_row['gender'], p_row['dob'], p_row['primary_school'],
                    p_row['parent_name'], p_row['parent_phone'], p_row['village'],
                    p_row['sub_village'], dist_v, yr, 'JOINED', rem
                ))
                conn.execute("UPDATE sis_form_one_pool SET is_admitted=1 WHERE id=?", (pool_id,))
                conn.commit()
                return redirect(url_for('admission_book', msg=f"✅ {p_row['full_name']} amekubaliwa (ADMITTED) kwa Namba {auto_adm}!"))
# ==============================================================================
# MWENDELEZO WA SECTION YA 4: ADMISSION BOOK (SEHEMU YA 3B - PROMOTE & DEMOTE)
# ==============================================================================
        elif act == 'promote_smart':
            head_pwd = request.form.get('head_password', '').strip()
            if not verify_head_password(head_pwd):
                return redirect(url_for('admission_book', msg="🔒 KOSA: Password ya Mkuu wa Shule si sahihi! Kupandisha vidato kumesitishwa."))
            ids = [x.strip() for x in request.form.getlist('selected_ids') if str(x).strip()]
            f_filter = request.form.get('filter_form', 'ALL').strip()
            y_filter = request.form.get('filter_year', 'ALL').strip()
            next_map = {'Form One': 'Form Two', 'Form Two': 'Form Three', 'Form Three': 'Form Four', 'Form Four': 'COMPLETED'}
            if ids:
                ph = ','.join(['?'] * len(ids))
                targets = conn.execute(f"SELECT id, form_level FROM students WHERE school_id=? AND status='ACTIVE' AND id IN ({ph})", [sid] + ids).fetchall()
            elif f_filter and f_filter != 'ALL':
                q_p = "SELECT id, form_level FROM students WHERE school_id=? AND status='ACTIVE' AND form_level=?"
                p_list = [sid, f_filter]
                if y_filter and y_filter != 'ALL':
                    q_p += " AND CAST(COALESCE(admission_year, 2026) AS TEXT)=?"
                    p_list.append(y_filter)
                targets = conn.execute(q_p, tuple(p_list)).fetchall()
            else:
                return redirect(url_for('admission_book', msg="⚠️ Chagua Kidato kwenye kichujio au weka tiki kwenye checkbox kwanza!"))

            p_cnt = 0
            for t in targets:
                cur_norm = normalize_form_lvl(t['form_level'])
                if cur_norm == 'Form Four':
                    conn.execute("UPDATE students SET f1_status='ATTENDED', f2_status='ATTENDED', f3_status='ATTENDED', f4_status='ATTENDED', admission_remarks='ACTIVE', status='ACTIVE' WHERE id=? AND school_id=?", (t['id'], sid))
                    p_cnt += 1
                else:
                    nxt = next_map.get(cur_norm)
                    if nxt:
                        f1, f2, f3, f4 = compute_f1_f4_statuses(nxt, 'ACTIVE')
                        conn.execute("UPDATE students SET form_level=?, status='ACTIVE', f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks='ACTIVE' WHERE id=? AND school_id=?", (nxt, f1, f2, f3, f4, t['id'], sid))
                        p_cnt += 1
            conn.commit()
            return redirect(url_for('admission_book', msg=f"🎓 Wanafunzi {p_cnt} wamepandishwa kidato kikamilifu kwa idhini ya Mkuu wa Shule!"))

        elif act == 'demote_smart':
            head_pwd = request.form.get('head_password', '').strip()
            if not verify_head_password(head_pwd):
                return redirect(url_for('admission_book', msg="🔒 KOSA: Password ya Mkuu wa Shule si sahihi!"))
            ids = [x.strip() for x in request.form.getlist('selected_ids') if str(x).strip()]
            single_id = request.form.get('single_student_id', '').strip()
            if single_id and single_id not in ids:
                ids.append(single_id)
            demote_mode = request.form.get('demote_mode', 'REPEATER').strip().upper()
            from_form_raw = request.form.get('from_form', '').strip()
            to_form_raw = request.form.get('to_form', '').strip()
            from_form_sel = normalize_form_lvl(from_form_raw) if from_form_raw else ''
            to_form_sel = normalize_form_lvl(to_form_raw) if to_form_raw else ''
            prev_map = {'Form Two': 'Form One', 'Form Three': 'Form Two', 'Form Four': 'Form Three', 'COMPLETED': 'Form Four'}

            if ids:
                ph = ','.join(['?'] * len(ids))
                targets = conn.execute(f"SELECT id, full_name, form_level FROM students WHERE school_id=? AND id IN ({ph})", [sid] + ids).fetchall()
            elif from_form_sel:
                all_sch = conn.execute("SELECT id, full_name, form_level FROM students WHERE school_id=? AND status='ACTIVE'", (sid,)).fetchall()
                targets = [r for r in all_sch if normalize_form_lvl(r['form_level']) == from_form_sel]
            else:
                targets = []

            if not targets:
                return redirect(url_for('admission_book', msg="⚠️ HAKUNA ALIYERUDISHWA: Weka tiki kwenye wanafunzi au chagua Kidato Anachotoka!"))

            d_cnt = 0
            for t in targets:
                cur_norm = normalize_form_lvl(t['form_level'])
                target_prv = to_form_sel if to_form_sel else prev_map.get(cur_norm)
                if target_prv and target_prv != cur_norm:
                    f1, f2, f3, f4 = compute_f1_f4_statuses(target_prv, 'ACTIVE')
                    rem_val = 'REPEATER' if demote_mode == 'REPEATER' else 'ACTIVE'
                    conn.execute("UPDATE students SET form_level=?, status='ACTIVE', f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?", (target_prv, f1, f2, f3, f4, rem_val, t['id'], sid))
                    d_cnt += 1
            conn.commit()
            if d_cnt > 0:
                return redirect(url_for('admission_book', msg=f"✅ MAFANIKIO: Wanafunzi {d_cnt} wamerudishwa hadi {to_form_sel or 'Kidato cha Nyuma'}!"))
            return redirect(url_for('admission_book', msg=f"⚠️ HAKUNA ALIYEBADILIKA: Tayari wapo {to_form_sel} au kidato cha chini."))

    sel_year = request.args.get('year', str(datetime.now().year))
    sel_form = request.args.get('form', 'ALL')
    query = "SELECT * FROM students WHERE school_id=?"
    params = [sid]
    if sel_year and sel_year != 'ALL':
        query += " AND CAST(COALESCE(admission_year, 2026) AS TEXT)=?"
        params.append(sel_year)
    if sel_form and sel_form != 'ALL':
        query += " AND form_level=?"
        params.append(sel_form)
    query += " ORDER BY reg_no ASC"

    students_list = conn.execute(query, tuple(params)).fetchall()
    sis_pool = conn.execute("SELECT * FROM sis_form_one_pool WHERE school_id=? AND is_admitted=0 ORDER BY full_name ASC", (sid,)).fetchall()
    years_rows = conn.execute("SELECT DISTINCT COALESCE(admission_year, 2026) AS y FROM students WHERE school_id=? ORDER BY y DESC", (sid,)).fetchall()
    conn.close()
    return render_template('admission_book.html', school=school, students=students_list, sis_pool=sis_pool, sel_year=sel_year, sel_form=sel_form, years=[str(r['y']) for r in years_rows] or [str(datetime.now().year)], msg=msg, pending_dups=session.get('pending_bulk_dups', []), status_labels=status_labels)
# ==============================================================================
# SECTION YA 5: TAARIFA ZA SHULE, MATOKEO YA NECTA, SUPER ADMIN & DASHBOARD
# DEF ZILIZOMO HUMU:
#   - school_info(), ensure_multischool_tables(), necta_results() [build_name_map, fetch_necta_url]
#   - super_admin(), dashboard()
# ==============================================================================
@app.route('/school_info')
def school_info():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    teachers = conn.execute("SELECT * FROM teachers WHERE school_id=? ORDER BY id ASC", (sid,)).fetchall()
    conn.close()
    return render_template('school_info.html', school=school, teachers=teachers, cur_year=datetime.now().year)

def ensure_multischool_tables(conn):
    if 'ensure_multischool_tables' in _SCHEMA_DONE: return
    _SCHEMA_DONE.add('ensure_multischool_tables')
    try:
        conn.execute("ALTER TABLE schools ADD COLUMN is_active INTEGER DEFAULT 1")
        conn.commit()
    except Exception:
        try:
            conn._conn.rollback()
        except Exception:
            pass
    conn.execute("""CREATE TABLE IF NOT EXISTS joint_exams (
        id INTEGER PRIMARY KEY AUTOINCREMENT, exam_name TEXT, form_level TEXT,
        term TEXT, exam_year INTEGER, is_locked INTEGER DEFAULT 0, created_at TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS joint_exam_schools (
        id INTEGER PRIMARY KEY AUTOINCREMENT, joint_exam_id INTEGER, school_id INTEGER,
        local_exam_id INTEGER, UNIQUE(joint_exam_id, school_id))""")
    conn.commit()

# ==============================================================================
# MWENDELEZO WA SECTION YA 5: SUPER ADMIN & DASHBOARD
# ==============================================================================
@app.route('/super_admin', methods=['GET', 'POST'])
def super_admin():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip().upper() for r in str(session.get('role', '')).split(',')]
    if 'SUPER_ADMIN' not in u_roles and session.get('user_id') != 1:
        return redirect(url_for('dashboard'))
    conn = get_db()
    ensure_multischool_tables(conn)
    ensure_school_extra_cols(conn)
    msg = request.args.get('msg', '')

    if request.method == 'POST':
        act = request.form.get('action', '')
        if act == 'register_new_school':
            s_name = request.form.get('school_name', '').strip().upper()
            reg_no = request.form.get('reg_number', '').strip().upper()
            necta_no = request.form.get('necta_reg_no', '').strip().upper() or reg_no
            reg_str = request.form.get('region', '').strip().upper()
            dist_str = request.form.get('district', '').strip().upper()
            counc_str = request.form.get('council', '').strip().upper()
            ward_str = request.form.get('ward', '').strip().upper()
            head_name = request.form.get('head_name', '').strip().upper()
            head_user = request.form.get('head_username', '').strip().lower()
            head_pass = request.form.get('head_password', '123456').strip()

            if s_name and reg_no and head_user:
                cur = conn.execute("""
                    INSERT INTO schools (
                        name, reg_number, necta_reg_no, level, region, district, council,
                        ward, owner_name, report_title, is_active
                    ) VALUES (?,?,?,'O-Level',?,?,?,?,'SERIKALI','STUDENT ACADEMIC REPORT',1)
                """, (s_name, reg_no, necta_no, reg_str, dist_str, counc_str, ward_str))
                new_sid = cur.lastrowid
                conn.execute("INSERT INTO users (school_id, username, password, full_name, role) VALUES (?,?,?,?, 'HEAD')",
                (new_sid, head_user, generate_password_hash(head_pass), head_name or f"MKUU WA SHULE ({s_name})"))
                for s_code, s_nm, s_cat in [
                    ('011', 'CIVICS', 'CORE'), ('012', 'HISTORY', 'CORE'), ('013', 'GEOGRAPHY', 'CORE'),
                    ('021', 'KISWAHILI', 'CORE'), ('022', 'ENGLISH LANGUAGE', 'CORE'), ('031', 'PHYSICS', 'SCIENCE'),
                    ('032', 'CHEMISTRY', 'SCIENCE'), ('033', 'BIOLOGY', 'SCIENCE'), ('041', 'BASIC MATHEMATICS', 'CORE'),
                    ('061', 'COMMERCE', 'BUSINESS'), ('062', 'BOOK KEEPING', 'BUSINESS'), ('036', 'INFORMATION AND COMPUTER STUDIES', 'ELECTIVE')
                ]:
                    conn.execute("INSERT INTO subjects (school_id, code, name, category) VALUES (?,?,?,?)", (new_sid, s_code, s_nm, s_cat))
                for st_v in ('A', 'B'):
                    conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?,'STREAM',?)", (new_sid, st_v))
                conn.execute('''CREATE TABLE IF NOT EXISTS timetable_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    period_no INTEGER, start_time TEXT, end_time TEXT,
                    period_label TEXT DEFAULT '', slot_type TEXT DEFAULT 'PERIOD',
                    UNIQUE(school_id, period_no))''')
                conn.execute('''CREATE TABLE IF NOT EXISTS grade_scales (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    grade TEXT, min_mark REAL, max_mark REAL, points INTEGER, remarks TEXT)''')
                
                for p_no, t_s, t_e in [
                    (1,'08:00','08:40'),(2,'08:40','09:20'),(3,'09:20','10:00'),(4,'10:00','10:40'),
                    (5,'11:10','11:50'),(6,'11:50','12:30'),(7,'12:30','13:10'),(8,'13:10','13:50'),
                    (9,'14:00','14:40'),(10,'14:40','15:20')
                ]:
                    conn.execute("INSERT INTO timetable_periods (school_id, period_no, start_time, end_time, slot_type) VALUES (?,?,?,?,'PERIOD')", (new_sid, p_no, t_s, t_e))
                for g_let, mn_m, mx_m, pts, rem_g in [('A',75,100,1,'EXCELLENT'),('B',65,74,2,'VERY GOOD'),('C',45,64,3,'GOOD'),('D',30,44,4,'SATISFACTORY'),('F',0,29,5,'FAIL')]:
                    conn.execute("INSERT INTO grade_scales (school_id, grade, min_mark, max_mark, points, remarks) VALUES (?,?,?,?,?,?)", (new_sid, g_let, mn_m, mx_m, pts, rem_g))
               
                conn.commit()
                msg = f"✅ Shule mpya '{s_name}' ({reg_no}) imesajiliwa! Akaunti ya Mkuu: '{head_user}' (Nenosiri: {head_pass})."

        elif act == 'switch_school':
            session['school_id'] = int(request.form.get('target_school_id') or session['school_id'])
            msg = "✅ Umehamia kwenye shule uliyoichagua kukagua taarifa zake."

        elif act == 'toggle_school_status':
            conn.execute("UPDATE schools SET is_active=? WHERE id=?", (int(request.form.get('new_state', 1)), int(request.form.get('target_school_id'))))
            conn.commit()
            msg = "✅ Hali ya shule imesasishwa."
        elif act == 'delete_school_permanently':
            t_sid = int(request.form.get('target_school_id') or 0)
            if t_sid <= 1:
                msg = "⛔ ZUIO LA USALAMA: Shule Kuu ya Mfumo (ID=1) haiwezi kufutwa!"
            else:
                for tbl_del in [
                    'exam_marks', 'exam_candidates', 'exam_subject_locks', 'school_exams',
                    'student_subjects', 'teacher_subjects', 'class_teachers',
                    'students', 'teachers', 'subjects', 'school_locations', 'school_settings',
                    'school_timetable', 'timetable_periods', 'timetable_allocations',
                    'teacher_schemes', 'teacher_lesson_plans', 'class_journals', 'subject_logbooks',
                    'leadership_notes', 'sms_logs', 'sms_settings', 'users'
                ]:
                    try:
                        conn.execute(f"DELETE FROM {tbl_del} WHERE school_id=?", (t_sid,))
                    except Exception:
                        try:
                            conn._conn.rollback()
                        except Exception:
                            pass
                conn.execute("DELETE FROM schools WHERE id=?", (t_sid,))
                conn.commit()
                if session.get('school_id') == t_sid:
                    session['school_id'] = 1
                msg = "🗑️ Shule na rekodi zake zote zimefutwa kabisa kwenye mfumo!"

        elif act == 'create_joint_exam':
            j_name = request.form.get('joint_exam_name', '').strip().upper()
            f_lvl = request.form.get('form_level', 'Form Four').strip()
            t_val = request.form.get('term', 'Term I').strip()
            yr_val = int(request.form.get('exam_year') or datetime.now().year)
            sel_sids = request.form.getlist('school_ids')

            if j_name and sel_sids:
                cur = conn.execute("INSERT INTO joint_exams (exam_name, form_level, term, exam_year, is_locked, created_at) VALUES (?,?,?,?,0,?)",
                                   (j_name, f_lvl, t_val, yr_val, datetime.now().strftime('%Y-%m-%d')))
                j_id = cur.lastrowid
                for s_id_str in sel_sids:
                    sc_id = int(s_id_str)
                    c_loc = conn.execute("INSERT INTO school_exams (school_id, exam_name, exam_category, form_level, term, exam_year, is_locked) VALUES (?,?,'JOINT',?,?,?,0)",
                                         (sc_id, f"[JOINT] {j_name}", f_lvl, t_val, yr_val))
                    loc_ex_id = c_loc.lastrowid
                    for sb in conn.execute("SELECT id FROM subjects WHERE school_id=?", (sc_id,)).fetchall():
                        conn.execute("INSERT OR IGNORE INTO exam_subjects (exam_id, subject_id) VALUES (?,?)", (loc_ex_id, sb['id']))
                    conn.execute("INSERT OR IGNORE INTO joint_exam_schools (joint_exam_id, school_id, local_exam_id) VALUES (?,?,?)", (j_id, sc_id, loc_ex_id))
                conn.commit()
                msg = f"🏆 Mtihani wa Pamoja '{j_name}' ({f_lvl}) umetumwa kwenye shule {len(sel_sids)}!"

    all_schools = conn.execute("""
        SELECT s.*,
               (SELECT COUNT(*) FROM students st WHERE st.school_id=s.id AND st.status='ACTIVE') AS stu_cnt,
               (SELECT COUNT(*) FROM teachers tc WHERE tc.school_id=s.id) AS staff_cnt
        FROM schools s ORDER BY s.id ASC
    """).fetchall()
    joint_list = conn.execute("SELECT * FROM joint_exams ORDER BY id DESC").fetchall()

    sel_jid = request.args.get('joint_id') or (str(joint_list[0]['id']) if joint_list else '')
    school_rankings, top_students = [], []

    if sel_jid:
        j_links = conn.execute("""
            SELECT jes.school_id, jes.local_exam_id, sc.name AS school_name, sc.necta_reg_no
            FROM joint_exam_schools jes JOIN schools sc ON sc.id = jes.school_id
            WHERE jes.joint_exam_id=?
        """, (sel_jid,)).fetchall()

        for jl in j_links:
            sc_id, ex_id = jl['school_id'], jl['local_exam_id']
            stus = conn.execute("SELECT st.id, st.full_name, st.gender, st.reg_no, ec.candidate_no FROM exam_candidates ec JOIN students st ON st.id = ec.student_id WHERE ec.exam_id=? AND ec.school_id=?", (ex_id, sc_id)).fetchall()
            sc_totals = []
            for st in stus:
                mks = conn.execute("SELECT score FROM exam_marks WHERE exam_id=? AND school_id=? AND student_id=? AND score >= 0", (ex_id, sc_id, st['id'])).fetchall()
                if mks:
                    best7 = sorted([float(m['score']) for m in mks], reverse=True)[:7]
                    avg_sc, tot_sc = round(sum(best7) / len(best7), 2), round(sum(best7), 1)
                    sc_totals.append(avg_sc)
                    top_students.append({'student_name': st['full_name'], 'gender': st['gender'], 'cand_no': st['candidate_no'] or st['reg_no'], 'school_name': jl['school_name'], 'necta_no': jl['necta_reg_no'] or '-', 'total': tot_sc, 'average': avg_sc})
            sc_avg = round(sum(sc_totals) / len(sc_totals), 2) if sc_totals else 0.0
            school_rankings.append({'school_name': jl['school_name'], 'necta_no': jl['necta_reg_no'] or '-', 'cands_count': len(sc_totals), 'school_avg': sc_avg})

        school_rankings.sort(key=lambda x: x['school_avg'], reverse=True)
        top_students.sort(key=lambda x: x['average'], reverse=True)
        top_students = top_students[:10]

    school = conn.execute("SELECT * FROM schools WHERE id=?", (session['school_id'],)).fetchone()
    conn.close()
    return render_template('super_admin.html', school=school, all_schools=all_schools, joint_list=joint_list,
                           sel_jid=sel_jid, school_rankings=school_rankings, top_students=top_students, msg=msg)

@app.route('/post_leadership_note', methods=['POST'])
def post_leadership_note():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('HEAD', 'ADMIN', 'SUPER_ADMIN', 'DEO', 'WEO', 'QA') for r in u_roles):
        return redirect(url_for('dashboard'))
    from messaging_engine import ensure_msg_tables, get_allowed_targets
    ensure_msg_tables(conn)
    uid = int(session.get('user_id') or 0); rl = session.get('role', ''); fn = session.get('full_name') or session.get('username') or ''
    allowed = dict(get_allowed_targets(conn, sid, uid, rl, fn))
    tcode = request.form.get('target_code', 'GRP:ALL').strip()
    topic = request.form.get('area_topic', 'MAAGIZO & TAALUMA').strip().upper()
    msg_t = request.form.get('message_text', '').strip()
    if msg_t and tcode in allowed:
        rec_id = int(tcode.split(':')[1]) if tcode.startswith('USR:') else 0
        conn.execute("INSERT INTO leadership_notes (school_id, author_id, author_name, author_role, recipient_id, recipient_name, target_code, area_topic, message_text, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)", (sid, uid, fn, rl, rec_id, allowed[tcode], tcode, topic, msg_t, datetime.now().strftime('%Y-%m-%d %H:%M')))
        conn.commit()
    conn.close()
    return redirect(request.referrer or url_for('dashboard'))
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()

    stats = {f: {'boys': 0, 'girls': 0, 'total': 0} for f in ['Form One', 'Form Two', 'Form Three', 'Form Four']}
    tot_s = 0
    for r_st in conn.execute("SELECT form_level, UPPER(COALESCE(gender,'')) AS g, COUNT(*) AS cnt FROM students WHERE school_id=? AND status IN ('ACTIVE','TRANSFERRED_IN') GROUP BY form_level, UPPER(COALESCE(gender,''))", (sid,)).fetchall():
        fl_k = r_st['form_level']
        c_n = int(r_st['cnt'] or 0)
        tot_s += c_n
        if fl_k in stats:
            if r_st['g'] in ('BOY','M','MALE'):
                stats[fl_k]['boys'] += c_n
            elif r_st['g'] in ('GIRL','F','FEMALE'):
                stats[fl_k]['girls'] += c_n
            stats[fl_k]['total'] = stats[fl_k]['boys'] + stats[fl_k]['girls']
    tot_t = male_t = female_t = 0
    for r_tc in conn.execute("SELECT UPPER(COALESCE(gender,'')) AS g, COUNT(*) AS cnt FROM teachers WHERE school_id=? GROUP BY UPPER(COALESCE(gender,''))", (sid,)).fetchall():
        c_t = int(r_tc['cnt'] or 0)
        tot_t += c_t
        if r_tc['g'] in ('MALE','M'): male_t += c_t
        elif r_tc['g'] in ('FEMALE','F'): female_t += c_t

    try:
        u_pic_row = conn.execute("SELECT photo_url, full_name FROM users WHERE id=?", (session['user_id'],)).fetchone()
        pic_found = (u_pic_row['photo_url'] if u_pic_row and 'photo_url' in u_pic_row.keys() and u_pic_row['photo_url'] else '')
        t_pic_row = conn.execute("SELECT id, photo_url FROM teachers WHERE school_id=? AND UPPER(TRIM(full_name))=?",
                                 (sid, str(session.get('full_name') or '').strip().upper())).fetchone()
        if t_pic_row:
            session['my_teacher_id'] = t_pic_row['id']
            if not pic_found and 'photo_url' in t_pic_row.keys() and t_pic_row['photo_url']:
                pic_found = t_pic_row['photo_url']
        session['user_photo'] = pic_found
    except Exception:
        pass
    conn.execute('''CREATE TABLE IF NOT EXISTS leadership_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
        author_name TEXT, author_role TEXT, area_topic TEXT,
        message_text TEXT, created_at TEXT)''')
    from attendance_calendar_engine import ensure_attendance_tables, get_term_cards, get_all_track_cards, get_person_att_stats
    ensure_attendance_tables(conn)
    term_cards = get_term_cards(conn, sid)
    track_cards = get_all_track_cards(conn, sid)
    leadership_notes = conn.execute("SELECT * FROM leadership_notes WHERE school_id=? ORDER BY id DESC LIMIT 15", (sid,)).fetchall()
   
    conn.close()
    return render_template('dashboard.html', term_cards=term_cards,track_cards=track_cards,leadership_notes=leadership_notes,school=school, stats=stats,
                           total_students=tot_s, total_teachers=tot_t,
                           male_teachers=male_t, female_teachers=female_t)
# ==============================================================================
# SECTION YA 6: PANGA SHULE (SCHOOL SETUP) & ORODHA YA WANAFUNZI (STUDENTS)
# DEF ZILIZOMO HUMU:
#   - ensure_student_columns(), resolve_distance(), ensure_school_extra_cols()
#   - school_setup(), students(), sajili_shule_redirect(), download_students_excel()
# ==============================================================================
def ensure_student_columns(conn):
    if 'ensure_student_columns' in _SCHEMA_DONE: return
    _SCHEMA_DONE.add('ensure_student_columns')
    new_cols = [
        ("prems_number", "TEXT DEFAULT ''"), ("first_name", "TEXT DEFAULT ''"),
        ("middle_name", "TEXT DEFAULT ''"), ("last_name", "TEXT DEFAULT ''"),
        ("date_of_birth", "TEXT DEFAULT ''"), ("birth_cert", "TEXT DEFAULT ''"),
        ("place_of_birth", "TEXT DEFAULT ''"), ("umri", "INTEGER DEFAULT 0"),
        ("admitted_class", "TEXT DEFAULT ''"), ("is_repeater", "TEXT DEFAULT 'HAPANA'"),
        ("region", "TEXT DEFAULT 'MOROGORO'"), ("district", "TEXT DEFAULT 'MOROGORO DC'"),
        ("ward", "TEXT DEFAULT ''"), ("home_address", "TEXT DEFAULT ''"),
        ("transfer_from", "TEXT DEFAULT ''")
    ]
    for col, ctype in new_cols:
        try:
            conn.execute(f"ALTER TABLE students ADD COLUMN {col} {ctype}")
        except Exception:
            pass
    conn.commit()

def resolve_distance(conn, sid, village, sub_village, manual_dist=0.0):
    if manual_dist and float(manual_dist) > 0:
        return round(float(manual_dist), 2)
    if sub_village:
        row = conn.execute("SELECT distance_km FROM school_locations WHERE school_id=? AND UPPER(sub_village)=?", (sid, sub_village.upper())).fetchone()
        if row:
            return row['distance_km']
    if village:
        row = conn.execute("SELECT AVG(distance_km) AS avg_d FROM school_locations WHERE school_id=? AND UPPER(village)=?", (sid, village.upper())).fetchone()
        if row and row['avg_d'] is not None:
            return round(row['avg_d'], 2)
    return 0.0
def ensure_school_extra_cols(conn):
    if 'ensure_school_extra_cols' in _SCHEMA_DONE: return
    _SCHEMA_DONE.add('ensure_school_extra_cols')
    extra = [
        ("council", "TEXT DEFAULT ''"),
        ("village", "TEXT DEFAULT ''"),
        ("sub_village", "TEXT DEFAULT ''"),
        ("reg_date", "TEXT DEFAULT ''"),
        ("location_type", "TEXT DEFAULT ''"),
        ("school_gender_type", "TEXT DEFAULT ''"),
        ("boarding_type", "TEXT DEFAULT ''"),
        ("necta_reg_no", "TEXT DEFAULT ''"),
        ("ministry_name", "TEXT DEFAULT \"PRIME MINISTER'S OFFICE, REGIONAL ADMINISTRATION AND LOCAL GOVERNMENT\""),
        ("owner_name", "TEXT DEFAULT ''"),
        ("report_title", "TEXT DEFAULT 'STUDENT ACADEMIC REPORT'")
    ]

    for col_n, col_def in extra:
        try:
            conn.execute(f"ALTER TABLE schools ADD COLUMN {col_n} {col_def}")
            conn.commit()
        except Exception:
            try:
                conn._conn.rollback()
            except Exception:
                pass
@app.route('/school_setup', methods=['GET', 'POST'])
def school_setup():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    can_edit_setup = any(r in ('HEAD', 'PRINCIPAL') for r in u_roles)
    can_view_setup = can_edit_setup or any(r in ('ADMIN', 'SUPER_ADMIN', 'ACADEMIC', 'AEK', 'DSEO') for r in u_roles)
    if not can_view_setup:
        return redirect(url_for('dashboard', msg='🔒 Zuio: Ukurasa wa School Setup na Kupanga Walimu wa Darasa ni kwa Uongozi pekee.'))

    conn = get_db()
    ensure_school_extra_cols(conn)
    ensure_student_columns(conn)
    if not getattr(app, '_setup_schema_done', False):
        for ddl_setup in [
            '''CREATE TABLE IF NOT EXISTS class_teachers (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                form_level TEXT, stream TEXT, teacher_id INTEGER,
                UNIQUE(school_id, form_level, stream))''',
            '''CREATE TABLE IF NOT EXISTS teacher_subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                teacher_id INTEGER, subject_id INTEGER, form_level TEXT, stream TEXT,
                UNIQUE(school_id, teacher_id, subject_id, form_level, stream))''',
            '''CREATE TABLE IF NOT EXISTS student_subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                student_id INTEGER, subject_id INTEGER,
                UNIQUE(school_id, student_id, subject_id))''',
            '''CREATE TABLE IF NOT EXISTS school_media (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                media_type TEXT, title TEXT, file_path TEXT, uploaded_at TEXT)'''
        ]:
            conn.execute(ddl_setup)
        conn.commit()
        app._setup_schema_done = True

    for sc_alt in (
        "ALTER TABLE schools ADD COLUMN reg_date TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN necta_reg_no TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN division TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN ward TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN village TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN sub_village TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN location_type TEXT DEFAULT 'KIJIJINI'",
        "ALTER TABLE schools ADD COLUMN school_gender_type TEXT DEFAULT 'MCHANGANYIKO (ME & KE)'",
        "ALTER TABLE schools ADD COLUMN boarding_type TEXT DEFAULT 'DAY SCHOOL'",
        "ALTER TABLE schools ADD COLUMN ministry_name TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN owner_name TEXT DEFAULT 'SERIKALI'",
        "ALTER TABLE schools ADD COLUMN report_title TEXT DEFAULT 'STUDENT ACADEMIC REPORT'",
        "ALTER TABLE schools ADD COLUMN latitude TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN longitude TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN logo_path TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN head_sign TEXT DEFAULT ''",
        "ALTER TABLE schools ADD COLUMN school_stamp TEXT DEFAULT ''"
    ):
        try:
            conn.execute(sc_alt)
        except Exception:
            pass
    conn.execute("""
        CREATE TABLE IF NOT EXISTS school_media (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_id INTEGER,
            media_type TEXT DEFAULT 'IMAGE',
            title TEXT DEFAULT '',
            file_path TEXT DEFAULT '',
            uploaded_at TEXT DEFAULT ''
        )
    """)
    conn.commit()

    active_tab = request.args.get('tab', 'launcher')
    sub_view = request.args.get('sub_view', '')
    msg = request.args.get('msg', '')
    if request.method == 'POST':
        if not can_edit_setup:
            conn.close()
            return redirect(url_for('school_setup', tab=active_tab, sub_view=sub_view, msg="🔒 Zuio: Mkuu wa Shule na Admin pekee ndio wanaoruhusiwa kuhariri!"))

        act = request.form.get('action', '')
        active_tab = request.form.get('current_tab', active_tab)
        sub_view = request.form.get('current_sub_view', sub_view)

        if act == 'update_school_gps':
            conn.execute("""
                UPDATE schools SET
                    name=?, reg_number=?, reg_date=?, necta_reg_no=?, level=?,
                    region=?, district=?, council=?, division=?, ward=?, village=?, sub_village=?,
                    location_type=?, school_gender_type=?, boarding_type=?,
                    ministry_name=?, owner_name=?, report_title=?, latitude=?, longitude=?, max_students_per_stream=?, std_periods_per_teacher=?
                WHERE id=?
            """, (
                request.form.get('name', '').strip().upper(),
                request.form.get('reg_number', 'S2878').strip().upper(),
                request.form.get('reg_date', '15/03/2007').strip(),
                request.form.get('necta_reg_no', 'S3218').strip().upper(),
                request.form.get('level', 'O-Level').strip(),
                request.form.get('region', 'MOROGORO').strip().upper(),
                request.form.get('district', 'MOROGORO').strip().upper(),
                request.form.get('council', 'MOROGORO DC').strip().upper(),
                request.form.get('division', 'MATOMBO').strip().upper(),
                request.form.get('ward', 'KIBUNGO').strip().upper(),
                request.form.get('village', 'KIBUNGO').strip().upper(),
                request.form.get('sub_village', 'KIZABI').strip().upper(),
                request.form.get('location_type', 'KIJIJINI').strip().upper(),
                request.form.get('school_gender_type', 'MCHANGANYIKO (ME & KE)').strip().upper(),
                request.form.get('boarding_type', 'DAY SCHOOL').strip().upper(),
                request.form.get('ministry_name', '').strip().upper(),
                request.form.get('owner_name', 'SERIKALI').strip().upper(),
                request.form.get('report_title', 'STUDENT ACADEMIC REPORT').strip().upper(),
                float(request.form.get('latitude') or -6.8235),
                float(request.form.get('longitude') or 37.6612),
                int(request.form.get('max_students_per_stream') or 50),
                int(request.form.get('std_periods_per_teacher') or 28),
                sid
            ))
            conn.commit()
            msg = "✅ Taarifa muhimu za shule na GPS zimehifadhiwa!"

        elif act == 'upload_school_assets_media':
            from werkzeug.utils import secure_filename
            up_dir = os.path.join(BASE_DIR, 'static', 'uploads', 'school_media')
            os.makedirs(up_dir, exist_ok=True)
            ts_now = int(datetime.now().timestamp())
            for f_key, db_col, prefix_f in [('school_logo', 'logo_path', 'logo'), ('head_sign', 'head_sign', 'sign'), ('school_stamp', 'school_stamp', 'stamp')]:
                f_obj = request.files.get(f_key)
                if f_obj and f_obj.filename:
                    ext = os.path.splitext(secure_filename(f_obj.filename))[1].lower() or '.png'
                    fn_safe = f"{prefix_f}_{sid}_{ts_now}{ext}"
                    f_obj.save(os.path.join(up_dir, fn_safe))
                    conn.execute(f"UPDATE schools SET {db_col}=? WHERE id=?", (f"uploads/school_media/{fn_safe}", sid))
            gal_title = request.form.get('gallery_title', '').strip().upper() or 'TUKIO LA SHULE'
            for gf in request.files.getlist('gallery_files'):
                if gf and gf.filename:
                    ext = os.path.splitext(secure_filename(gf.filename))[1].lower() or '.jpg'
                    m_type = 'VIDEO' if ext in ('.mp4', '.webm', '.mov', '.avi') else 'IMAGE'
                    fn_safe = f"gal_{sid}_{ts_now}_{secure_filename(gf.filename)}"
                    gf.save(os.path.join(up_dir, fn_safe))
                    conn.execute("INSERT INTO school_media (school_id, media_type, title, file_path, uploaded_at) VALUES (?,?,?,?,DATE('now'))",
                                 (sid, m_type, gal_title, f"/static/uploads/school_media/{fn_safe}"))
            conn.commit()
            msg = "✅ Nembo, Saini, Muhuri na Picha/Video zimepakiwa!"

        elif act == 'delete_school_media':
            conn.execute("DELETE FROM school_media WHERE id=? AND school_id=?", (request.form.get('media_id'), sid))
            conn.commit()
            msg = "🗑️ Picha/Video imeondolewa."
        elif act == 'save_selected_subjects':
            for item in request.form.getlist('chosen_subjects'):
                code, name, cat = item.split('|')
                conn.execute("INSERT OR IGNORE INTO subjects (school_id, code, name, category) VALUES (?, ?, ?, ?)", (sid, code, name, cat))
            conn.commit()
            msg = "✅ Masomo yamehifadhiwa!"

        elif act == 'save_curriculum_standards':
            conn.execute('''CREATE TABLE IF NOT EXISTS curriculum_standards (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                form_level TEXT, subject_id INTEGER, curriculum_type TEXT,
                is_compulsory INTEGER DEFAULT 1, periods_per_week INTEGER DEFAULT 3,
                topics_count INTEGER DEFAULT 8, UNIQUE(school_id, form_level, subject_id))''')
            fl_target = request.form.get('target_form_level', 'Form One')
            cur_type = 'MTAALA WA ZAMANI (2010)' if fl_target == 'Form Four' else 'MTAALA MPYA (2023)'
            conn.execute("DELETE FROM curriculum_standards WHERE school_id=? AND form_level=?", (sid, fl_target))
            for s_id_str in request.form.getlist('enabled_subject_ids'):
                s_id_int = int(s_id_str)
                is_comp = 1 if request.form.get(f'comp_{s_id_int}') == '1' else 0
                p_wk = int(request.form.get(f'pwk_{s_id_int}') or 3)
                t_cnt = int(request.form.get(f'tcnt_{s_id_int}') or 8)
                conn.execute("INSERT INTO curriculum_standards (school_id, form_level, subject_id, curriculum_type, is_compulsory, periods_per_week, topics_count) VALUES (?,?,?,?,?,?,?)",
                             (sid, fl_target, s_id_int, cur_type, is_comp, p_wk, t_cnt))
                ex_al = conn.execute("SELECT id FROM timetable_allocations WHERE school_id=? AND item_type='SUBJECT' AND form_level=? AND subject_id=?", (sid, fl_target, s_id_int)).fetchone()
                if ex_al:
                    conn.execute("UPDATE timetable_allocations SET periods_per_week=? WHERE id=?", (p_wk, ex_al['id']))
                else:
                    conn.execute("INSERT INTO timetable_allocations (school_id, item_type, form_level, subject_id, periods_per_week, rule_type) VALUES (?,'SUBJECT',?,?,?,'ANY_TIME')", (sid, fl_target, s_id_int, p_wk))
            conn.commit()
            msg = f"✅ Rejea ya Mtaala na Vipindi/Wiki kwa {fl_target} imehifadhiwa na kuunganishwa na Ratiba!"

        elif act == 'upload_curriculum_doc':
            from werkzeug.utils import secure_filename
            conn.execute('''CREATE TABLE IF NOT EXISTS curriculum_docs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                curriculum_era TEXT, doc_category TEXT, title TEXT,
                file_path TEXT, uploaded_at TEXT)''')
            f_doc = request.files.get('cur_doc_file')
            if f_doc and f_doc.filename:
                c_dir = os.path.join(BASE_DIR, 'static', 'uploads', 'curriculum_docs')
                os.makedirs(c_dir, exist_ok=True)
                fn_safe = f"cur_{sid}_{int(datetime.now().timestamp())}_{secure_filename(f_doc.filename)}"
                f_doc.save(os.path.join(c_dir, fn_safe))
                conn.execute("INSERT INTO curriculum_docs (school_id, curriculum_era, doc_category, title, file_path, uploaded_at) VALUES (?,?,?,?,?,DATE('now'))",
                             (sid, request.form.get('curriculum_era', 'MTAALA MPYA 2023'),
                              request.form.get('doc_category', '1. MTAALA WENYEWE (SYLLABUS)'),
                              request.form.get('doc_title', '').strip().upper(),
                              f"/static/uploads/curriculum_docs/{fn_safe}"))
                conn.commit()
                msg = "✅ Nyaraka ya Mtaala imehifadhiwa kwenye rejea!"

        elif act == 'assign_core_one_click':
            fl_core = request.form.get('core_form_level', '').strip()
            if fl_core:
                core_subs = conn.execute("SELECT subject_id FROM curriculum_standards WHERE school_id=? AND form_level=? AND is_compulsory=1", (sid, fl_core)).fetchall()
                if not core_subs:
                    core_codes = ('041','022','021','033','013','012','011') if fl_core == 'Form Four' else ('043','022','021','060','065','033','013')
                    core_subs = conn.execute(f"SELECT id AS subject_id FROM subjects WHERE school_id=? AND code IN ({','.join('?'*len(core_codes))})", (sid, *core_codes)).fetchall()
                stus_fl = conn.execute("SELECT id FROM students WHERE school_id=? AND form_level=? AND UPPER(TRIM(COALESCE(status,'ACTIVE')))='ACTIVE'", (sid, fl_core)).fetchall()
                for st_r in stus_fl:
                    for sb_r in core_subs:
                        conn.execute("INSERT OR IGNORE INTO student_subjects (school_id, student_id, subject_id) VALUES (?,?,?)", (sid, st_r['id'], sb_r['subject_id']))
                conn.commit()
                msg = f"⚡ Wanafunzi wote {len(stus_fl)} wa {fl_core} wamepangiwa masomo {len(core_subs)} ya LAZIMA kwa kubofya mara moja!"

        elif act == 'delete_selected_subjects':
            sub_ids = request.form.getlist('remove_sub_ids')
            if sub_ids:
                conn.execute(f"DELETE FROM subjects WHERE id IN ({','.join('?'*len(sub_ids))}) AND school_id=?", (*sub_ids, sid))
                conn.commit()
                msg = "🗑️ Masomo yaliyochaguliwa yameondolewa."

        elif act == 'add_location':
            for col_l in ("latitude", "longitude"):
                try: conn.execute(f"ALTER TABLE school_locations ADD COLUMN {col_l} REAL DEFAULT 0")
                except Exception: pass
            sch_r = conn.execute("SELECT latitude, longitude FROM schools WHERE id=?", (sid,)).fetchone()
            v_lat = float(request.form.get('v_lat') or (sch_r['latitude'] if sch_r else -6.8235))
            v_lon = float(request.form.get('v_lon') or (sch_r['longitude'] if sch_r else 37.6612))
            man_dist = request.form.get('manual_distance_km', '').strip()
            dist_km = round(float(man_dist), 2) if man_dist else calculate_gps_distance(float(sch_r['latitude'] or -6.8235), float(sch_r['longitude'] or 37.6612), v_lat, v_lon)
            conn.execute("INSERT INTO school_locations (school_id, region, district, division, ward, village, sub_village, distance_km, latitude, longitude) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (sid, 'MOROGORO', 'MOROGORO', 'MATOMBO', 'KIBUNGO', request.form.get('village', '').strip().upper(), request.form.get('sub_village', '').strip().upper(), dist_km, v_lat, v_lon))
            conn.commit()
            msg = "✅ Kijiji / Kitongoji kimeongezwa!"

        elif act == 'add_setting':
            val = request.form.get('value', '').strip().upper()
            if val:
                conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?, ?, ?)", (sid, request.form['setting_type'], val))
                conn.commit()
                msg = f"✅ '{val}' imeongezwa!"

        elif act == 'assign_class_teacher':
            tid = request.form.get('teacher_id')
            fls = request.form.getlist('form_levels')
            strs = request.form.getlist('streams')
            if tid and fls and strs:
                for fl in fls:
                    for st in strs:
                        conn.execute("INSERT OR REPLACE INTO class_teachers (school_id, form_level, stream, teacher_id) VALUES (?, ?, ?, ?)", (sid, fl, st, tid))
                conn.commit()
                msg = "✅ Mwalimu wa darasa amepangwa!"
            else:
                msg = "⚠️ Chagua Mwalimu, Kidato na Mkondo kwanza!"

        elif act == 'assign_teacher_subject':
            tid = request.form.get('teacher_id')
            sub_ids = request.form.getlist('subject_ids')
            f_levels = request.form.getlist('form_levels')
            strms = request.form.getlist('streams')
            if tid and sub_ids and f_levels and strms:
                for sb in sub_ids:
                    for fl in f_levels:
                        for st in strms:
                            conn.execute("INSERT OR IGNORE INTO teacher_subjects (school_id, teacher_id, subject_id, form_level, stream) VALUES (?, ?, ?, ?, ?)", (sid, tid, sb, fl, st))
                conn.commit()
                msg = "✅ Mwalimu amepangiwa masomo kikamilifu!"
            else:
                msg = "⚠️ Chagua Mwalimu, Masomo, Vidato na Mikondo kwanza!"

        elif act == 'assign_student_bulk':
            s_ids = request.form.getlist('student_ids')
            sub_ids = request.form.getlist('subject_ids')
            new_cls = request.form.get('assign_form_level', '').strip()
            new_str = request.form.get('assign_stream', '').strip()
            new_cmb = request.form.get('assign_combination', '').strip()
            if not s_ids:
                msg = "⚠️ Tafadhali weka tiki kwenye checkbox za wanafunzi unaotaka kuwapangia kwanza!"
            else:
                for st_id in s_ids:
                    if new_cls:
                        conn.execute("UPDATE students SET form_level=? WHERE id=? AND school_id=?", (new_cls, st_id, sid))
                    if new_str:
                        conn.execute("UPDATE students SET stream=? WHERE id=? AND school_id=?", (new_str, st_id, sid))
                    if new_cmb:
                        conn.execute("UPDATE students SET combination=? WHERE id=? AND school_id=?", (new_cmb, st_id, sid))
                    for sb_id in sub_ids:
                        try:
                            conn.execute("INSERT OR IGNORE INTO student_subjects (school_id, student_id, subject_id) VALUES (?, ?, ?)", (sid, st_id, sb_id))
                        except Exception:
                            msg = "⚠️ ZUIO: Mwanafunzi hawezi kusajiliwa zaidi ya masomo 10 (kwa vidato vyote) wala kurudia somo!"
                conn.commit()
                msg = f"✅ Wanafunzi {len(s_ids)} wamepangiwa Kidato/Mkondo/Masomo kikamilifu!"

        elif act == 'remove_student_subject':
            conn.execute("DELETE FROM student_subjects WHERE student_id=? AND subject_id=? AND school_id=?", (request.form['student_id'], request.form['subject_id'], sid))
            conn.commit()
            msg = "🗑️ Somo limeondolewa kwa mwanafunzi."

        elif act == 'bulk_modal_update_students':
            st_ids = [x.strip() for x in request.form.get('target_student_ids', '').split(',') if x.strip()]
            add_subs = request.form.getlist('modal_add_subject_ids')
            rem_subs = request.form.getlist('modal_rem_subject_ids')
            for st_id in st_ids:
                for sb_id in rem_subs:
                    conn.execute("DELETE FROM student_subjects WHERE school_id=? AND student_id=? AND subject_id=?", (sid, st_id, sb_id))
                for sb_id in add_subs:
                    try:
                        conn.execute("INSERT OR IGNORE INTO student_subjects (school_id, student_id, subject_id) VALUES (?, ?, ?)", (sid, st_id, sb_id))
                    except Exception:
                        msg = "⚠️ ZUIO: Mwanafunzi hawezi kusajiliwa zaidi ya masomo 10 (kwa vidato vyote) wala kurudia somo!"
            conn.commit()
            msg = f"✅ Masomo ya wanafunzi {len(st_ids)} yamesasishwa!"

        elif act == 'delete_item' and request.form.get('table') in ['subjects', 'school_locations', 'school_settings', 'class_teachers', 'teacher_subjects']:
            conn.execute(f"DELETE FROM {request.form['table']} WHERE id=? AND school_id=?", (request.form['item_id'], sid))
            conn.commit()
            msg = "🗑️ Taarifa imeondolewa."

        conn.close()
        return redirect(url_for('school_setup', tab=active_tab, sub_view=sub_view, msg=msg))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    master_subjects = [
        ('011', 'CIVICS', 'CORE'), ('012', 'HISTORY', 'CORE'), ('013', 'GEOGRAPHY', 'CORE'),
        ('014', 'BIBLE KNOWLEDGE', 'RELIGIOUS'), ('015', 'ELIMU YA DINI YA KIISLAMU', 'RELIGIOUS'),
        ('060', 'HISTORIA YA TANZANIA NA MAADILI', 'CORE'), ('016', 'MUSIC', 'ARTS'),
        ('017', 'PHYSICAL EDUCATION', 'SPORTS'), ('018', 'THEATRE ARTS', 'ARTS'), ('019', 'FINE ART', 'ARTS'),
        ('021', 'KISWAHILI', 'CORE'), ('022', 'ENGLISH LANGUAGE', 'CORE'), ('023', 'FRENCH LANGUAGE', 'LANGUAGE'),
        ('024', 'LITERATURE IN ENGLISH', 'ARTS'), ('025', 'ARABIC LANGUAGE', 'LANGUAGE'), ('026', 'CHINESE LANGUAGE', 'LANGUAGE'),
        ('031', 'PHYSICS', 'SCIENCE'), ('032', 'CHEMISTRY', 'SCIENCE'), ('033', 'BIOLOGY', 'CORE'),
        ('034', 'AGRICULTURE', 'VOCATIONAL'), ('035', 'ENGINEERING SCIENCE', 'TECHNICAL'),
        ('036', 'INFORMATION AND COMPUTER STUDIES', 'VOCATIONAL'), ('037', 'COMPUTER SCIENCE', 'VOCATIONAL'),
        ('041', 'BASIC MATHEMATICS', 'CORE'), ('042', 'ADDITIONAL MATHEMATICS', 'SCIENCE'), ('043', 'MATHEMATICS', 'CORE'),
        ('051', 'FOOD AND HUMAN NUTRITION', 'VOCATIONAL'), ('052', 'TEXTILES AND GARMENT CONSTRUCTION', 'VOCATIONAL'),
        ('061', 'COMMERCE', 'BUSINESS'), ('062', 'BOOK-KEEPING', 'BUSINESS'), ('065', 'BUSINESS STUDIES', 'CORE'),
        ('071', 'BUILDING CONSTRUCTION', 'TECHNICAL'), ('072', 'ARCHITECTURAL DRAUGHTING', 'TECHNICAL'),
        ('073', 'CIVIL ENGINEERING SURVEYING', 'TECHNICAL'), ('074', 'WOODWORK AND PAINTING ENGINEERING', 'TECHNICAL'),
        ('081', 'ELECTRICAL ENGINEERING', 'TECHNICAL'), ('082', 'ELECTRONICS AND COMMUNICATIONS ENGINEERING', 'TECHNICAL'),
        ('091', 'MECHANICAL ENGINEERING', 'TECHNICAL'), ('092', 'MOTOR VEHICLE MECHANICS', 'TECHNICAL'),
        ('093', 'WELDING AND METAL FABRICATION', 'TECHNICAL'), ('094', 'FITTING AND TURNING', 'TECHNICAL')
    ]
    for m_code, m_name, m_cat in master_subjects:
        conn.execute("UPDATE subjects SET code=? WHERE school_id=? AND UPPER(name)=?", (m_code, sid, m_name))
    conn.commit()

    subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY code ASC", (sid,)).fetchall()
    all_regions = sorted([r.replace('_', ' ').upper() for r in dir(tanzania) if not r.startswith('_')]) if tanzania else ['ARUSHA', 'DAR ES SALAAM', 'DODOMA', 'GEITA', 'IRINGA', 'KAGERA', 'KATAVI', 'KIGOMA', 'KILIMANJARO', 'LINDI', 'MANYARA', 'MARA', 'MBEYA', 'MOROGORO', 'MTWARA', 'MWANZA', 'NJOMBE', 'PWANI', 'RUKWA', 'RUVUMA', 'SHINYANGA', 'SIMIYU', 'SINGIDA', 'SONGWE', 'TABORA', 'TANGA']
    locations = conn.execute("SELECT * FROM school_locations WHERE school_id=? ORDER BY village ASC, sub_village ASC", (sid,)).fetchall()
    streams = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='STREAM' ORDER BY value ASC", (sid,)).fetchall()
    if not conn.execute("SELECT 1 FROM school_settings WHERE school_id=? AND setting_type='COMBINATION'", (sid,)).fetchone():
        conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?, 'COMBINATION', 'GENERAL')", (sid,))
        conn.commit()

    combinations = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='COMBINATION' ORDER BY value ASC", (sid,)).fetchall()

    # Walimu kutoka jedwali la teachers pekee (majina matupu bila cheo)
    teachers = conn.execute("SELECT id, full_name FROM teachers WHERE school_id=? AND UPPER(COALESCE(status,'ACTIVE'))='ACTIVE' ORDER BY full_name ASC", (sid,)).fetchall()
    c_teachers = conn.execute("""
        SELECT ct.*, COALESCE(t.full_name, u.full_name) AS full_name
        FROM class_teachers ct
        LEFT JOIN teachers t ON ct.teacher_id = t.id
        LEFT JOIN users u ON ct.teacher_id = u.id
        WHERE ct.school_id=? ORDER BY ct.form_level ASC, ct.stream ASC
    """, (sid,)).fetchall()
    t_subjects = conn.execute("""
        SELECT ts.*, COALESCE(t.full_name, u.full_name) AS full_name, s.name AS subject_name
        FROM teacher_subjects ts
        LEFT JOIN teachers t ON ts.teacher_id = t.id
        LEFT JOIN users u ON ts.teacher_id = u.id
        JOIN subjects s ON ts.subject_id = s.id
        WHERE ts.school_id=? ORDER BY full_name ASC
    """, (sid,)).fetchall()

    # Wanafunzi ACTIVE pekee waliopangwa kwa Kidato na Mkondo
    students = conn.execute("""
        SELECT id, reg_no, full_name, gender, form_level, stream, combination
        FROM students
        WHERE school_id=? AND UPPER(TRIM(COALESCE(status,'ACTIVE')))='ACTIVE'
        ORDER BY form_level ASC, stream ASC, full_name ASC
    """, (sid,)).fetchall()

    stu_subs_rows = conn.execute("SELECT ss.student_id, s.id AS sub_id, s.code, s.name FROM student_subjects ss JOIN subjects s ON ss.subject_id=s.id WHERE s.school_id=?", (sid,)).fetchall()
    stu_subs_map = {}
    for r in stu_subs_rows:
        stu_subs_map.setdefault(str(r['student_id']), []).append({'id': r['sub_id'], 'code': r['code'], 'name': r['name']})

    conn.execute('''CREATE TABLE IF NOT EXISTS curriculum_standards (
        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
        form_level TEXT, subject_id INTEGER, curriculum_type TEXT,
        is_compulsory INTEGER DEFAULT 1, periods_per_week INTEGER DEFAULT 3,
        topics_count INTEGER DEFAULT 8, UNIQUE(school_id, form_level, subject_id))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS curriculum_docs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
        curriculum_era TEXT, doc_category TEXT, title TEXT,
        file_path TEXT, uploaded_at TEXT)''')

    # Jaza viwango rasmi vya TIE kiotomatiki kama bado havijahifadhiwa
    if not conn.execute("SELECT 1 FROM curriculum_standards WHERE school_id=?", (sid,)).fetchone():
        tie_new = {'043': (1, 6, 8), '022': (1, 5, 9), '021': (1, 4, 8), '060': (1, 3, 7), '065': (1, 3, 8),
                   '033': (1, 4, 8), '013': (1, 3, 7), '012': (1, 3, 7), '011': (1, 3, 7),
                   '031': (0, 4, 9), '032': (0, 4, 8), '037': (0, 3, 7)}
        tie_old = {'041': (1, 6, 8), '022': (1, 5, 8), '021': (1, 3, 8), '033': (1, 4, 6),
                   '013': (1, 3, 6), '012': (1, 3, 5), '011': (1, 2, 5),
                   '031': (0, 4, 8), '032': (0, 4, 7), '037': (0, 3, 6)}
        for fl_n in ['Form One', 'Form Two', 'Form Three', 'Form Four']:
            ref_m = tie_old if fl_n == 'Form Four' else tie_new
            c_era = 'MTAALA WA ZAMANI (2010)' if fl_n == 'Form Four' else 'MTAALA MPYA (2023)'
            for s in subjects:
                c_s = str(s['code']).strip()
                if c_s in ref_m:
                    comp_v, pwk_v, tcnt_v = ref_m[c_s]
                    conn.execute("INSERT OR IGNORE INTO curriculum_standards (school_id, form_level, subject_id, curriculum_type, is_compulsory, periods_per_week, topics_count) VALUES (?,?,?,?,?,?,?)",
                                 (sid, fl_n, s['id'], c_era, comp_v, pwk_v, tcnt_v))
        conn.commit()

    cur_stds = conn.execute("SELECT * FROM curriculum_standards WHERE school_id=?", (sid,)).fetchall()
    cur_std_map = {f"{r['form_level']}|{r['subject_id']}": dict(r) for r in cur_stds}
    cur_docs = conn.execute("SELECT * FROM curriculum_docs WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall()
    media_list = conn.execute("SELECT * FROM school_media WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall()
    conn.close()
    return render_template('school_setup.html', school=school, active_tab=active_tab, sub_view=sub_view,
                           master_subjects=master_subjects, subjects=subjects,
                           all_regions=all_regions, locations=locations,
                           streams=streams, combinations=combinations,
                           teachers=teachers, c_teachers=c_teachers,
                           t_subjects=t_subjects, students=students,
                           stu_subs_map=stu_subs_map, media_list=media_list,
                           cur_std_map=cur_std_map, cur_docs=cur_docs,
                           can_edit_setup=can_edit_setup, msg=msg)

# ==============================================================================
# MWENDELEZO WA SECTION YA 6: STUDENTS & DOWNLOAD EXCEL (MWISHO WA SECTION 6)
# ==============================================================================
@app.route('/students', methods=['GET', 'POST'])
def students():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    u_role = session.get('role', '')
    cur_yr = datetime.now().year

    msg = request.args.get('msg', '')
    sch_lvl = (school['level'] or 'O-Level') if school else 'O-Level'
    def_form = 'Darasa la VII' if sch_lvl == 'Primary' else ('Form Six' if sch_lvl == 'A-Level' else 'Form Four')
    f_form = request.args.get('form_level', def_form)
    f_stream = request.args.get('stream', 'ALL')
    f_gender = request.args.get('gender', 'ALL')
    sort_mode = request.args.get('sort_mode', session.get('stu_sort_mode', 'F_FIRST'))
    session['stu_sort_mode'] = sort_mode

    if request.method == 'POST':
        act = request.form.get('action', '')
        if act == 'add_student' and u_role in ('ADMIN', 'HEAD', 'ACADEMIC'):
            reg_no = request.form.get('reg_no', '').strip().upper()
            full_name = request.form.get('full_name', '').strip().upper()
            gender = request.form.get('gender', 'F').strip().upper()
            form_level = request.form.get('form_level', 'Form One').strip()
            stream = request.form.get('stream', 'A').strip().upper()
            parent_phone = request.form.get('parent_phone', '').strip()
            if reg_no and full_name:
                conn.execute('''INSERT INTO students (school_id, reg_no, full_name, gender, form_level, stream, parent_phone, status, admission_year)
                                VALUES (?,?,?,?,?,?,?,'ACTIVE',?)''',
                             (sid, reg_no, full_name, gender, form_level, stream, parent_phone, cur_yr))
                conn.commit()
                return redirect(url_for('students', msg=f"Mwanafunzi {full_name} amesajiliwa kikamilifu!"))

        elif act == 'update_status' and u_role in ('ADMIN', 'HEAD', 'ACADEMIC'):
            st_id = request.form.get('student_id')
            new_st = request.form.get('status', 'ACTIVE')
            conn.execute("UPDATE students SET status=? WHERE id=? AND school_id=?", (new_st, st_id, sid))
            conn.commit()
            return redirect(url_for('students', form_level=f_form, stream=f_stream, msg="Hali ya mwanafunzi imesasishwa!"))

    q = "SELECT s.*, COALESCE(NULLIF((SELECT COUNT(DISTINCT ss.subject_id) FROM student_subjects ss WHERE ss.student_id=s.id), 0), NULLIF((SELECT COUNT(DISTINCT m.subject_id) FROM marks m WHERE m.student_id=s.id), 0), (SELECT COUNT(DISTINCT em.subject_id) FROM exam_marks em WHERE em.student_id=s.id), 0) AS sub_cnt FROM students s WHERE s.school_id=? AND UPPER(TRIM(COALESCE(s.status, 'ACTIVE')))='ACTIVE'"
    params = [sid]
    if f_form and f_form.strip().upper() != 'ALL':
        q += " AND TRIM(LOWER(s.form_level))=TRIM(LOWER(?))"
        params.append(f_form.strip())
    if f_stream and f_stream.strip().upper() != 'ALL':
        q += " AND TRIM(UPPER(s.stream))=TRIM(UPPER(?))"
        params.append(f_stream.strip())
    if f_gender and f_gender.strip().upper() != 'ALL':
        g_u = f_gender.strip().upper()
        if g_u in ('ME', 'M', 'MALE'):
            q += " AND TRIM(UPPER(s.gender)) IN ('M','ME','MALE')"
        elif g_u in ('KE', 'F', 'FEMALE'):
            q += " AND TRIM(UPPER(s.gender)) IN ('F','KE','FEMALE')"

    stus = conn.execute(q, params).fetchall()
    if sort_mode == 'F_FIRST':
        stus = sorted(stus, key=lambda x: (0 if str(x['gender']).upper().startswith(('F', 'K')) else 1, str(x['full_name']).upper()))
    elif sort_mode == 'M_FIRST':
        stus = sorted(stus, key=lambda x: (0 if str(x['gender']).upper().startswith('M') else 1, str(x['full_name']).upper()))
    elif sort_mode == 'ALPHA':
        stus = sorted(stus, key=lambda x: str(x['full_name']).upper())
    else:
        stus = sorted(stus, key=lambda x: str(x['reg_no']).upper())

    streams_list = [r['stream'] for r in conn.execute("SELECT DISTINCT stream FROM students WHERE school_id=? AND stream IS NOT NULL AND stream!='' ORDER BY stream", (sid,)).fetchall()]
    conn.close()
    return render_template('students.html', school=school, students=stus, cur_yr=cur_yr,
                           f_form=f_form, f_stream=f_stream, f_gender=f_gender,
                           sort_mode=sort_mode, streams_list=streams_list, msg=msg)

@app.route('/students/download_excel')
def download_students_excel():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip().upper() for r in str(session.get('role', '')).split(',')]
    if not any(r in ('ADMIN', 'HEAD', 'SUPER_ADMIN') for r in u_roles):
        return redirect(url_for('dashboard'))

    sid = session['school_id']
    cls_filter = request.args.get('form_filter', '').strip()
    conn = get_db()
    if cls_filter:
        rows = conn.execute("SELECT reg_no AS 'Admission No', prems_number AS 'PREMS No', full_name AS 'Majina Kamili', gender AS 'Jinsi', umri AS 'Umri', form_level AS 'Kidato', stream AS 'Mkondo', combination AS 'Mchepuo', village AS 'Kijiji', sub_village AS 'Kitongoji', distance_km AS 'Umbali (Km)', parent_name AS 'Mzazi', parent_phone AS 'Simu ya Mzazi' FROM students WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY full_name", (sid, cls_filter)).fetchall()
        filename = f"Wanafunzi_{cls_filter.replace(' ', '_')}.xlsx"
    else:
        rows = conn.execute("SELECT reg_no AS 'Admission No', prems_number AS 'PREMS No', full_name AS 'Majina Kamili', gender AS 'Jinsi', umri AS 'Umri', form_level AS 'Kidato', stream AS 'Mkondo', combination AS 'Mchepuo', village AS 'Kijiji', sub_village AS 'Kitongoji', distance_km AS 'Umbali (Km)', parent_name AS 'Mzazi', parent_phone AS 'Simu ya Mzazi' FROM students WHERE school_id=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY form_level, full_name", (sid,)).fetchall()
        filename = "Wanafunzi_Wote.xlsx"
    conn.close()

    data = [dict(r) for r in rows] or [{'Admission No': 'KBJ/S0001/2026', 'PREMS No': '', 'Majina Kamili': 'MFANO WA MWANAFUNZI', 'Jinsi': 'M', 'Umri': '14', 'Kidato': cls_filter or 'Form One', 'Mkondo': 'A', 'Mchepuo': 'GENERAL', 'Kijiji': '', 'Kitongoji': '', 'Umbali (Km)': 0, 'Mzazi': '', 'Simu ya Mzazi': ''}]
    headers = list(data[0].keys())
    rows_list = [[d.get(h, '') for h in headers] for d in data]
    excel_io = build_styled_excel(headers, rows_list, sheet_name='Wanafunzi')
    return send_file(excel_io, download_name=filename, as_attachment=True, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
# ==============================================================================
# SECTION YA 7: WALIMU (STAFF), TEACHER PROFILE, USERS & INVENTORY
# DEF ZILIZOMO HUMU:
#   - ensure_teacher_columns(), teachers(), teacher_profile()
#   - download_teachers_excel(), users(), inventory()
# ==============================================================================
def ensure_teacher_columns(conn):
    if 'ensure_teacher_columns' in _SCHEMA_DONE: return
    _SCHEMA_DONE.add('ensure_teacher_columns')
    cols = [
        ("first_name", "TEXT DEFAULT ''"), ("middle_name", "TEXT DEFAULT ''"),
        ("last_name", "TEXT DEFAULT ''"), ("gender", "TEXT DEFAULT 'M'"),
        ("tsc_no", "TEXT DEFAULT ''"), ("check_no", "TEXT DEFAULT ''"),
        ("date_of_birth", "TEXT DEFAULT ''"), ("employment_date", "TEXT DEFAULT ''"),
        ("confirmation_date", "TEXT DEFAULT ''"), ("education_level", "TEXT DEFAULT 'SHAHADA'"),
        ("salary_scale", "TEXT DEFAULT ''"), ("current_rank", "TEXT DEFAULT ''"),
        ("rank_date", "TEXT DEFAULT ''"), ("phone", "TEXT DEFAULT ''"),
        ("work_station", "TEXT DEFAULT ''"), ("email", "TEXT DEFAULT ''"),
        ("nida_no", "TEXT DEFAULT ''"), ("role_title", "TEXT DEFAULT 'TEACHER'"),
        ("photo_url", "TEXT DEFAULT ''"), ("status", "TEXT DEFAULT 'ACTIVE'")
    ]
    for c, t in cols:
        try:
            conn.execute(f"ALTER TABLE teachers ADD COLUMN {c} {t}")
        except Exception:
            pass
    conn.commit()

@app.route('/teachers', methods=['GET', 'POST'])
def teachers():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()
    ensure_teacher_columns(conn)
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    msg = request.args.get('msg', '')

    if request.method == 'POST':
        act = request.form.get('action')
        if act in ['add_teacher', 'edit_full_teacher']:
            fn = request.form['first_name'].strip().upper()
            mn = request.form.get('middle_name', '').strip().upper()
            ln = request.form['last_name'].strip().upper()
            full_n = f"{fn} {mn} {ln}".replace("  ", " ").strip()
            gen = 'M' if request.form.get('gender', 'M').upper() in ['M', 'ME', 'MALE'] else 'F'
            vals = (
                fn, mn, ln, full_n, gen,
                request.form.get('tsc_no', '').strip().upper(), request.form.get('check_no', '').strip().upper(),
                request.form.get('date_of_birth', '').strip(), request.form.get('employment_date', '').strip(),
                request.form.get('confirmation_date', '').strip(), request.form.get('education_level', '').strip().upper(),
                request.form.get('salary_scale', '').strip().upper(), request.form.get('current_rank', '').strip().upper(),
                request.form.get('rank_date', '').strip(), request.form.get('phone', '').strip(),
                request.form.get('work_station', school['name']).strip().upper(), request.form.get('email', '').strip().lower(),
                request.form.get('nida_no', '').strip(), request.form.get('role_title', 'TEACHER').strip().upper()
            )
            if act == 'add_teacher':
                conn.execute('''INSERT INTO teachers (
                                    school_id, first_name, middle_name, last_name, full_name, gender, tsc_no, check_no,
                                    date_of_birth, employment_date, confirmation_date, education_level, salary_scale,
                                    current_rank, rank_date, phone, work_station, email, nida_no, role_title, studied_subjects, form4_index, college_university, status
                                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ACTIVE')''', (sid, *vals, request.form.get('studied_subjects','').strip().upper(), request.form.get('form4_index','').strip().upper(), request.form.get('college_university','').strip().upper()))
                conn.commit()
                msg = "Mwalimu amesajiliwa kikamilifu!"
            else:
                _old_t = conn.execute("SELECT full_name FROM teachers WHERE id=? AND school_id=?", (request.form['teacher_id'], sid)).fetchone()
                conn.execute('''UPDATE teachers SET first_name=?, middle_name=?, last_name=?, full_name=?, gender=?,
                                tsc_no=?, check_no=?, date_of_birth=?, employment_date=?, confirmation_date=?,
                                education_level=?, salary_scale=?, current_rank=?, rank_date=?, phone=?,
                                work_station=?, email=?, nida_no=?, role_title=?, studied_subjects=?, form4_index=?, college_university=?, status=?
                                WHERE id=? AND school_id=?''', (*vals, request.form.get('studied_subjects','').strip().upper(), request.form.get('form4_index','').strip().upper(), request.form.get('college_university','').strip().upper(), request.form.get('status', 'ACTIVE'), request.form['teacher_id'], sid))
                if _old_t and (_old_t['full_name'] or '').strip().upper() != vals[3].strip().upper():
                    [conn.execute(f"UPDATE {tb} SET {cl}=? WHERE school_id=? AND UPPER(TRIM({cl}))=?", (vals[3].strip().upper(), sid, _old_t['full_name'].strip().upper())) for tb,cl in (('users','full_name'),('teacher_schemes','teacher_name'),('teacher_lesson_plans','teacher_name'),('class_journals','teacher_name'),('subject_logbooks','teacher_name'))]
                conn.commit()
            return redirect(url_for('teachers', msg=msg))

        elif act == 'bulk_delete_teachers':
            ids = request.form.getlist('selected_teacher_ids')
            if ids:
                ph = ','.join('?'*len(ids))
                conn.execute(f"DELETE FROM teachers WHERE id IN ({ph}) AND school_id=?", (*ids, sid))
                conn.commit()
            return redirect(url_for('teachers', msg="Mwalimu/Walimu wamefutwa!"))

        elif act == 'bulk_upload_teachers' and 'excel_file' in request.files:
            import pandas as pd
            df = pd.read_excel(request.files['excel_file']).fillna('')
            for _, r in df.iterrows():
                fn = str(r.get('jina_la_kwanza', '')).strip().upper()
                ln = str(r.get('jina_la_mwisho', '')).strip().upper()
                if not fn or not ln:
                    continue
                mn = str(r.get('jina_la_kati', '')).strip().upper()
                gen = 'M' if str(r.get('jinsi', 'M')).strip().upper() in ['M', 'ME', 'MALE'] else 'F'
                phn = str(r.get('namba_ya_simu', '')).replace('.0', '').strip()
                if phn and not phn.startswith('0') and len(phn) == 9:
                    phn = '0' + phn
                conn.execute('''INSERT INTO teachers (
                                    school_id, first_name, middle_name, last_name, full_name, gender, tsc_no, check_no,
                                    date_of_birth, employment_date, confirmation_date, education_level, salary_scale,
                                    current_rank, rank_date, phone, work_station, email, nida_no, role_title, status
                                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'TEACHER','ACTIVE')''',
                             (sid, fn, mn, ln, f"{fn} {mn} {ln}".replace("  ", " ").strip(), gen,
                              str(r.get('tsc_na', '')).strip().upper(), str(r.get('check_namba', '')).replace('.0', '').strip(),
                              str(r.get('tarehe_ya_kuzaliwa', '')).strip(), str(r.get('tarehe_ya_kuajiriwa', '')).strip(),
                              str(r.get('tarehe_ya_kuthibitishwa_kazini', '')).strip(), str(r.get('elimu', '')).strip().upper(),
                              str(r.get('ngazi_ya_mshahara', '')).strip().upper(), str(r.get('cheo_cha_muundo_cha_sasa', '')).strip().upper(),
                              str(r.get('tarehe_ya_cheo_cha_sasa', '')).strip(), phn,
                              str(r.get('kituo_cha_kazi', school['name'])).strip().upper(), str(r.get('barua_pepe', '')).strip().lower(),
                              str(r.get('nida', '')).strip()))
            conn.commit()
            return redirect(url_for('teachers', msg="Walimu wamepakiwa kutoka Excel kikamilifu!"))

    st_filter = request.args.get('status', 'ACTIVE')
    if st_filter == 'ALL':
        t_list = conn.execute("SELECT * FROM teachers WHERE school_id=? ORDER BY id ASC", (sid,)).fetchall()
    else:
        t_list = conn.execute("SELECT * FROM teachers WHERE school_id=? AND (status=? OR status IS NULL OR status='') ORDER BY id ASC", (sid, st_filter)).fetchall()
    from attendance_calendar_engine import ensure_attendance_tables, get_term_cards, get_person_att_stats
    ensure_attendance_tables(conn)
    _tc = get_term_cards(conn, sid)
    _rq = sum(v['elapsed_days'] for v in _tc.values())
    t_att_map = {t['id']: get_person_att_stats(conn, sid, 'teacher', t['id'], _rq) for t in t_list}
    conn.close()
    return render_template('teachers.html', school=school, teachers=t_list, t_att_map=t_att_map, current_filter=st_filter, msg=msg)
# ==============================================================================
# MWENDELEZO WA SECTION YA 7: TEACHER PROFILE & DOWNLOAD EXCEL (SEHEMU YA 1)
# ==============================================================================
@app.route('/teacher_profile/<int:tch_id>', methods=['GET', 'POST'])
def teacher_profile(tch_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    ensure_teacher_columns(conn)
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    tch = conn.execute("SELECT * FROM teachers WHERE id=? AND school_id=?", (tch_id, sid)).fetchone()
    if not tch:
        conn.close()
        return redirect(url_for('teachers'))

    u_roles = [r.strip().upper() for r in str(session.get('role', '')).split(',')]
    is_admin_or_head = any(r in ('ADMIN', 'HEAD', 'SUPER_ADMIN') for r in u_roles)
    cur_user = conn.execute("SELECT * FROM users WHERE id=?", (session['user_id'],)).fetchone()
    is_self = False
    if cur_user:
        if str(cur_user['full_name'] or '').strip().upper() == str(tch['full_name'] or '').strip().upper():
            is_self = True
        elif tch['email'] and str(cur_user['email'] if 'email' in cur_user.keys() else '').strip().lower() == str(tch['email']).strip().lower():
            is_self = True

    msg = request.args.get('msg', '')
    if request.method == 'POST' and (is_admin_or_head or is_self):
        act = request.form.get('action', '')
        if act == 'update_teacher_photo_profile':
            new_photo = tch['photo_url'] if 'photo_url' in tch.keys() and tch['photo_url'] else ''
            cam_b64 = request.form.get('captured_photo_data', '').strip()
            photo_file = request.files.get('photo_file')

            if cam_b64 and cam_b64.startswith('data:image'):
                import base64
                up_dir = os.path.join('static', 'uploads', 'teachers')
                os.makedirs(up_dir, exist_ok=True)
                _, encoded = cam_b64.split(',', 1)
                fname_safe = f"tch_cam_{sid}_{tch_id}_{int(datetime.now().timestamp())}.jpg"
                with open(os.path.join(up_dir, fname_safe), 'wb') as img_f:
                    img_f.write(base64.b64decode(encoded))
                new_photo = f"/static/uploads/teachers/{fname_safe}"
            elif photo_file and photo_file.filename:
                from werkzeug.utils import secure_filename
                up_dir = os.path.join('static', 'uploads', 'teachers')
                os.makedirs(up_dir, exist_ok=True)
                ext = os.path.splitext(secure_filename(photo_file.filename))[1].lower() or '.jpg'
                fname_safe = f"tch_{sid}_{tch_id}_{int(datetime.now().timestamp())}{ext}"
                photo_file.save(os.path.join(up_dir, fname_safe))
                new_photo = f"/static/uploads/teachers/{fname_safe}"

            conn.execute("UPDATE teachers SET photo_url=? WHERE id=? AND school_id=?", (new_photo, tch_id, sid))
            if is_self:
                session['user_photo'] = new_photo
            conn.commit()
            return redirect(url_for('teacher_profile', tch_id=tch_id, msg="✅ Picha ya Profile ya Mwalimu imehifadhiwa kikamilifu!"))

    matched_user = conn.execute("SELECT * FROM users WHERE school_id=? AND UPPER(TRIM(full_name))=?",
                                (sid, str(tch['full_name'] or '').strip().upper())).fetchone()
    u_match_id = matched_user['id'] if matched_user else -1

    teaching_subjects = conn.execute("""
        SELECT ts.form_level, ts.stream, s.code, s.name AS subject_name
        FROM teacher_subjects ts JOIN subjects s ON ts.subject_id = s.id
        WHERE ts.school_id=? AND ts.teacher_id=? ORDER BY ts.form_level ASC, s.name ASC
    """, (sid, u_match_id)).fetchall()

    class_duties = conn.execute("SELECT form_level, stream FROM class_teachers WHERE school_id=? AND teacher_id=? ORDER BY form_level ASC, stream ASC", (sid, u_match_id)).fetchall()
    conn.close()
    return render_template('teacher_profile.html', school=school, tch=tch,
                           matched_user=matched_user, teaching_subjects=teaching_subjects,
                           class_duties=class_duties, can_edit=(is_admin_or_head or is_self), msg=msg)

@app.route('/teachers/download_excel')
def download_teachers_excel():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    ensure_teacher_columns(conn)
    rows = conn.execute('''SELECT first_name AS jina_la_kwanza, middle_name AS jina_la_kati, last_name AS jina_la_mwisho,
                                  gender AS jinsi, tsc_no AS tsc_na, check_no AS check_namba,
                                  date_of_birth AS tarehe_ya_kuzaliwa, employment_date AS tarehe_ya_kuajiriwa,
                                  confirmation_date AS tarehe_ya_kuthibitishwa_kazini, education_level AS elimu,
                                  salary_scale AS ngazi_ya_mshahara, current_rank AS cheo_cha_muundo_cha_sasa,
                                  rank_date AS tarehe_ya_cheo_cha_sasa, phone AS namba_ya_simu,
                                  work_station AS kituo_cha_kazi, email AS barua_pepe, nida_no AS nida
                           FROM teachers WHERE school_id=? ORDER BY id ASC''', (session['school_id'],)).fetchall()
    conn.close()
    cols = ['jina_la_kwanza', 'jina_la_kati', 'jina_la_mwisho', 'jinsi', 'tsc_na', 'check_namba', 'tarehe_ya_kuzaliwa', 'tarehe_ya_kuajiriwa', 'tarehe_ya_kuthibitishwa_kazini', 'elimu', 'ngazi_ya_mshahara', 'cheo_cha_muundo_cha_sasa', 'tarehe_ya_cheo_cha_sasa', 'namba_ya_simu', 'kituo_cha_kazi', 'barua_pepe', 'nida']
    data = [dict(r) for r in rows] or [{c: '' for c in cols}]
    rows_list = [[d.get(h, '') for h in cols] for d in data]
    excel_io = build_styled_excel(cols, rows_list, sheet_name='Walimu', unlock_from_col=1)
    return send_file(excel_io, download_name="Walimu_Wote.xlsx", as_attachment=True, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
# ==============================================================================
# MWENDELEZO WA SECTION YA 7: USERS & INVENTORY (MWISHO WA SECTION YA 7)
# ==============================================================================
@app.route('/users', methods=['GET', 'POST'])
def users():
    return redirect(url_for('users_admin'))

@app.route('/inventory', methods=['GET', 'POST'])
def inventory():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    can_edit_tt = any(r in ('HEAD', 'PRINCIPAL', 'ACADEMIC') for r in u_roles)
    if request.method == 'POST' and not can_edit_tt:
        return redirect(url_for('timetable', msg='🔒 ZUIO: Ratiba ya Shule inaundwa na kuhaririwa na Mkuu wa Shule na Mtaaluma TU!'))
    sid = session['school_id']
    conn = get_db()

    conn.execute('''CREATE TABLE IF NOT EXISTS school_books (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        title TEXT, subject_name TEXT, form_level TEXT,
                        publisher TEXT, total_copies INTEGER DEFAULT 0,
                        available_copies INTEGER DEFAULT 0, date_added TEXT)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS book_issues (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        book_id INTEGER, borrower_type TEXT, borrower_id INTEGER,
                        borrower_name TEXT, copy_number TEXT, issue_date TEXT,
                        due_date TEXT, return_date TEXT, status TEXT DEFAULT 'ISSUED')''')
    conn.commit()
    active_tab = request.args.get('tab', 'stock')

    if request.method == 'POST':
        act = request.form.get('action')
        active_tab = request.form.get('current_tab', 'stock')
        if act == 'add_book':
            copies = int(request.form['total_copies'])
            conn.execute('''INSERT INTO school_books (school_id, title, subject_name, form_level, publisher, total_copies, available_copies, date_added)
                            VALUES (?, ?, ?, ?, ?, ?, ?, DATE('now'))''',
                         (sid, request.form['title'].strip().upper(), request.form['subject_name'].strip().upper(),
                          request.form['form_level'], request.form.get('publisher', '').strip().upper(), copies, copies))
            conn.commit()
        elif act == 'issue_book':
            book_id = int(request.form['book_id'])
            b_type = request.form['borrower_type']
            b_id = int(request.form['borrower_id'])
            copy_no = request.form.get('copy_number', '').strip().upper()
            due_dt = request.form.get('due_date', '')
            bk = conn.execute("SELECT available_copies FROM school_books WHERE id=? AND school_id=?", (book_id, sid)).fetchone()
            if bk and bk['available_copies'] > 0:
                if b_type == 'TEACHER':
                    tr = conn.execute("SELECT full_name FROM teachers WHERE id=?", (b_id,)).fetchone()
                    b_name = tr['full_name'] if tr else 'MWALIMU'
                else:
                    st = conn.execute("SELECT full_name, reg_no, form_level, stream FROM students WHERE id=?", (b_id,)).fetchone()
                    b_name = f"{st['full_name']} ({st['reg_no']} - {st['form_level']} {st['stream']})" if st else 'MWANAFUNZI'
                conn.execute('''INSERT INTO book_issues (school_id, book_id, borrower_type, borrower_id, borrower_name, copy_number, issue_date, due_date, status)
                                VALUES (?, ?, ?, ?, ?, ?, DATE('now'), ?, 'ISSUED')''',
                             (sid, book_id, b_type, b_id, b_name, copy_no, due_dt))
                conn.execute("UPDATE school_books SET available_copies = available_copies - 1 WHERE id=?", (book_id,))
                conn.commit()
        elif act == 'return_book':
            issue_id = int(request.form['issue_id'])
            iss = conn.execute("SELECT book_id, status FROM book_issues WHERE id=? AND school_id=?", (issue_id, sid)).fetchone()
            if iss and iss['status'] == 'ISSUED':
                conn.execute("UPDATE book_issues SET status='RETURNED', return_date=DATE('now') WHERE id=?", (issue_id,))
                conn.execute("UPDATE school_books SET available_copies = available_copies + 1 WHERE id=?", (iss['book_id'],))
                conn.commit()
        elif act == 'mark_lost':
            conn.execute("UPDATE book_issues SET status='LOST' WHERE id=? AND school_id=?", (int(request.form['issue_id']), sid))
            conn.commit()
        elif act == 'delete_book':
            conn.execute("DELETE FROM school_books WHERE id=? AND school_id=?", (request.form['book_id'], sid))
            conn.commit()
        return redirect(url_for('inventory', tab=active_tab))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY name", (sid,)).fetchall()
    books = conn.execute("SELECT * FROM school_books WHERE school_id=? ORDER BY form_level, subject_name, title", (sid,)).fetchall()
    teachers = conn.execute("SELECT id, full_name FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()
    my_tr = conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(TRIM(full_name))=?", (sid, (session.get('full_name') or '').strip().upper())).fetchone()
    my_tid = my_tr['id'] if my_tr else 0
    ct_r = conn.execute("SELECT form_level, stream FROM class_teachers WHERE school_id=? AND teacher_id=?", (sid, my_tid)).fetchall() if my_tid else []
    is_mgr = any(r in ('HEAD','MKUU','PRINCIPAL','ADMIN','SUPERADMIN','SUPER_ADMIN','ACADEMIC') for r in u_roles)
    is_edu = any(r in ('AEK','DSEO','DPEO','DEO','WEO','QA','AFISA') for r in u_roles)
    tt_scope = 'MGR' if is_mgr else ('EDU' if is_edu else ('CT' if (ct_r or 'CLASS_TEACHER' in u_roles) else 'SUB_TCH'))
    can_edit_tt = any(r in ('HEAD','MKUU','PRINCIPAL','ADMIN','SUPERADMIN','SUPER_ADMIN') for r in u_roles) or ('ACADEMIC' in u_roles and not int(school['tt_locked'] or 0))
    if tt_scope == 'SUB_TCH':
        if view_mode not in ('general', 'teacher'): view_mode = 'general'
        teachers = [t for t in teachers if t['id'] == my_tid]; sel_tch = str(my_tid)
    elif tt_scope == 'CT':
        if view_mode not in ('general', 'class', 'teacher'): view_mode = 'general'
        ct_fls = set(r['form_level'] for r in ct_r)
        ct_tids = set(r[0] for r in conn.execute("SELECT DISTINCT teacher_id FROM school_timetable WHERE school_id=? AND form_level IN (%s)" % (','.join('?'*len(ct_fls)) or "''"), (sid, *ct_fls)).fetchall()) if ct_fls else set()
        teachers = [t for t in teachers if t['id'] in ct_tids or t['id'] == my_tid]
    elif tt_scope == 'EDU' and view_mode not in ('general', 'class', 'teacher'):
        view_mode = 'general'
    students = conn.execute("SELECT id, reg_no, full_name, form_level, stream FROM students WHERE school_id=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY form_level, stream, full_name", (sid,)).fetchall()
    issues = conn.execute('''SELECT bi.*, sb.title AS book_title, sb.subject_name, sb.form_level
                             FROM book_issues bi JOIN school_books sb ON bi.book_id = sb.id
                             WHERE bi.school_id=? ORDER BY bi.id DESC''', (sid,)).fetchall()
    conn.close()
    return render_template('inventory.html', school=school, subjects=subjects, books=books,
                           teachers=teachers, students=students, issues=issues, active_tab=active_tab)
# ==============================================================================
# SECTION YA 8: RATIBA YA VIPINDI (TIMETABLE) & MITIHANI / ALAMA (EXAMS)
# DEF ZILIZOMO HUMU:
#   - format_teacher_tt(), timetable() [prio_fn]
#   - calc_necta_grade(), download_marks_template(), print_exam_sheet(), exams()
# ==============================================================================
def format_teacher_tt(full_name):
    if not full_name:
        return ''
    parts = [p.strip() for p in full_name.split() if p.strip()]
    if len(parts) == 1:
        return f"({parts[0].capitalize()})"
    initials = ".".join([p[0].upper() for p in parts[:-1]]) + "."
    surname = parts[-1].capitalize()
    return f"({initials} {surname})"

@app.route('/timetable', methods=['GET', 'POST'])
def timetable():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    sid = session['school_id']
    conn = get_db()

    conn.execute('''CREATE TABLE IF NOT EXISTS school_timetable (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        day_name TEXT, period_no INTEGER, form_level TEXT,
                        stream TEXT, subject_id INTEGER, teacher_id INTEGER,
                        custom_label TEXT DEFAULT '')''')
    conn.execute('''CREATE TABLE IF NOT EXISTS timetable_periods (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        period_no INTEGER, start_time TEXT, end_time TEXT,
                        period_label TEXT DEFAULT '', slot_type TEXT DEFAULT 'PERIOD',
                        UNIQUE(school_id, period_no))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS timetable_allocations (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        item_type TEXT, form_level TEXT DEFAULT 'Form One',
                        subject_id INTEGER DEFAULT 0, activity_name TEXT DEFAULT '',
                        periods_per_week INTEGER DEFAULT 4, rule_type TEXT DEFAULT 'ANY_TIME')''')
    for alter_tt in [
        "ALTER TABLE timetable_periods ADD COLUMN period_label TEXT DEFAULT ''",
        "ALTER TABLE timetable_periods ADD COLUMN slot_type TEXT DEFAULT 'PERIOD'",
        "ALTER TABLE timetable_allocations ADD COLUMN form_level TEXT DEFAULT 'Form One'",
        "ALTER TABLE schools ADD COLUMN tt_locked INTEGER DEFAULT 0"
    ]:
        try:
            conn.execute(alter_tt)
        except Exception:
            pass
    conn.execute("DELETE FROM timetable_allocations WHERE school_id=? AND form_level IN ('Form One','Form Two','Form Three') AND subject_id IN (SELECT id FROM subjects WHERE school_id=? AND (code='011' OR UPPER(name)='CIVICS'))",(sid,sid))
    conn.execute("DELETE FROM teacher_subjects WHERE school_id=? AND form_level IN ('Form One','Form Two','Form Three') AND subject_id IN (SELECT id FROM subjects WHERE school_id=? AND (code='011' OR UPPER(name)='CIVICS'))",(sid,sid))
    from official_syllabus_engine import get_official_ppw_map as _opm
    for (_cd,_fl),_nw in _opm().items(): conn.execute("UPDATE timetable_allocations SET periods_per_week=? WHERE school_id=? AND form_level=? AND subject_id IN (SELECT id FROM subjects WHERE school_id=? AND code=?)",(_nw,sid,_fl,sid,_cd))
    conn.commit()
    conn.commit()

    p_cnt = conn.execute("SELECT COUNT(*) FROM timetable_periods WHERE school_id=?", (sid,)).fetchone()[0]
    if p_cnt == 0:
        default_p = [
            (1,'8:00 AM','8:40 AM','PERIOD 1','PERIOD'), (2,'8:40 AM','9:20 AM','PERIOD 2','PERIOD'),
            (3,'9:20 AM','10:00 AM','PERIOD 3','PERIOD'), (4,'10:00 AM','10:40 AM','PERIOD 4','PERIOD'),
            (5,'10:40 AM','11:00 AM','TEA BREAK','BREAK'), (6,'11:00 AM','11:40 AM','PERIOD 5','PERIOD'),
            (7,'11:40 AM','12:20 PM','PERIOD 6','PERIOD'), (8,'12:20 PM','1:00 PM','LUNCH','BREAK'),
            (9,'1:00 PM','1:40 PM','PERIOD 7','PERIOD'), (10,'1:40 PM','2:20 PM','PERIOD 8','PERIOD'),
            (11,'2:20 PM','3:00 PM','PERIOD 9','PERIOD'), (12,'3:00 PM','3:20 PM','BREAK TIME','BREAK'),
            (13,'3:20 PM','4:00 PM','PERIOD 10','PERIOD'), (14,'4:00 PM','4:40 PM','PERIOD 11','PERIOD')
        ]
        for pn, ts, te, lbl, stp in default_p:
            conn.execute("INSERT INTO timetable_periods (school_id, period_no, start_time, end_time, period_label, slot_type) VALUES (?,?,?,?,?,?)", (sid, pn, ts, te, lbl, stp))
        conn.commit()

    msg = request.args.get('msg', '')
    view_mode = request.args.get('view', 'class')
    sel_cls = request.args.get('form_level', 'Form One')
    sel_str = request.args.get('stream', 'A')
    sel_tch = request.args.get('teacher_id', '')
    sel_stu = request.args.get('student_id', '')
# ==============================================================================
# MWENDELEZO WA SECTION YA 8: TIMETABLE (SEHEMU YA 2 - POST & AUTO GENERATE)
# ==============================================================================
    if request.method == 'POST':
        act = request.form.get('action')
        view_mode = request.form.get('view_mode', view_mode)
        sel_cls = request.form.get('form_level', sel_cls)
        sel_str = request.form.get('stream', sel_str)
        is_locked = conn.execute("SELECT tt_locked FROM schools WHERE id=?", (sid,)).fetchone()['tt_locked']
        is_head_tt = any(r in ('HEAD', 'PRINCIPAL') for r in u_roles)
        if act == 'toggle_lock':
            if not is_head_tt:
                conn.close()
                return redirect(url_for('timetable', view=view_mode, form_level=sel_cls, stream=sel_str, teacher_id=sel_tch, student_id=sel_stu, msg="🔒 ZUIO: Mkuu wa Shule pekee ndiye mwenye mamlaka ya kufunga (LOCK) au kufungua (UNLOCK) Ratiba ya Shule!"))
            new_st = 0 if is_locked else 1
            conn.execute("UPDATE schools SET tt_locked=? WHERE id=?", (new_st, sid))
            conn.commit()
            msg = "🔒 Ratiba imefungwa (LOCKED) na Mkuu wa Shule! Hakuna anayeweza kubadilisha chochote hadi Mkuu aifungue." if new_st else "🔓 Ratiba imefunguliwa (UNLOCKED) na Mkuu wa Shule kwa marekebisho."
            conn.close()
            return redirect(url_for('timetable', view=view_mode, form_level=sel_cls, stream=sel_str, teacher_id=sel_tch, student_id=sel_stu, msg=msg))

        is_admin_tt = any(r in ('ADMIN', 'SUPERADMIN', 'SUPER_ADMIN') for r in u_roles)
        if is_locked or not (is_head_tt or is_admin_tt or 'ACADEMIC' in u_roles):
            conn.close()
            return redirect(url_for('timetable', view=view_mode, form_level=sel_cls, stream=sel_str, teacher_id=sel_tch, student_id=sel_stu, msg="🔒 ZUIO: Huna ruhusa ya kubadilisha Ratiba (au imefungwa na Mkuu wa Shule)."))
        if act == 'save_template_headers':
            n_per = max(3, min(20, int(request.form['total_periods'])))
            conn.execute("DELETE FROM timetable_periods WHERE school_id=? AND period_no > ?", (sid, n_per))
            for i in range(1, n_per + 1):
                lbl = request.form.get(f'label_{i}', f'PERIOD {i}').strip().upper()
                st = request.form.get(f'start_{i}', '8:00 AM').strip().upper()
                et = request.form.get(f'end_{i}', '8:40 AM').strip().upper()
                stype = request.form.get(f'stype_{i}', 'PERIOD')
                conn.execute("INSERT OR REPLACE INTO timetable_periods (school_id, period_no, start_time, end_time, period_label, slot_type) VALUES (?, ?, ?, ?, ?, ?)", (sid, i, st, et, lbl, stype))
            conn.commit()
            msg = f"Template ya Header ({n_per} safu) imehifadhiwa kikamilifu!"
        elif act == 'save_allocations':
            target_fl = request.form.get('target_form_level', 'Form One')
            for key, val in request.form.items():
                if key.startswith('sub_cnt_'):
                    sub_id = int(key.split('_')[-1])
                    cnt = int(val or 0)
                    rules_list = request.form.getlist(f'sub_rules_{sub_id}')
                    rules_str = ','.join(rules_list) if rules_list else 'ANY_TIME'
                    ex = conn.execute("SELECT id FROM timetable_allocations WHERE school_id=? AND item_type='SUBJECT' AND form_level=? AND subject_id=?", (sid, target_fl, sub_id)).fetchone()
                    if ex:
                        conn.execute("UPDATE timetable_allocations SET periods_per_week=?, rule_type=? WHERE id=?", (cnt, rules_str, ex['id']))
                    else:
                        conn.execute("INSERT INTO timetable_allocations (school_id, item_type, form_level, subject_id, periods_per_week, rule_type) VALUES (?,'SUBJECT',?,?,?,?)", (sid, target_fl, sub_id, cnt, rules_str))
            conn.commit()
            msg = f"Vigezo na vipindi vya {target_fl} vimehifadhiwa!"

        elif act == 'add_activity':
            act_name = request.form['activity_name'].strip().upper()
            cnt = int(request.form.get('periods_per_week', 1))
            if act_name:
                conn.execute("INSERT INTO timetable_allocations (school_id, item_type, activity_name, periods_per_week, rule_type) VALUES (?,'ACTIVITY',?,?,'ANY_TIME')", (sid, act_name, cnt))
                conn.commit()
                msg = f"Activity '{act_name}' imeongezwa!"

        elif act == 'delete_activity':
            conn.execute("DELETE FROM timetable_allocations WHERE id=? AND school_id=?", (request.form['alloc_id'], sid))
            conn.commit()
            msg = "Activity imeondolewa."

        elif act == 'assign_bulk_activity':
            act_name = request.form['bulk_activity_name']
            sel_classes = request.form.getlist('target_classes')
            sel_days = request.form.getlist('target_days')
            sel_pers = [int(p) for p in request.form.getlist('target_periods')]
            for c_str in sel_classes:
                fl, st = c_str.split('|')
                for d in sel_days:
                    for p in sel_pers:
                        conn.execute("DELETE FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND form_level=? AND stream=?", (sid, d, p, fl, st))
                        conn.execute("INSERT INTO school_timetable (school_id, day_name, period_no, form_level, stream, subject_id, teacher_id, custom_label) VALUES (?,?,?,?,?,0,0,?)", (sid, d, p, fl, st, act_name))
            conn.commit()
            msg = f"Activity '{act_name}' imepangwa kwenye madarasa yaliyochaguliwa!"
# ==============================================================================
# MWENDELEZO WA SECTION YA 8: TIMETABLE (SEHEMU YA 3A - AUTO GENERATE)
# ==============================================================================
        elif act == 'auto_generate':
            import random
            conn.commit()
            conn.execute("DELETE FROM school_timetable WHERE school_id=? AND custom_label=''", (sid,))
            all_p = conn.execute("SELECT period_no, slot_type, start_time FROM timetable_periods WHERE school_id=? ORDER BY period_no", (sid,)).fetchall()
            teaching_p = [r['period_no'] for r in all_p if r['slot_type'] != 'BREAK']
            def _t2m(st):
                try:
                    t=str(st or '').strip().upper(); pm=('PM' in t); t=t.replace('AM','').replace('PM','').strip(); hh,mm=map(int,t.split(':')); hh=(0 if hh==12 else hh)+(12 if pm else 0); return hh*60+mm
                except Exception: return -1
            win_800_1240=[r['period_no'] for r in all_p if r['slot_type']!='BREAK' and 480<=_t2m(r['start_time'])<760] or teaching_p[:6]
            win_1140_1400=[r['period_no'] for r in all_p if r['slot_type']!='BREAK' and 700<=_t2m(r['start_time'])<840] or teaching_p[5:9]
            valid_pairs = [(all_p[i]['period_no'], all_p[i+1]['period_no']) for i in range(len(all_p) - 1)
                           if all_p[i]['slot_type'] != 'BREAK' and all_p[i+1]['slot_type'] != 'BREAK']

            early_morn_p, late_morn_p, aft_p = teaching_p[:4], teaching_p[4:6], teaching_p[6:]
            early_pairs = [pr for pr in valid_pairs if pr[0] in early_morn_p and pr[1] in early_morn_p]
            late_morn_pairs = [pr for pr in valid_pairs if pr[0] in late_morn_p and pr[1] in late_morn_p]
            aft_pairs = [pr for pr in valid_pairs if pr not in early_pairs and pr not in late_morn_pairs]

            alloc_map = {(a['form_level'], a['subject_id']): (a['periods_per_week'], a['rule_type'] or 'ANY_TIME')
                         for a in conn.execute("SELECT * FROM timetable_allocations WHERE school_id=? AND item_type='SUBJECT'", (sid,)).fetchall()}
            ts_rows = conn.execute("SELECT ts.*, s.name AS sub_name FROM teacher_subjects ts JOIN subjects s ON ts.subject_id=s.id WHERE ts.school_id=?", (sid,)).fetchall()

            def prio_fn(r):
                rl = alloc_map.get((r['form_level'], r['subject_id']), (4, 'ANY_TIME'))[1]
                nm = r['sub_name'].upper()
                if 'MORNING_PRIORITY' in rl: return 0
                if any(k in nm for k in ['PHYSICS', 'CHEMISTRY', 'BIOLOGY', 'ENGLISH', 'MATH']): return 1
                if 'ALL_DOUBLE' in rl or 'DOUBLE_FIRST' in rl: return 2
                return 3

            days_base = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY']
            for item in sorted(ts_rows, key=prio_fn):
                target_cnt, rule_str = alloc_map.get((item['form_level'], item['subject_id']), (4, 'ANY_TIME'))
                rules = rule_str.split(',')
                nm = item['sub_name'].upper()
                is_morn_prio = ('MORNING_PRIORITY' in rules)
                is_sci_eng = any(k in nm for k in ['PHYSICS', 'CHEMISTRY', 'BIOLOGY', 'ENGLISH'])

                early_quota = max(1, min(target_cnt - 1, int(round(target_cnt * 0.8)))) if (is_morn_prio and target_cnt >= 2) else (int(round(target_cnt * 0.5)) if is_sci_eng else 0)
                pair_order = (early_pairs + late_morn_pairs + aft_pairs) if (is_morn_prio or is_sci_eng) else (late_morn_pairs + aft_pairs + early_pairs)
                single_order = (early_morn_p + late_morn_p + aft_p) if (is_morn_prio or is_sci_eng) else (late_morn_p + aft_p + early_morn_p)
                placed, early_placed = 0, 0
# ==============================================================================
# MWENDELEZO WA SECTION YA 8: TIMETABLE (SEHEMU YA 3B - MWISHO WA TIMETABLE)
# ==============================================================================
                if 'ALL_DOUBLE' in rules or 'DOUBLE_FIRST' in rules:
                    pairs_needed = (target_cnt // 2) if 'DOUBLE_FIRST' in rules else ((target_cnt + 1) // 2)
                    p_done = 0
                    for p1, p2 in pair_order:
                        d_shuf = days_base[:]; random.shuffle(d_shuf)
                        for d in d_shuf:
                            if p_done >= pairs_needed or placed >= target_cnt: break
                            t1 = conn.execute("SELECT id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND teacher_id=?", (sid, d, p1, item['teacher_id'])).fetchone()
                            t2 = conn.execute("SELECT id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND teacher_id=?", (sid, d, p2, item['teacher_id'])).fetchone()
                            c1 = conn.execute("SELECT id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND form_level=? AND stream=?", (sid, d, p1, item['form_level'], item['stream'])).fetchone()
                            c2 = conn.execute("SELECT id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND form_level=? AND stream=?", (sid, d, p2, item['form_level'], item['stream'])).fetchone()
                            d_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM school_timetable WHERE school_id=? AND day_name=? AND form_level=? AND stream=? AND subject_id=?", (sid, d, item['form_level'], item['stream'], item['subject_id'])).fetchone()['cnt']
                            if not t1 and not t2 and not c1 and not c2 and d_cnt == 0:
                                for px in (p1, p2):
                                    if placed < target_cnt:
                                        conn.execute("INSERT INTO school_timetable (school_id, day_name, period_no, form_level, stream, subject_id, teacher_id, custom_label) VALUES (?,?,?,?,?,?,?,'')",
                                                     (sid, d, px, item['form_level'], item['stream'], item['subject_id'], item['teacher_id']))
                                        placed += 1
                                        if px in early_morn_p: early_placed += 1
                                p_done += 1

                max_day = 1 if 'ALL_SINGLE' in rules else 2
                for p in single_order:
                    d_shuf = days_base[:]; random.shuffle(d_shuf)
                    for d in d_shuf:
                        if placed >= target_cnt: break
                        if early_quota > 0 and early_placed >= early_quota and p in early_morn_p and placed < target_cnt - 1:
                            continue
                        t_busy = conn.execute("SELECT id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND teacher_id=?", (sid, d, p, item['teacher_id'])).fetchone()
                        c_busy = conn.execute("SELECT id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND form_level=? AND stream=?", (sid, d, p, item['form_level'], item['stream'])).fetchone()
                        d_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM school_timetable WHERE school_id=? AND day_name=? AND form_level=? AND stream=? AND subject_id=?", (sid, d, item['form_level'], item['stream'], item['subject_id'])).fetchone()['cnt']
                        if not t_busy and not c_busy and d_cnt < max_day:
                            conn.execute("INSERT INTO school_timetable (school_id, day_name, period_no, form_level, stream, subject_id, teacher_id, custom_label) VALUES (?,?,?,?,?,?,?,'')",
                                         (sid, d, p, item['form_level'], item['stream'], item['subject_id'], item['teacher_id']))
                            placed += 1
                            if p in early_morn_p: early_placed += 1
            for it in ts_rows:
                fl,st,sb,tc=it['form_level'],it['stream'],it['subject_id'],it['teacher_id']
                t_cnt,r_str=alloc_map.get((fl,sb),(4,'ANY_TIME'))
                cur=conn.execute("SELECT id,day_name,period_no FROM school_timetable WHERE school_id=? AND form_level=? AND stream=? AND subject_id=?",(sid,fl,st,sb)).fetchall()
                if cur and not any(r['period_no'] in win_800_1240 for r in cur):
                    src=next((r for r in cur if r['period_no'] not in win_800_1240),None)
                    for d in days_base:
                        if not src: break
                        for wp in win_800_1240:
                            if conn.execute("SELECT 1 FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND teacher_id=?",(sid,d,wp,tc)).fetchone(): continue
                            dst=conn.execute("SELECT id,subject_id,teacher_id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND form_level=? AND stream=? AND custom_label=''",(sid,d,wp,fl,st)).fetchone()
                            if not dst:
                                conn.execute("UPDATE school_timetable SET day_name=?,period_no=? WHERE id=?",(d,wp,src['id'])); src=None; break
                            elif not conn.execute("SELECT 1 FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND teacher_id=?",(sid,src['day_name'],src['period_no'],dst['teacher_id'])).fetchone():
                                conn.execute("UPDATE school_timetable SET day_name=?,period_no=? WHERE id=?",(d,wp,src['id'])); conn.execute("UPDATE school_timetable SET day_name=?,period_no=? WHERE id=?",(src['day_name'],src['period_no'],dst['id'])); src=None; break
                if 'MORNING_PRIORITY' in r_str.split(',') and t_cnt>=2:
                    cur2=conn.execute("SELECT id,day_name,period_no FROM school_timetable WHERE school_id=? AND form_level=? AND stream=? AND subject_id=?",(sid,fl,st,sb)).fetchall()
                    if cur2 and not any(r['period_no'] in win_1140_1400 for r in cur2):
                        src2=next((r for r in cur2 if r['period_no'] not in win_1140_1400),None)
                        for d in days_base:
                            if not src2: break
                            for wp in win_1140_1400:
                                if conn.execute("SELECT 1 FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND teacher_id=?",(sid,d,wp,tc)).fetchone(): continue
                                dst2=conn.execute("SELECT id,subject_id,teacher_id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND form_level=? AND stream=? AND custom_label=''",(sid,d,wp,fl,st)).fetchone()
                                if not dst2:
                                    conn.execute("UPDATE school_timetable SET day_name=?,period_no=? WHERE id=?",(d,wp,src2['id'])); src2=None; break
                                elif not conn.execute("SELECT 1 FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND teacher_id=?",(sid,src2['day_name'],src2['period_no'],dst2['teacher_id'])).fetchone():
                                    conn.execute("UPDATE school_timetable SET day_name=?,period_no=? WHERE id=?",(d,wp,src2['id'])); conn.execute("UPDATE school_timetable SET day_name=?,period_no=? WHERE id=?",(src2['day_name'],src2['period_no'],dst2['id'])); src2=None; break
            conn.commit()
            msg = "Ratiba imepangwa! Vigezo vyote (ikiwemo 8:00-12:40 na 11:40-2:00 kwa kila mkondo) vimezingatiwa."

        elif act == 'add_slot':
            day_n, p_start = request.form['day_name'], int(request.form['period_no'])
            periods_to_add = [p_start, p_start + 1] if request.form.get('is_double') == '1' else [p_start]
            c_label = request.form.get('custom_label', '').strip().upper()
            sub_id = int(request.form['subject_id']) if request.form.get('subject_id') else 0
            tch_id = int(request.form['teacher_id']) if request.form.get('teacher_id') else 0
            conflict = False
            for p in periods_to_add:
                if tch_id and conn.execute("SELECT id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND teacher_id=?", (sid, day_n, p, tch_id)).fetchone():
                    msg = f"MGONGANO: Mwalimu tayari ana kipindi siku ya {day_n}!"; conflict = True; break
                if conn.execute("SELECT id FROM school_timetable WHERE school_id=? AND day_name=? AND period_no=? AND form_level=? AND stream=?", (sid, day_n, p, sel_cls, sel_str)).fetchone():
                    msg = f"MGONGANO: Darasa la {sel_cls} ({sel_str}) tayari lina kipindi muda huo!"; conflict = True; break
            if not conflict:
                for p in periods_to_add:
                    conn.execute("INSERT INTO school_timetable (school_id, day_name, period_no, form_level, stream, subject_id, teacher_id, custom_label) VALUES (?,?,?,?,?,?,?,?)", (sid, day_n, p, sel_cls, sel_str, sub_id, tch_id, c_label))
                conn.commit(); msg = "Kipindi kimehifadhiwa kwenye ratiba!"

        elif act == 'delete_slot':
            conn.execute("DELETE FROM school_timetable WHERE id=? AND school_id=?", (request.form['slot_id'], sid))
            conn.commit(); msg = "Kipindi kimeondolewa."

        return redirect(url_for('timetable', view=view_mode, form_level=sel_cls, stream=sel_str, teacher_id=sel_tch, student_id=sel_stu, msg=msg))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    streams = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='STREAM' ORDER BY value", (sid,)).fetchall()
    subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY code", (sid,)).fetchall()
    teachers = conn.execute("SELECT id, full_name FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()
    students = conn.execute("SELECT id, reg_no, full_name, form_level, stream FROM students WHERE school_id=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY form_level, stream, full_name", (sid,)).fetchall()
    my_tr = conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(TRIM(full_name))=?", (sid, (session.get('full_name') or '').strip().upper())).fetchone()
    my_tid = my_tr['id'] if my_tr else 0
    ct_r = conn.execute("SELECT form_level, stream FROM class_teachers WHERE school_id=? AND teacher_id=?", (sid, my_tid)).fetchall() if my_tid else []
    is_mgr = any(r in ('HEAD','MKUU','PRINCIPAL','ADMIN','SUPERADMIN','SUPER_ADMIN','ACADEMIC') for r in u_roles)
    is_edu = any(r in ('AEK','DSEO','DPEO','DEO','WEO','QA','AFISA') for r in u_roles)
    tt_scope = 'MGR' if is_mgr else ('EDU' if is_edu else ('CT' if (ct_r or 'CLASS_TEACHER' in u_roles) else 'SUB_TCH'))
    can_edit_tt = any(r in ('HEAD','MKUU','PRINCIPAL','ADMIN','SUPERADMIN','SUPER_ADMIN') for r in u_roles) or ('ACADEMIC' in u_roles and not int(school['tt_locked'] or 0))
    if tt_scope == 'SUB_TCH':
        if view_mode not in ('general', 'teacher'): view_mode = 'general'
        teachers = [t for t in teachers if t['id'] == my_tid]; sel_tch = str(my_tid)
    elif tt_scope == 'CT':
        if view_mode not in ('general', 'class', 'teacher'): view_mode = 'general'
        ct_fls = set(r['form_level'] for r in ct_r)
        ct_tids = set(r[0] for r in conn.execute("SELECT DISTINCT teacher_id FROM school_timetable WHERE school_id=? AND form_level IN (%s)" % (','.join('?'*len(ct_fls)) or "''"), (sid, *ct_fls)).fetchall()) if ct_fls else set()
        teachers = [t for t in teachers if t['id'] in ct_tids or t['id'] == my_tid]
    elif tt_scope == 'EDU' and view_mode not in ('general', 'class', 'teacher'):
        view_mode = 'general'

    base_q = "SELECT tt.*, s.name AS subject_name, t.full_name AS teacher_name FROM school_timetable tt LEFT JOIN subjects s ON tt.subject_id=s.id LEFT JOIN teachers t ON tt.teacher_id=t.id WHERE tt.school_id=?"
    grid, student_obj, student_sub_ids = {}, None, []
    if view_mode == 'general':
        for r in conn.execute(base_q, (sid,)).fetchall(): grid[(r['day_name'], r['form_level'], r['stream'], r['period_no'])] = r
    elif view_mode == 'teacher':
        if sel_tch == 'ALL':
            for r in conn.execute(base_q, (sid,)).fetchall(): grid[(r['teacher_id'], r['day_name'], r['period_no'])] = r
        elif sel_tch:
            for r in conn.execute(base_q + " AND tt.teacher_id=?", (sid, sel_tch)).fetchall(): grid[(int(sel_tch), r['day_name'], r['period_no'])] = r
    elif view_mode == 'student' and sel_stu:
        student_obj = conn.execute("SELECT * FROM students WHERE id=?", (sel_stu,)).fetchone()
        if student_obj:
            student_sub_ids = [x['subject_id'] for x in conn.execute("SELECT subject_id FROM student_subjects WHERE student_id=?", (sel_stu,)).fetchall()]
            for r in conn.execute(base_q + " AND tt.form_level=? AND tt.stream=?", (sid, student_obj['form_level'], student_obj['stream'])).fetchall(): grid[(r['day_name'], r['period_no'])] = r
    else:
        if sel_cls == 'ALL':
            for r in conn.execute(base_q, (sid,)).fetchall(): grid[(r['form_level'], r['stream'], r['day_name'], r['period_no'])] = r
        else:
            for r in conn.execute(base_q + " AND tt.form_level=? AND tt.stream=?", (sid, sel_cls, sel_str)).fetchall(): grid[(sel_cls, sel_str, r['day_name'], r['period_no'])] = r

    periods = conn.execute("SELECT * FROM timetable_periods WHERE school_id=? ORDER BY period_no ASC", (sid,)).fetchall()
    sub_allocs = {(r['form_level'], r['subject_id']): r for r in conn.execute("SELECT * FROM timetable_allocations WHERE school_id=? AND item_type='SUBJECT'", (sid,)).fetchall()}
    activities = conn.execute("SELECT * FROM timetable_allocations WHERE school_id=? AND item_type='ACTIVITY' ORDER BY id ASC", (sid,)).fetchall()
    
    # Vuta masomo ya kidato husika na vipindi/wiki moja kwa moja kutoka Rejea ya Mitaala (Tab 2)
    cur_rows = conn.execute("SELECT * FROM curriculum_standards WHERE school_id=?", (sid,)).fetchall()
    cur_by_form = {}
    for cr in cur_rows:
        cur_by_form.setdefault(cr['form_level'], {})[int(cr['subject_id'])] = dict(cr)

    tie_periods_new = {'043': 5, '022': 5, '021': 4, '060': 3, '065': 2, '031': 3, '032': 3, '033': 3, '013': 2, '012': 3, '037': 4}
    tie_periods_old = {'041': 6, '043': 6, '022': 5, '021': 3, '031': 4, '032': 4, '033': 4, '013': 3, '012': 3, '011': 2, '037': 3}
    old_only_codes = {'041', '011'}
    new_only_codes = {'043', '060', '065'}

    from official_syllabus_engine import get_official_ppw_map
    bank_ppw = get_official_ppw_map()
    try:
        for r in conn.execute("SELECT UPPER(TRIM(sub_code)) AS cd, UPPER(TRIM(form_level)) AS fl, MAX(periods_per_week) AS p FROM custom_syllabi_bank GROUP BY cd, fl").fetchall(): bank_ppw[(r['cd'], r['fl'])] = int(r['p'] or 4)
        for r in conn.execute("SELECT UPPER(TRIM(sub_code)) AS cd, UPPER(TRIM(form_level)) AS fl, ppw_f12 AS p FROM syllabi_period_overrides").fetchall(): bank_ppw[(r['cd'], r['fl'])] = int(r['p'] or 4)
    except Exception: pass
    subjects_by_form = {}
    auto_periods_map = {}
    for fl_name in ['Form One', 'Form Two', 'Form Three', 'Form Four']:
        f_cur = cur_by_form.get(fl_name, {})
        fl_subs = []
        for s in subjects:
            s_id = int(s['id'])
            code_s = str(s['code']).strip()
            if fl_name in ('Form One','Form Two','Form Three') and (code_s in old_only_codes or 'CIVICS' in str(s['name']).upper()): continue
            if f_cur:
                if s_id not in f_cur:
                    continue
            else:
                if fl_name == 'Form Four' and code_s in new_only_codes:
                    continue
                if fl_name in ('Form One', 'Form Two', 'Form Three') and code_s in old_only_codes:
                    continue
            fl_subs.append(dict(s))
            saved_al = sub_allocs.get((fl_name, s_id))
            if saved_al:
                auto_periods_map[f"{fl_name}|{s_id}"] = int(saved_al['periods_per_week'])
            elif s_id in f_cur:
                auto_periods_map[f"{fl_name}|{s_id}"] = int(f_cur[s_id]['periods_per_week'])
            else:
                pmap = tie_periods_old if fl_name == 'Form Four' else tie_periods_new
                auto_periods_map[f"{fl_name}|{s_id}"] = (pmap.get(code_s, 3) if fl_name == 'Form Four' else bank_ppw.get((code_s.upper(), fl_name.upper()), pmap.get(code_s, 3)))
        subjects_by_form[fl_name] = fl_subs if fl_subs else [dict(s) for s in subjects]

    conn.close()
    days = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY']
    return render_template('timetable.html', school=school, streams=streams, subjects=subjects,
                           subjects_by_form=subjects_by_form, auto_periods_map=auto_periods_map,
                           teachers=teachers, students=students, grid=grid, days=days, periods=periods,
                           view_mode=view_mode, sel_cls=sel_cls, sel_str=sel_str, sel_tch=sel_tch,
                           sel_stu=sel_stu, student_obj=student_obj, student_sub_ids=student_sub_ids,
                           sub_allocs=sub_allocs, activities=activities, format_teacher_tt=format_teacher_tt, tt_scope=tt_scope, can_edit_tt=can_edit_tt, msg=msg)

# ==============================================================================
# MWENDELEZO WA SECTION YA 8: EXAMS (SEHEMU YA 1 - GRADE, TEMPLATE & PRINT SHEET)
# ==============================================================================
def calc_necta_grade(score):
    if score is None or score == '':
        return ('-', 0)
    s = float(score)
# ==============================================================================
# MWENDELEZO WA SECTION YA 8: EXAMS (SEHEMU YA 1 - GRADE, TEMPLATE & PRINT SHEET)
# ==============================================================================
def calc_necta_grade(score):
    if score is None or score == '':
        return ('-', 0)
    s = float(score)
    if s >= 75: return ('A', 1)
    elif s >= 65: return ('B', 2)
    elif s >= 45: return ('C', 3)
    elif s >= 30: return ('D', 4)
    else: return ('F', 5)

# ==============================================================================
# MWENDELEZO WA SECTION YA 9: USERS ADMIN, BACKUP & RUN SERVER (MWISHO WA APP.PY)
# ==============================================================================
@app.route('/users_admin', methods=['GET', 'POST'])
def users_admin():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if session.get('username','').lower() != 'admin' and not any(r in ('ADMIN', 'HEAD', 'SUPER_ADMIN', 'SUPERADMIN') for r in u_roles):
        return redirect(url_for('dashboard'))

    sid = session['school_id']
    conn = get_db()
    ensure_rbac_tables(conn, sid)
    msg = request.args.get('msg', '')

    if request.method == 'POST':
        act = request.form.get('action')
        if act == 'create_user':
            fname = request.form['full_name'].strip().upper()
            uname = request.form['username'].strip().lower()
            pwd = request.form['password'].strip()
            tid = int(request.form.get('teacher_id') or 0)
            sel_roles = request.form.getlist('roles') or ['SUBJECT_TEACHER']
            role_str = ",".join(sel_roles)
            a_ward = request.form.get('assigned_ward', '').strip().upper()
            a_counc = request.form.get('assigned_council', '').strip().upper()
            for col_u in ('assigned_ward', 'assigned_council'):
                try: conn.execute(f"ALTER TABLE users ADD COLUMN {col_u} TEXT DEFAULT ''")
                except Exception: pass
            try:
                conn.execute("INSERT INTO users (school_id, full_name, username, password, role, teacher_id, assigned_ward, assigned_council) VALUES (?,?,?,?,?,?,?,?)",
                             (sid, fname, uname, pwd, role_str, tid, a_ward, a_counc))
                conn.commit()
                msg = f"Akaunti ya '{fname}' ({role_str}) imeundwa kikamilifu!"
            except Exception:
                msg = f"Hitilafu: Username '{uname}' tayari inatumika!"

        elif act == 'update_user_roles':
            uid_ed = request.form['edit_user_id']
            sel_roles = request.form.getlist('edit_roles') or ['SUBJECT_TEACHER']
            tid_ed = int(request.form.get('edit_teacher_id') or 0)
            new_pwd = request.form.get('edit_password', '').strip()
            if new_pwd:
                conn.execute("UPDATE users SET role=?, teacher_id=?, password=? WHERE id=? AND school_id=?",
                             (",".join(sel_roles), tid_ed, new_pwd, uid_ed, sid))
            else:
                conn.execute("UPDATE users SET role=?, teacher_id=? WHERE id=? AND school_id=?",
                             (",".join(sel_roles), tid_ed, uid_ed, sid))
            conn.commit()
            msg = "Vyeo (Roles) na taarifa za mtumiaji vimesasishwa!"

        elif act == 'delete_user':
            uid_del = int(request.form.get('del_user_id') or 0)
            if uid_del and uid_del != int(session.get('user_id') or 0):
                conn.execute("DELETE FROM users WHERE id=? AND school_id=?", (uid_del, int(sid)))
                conn.commit()
                msg = "🗑️ Akaunti ya mtumiaji imefutwa kabisa!"

        elif act == 'save_custom_role':
            rn = request.form.get('custom_role_name','').strip().upper().replace(' ','_')
            pms = request.form.getlist('criteria')
            if rn:
                conn.execute("DELETE FROM role_permissions WHERE school_id=? AND role_name=?", (sid, rn))
                for pk in (pms or ['BASIC_ACCESS']):
                    conn.execute("DELETE FROM role_permissions WHERE school_id=? AND role_name=? AND perm_key=?", (sid, rn, pk)); conn.execute("INSERT INTO role_permissions (school_id, role_name, perm_key, is_allowed) VALUES (?,?,?,1)", (sid, rn, pk))
                conn.commit()
                msg = f"✅ Cheo kipya ({rn}) na vigezo vyake vimehifadhiwa!"
        elif act == 'delete_custom_role':
            rn = request.form.get('role_name','').strip()
            if rn:
                conn.execute("DELETE FROM role_permissions WHERE school_id=? AND role_name=?", (sid, rn))
                conn.commit()
                msg = f"🗑️ Cheo ({rn}) kimefutwa."
        conn.close()
        return redirect(url_for('users_admin', msg=msg))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    users_list = conn.execute('''SELECT u.*, t.full_name AS linked_teacher FROM users u
                                 LEFT JOIN teachers t ON u.teacher_id = t.id
                                 WHERE u.school_id=? ORDER BY u.id ASC''', (sid,)).fetchall()
    teachers_list = conn.execute("SELECT id, full_name FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()
    cr_rows = conn.execute("SELECT role_name, perm_key FROM role_permissions WHERE school_id=? ORDER BY id ASC", (sid,)).fetchall()
    custom_roles_map = {}
    for cr in cr_rows:
        custom_roles_map.setdefault(cr['role_name'], []).append(cr['perm_key'])
    conn.close()
    return render_template('users_admin.html', school=school, users_list=users_list, teachers_list=teachers_list, custom_roles_map=custom_roles_map, msg=msg)

@app.route('/admin/backup_db')
def backup_db():
    if session.get('role') not in ('ADMIN', 'HEAD', 'ACADEMIC'):
        return redirect(url_for('dashboard'))
    import tempfile
    db_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kibungo_school.db')
    if os.path.exists(db_file):
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        tmp.close()
        src_conn = sqlite3.connect(db_file)
        dst_conn = sqlite3.connect(tmp.name)
        src_conn.backup(dst_conn)
        dst_conn.close()
        src_conn.close()
        stamp = datetime.now().strftime('%Y%m%d_%H%M')
        return send_file(tmp.name, as_attachment=True, download_name=f"kibungo_sis_backup_{stamp}.db")
    return redirect(url_for('users_admin', msg="Faili la database halikupatikana!"))

@app.route('/admin/restore_db', methods=['POST'])
def restore_db():
    if session.get('role') != 'ADMIN':
        return redirect(url_for('dashboard'))
    f = request.files.get('backup_file')
    if f and f.filename.endswith('.db'):
        import shutil
        db_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kibungo_school.db')
        if os.path.exists(db_file):
            shutil.copy2(db_file, db_file + ".bak")
        f.save(db_file)
        return redirect(url_for('users_admin', msg="Database imerejeshwa kikamilifu kutoka kwenye Backup!"))

@app.route('/migrate_sqlite_to_postgres', methods=['POST'])
def migrate_sqlite_to_postgres():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = int(session.get('school_id') or 1)
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('ADMIN', 'HEAD', 'SUPER_ADMIN') for r in u_roles):
        return redirect(url_for('dashboard'))

    f = request.files.get('db_file')
    if not f or not f.filename.endswith('.db'):
        return redirect(url_for('users_admin', msg="⚠️ Chagua faili la kibungo_school.db kwanza!"))

    import tempfile
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    f.save(tmp.name)
    tmp.close()

    src_conn = sqlite3.connect(tmp.name)
    src_conn.row_factory = sqlite3.Row
    dst_conn = get_db()
    is_pg = hasattr(dst_conn, '_conn')
    report_logs = []

    try:
        if is_pg:
            from psycopg2.extras import execute_values
            pg_cur = dst_conn._conn.cursor()
            pg_cur.execute("SET statement_timeout = 25000")

            for t_del in ['exam_marks', 'exam_candidates', 'student_subjects', 'teacher_subjects', 'class_teachers', 'students', 'teachers', 'subjects', 'school_locations', 'school_settings', 'school_exams', 'leadership_notes']:
                try:
                    pg_cur.execute(f"DELETE FROM {t_del}")
                except Exception:
                    dst_conn._conn.rollback()
            dst_conn._conn.commit()

            tables_to_copy = ['users',
                'subjects', 'school_locations', 'school_settings',
                'teachers', 'students', 'class_teachers', 'teacher_subjects', 'student_subjects',
                'school_exams', 'exam_subjects', 'exam_candidates', 'exam_marks',
                'grade_remarks', 'report_remarks', 'character_assessments',
                'timetable_periods', 'timetable_allocations', 'school_timetable',
                'leadership_notes', 'academic_vault'
            ]
            int_cols = {'id', 'school_id', 'teacher_id', 'student_id', 'subject_id', 'exam_id', 'sn', 'admission_year', 'umri', 'points', 'period_no', 'periods_per_week', 'is_locked', 'is_absent', 'must_change_password'}
            float_cols = {'distance_km', 'latitude', 'longitude', 'score'}
            for tbl in tables_to_copy:
                try:
                    rows = src_conn.execute(f"SELECT * FROM {tbl}").fetchall()
                    if not rows:
                        continue
                    pg_cur.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name='{tbl}'")
                    valid_cols = {r[0] for r in pg_cur.fetchall()}
                    cols = [c for c in rows[0].keys() if c in valid_cols]
                    if not cols:
                        continue
                    vals_list = []
                    for r in rows:
                        row_t = []
                        for c in cols:
                            v = r[c]
                            if c == 'school_id':
                                v = sid
                            elif c in int_cols:
                                try:
                                    v = int(float(v)) if v not in (None, '') else None
                                except Exception:
                                    v = None
                            elif c in float_cols:
                                try:
                                    v = float(v) if v not in (None, '') else 0.0
                                except Exception:
                                    v = 0.0
                            row_t.append(v)
                        vals_list.append(tuple(row_t))
                    execute_values(pg_cur, f"INSERT INTO {tbl} ({','.join(cols)}) VALUES %s ON CONFLICT DO NOTHING", vals_list, page_size=500)
                    if 'id' in cols:
                        pg_cur.execute(f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), COALESCE((SELECT MAX(id) FROM {tbl}), 1), true)")
                    dst_conn._conn.commit()
                    if tbl in ('students', 'teachers', 'subjects'):
                        report_logs.append(f"{tbl}: {len(rows)}")
                except Exception as ex_t:
                    dst_conn._conn.rollback()
                    report_logs.append(f"{tbl} ERR: {str(ex_t)[:45]}")
        else:
            for tbl in ['subjects', 'teachers', 'students', 'class_teachers', 'teacher_subjects', 'student_subjects']:
                rows = src_conn.execute(f"SELECT * FROM {tbl}").fetchall()
                if rows:
                    dst_conn.execute(f"DELETE FROM {tbl}")
                    cols = list(rows[0].keys())
                    dst_conn.executemany(f"INSERT INTO {tbl} ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", [tuple(r[c] for c in cols) for r in rows])
            dst_conn.commit()
            report_logs.append("SQLite Imekamilika")
    finally:
        dst_conn.close()
        src_conn.close()
        try:
            os.remove(tmp.name)
        except Exception:
            pass

    summary = " | ".join(report_logs) if report_logs else "Hakuna rekodi"
    return redirect(url_for('users_admin', msg=f"✅ Matokeo ya Uhamishaji (School ID={sid}): {summary}"))


@app.route('/admission_book/download_excel')
def dl_adm_xls():
    import openpyxl, io
    conn=get_db(); sid=session['school_id']; yr=request.args.get('year','ALL'); fl=request.args.get('form','ALL')
    sql="SELECT * FROM students WHERE school_id=?"; prm=[sid]
    if yr!='ALL': sql+=" AND CAST(COALESCE(admission_year,0) AS TEXT)=?"; prm.append(str(yr))
    if fl!='ALL': sql+=" AND TRIM(LOWER(form_level))=TRIM(LOWER(?))"; prm.append(str(fl))
    rows=conn.execute(sql+" ORDER BY reg_no",prm).fetchall(); conn.close()
    wb=openpyxl.Workbook(); ws=wb.active; ws.append(['ADM NO','FULL NAME','GENDER','FORM','STREAM','YEAR','DOB','PARENT','PHONE','VILLAGE','SUB-VILLAGE','PRIMARY','PSLE','STATUS'])
    for r in rows: ks=r.keys(); pcol=next((c for c in ('psle_index','psle_no','prem_no') if c in ks),''); ws.append([r[c] if c in ks else '' for c in ('reg_no','full_name','gender','form_level','stream','admission_year','dob','parent_name','parent_phone','village','sub_village','primary_school',pcol,'status')])
    b=io.BytesIO(); wb.save(b); b.seek(0)
    return send_file(b,as_attachment=True,download_name=f"Admission_Book_{yr}_{fl}.xlsx")

@app.route('/admission_book/download_template')
def dl_adm_tpl():
    import openpyxl, io
    wb=openpyxl.Workbook(); ws=wb.active
    ws.append(['ADM NO','FULL NAME','GENDER','FORM LEVEL','STREAM','ADMISSION YEAR','DOB','PARENT NAME','PARENT PHONE','VILLAGE','SUB-VILLAGE','PRIMARY SCHOOL','PSLE INDEX','STATUS'])
    b=io.BytesIO(); wb.save(b); b.seek(0)
    return send_file(b,as_attachment=True,download_name='Admission_Book_Template.xlsx')

@app.errorhandler(500)
def internal_error_debug(err):
    import traceback
    return f"<pre style='background:#fef2f2;color:#991b1b;padding:20px;font-size:13px;'><b>KOSA LA SEVA (500):</b>\n{traceback.format_exc()}</pre>", 500

from blueprints.necta_bp import register_routes as reg_necta
from blueprints.teachers_activity_bp import register_routes as reg_tact
from blueprints.ikama_syllabi_bp import register_routes as reg_ikama
reg_necta(app); reg_tact(app); reg_ikama(app)
from blueprints.attendance_bp import attendance_bp
app.register_blueprint(attendance_bp)
from blueprints.vault_bp import vault_bp
app.register_blueprint(vault_bp)
from blueprints.exam_studio_bp import exam_studio_bp
app.register_blueprint(exam_studio_bp)

from blueprints.offline_sync_bp import register_routes as reg_offline
reg_offline(app)

from blueprints.exams_reports_bp import register_routes as reg_exams
reg_exams(app)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)

