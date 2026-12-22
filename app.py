# ==============================================================================
# RAMANI KUU YA MFUMO WA SHULE (APP.PY - TABLE OF CONTENTS / INDEX) mpya
# ==============================================================================
# SEHEMU YA 1: Maktaba, Session Timeout, Database Optimization & Gzip
#   - check_session_timeout(), optimize_database(), init_advanced_exam_tables(), compress_response()
# SEHEMU YA 2: Kanzidata (SQLite / PostgreSQL Wrapper), RBAC & GPS
#   - PgRow, PgCursorWrapper, PgConnWrapper, get_db(), get_user_scope(), ensure_rbac_tables(), init_db(), calculate_gps_distance()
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

app = Flask(__name__)
app.permanent_session_lifetime = timedelta(minutes=15)
app.secret_key = 'kibungo_juu_secret_key_2026'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'kibungo_school.db')

@app.before_request
def check_session_timeout():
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
def compress_gzip_response(response):
    import gzip
    if response.status_code < 200 or response.status_code >= 300 or 'Content-Encoding' in response.headers:
        return response
    ae = request.headers.get('Accept-Encoding', '')
    ct = response.headers.get('Content-Type', '')
    if 'gzip' not in ae.lower() or not any(x in ct for x in ('text/html', 'application/json')):
        return response
    raw = response.get_data()
    if len(raw) < 1024:
        return response
    comp = gzip.compress(raw, compresslevel=5)
    response.set_data(comp)
    response.headers['Content-Encoding'] = 'gzip'
    response.headers['Content-Length'] = str(len(comp))
    return response

def init_advanced_exam_tables():
    try:
        conn = sqlite3.connect(DB_PATH, timeout=30)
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

@app.after_request
def compress_response(response):
    if getattr(response, 'direct_passthrough', False):
        return response
    if _req.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'public, max-age=86400'
        return response
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0, private'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    if response.content_type and 'text/html' in response.content_type and 200 <= response.status_code < 300:
        html = response.get_data(as_text=True)
        if 'pwa_init.js' not in html:
            tag = chr(60)+'script src="/static/pwa_init.js" defer'+chr(62)+chr(60)+'/script'+chr(62)
            html = html + tag
            response.set_data(html)
    if (response.status_code < 200 or response.status_code >= 300 or 'Content-Encoding' in response.headers or 'gzip' not in _req.headers.get('Accept-Encoding', '').lower()):
        return response
    if response.mimetype not in ('text/html', 'text/css', 'application/javascript', 'application/json'):
        return response
    data = response.get_data()
    if len(data) < 500:
        return response
    gzip_data = gzip.compress(data, compresslevel=5)
    response.set_data(gzip_data)
    response.headers['Content-Encoding'] = 'gzip'
    response.headers['Content-Length'] = len(gzip_data)
    return response
    if response.mimetype not in ('text/html', 'text/css', 'application/javascript', 'application/json'):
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
        s = re.sub(r'INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT', 'SERIAL PRIMARY KEY', s, flags=re.IGNORECASE)
        s = re.sub(r'INSERT\s+OR\s+IGNORE\s+INTO', 'INSERT INTO', s, flags=re.IGNORECASE)
        if 'INSERT INTO' in s.upper() and 'OR IGNORE' in sql.upper() and 'ON CONFLICT' not in s.upper():
            s = s.rstrip(';') + ' ON CONFLICT DO NOTHING'
        s = re.sub(r'ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+(?!IF\s+NOT\s+EXISTS)', r'ALTER TABLE \1 ADD COLUMN IF NOT EXISTS ', s, flags=re.IGNORECASE)
        s = re.sub(r"DATE\(\s*'now'\s*\)", "CURRENT_DATE", s, flags=re.IGNORECASE)
        s = re.sub(r"DATETIME\(\s*'now'\s*\)", "CURRENT_TIMESTAMP", s, flags=re.IGNORECASE)  
        s = s.replace('?', '%s')
        if s.upper().startswith('INSERT INTO') and 'RETURNING' not in s.upper() and 'ON CONFLICT' not in s.upper():
            s = s.rstrip(';') + ' RETURNING id'
        return s
    def execute(self, sql, params=()):
        import psycopg2.extras
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        q = self._translate_sql(sql)
        if q is None: return PgCursorWrapper(cur)
        try: cur.execute(q, tuple(params) if params else ())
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
        for params in seq_of_params: self.execute(sql, params)
    def commit(self): self._conn.commit()
    def close(self):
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

def get_db():
    global _PG_POOL
    db_url = os.environ.get('DATABASE_URL', '').strip()
    if db_url:
        import psycopg2
        from psycopg2 import pool
        if db_url.startswith('postgres://'):
            db_url = db_url.replace('postgres://', 'postgresql://', 1)
        if _PG_POOL is None:
            _PG_POOL = pool.ThreadedConnectionPool(1, 20, db_url, connect_timeout=10)
        try:
            raw_conn = _PG_POOL.getconn()
            if raw_conn.closed:
                _PG_POOL.putconn(raw_conn, close=True)
                raw_conn = _PG_POOL.getconn()
            w = PgConnWrapper(raw_conn)
            w._pool = _PG_POOL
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


def get_user_scope(conn, sid):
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
    return {'roles': roles, 'is_full': is_full, 'is_acad': is_acad, 'teacher_id': tid, 'class_duties': class_duties, 'sub_duties': sub_duties}

def ensure_rbac_tables(conn, sid):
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
@app.route('/sw.js')
def pwa_sw():
    from flask import send_from_directory
    return send_from_directory('static', 'sw.js', mimetype='application/javascript')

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
        elif conn.execute("""
            SELECT name FROM schools
            WHERE UPPER(TRIM(COALESCE(reg_number,''))) IN (?,?)
               OR (TRIM(COALESCE(necta_reg_no,''))!='' AND UPPER(TRIM(necta_reg_no)) IN (?,?))
        """, (reg_no, necta_no, reg_no, necta_no)).fetchone():
            dup_s = conn.execute("""
                SELECT name FROM schools
                WHERE UPPER(TRIM(COALESCE(reg_number,''))) IN (?,?)
                   OR (TRIM(COALESCE(necta_reg_no,''))!='' AND UPPER(TRIM(necta_reg_no)) IN (?,?))
            """, (reg_no, necta_no, reg_no, necta_no)).fetchone()
            err = f"⚠️ Shule ya {dup_s['name']} (Reg: {reg_no} / NECTA: {necta_no}) TAYARI IMESAJILIWA kwenye mfumo!"
        elif conn.execute("SELECT id FROM users WHERE LOWER(username)=LOWER(?)", (head_user,)).fetchone():
            err = f"⚠️ Jina la mtumiaji (Username) '{head_user}' tayari linatumika! Chagua jingine."
        else:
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
                    return render_template('login.html', err=f"🔒 Akaunti ya {sch_chk['name']} imefungwa kwa muda. Wasiliana na Msimamizi Mkuu (0783 58 55 57).", msg='')
                session.clear()
                session['user_id'] = u['id']
                session['school_id'] = u['school_id']
                session['username'] = u['username']
                session['full_name'] = u['full_name']
                session['role'] = u['role']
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
    return render_template('login.html', err=err, msg=msg)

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

@app.context_processor
def inject_leadership_notes():
    if 'user_id' not in session or not session.get('school_id'):
        return dict(global_notes=[], latest_note_id=0, allowed_targets=[], can_send_notes=False)
    conn = None
    try:
        conn = get_db()
        from messaging_engine import load_user_inbox, get_allowed_targets
        sid, uid = session['school_id'], int(session['user_id'])
        rl, fn = session.get('role', ''), session.get('full_name') or session.get('username') or ''
        vis, rk = load_user_inbox(conn, sid, uid, rl, fn)
        tgts = get_allowed_targets(conn, sid, uid, rl, fn)
        return dict(global_notes=vis, latest_note_id=(vis[0]['id'] if vis else 0), allowed_targets=tgts, can_send_notes=(rk > 0))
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
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    conn.close()
    return render_template('students.html', school=school, students=students_list,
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
                    p_row['sub_village'], dist_v, yr, rem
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

@app.route('/necta_results', methods=['GET', 'POST'])
def necta_results():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()

    for ddl in [
        """CREATE TABLE IF NOT EXISTS necta_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, centre_no TEXT,
            exam_year TEXT, cno TEXT, full_name TEXT)""",
        """CREATE TABLE IF NOT EXISTS necta_results_archive (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, centre_no TEXT,
            exam_type TEXT, exam_year TEXT, fetched_title TEXT, cno TEXT, sex TEXT,
            aggt TEXT, div_val TEXT, subjects TEXT)"""
    ]:
        try:
            conn.execute(ddl)
            conn.commit()
        except Exception:
            try:
                conn._conn.rollback()
            except Exception:
                pass

    if request.args.get('download_template') == '1':
        sample_cno = (request.args.get('centre_no') or (school['necta_reg_no'] if school else '') or 'S3218').strip().upper()
        headers = ['CNO (Namba ya Mtihani)', 'CANDIDATE NAME (Jina Kamili)']
        sample_rows = [[f'{sample_cno}/0001', 'JINA LA MTAHINIWA WA KWANZA'], [f'{sample_cno}/0002', 'JINA LA MTAHINIWA WA PILI']]
        excel_io = build_styled_excel(headers, sample_rows, sheet_name="NECTA_Names", unlock_from_col=1)
        conn.close()
        return send_file(excel_io, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name=f"NECTA_Candidates_Template_{sample_cno}.xlsx")
# ==============================================================================
# MWENDELEZO WA SECTION YA 5: NECTA RESULTS (UPLOAD NAMES & HTML)
# ==============================================================================
    query_in = (request.form.get('centre_no') or request.args.get('centre_no') or (school['necta_reg_no'] if school else '') or '').strip()
    exam_type = (request.form.get('exam_type') or request.args.get('exam_type') or 'csee').strip().lower()
    exam_year = (request.form.get('exam_year') or request.args.get('exam_year') or str(datetime.now().year - 1)).strip()
    act = request.form.get('action', 'fetch')
    load_saved = (request.args.get('load_saved') == '1')

    results_rows = []
    div_summary = {'I': 0, 'II': 0, 'III': 0, 'IV': 0, '0': 0}
    err_msg = ''
    ok_msg = ''
    fetched_title = ''
    resolved_cno = query_in.upper()

    if request.method == 'POST' and act == 'upload_necta_names':
        f_up = request.files.get('names_file')
        up_cno = (request.form.get('up_centre_no') or resolved_cno or 'S3218').strip().upper()
        up_yr = (request.form.get('up_exam_year') or exam_year).strip()
        if f_up and f_up.filename:
            try:
                import pandas as pd
                fname = f_up.filename.lower()
                df = pd.read_csv(f_up) if fname.endswith('.csv') else pd.read_excel(f_up)
                df.columns = [str(c).strip().upper() for c in df.columns]
                cno_col = next((c for c in df.columns if any(k in c for k in ('CNO', 'CAND', 'EXAM', 'NAMBA', 'INDEX'))), df.columns[0])
                name_col = next((c for c in df.columns if any(k in c for k in ('NAME', 'JINA', 'STUDENT', 'MTAHINIWA'))), df.columns[1] if len(df.columns) > 1 else df.columns[0])

                saved_c = 0
                for _, row in df.iterrows():
                    raw_c = str(row.get(cno_col, '') or '').strip().upper()
                    raw_n = str(row.get(name_col, '') or '').strip().upper()
                    if not raw_c or raw_c == 'NAN' or not raw_n or raw_n == 'NAN':
                        continue
                    if '/' not in raw_c and raw_c.isdigit():
                        raw_c = f"{up_cno}/{raw_c.zfill(4)}"
                    conn.execute("DELETE FROM necta_candidates WHERE school_id=? AND exam_year=? AND cno=?", (sid, up_yr, raw_c))
                    conn.execute("INSERT INTO necta_candidates (school_id, centre_no, exam_year, cno, full_name) VALUES (?,?,?,?,?)", (sid, up_cno, up_yr, raw_c, raw_n))
                    saved_c += 1
                conn.commit()
                ok_msg = f"✅ Majina {saved_c} ya kituo {up_cno} ({up_yr}) yamehifadhiwa milele kwenye database!"
                resolved_cno, exam_year, load_saved = up_cno, up_yr, True
            except Exception as e:
                err_msg = f"⚠️ Hitilafu wakati wa kusoma faili la majina: {str(e)}"

    def build_name_map(target_cno, target_yr):
        nm = {}
        for st in conn.execute("SELECT reg_no, full_name FROM students WHERE school_id=?", (sid,)).fetchall():
            r_clean = str(st['reg_no'] or '').upper().strip()
            if r_clean:
                nm[r_clean] = st['full_name']
        for cd in conn.execute("SELECT cno, full_name FROM necta_candidates WHERE school_id=? AND exam_year=?", (sid, target_yr)).fetchall():
            c_clean = str(cd['cno'] or '').upper().strip()
            if c_clean:
                nm[c_clean] = cd['full_name']
                if '/' in c_clean:
                    nm[f"{target_cno}/{c_clean.split('/')[-1]}"] = cd['full_name']
        return nm

    if request.method == 'POST' and act == 'upload_necta_html':
        f_htm = request.files.get('necta_html_file')
        up_cno = (request.form.get('htm_centre_no') or resolved_cno or 'S3218').strip().upper()
        up_tp = (request.form.get('htm_exam_type') or exam_type).strip().lower()
        up_yr = (request.form.get('htm_exam_year') or exam_year).strip()
        if f_htm and f_htm.filename:
            try:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(f_htm.read().decode('utf-8', errors='ignore'), 'html.parser')
                h_tag = soup.find(['h1', 'h2', 'h3', 'font'])
                fetched_title = h_tag.get_text(" ", strip=True) if h_tag else f"{up_cno} - {up_tp.upper()} {up_yr}"
                name_map = build_name_map(up_cno, up_yr)
                parsed = []
                for tr in soup.find_all('tr'):
                    cols = [td.get_text(" ", strip=True) for td in tr.find_all(['td', 'th'])]
                    if len(cols) >= 5 and '/' in cols[0]:
                        cno, sex, aggt, div_v, sub_str = cols[0].upper().strip(), cols[1].upper().strip(), cols[2].strip(), cols[3].upper().strip(), cols[-1].strip()
                        matched_name = cols[4].strip() if len(cols) >= 6 else ''
                        if not matched_name or matched_name.upper() in ('F', 'M', 'S', 'P'):
                            matched_name = name_map.get(cno) or '-'
                        parsed.append((cno, matched_name, sex, aggt, div_v, sub_str))
                if parsed:
                    conn.execute("DELETE FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=?", (sid, up_cno, up_tp, up_yr))
                    for cno, m_name, sex, aggt, div_v, sub_str in parsed:
                        conn.execute("INSERT INTO necta_results_archive (school_id, centre_no, exam_type, exam_year, fetched_title, cno, sex, aggt, div_val, subjects) VALUES (?,?,?,?,?,?,?,?,?,?)",
                                     (sid, up_cno, up_tp, up_yr, fetched_title, cno, sex, aggt, div_v, sub_str))
                        if div_v in div_summary:
                            div_summary[div_v] += 1
                        results_rows.append({'cno': cno, 'name': m_name, 'sex': sex, 'aggt': aggt, 'div': div_v, 'subjects': sub_str})
                    conn.commit()
                    resolved_cno, exam_type, exam_year = up_cno, up_tp, up_yr
                    ok_msg = f"✅ Matokeo {len(parsed)} kutoka faili la NECTA yamesomwa na kuhifadhiwa milele!"
                else:
                    err_msg = "⚠️ Faili hilo halikuwa na jedwali la matokeo ya NECTA."
            except Exception as e:
                err_msg = f"⚠️ Hitilafu kusoma faili la NECTA: {str(e)}"
# ==============================================================================
# MWENDELEZO WA SECTION YA 5: NECTA RESULTS (FETCH ONLINE & ARCHIVE)
# ==============================================================================
    if request.method == 'POST' and act == 'fetch' and query_in:
        import re, requests, urllib3
        from bs4 import BeautifulSoup
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        last_err = ['']
        def fetch_necta_url(target_url):
            try:
                r = requests.get(target_url, headers={'User-Agent': 'Mozilla/5.0'}, verify=False, timeout=20)
                if r.status_code == 200:
                    return r.text
                last_err[0] = f"HTTP {r.status_code}"
                return ''
            except Exception as ex:
                last_err[0] = str(ex)[:65]
                return ''

        clean_q = query_in.strip().lower().replace('.', '')
        if not re.match(r'^[sp]\d{4}$', clean_q):
            first_ch = clean_q[0] if clean_q and clean_q[0].isalpha() else 'a'
            idx_urls = [
                f"https://necta.go.tz{exam_year}/{exam_type}/index.htm",
                f"https://necta.go.tz{exam_year}/{exam_type}/index_{first_ch}.htm"
            ]
            found_code = ''
            q_nospace = query_in.upper().replace(' ', '')
            for iu in idx_urls:
                idx_html = fetch_necta_url(iu)
                if idx_html:
                    s_idx = BeautifulSoup(idx_html, 'html.parser')
                    for a_tag in s_idx.find_all('a', href=True):
                        txt_all = a_tag.get_text(" ", strip=True).upper()
                        if query_in.upper() in txt_all or q_nospace in txt_all.replace(' ', ''):
                            m_c = re.search(r'([SP]\d{4})', txt_all) or re.search(r'([sp]\d{4})', a_tag['href'])
                            if m_c:
                                found_code = m_c.group(1).lower()
                                break
                    if found_code:
                        break
            if found_code:
                clean_q, resolved_cno = found_code, found_code.upper()
            else:
                err_msg = f"⚠️ Shule '{query_in.upper()}' haikupatikana kwenye orodha ya NECTA ({exam_type.upper()} {exam_year}) [{last_err[0]}]."

        if not err_msg:
            name_map = build_name_map(resolved_cno, exam_year)
            up_q = clean_q.upper()
            urls_to_try = [
                f"https://necta.go.tz{exam_year}/{exam_type}/results/{clean_q}.htm",
                f"https://necta.go.tz{exam_year}/{exam_type}/{clean_q}.htm",
                f"https://necta.go.tz{exam_year}/{exam_type}/results/{up_q}.htm"
            ]
            html_text = ''
            for u in urls_to_try:
                txt = fetch_necta_url(u)
                if txt and '<table' in txt.lower():
                    html_text = txt
                    break

            if not html_text:
                load_saved = True
                err_msg = f"⚠️ Haikuweza kuunganisha NECTA ({last_err[0]}); inakagua kumbukumbu za database za {resolved_cno} ({exam_year})..."
            else:
                soup = BeautifulSoup(html_text, 'html.parser')
                h_tag = soup.find(['h1', 'h2', 'h3', 'font'])
                fetched_title = h_tag.get_text(" ", strip=True) if h_tag else f"{resolved_cno} - {exam_type.upper()} {exam_year}"
                parsed = []
                for tr in soup.find_all('tr'):
                    cols = [td.get_text(" ", strip=True) for td in tr.find_all(['td', 'th'])]
                    if len(cols) >= 4 and '/' in cols[0]:
                        cno, sex = cols[0].upper().strip(), cols[1].upper().strip()
                        if len(cols) == 4:
                            aggt, div_v, sub_str = '-', cols[2].upper().strip(), cols[3].strip()
                            matched_name = name_map.get(cno) or '-'
                        else:
                            aggt, div_v, sub_str = cols[2].strip(), cols[3].upper().strip(), cols[-1].strip()
                            matched_name = cols[4].strip() if len(cols) >= 6 else ''
                            if not matched_name or matched_name.upper() in ('F', 'M', 'S', 'P'):
                                matched_name = name_map.get(cno) or '-'
                        parsed.append((cno, matched_name, sex, aggt, div_v, sub_str))

                if parsed:
                    conn.execute("DELETE FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=?", (sid, resolved_cno, exam_type, exam_year))
                    for cno, m_name, sex, aggt, div_v, sub_str in parsed:
                        conn.execute("INSERT INTO necta_results_archive (school_id, centre_no, exam_type, exam_year, fetched_title, cno, sex, aggt, div_val, subjects) VALUES (?,?,?,?,?,?,?,?,?,?)",
                                     (sid, resolved_cno, exam_type, exam_year, fetched_title, cno, sex, aggt, div_v, sub_str))
                        if div_v in div_summary:
                            div_summary[div_v] += 1
                        results_rows.append({'cno': cno, 'name': m_name, 'sex': sex, 'aggt': aggt, 'div': div_v, 'subjects': sub_str})
                    conn.commit()
                    ok_msg = f"✅ Matokeo ya {resolved_cno} ({exam_type.upper()} {exam_year}) yamevutwa na kuhifadhiwa kwenye database milele!"
                else:
                    err_msg = "⚠️ Ukurasa wa NECTA umefunguka lakini muundo wa jedwali haukuwa na safu za watahiniwa."

    if load_saved and resolved_cno:
        arch = conn.execute("SELECT * FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=? ORDER BY id ASC",
                            (sid, resolved_cno, exam_type, exam_year)).fetchall()
        if arch:
            err_msg = ''
            fetched_title = arch[0]['fetched_title'] or f"{resolved_cno} - {exam_type.upper()} {exam_year} (Saved Archive)"
            name_map = build_name_map(resolved_cno, exam_year)
            for a in arch:
                dv = (a['div_val'] or '').upper()
                if dv in div_summary:
                    div_summary[dv] += 1
                results_rows.append({'cno': a['cno'], 'name': name_map.get(a['cno']) or '-', 'sex': a['sex'], 'aggt': a['aggt'], 'div': dv, 'subjects': a['subjects']})

    saved_archives = conn.execute("SELECT centre_no, exam_type, exam_year, COUNT(*) AS cnt FROM necta_results_archive WHERE school_id=? GROUP BY centre_no, exam_type, exam_year ORDER BY exam_year DESC, centre_no ASC", (sid,)).fetchall()
    conn.close()
    return render_template('necta_results.html', school=school, centre_no=resolved_cno, exam_type=exam_type, exam_year=exam_year,
                           results_rows=results_rows, div_summary=div_summary, fetched_title=fetched_title,
                           err_msg=err_msg, ok_msg=ok_msg, saved_archives=saved_archives)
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
    leadership_notes = conn.execute("SELECT * FROM leadership_notes WHERE school_id=? ORDER BY id DESC LIMIT 15", (sid,)).fetchall()
   
    conn.close()
    return render_template('dashboard.html', leadership_notes=leadership_notes,school=school, stats=stats,
                           total_students=tot_s, total_teachers=tot_t,
                           male_teachers=male_t, female_teachers=female_t)
# ==============================================================================
# SECTION YA 6: PANGA SHULE (SCHOOL SETUP) & ORODHA YA WANAFUNZI (STUDENTS)
# DEF ZILIZOMO HUMU:
#   - ensure_student_columns(), resolve_distance(), ensure_school_extra_cols()
#   - school_setup(), students(), sajili_shule_redirect(), download_students_excel()
# ==============================================================================
def ensure_student_columns(conn):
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
    conn.close()
    return render_template('teachers.html', school=school, teachers=t_list, current_filter=st_filter, msg=msg)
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
            all_p = conn.execute("SELECT period_no, slot_type FROM timetable_periods WHERE school_id=? ORDER BY period_no", (sid,)).fetchall()
            teaching_p = [r['period_no'] for r in all_p if r['slot_type'] != 'BREAK']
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

                early_quota = int(round(target_cnt * 0.8)) if is_morn_prio else (int(round(target_cnt * 0.5)) if is_sci_eng else 0)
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
            conn.commit()
            msg = "Ratiba imepangwa! Vigezo vyote vimezingatiwa."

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

    tie_periods_new = {'043': 6, '041': 6, '022': 5, '021': 4, '060': 3, '065': 3, '031': 4, '032': 4, '033': 4, '013': 3, '012': 3, '011': 3, '037': 3}
    tie_periods_old = {'041': 6, '043': 6, '022': 5, '021': 3, '031': 4, '032': 4, '033': 4, '013': 3, '012': 3, '011': 2, '037': 3}
    old_only_codes = {'041'}
    new_only_codes = {'043', '060', '065'}

    bank_ppw = {}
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

@app.route('/exams/download_template')
def download_marks_template():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    ex_id = request.args.get('exam_id')
    sub_id = request.args.get('subject_id', '')
    strm = request.args.get('stream', 'ALL')
    dl_type = request.args.get('dl_type', 'single')

    ex_obj = conn.execute("SELECT * FROM school_exams WHERE id=? AND school_id=?", (ex_id, sid)).fetchone()
    if not ex_obj:
        conn.close()
        return redirect(url_for('exams', tab='tab3', msg="Chagua mtihani kwanza!"))

    q = "SELECT id, reg_no, full_name, stream FROM students WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN')"
    params = [sid, ex_obj['form_level']]
    if strm != 'ALL':
        q += " AND stream=?"
        params.append(strm)
    q += " ORDER BY stream, full_name"
    stus = conn.execute(q, params).fetchall()

    import pandas as pd
    rows = []
    if dl_type == 'multi':
        subs = conn.execute('''SELECT s.id, s.code, s.name FROM exam_subjects es
                               JOIN subjects s ON es.subject_id=s.id WHERE es.exam_id=? ORDER BY s.id''', (ex_id,)).fetchall()
        if not subs:
            subs = conn.execute("SELECT id, code, name FROM subjects WHERE school_id=? ORDER BY id", (sid,)).fetchall()
        for st in stus:
            r_dict = {'REG_NO': st['reg_no'], 'FULL_NAME': st['full_name'], 'STREAM': st['stream']}
            for s in subs:
                col_n = (s['code'] or s['name']).upper()
                mk = conn.execute("SELECT score, grade FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?",
                                  (sid, ex_id, st['id'], s['id'])).fetchone()
                r_dict[col_n] = 'X' if (mk and (mk['score'] == -1 or mk['grade'] == 'X')) else (mk['score'] if mk and mk['score'] is not None else '')
            rows.append(r_dict)
    else:

            mk = conn.execute("SELECT score, grade FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?",
                              (sid, ex_id, st['id'], sub_id)).fetchone()
            val = 'X' if (mk and (mk['score'] == -1 or mk['grade'] == 'X')) else (mk['score'] if mk and mk['score'] is not None else '')
            rows.append({'REG_NO': st['reg_no'], 'FULL_NAME': st['full_name'], 'STREAM': st['stream'], 'SCORE': val})

    conn.close()
    df = pd.DataFrame(rows)
    headers = list(df.columns)
    rows_list = df.fillna('').values.tolist()
    excel_io = build_styled_excel(headers, rows_list, sheet_name='Marks', unlock_from_col=4)
    fname = f"Marks_{ex_obj['form_level'].replace(' ','')}_{ex_obj['exam_name'].replace(' ','_')}.xlsx"
    return send_file(excel_io, as_attachment=True, download_name=fname, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/exams/print_sheet')
def print_exam_sheet():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    ex_id = request.args.get('exam_id')
    sub_id = request.args.get('subject_id', '')
    sheet_type = request.args.get('sheet_type', 'isal')
    out_fmt = request.args.get('fmt', 'html')

    ex_obj = conn.execute("SELECT * FROM school_exams WHERE id=? AND school_id=?", (ex_id, sid)).fetchone()
    if not ex_obj:
        conn.close()
        return redirect(url_for('exams', tab='tab4', msg="Chagua mtihani kwanza!"))

    sub_obj = conn.execute("SELECT * FROM subjects WHERE id=?", (sub_id,)).fetchone() if sub_id else None
    sub_name = sub_obj['name'] if sub_obj else 'ALL SUBJECTS'

    cands = conn.execute('''SELECT ec.sn, ec.candidate_no, st.id AS student_id, st.full_name, st.gender, st.stream
                            FROM exam_candidates ec JOIN students st ON ec.student_id = st.id
                            WHERE ec.exam_id=? AND ec.school_id=? ORDER BY ec.sn ASC''', (ex_id, sid)).fetchall()

    if sheet_type == 'collective':
        all_term_exams = conn.execute('''SELECT id, exam_name FROM school_exams
                                         WHERE school_id=? AND form_level=? AND term=? AND exam_year=?
                                         ORDER BY id ASC''',
                                      (sid, ex_obj['form_level'], ex_obj['term'], ex_obj['exam_year'])).fetchall()
        rows = []
        for c in cands:
            r_d = {'SN': c['sn'], 'CAND. NO': c['candidate_no'], 'CANDIDATE NAME': c['full_name'], 'SEX': c['gender']}
            for te in all_term_exams:
                mk = conn.execute('''SELECT score, grade FROM exam_marks
                                     WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?''',
                                  (sid, te['id'], c['student_id'], sub_id)).fetchone()
                val = 'X' if (mk and (mk['score'] == -1 or mk['grade'] == 'X')) else (int(mk['score']) if mk and mk['score'] is not None else '')
                r_d[te['exam_name'].upper()] = val
            rows.append(r_d)

        if out_fmt == 'excel':
            import pandas as pd
            df = pd.DataFrame(rows)
            excel_io = build_styled_excel(list(df.columns), df.fillna('').values.tolist(), sheet_name='Marks', unlock_from_col=4)
            conn.close()
            fname = f"Marks_{ex_obj['form_level'].replace(' ','')}_{ex_obj['exam_name'].replace(' ','_')}.xlsx"
            return send_file(excel_io, as_attachment=True, download_name=fname, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

        conn.close()
        return render_template('print_exam_sheet.html', school=school, ex=ex_obj, sub_name=sub_name,
                               sheet_type='collective', cols=[te['exam_name'].upper() for te in all_term_exams], rows=rows)

    else:
        rows = []
        for c in cands:
            mk = conn.execute('''SELECT score, grade FROM exam_marks
                                 WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?''',
                              (sid, ex_id, c['student_id'], sub_id)).fetchone()
            val = 'X' if (mk and (mk['score'] == -1 or mk['grade'] == 'X')) else (int(mk['score']) if mk and mk['score'] is not None else '')
            rows.append({'SN': c['sn'], 'CAND. NO': c['candidate_no'], 'CANDIDATE NAME': c['full_name'],
                         'SEX': c['gender'], 'SCORE': val, 'SIGNATURE': ''})

        if out_fmt == 'excel':
            import pandas as pd
            df = pd.DataFrame(rows)
            excel_io = build_styled_excel(list(df.columns), df.fillna('').values.tolist(), sheet_name='ISAL')
            conn.close()
            return send_file(excel_io, as_attachment=True, download_name=f"ISAL_{sub_name}_{ex_obj['form_level']}.xlsx",
                             mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

        conn.close()
        return render_template('print_exam_sheet.html', school=school, ex=ex_obj, sub_name=sub_name,
                               sheet_type='isal', cols=[], rows=rows)
# ==============================================================================
# MWENDELEZO WA SECTION YA 8: EXAMS (SEHEMU YA 2A - CREATE, LOCK & CANDIDATES)
# ==============================================================================
@app.route('/exams', methods=['GET', 'POST'])
def exams():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    uid = session['user_id']
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    u_name = session.get('full_name') or session.get('username') or 'MWALIMU'
    conn = get_db()
    init_advanced_exam_tables()

    for ddl_ex in [
        '''CREATE TABLE IF NOT EXISTS school_exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
            exam_name TEXT, exam_category TEXT DEFAULT 'LOCAL', form_level TEXT,
            term TEXT, exam_year INTEGER, is_locked INTEGER DEFAULT 0, status TEXT DEFAULT 'ACTIVE')''',
        '''CREATE TABLE IF NOT EXISTS exam_subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT, exam_id INTEGER, subject_id INTEGER,
            UNIQUE(exam_id, subject_id))''',
        '''CREATE TABLE IF NOT EXISTS exam_marks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, exam_id INTEGER,
            student_id INTEGER, subject_id INTEGER, score REAL, grade TEXT, points INTEGER,
            entered_by TEXT DEFAULT '', entered_at TEXT DEFAULT '',
            UNIQUE(exam_id, student_id, subject_id))''',
        '''CREATE TABLE IF NOT EXISTS exam_subject_locks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
            exam_id INTEGER, subject_id INTEGER, stream TEXT DEFAULT 'ALL',
            locked_by TEXT, locked_at TEXT,
            UNIQUE(school_id, exam_id, subject_id, stream))''',
        '''CREATE TABLE IF NOT EXISTS academic_vault (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
            category TEXT, title TEXT, form_level TEXT, subject_name TEXT,
            exam_year TEXT, file_path TEXT, uploaded_by TEXT, uploaded_at TEXT)'''
    ]:
        conn.execute(ddl_ex)
    
    try:
        conn.execute("ALTER TABLE school_exams ADD COLUMN status TEXT DEFAULT 'ACTIVE'")
    except Exception:
        pass
    for alt_sql in (
        "ALTER TABLE exam_marks ADD COLUMN entered_by TEXT DEFAULT ''",
        "ALTER TABLE exam_marks ADD COLUMN entered_at TEXT DEFAULT ''"
    ):
        try:
            conn.execute(alt_sql)
        except Exception:
            pass

    conn.commit()

    is_head_only = any(r in ('HEAD', 'PRINCIPAL') for r in u_roles)
    is_admin_or_head = any(r in ('ADMIN', 'HEAD', 'SUPER_ADMIN', 'PRINCIPAL') for r in u_roles)
    is_academic = ('ACADEMIC' in u_roles)
    is_leadership = is_head_only
    scope = get_user_scope(conn, sid)

    active_tab = request.args.get('tab', 'launcher')
    sub_step = request.args.get('step', 'A')
    msg = request.args.get('msg', '')

    sel_year = request.args.get('year', str(datetime.now().year))
    sel_form = request.args.get('form', 'Form Four')
    sel_term = request.args.get('term', 'Term I')
    sel_exam_id = int(request.args.get('exam_id') or 0)
    sel_sub_id = int(request.args.get('subject_id') or 0)
    sel_stream = request.args.get('stream', 'ALL')
    if request.method == 'POST':
        act = request.form.get('action', '')
        active_tab = request.form.get('current_tab', active_tab)
        sub_step = request.form.get('current_step', sub_step)

        if act == 'create_exam':
            if not is_head_only:
                conn.close()
                return redirect(url_for('exams', tab='tab1', msg="🔒 ZUIO: Mitihani inaundwa na Mkuu wa Shule pekee!"))
            ex_name = request.form.get('exam_name', '').strip().upper()
            ex_year = request.form.get('exam_year', str(datetime.now().year)).strip()
            forms = request.form.getlist('form_levels')
            terms = request.form.getlist('terms')
            sub_ids = request.form.getlist('subject_ids')
            if ex_name and forms and terms:
                for fl in forms:
                    for tm in terms:
                        cur = conn.execute("INSERT INTO school_exams (school_id, exam_name, exam_year, term, form_level, status) VALUES (?,?,?,?,?,'ACTIVE')",
                                           (sid, ex_name, ex_year, tm, fl))
                        new_ex_id = cur.lastrowid
                        for sb in sub_ids:
                            conn.execute("INSERT OR IGNORE INTO exam_subjects (exam_id, subject_id) VALUES (?,?)", (new_ex_id, sb))
                conn.commit()
                msg = f"✅ Mtihani '{ex_name}' umesajiliwa kikamilifu!"
                sub_step = 'B'
            else:
                msg = "⚠️ Jaza jina la mtihani, chagua angalau kidato kimoja na muhula mmoja!"

        elif act in ('toggle_exam_lock', 'delete_exam'):
            if not is_leadership:
                conn.close()
                return redirect(url_for('exams', tab='tab1', step='B', msg="🔒 Zuio la mamlaka!"))
            ex_id_t = int(request.form.get('target_exam_id') or 0)
            if act == 'toggle_exam_lock':
                cur_st = conn.execute("SELECT status FROM school_exams WHERE id=? AND school_id=?", (ex_id_t, sid)).fetchone()
                nxt_st = 'LOCKED' if (cur_st and cur_st['status'] == 'ACTIVE') else 'ACTIVE'
                conn.execute("UPDATE school_exams SET status=? WHERE id=? AND school_id=?", (nxt_st, ex_id_t, sid))
                msg = f"✅ Hali ya mtihani imebadilishwa kuwa {nxt_st}!"
            elif act == 'delete_exam':
                conn.execute("DELETE FROM exam_marks WHERE exam_id=? AND school_id=?", (ex_id_t, sid))
                conn.execute("DELETE FROM exam_candidates WHERE exam_id=?", (ex_id_t,))
                conn.execute("DELETE FROM school_exams WHERE id=? AND school_id=?", (ex_id_t, sid))
                msg = "🗑️ Mtihani umeondolewa."
            conn.commit()
            sub_step = 'B'

        elif act == 'generate_candidates':
            if not is_leadership:
                conn.close()
                return redirect(url_for('exams', tab='tab2', step='B', msg="🔒 Mkuu wa Shule na Mtaaluma pekee ndio wanaosajili watahiniwa!"))
            
            ex_id_c = int(request.form.get('exam_id') or 0)
            prefix = request.form.get('index_prefix', 'S').strip().upper() or 'S'
            start_n = int(request.form.get('start_num') or 1)
            order_by = request.form.get('sort_order', 'GIRLS_FIRST')
            ex_row = conn.execute("SELECT * FROM school_exams WHERE id=? AND school_id=?", (ex_id_c, sid)).fetchone()
            if ex_row:
                q_s = "SELECT id, full_name, gender, reg_no FROM students WHERE school_id=? AND form_level=? AND UPPER(TRIM(COALESCE(status,'ACTIVE')))='ACTIVE'"
                if order_by == 'GIRLS_FIRST':
                    q_s += " ORDER BY CASE WHEN UPPER(gender) IN ('F','KE','FEMALE') THEN 0 ELSE 1 END, full_name ASC"
                elif order_by == 'BOYS_FIRST':
                    q_s += " ORDER BY CASE WHEN UPPER(gender) IN ('M','ME','MALE') THEN 0 ELSE 1 END, full_name ASC"
                elif order_by == 'ADM_NO':
                    q_s += " ORDER BY reg_no ASC"
                else:
                    q_s += " ORDER BY full_name ASC"
                stus_c = conn.execute(q_s, (sid, ex_row['form_level'])).fetchall()
                conn.execute("DELETE FROM exam_candidates WHERE exam_id=?", (ex_id_c,))
                for idx, st in enumerate(stus_c, start=1):
                    c_no = f"{prefix}{str(start_n + idx - 1).zfill(4)}"
                    conn.execute("INSERT INTO exam_candidates (exam_id, student_id, candidate_no, sn) VALUES (?,?,?,?)",
                                 (ex_id_c, st['id'], c_no, idx))
                conn.commit()
                sel_exam_id = ex_id_c
                sel_form = ex_row['form_level']
                sel_year = str(ex_row['exam_year'])
                sel_term = ex_row['term']
                sub_step = 'B'
                msg = f"✅ Watahiniwa {len(stus_c)} wamepangiwa namba kuanzia {prefix}{str(start_n).zfill(4)}!"
        elif act == 'save_marks':
            ex_id_m = int(request.form.get('exam_id') or 0)
            sub_id_m = int(request.form.get('subject_id') or 0)
            strm_m = request.form.get('stream', 'ALL')
            is_sub_tch = bool(conn.execute("SELECT 1 FROM teacher_subjects WHERE school_id=? AND teacher_id=? AND subject_id=?", (sid, uid, sub_id_m)).fetchone())
            if is_admin_or_head or (not is_academic and not is_sub_tch):
                conn.close()
                return redirect(url_for('exams', tab='tab2', step='B', year=sel_year, form=sel_form, term=sel_term, exam_id=ex_id_m, subject_id=sub_id_m, stream=strm_m, msg="🔒 READ-ONLY / ZUIO: Mkuu wa Shule, Admin na Mwalimu wa Darasa hawajazi alama. Mtaaluma na Mwalimu wa Somo husika pekee ndio wanaojaza alama!"))
            ex_chk = conn.execute("SELECT status FROM school_exams WHERE id=? AND school_id=?", (ex_id_m, sid)).fetchone()
            lock_chk = conn.execute("SELECT id FROM exam_subject_locks WHERE school_id=? AND exam_id=? AND subject_id=? AND stream IN (?, 'ALL')", (sid, ex_id_m, sub_id_m, strm_m)).fetchone()
            if (ex_chk and ex_chk['status'] == 'LOCKED') or lock_chk:
                msg = "🔒 ZUIO: Alama za somo hili zimefungwa! Omba idhini ya Mkuu wa Shule kuzifungua."
            else:
                ts_now = datetime.now().strftime('%Y-%m-%d %H:%M')
                saved_c = 0
                for key_f, val_f in request.form.items():
                    if key_f.startswith('mark_'):
                        st_id_m = int(key_f.split('_', 1)[1])
                        raw_v = val_f.strip().upper()
                        conn.execute("DELETE FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?", (sid, ex_id_m, st_id_m, sub_id_m))
                        if raw_v == 'X':
                            conn.execute("INSERT INTO exam_marks (school_id, exam_id, student_id, subject_id, score, grade, points, entered_by, entered_at) VALUES (?,?,?,?, -1, 'X', 5, ?, ?)",
                                         (sid, ex_id_m, st_id_m, sub_id_m, u_name, ts_now))
                            saved_c += 1
                        elif raw_v != '':
                            try:
                                sc_num = min(100.0, max(0.0, float(raw_v)))
                                grd, pts = calc_necta_grade(sc_num)
                                conn.execute("INSERT INTO exam_marks (school_id, exam_id, student_id, subject_id, score, grade, points, entered_by, entered_at) VALUES (?,?,?,?,?,?,?,?,?)",
                                             (sid, ex_id_m, st_id_m, sub_id_m, sc_num, grd, pts, u_name, ts_now))
                                saved_c += 1
                            except Exception:
                                pass
                conn.commit()
                msg = f"✅ Alama za watahiniwa {saved_c} zimehifadhiwa kikamilifu!"
            sel_exam_id, sel_sub_id, sel_stream, sub_step = ex_id_m, sub_id_m, strm_m, 'B'

        elif act == 'lock_subject_marks':
            ex_id_l = int(request.form.get('exam_id') or 0)
            sub_id_l = int(request.form.get('subject_id') or 0)
            strm_l = request.form.get('stream', 'ALL')
            conn.execute("INSERT OR REPLACE INTO exam_subject_locks (school_id, exam_id, subject_id, stream, locked_by, locked_at) VALUES (?,?,?,?,?,?)",
                         (sid, ex_id_l, sub_id_l, strm_l, u_name, datetime.now().strftime('%Y-%m-%d %H:%M')))
            conn.commit()
            sel_exam_id, sel_sub_id, sel_stream, sub_step = ex_id_l, sub_id_l, strm_l, 'B'
            msg = "🔒 Alama za somo hili zimefungwa rasmi (FINAL LOCK)! Huwezi kuhariri bila idhini ya Mkuu wa Shule."

        elif act == 'unlock_subject_marks':
            if is_admin_or_head:
                ex_id_u = int(request.form.get('exam_id') or 0)
                sub_id_u = int(request.form.get('subject_id') or 0)
                conn.execute("DELETE FROM exam_subject_locks WHERE school_id=? AND exam_id=? AND subject_id=?", (sid, ex_id_u, sub_id_u))
                conn.commit()
                sel_exam_id, sel_sub_id, sub_step = ex_id_u, sub_id_u, 'B'
                msg = "🔓 Alama zimefunguliwa na Mkuu wa Shule. Mwalimu sasa anaweza kurekebisha."

        elif act == 'upload_vault_doc':
            from werkzeug.utils import secure_filename
            f_doc = request.files.get('vault_file')
            if f_doc and f_doc.filename:
                v_dir = os.path.join(BASE_DIR, 'static', 'uploads', 'academic_vault')
                os.makedirs(v_dir, exist_ok=True)
                fn_safe = f"vault_{sid}_{int(datetime.now().timestamp())}_{secure_filename(f_doc.filename)}"
                f_doc.save(os.path.join(v_dir, fn_safe))
                conn.execute("INSERT INTO academic_vault (school_id, category, title, form_level, subject_name, exam_year, file_path, uploaded_by, uploaded_at) VALUES (?,?,?,?,?,?,?,?,DATE('now'))",
                             (sid, request.form.get('category', 'MTIHANI'), request.form.get('title', '').strip().upper(),
                              request.form.get('form_level', 'Form One'), request.form.get('subject_name', '').strip().upper(),
                              request.form.get('exam_year', str(datetime.now().year)), f"/static/uploads/academic_vault/{fn_safe}", u_name))
                conn.commit()
                msg = "✅ Nyaraka imehifadhiwa kwenye Kapu la Taaluma kikamilifu!"

        elif act == 'delete_vault_doc':
            conn.execute("DELETE FROM academic_vault WHERE id=? AND school_id=?", (request.form.get('doc_id'), sid))
            conn.commit()
            msg = "🗑️ Nyaraka imeondolewa."
        conn.close()
        return redirect(url_for('exams', tab=active_tab, step=sub_step, year=sel_year,
                                form=sel_form, term=sel_term, exam_id=sel_exam_id,
                                subject_id=sel_sub_id, stream=sel_stream, msg=msg))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    all_subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY code ASC", (sid,)).fetchall()
    streams_list = [r['value'] for r in conn.execute("SELECT value FROM school_settings WHERE school_id=? AND setting_type='STREAM' ORDER BY value ASC", (sid,)).fetchall()]
    all_exams = conn.execute("SELECT * FROM school_exams WHERE school_id=? ORDER BY CASE WHEN status='ACTIVE' THEN 0 ELSE 1 END, exam_year DESC, id DESC", (sid,)).fetchall()

    matching_exams = [
        e for e in all_exams
        if str(e['exam_year']) == str(sel_year)
        and e['form_level'] == sel_form
        and e['term'] == sel_term
        and str(e['status']).upper() == 'ACTIVE'
    ]
    if not any(e['id'] == sel_exam_id for e in matching_exams):
        sel_exam_id = matching_exams[0]['id'] if matching_exams else 0
    active_exam = next((e for e in all_exams if e['id'] == sel_exam_id), None)

    allowed_sub_ids = {
        r['subject_id'] for r in scope['sub_duties']
        if r['form_level'] == sel_form and (sel_stream == 'ALL' or r['stream'] == sel_stream)
    }

    # Masomo ya kidato husika pekee (yaliyosajiliwa kwenye mtihani au yanayosomwa kidato hicho)
    form_sub_rows = conn.execute("""
        SELECT DISTINCT s.* FROM subjects s
        WHERE s.school_id=? AND (
            s.id IN (SELECT subject_id FROM exam_subjects WHERE exam_id=?)
            OR s.id IN (SELECT subject_id FROM teacher_subjects WHERE school_id=? AND form_level=?)
            OR s.id IN (SELECT ss.subject_id FROM student_subjects ss JOIN students st ON ss.student_id=st.id WHERE st.school_id=? AND st.form_level=?)
        ) ORDER BY s.code ASC
    """, (sid, sel_exam_id, sid, sel_form, sid, sel_form)).fetchall()
    exam_subjects = form_sub_rows if form_sub_rows else all_subjects

    if not any(s['id'] == sel_sub_id for s in exam_subjects) and exam_subjects:
        if not is_leadership and allowed_sub_ids:
            my_subs = [s for s in exam_subjects if s['id'] in allowed_sub_ids]
            sel_sub_id = my_subs[0]['id'] if my_subs else exam_subjects[0]['id']
        else:
            sel_sub_id = exam_subjects[0]['id']

    can_edit_marks = (not is_leadership) and (sel_sub_id in allowed_sub_ids)
    is_subject_locked = False
    if active_exam and sel_sub_id:
        lk = conn.execute("SELECT id FROM exam_subject_locks WHERE school_id=? AND exam_id=? AND subject_id=? AND stream IN (?, 'ALL')",
                          (sid, active_exam['id'], sel_sub_id, sel_stream)).fetchone()
        is_subject_locked = bool(lk) or (active_exam['status'] == 'LOCKED')
        if is_subject_locked:
            can_edit_marks = False
 
    candidates_rows = []
    if active_exam:
        q_c = """SELECT ec.sn, ec.candidate_no, st.id AS student_id, st.reg_no, st.full_name, st.gender, st.stream, st.status
                 FROM exam_candidates ec JOIN students st ON ec.student_id=st.id
                 WHERE ec.exam_id=?"""
        p_c = [active_exam['id']]
        if sel_stream != 'ALL':
            q_c += " AND st.stream=?"
            p_c.append(sel_stream)
        q_c += " ORDER BY ec.sn ASC"
        raw_cands = conn.execute(q_c, tuple(p_c)).fetchall()

        marks_map = {}
        if sel_sub_id:
            for m in conn.execute("SELECT student_id, score, grade, entered_by, entered_at FROM exam_marks WHERE school_id=? AND exam_id=? AND subject_id=?",
                                  (sid, active_exam['id'], sel_sub_id)).fetchall():
                marks_map[m['student_id']] = dict(m)

        for rc in raw_cands:
            mk = marks_map.get(rc['student_id'], {})
            sc_disp = 'X' if mk.get('score') == -1 else (int(mk['score']) if mk.get('score') is not None and float(mk['score']).is_integer() else mk.get('score', ''))
            candidates_rows.append({
                'sn': rc['sn'], 'candidate_no': rc['candidate_no'], 'student_id': rc['student_id'],
                'reg_no': rc['reg_no'], 'full_name': rc['full_name'], 'gender': rc['gender'],
                'stream': rc['stream'], 'status': rc['status'],
                'score': sc_disp, 'grade': mk.get('grade', '-'),
                'entered_by': mk.get('entered_by', '-'), 'entered_at': mk.get('entered_at', '-')
            })

    subject_progress = []
    if active_exam:
        tot_cands = conn.execute("SELECT COUNT(*) AS c FROM exam_candidates WHERE exam_id=?", (active_exam['id'],)).fetchone()['c']
        for sb in exam_subjects:
            cnt_m = conn.execute("SELECT COUNT(*) AS c FROM exam_marks WHERE school_id=? AND exam_id=? AND subject_id=?", (sid, active_exam['id'], sb['id'])).fetchone()['c']
            t_info = conn.execute("""SELECT COALESCE(t.full_name, u.full_name) AS tname, COALESCE(t.phone, '') AS tphone
                                     FROM teacher_subjects ts LEFT JOIN teachers t ON ts.teacher_id=t.id LEFT JOIN users u ON ts.teacher_id=u.id
                                     WHERE ts.school_id=? AND ts.subject_id=? AND ts.form_level=? LIMIT 1""",
                                  (sid, sb['id'], sel_form)).fetchone()
            lk_s = conn.execute("SELECT id FROM exam_subject_locks WHERE school_id=? AND exam_id=? AND subject_id=?", (sid, active_exam['id'], sb['id'])).fetchone()
            subject_progress.append({
                'id': sb['id'], 'code': sb['code'], 'name': sb['name'],
                'entered': cnt_m, 'total': tot_cands, 'is_locked': bool(lk_s),
                'teacher_name': t_info['tname'] if t_info else 'Hajapangiwa',
                'teacher_phone': t_info['tphone'] if t_info else ''
            })

    vault_docs = conn.execute("SELECT * FROM academic_vault WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall()
    conn.close()
    return render_template('exams.html', school=school, active_tab=active_tab, sub_step=sub_step,
                           sel_year=sel_year, sel_form=sel_form, sel_term=sel_term,
                           sel_exam_id=sel_exam_id, sel_sub_id=sel_sub_id, sel_stream=sel_stream,
                           all_exams=all_exams, matching_exams=matching_exams, active_exam=active_exam,
                           all_subjects=all_subjects, exam_subjects=exam_subjects, streams_list=streams_list,
                           candidates_rows=candidates_rows, subject_progress=subject_progress,
                           vault_docs=vault_docs, is_leadership=is_leadership, is_admin_or_head=is_admin_or_head,
                           can_edit_marks=can_edit_marks, is_subject_locked=is_subject_locked, msg=msg)
@app.route('/exams/download_bulk_excel', methods=['POST'])
def download_bulk_marks_excel():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()
    mode = request.form.get('excel_mode', 'MULTI_SUBJECTS')
    ex_id = int(request.form.get('exam_id') or 0)
    sub_id = int(request.form.get('subject_id') or 0)
    sel_sub_ids = [int(x) for x in request.form.getlist('bulk_subject_ids') if str(x).isdigit()]
    sel_exam_ids = [int(x) for x in request.form.getlist('bulk_exam_ids') if str(x).isdigit()]
    sel_stream = request.form.get('stream', 'ALL')

    base_ex = conn.execute("SELECT * FROM school_exams WHERE id=? AND school_id=?", (ex_id, sid)).fetchone()
    if not base_ex:
        conn.close()
        return redirect(url_for('exams', tab='tab3', step='A', msg="⚠️ Chagua mtihani kwanza!"))

    q_c = """SELECT ec.sn, ec.candidate_no, st.id AS student_id, st.full_name, st.gender, st.stream
             FROM exam_candidates ec JOIN students st ON ec.student_id=st.id WHERE ec.exam_id=?"""
    p_c = [ex_id]
    if sel_stream != 'ALL':
        q_c += " AND st.stream=?"
        p_c.append(sel_stream)
    q_c += " ORDER BY ec.sn ASC"
    cands = conn.execute(q_c, tuple(p_c)).fetchall()

    headers = ["SN", "CAND_NO", "JINA LA MTAHINIWA", "JINSI", "MKONDO"]
    col_keys = []
    if mode == 'MULTI_EXAMS' and sel_exam_ids and sub_id:
        sub_r = conn.execute("SELECT code, name FROM subjects WHERE id=?", (sub_id,)).fetchone()
        for eid in sel_exam_ids:
            er = conn.execute("SELECT id, exam_name FROM school_exams WHERE id=? AND school_id=?", (eid, sid)).fetchone()
            if er:
                headers.append(f"EX:{er['id']}|SUB:{sub_id}|{er['exam_name']}")
                col_keys.append((er['id'], sub_id))
        fname_dl = f"BULK_{sub_r['name'] if sub_r else 'SOMO'}_MITIHANI.xlsx"
    else:
        target_sids = sel_sub_ids if sel_sub_ids else ([sub_id] if sub_id else [])
        for s_id in target_sids:
            sr = conn.execute("SELECT id, code, name FROM subjects WHERE id=? AND school_id=?", (s_id, sid)).fetchone()
            if sr:
                headers.append(f"EX:{ex_id}|SUB:{sr['id']}|{sr['code']}-{sr['name']}")
                col_keys.append((ex_id, sr['id']))
        fname_dl = f"BULK_{base_ex['exam_name']}_{base_ex['form_level']}.xlsx".replace(" ", "_")

    rows_out = []
    for c in cands:
        row_v = [c['sn'], c['candidate_no'], c['full_name'], c['gender'], c['stream']]
        for (e_k, s_k) in col_keys:
            mk = conn.execute("SELECT score FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?",
                              (sid, e_k, c['student_id'], s_k)).fetchone()
            val_s = '' if not mk or mk['score'] is None else ('X' if mk['score'] == -1 else (int(mk['score']) if float(mk['score']).is_integer() else mk['score']))
            row_v.append(val_s)
        rows_out.append(row_v)

    conn.close()
    bio = build_styled_excel(headers, rows_out, sheet_name="ALAMA", unlock_from_col=6)
    return send_file(bio, as_attachment=True, download_name=fname_dl, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/exams/upload_bulk_excel', methods=['POST'])
def upload_bulk_marks_excel():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    u_name = session.get('full_name') or session.get('username') or 'MWALIMU'
    f_xl = request.files.get('marks_excel_file')
    if not f_xl or not f_xl.filename:
        return redirect(url_for('exams', tab='tab3', step='A', msg="⚠️ Chagua faili la Excel kwanza!"))

    conn = get_db()
    df = pd.read_excel(f_xl, dtype=str).fillna('')
    cand_map = {}
    for ec in conn.execute("SELECT ec.exam_id, ec.candidate_no, ec.student_id FROM exam_candidates ec JOIN school_exams se ON ec.exam_id=se.id WHERE se.school_id=?", (sid,)).fetchall():
        cand_map[(int(ec['exam_id']), str(ec['candidate_no']).strip().upper())] = int(ec['student_id'])

    ts_now = datetime.now().strftime('%Y-%m-%d %H:%M')
    saved_total = 0
    for col_name in df.columns:
        c_str = str(col_name).strip()
        if c_str.startswith('EX:') and '|SUB:' in c_str:
            parts = c_str.split('|')
            ex_id = int(parts[0].replace('EX:', ''))
            sub_id = int(parts[1].replace('SUB:', ''))
            lk = conn.execute("SELECT id FROM exam_subject_locks WHERE school_id=? AND exam_id=? AND subject_id=?", (sid, ex_id, sub_id)).fetchone()
            ex_st = conn.execute("SELECT status FROM school_exams WHERE id=? AND school_id=?", (ex_id, sid)).fetchone()
            if lk or (ex_st and ex_st['status'] == 'LOCKED'):
                continue
            for _, row in df.iterrows():
                c_no = str(row.get('CAND_NO', '')).strip().upper()
                raw_v = str(row.get(col_name, '')).strip().upper()
                st_id = cand_map.get((ex_id, c_no))
                if not st_id or raw_v == '':
                    continue
                conn.execute("DELETE FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?", (sid, ex_id, st_id, sub_id))
                if raw_v == 'X':
                    conn.execute("INSERT INTO exam_marks (school_id, exam_id, student_id, subject_id, score, grade, points, entered_by, entered_at) VALUES (?,?,?,?, -1, 'X', 5, ?, ?)",
                                 (sid, ex_id, st_id, sub_id, u_name, ts_now))
                    saved_total += 1
                else:
                    try:
                        sc = min(100.0, max(0.0, float(raw_v)))
                        grd, pts = calc_necta_grade(sc)
                        conn.execute("INSERT INTO exam_marks (school_id, exam_id, student_id, subject_id, score, grade, points, entered_by, entered_at) VALUES (?,?,?,?,?,?,?,?,?)",
                                     (sid, ex_id, st_id, sub_id, sc, grd, pts, u_name, ts_now))
                        saved_total += 1
                    except Exception:
                        pass
    conn.commit()
    conn.close()
    return redirect(url_for('exams', tab='tab3', step='A', msg=f"✅ Alama {saved_total} zimepakiwa na kuhifadhiwa kutoka Excel kikamilifu!"))

# ==============================================================================
# SECTION YA 8B: TEACHER'S ACTIVITY (SCHEME, LESSON PLAN, JOURNAL & LOG BOOK)
# ==============================================================================
def init_teachers_activity_tables(conn):
    for ddl in [
        '''CREATE TABLE IF NOT EXISTS tie_scheme_bank (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_code TEXT, form_level TEXT, term TEXT,
            main_competence TEXT, specific_competence TEXT,
            teaching_activities TEXT, learning_activities TEXT, specific_activities TEXT,
            month_name TEXT, week_no TEXT, periods_cnt INTEGER DEFAULT 2,
            methods TEXT, resources TEXT, assessment_tools TEXT, references_txt TEXT)''',
        '''CREATE TABLE IF NOT EXISTS teacher_schemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
            teacher_id INTEGER, teacher_name TEXT, subject_id INTEGER,
            subject_code TEXT, subject_name TEXT, form_level TEXT,
            academic_year TEXT, term TEXT, status TEXT DEFAULT 'DRAFT',
            rollback_reason TEXT DEFAULT '', unlock_requested INTEGER DEFAULT 0,
            academic_name TEXT DEFAULT '', academic_sign TEXT DEFAULT '', academic_date TEXT DEFAULT '',
            head_name TEXT DEFAULT '', head_sign TEXT DEFAULT '', head_date TEXT DEFAULT '',
            created_at TEXT)''',
        '''CREATE TABLE IF NOT EXISTS teacher_scheme_rows (
            id INTEGER PRIMARY KEY AUTOINCREMENT, scheme_id INTEGER, row_order INTEGER DEFAULT 1,
            main_competence TEXT, specific_competence TEXT,
            teaching_activities TEXT, learning_activities TEXT, specific_activities TEXT,
            month_name TEXT, week_no TEXT, periods_cnt INTEGER DEFAULT 2,
            methods TEXT, resources TEXT, assessment_tools TEXT, references_txt TEXT,
            remarks TEXT DEFAULT '')''',
        '''CREATE TABLE IF NOT EXISTS teacher_lesson_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, scheme_id INTEGER,
            teacher_id INTEGER, teacher_name TEXT, subject_id INTEGER, subject_name TEXT,
            form_level TEXT, stream TEXT, lesson_date TEXT, time_slot TEXT, duration_mins INTEGER DEFAULT 80,
            reg_boys INTEGER DEFAULT 0, reg_girls INTEGER DEFAULT 0,
            pres_boys INTEGER DEFAULT 0, pres_girls INTEGER DEFAULT 0,
            main_competence TEXT, specific_competence TEXT, main_activity TEXT, specific_activity TEXT,
            resources TEXT, references_txt TEXT, stages_json TEXT DEFAULT '[]',
            student_eval TEXT DEFAULT '', teacher_eval TEXT DEFAULT '', remarks TEXT DEFAULT '',
            status TEXT DEFAULT 'DRAFT', rollback_reason TEXT DEFAULT '',
            academic_name TEXT DEFAULT '', academic_sign TEXT DEFAULT '', academic_date TEXT DEFAULT '',
            head_name TEXT DEFAULT '', head_sign TEXT DEFAULT '', head_date TEXT DEFAULT '')''',
        '''CREATE TABLE IF NOT EXISTS class_journals (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
            journal_date TEXT, day_name TEXT, form_level TEXT, stream TEXT,
            period_no INTEGER, time_range TEXT, subject_name TEXT,
            topic_taught TEXT, present_count INTEGER DEFAULT 0, absent_count INTEGER DEFAULT 0,
            teacher_id INTEGER, teacher_name TEXT, signed_at TEXT,
            monitor_status TEXT DEFAULT 'PENDING', head_remarks TEXT DEFAULT '')''',
        '''CREATE TABLE IF NOT EXISTS subject_logbooks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
            teacher_id INTEGER, teacher_name TEXT, subject_id INTEGER, subject_name TEXT,
            form_level TEXT, stream TEXT, academic_year TEXT,
            main_topic TEXT, sub_topic TEXT, date_started TEXT, date_completed TEXT,
            hod_comment TEXT DEFAULT '', academic_comment TEXT DEFAULT '', head_comment TEXT DEFAULT '',
            status TEXT DEFAULT 'ACTIVE')'''
    ]:
        conn.execute(ddl)
    for alt_ta in (
        "ALTER TABLE teacher_schemes ADD COLUMN is_saved INTEGER DEFAULT 0",
        "ALTER TABLE teacher_schemes ADD COLUMN is_certified INTEGER DEFAULT 0",
        "ALTER TABLE teacher_lesson_plans ADD COLUMN is_saved INTEGER DEFAULT 0",
        "ALTER TABLE teacher_lesson_plans ADD COLUMN is_certified INTEGER DEFAULT 0",
        "ALTER TABLE teacher_schemes ADD COLUMN is_customized INTEGER DEFAULT 0",
        "ALTER TABLE teacher_lesson_plans ADD COLUMN is_customized INTEGER DEFAULT 0",
        "ALTER TABLE class_journals ADD COLUMN is_customized INTEGER DEFAULT 1",
        "ALTER TABLE subject_logbooks ADD COLUMN is_customized INTEGER DEFAULT 0"

    ):
        try:
            conn.execute(alt_ta)
        except Exception:
            pass        
    conn.commit()

def seed_tie_scheme_bank(conn):
    if conn.execute("SELECT COUNT(*) FROM tie_scheme_bank").fetchone()[0] > 0:
        return
    samples = [
        # BIOLOGY FORM ONE (033)
        ("033", "Form One", "Term I", "Demonstrate mastery of basic biological concepts and scientific skills", "1.1 Explain the meaning, branches and importance of Biology",
         "Guide students through brainstorming and group discussion on the meaning and branches of Biology", "Brainstorm and discuss the meaning, branches and importance of Biology in daily life", "Define Biology, state its branches and explain its importance accurately",
         "January", "Week 2-3", 4, "Brainstorming, Group discussion, Gallery walk", "TIE Biology Form 1 Textbook, Charts of living things", "Oral questions, Observation checklist, Quiz", "TIE (2023). Biology for Secondary Schools Form One."),
        ("033", "Form One", "Term I", "Demonstrate mastery of basic biological concepts and scientific skills", "1.2 Use biological apparatus and observe laboratory safety rules",
         "Demonstrate proper use of laboratory tools and guide students on laboratory safety rules", "Identify laboratory apparatus, practice safe handling and state safety precautions", "Use hand lens, microscope and measuring tools safely while following lab rules",
         "February", "Week 1-3", 6, "Demonstration, Practical work, Think-Pair-Share", "Microscope, Hand lens, Beakers, Safety signs chart", "Practical rubric, Checklist, Short test", "TIE (2023). Biology for Secondary Schools Form One."),
        ("033", "Form One", "Term I", "Apply scientific procedures in solving biological problems", "2.1 Carry out scientific investigation steps accurately",
         "Guide students to formulate hypotheses, design simple experiments and record data", "Conduct simple observations, record findings and draw logical conclusions", "Execute the 7 steps of scientific method on a simple biological problem",
         "March", "Week 1-4", 8, "Guided inquiry, Experimentation, Group reporting", "Specimen, Petri dishes, Observation sheets", "Project assessment, Lab report, Oral defense", "TIE (2023). Biology for Secondary Schools Form One."),
        ("033", "Form One", "Term II", "Classify living organisms based on their distinguishing features", "3.1 Classify organisms into Kingdoms Monera, Protoctista and Fungi",
         "Provide specimens/charts and guide students to group organisms using observable features", "Observe specimens, compare features and construct simple classification keys", "Classify common local organisms accurately into their respective kingdoms",
         "July", "Week 1-4", 8, "Specimen observation, Group work, Classification game", "Preserved specimens, Mushroom, Yeast, Charts", "Practical test, Classification key exercise", "TIE (2023). Biology for Secondary Schools Form One."),
        # KISWAHILI FORM ONE (021)
        ("021", "Form One", "Term I", "Kuwasiliana kwa ufasaha kwa kutumia lugha ya Kiswahili katika miktadha mbalimbali", "1.1 Kufafanua dhana ya lugha, dhima na lafudhi za Kiswahili",
         "Kuwaongoza wanafunzi kujadili maana, sifa na dhima za lugha katika jamii", "Kujadili katika vikundi sifa na umuhimu wa lugha ya Kiswahili", "Kueleza maana ya lugha, sifa zake na dhima kuu katika mawasiliano",
         "January", "Week 2-4", 6, "Majadiliano, Chemsha bongo, Igizo dhima", "Kitabu cha Kiswahili Kidato cha 1 (TIE), Chati", "Maswali ya mdomo, Mazoezi ya kuandika", "TIE (2023). Kiswahili kwa Shule za Sekondari Kidato cha Kwanza."),
        ("021", "Form One", "Term I", "Kuonyesha umahiri katika matumizi ya sarufi na msamiati wa Kiswahili", "2.1 Kuainisha aina za maneno na ngeli za nomino",
         "Kuongoza wanafunzi kubaini nomino, vitenzi, vivumishi na kupanga ngeli za nomino", "Kuchambua sentensi, kubaini aina za maneno na kupanga ngeli kwa usahihi", "Kuainisha aina saba za maneno na kutumia upatanisho wa kisarufi ipasavyo",
         "February", "Week 1-4", 8, "Kazi vikundi, Uchambuzi wa matini, Michezo ya lugha", "Kadi za maneno, Chati ya ngeli, Kitabu cha TIE", "Jaribio la sarufi, Orodha hakiki", "TIE (2023). Kiswahili kwa Shule za Sekondari Kidato cha Kwanza."),
        # BASIC MATHEMATICS FORM ONE (041)
        ("041", "Form One", "Term I", "Apply number concepts and operations in solving daily life problems", "1.1 Perform operations on integers, fractions and decimals",
         "Guide students to solve real-life problems involving whole numbers, fractions and decimals", "Practice number operations, BODMAS and word problems individually and in pairs", "Compute operations with integers, fractions and decimals accurately",
         "January", "Week 2-4", 8, "Demonstration, Think-Pair-Share, Problem solving", "TIE Basic Mathematics Form 1, Number line chart", "Class exercises, Weekly quiz, Homework", "TIE (2023). Basic Mathematics for Secondary Schools Form One."),
        ("041", "Form One", "Term I", "Use measurement and approximation skills in daily activities", "2.1 Convert units of length, mass, time and round off numbers",
         "Demonstrate unit conversions and rounding off to decimal places and significant figures", "Measure classroom objects, convert metric units and solve approximation tasks", "Convert metric units accurately and approximate values to required precision",
         "February", "Week 1-4", 10, "Hands-on measurement, Guided practice, Group work", "Rulers, Tape measure, Weighing scale, TIE Textbook", "Practical measurement task, Written test", "TIE (2023). Basic Mathematics for Secondary Schools Form One.")
    ]
    conn.executemany("""
        INSERT INTO tie_scheme_bank (
            subject_code, form_level, term, main_competence, specific_competence,
            teaching_activities, learning_activities, specific_activities,
            month_name, week_no, periods_cnt, methods, resources, assessment_tools, references_txt
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, samples)
    conn.commit()

def generate_smart_scheme_rows(conn, sub_code, sub_name, form_level, term_filter='ALL', breaks_cfg=None):
    from tie_full_syllabus import get_full_tie_topics
    b = breaks_cfg or {}
    b_mt1 = b.get('mt1') or '25/03/2027 - 05/04/2027'
    b_tm1 = b.get('term1') or '08/06/2027 - 12/07/2027'
    b_mt2 = b.get('mt2') or '10/09/2027 - 20/09/2027'
    b_ann = b.get('annual') or '15/11/2027 - 03/12/2027'
    c_str = str(sub_code or '').strip()
    is_sw = c_str in ('021', '060')
    if form_level == 'Form Four' and c_str in ('043', '060', '065', '037'): return []
    if form_level != 'Form Four' and c_str in ('011', '041', '061', '062', '036'): return []
    raw_res = []
    if str(form_level or '').strip() != 'Form Four':
      try:
        c_rows = conn.execute("SELECT * FROM custom_syllabi_bank WHERE (UPPER(TRIM(sub_code))=? OR UPPER(TRIM(sub_name))=?) AND UPPER(TRIM(form_level))=? ORDER BY id ASC", (c_str.upper(), str(sub_name or '').strip().upper(), str(form_level or '').strip().upper())).fetchall()
        if c_rows:
            m_seq = [('Term I','January','Week 2-4'),('Term I','February','Week 1-4'),('Term I','March','Week 1-4'),('Term I','April','Week 1-4'),('Term I','May','Week 1-3'),('Term II','July','Week 1-4'),('Term II','August','Week 1-4'),('Term II','September','Week 1-4'),('Term II','October','Week 1-4')]
            for idx, r in enumerate(c_rows):
                tm, mn, wk = m_seq[min(len(m_seq)-1, int(idx * len(m_seq) / max(1, len(c_rows))))]
                if term_filter not in ('ALL', tm): continue
                raw_res.append({'term':tm, 'main_competence':r['main_comp'] or sub_name, 'specific_competence':r['spec_comp'] or r['learn_act'], 'teaching_activities':r['learn_act'], 'learning_activities':r['learn_act'], 'specific_activities':r['learn_act'], 'month_name':mn, 'week_no':wk, 'periods_cnt':int(r['periods'] or 4), 'methods':r['methods'] or 'Group discussion, Demonstration', 'resources':r['resources'] or 'TIE Textbook', 'assessment_tools':r['criteria'] or 'Observation, Quiz', 'references_txt':r['ref_book'] or f'TIE {sub_name} ({form_level})'})
      except Exception: pass
    if not raw_res: raw_res = get_full_tie_topics(c_str, sub_name, form_level, term_filter)
    if not raw_res and c_str == '037': raw_res = get_full_tie_topics('036', sub_name, form_level, term_filter)
    if not raw_res:
        ref_yr = '2010' if form_level == 'Form Four' else '2023'
        s_title = str(sub_name or 'SUBJECT').strip().title()
        months = [('January','Week 2-4',6),('February','Week 1-4',8),('March','Week 1-4',8),('April','Week 1-4',6),('May','Week 1-3',6),('July','Week 1-4',8),('August','Week 1-4',8),('September','Week 1-4',8),('October','Week 1-4',6)]
        if term_filter == 'Term I': months = months[:5]
        elif term_filter == 'Term II': months = months[5:]
        raw_res = [{'term': ('Term I' if idx <= 5 else 'Term II'), 'main_competence': f'Demonstrate mastery of {s_title} concepts (Competence {idx})', 'specific_competence': f'{idx}.1 Apply core {s_title} skills in real-life contexts ({form_level})', 'teaching_activities': f'Guide students through demonstration and practical tasks on {s_title} Topic {idx}', 'learning_activities': f'Discuss in groups and perform practical exercises on {s_title} Topic {idx}', 'specific_activities': f'Execute practical tasks under {s_title} competence {idx}.1', 'month_name': m, 'week_no': w, 'periods_cnt': pd, 'methods': 'Brainstorming, Group discussion, Demonstration, Practical work', 'resources': f'TIE {s_title} {form_level} Textbook, Charts', 'assessment_tools': 'Practical rubric, Observation checklist, Written quiz', 'references_txt': f'TIE ({ref_yr}). {s_title} for Secondary Schools {form_level}.'} for idx,(m,w,pd) in enumerate(months, 1)]
    topics = [r for r in raw_res if not r.get('is_milestone') and (r.get('specific_competence') or r.get('specific_activities'))]
    t1_rows = [r for r in topics if str(r.get('term') or '').strip() != 'Term II']
    t2_rows = [r for r in topics if str(r.get('term') or '').strip() == 'Term II']
    def split_q(rl, q2k):
        if not rl: return [], []
        q1, q2, in2 = [], [], False
        for i, r in enumerate(rl):
            mo = str(r.get('month_name') or '').lower()
            smc = (i > 0 and r.get('main_competence') == rl[i-1].get('main_competence'))
            if not in2 and any(k in mo for k in q2k): in2 = True
            (q2 if in2 else q1).append(r)
        if not q2 and len(q1) > 1:
            mid = len(q1) // 2
            if mid < len(q1): q2, q1 = q1[mid:], q1[:mid]
        return q1, q2
    def mk_b(tm, lbl, mo='', wk=''):
        return {'term': tm, 'is_milestone': 1, 'main_competence': lbl, 'specific_competence': '', 'teaching_activities': '', 'learning_activities': '', 'specific_activities': '', 'month_name': mo, 'week_no': wk, 'periods_cnt': 0, 'methods': '', 'resources': '', 'assessment_tools': '', 'references_txt': ''}
    final_rows = []
    if term_filter in ('ALL', 'Term I', '', None):
        if form_level == 'Form One':
            final_rows.append(mk_b('Term I', 'KOZI YA AWALI (BASELINE ORIENTATION COURSE: JANUARI WIKI YA 2 - FEBRUARI WIKI YA 4)' if is_sw else 'BASELINE ORIENTATION COURSE (JANUARY WEEK 2 - FEBRUARY WEEK 4)', 'Jan - Feb', 'Week 2-4'))
        t1_q1, t1_q2 = split_q(t1_rows, ('april', 'aprili', 'may', 'mei', 'june', 'juni'))
        final_rows.extend(t1_q1)
        final_rows.append(mk_b('Term I', f'MTIHANI NA LIKIZO YA NUSU MUHULA WA I ({b_mt1})' if is_sw else f'MID-TERM TEST AND MID-TERM BREAK - FIRST TERM ({b_mt1})', 'Mar - Apr', 'Mid-Term'))
        final_rows.extend(t1_q2)
        final_rows.append(mk_b('Term I', f'MITIHANI YA MUHULA NA LIKIZO YA MUHULA WA I ({b_tm1})' if is_sw else f'TERMINAL EXAMINATIONS AND FIRST TERM BREAK ({b_tm1})', 'Jun - Jul', 'Term Break'))
    if term_filter in ('ALL', 'Term II', '', None):
        t2_q1, t2_q2 = split_q(t2_rows, ('october', 'oktoba', 'november', 'novemba'))
        final_rows.extend(t2_q1)
        final_rows.append(mk_b('Term II', f'MTIHANI NA LIKIZO YA NUSU MUHULA WA II ({b_mt2})' if is_sw else f'MID-TERM TEST AND MID-TERM BREAK - SECOND TERM ({b_mt2})', 'September', 'Mid-Term'))
        final_rows.extend(t2_q2)
        final_rows.append(mk_b('Term II', f'MARUDIO, MITIHANI YA MWISHO NA LIKIZO YA MUHULA WA II ({b_ann})' if is_sw else f'REVISIONS, EXAMINATIONS AND SECOND TERM BREAK ({b_ann})', 'Nov - Dec', 'Annual Break'))
    return final_rows

_TA_DDL_READY = False

@app.route('/teachers_activity', methods=['GET', 'POST'])
def teachers_activity():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    uid = session['user_id']
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    u_name = session.get('full_name') or session.get('username') or 'MWALIMU'
    global _TA_DDL_READY
    conn = get_db()
    if not _TA_DDL_READY:
        init_teachers_activity_tables(conn)
        seed_tie_scheme_bank(conn)
        _TA_DDL_READY = True
   
    is_admin = any(r in ('ADMIN', 'SUPER_ADMIN', 'SUPERADMIN') for r in u_roles)
    is_head = any(r in ('HEAD', 'MKUU') for r in u_roles)
    is_head_or_admin = is_head
    is_academic = ('ACADEMIC' in u_roles)
    is_edu_officer = any(r in ('AEK', 'DSEO', 'DPEO', 'DEO', 'WEO', 'QA', 'AFISA') for r in u_roles)
    is_leadership = is_head or is_academic or is_edu_officer
    scope = get_user_scope(conn, sid)

    u_rec = conn.execute("SELECT teacher_id, full_name, role FROM users WHERE id=?", (uid,)).fetchone()
    if u_rec and u_rec['role']:
        session['role'] = u_rec['role']
        u_roles = [r.strip() for r in str(u_rec['role']).upper().split(',')]
        is_admin = any(r in ('ADMIN', 'SUPER_ADMIN', 'SUPERADMIN') for r in u_roles)
        is_head = any(r in ('HEAD', 'MKUU') for r in u_roles)
        is_head_or_admin = is_head
        is_academic = ('ACADEMIC' in u_roles)
        is_edu_officer = any(r in ('AEK', 'DSEO', 'DPEO', 'DEO', 'WEO', 'QA', 'AFISA') for r in u_roles)
        is_leadership = is_head or is_academic or is_edu_officer

    real_tid = int(u_rec['teacher_id']) if (u_rec and u_rec['teacher_id']) else 0
    if not real_tid:
        tch_row = conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(TRIM(full_name))=UPPER(TRIM(?))", (sid, u_name)).fetchone()
        real_tid = int(tch_row['id']) if tch_row else 0

    my_sub_rows = conn.execute("SELECT DISTINCT subject_id, form_level FROM teacher_subjects WHERE school_id=? AND teacher_id=?", (sid, real_tid)).fetchall() if real_tid else []
    allowed_sub_ids = {int(r['subject_id']) for r in my_sub_rows}
    allowed_pairs = {(int(r['subject_id']), r['form_level']) for r in my_sub_rows}
    sub_forms_map = {}
    for r in my_sub_rows:
        sub_forms_map.setdefault(int(r['subject_id']), set()).add(r['form_level'])
    class_tch_rows = conn.execute("SELECT DISTINCT form_level, stream FROM class_teachers WHERE school_id=? AND teacher_id=?", (sid, real_tid)).fetchall() if real_tid else []
    my_class_forms = {r['form_level'] for r in class_tch_rows}

    is_leader_any = is_leadership or (len(my_class_forms) > 0)
    has_dual_role = is_leader_any and (len(allowed_sub_ids) > 0)

    req_wmode = request.args.get('wmode', '').strip().lower()
    if req_wmode in ('teacher', 'leader'):
        session['ta_work_mode'] = req_wmode
    saved_wmode = session.get('ta_work_mode', '')
    if saved_wmode in ('teacher', 'leader'):
        work_mode = saved_wmode
    else:
        work_mode = 'teacher' if len(allowed_sub_ids) > 0 else ('leader' if is_leader_any else 'teacher')

    view_as_leader = (work_mode == 'leader') and is_leader_any
    can_create_docs = (work_mode == 'teacher') and (len(allowed_sub_ids) > 0)

    active_tab = request.args.get('tab', 'launcher')
    slide_no = int(request.args.get('slide') or 1)
    sel_scheme_id = int(request.args.get('scheme_id') or 0)
    sel_lp_id = int(request.args.get('lp_id') or 0)
    sel_form = request.args.get('form', 'Form One')
    sel_stream = request.args.get('stream', 'A')
    sel_date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    msg = request.args.get('msg', '')

    if request.method == 'POST':
        act = request.form.get('action', '')
        active_tab = request.form.get('current_tab', active_tab)
        slide_no = int(request.form.get('current_slide') or slide_no)

        if act == 'create_auto_scheme':
            sub_id = int(request.form.get('subject_id') or 0)
            fl = request.form.get('form_level', 'Form One')
            yr = request.form.get('academic_year', str(datetime.now().year))
            tm = request.form.get('term', 'ALL')
            if not is_admin and (sub_id, fl) not in allowed_pairs:
                msg = "⛔ ZUIO LA MADARAKA: Hujapangiwa kufundisha somo hili katika kidato hiki!"
            else:
                confirm_dup_sc = request.form.get('confirm_dup', '0')
                dup_sc = conn.execute("SELECT id, status FROM teacher_schemes WHERE school_id=? AND teacher_id=? AND subject_id=? AND form_level=? AND academic_year=? AND term=?",
                                      (sid, uid, sub_id, fl, yr, tm)).fetchone()
                if dup_sc and confirm_dup_sc != '1':
                    active_tab, slide_no = 'tab1', 1
                    msg = f"DUP_SC_90|{sub_id}|{fl}|{yr}|{tm}"
                else:
                    sub_r = conn.execute("SELECT id, code, name FROM subjects WHERE id=? AND school_id=?", (sub_id, sid)).fetchone()
                    if sub_r:
                     breaks_cfg = {
                         'mt1': request.form.get('break_mt1', '').strip(),
                         'term1': request.form.get('break_term1', '').strip(),
                         'mt2': request.form.get('break_mt2', '').strip(),
                         'annual': request.form.get('break_annual', '').strip()
                     }
                     def_rows = generate_smart_scheme_rows(conn, sub_r['code'], sub_r['name'], fl, tm, breaks_cfg)

                    if not def_rows:
                            msg = f"⛔ ZUIO LA MTAALA (TIE): Somo la {sub_r['name']} ({sub_r['code']}) HALIFUNDISHWI katika {fl}!"
                    else:
                            cur = conn.execute("""
                                INSERT INTO teacher_schemes (school_id, teacher_id, teacher_name, subject_id, subject_code, subject_name, form_level, academic_year, term, status, is_saved, created_at)
                                VALUES (?,?,?,?,?,?,?,?,?,'DRAFT',0,DATE('now'))
                            """, (sid, uid, u_name, sub_r['id'], sub_r['code'], sub_r['name'], fl, yr, tm))
                            new_sid = cur.lastrowid
                            for idx, dr in enumerate(def_rows, start=1):
                                conn.execute("""
                                    INSERT INTO teacher_scheme_rows (
                                        scheme_id, row_order, main_competence, specific_competence,
                                        teaching_activities, learning_activities, specific_activities,
                                        month_name, week_no, periods_cnt, methods, resources, assessment_tools, references_txt, remarks
                                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,'')
                                """, (new_sid, idx, dr['main_competence'], dr['specific_competence'],
                                      dr['teaching_activities'], dr['learning_activities'], dr['specific_activities'],
                                      dr['month_name'], dr['week_no'], dr['periods_cnt'],
                                      dr['methods'], dr['resources'], dr['assessment_tools'], dr['references_txt']))
                            conn.commit()
                            sel_scheme_id, slide_no = new_sid, 2
                            msg = f"✅ Scheme of Work ya {sub_r['name']} ({fl}) imeundwa! Tafadhali hakiki kisha ubofye SAVE kabla ya kutuma."
        elif act == 'delete_teacher_doc':
            doc_t = request.form.get('doc_type', '')
            doc_id = int(request.form.get('doc_id') or 0)
            tbl_map = {'scheme': 'teacher_schemes', 'lp': 'teacher_lesson_plans', 'journal': 'class_journals', 'logbook': 'subject_logbooks'}
            st_col = 'monitor_status' if doc_t == 'journal' else 'status'
            t_name = tbl_map.get(doc_t)
            if t_name and doc_id:
                row_d = conn.execute(f"SELECT {st_col} AS st, teacher_id FROM {t_name} WHERE id=? AND school_id=?", (doc_id, sid)).fetchone()
                if row_d:
                    st_val = row_d['st'] or 'DRAFT'
                    can_del = is_admin or (
                        (work_mode == 'teacher' and st_val in ('DRAFT', 'RETURNED') and row_d['teacher_id'] == uid) or
                        (work_mode == 'leader' and is_head_or_admin and (st_val == 'SUBMITTED_HEAD' or (doc_t == 'scheme' and st_val == 'APPROVED')))
                    )
                    if can_del:
                        if doc_t == 'scheme':
                            conn.execute("DELETE FROM teacher_scheme_rows WHERE scheme_id=?", (doc_id,))
                        conn.execute(f"DELETE FROM {t_name} WHERE id=? AND school_id=?", (doc_id, sid))
                        conn.commit()
                        msg = "🗑️ Nyaraka imefutwa kikamilifu!"
                    else:
                        msg = "🔒 ZUIO LA MADARAKA: Mtaaluma na Mwalimu wa Darasa hawaruhusiwi kufuta kazi za walimu wengine; Mkuu anafuta zilizotumwa kwake (SUBMITTED_HEAD) pekee!"
     


        elif act == 'request_scheme_delete':
            sc_id = int(request.form.get('scheme_id') or 0)
            conn.execute("UPDATE teacher_schemes SET unlock_requested=2 WHERE id=? AND school_id=? AND teacher_id=? AND status='APPROVED'", (sc_id, sid, uid))
            conn.commit()
            msg = "🔔 Ombi la kufutiwa Scheme of Work iliyoidhinishwa limetumwa kwa Mkuu wa Shule!"
        elif act == 'save_scheme_rows':
            sc_id = int(request.form.get('scheme_id') or 0)
            sc_obj = conn.execute("SELECT * FROM teacher_schemes WHERE id=? AND school_id=?", (sc_id, sid)).fetchone()
            if sc_obj:
                st_sc = sc_obj['status'] or 'DRAFT'
                is_locked_sc = (st_sc == 'APPROVED')
                can_edit_sc = is_admin or is_locked_sc or (
                    (st_sc in ('DRAFT', 'RETURNED') and sc_obj['teacher_id'] == uid ) or
                    (st_sc == 'SUBMITTED_ACADEMIC' and is_academic) or
                    (st_sc == 'SUBMITTED_HEAD' and is_head_or_admin)
                )
                if not can_edit_sc:
                    msg = f"🔒 ZUIO LA NGAZI ({st_sc}): Huna ruhusa ya kuhariri Scheme of Work katika ngazi hii!"
                else:
                    for r_id_str in request.form.getlist('row_ids'):
                        rid = int(r_id_str)
                        rem_val = request.form.get(f'remarks_{rid}', '').strip()
                        if is_locked_sc:
                            if rem_val:
                                conn.execute("UPDATE teacher_scheme_rows SET remarks=? WHERE id=? AND scheme_id=? AND COALESCE(TRIM(remarks), '')=''", (rem_val, rid, sc_id))                            
                        else:
                            conn.execute("""
                                UPDATE teacher_scheme_rows SET
                                    main_competence=?, specific_competence=?, teaching_activities=?,
                                    learning_activities=?, specific_activities=?, month_name=?,
                                    week_no=?, periods_cnt=?, methods=?, resources=?,
                                    assessment_tools=?, references_txt=?, remarks=?
                                WHERE id=? AND scheme_id=?
                            """, (
                                request.form.get(f'mc_{rid}', ''), request.form.get(f'sc_{rid}', ''),
                                request.form.get(f'ta_{rid}', ''), request.form.get(f'la_{rid}', ''),
                                request.form.get(f'sa_{rid}', ''), request.form.get(f'mo_{rid}', ''),
                                request.form.get(f'wk_{rid}', ''), int(request.form.get(f'pd_{rid}') or 2),
                                request.form.get(f'mt_{rid}', ''), request.form.get(f'rs_{rid}', ''),
                                request.form.get(f'as_{rid}', ''), request.form.get(f'rf_{rid}', ''),
                                rem_val, rid, sc_id
                            ))
                    conn.execute("UPDATE teacher_schemes SET is_saved=1, is_customized=1 WHERE id=?", (sc_id,))
                    conn.commit()
                    sel_scheme_id = sc_id
                    msg = "✅ Remarks zimehifadhiwa!" if is_locked_sc else "✅ Mabadiliko ya Scheme of Work yamehifadhiwa (Saved)!"
       
        elif act == 'submit_scheme_academic':
            sc_id = int(request.form.get('scheme_id') or 0)
            sc_chk = conn.execute("SELECT is_saved FROM teacher_schemes WHERE id=? AND school_id=?", (sc_id, sid)).fetchone()
            if not sc_chk or not sc_chk['is_saved']:
                 sel_scheme_id, slide_no = sc_id, 2
                 msg = "⚠️ ZUIO: Lazima uhakiki na ubofye '💾 Hifadhi (Save)' kwanza kabla ya kutuma Scheme of Work!"
            else:
                 conn.execute("UPDATE teacher_schemes SET status='SUBMITTED_ACADEMIC', is_certified=1, rollback_reason='' WHERE id=? AND school_id=?", (sc_id, sid))
                 conn.commit()
                 sel_scheme_id, slide_no = sc_id, 3
                 msg = "📤 Scheme of Work imetumwa kwa Mtaaluma kwa ajili ya ukaguzi!"


        elif act == 'academic_forward_scheme':
            if is_leadership:
                sc_id = int(request.form.get('scheme_id') or 0)
                try:
                    conn.execute("ALTER TABLE users ADD COLUMN photo_url TEXT DEFAULT ''")
                    conn.commit()
                except Exception:
                    pass
                try:
                    u_row = conn.execute("SELECT full_name FROM users WHERE id=?", (uid,)).fetchone()
                except Exception:
                    u_row = conn.execute("SELECT full_name, '' AS photo_url FROM users WHERE id=?", (uid,)).fetchone()
                ac_name = u_row['full_name'] if u_row else u_name
                today_s = datetime.now().strftime('%d/%m/%Y')
                conn.execute("UPDATE teacher_schemes SET status='SUBMITTED_HEAD', academic_name=?, academic_date=?, rollback_reason='' WHERE id=? AND school_id=?",
                             (ac_name, today_s, sc_id, sid))
                conn.commit()
                sel_scheme_id, slide_no = sc_id, 3
                msg = "✅ Scheme of Work imekaguliwa na kutumwa kwa Mkuu wa Shule kwa uthibitisho!"

        elif act == 'rollback_scheme':
            if is_leadership:
                sc_id = int(request.form.get('scheme_id') or 0)
                rsn = request.form.get('rollback_reason', '').strip() or 'Tafadhali fanya marekebisho yaliyoelekezwa.'
                conn.execute("UPDATE teacher_schemes SET status='RETURNED', rollback_reason=? WHERE id=? AND school_id=?", (rsn, sc_id, sid))
                conn.commit()
                sel_scheme_id, slide_no = sc_id, 2
                msg = "↩️ Scheme of Work imerudishwa (Roll Back) kwa mwalimu kwa marekebisho."

        elif act == 'head_approve_scheme':
            if is_head_or_admin:
                sc_id = int(request.form.get('scheme_id') or 0)
                sch_r = conn.execute("SELECT head_sign, school_stamp FROM schools WHERE id=?", (sid,)).fetchone()
                u_row = conn.execute("SELECT full_name FROM users WHERE id=?", (uid,)).fetchone()
                hd_name = u_row['full_name'] if u_row else u_name
                hd_sign = sch_r['head_sign'] if sch_r else ''
                today_s = datetime.now().strftime('%d/%m/%Y')
                conn.execute("""
                    UPDATE teacher_schemes SET
                        status='APPROVED', head_name=?, head_sign=?, head_date=?, unlock_requested=0, rollback_reason=''
                    WHERE id=? AND school_id=?
                """, (hd_name, hd_sign, today_s, sc_id, sid))
                conn.commit()
                sel_scheme_id, slide_no = sc_id, 3
                msg = "🏆 Scheme of Work imeidhinishwa (APPROVED) na Mkuu wa Shule! Safu 12 zimefungwa (isipokuwa Remarks) na Lesson Plan/Log Book zimefunguliwa!"

        elif act == 'request_scheme_unlock':
            sc_id = int(request.form.get('scheme_id') or 0)
            conn.execute("UPDATE teacher_schemes SET unlock_requested=1 WHERE id=? AND school_id=?", (sc_id, sid))
            conn.commit()
            sel_scheme_id = sc_id
            msg = "🔔 Ombi la kufunguliwa Scheme of Work limetumwa kwa Mkuu wa Shule!"

        elif act == 'unlock_scheme_edit':
            if is_head_or_admin:
                sc_id = int(request.form.get('scheme_id') or 0)
                conn.execute("UPDATE teacher_schemes SET status='DRAFT', unlock_requested=0 WHERE id=? AND school_id=?", (sc_id, sid))
                conn.commit()
                sel_scheme_id, slide_no = sc_id, 2
                msg = "🔓 Scheme of Work imefunguliwa na Mkuu wa Shule. Mwalimu sasa anaweza kufanya maboresho."

        elif act == 'create_auto_lesson_plan':
            sc_id = int(request.form.get('scheme_id') or 0)
            row_id = int(request.form.get('scheme_row_id') or 0)
            strm = request.form.get('stream', 'A').strip()
            l_date = request.form.get('lesson_date', datetime.now().strftime('%Y-%m-%d'))
            t_slot = request.form.get('time_slot', '08:00 - 09:20')
            dur_m = int(request.form.get('duration_mins') or 80)
            sc_obj = conn.execute("SELECT * FROM teacher_schemes WHERE id=? AND school_id=? AND status='APPROVED'", (sc_id, sid)).fetchone()
            if not sc_obj:
                msg = "🔒 ZUIO: Huwezi kuandaa Lesson Plan mpaka Scheme of Work yako ya somo hili iwe APPROVED na Mkuu wa Shule!"
            else:
                from difflib import SequenceMatcher
                sr = conn.execute("SELECT * FROM teacher_scheme_rows WHERE id=? AND scheme_id=?", (row_id, sc_id)).fetchone()
                if not sr:
                    sr = conn.execute("SELECT * FROM teacher_scheme_rows WHERE scheme_id=? AND COALESCE(specific_competence,'')!='' ORDER BY row_order ASC LIMIT 1", (sc_id,)).fetchone()
                boys_c = conn.execute("SELECT COUNT(*) FROM students WHERE school_id=? AND form_level=? AND stream=? AND UPPER(gender) IN ('M','ME','MALE') AND status='ACTIVE'", (sid, sc_obj['form_level'], strm)).fetchone()[0]
                girls_c = conn.execute("SELECT COUNT(*) FROM students WHERE school_id=? AND form_level=? AND stream=? AND UPPER(gender) IN ('F','KE','FEMALE') AND status='ACTIVE'", (sid, sc_obj['form_level'], strm)).fetchone()[0]
                mc_t = (sr['main_competence'] or '').strip() if sr and (sr['main_competence'] or '').strip() else f"Demonstrate mastery of {sc_obj['subject_name']} concepts"
                sc_t = (sr['specific_competence'] or '').strip() if sr and (sr['specific_competence'] or '').strip() else f"Apply core concepts of {sc_obj['subject_name']}"
                ma_t = (sr['teaching_activities'] or sr['learning_activities'] or '').strip() if sr and (sr['teaching_activities'] or sr['learning_activities'] or '').strip() else f"Guide students through demonstration and inquiry on {sc_t}"
                sa_t = (sr['specific_activities'] or sr['learning_activities'] or '').strip() if sr and (sr['specific_activities'] or sr['learning_activities'] or '').strip() else f"Perform hands-on competency tasks under {sc_t}"
                rs_t = (sr['resources'] or '').strip() if sr and (sr['resources'] or '').strip() else f"TIE {sc_obj['subject_name']} {sc_obj['form_level']} Textbook, Charts, Models"
                rf_t = (sr['references_txt'] or '').strip() if sr and (sr['references_txt'] or '').strip() else f"Tanzania Institute of Education (TIE) (2023). {sc_obj['subject_name'].title()} for Secondary Schools {sc_obj['form_level']}. Dar es Salaam: TIE."
                st_ev_def = f"Majority of students demonstrated clear understanding and actively participated in tasks on {sc_t}."
                tc_ev_def = f"The lesson was well delivered within the allocated {dur_m} minutes; interactive methods engaged learners effectively."
                rem_def = "Proceed to the next sub-topic as scheduled in the Scheme of Work."

                confirm_dup = request.form.get('confirm_dup', '0')
                new_lp_sig = f"{sc_obj['subject_name']} | {sc_obj['form_level']} | {strm} | {mc_t} | {sc_t} | {sa_t}".lower()
                existing_lps = conn.execute("SELECT id, subject_name, form_level, stream, main_competence, specific_competence, specific_activity FROM teacher_lesson_plans WHERE school_id=? AND teacher_id=?", (sid, uid)).fetchall()
                dup_lp_found = False
                for ex in existing_lps:
                    old_lp_sig = f"{ex['subject_name']} | {ex['form_level']} | {ex['stream']} | {ex['main_competence']} | {ex['specific_competence']} | {ex['specific_activity']}".lower()
                    if SequenceMatcher(None, new_lp_sig, old_lp_sig).ratio() >= 0.90:
                        dup_lp_found = True
                        break

                if dup_lp_found and confirm_dup != '1':
                    active_tab, slide_no = 'tab2', 1
                    msg = f"DUP_LP_90|{sc_id}|{row_id}|{strm}|{l_date}|{t_slot}|{dur_m}"
                else:
                    default_stages = json.dumps([
                        {"stage": "Introduction", "time": "05", "t_act": f"Display charts/pictures and ask probing questions about {sc_t}", "l_act": "Observe visuals and respond to questions asked", "assess": "Questions about today's lesson are answered"},
                        {"stage": "Competence Development", "time": "20", "t_act": ma_t, "l_act": sr['learning_activities'] if sr else "Discuss in groups and perform hands-on tasks", "assess": "Key concepts and activities are clearly explained"},
                        {"stage": "Design", "time": "10", "t_act": "Ask students in groups to apply and explain what they have learnt", "l_act": sa_t, "assess": "Different tasks and examples are solved accurately"},
                        {"stage": "Realisation", "time": "05", "t_act": "Ask each student to show real-life examples of what they learnt", "l_act": "Demonstrate and give real-life examples of the competence", "assess": "Relevant examples are given and explained"}
                    ])
                    cur = conn.execute("""
                        INSERT INTO teacher_lesson_plans (
                            school_id, scheme_id, teacher_id, teacher_name, subject_id, subject_name,
                            form_level, stream, lesson_date, time_slot, duration_mins,
                            reg_boys, reg_girls, pres_boys, pres_girls,
                            main_competence, specific_competence, main_activity, specific_activity,
                            resources, references_txt, stages_json, student_eval, teacher_eval, remarks, status
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'DRAFT')
                    """, (sid, sc_id, uid, u_name, sc_obj['subject_id'], sc_obj['subject_name'],
                          sc_obj['form_level'], strm, l_date, t_slot, dur_m,
                          boys_c, girls_c, boys_c, girls_c,
                          mc_t, sc_t, ma_t, sa_t, rs_t, rf_t, default_stages, st_ev_def, tc_ev_def, rem_def))
                    conn.commit()
                    sel_lp_id, active_tab, slide_no = cur.lastrowid, 'tab2', 3
                    msg = "📋 Kagua Lesson Plan iliyojazwa na mfumo; bonyeza button ya Edit ili uboreshe au bonyeza button ya Kusaini ili ujaze Class Journal."

        elif act == 'save_lesson_plan':
            lp_id = int(request.form.get('lp_id') or 0)
            lp_obj = conn.execute("SELECT * FROM teacher_lesson_plans WHERE id=? AND school_id=?", (lp_id, sid)).fetchone()
            st_lp = (lp_obj['status'] or 'DRAFT') if lp_obj else 'DRAFT'
            can_edit_lp = is_admin or (
                (st_lp in ('DRAFT', 'RETURNED') and lp_obj and lp_obj['teacher_id'] == uid ) or
                (st_lp == 'SUBMITTED_ACADEMIC' and is_academic) or
                (st_lp == 'SUBMITTED_HEAD' and is_head_or_admin)
            )
            if not can_edit_lp:
                msg = f"🔒 ZUIO LA NGAZI ({st_lp}): Huna ruhusa ya kuhariri Lesson Plan hii katika ngazi hii!"
            else:
                edited_list = json.loads(lp_obj['edited_fields'] or '[]') if (lp_obj and 'edited_fields' in lp_obj.keys() and lp_obj['edited_fields']) else []
                field_checks = {
                    'main_competence': request.form.get('main_competence', ''),
                    'specific_competence': request.form.get('specific_competence', ''),
                    'main_activity': request.form.get('main_activity', ''),
                    'specific_activity': request.form.get('specific_activity', ''),
                    'resources': request.form.get('resources', ''),
                    'references_txt': request.form.get('references_txt', ''),
                    'student_eval': request.form.get('student_eval', ''),
                    'teacher_eval': request.form.get('teacher_eval', ''),
                    'remarks': request.form.get('remarks', '')
                }
                for fk, fval in field_checks.items():
                    if lp_obj and (lp_obj[fk] or '').strip() != fval.strip() and fk not in edited_list:
                        edited_list.append(fk)

                stages_upd = []
                old_stages = json.loads(lp_obj['stages_json'] or '[]') if (lp_obj and lp_obj['stages_json']) else []
                for idx_s in range(4):
                    st_item = {
                        "stage": request.form.get(f'st_name_{idx_s}', ''),
                        "time": request.form.get(f'st_time_{idx_s}', ''),
                        "t_act": request.form.get(f'st_tact_{idx_s}', ''),
                        "l_act": request.form.get(f'st_lact_{idx_s}', ''),
                        "assess": request.form.get(f'st_ass_{idx_s}', '')
                    }
                    if idx_s < len(old_stages) and old_stages[idx_s] != st_item and f'stage_{idx_s}' not in edited_list:
                        edited_list.append(f'stage_{idx_s}')
                    stages_upd.append(st_item)

                conn.execute("""
                    UPDATE teacher_lesson_plans SET
                        stream=?, lesson_date=?, time_slot=?, duration_mins=?,
                        pres_boys=?, pres_girls=?, main_competence=?, specific_competence=?,
                        main_activity=?, specific_activity=?, resources=?, references_txt=?,
                        stages_json=?, student_eval=?, teacher_eval=?, remarks=?, is_saved=1, is_customized=1, edited_fields=?
                    WHERE id=? AND school_id=?
                """, (
                    request.form.get('stream', 'A'), request.form.get('lesson_date', ''),
                    request.form.get('time_slot', ''), int(request.form.get('duration_mins') or 80),
                    int(request.form.get('pres_boys') or 0), int(request.form.get('pres_girls') or 0),
                    field_checks['main_competence'], field_checks['specific_competence'],
                    field_checks['main_activity'], field_checks['specific_activity'],
                    field_checks['resources'], field_checks['references_txt'],
                    json.dumps(stages_upd), field_checks['student_eval'],
                    field_checks['teacher_eval'], field_checks['remarks'], json.dumps(edited_list), lp_id, sid
                ))
                conn.commit()
                sel_lp_id, active_tab, slide_no = lp_id, 'tab2', 3
                msg = "✅ Maboresho yamehifadhiwa; saini ili ujaze Class Journal."

        elif act == 'teacher_sign_lp':
            from difflib import SequenceMatcher
            lp_id = int(request.form.get('lp_id') or 0)
            confirm_dup_cj = request.form.get('confirm_dup', '0')
            lp_r = conn.execute("SELECT * FROM teacher_lesson_plans WHERE id=? AND school_id=?", (lp_id, sid)).fetchone()
            if not lp_r:
                msg = "⚠️ Lesson Plan haijapatikana."
            elif lp_r['teacher_id'] != uid and not is_admin:
                msg = "⛔ ZUIO: Mwalimu wa somo hawezi kusaini Lesson Plan ya mwalimu mwingine!"
            else:
                j_date = lp_r['lesson_date'] or sel_date
                fl = lp_r['form_level']
                strm = lp_r['stream'] or 'A'
                new_cj_sig = f"{lp_r['subject_name']} | {lp_r['main_competence']} | {lp_r['specific_competence']}".lower()
                prev_cjs = conn.execute("SELECT subject_name, main_topic, sub_topic FROM class_journals WHERE school_id=? AND form_level=? AND stream=? AND COALESCE(lp_id,0)!=?", (sid, fl, strm, lp_id)).fetchall()
                dup_cj_found = any(SequenceMatcher(None, new_cj_sig, f"{r['subject_name']} | {r['main_topic']} | {r['sub_topic']}".lower()).ratio() >= 0.90 for r in prev_cjs)

                if dup_cj_found and confirm_dup_cj != '1':
                    sel_lp_id, active_tab, slide_no = lp_id, 'tab2', 3
                    msg = f"DUP_CJ_90|{lp_id}"
                else:
                    today_s = datetime.now().strftime('%d/%m/%Y')
                    conn.execute("UPDATE teacher_lesson_plans SET is_signed=1, is_saved=1, signed_date=?, status='SUBMITTED_ACADEMIC', is_certified=1, rollback_reason='' WHERE id=? AND school_id=?",
                                 (today_s, lp_id, sid))
                    try:
                        d_name = datetime.strptime(j_date, '%Y-%m-%d').strftime('%A').upper()
                    except Exception:
                        d_name = 'MONDAY'
                    t_slot = (lp_r['time_slot'] or '08:00 - 08:40').strip()
                    dur_m = int(lp_r['duration_mins'] or 40)
                    p_span = 2 if dur_m >= 70 else 1

                    start_t = t_slot.split('-')[0].strip() if '-' in t_slot else t_slot
                    tp_rows = conn.execute("SELECT period_no, start_time FROM timetable_periods WHERE school_id=? AND UPPER(COALESCE(slot_type,'PERIOD'))='PERIOD' ORDER BY period_no ASC", (sid,)).fetchall()
                    p_no = 1
                    for tp in tp_rows:
                        if (tp['start_time'] or '').strip() == start_t:
                            p_no = int(tp['period_no'])
                            break

                    reg_b = int(lp_r['reg_boys'] or 0)
                    reg_g = int(lp_r['reg_girls'] or 0)
                    pres_b = int(lp_r['pres_boys'] or 0)
                    pres_g = int(lp_r['pres_girls'] or 0)
                    abs_b = max(0, reg_b - pres_b)
                    abs_g = max(0, reg_g - pres_g)

                    for off in range(p_span):
                        conn.execute("DELETE FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=? AND period_no=?", (sid, j_date, fl, strm, p_no + off))

                    conn.execute("""
                        INSERT INTO class_journals (
                            school_id, journal_date, day_name, form_level, stream, period_no, time_range, subject_name,
                            main_topic, sub_topic, topic_taught, reg_boys, reg_girls, pres_boys, pres_girls, abs_boys, abs_girls,
                            present_count, absent_count, teacher_id, teacher_name, signed_at, monitor_remarks, monitor_status, lp_id, periods_span, is_customized
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)
                    """, (sid, j_date, d_name, fl, strm, p_no, t_slot, lp_r['subject_name'],
                          lp_r['main_competence'], lp_r['specific_competence'], f"{lp_r['main_competence']}: {lp_r['specific_competence']}",
                          reg_b, reg_g, pres_b, pres_g, abs_b, abs_g, pres_b + pres_g, abs_b + abs_g,
                          lp_r['teacher_id'], lp_r['teacher_name'], '', '', 'DRAFT', lp_id, p_span))
                    conn.commit()
                    active_tab, sel_form, sel_stream, sel_date = 'tab3', fl, strm, j_date
                    msg = "✅ Lesson Plan imetumwa kwa Mtaaluma; kamilisha Class Journal kwa kufanya maboresho kama yapo."
 
        elif act == 'transfer_lp_to_journal':
            lp_id = int(request.form.get('lp_id') or 0)
            lp_r = conn.execute("SELECT * FROM teacher_lesson_plans WHERE id=? AND school_id=?", (lp_id, sid)).fetchone()
            if lp_r:
                j_date = lp_r['lesson_date'] or sel_date
                try:
                    d_name = datetime.strptime(j_date, '%Y-%m-%d').strftime('%A').upper()
                except Exception:
                    d_name = 'MONDAY'
                fl = lp_r['form_level']
                strm = lp_r['stream'] or 'A'
                t_slot = (lp_r['time_slot'] or '08:00 - 08:40').strip()
                dur_m = int(lp_r['duration_mins'] or 40)
                p_span = 2 if dur_m >= 70 else 1

                # Tambua kipindi cha kuanzia kutoka kwenye muda (mf. 08:00 - 09:20 -> Period 1)
                start_t = t_slot.split('-')[0].strip() if '-' in t_slot else t_slot
                tp_rows = conn.execute("SELECT period_no, start_time FROM timetable_periods WHERE school_id=? AND UPPER(COALESCE(slot_type,'PERIOD'))='PERIOD' ORDER BY period_no ASC", (sid,)).fetchall()
                p_no = 1
                for tp in tp_rows:
                    if (tp['start_time'] or '').strip() == start_t:
                        p_no = int(tp['period_no'])
                        break

                reg_b = int(lp_r['reg_boys'] or 0)
                reg_g = int(lp_r['reg_girls'] or 0)
                pres_b = int(lp_r['pres_boys'] or 0)
                pres_g = int(lp_r['pres_girls'] or 0)
                abs_b = max(0, reg_b - pres_b)
                abs_g = max(0, reg_g - pres_g)

                for off in range(p_span):
                    conn.execute("DELETE FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=? AND period_no=?", (sid, j_date, fl, strm, p_no + off))

                conn.execute("""
                    INSERT INTO class_journals (
                        school_id, journal_date, day_name, form_level, stream, period_no, time_range, subject_name,
                        main_topic, sub_topic, topic_taught, reg_boys, reg_girls, pres_boys, pres_girls, abs_boys, abs_girls,
                        present_count, absent_count, teacher_id, teacher_name, signed_at, monitor_remarks, monitor_status, lp_id, periods_span
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (sid, j_date, d_name, fl, strm, p_no, t_slot, lp_r['subject_name'],
                      lp_r['main_competence'], lp_r['specific_competence'], f"{lp_r['main_competence']}: {lp_r['specific_competence']}",
                      reg_b, reg_g, pres_b, pres_g, abs_b, abs_g, pres_b + pres_g, abs_b + abs_g,
                      lp_r['teacher_id'], lp_r['teacher_name'], '', '', 'DRAFT', lp_id, p_span))
                conn.commit()
                active_tab, sel_form, sel_stream, sel_date = 'tab3', fl, strm, j_date
                msg = f"⚡ Taarifa zimehamishwa kutoka Lesson Plan kwenda Class Journal (Period {p_no}{f'-{p_no+1}' if p_span==2 else ''})! Hakiki siku/tarehe kisha ubofye '✍️ Saini'."

        elif act == 'submit_lp_academic':
            lp_id = int(request.form.get('lp_id') or 0)
            lp_chk = conn.execute("SELECT is_saved FROM teacher_lesson_plans WHERE id=? AND school_id=?", (lp_id, sid)).fetchone()
            if not lp_chk or not lp_chk['is_saved']:
                sel_lp_id, slide_no = lp_id, 2
                msg = "⚠️ ZUIO: Lazima uhakiki na ubofye '💾 Hifadhi (Save)' kwanza kabla ya kutuma Lesson Plan!"
            else:
                conn.execute("UPDATE teacher_lesson_plans SET status='SUBMITTED_ACADEMIC', is_certified=1, rollback_reason='' WHERE id=? AND school_id=?", (lp_id, sid))
                conn.commit()
                sel_lp_id, slide_no = lp_id, 3
                msg = "📤 Lesson Plan imetumwa kwa Mtaaluma kwa ukaguzi!"

        elif act == 'academic_forward_lp':
            if is_leadership:
                lp_id = int(request.form.get('lp_id') or 0)
                u_row = conn.execute("SELECT full_name FROM users WHERE id=?", (uid,)).fetchone()
                conn.execute("UPDATE teacher_lesson_plans SET status='SUBMITTED_HEAD', academic_name=?, academic_date=?, rollback_reason='' WHERE id=? AND school_id=?",
                             (u_row['full_name'] if u_row else u_name, datetime.now().strftime('%d/%m/%Y'), lp_id, sid))
                conn.commit()
                sel_lp_id, slide_no = lp_id, 3
                msg = "✅ Lesson Plan imekaguliwa na kutumwa kwa Mkuu wa Shule!"

        elif act == 'rollback_lp':
            if is_leadership:
                lp_id = int(request.form.get('lp_id') or 0)
                rsn = request.form.get('rollback_reason', '').strip() or 'Fanya marekebisho yaliyoelekezwa.'
                conn.execute("UPDATE teacher_lesson_plans SET status='RETURNED', rollback_reason=? WHERE id=? AND school_id=?", (rsn, lp_id, sid))
                conn.commit()
                sel_lp_id, slide_no = lp_id, 2
                msg = "↩️ Lesson Plan imerudishwa kwa mwalimu kwa marekebisho."

        elif act == 'head_approve_lp':
            if is_head_or_admin:
                lp_id = int(request.form.get('lp_id') or 0)
                sch_r = conn.execute("SELECT head_sign FROM schools WHERE id=?", (sid,)).fetchone()
                u_row = conn.execute("SELECT full_name FROM users WHERE id=?", (uid,)).fetchone()
                today_s = datetime.now().strftime('%d/%m/%Y')
                conn.execute("UPDATE teacher_lesson_plans SET status='APPROVED', head_name=?, head_sign=?, head_date=?, rollback_reason='' WHERE id=? AND school_id=?",
                             (u_row['full_name'] if u_row else u_name, sch_r['head_sign'] if sch_r else '', today_s, lp_id, sid))
                lp_r = conn.execute("SELECT * FROM teacher_lesson_plans WHERE id=?", (lp_id,)).fetchone()
                if lp_r:
                    conn.execute("""
                        INSERT INTO subject_logbooks (school_id, teacher_id, teacher_name, subject_id, subject_name, form_level, stream, academic_year, main_topic, sub_topic, date_started, date_completed, status)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'ACTIVE')
                    """, (sid, lp_r['teacher_id'], lp_r['teacher_name'], lp_r['subject_id'], lp_r['subject_name'],
                          lp_r['form_level'], lp_r['stream'], str(datetime.now().year),
                          lp_r['main_competence'], lp_r['specific_competence'], lp_r['lesson_date'], lp_r['lesson_date']))
                conn.commit()
                sel_lp_id, slide_no = lp_id, 3
                msg = "🔒 Lesson Plan imeidhinishwa (APPROVED) na KUFUNGWA rasmi! Rekodi imeingizwa pia kwenye Subject Log Book."

        elif act == 'save_journal_entry':
            j_id = int(request.form.get('journal_id') or 0)
            j_old = conn.execute("SELECT monitor_status FROM class_journals WHERE id=? AND school_id=?", (j_id, sid)).fetchone() if j_id else None
            if j_old and j_old['monitor_status'] == 'APPROVED':
                msg = "🔒 ZUIO: Class Journal hii imeshasainiwa na Mkuu wa Shule na IMEFUNGWA!"
            else:
                from difflib import SequenceMatcher
                j_date = request.form.get('journal_date', sel_date)
                try:
                    d_name = datetime.strptime(j_date, '%Y-%m-%d').strftime('%A').upper()
                except Exception:
                    d_name = request.form.get('day_name', 'MONDAY').upper()
                fl = request.form.get('form_level', sel_form)
                strm = request.form.get('stream', sel_stream)
                p_no = int(request.form.get('period_no') or 1)
                t_rng = request.form.get('time_range', '')
                sub_n = request.form.get('subject_name', '').strip().upper()
                m_top = request.form.get('main_topic', '').strip()
                s_top = request.form.get('sub_topic', '').strip()
                mon_rem = request.form.get('monitor_remarks', '').strip()
                t_sig = ''

                reg_b = int(request.form.get('reg_boys') or 0)
                reg_g = int(request.form.get('reg_girls') or 0)
                pres_b = min(reg_b, max(0, int(request.form.get('pres_boys') or 0))) if reg_b else max(0, int(request.form.get('pres_boys') or 0))
                pres_g = min(reg_g, max(0, int(request.form.get('pres_girls') or 0))) if reg_g else max(0, int(request.form.get('pres_girls') or 0))
                abs_b = max(0, reg_b - pres_b)
                abs_g = max(0, reg_g - pres_g)
                pres_c = pres_b + pres_g
                abs_c = abs_b + abs_g

                # Ulinzi wa Kujirudia (99% Similarity Check)
                new_sig_txt = f"{sub_n} | {m_top} | {s_top}".lower()
                prev_entries = conn.execute(
                    "SELECT journal_date, period_no, subject_name, main_topic, sub_topic FROM class_journals WHERE school_id=? AND form_level=? AND stream=? AND NOT (journal_date=? AND period_no=?)",
                    (sid, fl, strm, j_date, p_no)
                ).fetchall()
                is_dup_99 = False
                for pe in prev_entries:
                    old_sig_txt = f"{pe['subject_name']} | {pe['main_topic']} | {pe['sub_topic']}".lower()
                    if SequenceMatcher(None, new_sig_txt, old_sig_txt).ratio() >= 0.99:
                        is_dup_99 = True
                        break

                if is_dup_99:
                    msg = "⛔ ZUIO LA DUPLICATE (99%): Maelezo ya Main-Topic na Sub-Topic yanafanana kwa 99% na yaliyoingizwa awali! Tafadhali hakiki taarifa zako."
                else:
                    conn.execute("DELETE FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=? AND period_no=?", (sid, j_date, fl, strm, p_no))
                    conn.execute("""
                        INSERT INTO class_journals (
                            school_id, journal_date, day_name, form_level, stream, period_no, time_range, subject_name,
                            main_topic, sub_topic, topic_taught, reg_boys, reg_girls, pres_boys, pres_girls, abs_boys, abs_girls,
                            present_count, absent_count, teacher_id, teacher_name, signed_at, monitor_remarks, monitor_status
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'DRAFT')
                    """, (sid, j_date, d_name, fl, strm, p_no, t_rng, sub_n, m_top, s_top, f"{m_top}: {s_top}",
                          reg_b, reg_g, pres_b, pres_g, abs_b, abs_g, pres_c, abs_c, uid, u_name, t_sig, mon_rem))
                    conn.commit()
                    msg = "💾 Taarifa ya kipindi imehifadhiwa (DRAFT). Bofya 'Tuma kwa Mtaaluma' kukamilisha!"

        elif act == 'update_journal_date_period':
            j_id_u = int(request.form.get('journal_id') or 0)
            new_dt = request.form.get('new_journal_date', sel_date)
            new_prd = int(request.form.get('new_period_no') or 1)
            try:
                new_day = datetime.strptime(new_dt, '%Y-%m-%d').strftime('%A').upper()
            except Exception:
                new_day = 'MONDAY'
            conn.execute("UPDATE class_journals SET journal_date=?, day_name=?, period_no=? WHERE id=? AND school_id=?",
                         (new_dt, new_day, new_prd, j_id_u, sid))
            conn.commit()
            sel_date = new_dt
            msg = f"📅 Tarehe ({new_dt} - {new_day}) na Kipindi ({new_prd}) vimehifadhiwa!"

        elif act == 'teacher_sign_journal':
            j_id_s = int(request.form.get('journal_id') or 0)
            j_rec = conn.execute("SELECT teacher_id, monitor_status, journal_date, form_level, stream FROM class_journals WHERE id=? AND school_id=?", (j_id_s, sid)).fetchone()
            if not j_rec:
                msg = "⚠️ Kipindi hakijapatikana."
            elif j_rec['teacher_id'] != uid and not is_admin:
                msg = "⛔ ZUIO LA SAINI: Mwalimu wa somo hawezi kusaini kipindi cha mwalimu mwingine!"
            elif j_rec['monitor_status'] == 'APPROVED':
                msg = "🔒 Kipindi hiki kimeshafungwa na Mkuu wa Shule."
            else:
                conn.execute("UPDATE class_journals SET signed_at=?, monitor_status='SUBMITTED_CLASS_TEACHER' WHERE id=? AND school_id=?", (u_name, j_id_s, sid))
                conn.commit()
                active_tab = 'launcher'
                msg = "OPEN_SUB3|✅ Class Journal imetumwa kwa Mwalimu wa Darasa."


        elif act == 'submit_journal_academic':
            j_date_s = request.form.get('target_date', sel_date)
            fl_s = request.form.get('form_level', sel_form)
            strm_s = request.form.get('stream', sel_stream)
            unsigned_cnt = conn.execute("SELECT COUNT(*) FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=? AND COALESCE(signed_at,'')=''", (sid, j_date_s, fl_s, strm_s)).fetchone()[0]
            if unsigned_cnt > 0:
                msg = f"⛔ ZUIO: Kuna vipindi {unsigned_cnt} bado havijasainiwa na walimu husika! Saini kwanza."
            else:
                conn.execute("UPDATE class_journals SET monitor_status='SUBMITTED_CLASS_TEACHER' WHERE school_id=? AND journal_date=? AND form_level=? AND stream=? AND monitor_status IN ('DRAFT','RETURNED')",
                             (sid, j_date_s, fl_s, strm_s))
                lp_ids = [r['lp_id'] for r in conn.execute("SELECT DISTINCT lp_id FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=? AND COALESCE(lp_id,0)>0", (sid, j_date_s, fl_s, strm_s)).fetchall()]
                for lid in lp_ids:
                    conn.execute("UPDATE teacher_lesson_plans SET status='SUBMITTED_CLASS_TEACHER', is_certified=1, rollback_reason='' WHERE id=? AND school_id=?", (lid, sid))
                conn.commit()
                msg = "📤 Lesson Plan na Class Journal zimetumwa kwa Mwalimu wa Darasa (Class Teacher)!"

        elif act == 'class_teacher_comment_journal':
            j_date_ct = request.form.get('target_date', sel_date)
            fl_ct = request.form.get('form_level', sel_form)
            strm_ct = request.form.get('stream', sel_stream)
            if fl_ct not in my_class_forms :
                msg = "⛔ ZUIO: Mwalimu wa darasa husika pekee ndiye anayeweza kuweka maoni ya darasa hili!"
            else:
                ct_comm = request.form.get('monitor_remarks', '').strip() or 'Vipindi vimefundishwa vizuri.'
                conn.execute("UPDATE class_journals SET monitor_remarks=?, ct_saved=1, monitor_status='SUBMITTED_ACADEMIC' WHERE school_id=? AND journal_date=? AND form_level=? AND stream=?",
                             (ct_comm, sid, j_date_ct, fl_ct, strm_ct))
                lp_ids = [r['lp_id'] for r in conn.execute("SELECT DISTINCT lp_id FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=? AND COALESCE(lp_id,0)>0", (sid, j_date_ct, fl_ct, strm_ct)).fetchall()]
                for lid in lp_ids:
                    conn.execute("UPDATE teacher_lesson_plans SET status='SUBMITTED_ACADEMIC' WHERE id=? AND school_id=?", (lid, sid))
                conn.commit()
                msg = "✅ Maoni ya Mwalimu wa Darasa yamehifadhiwa (Saved) na Lesson Plan + Class Journal zimetumwa kwa Mtaaluma!"

        elif act == 'academic_comment_journal':
            if is_academic or is_admin:
                j_date_c = request.form.get('target_date', sel_date)
                fl_c = request.form.get('form_level', sel_form)
                strm_c = request.form.get('stream', sel_stream)
                rows_c = conn.execute("SELECT monitor_status, signed_at, lp_id FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=?", (sid, j_date_c, fl_c, strm_c)).fetchall()
                if not rows_c or any(not (r['signed_at'] or '').strip() for r in rows_c):
                    msg = "⛔ ZUIO LA MFUATANO: Mtaaluma hawezi kusaini kabla walimu wa vipindi vyote hawajasaini!"
                elif any(r['monitor_status'] in ('DRAFT', 'RETURNED', 'SUBMITTED_CLASS_TEACHER') for r in rows_c) and not is_admin:
                    msg = "⛔ ZUIO LA MFUATANO: Lazima ipitie kwa Mwalimu wa Darasa kwanza kabla ya Mtaaluma kusaini!"
                else:
                    ac_comm = request.form.get('academic_comment', '').strip() or 'Imekaguliwa na Mtaaluma.'
                    today_s = datetime.now().strftime('%d/%m/%Y')
                    conn.execute("UPDATE class_journals SET academic_comment=?, academic_name=?, monitor_status='SUBMITTED_HEAD' WHERE school_id=? AND journal_date=? AND form_level=? AND stream=?",
                                 (ac_comm, u_name, sid, j_date_c, fl_c, strm_c))
                    for r in rows_c:
                        if r['lp_id']:
                            conn.execute("UPDATE teacher_lesson_plans SET status='SUBMITTED_HEAD', academic_name=?, academic_date=? WHERE id=? AND school_id=?", (u_name, today_s, r['lp_id'], sid))
                    conn.commit()
                    msg = "✅ Saini na maoni ya Mtaaluma yamehifadhiwa na Lesson Plan + Class Journal zimetumwa kwa Mkuu wa Shule!"

        elif act == 'head_approve_journal':
            if is_head_or_admin:
                j_date_h = request.form.get('target_date', sel_date)
                fl_h = request.form.get('form_level', sel_form)
                strm_h = request.form.get('stream', sel_stream)
                rows_h = conn.execute("SELECT monitor_status, academic_name, lp_id FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=?", (sid, j_date_h, fl_h, strm_h)).fetchall()
                if not rows_h or (any(not (r['academic_name'] or '').strip() for r in rows_h) and not is_admin):
                    msg = "⛔ ZUIO LA MFUATANO: Mkuu wa Shule hawezi kusaini kabla Mtaaluma hajasaini!"
                else:
                    sch_r = conn.execute("SELECT head_sign FROM schools WHERE id=?", (sid,)).fetchone()
                    hd_sign = sch_r['head_sign'] if sch_r else ''
                    today_s = datetime.now().strftime('%d/%m/%Y')
                    conn.execute("UPDATE class_journals SET monitor_status='APPROVED', head_name=?, head_remarks=? WHERE school_id=? AND journal_date=? AND form_level=? AND stream=?",
                                 (u_name, f"Signed by {u_name}", sid, j_date_h, fl_h, strm_h))
                    for r in rows_h:
                        if r['lp_id']:
                            conn.execute("UPDATE teacher_lesson_plans SET status='APPROVED', head_name=?, head_sign=?, head_date=? WHERE id=? AND school_id=?", (u_name, hd_sign, today_s, r['lp_id'], sid))
                    conn.commit()
                    msg = "🏆 Lesson Plan na Class Journal zimeidhinishwa na kusainiwa na Mkuu wa Shule!"

        elif act == 'rollback_journal':
            j_date_r = request.form.get('target_date', sel_date)
            fl_r = request.form.get('form_level', sel_form)
            strm_r = request.form.get('stream', sel_stream)
            if is_leadership or (fl_r in my_class_forms):
                rsn_j = request.form.get('rollback_reason', '').strip() or 'Tafadhali hakiki na urekebishe taarifa za vipindi.'
                rows_r = conn.execute("SELECT lp_id FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=?", (sid, j_date_r, fl_r, strm_r)).fetchall()
                conn.execute("UPDATE class_journals SET monitor_status='RETURNED', academic_comment=? WHERE school_id=? AND journal_date=? AND form_level=? AND stream=?",
                             (f"ROLL BACK: {rsn_j}", sid, j_date_r, fl_r, strm_r))
                for r in rows_r:
                    if r['lp_id']:
                        conn.execute("UPDATE teacher_lesson_plans SET status='RETURNED', rollback_reason=? WHERE id=? AND school_id=?", (rsn_j, r['lp_id'], sid))
                conn.commit()
                msg = "↩️ Lesson Plan na Class Journal zimerudishwa (Roll Back) kwa mwalimu wa somo!"

        elif act == 'save_logbook_entry':
            fl_lb = request.form.get('form_level', sel_form)
            sub_id_lb = int(request.form.get('subject_id') or 0)
            sub_r_lb = conn.execute("SELECT name FROM subjects WHERE id=?", (sub_id_lb,)).fetchone()
            sub_n_lb = sub_r_lb['name'] if sub_r_lb else request.form.get('subject_name', '').upper()
            conn.execute("""
                INSERT INTO subject_logbooks (school_id, teacher_id, teacher_name, subject_id, subject_name, form_level, stream, academic_year, month_name, week_no, main_topic, sub_topic, concept_covered, date_started, date_completed, status)
                VALUES (?,?,?,?,?,?,?,'2026',?,?,?,?,?,?,?,'SUBMITTED')
            """, (sid, uid, u_name, sub_id_lb, sub_n_lb, fl_lb, sel_stream,
                  request.form.get('month_name', ''), request.form.get('week_no', ''),
                  request.form.get('main_topic', '').strip(), request.form.get('sub_topic', '').strip(),
                  request.form.get('concept_covered', '').strip(), request.form.get('date_started', ''),
                  request.form.get('date_completed', '')))
            conn.commit()
            msg = "✅ Rekodi imeingizwa kwenye Subject Log-Book!"

        elif act == 'hod_sign_logbook':
            lb_id = int(request.form.get('logbook_id') or 0)
            conn.execute("UPDATE subject_logbooks SET hod_name=?, hod_signed_at=? WHERE id=? AND school_id=?",
                         (u_name, datetime.now().strftime('%d/%m/%Y'), lb_id, sid))
            conn.commit()
            msg = "✅ Imesainiwa na Mkuu wa Idara (HOD)!"

        elif act == 'head_approve_logbook':
            if is_head_or_admin:
                lb_id = int(request.form.get('logbook_id') or 0)
                conn.execute("UPDATE subject_logbooks SET status='APPROVED', head_name=?, head_signed_at=? WHERE id=? AND school_id=?",
                             (u_name, datetime.now().strftime('%d/%m/%Y'), lb_id, sid))
                conn.commit()
                msg = "🔒 Subject Log-Book imesainiwa na Mkuu wa Shule!"

        conn.close()
        return redirect(url_for('teachers_activity', tab=active_tab, slide=slide_no,
                                scheme_id=sel_scheme_id, lp_id=sel_lp_id,
                                form=sel_form, stream=sel_stream, date=sel_date,is_admin=is_admin, can_create_docs=can_create_docs, allowed_sub_ids=allowed_sub_ids, msg=msg))
    if not getattr(app, '_ta_alt_done', False):
        for alt_sql in (
            "ALTER TABLE class_journals ADD COLUMN main_topic TEXT DEFAULT ''",
            "ALTER TABLE class_journals ADD COLUMN sub_topic TEXT DEFAULT ''",
            "ALTER TABLE class_journals ADD COLUMN monitor_remarks TEXT DEFAULT ''",
            "ALTER TABLE class_journals ADD COLUMN academic_comment TEXT DEFAULT ''",
            "ALTER TABLE class_journals ADD COLUMN academic_name TEXT DEFAULT ''",
            "ALTER TABLE class_journals ADD COLUMN head_name TEXT DEFAULT ''",
            "ALTER TABLE class_journals ADD COLUMN reg_boys INTEGER DEFAULT 0",
            "ALTER TABLE class_journals ADD COLUMN reg_girls INTEGER DEFAULT 0",
            "ALTER TABLE class_journals ADD COLUMN pres_boys INTEGER DEFAULT 0",
            "ALTER TABLE class_journals ADD COLUMN pres_girls INTEGER DEFAULT 0",
            "ALTER TABLE class_journals ADD COLUMN abs_boys INTEGER DEFAULT 0",
            "ALTER TABLE class_journals ADD COLUMN abs_girls INTEGER DEFAULT 0",
            "ALTER TABLE subject_logbooks ADD COLUMN month_name TEXT DEFAULT ''",
            "ALTER TABLE subject_logbooks ADD COLUMN week_no TEXT DEFAULT ''",
            "ALTER TABLE subject_logbooks ADD COLUMN concept_covered TEXT DEFAULT ''",
            "ALTER TABLE subject_logbooks ADD COLUMN hod_name TEXT DEFAULT ''",
            "ALTER TABLE subject_logbooks ADD COLUMN hod_signed_at TEXT DEFAULT ''",
            "ALTER TABLE subject_logbooks ADD COLUMN head_name TEXT DEFAULT ''",
            "ALTER TABLE subject_logbooks ADD COLUMN head_signed_at TEXT DEFAULT ''",
            "ALTER TABLE teacher_lesson_plans ADD COLUMN is_signed INTEGER DEFAULT 0",
            "ALTER TABLE teacher_lesson_plans ADD COLUMN signed_date TEXT DEFAULT ''",
            "ALTER TABLE teacher_lesson_plans ADD COLUMN edited_fields TEXT DEFAULT '[]'",
            "ALTER TABLE class_journals ADD COLUMN lp_id INTEGER DEFAULT 0",
            "ALTER TABLE class_journals ADD COLUMN periods_span INTEGER DEFAULT 1",
            "ALTER TABLE class_journals ADD COLUMN ct_saved INTEGER DEFAULT 0",
            "ALTER TABLE class_journals ADD COLUMN is_customized INTEGER DEFAULT 0"
        ):
            try:
                conn.execute(alt_sql)
                conn.commit()
            except Exception:
                try:
                    conn._conn.rollback()
                except Exception:
                    pass
        app._ta_alt_done = True

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    all_subjects_raw = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY code ASC", (sid,)).fetchall()
    all_subjects = all_subjects_raw if is_admin else [s for s in all_subjects_raw if int(s['id']) in allowed_sub_ids]
    streams_list = [r['value'] for r in conn.execute("SELECT value FROM school_settings WHERE school_id=? AND setting_type='STREAM' ORDER BY value ASC", (sid,)).fetchall()]
    school_periods = conn.execute("SELECT period_no, start_time, end_time FROM timetable_periods WHERE school_id=? AND UPPER(COALESCE(slot_type,'PERIOD'))='PERIOD' ORDER BY period_no ASC", (sid,)).fetchall()
    if not school_periods:
        school_periods = [{'period_no': i, 'start_time': '', 'end_time': ''} for i in range(1, 11)]

    leader_allowed_st = []
    if is_head:
        leader_allowed_st.extend(['SUBMITTED_HEAD', 'APPROVED'])
    if is_academic:
        leader_allowed_st.extend(['SUBMITTED_ACADEMIC', 'APPROVED'])
    leader_allowed_st = list(dict.fromkeys(leader_allowed_st))

    if view_as_leader:
        if leader_allowed_st:
            ph_st = ','.join('?' for _ in leader_allowed_st)
            schemes_list = conn.execute(f"SELECT * FROM teacher_schemes WHERE school_id=? AND status IN ({ph_st}) ORDER BY id DESC", (sid, *leader_allowed_st)).fetchall()
        else:
            schemes_list = []
    elif is_admin and not allowed_sub_ids:
        schemes_list = []
    else:
        schemes_list = conn.execute("SELECT * FROM teacher_schemes WHERE school_id=? AND teacher_id=? ORDER BY id DESC", (sid, uid)).fetchall()

    if not sel_scheme_id and schemes_list:
        sel_scheme_id = schemes_list[0]['id']
    active_scheme = next((s for s in schemes_list if s['id'] == sel_scheme_id), None)
    scheme_rows = conn.execute("SELECT * FROM teacher_scheme_rows WHERE scheme_id=? ORDER BY row_order ASC", (sel_scheme_id,)).fetchall() if sel_scheme_id else []
    approved_schemes = [s for s in schemes_list if s['status'] == 'APPROVED' and int(s['subject_id']) in allowed_sub_ids]

    if view_as_leader:
        if leader_allowed_st:
            ph_st = ','.join('?' for _ in leader_allowed_st)
            lesson_plans = conn.execute(f"SELECT * FROM teacher_lesson_plans WHERE school_id=? AND status IN ({ph_st}) ORDER BY id DESC", (sid, *leader_allowed_st)).fetchall()
        else:
            lesson_plans = []
    elif is_admin and not allowed_sub_ids:
        lesson_plans = []
    else:
        lesson_plans = conn.execute("SELECT * FROM teacher_lesson_plans WHERE school_id=? AND teacher_id=? ORDER BY id DESC", (sid, uid)).fetchall()

    if not sel_lp_id and lesson_plans:
        sel_lp_id = lesson_plans[0]['id']
    active_lp = next((lp for lp in lesson_plans if lp['id'] == sel_lp_id), None)
    lp_stages = json.loads(active_lp['stages_json']) if (active_lp and active_lp['stages_json']) else []

    try:
        dt_obj = datetime.strptime(sel_date, '%Y-%m-%d')
    except Exception:
        dt_obj = datetime.now()
    day_str = dt_obj.strftime('%A').upper()

    monday_dt = dt_obj - timedelta(days=dt_obj.weekday())
    weekly_journal_days = []
    for d_off in range(5):
        d_cur = monday_dt + timedelta(days=d_off)
        d_iso = d_cur.strftime('%Y-%m-%d')
        d_nm = d_cur.strftime('%A').upper()
        day_rows = {int(r['period_no']): dict(r) for r in conn.execute("SELECT * FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=?", (sid, d_iso, sel_form, sel_stream)).fetchall()}
        first_rec = next(iter(day_rows.values()), {})
        weekly_journal_days.append({
            'date': d_iso, 'date_disp': d_cur.strftime('%d/%m/%Y'), 'day_name': d_nm,
            'rows_by_period': day_rows,
            'academic_comment': first_rec.get('academic_comment', ''),
            'academic_name': first_rec.get('academic_name', ''),
            'head_name': first_rec.get('head_name', ''),
            'is_approved': (first_rec.get('monitor_status') == 'APPROVED')
        })

    timetable_slots = conn.execute("""
        SELECT st.period_no, COALESCE(tp.start_time,'') || ' - ' || COALESCE(tp.end_time,'') AS time_range,
               COALESCE(sb.name, st.custom_label) AS sub_name, COALESCE(t.full_name,'') AS t_name
        FROM school_timetable st
        LEFT JOIN timetable_periods tp ON st.period_no=tp.period_no AND tp.school_id=?
        LEFT JOIN subjects sb ON st.subject_id=sb.id
        LEFT JOIN teachers t ON st.teacher_id=t.id
        WHERE st.school_id=? AND st.form_level=? AND st.stream=? AND UPPER(st.day_name)=?
        ORDER BY st.period_no ASC
    """, (sid, sid, sel_form, sel_stream, day_str)).fetchall()
    journal_entries = conn.execute("SELECT * FROM class_journals WHERE school_id=? AND journal_date=? AND form_level=? AND stream=? ORDER BY period_no ASC", (sid, sel_date, sel_form, sel_stream)).fetchall()
    logbook_entries = conn.execute("SELECT * FROM subject_logbooks WHERE school_id=? AND form_level=? ORDER BY id ASC", (sid, sel_form)).fetchall()

    if view_as_leader:
        if leader_allowed_st:
            all_logbooks = conn.execute("SELECT * FROM subject_logbooks WHERE school_id=? AND status IN ('SUBMITTED','APPROVED') ORDER BY id DESC LIMIT 80", (sid,)).fetchall()
        else:
            all_logbooks = []

        cj_clauses, cj_params = [], [sid]
        if leader_allowed_st:
            ph_st = ','.join('?' for _ in leader_allowed_st)
            cj_clauses.append(f"monitor_status IN ({ph_st})")
            cj_params.extend(leader_allowed_st)
        if my_class_forms:
            ph_f = ','.join('?' for _ in my_class_forms)
            cj_clauses.append(f"(form_level IN ({ph_f}) AND monitor_status IN ('SUBMITTED_CLASS_TEACHER', 'APPROVED'))")
            cj_params.extend(my_class_forms)
        if cj_clauses:
            all_journals = conn.execute(f"SELECT * FROM class_journals WHERE school_id=? AND ({' OR '.join(cj_clauses)}) ORDER BY journal_date DESC, period_no ASC LIMIT 80", tuple(cj_params)).fetchall()
        else:
            all_journals = []
    elif is_admin and not allowed_sub_ids:
        all_journals, all_logbooks = [], []
    else:
        all_journals = conn.execute("SELECT * FROM class_journals WHERE school_id=? AND teacher_id=? ORDER BY journal_date DESC, period_no ASC LIMIT 80", (sid, uid)).fetchall()
        all_logbooks = conn.execute("SELECT * FROM subject_logbooks WHERE school_id=? AND teacher_id=? ORDER BY id DESC LIMIT 80", (sid, uid)).fetchall()

    from teacher_analytics_engine import compute_teacher_analytics
    all_ta = compute_teacher_analytics(conn, sid, schemes_list, lesson_plans, all_journals, all_logbooks, class_filter=(my_class_forms if (not (view_as_leader and is_leadership) and my_class_forms) else None))
    my_ta = all_ta if (view_as_leader and is_leadership) else [r for r in all_ta if r['name'].upper()==u_name.upper()]
    sc_prep_tot = sum(r['sc_prep'] for r in my_ta); sc_req_tot = max(1, sum(r['sc_req'] for r in my_ta))
    lp_prep_tot = sum(r['lp_prep'] for r in my_ta); lp_req_tot = max(1, sum(r['lp_req'] for r in my_ta))
    cj_prep_tot = sum(r['cj_sess'] for r in my_ta); cj_req_tot = max(1, sum(r['tot_sess'] for r in my_ta))
    lb_prep_tot = sum(r['lb_filled'] for r in my_ta); lb_req_tot = max(1, sum(r['sc_req'] for r in my_ta))
    sc_app_cnt = sum(1 for s in schemes_list if s['status'] == 'APPROVED')
    sc_pct = min(100, round((sc_prep_tot / sc_req_tot) * 100))
    lp_pct = min(100, round((lp_prep_tot / lp_req_tot) * 100))
    cj_pct = min(100, round((cj_prep_tot / cj_req_tot) * 100))
    lb_pct = min(100, round((lb_prep_tot / lb_req_tot) * 100))
    teacher_analytics = all_ta if ((view_as_leader and is_leadership) or my_class_forms) else []
    audit_docs = []
    if view_as_leader:
        for s in schemes_list[:10]:
            audit_docs.append({'type': 'Scheme of Work', 'teacher': s['teacher_name'], 'detail': f"{s['subject_name']} ({s['form_level']})", 'status': s['status'], 'is_cust': int(s['is_customized'] or 0), 'url': url_for('teachers_activity', tab='tab1', slide=3, scheme_id=s['id'], wmode=work_mode)})
        for lp in lesson_plans[:10]:
            audit_docs.append({'type': 'Lesson Plan', 'teacher': lp['teacher_name'], 'detail': f"{lp['subject_name']} ({lp['form_level']} {lp['stream']})", 'status': lp['status'], 'is_cust': int(lp['is_customized'] or 0), 'url': url_for('teachers_activity', tab='tab2', slide=3, lp_id=lp['id'], wmode=work_mode)})
        for j in all_journals[:10]:
            audit_docs.append({'type': 'Class Journal', 'teacher': j['teacher_name'], 'detail': f"{j['subject_name']} ({j['form_level']} {j['stream']}) - {j['journal_date']}", 'status': j['monitor_status'], 'is_cust': 1, 'url': url_for('teachers_activity', tab='tab3', form=j['form_level'], stream=j['stream'], date=j['journal_date'], wmode=work_mode)})
        for lb in all_logbooks[:10]:
            audit_docs.append({'type': 'Subject Log-Book', 'teacher': lb['teacher_name'], 'detail': f"{lb['subject_name']} ({lb['form_level']})", 'status': lb['status'], 'is_cust': 1, 'url': url_for('teachers_activity', tab='tab4', form=lb['form_level'], wmode=work_mode)})

    reg_b_cnt = conn.execute("SELECT COUNT(*) FROM students WHERE school_id=? AND form_level=? AND stream=? AND UPPER(COALESCE(gender,'')) IN ('M','MALE','ME','BOY','BOYS') AND COALESCE(status,'ACTIVE')='ACTIVE'", (sid, sel_form, sel_stream)).fetchone()[0]
    reg_g_cnt = conn.execute("SELECT COUNT(*) FROM students WHERE school_id=? AND form_level=? AND stream=? AND UPPER(COALESCE(gender,'')) IN ('F','FEMALE','KE','GIRL','GIRLS') AND COALESCE(status,'ACTIVE')='ACTIVE'", (sid, sel_form, sel_stream)).fetchone()[0]
    conn.close()
    return render_template('teachers_activity.html', school=school, my_class_forms=my_class_forms, active_tab=active_tab, slide_no=slide_no,
                           all_subjects=all_subjects, streams_list=streams_list,
                           school_periods=school_periods, weekly_journal_days=weekly_journal_days,
                           schemes_list=schemes_list, active_scheme=active_scheme, scheme_rows=scheme_rows,
                           approved_schemes=approved_schemes, lesson_plans=lesson_plans,
                           active_lp=active_lp, lp_stages=lp_stages,
                           timetable_slots=timetable_slots, journal_entries=journal_entries,
                           logbook_entries=logbook_entries, all_journals=all_journals, all_logbooks=all_logbooks,
                           sc_pct=sc_pct, lp_pct=lp_pct, cj_pct=cj_pct, lb_pct=lb_pct, sc_app_cnt=sc_app_cnt, sc_prep_tot=sc_prep_tot, sc_req_tot=sc_req_tot, lp_prep_tot=lp_prep_tot, lp_req_tot=lp_req_tot, cj_prep_tot=cj_prep_tot, cj_req_tot=cj_req_tot, lb_prep_tot=lb_prep_tot, lb_req_tot=lb_req_tot,
                           teacher_analytics=teacher_analytics, sel_form=sel_form, sel_stream=sel_stream,
                           sel_date=sel_date, day_str=day_str, audit_docs=audit_docs,
                           is_leadership=is_leadership, is_academic=is_academic,
                           is_head_or_admin=is_head_or_admin, is_admin=is_admin, can_create_docs=can_create_docs,
                           allowed_sub_ids=allowed_sub_ids, reg_b_cnt=reg_b_cnt, reg_g_cnt=reg_g_cnt,
                           sub_forms_map=sub_forms_map, has_dual_role=has_dual_role, work_mode=work_mode,
                           view_as_leader=view_as_leader, msg=msg)
   
#==============================================================================
# SECTION YA 9: USER PROFILE, SMS GATEWAY, REPORTS, REPORT CARDS, RBAC & BACKUP
# DEF ZILIZOMO HUMU:
#   - profile(), get_division(), format_tz_phone(), send_tz_sms(), api_sms_balance()
#   - get_necta_division(), reports(), student_report_card(), users_admin(), backup_db(), restore_db()
# ==============================================================================
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    uid = session['user_id']
    conn = get_db()
    msg = ''
    if request.method == 'POST':
        act = request.form.get('action')
        if act == 'update_profile':
            for col_u in ['phone', 'email', 'photo_url']:
                try:
                    conn.execute(f"ALTER TABLE users ADD COLUMN {col_u} TEXT DEFAULT ''")
                except Exception:
                    pass

            cam_b64 = request.form.get('captured_photo_data', '').strip()
            photo_file = request.files.get('photo_file')
            new_u_photo = session.get('user_photo', '')
            fn_upper = request.form['full_name'].strip().upper()

            if cam_b64 and cam_b64.startswith('data:image'):
                import base64
                up_dir = os.path.join('static', 'uploads', 'users')
                os.makedirs(up_dir, exist_ok=True)
                _, encoded = cam_b64.split(',', 1)
                fname_safe = f"usr_cam_{uid}_{int(datetime.now().timestamp())}.jpg"
                with open(os.path.join(up_dir, fname_safe), 'wb') as img_f:
                    img_f.write(base64.b64decode(encoded))
                new_u_photo = f"/static/uploads/users/{fname_safe}"
            elif photo_file and photo_file.filename:
                from werkzeug.utils import secure_filename
                up_dir = os.path.join('static', 'uploads', 'users')
                os.makedirs(up_dir, exist_ok=True)
                ext = os.path.splitext(secure_filename(photo_file.filename))[1].lower() or '.jpg'
                fname_safe = f"usr_{uid}_{int(datetime.now().timestamp())}{ext}"
                photo_file.save(os.path.join(up_dir, fname_safe))
                new_u_photo = f"/static/uploads/users/{fname_safe}"

            if new_u_photo:
                conn.execute("UPDATE users SET photo_url=? WHERE id=?", (new_u_photo, uid))
                try:
                    conn.execute("UPDATE teachers SET photo_url=? WHERE school_id=? AND UPPER(TRIM(full_name))=?",
                                 (new_u_photo, sid, fn_upper))
                except Exception:
                    pass
                session['user_photo'] = new_u_photo

            _old_u = conn.execute("SELECT full_name FROM users WHERE id=?", (uid,)).fetchone()
            conn.execute("UPDATE users SET full_name=?, phone=?, email=? WHERE id=?", (fn_upper, request.form.get('phone', '').strip(), request.form.get('email', '').strip().lower(), uid))
            if _old_u and (_old_u['full_name'] or '').strip().upper() != fn_upper:
                [conn.execute(f"UPDATE {tb} SET {cl}=? WHERE UPPER(TRIM({cl}))=?", (fn_upper, _old_u['full_name'].strip().upper())) for tb,cl in (('teachers','full_name'),('teacher_schemes','teacher_name'),('teacher_lesson_plans','teacher_name'),('class_journals','teacher_name'),('subject_logbooks','teacher_name'))]
            conn.commit()
            session['full_name'] = fn_upper
            msg = "✅ Taarifa zako za Profile na picha zimesasishwa!"
        elif act == 'change_password':
            old_p = request.form['old_password']
            new_p = request.form['new_password']
            usr = conn.execute("SELECT password FROM users WHERE id=?", (uid,)).fetchone()
            if usr and usr['password'] == old_p:
                conn.execute("UPDATE users SET password=? WHERE id=?", (new_p, uid))
                conn.commit()
                msg = "✅ Neno la siri (Password) limebadilishwa kikamilifu!"
            else:
                msg = "🔒 KOSA: Neno la siri la zamani si sahihi!"

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    return render_template('profile.html', school=school, user=user, msg=msg)

def get_division(best7_pts, sub_count):
    if sub_count < 7: return 'INC'
    if 7 <= best7_pts <= 17: return 'DIV I'
    elif 18 <= best7_pts <= 21: return 'DIV II'
    elif 22 <= best7_pts <= 25: return 'DIV III'
    elif 26 <= best7_pts <= 33: return 'DIV IV'
    else: return 'DIV 0'

def format_tz_phone(phone):
    if not phone: return ''
    digits = ''.join([c for c in str(phone) if c.isdigit()])
    if digits.startswith('0') and len(digits) == 10:
        return '255' + digits[1:]
    if digits.startswith('255') and len(digits) == 12:
        return digits
    if len(digits) == 9:
        return '255' + digits
    return ''
# ==============================================================================
# MWENDELEZO WA SECTION YA 9: SMS GATEWAY & REPORTS (SEHEMU YA 1)
# ==============================================================================
def send_tz_sms(conn, sid, phone, message_text, sms_type='GENERAL'):
    fmt_phone = format_tz_phone(phone)
    if not fmt_phone:
        return False, "Namba ya simu si sahihi (tumia 07XXXXXXXX au 2557XXXXXXXX)"
    cfg = conn.execute("SELECT * FROM sms_settings WHERE school_id=?", (sid,)).fetchone()
    status_res = "HAIJATUMWA (Weka API URL na API Key kwanza)"
    if cfg and cfg['api_url'] and cfg['api_key']:
        try:
            import urllib.request, urllib.error, base64
            raw_url = cfg['api_url'].strip().rstrip('/')
            if 'beem.africa' in raw_url.lower():
                url = 'https://beem.africa' + '/v1/send'
            elif '/api/sms/' in raw_url.lower():
                url = raw_url if raw_url.startswith('http') else 'https://' + raw_url
            else:
                url = 'https://messaging-service.co.tz' + '/api/sms/v1/text/single'

            raw_key = cfg['api_key'].strip()
            if ':' in raw_key and not raw_key.startswith('Basic ') and not raw_key.startswith('Bearer '):
                auth_header = f"Basic {base64.b64encode(raw_key.encode('utf-8')).decode('utf-8')}"
            elif raw_key.startswith('Basic ') or raw_key.startswith('Bearer '):
                auth_header = raw_key
            else:
                auth_header = f"Basic {raw_key}"

            if 'beem.africa' in url.lower():
                body_dict = {
                    "source_addr": cfg['sender_id'] or "INFO",
                    "schedule_time": "",
                    "encoding": 0,
                    "message": message_text,
                    "recipients": [{"recipient_id": 1, "dest_addr": fmt_phone}]
                }
            else:
                body_dict = {
                    "from": cfg['sender_id'] or "NEXTSMS",
                    "to": fmt_phone,
                    "text": message_text
                }

            payload = json.dumps(body_dict).encode('utf-8')
            req = urllib.request.Request(url, data=payload, method='POST')
            req.add_header('Content-Type', 'application/json')
            req.add_header('Accept', 'application/json')
            req.add_header('Authorization', auth_header)
            with urllib.request.urlopen(req, timeout=15) as resp:
                resp_txt = resp.read().decode('utf-8', errors='ignore')
                try:
                    j_res = json.loads(resp_txt)
                    msg_id = j_res['messages'][0].get('messageId', '') if isinstance(j_res.get('messages'), list) and j_res['messages'] else ''
                    status_res = f"SENT: ✅ Ujumbe umetumwa kikamilifu kwenda {fmt_phone} (ID: {msg_id})"
                except Exception:
                    status_res = f"SENT: ✅ Ujumbe umetumwa kikamilifu kwenda {fmt_phone}"
        except urllib.error.HTTPError as he:
            status_res = f"FAILED ({he.code}): {he.read().decode('utf-8', errors='ignore')[:75]}"
        except Exception as e:
            status_res = f"FAILED: {str(e)[:65]}"

    conn.execute("INSERT INTO sms_logs (school_id, phone, sms_type, message, status) VALUES (?,?,?,?,?)",
                 (sid, fmt_phone, sms_type, message_text, status_res))
    return status_res.startswith("SENT"), status_res
            
@app.route('/api/sms_balance')
def api_sms_balance():
    if 'user_id' not in session:
        return jsonify({'ok': False, 'error': 'Hujaingia kwenye mfumo'})
    conn = get_db()
    cfg = conn.execute("SELECT * FROM sms_settings WHERE school_id=?", (session['school_id'],)).fetchone()
    conn.close()
    if not cfg or not cfg['api_key']:
        return jsonify({'ok': False, 'error': 'Weka API URL na API Key kwenye Mipangilio ya SMS'})
    try:
        import urllib.request, urllib.error, base64
        raw_url = (cfg['api_url'] or 'https://messaging-service.co.tz').strip().lower()
        bal_url = 'https://beem.africa' if 'beem.africa' in raw_url else 'https://messaging-service.co.tz'
        raw_key = cfg['api_key'].strip()
        auth_header = ('Basic ' + base64.b64encode(raw_key.encode('utf-8')).decode('utf-8')) if (':' in raw_key and not raw_key.startswith('Basic ')) else (raw_key if raw_key.startswith('Basic ') else 'Basic ' + raw_key)
        req = urllib.request.Request(bal_url, method='GET')
        req.add_header('Accept', 'application/json')
        req.add_header('Authorization', auth_header)
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='ignore').strip() or '{}')
            if 'display' in data or 'sms_balance' in data:
                return jsonify({'ok': True, 'balance': data.get('display') or f"{data.get('sms_balance')} SMS"})
            if 'data' in data and isinstance(data['data'], dict) and 'credit_balance' in data['data']:
                return jsonify({'ok': True, 'balance': f"{data['data']['credit_balance']} SMS"})
            return jsonify({'ok': False, 'error': str(data.get('message', 'Salio halikupatikana'))})
    except Exception as e:
        return jsonify({'ok': False, 'error': f'Tatizo la salio: {str(e)[:65]}'})

def get_necta_division(best7_pts, sub_count):
    if sub_count < 7: return 'INCOMPLETE'
    if 7 <= best7_pts <= 17: return 'Division I'
    elif 18 <= best7_pts <= 21: return 'Division II'
    elif 22 <= best7_pts <= 25: return 'Division III'
    elif 26 <= best7_pts <= 33: return 'Division IV'
    else: return 'Division 0'
# ==============================================================================
# MWENDELEZO WA SECTION YA 9: REPORTS (SEHEMU YA 2A - POST SMS, REMARKS & CHAR)
# ==============================================================================
@app.route('/reports', methods=['GET', 'POST'])
def reports():
    try:    
        if 'user_id' not in session:
            return redirect(url_for('login'))
        conn = get_db()
        sid = session['school_id']
        school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
        u_role = session.get('role', '')
        cur_yr = datetime.now().year

        msg = request.args.get('msg', '')
        rtab = request.args.get('rtab', 'home')
        sms_page = max(1, int(request.args.get('sms_page', 1) or 1))
        r_year = request.args.get('r_year', '')
        r_term = request.args.get('r_term', '')
        r_form = request.args.get('r_form', 'Form Four')
        r_stream = request.args.get('r_stream', 'ALL')
        r_gender = request.args.get('r_gender', 'ALL')
        sel_exam_id = request.args.get('exam_id', '')
        sort_mode = request.args.get('sort_mode', 'RANK')

        scope = get_user_scope(conn, sid)
        is_class_teacher = any(d['form_level'] == r_form for d in scope['class_duties']) if r_form else bool(scope['class_duties'])
        is_head = (u_role == 'HEAD')
        is_admin = (u_role == 'ADMIN')

        can_view_ct_char = (is_class_teacher or is_head or is_admin)
        can_edit_ct_char = is_class_teacher
        can_view_ht = (is_head or is_admin)
        can_edit_ht = is_head

        if request.method == 'POST':
            act = request.form.get('action', '')
            if act == 'save_sms_settings':
                a_url = request.form.get('api_url', '').strip()
                a_key = request.form.get('api_key', '').strip()
                s_id = request.form.get('sender_id', 'NEXTSMS').strip().upper()
                ex_cfg = conn.execute("SELECT school_id FROM sms_settings WHERE school_id=?", (sid,)).fetchone()
                if ex_cfg:
                    conn.execute("UPDATE sms_settings SET api_url=?, api_key=?, sender_id=? WHERE school_id=?", (a_url, a_key, s_id, sid))
                else:
                    conn.execute("INSERT INTO sms_settings (school_id, api_url, api_key, sender_id) VALUES (?,?,?,?)", (sid, a_url, a_key, s_id))
                conn.commit()
                conn.close()
                return redirect(url_for('reports', rtab='sms_tab', msg="✅ Mipangilio ya SMS imehifadhiwa kikamilifu!"))

            elif act == 'send_bulk_sms':
                t_grp = request.form.get('target_group', 'SINGLE')
                s_ph = request.form.get('single_phone', '').strip()
                m_txt = request.form.get('sms_message', '').strip()
                if m_txt:
                    if t_grp == 'SINGLE':
                        ok, st_msg = send_tz_sms(conn, sid, s_ph, m_txt, 'DIRECT')
                        conn.commit()
                        conn.close()
                        return redirect(url_for('reports', rtab='sms_tab', msg=st_msg.replace("SENT: ", "")))
                    else:
                        q_s = "SELECT parent_phone FROM students WHERE school_id=? AND status='ACTIVE' AND parent_phone IS NOT NULL AND parent_phone!=''"
                        p_s = [sid]
                        if t_grp != 'ALL':
                            q_s += " AND form_level=?"
                            p_s.append(t_grp)
                        rows_p = conn.execute(q_s, tuple(p_s)).fetchall()
                        sent_c = sum(1 for rp in rows_p if send_tz_sms(conn, sid, rp['parent_phone'], m_txt, t_grp.upper())[0])
                        conn.commit()
                        conn.close()
                        return redirect(url_for('reports', rtab='sms_tab', msg=f"✅ SMS zimetumwa kwa wazazi {sent_c} kati ya {len(rows_p)}!"))

            elif act == 'send_result_sms_batch':
                if not can_view_ht:
                    conn.close()
                    return redirect(url_for('reports', rtab=rtab, r_year=r_year, r_term=r_term, r_form=r_form, r_stream=r_stream, msg="⛔ Mkuu wa Shule na Admin pekee ndio wanaoruhusiwa kutuma SMS!"))
                selected_items = request.form.getlist('res_sms_item')
                sent_c = 0
                for item_str in selected_items:
                    if '||' in item_str:
                        ph_val, msg_val = item_str.split('||', 1)
                        if send_tz_sms(conn, sid, ph_val.strip(), msg_val.strip(), 'MATOKEO')[0]:
                            sent_c += 1
                conn.commit()
                conn.close()
                ret_tab = request.form.get('return_rtab', 'overall')
                return redirect(url_for('reports', rtab=ret_tab, r_year=r_year, r_term=r_term, r_form=r_form, r_stream=r_stream, exam_id=sel_exam_id, msg=f"✅ Ujumbe wa matokeo umetumwa kwa wazazi {sent_c} kati ya {len(selected_items)} walioteuliwa!"))
    # ==============================================================================
    # MWENDELEZO WA SECTION YA 9: REPORTS (SEHEMU YA 2B - DELIVERY, REMARKS & CHAR)
    # ==============================================================================
            elif act == 'check_sms_delivery':
                cfg = conn.execute("SELECT * FROM sms_settings WHERE school_id=?", (sid,)).fetchone()
                if cfg and cfg['api_key']:
                    import urllib.request, base64, re
                    raw_key = cfg['api_key'].strip()
                    auth_header = ('Basic ' + base64.b64encode(raw_key.encode('utf-8')).decode('utf-8')) if (':' in raw_key and not raw_key.startswith('Basic ')) else (raw_key if raw_key.startswith('Basic ') else 'Basic ' + raw_key)
                    reps_by_id, reps_by_phone = {}, {}
                    for ep in ("https://messaging-service.co.tz", "https://messaging-service.co.tz"):
                        try:
                            req = urllib.request.Request(ep, method='GET')
                            req.add_header('Accept', 'application/json')
                            req.add_header('Authorization', auth_header)
                            with urllib.request.urlopen(req, timeout=10) as resp:
                                d = json.loads(resp.read().decode('utf-8', errors='ignore'))
                                items = d.get('results') or d.get('reports') or d.get('data') or []
                                if isinstance(items, list) and items:
                                    for it in items:
                                        mid_v = str(it.get('messageId') or it.get('id') or '').strip()
                                        to_v = str(it.get('to') or '').strip()
                                        st_obj = it.get('status') if isinstance(it.get('status'), dict) else {}
                                        g_name = str(st_obj.get('groupName') or st_obj.get('name') or it.get('status') or '').upper()
                                        desc = str(st_obj.get('description') or g_name)
                                        if mid_v: reps_by_id[mid_v] = (g_name, desc)
                                        if to_v and to_v not in reps_by_phone: reps_by_phone[to_v] = (g_name, desc)
                                    break
                        except Exception:
                            continue

                    recent_logs = conn.execute("SELECT id, phone, status FROM sms_logs WHERE school_id=? ORDER BY id DESC LIMIT 30", (sid,)).fetchall()
                    deliv_cnt = 0
                    for lg in recent_logs:
                        m = re.search(r'ID:\s*([A-Za-z0-9_-]+)', lg['status'] or '')
                        mid = m.group(1) if m else ''
                        info = reps_by_id.get(mid) or reps_by_phone.get(str(lg['phone'] or '').strip())
                        if info:
                            g_name, desc = info
                            id_tag = f" | ID: {mid}" if mid else ""
                            if 'DELIVER' in g_name:
                                new_st = f"SENT: ✅ UMEPOKELEWA Kwenye Simu ({desc}){id_tag}"
                                deliv_cnt += 1
                            elif any(x in g_name for x in ('UNDELIVER', 'EXPIRE', 'REJECT', 'FAIL')):
                                new_st = f"FAILED: ❌ HAUJAPOKELEWA ({desc}){id_tag}"
                            else:
                                new_st = f"SENT: ⏳ Bado Unatumwa ({desc}){id_tag}"
                            conn.execute("UPDATE sms_logs SET status=? WHERE id=?", (new_st, lg['id']))
                    conn.commit()
                    conn.close()
                    return redirect(url_for('reports', rtab='sms_tab', msg=f"🔄 Ukaguzi umekamilika: Jumbe {deliv_cnt} zimethibitishwa kupokelewa!"))
                conn.close()
                return redirect(url_for('reports', rtab='sms_tab', msg="⚠️ Weka kwanza mipangilio ya SMS."))

            ex_id_p = int(request.form.get('exam_id', 0) or 0)
            fm_p = request.form.get('form_level', r_form)

            if act == 'save_ct_remarks':
                if not can_edit_ct_char:
                    conn.close()
                    return redirect(url_for('reports', rtab='ct_remarks', r_year=r_year, r_term=r_term, r_form=fm_p, msg="Zuio: Sehemu hii inajazwa na Mwalimu wa Darasa husika pekee!"))
                for gr in ['A', 'B', 'C', 'D', 'F']:
                    ct_rem = request.form.get(f"ct_{gr}", '').strip()
                    ex_r = conn.execute("SELECT id FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND grade_letter=?", (sid, ex_id_p, fm_p, gr)).fetchone()
                    if ex_r:
                        conn.execute("UPDATE grade_remarks SET class_teacher_remark=? WHERE id=?", (ct_rem, ex_r['id']))
                    else:
                        conn.execute("INSERT INTO grade_remarks (school_id, exam_id, form_level, grade_letter, class_teacher_remark) VALUES (?,?,?,?,?)", (sid, ex_id_p, fm_p, gr, ct_rem))
                conn.commit()
                conn.close()
                return redirect(url_for('reports', rtab='ct_remarks', r_year=r_year, r_term=r_term, r_form=fm_p, exam_id=ex_id_p, msg="Maoni ya Mwalimu wa Darasa yamehifadhiwa!"))

            elif act == 'save_ht_remarks':
                if not can_edit_ht:
                    conn.close()
                    return redirect(url_for('reports', rtab='ht_remarks', r_year=r_year, r_term=r_term, r_form=fm_p, msg="Zuio: Sehemu hii inajazwa na Mkuu wa Shule pekee!"))
                close_dt = request.form.get('closing_date', '').strip()
                open_dt = request.form.get('opening_date', '').strip()
                for gr in ['A', 'B', 'C', 'D', 'F']:
                    ht_rem = request.form.get(f"ht_{gr}", '').strip()
                    ex_r = conn.execute("SELECT id FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND grade_letter=?", (sid, ex_id_p, fm_p, gr)).fetchone()
                    if ex_r:
                        conn.execute("UPDATE grade_remarks SET head_teacher_remark=?, closing_date=?, opening_date=? WHERE id=?", (ht_rem, close_dt, open_dt, ex_r['id']))
                    else:
                        conn.execute("INSERT INTO grade_remarks (school_id, exam_id, form_level, grade_letter, head_teacher_remark, closing_date, opening_date) VALUES (?,?,?,?,?,?,?)", (sid, ex_id_p, fm_p, gr, ht_rem, close_dt, open_dt))
                conn.commit()
                conn.close()
                return redirect(url_for('reports', rtab='ht_remarks', r_year=r_year, r_term=r_term, r_form=fm_p, exam_id=ex_id_p, msg="Maoni ya Mkuu wa Shule na Tarehe zimehifadhiwa!"))

            elif act == 'save_character':
                if not can_edit_ct_char:
                    conn.close()
                    return redirect(url_for('reports', rtab='char_tab', r_year=r_year, r_term=r_term, r_form=fm_p, msg="Zuio: Tathmini ya Tabia inajazwa na Mwalimu wa Darasa husika pekee!"))
                st_ids = request.form.getlist('char_student_ids')
                codes = ['c901', 'c902', 'c903', 'c904', 'c905', 'c906', 'c907', 'c908', 'c909', 'c910', 'c911']
                for st_id in st_ids:
                    vals = [request.form.get(f"{cd}_{st_id}", 'B').strip().upper() or 'B' for cd in codes]
                    conn.execute("DELETE FROM character_assessments WHERE school_id=? AND exam_id=? AND student_id=?", (sid, ex_id_p, st_id))
                    conn.execute("INSERT INTO character_assessments (school_id, exam_id, student_id, c901, c902, c903, c904, c905, c906, c907, c908, c909, c910, c911) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [sid, ex_id_p, st_id] + vals)
                conn.commit()
                conn.close()
                return redirect(url_for('reports', rtab='char_tab', r_year=r_year, r_term=r_term, r_form=fm_p, exam_id=ex_id_p, msg="Tathmini ya Tabia (901–911) imehifadhiwa!"))
    # ==============================================================================
    # MWENDELEZO WA SECTION YA 9: REPORTS (SEHEMU YA 2C - KUKOKOTOA ALAMA & DIVISION)
    # ==============================================================================
        avail_years = [str(cur_yr), str(cur_yr - 1)]
        avail_forms = ['Form One', 'Form Two', 'Form Three', 'Form Four']
        avail_terms = ['Term I', 'Term II']
        all_subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY id", (sid,)).fetchall()
        streams_list = [r['stream'] for r in conn.execute("SELECT DISTINCT stream FROM students WHERE school_id=? AND stream IS NOT NULL ORDER BY stream", (sid,)).fetchall()]

        ready_to_show = bool(r_year and r_term and r_form)
        matching_exams, active_exam, results_rows = [], None, []
        remarks_map = {g: {'ct': '', 'ht': ''} for g in ['A', 'B', 'C', 'D', 'F']}
        char_map = {}
        div_summary = {k: {'M': 0, 'F': 0, 'T': 0} for k in ('I', 'II', 'III', 'IV', '0', 'INC')}
        centre_stats = {'reg': {'M': 0, 'F': 0, 'T': 0}, 'sat': {'M': 0, 'F': 0, 'T': 0}, 'abs': {'M': 0, 'F': 0, 'T': 0}, 'passed': 0, 'failed': 0, 'pass_pct': 0, 'i_iii_pct': 0, 'gpa': '0.0000'}
        sub_analysis, best_10, poor_10 = [], [], []
        closing_date, opening_date = '', ''

        if ready_to_show:
            try:
                r_year_int = int(r_year)
            except Exception:
                r_year_int = cur_yr
            all_term_ex = conn.execute("SELECT * FROM school_exams WHERE school_id=? AND exam_year=? AND term=? AND form_level=? ORDER BY id ASC",
                                       (sid, r_year_int, r_term, r_form)).fetchall()
            test_exs = [e for e in all_term_ex if 'TEST' in str(e['exam_name']).upper() and 'MID' not in str(e['exam_name']).upper()]
            mid_exs = [e for e in all_term_ex if 'MID' in str(e['exam_name']).upper()]
            term_exs = [e for e in all_term_ex if any(k in str(e['exam_name']).upper() for k in ('TERMINAL', 'ANNUAL'))]
            other_exs = [e for e in all_term_ex if e not in test_exs and e not in mid_exs and e not in term_exs]

            if rtab == 'monthly': matching_exams = test_exs
            elif rtab == 'midterm': matching_exams = mid_exs
            elif rtab == 'term_exam': matching_exams = term_exs
            elif rtab == 'other': matching_exams = other_exs
            else: matching_exams = term_exs or mid_exs or test_exs or all_term_ex

            if matching_exams:
                if not sel_exam_id:
                    sel_exam_id = str(next(iter(matching_exams))['id'])
                for me in matching_exams:
                    if str(me['id']) == str(sel_exam_id):
                        active_exam = me
                        break
                if not active_exam:
                    active_exam = next(iter(matching_exams))
                    sel_exam_id = str(active_exam['id'])

            target_ex_ids = [e['id'] for e in all_term_ex] if rtab == 'overall' else ([active_exam['id']] if active_exam else [])
            if target_ex_ids:
                q_marks_ph = ','.join('?' * len(target_ex_ids))
                reg_sub_rows = conn.execute(f'''SELECT DISTINCT s.* FROM subjects s WHERE s.school_id=? AND (
                                                    s.id IN (SELECT subject_id FROM exam_subjects WHERE exam_id IN ({q_marks_ph}))
                                                    OR s.id IN (SELECT subject_id FROM exam_marks WHERE exam_id IN ({q_marks_ph}) AND score >= 0)
                                                ) ORDER BY s.id''', [sid] + target_ex_ids + target_ex_ids).fetchall()
                if reg_sub_rows:
                    active_sub_rows = [sr for sr in reg_sub_rows if conn.execute(
                        f"SELECT 1 FROM exam_marks WHERE school_id=? AND subject_id=? AND exam_id IN ({q_marks_ph}) AND score >= 0 LIMIT 1",
                        [sid, sr['id']] + target_ex_ids).fetchone()]
                    all_subjects = active_sub_rows if active_sub_rows else reg_sub_rows

            ref_ex_id = active_exam['id'] if active_exam else (next(iter(all_term_ex))['id'] if all_term_ex else 0)
            q_st = '''SELECT st.id, st.reg_no, st.full_name, st.gender, st.stream, ec.candidate_no, ec.sn
                      FROM students st LEFT JOIN exam_candidates ec ON ec.student_id=st.id AND ec.exam_id=?
                      WHERE st.school_id=? AND st.form_level=? AND st.status IN ('ACTIVE','TRANSFERRED_IN')'''
            p_st = [ref_ex_id, sid, r_form]
            if r_stream != 'ALL':
                q_st += " AND st.stream=?"
                p_st.append(r_stream)
            if r_gender != 'ALL':
                q_st += " AND UPPER(st.gender)=?"
                p_st.append(r_gender.upper())
            stus = conn.execute(q_st, p_st).fetchall()

            all_marks_map = {}
            if target_ex_ids:
                q_all_ph = ','.join('?' * len(target_ex_ids))
                for m_row in conn.execute(f"SELECT exam_id, student_id, subject_id, score, grade, points FROM exam_marks WHERE school_id=? AND exam_id IN ({q_all_ph})", [sid] + target_ex_ids).fetchall():
                    all_marks_map[(int(m_row['exam_id']), int(m_row['student_id']), int(m_row['subject_id']))] = m_row

            for st in stus:
                st_id_i = int(st['id'])
                cand_label = st['candidate_no'] if st['candidate_no'] else st['reg_no']
                sub_scores, sub_details, valid_marks, pts_list = {}, {}, [], []

                for s in all_subjects:
                    s_id = int(s['id'])
                    if rtab == 'overall':
                        t_vals = [float(all_marks_map[(int(te['id']), st_id_i, s_id)]['score']) for te in test_exs if (int(te['id']), st_id_i, s_id) in all_marks_map and all_marks_map[(int(te['id']), st_id_i, s_id)]['score'] is not None and float(all_marks_map[(int(te['id']), st_id_i, s_id)]['score']) >= 0]
                        avr_test = (sum(t_vals) / len(t_vals)) if t_vals else None
                        m_m = all_marks_map.get((int(mid_exs[-1]['id']), st_id_i, s_id)) if mid_exs else None
                        mid_val = float(m_m['score']) if (m_m and m_m['score'] is not None and float(m_m['score']) >= 0) else None
                        m_tr = all_marks_map.get((int(term_exs[-1]['id']), st_id_i, s_id)) if term_exs else None
                        trm_val = float(m_tr['score']) if (m_tr and m_tr['score'] is not None and float(m_tr['score']) >= 0) else None

                        if avr_test is not None or mid_val is not None or trm_val is not None:
                            tot_ov = round((avr_test or 0.0) * 0.10 + (mid_val or 0.0) * 0.15 + (trm_val or 0.0) * 0.75, 1)
                            grd, pts = calc_necta_grade(tot_ov)
                            sub_scores[s_id] = {'sc': tot_ov, 'grd': grd, 'pts': pts, 'pos': '-'}
                            sub_details[s_id] = {'avr_test': round(avr_test, 1) if avr_test is not None else '-', 'mid': round(mid_val, 1) if mid_val is not None else '-', 'term': round(trm_val, 1) if trm_val is not None else '-', 'overall': tot_ov, 'grd': grd, 'pos': '-'}
                            valid_marks.append(tot_ov)
                            pts_list.append(pts)
                        else:
                            sub_scores[s_id] = {'sc': None, 'grd': '-', 'pts': 5, 'pos': '-'}
                    else:
                        ex_target_id = int(active_exam['id']) if active_exam else 0
                        mk = all_marks_map.get((ex_target_id, st_id_i, s_id))
                        if mk and mk['score'] is not None and float(mk['score']) >= 0:
                            sc_v = float(mk['score'])
                            grd, pts = calc_necta_grade(sc_v)
                            sub_scores[s_id] = {'sc': round(sc_v, 1), 'grd': grd, 'pts': pts, 'pos': '-'}
                            valid_marks.append(sc_v)
                            pts_list.append(pts)
                        elif mk and (mk['score'] == -1 or mk['grade'] == 'X'):
                            sub_scores[s_id] = {'sc': 'X', 'grd': 'X', 'pts': 5, 'pos': '-'}
                        else:
                            sub_scores[s_id] = {'sc': None, 'grd': '-', 'pts': 5, 'pos': '-'}

                tot_marks = round(sum(valid_marks), 1) if valid_marks else 0.0
                avg_marks = round(tot_marks / len(valid_marks), 1) if valid_marks else 0.0
                avg_grd, _ = calc_necta_grade(avg_marks) if valid_marks else ('-', 5)
                best_7 = sorted(pts_list)[:7]
                div_pts = sum(best_7) if len(best_7) >= 7 else (sum(best_7) + (7 - len(best_7)) * 5 if best_7 else 35)
                div_str = '-' if not valid_marks else (f"I ({div_pts})" if div_pts <= 17 else (f"II ({div_pts})" if div_pts <= 21 else (f"III ({div_pts})" if div_pts <= 25 else (f"IV ({div_pts})" if div_pts <= 33 else f"0 ({div_pts})"))))

                results_rows.append({
                    'student_id': st['id'], 'cand_no': cand_label, 'reg_no': st['reg_no'],
                    'full_name': st['full_name'], 'gender': st['gender'], 'stream': st['stream'],
                    'sub_scores': sub_scores, 'sub_details': sub_details,
                    'total': tot_marks, 'avg': avg_marks, 'avg_grd': avg_grd,
                    'div': div_str, 'div_pts': div_pts, 'has_marks': bool(valid_marks), 'pos': '-'
                })

    # ==============================================================================
    # MWENDELEZO WA SECTION YA 9: REPORTS (SEHEMU YA 2D - UCHAMBUZI, GPA & RENDER)
    # ==============================================================================
            for s in all_subjects:
                s_id = s['id']
                scored_list = [r for r in results_rows if isinstance(r['sub_scores'][s_id]['sc'], (int, float))]
                scored_list.sort(key=lambda x: x['sub_scores'][s_id]['sc'], reverse=True)
                for idx, item in enumerate(scored_list, start=1):
                    item['sub_scores'][s_id]['pos'] = f"{idx}/{len(scored_list)}"
                    if s_id in item['sub_details']:
                        item['sub_details'][s_id]['pos'] = f"{idx}/{len(scored_list)}"

            ranked = [r for r in results_rows if r['has_marks']]
            ranked.sort(key=lambda x: x['avg'], reverse=True)
            for idx, item in enumerate(ranked, start=1):
                item['pos'] = f"{idx}/{len(ranked)}"

            div_summary = {k: {'M': 0, 'F': 0, 'T': 0} for k in ('I', 'II', 'III', 'IV', '0', 'INC')}
            reg_m = sum(1 for r in results_rows if str(r['gender']).upper().startswith('M'))
            reg_f = sum(1 for r in results_rows if str(r['gender']).upper().startswith('F'))
            sat_m = sum(1 for r in results_rows if r['has_marks'] and str(r['gender']).upper().startswith('M'))
            sat_f = sum(1 for r in results_rows if r['has_marks'] and str(r['gender']).upper().startswith('F'))
            abs_m, abs_f = reg_m - sat_m, reg_f - sat_f

            for r in results_rows:
                sx = 'F' if str(r['gender']).upper().startswith('F') else 'M'
                if not r['has_marks']: d_k = 'INC'
                elif r['div'].startswith('I '): d_k = 'I'
                elif r['div'].startswith('II '): d_k = 'II'
                elif r['div'].startswith('III '): d_k = 'III'
                elif r['div'].startswith('IV '): d_k = 'IV'
                else: d_k = '0'
                div_summary[d_k][sx] += 1
                div_summary[d_k]['T'] += 1

            sat_cnt = sat_m + sat_f
            passed_cnt = sum(div_summary[d]['T'] for d in ('I', 'II', 'III', 'IV'))
            failed_cnt = div_summary['0']['T']
            pass_rate = round((passed_cnt / sat_cnt) * 100) if sat_cnt > 0 else 0
            i_iii_cnt = sum(div_summary[d]['T'] for d in ('I', 'II', 'III'))
            i_iii_pct = round((i_iii_cnt / sat_cnt) * 100) if sat_cnt > 0 else 0
            school_gpa = round(sum(r['div_pts'] / 7.0 for r in ranked) / sat_cnt, 4) if sat_cnt > 0 else 0.0000

            centre_stats = {
                'reg': {'M': reg_m, 'F': reg_f, 'T': reg_m + reg_f},
                'sat': {'M': sat_m, 'F': sat_f, 'T': sat_cnt},
                'abs': {'M': abs_m, 'F': abs_f, 'T': abs_m + abs_f},
                'passed': passed_cnt, 'failed': failed_cnt,
                'pass_pct': int(pass_rate), 'i_iii_pct': int(i_iii_pct), 'gpa': f"{school_gpa:.4f}"
            }

            sub_analysis = []
            pts_map = {'A': 1, 'B': 2, 'C': 3, 'D': 4, 'F': 5}
            for s in all_subjects:
                s_id = s['id']
                g_cnt = {g: {'M': 0, 'F': 0, 'T': 0} for g in ('A', 'B', 'C', 'D', 'F')}
                s_sat_m, s_sat_f, tot_pts, tot_sat = 0, 0, 0, 0
                for r in results_rows:
                    sx = 'F' if str(r['gender']).upper().startswith('F') else 'M'
                    gv = r['sub_scores'][s_id]['grd']
                    if gv in g_cnt:
                        g_cnt[gv][sx] += 1
                        g_cnt[gv]['T'] += 1
                        tot_sat += 1
                        tot_pts += pts_map[gv]
                        if sx == 'M': s_sat_m += 1
                        else: s_sat_f += 1
                s_abs_m, s_abs_f = reg_m - s_sat_m, reg_f - s_sat_f
                s_pass = sum(g_cnt[g]['T'] for g in ('A', 'B', 'C', 'D'))
                s_pct = round((s_pass / tot_sat) * 100) if tot_sat > 0 else 0
                s_gpa = round(tot_pts / tot_sat, 2) if tot_sat > 0 else 5.00
                if tot_sat == 0: comp_lbl, comp_bg = '-', '#ffffff'
                elif s_gpa <= 1.49: comp_lbl, comp_bg = 'Grade A (Excellent)', '#16a34a'
                elif s_gpa <= 2.49: comp_lbl, comp_bg = 'Grade B (Very Good)', '#22c55e'
                elif s_gpa <= 3.49: comp_lbl, comp_bg = 'Grade C (GOOD)', '#86efac'
                elif s_gpa <= 4.49: comp_lbl, comp_bg = 'Grade D (Satisfactory)', '#fde047'
                else: comp_lbl, comp_bg = 'Grade F (Fail)', '#ef4444'

                sub_analysis.append({
                    'name': s['name'].upper(), 'reg': {'M': reg_m, 'F': reg_f, 'T': reg_m + reg_f},
                    'sat': {'M': s_sat_m, 'F': s_sat_f, 'T': tot_sat}, 'abs': {'M': s_abs_m, 'F': s_abs_f, 'T': s_abs_m + s_abs_f},
                    'grades': g_cnt, 'pass': s_pass, 'pct': s_pct, 'gpa': f"{s_gpa:.2f}", 'comp_lbl': comp_lbl, 'comp_bg': comp_bg
                })

            top10_ids = {r['student_id'] for r in ranked[:10]}
            poor10_ids = {r['student_id'] for r in ranked[-10:]} if len(ranked) > 10 else set()
            for r in results_rows:
                r['pos_tier'] = 'top10' if r['student_id'] in top10_ids else ('poor10' if r['student_id'] in poor10_ids else '')
                if not r['has_marks']:
                    for s in all_subjects:
                        r['sub_scores'][s['id']] = {'sc': 'X', 'grd': 'X', 'pts': 5, 'pos': '-'}

            prev_ex_id = None
            if active_exam:
                prev_row = conn.execute("SELECT id FROM school_exams WHERE school_id=? AND form_level=? AND id < ? ORDER BY id DESC LIMIT 1", (sid, r_form, active_exam['id'])).fetchone()
                if prev_row:
                    prev_ex_id = prev_row['id']

            for item in results_rows:
                item['trend'] = '-'
                if prev_ex_id and item['has_marks']:
                    pm = conn.execute("SELECT AVG(score) AS p_avg FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND score>=0", (sid, prev_ex_id, item['student_id'])).fetchone()
                    if pm and pm['p_avg'] is not None:
                        diff = round(item['avg'] - float(pm['p_avg']), 1)
                        item['trend'] = f"▲ IMPROVED (+{diff})" if diff > 0.5 else (f"▼ DROPPED ({diff})" if diff < -0.5 else "● RETAINED")

            best_10 = ranked[:10]
            poor_10 = list(reversed(ranked[-10:])) if len(ranked) > 10 else list(reversed(ranked))

            if sort_mode == 'F_FIRST':
                results_rows.sort(key=lambda x: (0 if str(x['gender']).upper().startswith('F') else 1, str(x['full_name']).upper()))
            elif sort_mode == 'M_FIRST':
                results_rows.sort(key=lambda x: (0 if str(x['gender']).upper().startswith('M') else 1, str(x['full_name']).upper()))
            elif sort_mode == 'ALPHA':
                results_rows.sort(key=lambda x: str(x['full_name']).upper())
            elif sort_mode == 'CAND':
                results_rows.sort(key=lambda x: str(x['cand_no']).upper())
            else:
                results_rows.sort(key=lambda x: (0 if x['has_marks'] else 1, -x['avg'], str(x['full_name']).upper()))

            ex_ref = active_exam['id'] if active_exam else 0
            for gr in ['A', 'B', 'C', 'D', 'F']:
                rm = conn.execute("SELECT class_teacher_remark, head_teacher_remark FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND grade_letter=?", (sid, ex_ref, r_form, gr)).fetchone()
                if rm:
                    remarks_map[gr] = {'ct': rm['class_teacher_remark'] or '', 'ht': rm['head_teacher_remark'] or ''}

            dt_row = conn.execute("SELECT closing_date, opening_date FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND (closing_date!='' OR opening_date!='') LIMIT 1", (sid, ex_ref, r_form)).fetchone()
            closing_date = dt_row['closing_date'] if dt_row else ''
            opening_date = dt_row['opening_date'] if dt_row else ''
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sms_settings (
                school_id INTEGER PRIMARY KEY,
                api_url TEXT DEFAULT '',
                api_key TEXT DEFAULT '',
                sender_id TEXT DEFAULT 'NEXTSMS'
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sms_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                school_id INTEGER,
                phone_number TEXT DEFAULT '',
                message_text TEXT DEFAULT '',
                category TEXT DEFAULT 'GENERAL',
                status TEXT DEFAULT 'SENT',
                sent_at TEXT DEFAULT ''
            )
        """)
        conn.commit()
        sms_cfg = conn.execute("SELECT * FROM sms_settings WHERE school_id=?", (sid,)).fetchone()
        total_sms_row = conn.execute("SELECT COUNT(*) AS cnt FROM sms_logs WHERE school_id=?", (sid,)).fetchone()
        total_sms_logs = total_sms_row['cnt'] if total_sms_row else 0
        sms_offset = (sms_page - 1) * 30
        sms_logs = conn.execute("SELECT * FROM sms_logs WHERE school_id=? ORDER BY id DESC LIMIT 30 OFFSET ?", (sid, sms_offset)).fetchall()
        has_next_sms = (sms_offset + 30) < total_sms_logs

        has_next_sms = (sms_offset + 30) < total_sms_logs

        conn.close()
        return render_template('assessment_results.html', school=school, sms_cfg=sms_cfg,
                               sms_logs=sms_logs, sms_page=sms_page, has_next_sms=has_next_sms,
                               total_sms_logs=total_sms_logs, rtab=rtab, r_year=r_year, r_term=r_term,
                               r_form=r_form, r_stream=r_stream, r_gender=r_gender, sort_mode=sort_mode,
                               avail_years=avail_years, avail_forms=avail_forms, avail_terms=avail_terms,
                               streams_list=streams_list, matching_exams=matching_exams, active_exam=active_exam,
                               sel_exam_id=sel_exam_id, all_subjects=all_subjects, results_rows=results_rows,
                               ready_to_show=ready_to_show, remarks_map=remarks_map, char_map=char_map,
                               div_summary=div_summary, centre_stats=centre_stats,
                               sub_analysis=sub_analysis, best_10=best_10, poor_10=poor_10,
                               closing_date=closing_date, opening_date=opening_date,
                               can_view_ct_char=can_view_ct_char, can_edit_ct_char=can_edit_ct_char,
                               can_view_ht=can_view_ht, can_edit_ht=can_edit_ht,
                               can_edit_remarks=(u_role in ('ADMIN', 'HEAD', 'ACADEMIC')), msg=msg)
    except Exception:
        import traceback
        return f"<pre style='background:#fef2f2;color:#991b1b;padding:20px;font-size:13px;'><b>KOSA LA REPORTS (500):</b>\n{traceback.format_exc()}</pre>", 500
                           
# ==============================================================================
# MWENDELEZO WA SECTION YA 9: STUDENT REPORT CARD (SEHEMU YA 1)
# ==============================================================================
@app.route('/student_report_card')
def student_report_card():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()

    st_id_raw = request.args.get('student_id', '0').strip()
    rtab = request.args.get('rtab', 'overall')
    r_year = request.args.get('r_year', str(datetime.now().year))
    r_term = request.args.get('r_term', 'Term I')
    r_form = request.args.get('r_form', 'Form One')
    r_stream = request.args.get('r_stream', 'ALL')
    sel_exam_id = int(request.args.get('exam_id', 0) or 0)

    all_term_ex = conn.execute('''SELECT * FROM school_exams
                                  WHERE school_id=? AND exam_year=? AND term=? AND form_level=?
                                  ORDER BY id ASC''', (sid, int(r_year), r_term, r_form)).fetchall()
   
    test_exs = [e for e in all_term_ex if 'TEST' in str(e['exam_name']).upper() and 'MID' not in str(e['exam_name']).upper()]
    mid_exs = [e for e in all_term_ex if 'MID' in str(e['exam_name']).upper()]
    term_exs = [e for e in all_term_ex if any(k in str(e['exam_name']).upper() for k in ('TERMINAL', 'ANNUAL'))]

    active_ex = conn.execute("SELECT * FROM school_exams WHERE id=?", (sel_exam_id,)).fetchone() if sel_exam_id else (term_exs[-1] if term_exs else (all_term_ex[-1] if all_term_ex else None))
    ex_ref = active_ex['id'] if active_ex else 0

    all_subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY id", (sid,)).fetchall()
    class_stus = conn.execute("SELECT * FROM students WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY full_name ASC", (sid, r_form)).fetchall()

    all_stu_scores = {}
    for cs in class_stus:
        cs_id = cs['id']
        all_stu_scores[cs_id] = {'subs': {}, 'valid': [], 'pts': []}
        for s in all_subjects:
            s_id = s['id']
            if rtab == 'overall':
                t_vals = [float(mt['score']) for te in test_exs for mt in [conn.execute("SELECT score FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=? AND score>=0", (sid, te['id'], cs_id, s_id)).fetchone()] if mt and mt['score'] is not None]
                avr_t = (sum(t_vals) / len(t_vals)) if t_vals else None
                mm = conn.execute("SELECT score FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=? AND score>=0", (sid, mid_exs[-1]['id'], cs_id, s_id)).fetchone() if mid_exs else None
                mid_v = float(mm['score']) if (mm and mm['score'] is not None) else None
                mtr = conn.execute("SELECT score FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=? AND score>=0", (sid, term_exs[-1]['id'], cs_id, s_id)).fetchone() if term_exs else None
                trm_v = float(mtr['score']) if (mtr and mtr['score'] is not None) else None
                if avr_t is not None or mid_v is not None or trm_v is not None:
                    ov = round((avr_t or 0.0) * 0.10 + (mid_v or 0.0) * 0.15 + (trm_v or 0.0) * 0.75, 1)
                    g, p = calc_necta_grade(ov)
                    all_stu_scores[cs_id]['subs'][s_id] = {'avr_t': round(avr_t, 1) if avr_t is not None else '-', 'mid': round(mid_v, 1) if mid_v is not None else '-', 'term': round(trm_v, 1) if trm_v is not None else '-', 'sc': ov, 'grd': g, 'pts': p}
                    all_stu_scores[cs_id]['valid'].append(ov)
                    all_stu_scores[cs_id]['pts'].append(p)
                else:
                    all_stu_scores[cs_id]['subs'][s_id] = {'avr_t': '-', 'mid': '-', 'term': '-', 'sc': None, 'grd': '-', 'pts': 5}
            else:
                mk = conn.execute("SELECT score, grade FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?", (sid, ex_ref, cs_id, s_id)).fetchone()
                if mk and mk['score'] is not None and mk['score'] >= 0:
                    sc_v = round(float(mk['score']), 1)
                    g, p = calc_necta_grade(sc_v)
                    all_stu_scores[cs_id]['subs'][s_id] = {'sc': sc_v, 'grd': g, 'pts': p}
                    all_stu_scores[cs_id]['valid'].append(sc_v)
                    all_stu_scores[cs_id]['pts'].append(p)
                else:
                    all_stu_scores[cs_id]['subs'][s_id] = {'sc': 'X' if (mk and mk['grade'] == 'X') else None, 'grd': 'X' if (mk and mk['grade'] == 'X') else '-', 'pts': 5}

    class_avgs = sorted([round(sum(all_stu_scores[cid]['valid']) / len(all_stu_scores[cid]['valid']), 1) for cid in all_stu_scores if all_stu_scores[cid]['valid']], reverse=True)
    target_stus = [s for s in class_stus if (r_stream == 'ALL' or s['stream'] == r_stream)] if st_id_raw == 'ALL' else [s for s in class_stus if str(s['id']) == st_id_raw]

    cards_data = []
    for stu in target_stus:
        st_id = stu['id']
        cand_row = conn.execute("SELECT candidate_no FROM exam_candidates WHERE exam_id=? AND student_id=?", (ex_ref, st_id)).fetchone()
        cand_no = cand_row['candidate_no'] if cand_row else stu['reg_no']

        sub_rows = []
        for s in all_subjects:
            s_id = s['id']
            my_d = all_stu_scores.get(st_id, {}).get('subs', {}).get(s_id, {'sc': None, 'grd': '-'})
            if my_d['sc'] is None and my_d['grd'] == '-':
                continue
            scored_peers = sorted([all_stu_scores[cid]['subs'][s_id]['sc'] for cid in all_stu_scores if isinstance(all_stu_scores[cid]['subs'][s_id]['sc'], (int, float))], reverse=True)
            pos_str = f"{scored_peers.index(my_d['sc']) + 1}/{len(scored_peers)}" if isinstance(my_d['sc'], (int, float)) else '-'
            sub_rows.append({'name': s['name'], 'avr_t': my_d.get('avr_t', '-'), 'mid': my_d.get('mid', '-'), 'term': my_d.get('term', '-'), 'sc': my_d['sc'], 'grd': my_d['grd'], 'pos': pos_str})

        my_valid = all_stu_scores.get(st_id, {}).get('valid', [])
        my_pts = sorted(all_stu_scores.get(st_id, {}).get('pts', []))[:7]
        tot_sc = round(sum(my_valid), 1) if my_valid else 0.0
        avg_sc = round(tot_sc / len(my_valid), 1) if my_valid else 0.0
        avg_grd, _ = calc_necta_grade(avg_sc) if my_valid else ('F', 5)
        div_pts = sum(my_pts) if len(my_pts) >= 7 else (sum(my_pts) + (7 - len(my_pts)) * 5 if my_pts else 35)
        div_lbl = f"I ({div_pts})" if div_pts <= 17 else (f"II ({div_pts})" if div_pts <= 21 else (f"III ({div_pts})" if div_pts <= 25 else (f"IV ({div_pts})" if div_pts <= 33 else f"0 ({div_pts})")))
        overall_pos = f"{class_avgs.index(avg_sc) + 1}/{len(class_avgs)}" if my_valid else '-'

        rm = conn.execute("SELECT class_teacher_remark, head_teacher_remark FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND grade_letter=?", (sid, ex_ref, r_form, avg_grd)).fetchone()
        ct_remark = rm['class_teacher_remark'] if (rm and rm['class_teacher_remark']) else "Endelea kufanya bidii katika masomo yako."
        ht_remark = rm['head_teacher_remark'] if (rm and rm['head_teacher_remark']) else "Matokeo yamehakikiwa. Ongeza juhudi muhula ujao."

        ca_row = conn.execute("SELECT * FROM character_assessments WHERE school_id=? AND exam_id=? AND student_id=?", (sid, ex_ref, st_id)).fetchone()
        ca_dict = dict(ca_row) if ca_row else {f"c{k}": 'B' for k in range(901, 912)}
        char_items = [
            ('901', 'Kufanya kazi kwa bidii', ca_dict.get('c901', 'B')),
            ('902', 'Ubora wa kazi na kiasi cha kazi', ca_dict.get('c902', 'B')),
            ('903', 'Kupenda, kuthamini na kuheshimu kazi', ca_dict.get('c903', 'B')),
            ('904', 'Uangalifu na utunzaji wa zana za kazi', ca_dict.get('c904', 'B')),
            ('905', 'Uelewano na ushirikiano na wenzake', ca_dict.get('c905', 'B')),
            ('906', 'Heshima', ca_dict.get('c906', 'B')),
            ('907', 'Uongozi', ca_dict.get('c907', 'B')),
            ('908', 'Utii', ca_dict.get('c908', 'B')),
            ('909', 'Usafi binafsi', ca_dict.get('c909', 'B')),
            ('910', 'Uaminifu', ca_dict.get('c910', 'B')),
            ('911', 'Michezo', ca_dict.get('c911', 'B')),
        ]
        cards_data.append({'stu': stu, 'cand_no': cand_no, 'sub_rows': sub_rows, 'tot_sc': tot_sc, 'avg_sc': avg_sc, 'avg_grd': avg_grd, 'div_lbl': div_lbl, 'overall_pos': overall_pos, 'ct_remark': ct_remark, 'ht_remark': ht_remark, 'char_items': char_items})

    dt_r = conn.execute("SELECT closing_date, opening_date FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND (closing_date!='' OR opening_date!='') LIMIT 1", (sid, ex_ref, r_form)).fetchone()
    closing_date = dt_r['closing_date'] if dt_r else ''
    opening_date = dt_r['opening_date'] if dt_r else ''
    conn.close()
    return render_template('student_report_card.html', school=school, cards_data=cards_data,
                           rtab=rtab, r_year=r_year, r_term=r_term, r_form=r_form, active_ex=active_ex,
                           closing_date=closing_date, opening_date=opening_date)
# ==============================================================================
# MWENDELEZO WA SECTION YA 9: USERS ADMIN, BACKUP & RUN SERVER (MWISHO WA APP.PY)
# ==============================================================================
@app.route('/users_admin', methods=['GET', 'POST'])
def users_admin():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('ADMIN', 'HEAD', 'SUPER_ADMIN', 'SUPERADMIN') for r in u_roles):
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

        conn.close()
        return redirect(url_for('users_admin', msg=msg))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    users_list = conn.execute('''SELECT u.*, t.full_name AS linked_teacher FROM users u
                                 LEFT JOIN teachers t ON u.teacher_id = t.id
                                 WHERE u.school_id=? ORDER BY u.id ASC''', (sid,)).fetchall()
    teachers_list = conn.execute("SELECT id, full_name FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()
    conn.close()
    return render_template('users_admin.html', school=school, users_list=users_list, teachers_list=teachers_list, msg=msg)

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


@app.route('/ikama')
def ikama_page():
    if 'user_id' not in session: return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('ADMIN', 'SUPER_ADMIN', 'HEAD', 'PRINCIPAL', 'ACADEMIC', 'AEK', 'DSEO') for r in u_roles):
        return redirect(url_for('dashboard', msg='🔒 Zuio: Ukurasa wa Ikama ya Walimu ni kwa Mkuu wa Shule, AEK, DSEO, Admin na Mtaaluma pekee.'))
    sid = int(request.args.get('school_id') or session.get('school_id') or 1)
    conn = get_db()
    for c_ik in ('max_students_per_stream', 'std_periods_per_teacher'):
        try: conn.execute(f"ALTER TABLE schools ADD COLUMN {c_ik} INTEGER DEFAULT {50 if c_ik.startswith("max") else 28}")
        except Exception: pass
    conn.commit()
    school = conn.execute('SELECT * FROM schools WHERE id=?', (sid,)).fetchone()
    s_dict = dict(school) if school else {}
    max_stu = int(s_dict.get('max_students_per_stream') or 50)
    std_pds = int(s_dict.get('std_periods_per_teacher') or 28)
    lvl = (school['level'] or 'O-Level') if school else 'O-Level'
    if lvl == 'Primary':
        forms = ['Darasa la Awali','Darasa la I','Darasa la II','Darasa la III','Darasa la IV','Darasa la V','Darasa la VI','Darasa la VII']
    elif lvl == 'A-Level':
        forms = ['Form Five','Form Six']
    elif lvl == 'O & A Level':
        forms = ['Form One','Form Two','Form Three','Form Four','Form Five','Form Six']
    else:
        forms = ['Form One','Form Two','Form Three','Form Four']
    stream_rows = []
    tot_req_streams = 0
    tot_cur_streams = 0
    tot_students_all = 0
    for fl in forms:
        stus = conn.execute("SELECT UPPER(COALESCE(gender,'')) AS g, COALESCE(stream,'A') AS st FROM students WHERE school_id=? AND form_level=? AND UPPER(TRIM(COALESCE(status,'ACTIVE')))='ACTIVE'", (sid, fl)).fetchall()
        boys = sum(1 for r in stus if r['g'] in ('M','ME','MALE'))
        girls = sum(1 for r in stus if r['g'] in ('F','KE','FEMALE'))
        tot = len(stus)
        cur_strms = len(set(r['st'].strip() for r in stus if r['st'].strip())) or (1 if tot > 0 else 0)
        req_strms = math.ceil(tot / max_stu) if tot > 0 else 0
        diff = req_strms - cur_strms
        curr_tag = ('Mtaala wa Zamani (Mwisho 2027)' if fl == 'Darasa la VII' else 'Mtaala Mpya (TIE)') if lvl == 'Primary' else ('Mtaala wa Zamani' if fl == 'Form Four' else 'Mtaala Mpya (TIE)')
        stream_rows.append({'form_level': fl, 'curr_tag': curr_tag, 'boys': boys, 'girls': girls, 'total': tot, 'cur_streams': cur_strms, 'req_streams': req_strms, 'diff': diff})
        tot_req_streams += req_strms
        tot_cur_streams += cur_strms
        tot_students_all += tot
    subs = conn.execute('SELECT * FROM subjects WHERE school_id=? ORDER BY code ASC', (sid,)).fetchall()
    all_t_ik = conn.execute("SELECT COALESCE(studied_subjects,'') AS ss FROM teachers WHERE school_id=? AND UPPER(TRIM(COALESCE(status,'ACTIVE')))='ACTIVE'", (sid,)).fetchall()
    import re, difflib
    grouped_subs = {}
    for sb in subs:
        sb_nm_raw = (sb['name'] or '').strip().upper()
        sb_cd_raw = (sb['code'] or '').strip().upper()
        is_math = ('MATHEMATICS' in sb_nm_raw)
        is_eng = (sb_nm_raw in ('ENGLISH', 'ENGLISH LANGUAGE'))
        g_key = 'MATHEMATICS' if is_math else ('ENGLISH' if is_eng else sb_nm_raw)
        g_name = 'MATHEMATICS' if is_math else ('ENGLISH' if is_eng else sb['name'])
        g_code = '041' if is_math else ('022' if is_eng else sb['code'])
        alloc = conn.execute('SELECT AVG(periods_per_week) FROM timetable_allocations WHERE school_id=? AND subject_id=?', (sid, sb['id'])).fetchone()[0]
        pds_per_cls = int(round(alloc)) if alloc else 5
        wk_pds = max(1, tot_req_streams) * pds_per_cls if tot_students_all > 0 else pds_per_cls
        if g_key not in grouped_subs:
            grouped_subs[g_key] = {'code': g_code, 'name': g_name, 'codes': {sb_cd_raw}, 'wk_pds': wk_pds, 'unreg': False}
        else:
            grouped_subs[g_key]['wk_pds'] += wk_pds
            grouped_subs[g_key]['codes'].add(sb_cd_raw)
    tie_canon = {'BIOLOGY','CHEMISTRY','PHYSICS','MATHEMATICS','GEOGRAPHY','HISTORY','CIVICS','KISWAHILI','ENGLISH','LITERATURE IN ENGLISH','HISTORIA YA TANZANIA NA MAADILI','BUSINESS STUDIES','BOOK KEEPING','COMMERCE','AGRICULTURE','COMPUTER SCIENCE','INFORMATION AND COMPUTER STUDIES','BIBLE KNOWLEDGE','ISLAMIC KNOWLEDGE','FRENCH','ARABIC','PHYSICAL EDUCATION','FINE ART','MUSIC','ECONOMICS','GENERAL STUDIES','ADVANCED MATHEMATICS','BASIC APPLIED MATHEMATICS'} | set(grouped_subs.keys())
    abbr_map = {'BIOS':'BIOLOGY','CHEM':'CHEMISTRY','PHYS':'PHYSICS','MATH':'MATHEMATICS','MATHS':'MATHEMATICS','GEOG':'GEOGRAPHY','HIST':'HISTORY','KISW':'KISWAHILI','ENG':'ENGLISH','ENGLISH LANGUAGE':'ENGLISH','ICS':'INFORMATION AND COMPUTER STUDIES','BOOKKEEPING':'BOOK KEEPING'}
    def norm_sub_tok(raw_t):
        u = raw_t.strip().upper()
        if 'MATHEMATICS' in u or u in ('MATH','MATHS'): return 'MATHEMATICS'
        if u in abbr_map: return abbr_map[u]
        best_c, best_r = u, 0.0
        for c in tie_canon:
            r = difflib.SequenceMatcher(None, u, c).ratio()
            if r > best_r: best_c, best_r = c, r
        return best_c if best_r >= 0.85 else u
    t_parsed = []
    for tr in all_t_ik:
        raw_toks = [x.strip().upper() for x in re.split(r'[,/&;]+|\bAND\b', tr['ss'].upper()) if x.strip()]
        norm_toks = []
        for tk in raw_toks:
            tk_n = norm_sub_tok(tk)
            if tk_n not in norm_toks: norm_toks.append(tk_n)
            matched_reg = (tk_n in grouped_subs) or any(tk_n in g['codes'] or difflib.SequenceMatcher(None, tk_n, gk).ratio() >= 0.85 for gk, g in grouped_subs.items())
            if not matched_reg and tk_n:
                grouped_subs[tk_n] = {'code': 'ZIADA', 'name': f"{tk_n} (Halijasajiliwa Shuleni)", 'codes': set(), 'wk_pds': 0, 'unreg': True}
        w_t = 1.0 if len(norm_toks) == 1 else (0.5 if len(norm_toks) == 2 else (round(1.0/len(norm_toks), 2) if norm_toks else 0.0))
        t_parsed.append((norm_toks, w_t))
    fmt_n = lambda v: int(v) if float(v) == int(v) else round(float(v), 1)
    ikama_rows = []
    sum_avail, sum_req, sum_short, sum_surp = 0.0, 0, 0.0, 0.0
    for g_key, g_info in grouped_subs.items():
        avail = 0.0
        for norm_toks, w_t in t_parsed:
            if g_key in ('MATHEMATICS', 'ENGLISH'):
                if g_key in norm_toks or any(c in norm_toks for c in g_info['codes'] if c): avail += w_t
            else:
                if any(g_key == tk or (tk in g_info['codes'] and tk) or difflib.SequenceMatcher(None, g_key, tk).ratio() >= 0.85 for tk in norm_toks): avail += w_t
        if g_info.get('unreg'):
            req_t = 0
        else:
            raw_req = (g_info['wk_pds'] / float(std_pds)) if (tot_students_all > 0 and std_pds > 0) else 1.0
            req_t = int(math.floor(raw_req + 0.5))
        shortage = max(0.0, req_t - avail)
        surplus = max(0.0, avail - req_t)
        ikama_rows.append({'code': g_info['code'], 'name': g_info['name'], 'wk_pds': g_info['wk_pds'], 'avail': fmt_n(avail), 'req': req_t, 'shortage': fmt_n(shortage), 'surplus': fmt_n(surplus)})
        sum_avail += avail; sum_req += req_t; sum_short += shortage; sum_surp += surplus
    sum_avail, sum_short, sum_surp = fmt_n(sum_avail), int(math.floor(sum_short + 0.5)), int(math.floor(sum_surp + 0.5))
    conn.close()
    return render_template('ikama.html', school=school, max_stu=max_stu, std_pds=std_pds, stream_rows=stream_rows, tot_req_streams=tot_req_streams, tot_cur_streams=tot_cur_streams, tot_students_all=tot_students_all, ikama_rows=ikama_rows, sum_avail=sum_avail, sum_req=sum_req, sum_short=sum_short, sum_surp=sum_surp)


@app.route('/edu_officer', methods=['GET', 'POST'])
def edu_officer_portal():
    if 'user_id' not in session: return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('AEK', 'DSEO', 'DPEO', 'ADMIN', 'SUPER_ADMIN') for r in u_roles):
        return redirect(url_for('dashboard', msg='Zuio: Ukurasa huu ni kwa AEK, DSEO na DPEO pekee.'))
    conn = get_db()
    ensure_school_extra_cols(conn)
    conn.execute("CREATE TABLE IF NOT EXISTS edu_inspection_notes (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, officer_name TEXT, officer_role TEXT, note_text TEXT, created_at TEXT)")
    conn.commit()
    my_sch = conn.execute('SELECT * FROM schools WHERE id=?', (session.get('school_id') or 1,)).fetchone()
    ward_scope = (session.get('assigned_ward') or (my_sch['ward'] if my_sch else '') or '').strip().upper()
    counc_scope = (session.get('assigned_council') or (my_sch['council'] if my_sch else '') or (my_sch['district'] if my_sch else '') or '').strip().upper()
    officer_type = 'DSEO' if 'DSEO' in u_roles else ('DPEO' if 'DPEO' in u_roles else ('AEK' if 'AEK' in u_roles else 'ADMIN'))
    msg = request.args.get('msg', '')
    if request.method == 'POST' and request.form.get('action') == 'add_inspection_note':
        t_sid = int(request.form.get('target_school_id') or 0)
        ntxt = request.form.get('note_text', '').strip()
        if t_sid and ntxt:
            conn.execute('INSERT INTO edu_inspection_notes (school_id, officer_name, officer_role, note_text, created_at) VALUES (?,?,?,?,?)', (t_sid, session.get('full_name') or 'AFISA ELIMU', officer_type, ntxt, datetime.now().strftime('%Y-%m-%d %H:%M')))
            conn.commit()
            msg = 'Maoni yako ya ukaguzi yamehifadhiwa na kuonekana kwa Mkuu wa Shule!'
    all_schs = conn.execute('SELECT * FROM schools ORDER BY name ASC').fetchall()
    scoped_schs = []
    for s in all_schs:
        s_lvl = (s['level'] or 'O-Level').strip()
        s_ward = (s['ward'] or '').strip().upper()
        s_counc = (s['council'] or s['district'] or '').strip().upper()
        if officer_type == 'AEK':
            if not ward_scope or (ward_scope in s_ward) or (s_ward and s_ward in ward_scope): scoped_schs.append(s)
        elif officer_type == 'DSEO':
            if s_lvl != 'Primary' and (not counc_scope or s_counc == counc_scope): scoped_schs.append(s)
        elif officer_type == 'DPEO':
            if s_lvl == 'Primary' and (not counc_scope or s_counc == counc_scope): scoped_schs.append(s)
        else:
            scoped_schs.append(s)
    filter_ward = request.args.get('ward', '').strip().upper()
    if filter_ward:
        scoped_schs = [s for s in scoped_schs if (s['ward'] or '').strip().upper() == filter_ward]
    wards_avail = sorted(list(set((s['ward'] or '').strip().upper() for s in all_schs if (s['ward'] or '').strip())))
    school_cards = []
    tot_stu_all, tot_tch_all, tot_sc_app = 0, 0, 0
    for s in scoped_schs:
        s_id = s['id']
        stus = conn.execute("SELECT UPPER(COALESCE(gender,'')) AS g FROM students WHERE school_id=? AND UPPER(TRIM(COALESCE(status,'ACTIVE')))='ACTIVE'", (s_id,)).fetchall()
        boys = sum(1 for r in stus if r['g'] in ('M','ME','MALE'))
        girls = sum(1 for r in stus if r['g'] in ('F','KE','FEMALE'))
        t_cnt = conn.execute('SELECT COUNT(*) FROM teachers WHERE school_id=?', (s_id,)).fetchone()[0]
        sc_app = conn.execute("SELECT COUNT(*) FROM teacher_schemes WHERE school_id=? AND status='APPROVED'", (s_id,)).fetchone()[0]
        lp_app = conn.execute("SELECT COUNT(*) FROM teacher_lesson_plans WHERE school_id=? AND status='APPROVED'", (s_id,)).fetchone()[0]
        notes = conn.execute('SELECT * FROM edu_inspection_notes WHERE school_id=? ORDER BY id DESC LIMIT 3', (s_id,)).fetchall()
        from teacher_analytics_engine import compute_teacher_analytics
        ta_r = compute_teacher_analytics(conn, s_id, conn.execute("SELECT * FROM teacher_schemes WHERE school_id=?",(s_id,)).fetchall(), conn.execute("SELECT * FROM teacher_lesson_plans WHERE school_id=?",(s_id,)).fetchall(), conn.execute("SELECT * FROM class_journals WHERE school_id=?",(s_id,)).fetchall(), conn.execute("SELECT * FROM subject_logbooks WHERE school_id=?",(s_id,)).fetchall())
        school_cards.append({'s': s, 'boys': boys, 'girls': girls, 'tot_stu': len(stus), 't_cnt': t_cnt, 'sc_app': sc_app, 'lp_app': lp_app, 'notes': notes, 'ta_rows': ta_r})
        tot_stu_all += len(stus); tot_tch_all += t_cnt; tot_sc_app += sc_app
    conn.close()
    return render_template('edu_officer.html', school=my_sch, officer_type=officer_type, ward_scope=ward_scope, counc_scope=counc_scope, school_cards=school_cards, wards_avail=wards_avail, filter_ward=filter_ward, tot_stu_all=tot_stu_all, tot_tch_all=tot_tch_all, tot_sc_app=tot_sc_app, msg=msg)

@app.route('/syllabi_bank/template')
def download_syllabus_template():
    if 'user_id' not in session: return redirect(url_for('login'))
    import openpyxl, io
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'TIE_Syllabus'
    ws.append(['Main Competences', 'Specific Competences', 'Learning Activities', 'Suggested Teaching & Learning Methods', 'Assessment Criteria', 'Suggested Resources', 'Number of Periods'])
    ws.append(['1.0 Demonstrate mastery...', '1.1 Describe concepts...', '(a) Explain basic concepts...', 'Brainstorming: Guide students... Group discussion: ...', 'Concepts are clearly explained', 'TIE Textbook, Charts, Online resources', 12])
    bio = io.BytesIO(); wb.save(bio); bio.seek(0)
    return send_file(bio, as_attachment=True, download_name='TIE_Syllabus_Template.xlsx', mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/syllabi_bank', methods=['GET', 'POST'])
def syllabi_bank_page():
    if 'user_id' not in session: return redirect(url_for('login'))
    import openpyxl
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS custom_syllabi_bank (id INTEGER PRIMARY KEY AUTOINCREMENT, level_type TEXT, sub_code TEXT, sub_name TEXT, form_level TEXT, periods_per_week INTEGER DEFAULT 4, ppw_f12 INTEGER DEFAULT 4, ppw_f34 INTEGER DEFAULT 4, ref_book TEXT, main_comp TEXT, spec_comp TEXT, learn_act TEXT, methods TEXT, criteria TEXT, resources TEXT, periods INTEGER DEFAULT 4)")
    conn.execute("CREATE TABLE IF NOT EXISTS syllabi_period_overrides (level_type TEXT, sub_code TEXT, form_level TEXT, sub_name TEXT, ppw_f12 INTEGER DEFAULT 4, ppw_f34 INTEGER DEFAULT 4, PRIMARY KEY(level_type, sub_code, form_level))")
    for sq in ("ALTER TABLE custom_syllabi_bank ADD COLUMN ppw_f12 INTEGER DEFAULT 4", "ALTER TABLE custom_syllabi_bank ADD COLUMN ppw_f34 INTEGER DEFAULT 4"):
        try: conn.execute(sq)
        except Exception: pass
    conn.commit()
    msg = request.args.get('msg', '')
    if request.method == 'POST':
        act = request.form.get('action', '')
        lvl_t = request.form.get('level_type', 'Secondary').strip()
        s_cd = request.form.get('sub_code', '').strip().upper()
        s_nm = request.form.get('sub_name', '').strip().upper()
        f_lv = request.form.get('form_level', '').strip()
        ppw = int(request.form.get('periods_per_week') or 4); ppw_f12 = ppw; ppw_f34 = ppw
        ref_b = request.form.get('ref_book', '').strip()
        if act == 'upload_excel' and 'syllabus_file' in request.files:
            f_up = request.files['syllabus_file']
            if f_up and f_up.filename and f_up.filename.lower().endswith('.pdf'):
                from tie_syllabi_bank import parse_tie_syllabus_pdf
                pdf_rows = parse_tie_syllabus_pdf(f_up.stream, default_form=f_lv)
                for fl_r, mc, sc, la, mth, crt, res, pds in pdf_rows:
                    conn.execute("INSERT INTO custom_syllabi_bank (level_type, sub_code, sub_name, form_level, periods_per_week, ref_book, main_comp, spec_comp, learn_act, methods, criteria, resources, periods) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (lvl_t, s_cd, s_nm, fl_r, ppw, ref_b, mc, sc, la, mth, crt, res, pds))
                conn.commit(); msg = f"Kitabu cha PDF cha {s_nm} kimesomwa! Mada {len(pdf_rows)} zimehifadhiwa kwenye Hifadhi ya Mihutasari!"
            elif f_up and f_up.filename:
                wb = openpyxl.load_workbook(f_up, data_only=True); ws = wb.active; added = 0
                for idx_r, row in enumerate(ws.iter_rows(values_only=True)):
                    if idx_r == 0 or not row or not any(row): continue
                    mc = str(row[0] or '').strip(); sc = str(row[1] or '').strip(); la = str(row[2] or '').strip()
                    if not la and not sc: continue
                    mth = str(row[3] or '').strip() if len(row)>3 else ''
                    crt = str(row[4] or '').strip() if len(row)>4 else ''
                    res = str(row[5] or '').strip() if len(row)>5 else ''
                    pds = int(float(row[6] or 4)) if len(row)>6 and str(row[6] or '').strip().replace('.','').isdigit() else 4
                    conn.execute("INSERT INTO custom_syllabi_bank (level_type, sub_code, sub_name, form_level, periods_per_week, ref_book, main_comp, spec_comp, learn_act, methods, criteria, resources, periods) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (lvl_t, s_cd, s_nm, f_lv, ppw, ref_b, mc, sc, la, mth, crt, res, pds)); added += 1
                conn.commit(); msg = f"Mada {added} za {s_nm} ({f_lv}) zimehifadhiwa kwenye Hifadhi ya Mihutasari!"
        elif act == 'add_single_row':
            conn.execute("INSERT INTO custom_syllabi_bank (level_type, sub_code, sub_name, form_level, periods_per_week, ref_book, main_comp, spec_comp, learn_act, methods, criteria, resources, periods) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (lvl_t, s_cd, s_nm, f_lv, ppw, ref_b, request.form.get('main_comp','').strip(), request.form.get('spec_comp','').strip(), request.form.get('learn_act','').strip(), request.form.get('methods','').strip(), request.form.get('criteria','').strip(), request.form.get('resources','').strip(), int(request.form.get('periods') or 4)))
            conn.commit(); msg = f"Mada mpya ya {s_nm} ({f_lv}) imeongezwa!"
        elif act == 'delete_custom_syllabus':
            conn.execute("DELETE FROM custom_syllabi_bank WHERE level_type=? AND sub_code=? AND form_level=?", (lvl_t, s_cd, f_lv)); conn.commit(); msg = "Muhtasari wa ziada umefutwa!"
        elif act == 'update_syllabus_meta':
            old_fl = request.form.get('old_form_level', f_lv).strip()
            conn.execute("INSERT OR REPLACE INTO syllabi_period_overrides (level_type, sub_code, form_level, sub_name, ppw_f12, ppw_f34) VALUES (?,?,?,?,?,?)", (lvl_t, s_cd, f_lv, s_nm, ppw_f12, ppw_f34))
            conn.execute("UPDATE custom_syllabi_bank SET level_type=?, sub_name=?, form_level=?, periods_per_week=?, ppw_f12=?, ppw_f34=? WHERE level_type=? AND sub_code=? AND form_level=?", (lvl_t, s_nm, f_lv, ppw, ppw_f12, ppw_f34, request.form.get('old_level_type', lvl_t), s_cd, old_fl))
            conn.commit(); msg = f"Taarifa na vipindi ({ppw_f12}/{ppw_f34}) vya {s_nm} zimesasishwa!"
    from tie_syllabi_bank import SYLLABI_BANK
    ov_map = {(r['level_type'], r['sub_code'], r['form_level']): dict(r) for r in conn.execute("SELECT * FROM syllabi_period_overrides").fetchall()}
    bank_items = []
    sub_names_map = {'031':'PHYSICS', '060':'BUSINESS STUDIES', '037':'MATHEMATICS'}
    for (lv, cd, fl), info in sorted(SYLLABI_BANK.items()):
        ov = ov_map.get((lv, cd, fl), {}); d_p = info.get('periods_per_week', 4)
        bank_items.append({'source':'TIE 2023 (Built-in)', 'level':lv, 'code':cd, 'name':ov.get('sub_name') or sub_names_map.get(cd, cd), 'form_level':fl, 'ppw':ov.get('ppw_f12') or d_p, 'ppw_f12':ov.get('ppw_f12') or d_p, 'ppw_f34':ov.get('ppw_f34') or d_p, 'rows_cnt':len(info.get('rows',[])), 'ref_book':info.get('ref_book',''), 'rows':info.get('rows',[])})
    cust_groups = conn.execute("SELECT level_type, sub_code, MAX(sub_name) AS sub_name, form_level, MAX(periods_per_week) AS ppw, MAX(ref_book) AS ref_b, COUNT(*) AS cnt FROM custom_syllabi_bank GROUP BY level_type, sub_code, form_level ORDER BY level_type, sub_code, form_level").fetchall()
    for cg in cust_groups:
        c_rows = conn.execute("SELECT main_comp, spec_comp, learn_act, methods, criteria, resources, periods FROM custom_syllabi_bank WHERE level_type=? AND sub_code=? AND form_level=? ORDER BY id ASC", (cg['level_type'], cg['sub_code'], cg['form_level'])).fetchall()
        bank_items.append({'source':'Uploaded (Custom)', 'level':cg['level_type'], 'code':cg['sub_code'], 'name':cg['sub_name'], 'form_level':cg['form_level'], 'ppw':cg['ppw'], 'ppw_f12':cg['ppw'], 'ppw_f34':cg['ppw'], 'rows_cnt':cg['cnt'], 'ref_book':cg['ref_b'], 'rows':[tuple(r) for r in c_rows]})
    my_sch = conn.execute('SELECT * FROM schools WHERE id=?', (session.get('school_id') or 1,)).fetchone()
    conn.close()
    return render_template('syllabi_bank.html', school=my_sch, bank_items=bank_items, msg=msg)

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

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
