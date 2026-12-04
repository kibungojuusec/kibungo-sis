# ==============================================================================
# SEHEMU YA 1: MAKTABA MUHIMU (IMPORTS) NA KUWASHA MFUMO
# ==============================================================================
from flask import Flask, render_template, request, redirect, url_for, session, send_file, jsonify
import sqlite3
import io
import math
#import pandas as pd
import os
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
try:
    from mtaa import tanzania
except ImportError:
    tanzania = None

app = Flask(__name__)
from datetime import timedelta
app.permanent_session_lifetime = timedelta(minutes=15)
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

app.secret_key = 'kibungo_juu_secret_key_2026'
import gzip
from flask import request as _req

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
            "CREATE INDEX IF NOT EXISTS idx_stusub_lookup ON student_subjects(student_id, subject_id)",
            "CREATE INDEX IF NOT EXISTS idx_users_school ON users(school_id, username)"
        ]:
            try:
                conn.execute(idx_sql)
            except Exception:
                pass
        conn.commit()
        conn.close()
    except Exception:
        pass

optimize_database()
def init_advanced_exam_tables():
    try:
        db_target = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kibungo_school.db')
        conn = sqlite3.connect(db_target, timeout=30)
        conn.execute('''CREATE TABLE IF NOT EXISTS exam_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_id INTEGER,
            exam_id INTEGER,
            student_id INTEGER,
            candidate_no TEXT,
            sn INTEGER,
            UNIQUE(exam_id, student_id)
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS grade_remarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_id INTEGER,
            exam_id INTEGER,
            form_level TEXT,
            grade_letter TEXT,
            class_teacher_remark TEXT DEFAULT '',
            head_teacher_remark TEXT DEFAULT '',
            UNIQUE(school_id, exam_id, form_level, grade_letter)
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS character_assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_id INTEGER,
            exam_id INTEGER,
            student_id INTEGER,
            c901 TEXT DEFAULT 'B', c902 TEXT DEFAULT 'B', c903 TEXT DEFAULT 'B',
            c904 TEXT DEFAULT 'B', c905 TEXT DEFAULT 'B', c906 TEXT DEFAULT 'B',
            c907 TEXT DEFAULT 'B', c908 TEXT DEFAULT 'B', c909 TEXT DEFAULT 'B',
            c910 TEXT DEFAULT 'B', c911 TEXT DEFAULT 'B',
            UNIQUE(school_id, exam_id, student_id)
        )''')
        try:
            conn.execute("ALTER TABLE students ADD COLUMN admission_year INTEGER DEFAULT 2026")
        except Exception:
            pass
        conn.execute("UPDATE students SET admission_year=2026 WHERE admission_year IS NULL")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cand_exam ON exam_candidates(exam_id, student_id)")
        for sql_dt in [
            "ALTER TABLE grade_remarks ADD COLUMN closing_date TEXT DEFAULT ''",
            "ALTER TABLE grade_remarks ADD COLUMN opening_date TEXT DEFAULT ''"
        ]:
            try:
                conn.execute(sql_dt)
            except Exception:
                pass

        conn.commit()
        conn.close()
    except Exception:
        pass

init_advanced_exam_tables()

@app.after_request
def compress_response(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0, private'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'

    if (response.status_code < 200 or response.status_code >= 300 or
        'Content-Encoding' in response.headers or
        'gzip' not in _req.headers.get('Accept-Encoding', '').lower()):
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
    ('011', 'CIVICS', 'CORE'),
    ('012', 'HISTORY', 'CORE'),
    ('013', 'GEOGRAPHY', 'CORE'),
    ('021', 'KISWAHILI', 'CORE'),
    ('022', 'ENGLISH LANGUAGE', 'CORE'),
    ('024', 'LITERATURE IN ENGLISH', 'ELECTIVE'),
    ('031', 'PHYSICS', 'SCIENCE'),
    ('032', 'CHEMISTRY', 'SCIENCE'),
    ('033', 'BIOLOGY', 'CORE'),
    ('041', 'BASIC MATHEMATICS', 'CORE'),
    ('042', 'ADDITIONAL MATHEMATICS', 'ELECTIVE'),
    ('061', 'COMMERCE', 'BUSINESS'),
    ('062', 'BOOK KEEPING', 'BUSINESS'),
    ('034', 'AGRICULTURAL SCIENCE', 'ELECTIVE'),
    ('036', 'INFORMATION AND COMPUTER STUDIES', 'ELECTIVE'),
    ('014', 'BIBLE KNOWLEDGE', 'RELIGIOUS'),
    ('015', 'ELIMU YA DINI YA KIISLAMU', 'RELIGIOUS')
]


# ==============================================================================
# SEHEMU YA 2: KANZIDATA (DATABASE SETUP)
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'kibungo_school.db')
class PgRow(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class PgCursorWrapper:
    def __init__(self, cur):
        self._cur = cur

    def fetchone(self):
        row = self._cur.fetchone()
        return PgRow(row) if row is not None else None

    def fetchall(self):
        return [PgRow(r) for r in self._cur.fetchall()]

    @property
    def lastrowid(self):
        try:
            row = self._cur.fetchone()
            return list(row.values())[0] if row else None
        except Exception:
            return None
class PgConnWrapper:
    def __init__(self, pg_conn):
        self._conn = pg_conn
        self._lastrowid = None

    def cursor(self):
        return self

    @property
    def lastrowid(self):
        return self._lastrowid

    def _translate_sql(self, sql):
        import re
        s = sql.strip()
        if not s or s.upper().startswith("PRAGMA"):
            return None
        s = re.sub(r'INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT', 'SERIAL PRIMARY KEY', s, flags=re.IGNORECASE)
        s = re.sub(r'INSERT\s+OR\s+IGNORE\s+INTO', 'INSERT INTO', s, flags=re.IGNORECASE)
        if 'INSERT INTO' in s.upper() and 'OR IGNORE' in sql.upper() and 'ON CONFLICT' not in s.upper():
            s = s.rstrip(';') + ' ON CONFLICT DO NOTHING'
        s = re.sub(r'ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+(?!IF\s+NOT\s+EXISTS)', r'ALTER TABLE \1 ADD COLUMN IF NOT EXISTS ', s, flags=re.IGNORECASE)
        s = s.replace('?', '%s')
        if s.upper().startswith('INSERT INTO') and 'RETURNING' not in s.upper() and 'ON CONFLICT' not in s.upper():
            s = s.rstrip(';') + ' RETURNING id'
        return s

    def execute(self, sql, params=()):
        import psycopg2.extras
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        q = self._translate_sql(sql)
        if q is None:
            return PgCursorWrapper(cur)
        try:
            cur.execute(q, tuple(params) if params else ())
        except Exception as e:
            if 'RETURNING id' in q:
                self._conn.rollback()
                q_no_ret = q.replace(' RETURNING id', '')
                cur.execute(q_no_ret, tuple(params) if params else ())
            else:
                self._conn.rollback()
                raise e
        if q.upper().startswith('INSERT INTO') and 'RETURNING id' in q:
            try:
                row = cur.fetchone()
                self._lastrowid = list(row.values())[0] if row else None
            except Exception:
                self._lastrowid = None
        w = PgCursorWrapper(cur)
        w._cached_lastrowid = self._lastrowid
        return w

    def executescript(self, script_sql):
        for stmt in script_sql.split(';'):
            if stmt.strip():
                self.execute(stmt)
                
    def executemany(self, sql, seq_of_params):
        for params in seq_of_params:
            self.execute(sql, params)
            

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()



def get_db():
    db_url = os.environ.get('DATABASE_URL', '').strip()
    if db_url:
        import psycopg2
        if db_url.startswith('postgres://'):
            db_url = db_url.replace('postgres://', 'postgresql://', 1)
        pg_c = psycopg2.connect(db_url)
        return PgConnWrapper(pg_c)
    conn = sqlite3.connect('kibungo_school.db')
    conn.row_factory = sqlite3.Row
    return conn

def get_user_scope(conn, sid):
    raw_role = str(session.get('role', 'ADMIN')).upper()
    roles = [r.strip() for r in raw_role.split(',') if r.strip()] or ['ADMIN']
    uid = session.get('user_id')
    u_row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    tid = u_row['teacher_id'] if (u_row and 'teacher_id' in u_row.keys() and u_row['teacher_id']) else 0
    if not tid and u_row:
        t_match = conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(full_name)=UPPER(?)", (sid, u_row['full_name'])).fetchone()
        if t_match: tid = t_match['id']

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
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL, reg_number TEXT, level TEXT DEFAULT 'O-Level',
                    region TEXT DEFAULT 'MOROGORO', district TEXT DEFAULT 'MOROGORO DC',
                    division TEXT DEFAULT '', ward TEXT DEFAULT 'KIBUNGO JUU',
                    latitude REAL DEFAULT -6.8235, longitude REAL DEFAULT 37.6612)''')

    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    username TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
                    full_name TEXT NOT NULL, role TEXT NOT NULL, status TEXT DEFAULT 'Active')''')

    c.execute('''CREATE TABLE IF NOT EXISTS subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    code TEXT NOT NULL, name TEXT NOT NULL, category TEXT DEFAULT 'CORE')''')

    c.execute('''CREATE TABLE IF NOT EXISTS school_locations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    region TEXT, district TEXT, division TEXT, ward TEXT,
                    village TEXT NOT NULL, sub_village TEXT NOT NULL,
                    latitude REAL DEFAULT 0.0, longitude REAL DEFAULT 0.0, distance_km REAL DEFAULT 0.0)''')

    c.execute('''CREATE TABLE IF NOT EXISTS school_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    setting_type TEXT NOT NULL, value TEXT NOT NULL)''')

    c.execute('''CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    reg_no TEXT UNIQUE NOT NULL, prems_number TEXT DEFAULT '',
                    first_name TEXT DEFAULT '', middle_name TEXT DEFAULT '', last_name TEXT DEFAULT '',
                    full_name TEXT NOT NULL, gender TEXT NOT NULL, dob TEXT DEFAULT '',
                    umri TEXT DEFAULT '', birth_cert_no TEXT DEFAULT '', place_of_birth TEXT DEFAULT '',
                    form_level TEXT DEFAULT 'HAJAPANGIWA', stream TEXT DEFAULT '-',
                    combination TEXT DEFAULT 'GENERAL', is_repeater TEXT DEFAULT 'HAPANA',
                    orphan_status TEXT DEFAULT 'HAPANA', region TEXT DEFAULT '',
                    district TEXT DEFAULT '', ward TEXT DEFAULT '', village TEXT DEFAULT '',
                    sub_village TEXT DEFAULT '', distance_km REAL DEFAULT 0.0,
                    home_address TEXT DEFAULT '', parent_name TEXT DEFAULT '',
                    parent_phone TEXT DEFAULT '', transfer_from TEXT DEFAULT '', status TEXT DEFAULT 'ACTIVE')''')

    c.execute('''CREATE TABLE IF NOT EXISTS student_subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER, subject_id INTEGER)''')

    c.execute('''CREATE TABLE IF NOT EXISTS teachers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    nin TEXT UNIQUE, full_name TEXT NOT NULL, gender TEXT NOT NULL,
                    email TEXT DEFAULT '', phone TEXT DEFAULT '', subject TEXT DEFAULT '',
                    employment_type TEXT DEFAULT 'PERMANENT', roles TEXT DEFAULT 'SUBJECT TEACHER',
                    status TEXT DEFAULT 'VERIFIED')''')

    c.execute('''CREATE TABLE IF NOT EXISTS class_teachers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    teacher_id INTEGER, form_level TEXT NOT NULL, stream TEXT NOT NULL)''')

    c.execute('''CREATE TABLE IF NOT EXISTS teacher_subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                    teacher_id INTEGER, subject_id INTEGER, form_level TEXT NOT NULL, stream TEXT NOT NULL)''')

    if c.execute("SELECT COUNT(*) FROM schools").fetchone()[0] == 0:
        c.execute("""INSERT INTO schools (name, reg_number, level, region, district, ward)
                     VALUES ('KIBUNGO JUU SECONDARY SCHOOL', 'S.0001', 'O-Level', 'MOROGORO', 'MOROGORO DC', 'KIBUNGO JUU')""")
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
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(R * c, 2)

init_db()
# ==============================================================================
# SEHEMU YA 3: LOGIN, LOGOUT NA DASHBOARD
# ==============================================================================
@app.route('/')
def landing_page():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    conn = get_db()
    try:
        schools_cnt = conn.execute("SELECT COUNT(*) AS c FROM schools").fetchone()['c']
        students_cnt = conn.execute("SELECT COUNT(*) AS c FROM students WHERE status='ACTIVE'").fetchone()['c']
    except Exception:
        schools_cnt, students_cnt = 1, 0
    conn.close()
    return render_template('landing.html', schools_cnt=schools_cnt, students_cnt=students_cnt)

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
                conn.execute("UPDATE users SET password=?, must_change_password=1 WHERE id=?",
                             (generate_password_hash('1234'), u['id']))
                conn.commit()
                msg = f"Neno la siri la '{u['username']}' limerudishwa kuwa default (1234). Ingia sasa ili ubadilishe!"
            else:
                err = "Jina la mtumiaji (Username) halikupatikana kwenye mfumo!"
        else:
            pwd = request.form.get('password', '')
            u = conn.execute("SELECT * FROM users WHERE LOWER(username)=LOWER(?)", (uname,)).fetchone()
            if u and (check_password_hash(u['password'], pwd) or u['password'] == pwd):
                session.clear()
                session['user_id'] = u['id']
                session['school_id'] = u['school_id']
                session['username'] = u['username']
                session['role'] = u['role']
                if u['must_change_password'] == 1 or pwd == '1234':
                    session['force_pwd_change'] = True
                    conn.close()
                    return redirect(url_for('force_change_password'))
                conn.close()
                return redirect(url_for('dashboard'))
            else:
                err = "Jina la mtumiaji au neno la siri si sahihi!"
    conn.close()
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
            conn.execute("UPDATE users SET password=?, must_change_password=0 WHERE id=?",
                         (generate_password_hash(new_p), session['user_id']))
            conn.commit()
            conn.close()
            session.pop('force_pwd_change', None)
            return redirect(url_for('dashboard'))
    return render_template('force_change_password.html', err=err)

@app.route('/set_lang/<lang>')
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
    open_paths = ('/login', '/logout', '/force_change_password', '/static/')
    if any(request.path.startswith(p) for p in open_paths):
        return
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session.get('force_pwd_change'):
        return redirect(url_for('force_change_password'))


def ensure_admission_columns(conn):
    new_cols = [
        ("prems_number", "TEXT DEFAULT ''"),
        ("primary_school", "TEXT DEFAULT ''"),
        ("date_admitted", "TEXT DEFAULT ''"),
        ("parent_education", "TEXT DEFAULT ''"),
        ("parent_occupation", "TEXT DEFAULT ''"),
        ("disability_status", "TEXT DEFAULT 'HAPANA'"),
        ("sponsor_org", "TEXT DEFAULT ''"),
        ("f1_status", "TEXT DEFAULT ''"),
        ("f2_status", "TEXT DEFAULT ''"),
        ("f3_status", "TEXT DEFAULT ''"),
        ("f4_status", "TEXT DEFAULT ''"),
        ("admission_remarks", "TEXT DEFAULT ''")
    ]
    for col_n, col_def in new_cols:
        try:
            conn.execute(f"ALTER TABLE students ADD COLUMN {col_n} {col_def}")
            conn.commit()
        except Exception:
            try:
                conn._conn.rollback()
            except Exception:
                pass
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sis_form_one_pool (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_id INTEGER,
            prems_number TEXT,
            full_name TEXT,
            gender TEXT,
            dob TEXT,
            primary_school TEXT,
            parent_name TEXT,
            parent_phone TEXT,
            village TEXT,
            sub_village TEXT,
            admission_year INTEGER,
            is_admitted INTEGER DEFAULT 0
        )
    """)
    conn.commit()

def run_student_promotion(conn, sid, target_year, specific_student_id=None):
    if specific_student_id:
        rows = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (specific_student_id, sid)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM students WHERE school_id=? AND status='ACTIVE'", (sid,)).fetchall()
    count = 0
    for s in rows:
        if (s['status'] or '').upper() != 'ACTIVE':
            continue
        lvl = (s['form_level'] or '').strip()
        f1, f2, f3, f4 = (s['f1_status'] or ''), (s['f2_status'] or ''), (s['f3_status'] or ''), (s['f4_status'] or '')
        rem = s['admission_remarks'] or ''
        new_lvl, new_status = lvl, 'ACTIVE'
        if lvl == 'Form One':
            f1, f2, new_lvl = 'ATTENDED', 'ACTIVE', 'Form Two'
        elif lvl == 'Form Two':
            f2, f3, new_lvl = 'ATTENDED', 'ACTIVE', 'Form Three'
        elif lvl == 'Form Three':
            f3, f4, new_lvl = 'ATTENDED', 'ACTIVE', 'Form Four'
        elif lvl == 'Form Four':
            f4, new_lvl, new_status = 'COMPLETED', 'COMPLETED', 'COMPLETED'
            rem = f"Amemaliza Kidato cha Nne (Completed) mwaka {target_year}"
        else:
            continue
        conn.execute("UPDATE students SET form_level=?, status=?, f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?", (new_lvl, new_status, f1, f2, f3, f4, rem, s['id'], sid))
        count += 1
    conn.commit()
    return count
def demote_student_repeater(conn, sid, student_id, reason=''):
    s = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (student_id, sid)).fetchone()
    if not s:
        return False
    lvl = (s['form_level'] or '').strip()
    f1, f2, f3, f4 = (s['f1_status'] or ''), (s['f2_status'] or ''), (s['f3_status'] or ''), (s['f4_status'] or '')
    if lvl == 'Form Two':
        new_lvl, f1, f2 = 'Form One', 'ACTIVE', ''
    elif lvl == 'Form Three':
        new_lvl, f2, f3 = 'Form Two', 'ACTIVE', ''
    elif lvl == 'Form Four':
        new_lvl, f3, f4 = 'Form Three', 'ACTIVE', ''
    elif lvl == 'COMPLETED':
        new_lvl, f4 = 'Form Four', 'ACTIVE'
    else:
        new_lvl, f1 = 'Form One', 'ACTIVE'
    rem = f"Amerudia kidato ({new_lvl}) - Repeater. {reason}".strip()
    conn.execute("UPDATE students SET form_level=?, status='ACTIVE', is_repeater='NDIYO', f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?", (new_lvl, f1, f2, f3, f4, rem, student_id, sid))
    conn.commit()
    return True

# ==============================================================================
# SECTION: SHULE - KUPANDISHA VIDATO & KUKAMILISHA FORM FOUR JANUARI
# ==============================================================================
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
            # 1. Waliomaliza Form Four mwaka uliopita (F4=ATTENDED & Remarks=ACTIVE) wawe COMPLETED Januari
            conn.execute("""
                UPDATE students
                SET form_level='COMPLETED', status='COMPLETED', admission_remarks='COMPLETED'
                WHERE school_id=? AND form_level='Form Four' AND UPPER(COALESCE(f4_status,''))='ATTENDED'
            """, (sid,))
            # 2. Pandisha vidato vingine (Form 1 -> 2 -> 3 -> 4)
            run_student_promotion(conn, sid, now.year)
            conn.execute("UPDATE school_settings SET value=? WHERE school_id=? AND setting_type='LAST_AUTO_PROMOTE_YEAR'", (cur_yr, sid))
            conn.commit()


# ==============================================================================
# SECTION: STUDENT PROFILE (PICHA + TAARIFA ZOTE + HARIRI BILA JINA/ADM/PREMS)
# ==============================================================================
@app.route('/student_profile/<int:stu_id>', methods=['GET', 'POST'])
def student_profile(stu_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    stu = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (stu_id, sid)).fetchone()
    if not stu:
        conn.close()
        return redirect(url_for('admission_book'))

    msg = ''
    if request.method == 'POST':
        act = request.form.get('action', '')
        if act == 'update_student_profile':
            # Kumbuka: full_name, reg_no, na prems_number HAZIBADILISHWI hapa (zimefungwa)
            def keep_or_val(field_name, upper_case=False, fallback=''):
                v = request.form.get(field_name, '').strip()
                if not v:
                    old_v = stu[field_name] if field_name in stu.keys() and stu[field_name] is not None else fallback
                    return str(old_v).strip()
                return v.upper() if upper_case else v

            # Shughulikia kupakia picha mpya (Upload Photo) au URL ya picha
            new_photo = stu['photo_url'] if 'photo_url' in stu.keys() and stu['photo_url'] else ''
            photo_file = request.files.get('photo_file')
            if photo_file and photo_file.filename:
                import os
                from werkzeug.utils import secure_filename
                up_dir = os.path.join('static', 'uploads', 'students')
                os.makedirs(up_dir, exist_ok=True)
                ext = os.path.splitext(secure_filename(photo_file.filename))[1].lower() or '.jpg'
                fname_safe = f"stu_{sid}_{stu_id}_{int(datetime.now().timestamp())}{ext}"
                save_path = os.path.join(up_dir, fname_safe)
                photo_file.save(save_path)
                new_photo = f"/static/uploads/students/{fname_safe}"
            elif request.form.get('photo_url_input', '').strip():
                new_photo = request.form.get('photo_url_input', '').strip()

            conn.execute("""
                UPDATE students SET
                    photo_url=?, date_admitted=?, gender=?, dob=?, place_of_birth=?,
                    birth_cert_no=?, primary_school=?, form_level=?, stream=?,
                    parent_name=?, parent_nida=?, parent_phone=?, parent_education=?,
                    parent_occupation=?, village=?, sub_village=?, weight_kg=?,
                    height_cm=?, distance_km=?, orphan_status=?, disability_status=?,
                    sponsor_org=?, transfer_from=?, status=?, admission_remarks=?
                WHERE id=? AND school_id=?
            """, (
                new_photo,
                keep_or_val('date_admitted', False),
                keep_or_val('gender', True, 'ME'),
                keep_or_val('dob', False),
                keep_or_val('place_of_birth', True),
                keep_or_val('birth_cert_no', True),
                keep_or_val('primary_school', True),
                keep_or_val('form_level', False, 'Form One'),
                keep_or_val('stream', True, 'A'),
                keep_or_val('parent_name', True),
                keep_or_val('parent_nida', True),
                keep_or_val('parent_phone', False),
                keep_or_val('parent_education', False),
                keep_or_val('parent_occupation', True),
                keep_or_val('village', True),
                keep_or_val('sub_village', True),
                keep_or_val('weight_kg', False),
                keep_or_val('height_cm', False),
                keep_or_val('distance_km', False),
                keep_or_val('orphan_status', False, 'HAPANA'),
                keep_or_val('disability_status', False, 'HAPANA'),
                keep_or_val('sponsor_org', True),
                keep_or_val('transfer_from', True),
                keep_or_val('status', True, 'ACTIVE'),
                keep_or_val('admission_remarks', False),
                stu_id, sid
            ))
            conn.commit()
            stu = conn.execute("SELECT * FROM students WHERE id=? AND school_id=?", (stu_id, sid)).fetchone()
            msg = "✅ Taarifa za Profile na picha vimesasishwa kikamilifu!"

    conn.close()
    return render_template('student_profile.html', school=school, s=stu, msg=msg)

@app.route('/admission_book/download_excel')
def download_admission_excel():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip().upper() for r in str(session.get('role', '')).split(',')]
    if not any(r in ('ADMIN', 'HEAD', 'SUPER_ADMIN') for r in u_roles):
        return redirect(url_for('dashboard'))

    conn = get_db()
    sid = session['school_id']
    ensure_admission_columns(conn)
    sel_year = request.args.get('year', 'ALL')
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

    rows = conn.execute(query, tuple(params)).fetchall()
    conn.close()
    headers = [
        "SN", "ADM NO", "PREMS NO", "TAREHE YA KUPOKELEWA", "JINA LA MWANAFUNZI", "JINSI",
        "TAREHE YA KUZALIWA", "MAHALI ALIPOZALIWA", "SHULE YA MSINGI ALIYOHITIMU",
        "JINA LA MZAZI", "SIMU YA MZAZI", "ELIMU YA MZAZI", "KAZI YA MZAZI",
        "KIJIJI", "KITONGOJI", "YATIMA", "ULEMAVU", "SHIRIKA LINALOFADHILI",
        "F1", "F2", "F3", "F4", "HALI YA SASA", "MAELEZO (REMARKS)"
    ]
    data_rows = []
    for idx, s in enumerate(rows, start=1):
        data_rows.append([
            idx, s['reg_no'] or '', s['prems_number'] or '', s['date_admitted'] or '',
            s['full_name'] or '', s['gender'] or '', s['dob'] or '', s['place_of_birth'] or '',
            s['primary_school'] or '', s['parent_name'] or '', s['parent_phone'] or '',
            s['parent_education'] or '', s['parent_occupation'] or '', s['village'] or '',
            s['sub_village'] or '', s['orphan_status'] or 'HAPANA', s['disability_status'] or 'HAPANA',
            s['sponsor_org'] or '', s['f1_status'] or '', s['f2_status'] or '',
            s['f3_status'] or '', s['f4_status'] or '', s['status'] or 'ACTIVE',
            s['admission_remarks'] or ''
        ])
    if not data_rows:
        data_rows = [[1, "KBJ/S0001/2026", "202600001", "2026-01-12", "MFANO WA MWANAFUNZI", "ME", "2012-05-10", "KIBUNGO", "KIBUNGO P/S", "MZAZI MFANO", "0712000000", "Msingi", "MKULIMA", "KIBUNGO", "KIZABI", "HAPANA", "HAPANA", "", "ACTIVE", "", "", "", "ACTIVE", "Amesajiliwa Form One (2026)"]]

    excel_io = build_styled_excel(headers, data_rows, sheet_name="Admission_Book", unlock_from_col=1)
    return send_file(excel_io, as_attachment=True, download_name="Student_Admission_Book.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route('/admission_book/download_template')
def download_admission_template():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    mode = request.args.get('mode', 'book').strip().lower()
    if mode == 'sis':
        headers = [
            'PREMS NO', 'JINA LA MWANAFUNZI', 'JINSI', 'TAREHE YA KUZALIWA',
            'SHULE YA MSINGI ALIYOHITIMU', 'JINA LA MZAZI', 'SIMU YA MZAZI',
            'KIJIJI', 'KITONGOJI', 'MWAKA'
        ]
        sample_rows = [
            ['2026100201', 'JUMA HASSAN MWALIMU', 'ME', '2012-04-15', 'KIBUNGO P/S', 'HASSAN MWALIMU', '0712345678', 'KIBUNGO', 'KIBUNGO JUU', '2026']
        ]
        fname = "SIS_Form_One_Selection_Template.xlsx"
    else:
        headers = [
            'ADM NO', 'PREMS NO', 'TAREHE YA KUPOKELEWA', 'JINA LA MWANAFUNZI', 'JINSI',
            'TAREHE YA KUZALIWA', 'MAHALI ALIPOZALIWA', 'SHULE YA MSINGI', 'KIDATO',
            'MKONDO', 'MWAKA', 'SHULE ALIYOTOKA', 'JINA LA MZAZI', 'SIMU YA MZAZI',
            'ELIMU YA MZAZI', 'KAZI YA MZAZI', 'KIJIJI', 'KITONGOJI',
            'UZITO (KG)', 'UREFU (CM)', 'UMBALI (KM)',
            'YATIMA', 'ULEMAVU', 'SHIRIKA', 'REMARKS'
        ]
        sample_rows = [
            [
                'S2878/0001/2026', '2026100201', '2026-01-12', 'ASHA SALUM MOHAMED', 'KE',
                '2011-08-20', 'MOROGORO', 'KIBUNGO P/S', 'Form Three',
                'A', '2026', '', 'SALUM MOHAMED', '0783112233',
                'Msingi', 'MKULIMA', 'KIBUNGO', 'KIBUNGO JUU',
                '50', '158', '',
                'HAPANA', 'HAPANA', '', 'Amesajiliwa Form Three (2026)'
            ]
        ]
        fname = "Admission_Book_Bulk_Template.xlsx"

    excel_io = build_styled_excel(headers, sample_rows, sheet_name="Admission_Template", unlock_from_col=1)
    return send_file(
        excel_io,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=fname
    )
# ==============================================================================
# SECTION: ADMITTED STUDENTS (MIAKA YOTE) -> INAVUTA KUTOKA ADMISSION BOOK DB
# ==============================================================================
@app.route('/admitted_students')
def admitted_students():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    sel_year = request.args.get('year', 'ALL')
    sel_form = request.args.get('form_filter', 'ALL')

    query = "SELECT * FROM students WHERE school_id=?"
    params = [sid]
    if sel_year and sel_year != 'ALL':
        query += " AND CAST(COALESCE(admission_year, 2026) AS TEXT)=?"
        params.append(sel_year)
    if sel_form and sel_form != 'ALL':
        query += " AND form_level=?"
        params.append(sel_form)
    query += " ORDER BY admission_year DESC, reg_no ASC"

    students_list = conn.execute(query, tuple(params)).fetchall()
    years_rows = conn.execute(
        "SELECT DISTINCT COALESCE(admission_year, 2026) AS y FROM students WHERE school_id=? ORDER BY y DESC",
        (sid,)
    ).fetchall()
    conn.close()
    return render_template(
        'admitted_students.html',
        school=school,
        students=students_list,
        sel_year=sel_year,
        sel_form=sel_form,
        years=[str(r['y']) for r in years_rows] or [str(datetime.now().year)]
    )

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
        from werkzeug.security import check_password_hash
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
    import json
    default_labels = {
        'ATTENDED': 'ATTENDED',
        'ACTIVE': 'ACTIVE',
        'TRANSFERRED': 'TRANSFERRED',
        'DROPPED': 'DROPPED',
        'DECEASED': 'DECEASED',
        'COMPLETED': 'COMPLETED',
        'AMEHAMIA': 'AMEHAMIA'
    }
    lbl_row = conn.execute(
        "SELECT value FROM school_settings WHERE school_id=? AND setting_type='ADM_STATUS_LABELS'",
        (sid,)
    ).fetchone()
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
        if fl == 'Form One':
            return (st, '', '', '')
        if fl == 'Form Two':
            return ('ATTENDED', st, '', '')
        if fl == 'Form Three':
            return ('ATTENDED', 'ATTENDED', st, '')
        if fl == 'Form Four':
            return ('ATTENDED', 'ATTENDED', 'ATTENDED', st)
        if fl == 'COMPLETED':
            return ('ATTENDED', 'ATTENDED', 'ATTENDED', 'COMPLETED')
        return (st, '', '', '')
    # Sahihisha vidato vilivyoandikwa FORM 4 / F3 / n.k. na ujaze ATTENDED kwa F1-F3
    bad_rows = conn.execute("SELECT id, form_level, status, f1_status, f2_status, f3_status FROM students WHERE school_id=?", (sid,)).fetchall()
    for br in bad_rows:
        norm_fl = normalize_form_lvl(br['form_level'])
        f1_n, f2_n, f3_n, f4_n = compute_f1_f4_statuses(norm_fl, br['status'] or 'ACTIVE')
        if br['form_level'] != norm_fl or (norm_fl in ('Form Two', 'Form Three', 'Form Four') and not br['f1_status']):
            conn.execute("UPDATE students SET form_level=?, f1_status=?, f2_status=?, f3_status=?, f4_status=? WHERE id=?",
                         (norm_fl, f1_n, f2_n, f3_n, f4_n, br['id']))
    conn.commit()

    if request.method == 'POST':
        act = request.form.get('action', '')
        # ======================================================================
        # SECTION 4: KUHIFADHI LEBO ZA HALI ZILIZOBADILISHWA NA MKUU
        # ======================================================================
        if act == 'save_status_labels':
            head_pwd = request.form.get('head_password', '').strip()
            if not verify_head_password(head_pwd):
                msg = "🔒 KOSA: Password ya Mkuu wa Shule si sahihi! Mabadiliko ya lebo hayajahifadhiwa."
            else:
                new_lbls = {}
                for k_name in default_labels.keys():
                    v_in = request.form.get(f'lbl_{k_name}', '').strip().upper()
                    new_lbls[k_name] = v_in if v_in else default_labels[k_name]
                lbl_json = json.dumps(new_lbls)
                if lbl_row:
                    conn.execute("UPDATE school_settings SET value=? WHERE school_id=? AND setting_type='ADM_STATUS_LABELS'", (lbl_json, sid))
                else:
                    conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?, 'ADM_STATUS_LABELS', ?)", (sid, lbl_json))
                conn.commit()
                status_labels = new_lbls
                msg = "✅ Lebo za hali (Status Labels) zimesasishwa na kufungwa (Locked)!"

        # ======================================================================
        # SECTION 5: USAJILI WA MWANAFUNZI MMOJA (PAMOJA NA CHETI & NIDA)
        # ======================================================================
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
            dist_km = request.form.get('distance_km', '').strip() or lookup_location_distance(village, sub_village)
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
                msg = f"✅ Mwanafunzi {full_name} ({reg_no}) amesajiliwa kwenye {form_lvl}!"
            except Exception as e:
                msg = f"⚠️ Hitilafu imetoke: {str(e)}"

        elif act == 'delete_selected' and session.get('role') in ['ADMIN', 'HEAD']:
            ids = request.form.getlist('selected_ids')
            if ids:
                ph = ','.join(['?'] * len(ids))
                conn.execute(f"DELETE FROM students WHERE school_id=? AND id IN ({ph})", [sid] + ids)
                conn.commit()
                msg = f"🗑️ Wanafunzi {len(ids)} wamefutwa kwenye Admission Book."
            else:
                msg = "⚠️ Tafadhali chagua angalau mwanafunzi mmoja (weka tiki kwenye checkbox)."
        elif act == 'bulk_fix_adm_no':
            head_pwd = request.form.get('head_password', '').strip()
            if not verify_head_password(head_pwd):
                msg = "🔒 KOSA: Password ya Mkuu wa Shule si sahihi! Marekebisho ya ADM NO yamesitishwa."
            else:
                prefix = request.form.get('adm_prefix', '').strip().upper().rstrip('/')
                suffix = request.form.get('adm_suffix', '').strip().upper().lstrip('/')
                start_num = int(request.form.get('adm_start_num') or 1)
                digits_len = int(request.form.get('adm_digits') or 4)
                sort_by = request.form.get('adm_sort_by', 'NAME').strip().upper()
                ids = [x for x in request.form.getlist('selected_ids') if str(x).strip()]
                f_filter = request.form.get('filter_form', 'ALL').strip()
                y_filter = request.form.get('filter_year', 'ALL').strip()

                if ids:
                    ph = ','.join(['?'] * len(ids))
                    q_fix = f"SELECT id, full_name, reg_no FROM students WHERE school_id=? AND id IN ({ph})"
                    p_fix = [sid] + ids
                elif f_filter and f_filter != 'ALL':
                    q_fix = "SELECT id, full_name, reg_no FROM students WHERE school_id=? AND form_level=?"
                    p_fix = [sid, f_filter]
                    if y_filter and y_filter != 'ALL':
                        q_fix += " AND CAST(COALESCE(admission_year, 2026) AS TEXT)=?"
                        p_fix.append(y_filter)
                else:
                    q_fix = ""
                    p_fix = []
                    msg = "⚠️ Chagua Kidato kwenye kichujio (mf. Form One) au weka tiki kwenye checkbox kwanza!"

                if q_fix:
                    q_fix += " ORDER BY full_name ASC" if sort_by == 'NAME' else " ORDER BY id ASC"
                    rows_fix = conn.execute(q_fix, tuple(p_fix)).fetchall()
                    cur_n = start_num
                    for rw in rows_fix:
                        num_str = str(cur_n).zfill(digits_len)
                        new_reg = f"{prefix}/{num_str}/{suffix}" if suffix else f"{prefix}/{num_str}"
                        conn.execute("UPDATE students SET reg_no=? WHERE id=? AND school_id=?", (new_reg, rw['id'], sid))
                        cur_n += 1
                    conn.commit()
                    msg = f"✅ Namba za Usajili (ADM NO) za wanafunzi {len(rows_fix)} zimerekebishwa kuwa {prefix}/{str(start_num).zfill(digits_len)}/{suffix}!"

       
        elif act == 'update_full_student' and session.get('role') in ['ADMIN', 'HEAD']:
            stu_id = request.form.get('student_id')
            conn.execute("""
                UPDATE students SET
                    reg_no=?, prems_number=?, date_admitted=?, full_name=?, gender=?,
                    dob=?, place_of_birth=?, primary_school=?, form_level=?, stream=?,
                    parent_name=?, parent_phone=?, parent_education=?, parent_occupation=?,
                    village=?, sub_village=?, orphan_status=?, disability_status=?,
                    sponsor_org=?, status=?, admission_remarks=?
                WHERE id=? AND school_id=?
            """, (
                request.form.get('reg_no', '').strip().upper(),
                request.form.get('prems_number', '').strip().upper(),
                request.form.get('date_admitted', '').strip(),
                request.form.get('full_name', '').strip().upper(),
                request.form.get('gender', 'ME').strip().upper(),
                request.form.get('dob', '').strip(),
                request.form.get('place_of_birth', '').strip().upper(),
                request.form.get('primary_school', '').strip().upper(),
                request.form.get('form_level', 'Form One').strip(),
                request.form.get('stream', 'A').strip().upper(),
                request.form.get('parent_name', '').strip().upper(),
                request.form.get('parent_phone', '').strip(),
                request.form.get('parent_education', '').strip(),
                request.form.get('parent_occupation', '').strip().upper(),
                request.form.get('village', '').strip().upper(),
                request.form.get('sub_village', '').strip().upper(),
                request.form.get('orphan_status', 'HAPANA').strip(),
                request.form.get('disability_status', 'HAPANA').strip(),
                request.form.get('sponsor_org', '').strip().upper(),
                request.form.get('status', 'ACTIVE').strip().upper(),
                request.form.get('admission_remarks', '').strip(),
                stu_id, sid
            ))
            conn.commit()
            msg = "✅ Taarifa zote za mwanafunzi zimesasishwa!"

        elif act == 'bulk_upload_admission' and session.get('role') in ['ADMIN', 'HEAD']:
            f = request.files.get('excel_file')
            if f and f.filename:
                import pandas as pd
                df = pd.read_excel(f).fillna('')
                added, skipped = 0, 0
                for _, r in df.iterrows():
                    r_no = str(r.get('ADM NO', '')).strip().upper()
                    fname = str(r.get('JINA LA MWANAFUNZI', '')).strip().upper()
                    if not r_no or not fname:
                        continue
                    exists = conn.execute("SELECT id FROM students WHERE school_id=? AND reg_no=?", (sid, r_no)).fetchone()
                    if exists:
                        skipped += 1
                        continue
                    flvl = normalize_form_lvl(str(r.get('KIDATO', 'Form One')).strip() or 'Form One')
                    ayr = int(r.get('MWAKA') or datetime.now().year)
                    tfrom = str(r.get('SHULE ALIYOTOKA', '')).strip().upper()
                    rem = str(r.get('REMARKS', '')).strip() or ('AMEHAMIA' if tfrom else 'ACTIVE')
                    f1, f2, f3, f4 = compute_f1_f4_statuses(flvl, 'ACTIVE')
                    vil = str(r.get('KIJIJI', '')).strip().upper()
                    sub_v = str(r.get('KITONGOJI', '')).strip().upper()
                    dist_v = str(r.get('UMBALI', '')).strip() or lookup_location_distance(vil, sub_v)
                    try:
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
                            sid, r_no, str(r.get('PREMS NO', '')).strip().upper(), str(r.get('TAREHE YA KUPOKELEWA', '')).strip(),
                            fname, str(r.get('JINSI', 'ME')).strip().upper(), str(r.get('TAREHE YA KUZALIWA', '')).strip(),
                            str(r.get('MAHALI ALIPOZALIWA', '')).strip().upper(), str(r.get('CHETI CHA KUZALIWA', '')).strip().upper(),
                            str(r.get('SHULE YA MSINGI', '')).strip().upper(), flvl, str(r.get('MKONDO', 'A')).strip().upper(), tfrom,
                            str(r.get('JINA LA MZAZI', '')).strip().upper(), str(r.get('NIDA YA MZAZI', '')).strip().upper(),
                            str(r.get('SIMU YA MZAZI', '')).strip(), str(r.get('ELIMU YA MZAZI', '')).strip(),
                            str(r.get('KAZI YA MZAZI', '')).strip().upper(), vil, sub_v,
                            str(r.get('UZITO', '')).strip(), str(r.get('UREFU', '')).strip(), dist_v,
                            str(r.get('YATIMA', 'HAPANA')).strip(), str(r.get('ULEMAVU', 'HAPANA')).strip(),
                            str(r.get('SHIRIKA', '')).strip().upper(), ayr, f1, f2, f3, f4, rem
                        ))
                        added += 1
                    except Exception:
                        skipped += 1
                conn.commit()
                msg = f"📤 Wanafunzi wapya {added} wamepakiwa kwenye Admission Book! (Waliokuwepo tayari na kurukwa: {skipped})"
 
        elif act == 'upload_sis_pool' and session.get('role') in ['ADMIN', 'HEAD']:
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
                msg = f"🎓 Wanafunzi {cnt} wa SIS Form One wamepakiwa! Bofya ADMIT kuwapa namba na kuwaingiza kwenye Admission Book."

        elif act == 'admit_from_sis' and session.get('role') in ['ADMIN', 'HEAD']:
            pool_id = request.form.get('pool_id')
            p_row = conn.execute("SELECT * FROM sis_form_one_pool WHERE id=? AND school_id=?", (pool_id, sid)).fetchone()
            if p_row and not p_row['is_admitted']:
                yr = p_row['admission_year'] or datetime.now().year
                tot_cnt = conn.execute("SELECT COUNT(*) AS c FROM students WHERE school_id=?", (sid,)).fetchone()['c'] + 1
                reg_code = (school['reg_number'] or 'S2878').replace('.', '').upper()
                auto_adm = f"{reg_code}/{tot_cnt:04d}/{yr}"
                today_str = datetime.now().strftime('%Y-%m-%d')
                rem = f"Amesajiliwa Form One ({yr}) kutoka {p_row['primary_school'] or 'Shule ya Msingi'}"
                conn.execute("""
                    INSERT INTO students (
                        school_id, reg_no, prems_number, date_admitted, full_name, gender, dob,
                        primary_school, form_level, stream, parent_name, parent_phone,
                        village, sub_village, admission_year, f1_status, admission_remarks, status
                    ) VALUES (?,?,?,?,?,?,?,?,'Form One','A',?,?,?,?,?,'ACTIVE',?,'ACTIVE')
                """, (
                    sid, auto_adm, p_row['prems_number'], today_str, p_row['full_name'],
                    p_row['gender'], p_row['dob'], p_row['primary_school'],
                    p_row['parent_name'], p_row['parent_phone'], p_row['village'],
                    p_row['sub_village'], yr, rem
                ))
                conn.execute("UPDATE sis_form_one_pool SET is_admitted=1 WHERE id=?", (pool_id,))
                conn.commit()
                msg = f"✅ {p_row['full_name']} amekubaliwa (ADMITTED) kwa Namba {auto_adm}!"

        elif act == 'promote_all' and session.get('role') in ['ADMIN', 'HEAD']:
            cnt = run_student_promotion(conn, sid, datetime.now().year)
            msg = f"🎓 Wanafunzi {cnt} wenye hali ya ACTIVE wamepandishwa kwenda kidato kinachofuata!"

        elif act == 'promote_one' and session.get('role') in ['ADMIN', 'HEAD']:
            stu_id = request.form.get('student_id')
            cnt = run_student_promotion(conn, sid, datetime.now().year, specific_student_id=stu_id)
            msg = "✅ Mwanafunzi amepandishwa kidato!" if cnt else "⚠️ Mwanafunzi huyu hana status ya ACTIVE."

        elif act == 'demote_one' and session.get('role') in ['ADMIN', 'HEAD']:
            stu_id = request.form.get('student_id')
            reason = request.form.get('reason', '')
            demote_student_repeater(conn, sid, stu_id, reason)
            msg = "🔄 Mwanafunzi amerudishwa kidato cha nyuma (Repeater)."

    sel_year = request.args.get('year', 'ALL')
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
    
    import json as _json
    status_labels = {'ATTENDED': 'ATTENDED', 'ACTIVE': 'ACTIVE', 'TRANSFERRED': 'TRANSFERRED', 'DROPPED': 'DROPPED', 'DECEASED': 'DECEASED', 'COMPLETED': 'COMPLETED', 'AMEHAMIA': 'AMEHAMIA'}
    _lr = conn.execute("SELECT value FROM school_settings WHERE school_id=? AND setting_type='ADM_STATUS_LABELS'", (sid,)).fetchone()
    if _lr and _lr['value']:
        try:
            status_labels.update(_json.loads(_lr['value']))
        except Exception:
            pass
    
    conn.close()
    return render_template('admission_book.html', school=school, students=students_list, sis_pool=sis_pool, sel_year=sel_year, sel_form=sel_form, years=[str(r['y']) for r in years_rows] or [str(datetime.now().year)], msg=msg, pending_dups=session.get('pending_bulk_dups', []), status_labels=status_labels)
  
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
    conn.execute("""
        CREATE TABLE IF NOT EXISTS joint_exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_name TEXT,
            form_level TEXT,
            term TEXT,
            exam_year INTEGER,
            is_locked INTEGER DEFAULT 0,
            created_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS joint_exam_schools (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            joint_exam_id INTEGER,
            school_id INTEGER,
            local_exam_id INTEGER,
            UNIQUE(joint_exam_id, school_id)
        )
    """)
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
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_id INTEGER,
            centre_no TEXT,
            exam_year TEXT,
            cno TEXT,
            full_name TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS necta_results_archive (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_id INTEGER,
            centre_no TEXT,
            exam_type TEXT,
            exam_year TEXT,
            fetched_title TEXT,
            cno TEXT,
            sex TEXT,
            aggt TEXT,
            div_val TEXT,
            subjects TEXT
        )"""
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
        sample_rows = [
            [f'{sample_cno}/0001', 'JINA LA MTAHINIWA WA KWANZA'],
            [f'{sample_cno}/0002', 'JINA LA MTAHINIWA WA PILI']
        ]
        excel_io = build_styled_excel(headers, sample_rows, sheet_name="NECTA_Names", unlock_from_col=1)
        conn.close()
        return send_file(
            excel_io,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=f"NECTA_Candidates_Template_{sample_cno}.xlsx"
        )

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
                    conn.execute(
                        "INSERT INTO necta_candidates (school_id, centre_no, exam_year, cno, full_name) VALUES (?,?,?,?,?)",
                        (sid, up_cno, up_yr, raw_c, raw_n)
                    )
                    saved_c += 1
                conn.commit()
                ok_msg = f"✅ Majina {saved_c} ya kituo {up_cno} ({up_yr}) yamehifadhiwa milele kwenye database!"
                resolved_cno = up_cno
                exam_year = up_yr
                load_saved = True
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
                raw_html = f_htm.read().decode('utf-8', errors='ignore')
                soup = BeautifulSoup(raw_html, 'html.parser')
                h_tag = soup.find(['h1', 'h2', 'h3', 'font'])
                fetched_title = h_tag.get_text(" ", strip=True) if h_tag else f"{up_cno} - {up_tp.upper()} {up_yr}"
                name_map = build_name_map(up_cno, up_yr)
                parsed = []
                for tr in soup.find_all('tr'):
                    cols = [td.get_text(" ", strip=True) for td in tr.find_all(['td', 'th'])]
                    if len(cols) >= 5 and '/' in cols[0]:
                        cno = cols[0].upper().strip()
                        sex = cols[1].upper().strip()
                        aggt = cols[2].strip()
                        div_v = cols[3].upper().strip()
                        sub_str = cols[-1].strip()
                        matched_name = cols[4].strip() if len(cols) >= 6 else ''
                        if not matched_name or matched_name.upper() in ('F', 'M', 'S', 'P'):
                            matched_name = name_map.get(cno) or '-'
                        parsed.append((cno, matched_name, sex, aggt, div_v, sub_str))
                if parsed:
                    conn.execute(
                        "DELETE FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=?",
                        (sid, up_cno, up_tp, up_yr)
                    )
                    for cno, m_name, sex, aggt, div_v, sub_str in parsed:
                        conn.execute(
                            """INSERT INTO necta_results_archive
                               (school_id, centre_no, exam_type, exam_year, fetched_title, cno, sex, aggt, div_val, subjects)
                               VALUES (?,?,?,?,?,?,?,?,?,?)""",
                            (sid, up_cno, up_tp, up_yr, fetched_title, cno, sex, aggt, div_v, sub_str)
                        )
                        if div_v in div_summary:
                            div_summary[div_v] += 1
                        results_rows.append({
                            'cno': cno, 'name': m_name, 'sex': sex,
                            'aggt': aggt, 'div': div_v, 'subjects': sub_str
                        })
                    conn.commit()
                    resolved_cno, exam_type, exam_year = up_cno, up_tp, up_yr
                    ok_msg = f"✅ Matokeo {len(parsed)} kutoka faili la NECTA yamesomwa na kuhifadhiwa milele kwenye database!"
                else:
                    err_msg = "⚠️ Faili hilo halikuwa na jedwali la matokeo ya NECTA."
            except Exception as e:
                err_msg = f"⚠️ Hitilafu kusoma faili la NECTA: {str(e)}"

    if request.method == 'POST' and act == 'fetch' and query_in:
        import re, requests, urllib3
        from bs4 import BeautifulSoup
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        last_err = ['']
        def fetch_necta_url(target_url):
            try:
                r = requests.get(
                    target_url,
                    headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'},
                    verify=False,
                    timeout=20
                )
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
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/index.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/index_{first_ch}.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/index.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/index_{first_ch}.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/index.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/index_{first_ch}.htm"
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
                clean_q = found_code
                resolved_cno = found_code.upper()
            else:
                err_msg = f"⚠️ Shule '{query_in.upper()}' haikupatikana kwenye orodha ya NECTA ({exam_type.upper()} {exam_year}) [{last_err[0]}]."

        if not err_msg:
            name_map = build_name_map(resolved_cno, exam_year)
            up_q = clean_q.upper()
            urls_to_try = [
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/results/{clean_q}.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/results/{clean_q}.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/results/{clean_q}.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/{clean_q}.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/{clean_q}.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/results/{up_q}.htm",
                f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/results/{up_q}.htm"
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
                        cno = cols[0].upper().strip()
                        sex = cols[1].upper().strip()
                        # FTNA (Form 2) ina safu 4: CNO, SEX, DIV, SUBJECTS (haina AGGT)
                        if len(cols) == 4:
                            aggt = '-'
                            div_v = cols[2].upper().strip()
                            sub_str = cols[3].strip()
                            matched_name = name_map.get(cno) or '-'
                        else:
                            aggt = cols[2].strip()
                            div_v = cols[3].upper().strip()
                            sub_str = cols[-1].strip()
                            matched_name = cols[4].strip() if len(cols) >= 6 else ''
                            if not matched_name or matched_name.upper() in ('F', 'M', 'S', 'P'):
                                matched_name = name_map.get(cno) or '-'
                        parsed.append((cno, matched_name, sex, aggt, div_v, sub_str))

                    conn.execute(
                        "DELETE FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=?",
                        (sid, resolved_cno, exam_type, exam_year)
                    )
                    for cno, m_name, sex, aggt, div_v, sub_str in parsed:
                        conn.execute(
                            """INSERT INTO necta_results_archive
                               (school_id, centre_no, exam_type, exam_year, fetched_title, cno, sex, aggt, div_val, subjects)
                               VALUES (?,?,?,?,?,?,?,?,?,?)""",
                            (sid, resolved_cno, exam_type, exam_year, fetched_title, cno, sex, aggt, div_v, sub_str)
                        )
                        if div_v in div_summary:
                            div_summary[div_v] += 1
                        results_rows.append({
                            'cno': cno, 'name': m_name, 'sex': sex,
                            'aggt': aggt, 'div': div_v, 'subjects': sub_str
                        })
                    conn.commit()
                    ok_msg = f"✅ Matokeo ya {resolved_cno} ({exam_type.upper()} {exam_year}) yamevutwa na kuhifadhiwa kwenye database milele!"
                else:
                    err_msg = "⚠️ Ukurasa wa NECTA umefunguka lakini muundo wa jedwali haukuwa na safu za watahiniwa."

    if load_saved and resolved_cno:
        arch = conn.execute(
            """SELECT * FROM necta_results_archive
               WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=?
               ORDER BY id ASC""",
            (sid, resolved_cno, exam_type, exam_year)
        ).fetchall()
        if arch:
            err_msg = ''
            fetched_title = arch[0]['fetched_title'] or f"{resolved_cno} - {exam_type.upper()} {exam_year} (Saved Archive)"
            name_map = build_name_map(resolved_cno, exam_year)
            for a in arch:
                dv = (a['div_val'] or '').upper()
                if dv in div_summary:
                    div_summary[dv] += 1
                results_rows.append({
                    'cno': a['cno'],
                    'name': name_map.get(a['cno']) or '-',
                    'sex': a['sex'],
                    'aggt': a['aggt'],
                    'div': dv,
                    'subjects': a['subjects']
                })

    saved_archives = conn.execute(
        """SELECT centre_no, exam_type, exam_year, COUNT(*) AS cnt
           FROM necta_results_archive WHERE school_id=?
           GROUP BY centre_no, exam_type, exam_year
           ORDER BY exam_year DESC, centre_no ASC""",
        (sid,)
    ).fetchall()

    conn.close()
    return render_template(
        'necta_results.html',
        school=school,
        centre_no=resolved_cno,
        exam_type=exam_type,
        exam_year=exam_year,
        results_rows=results_rows,
        div_summary=div_summary,
        fetched_title=fetched_title,
        err_msg=err_msg,
        ok_msg=ok_msg,
        saved_archives=saved_archives
    )

@app.route('/super_admin', methods=['GET', 'POST'])
def super_admin():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    u_roles = [r.strip().upper() for r in str(session.get('role', '')).split(',')]
    if not any(r in ('SUPER_ADMIN', 'ADMIN') for r in u_roles):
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
                from werkzeug.security import generate_password_hash
                conn.execute("""
                    INSERT INTO users (school_id, username, password, full_name, role)
                    VALUES (?,?,?,?, 'HEAD,ADMIN')
                """, (new_sid, head_user, generate_password_hash(head_pass), head_name or f"MKUU WA SHULE ({s_name})"))
                conn.commit()
                msg = f"✅ Shule mpya '{s_name}' ({reg_no}) imesajiliwa! Akaunti ya Mkuu: '{head_user}' (Nenosiri: {head_pass})."

        elif act == 'switch_school':
            target_sid = int(request.form.get('target_school_id') or session['school_id'])
            session['school_id'] = target_sid
            msg = "✅ Umehamia kwenye shule uliyoichagua kukagua taarifa zake."

        elif act == 'toggle_school_status':
            target_sid = int(request.form.get('target_school_id'))
            new_st = int(request.form.get('new_state', 1))
            conn.execute("UPDATE schools SET is_active=? WHERE id=?", (new_st, target_sid))
            conn.commit()
            msg = "✅ Hali ya shule imesasishwa."

        elif act == 'create_joint_exam':
            j_name = request.form.get('joint_exam_name', '').strip().upper()
            f_lvl = request.form.get('form_level', 'Form Four').strip()
            t_val = request.form.get('term', 'Term I').strip()
            yr_val = int(request.form.get('exam_year') or datetime.now().year)
            sel_sids = request.form.getlist('school_ids')

            if j_name and sel_sids:
                cur = conn.execute("""
                    INSERT INTO joint_exams (exam_name, form_level, term, exam_year, is_locked, created_at)
                    VALUES (?,?,?,?,0,?)
                """, (j_name, f_lvl, t_val, yr_val, datetime.now().strftime('%Y-%m-%d')))
                j_id = cur.lastrowid

                for s_id_str in sel_sids:
                    sc_id = int(s_id_str)
                    c_loc = conn.execute("""
                        INSERT INTO school_exams (school_id, exam_name, exam_category, form_level, term, exam_year, is_locked)
                        VALUES (?,?,'JOINT',?,?,?,0)
                    """, (sc_id, f"[JOINT] {j_name}", f_lvl, t_val, yr_val))
                    loc_ex_id = c_loc.lastrowid

                    # Unganisha masomo yote ya shule hiyo kwenye mtihani huu wa pamoja
                    subs = conn.execute("SELECT id FROM subjects WHERE school_id=?", (sc_id,)).fetchall()
                    for sb in subs:
                        conn.execute("INSERT OR IGNORE INTO exam_subjects (exam_id, subject_id) VALUES (?,?)", (loc_ex_id, sb['id']))

                    conn.execute("INSERT OR IGNORE INTO joint_exam_schools (joint_exam_id, school_id, local_exam_id) VALUES (?,?,?)", (j_id, sc_id, loc_ex_id))

                conn.commit()
                msg = f"🏆 Mtihani wa Pamoja '{j_name}' ({f_lvl}) umetumwa kwenye shule {len(sel_sids)}!"

    # Vuta orodha ya shule zote na mitihani ya pamoja
    all_schools = conn.execute("""
        SELECT s.*,
               (SELECT COUNT(*) FROM students st WHERE st.school_id=s.id AND st.status='ACTIVE') AS stu_cnt,
               (SELECT COUNT(*) FROM teachers tc WHERE tc.school_id=s.id) AS staff_cnt
        FROM schools s ORDER BY s.id ASC
    """).fetchall()
    joint_list = conn.execute("SELECT * FROM joint_exams ORDER BY id DESC").fetchall()

    # Kokotoa Matokeo ya Pamoja ya Mtihani uliochaguliwa (au wa hivi karibuni)
    sel_jid = request.args.get('joint_id') or (str(joint_list[0]['id']) if joint_list else '')
    school_rankings = []
    top_students = []

    if sel_jid:
        j_links = conn.execute("""
            SELECT jes.school_id, jes.local_exam_id, sc.name AS school_name, sc.necta_reg_no
            FROM joint_exam_schools jes
            JOIN schools sc ON sc.id = jes.school_id
            WHERE jes.joint_exam_id=?
        """, (sel_jid,)).fetchall()

        for jl in j_links:
            sc_id = jl['school_id']
            ex_id = jl['local_exam_id']
            stus = conn.execute("""
                SELECT st.id, st.full_name, st.gender, st.reg_no, ec.candidate_no
                FROM exam_candidates ec
                JOIN students st ON st.id = ec.student_id
                WHERE ec.exam_id=? AND ec.school_id=?
            """, (ex_id, sc_id)).fetchall()

            sc_totals = []
            for st in stus:
                mks = conn.execute("""
                    SELECT score FROM exam_marks
                    WHERE exam_id=? AND school_id=? AND student_id=? AND score >= 0
                """, (ex_id, sc_id, st['id'])).fetchall()
                if mks:
                    scores = sorted([float(m['score']) for m in mks], reverse=True)
                    best7 = scores[:7]
                    avg_sc = round(sum(best7) / len(best7), 2)
                    tot_sc = round(sum(best7), 1)
                    sc_totals.append(avg_sc)
                    top_students.append({
                        'student_name': st['full_name'],
                        'gender': st['gender'],
                        'cand_no': st['candidate_no'] or st['reg_no'],
                        'school_name': jl['school_name'],
                        'necta_no': jl['necta_reg_no'] or '-',
                        'total': tot_sc,
                        'average': avg_sc
                    })

            sc_avg = round(sum(sc_totals) / len(sc_totals), 2) if sc_totals else 0.0
            school_rankings.append({
                'school_name': jl['school_name'],
                'necta_no': jl['necta_reg_no'] or '-',
                'cands_count': len(sc_totals),
                'school_avg': sc_avg
            })

        school_rankings.sort(key=lambda x: x['school_avg'], reverse=True)
        top_students.sort(key=lambda x: x['average'], reverse=True)
        top_students = top_students[:10]
    school = conn.execute("SELECT * FROM schools WHERE id=?", (session['school_id'],)).fetchone()
    conn.close()
    return render_template(
        'super_admin.html',
        school=school,
        all_schools=all_schools,
        joint_list=joint_list,
        sel_jid=sel_jid,
        school_rankings=school_rankings,
        top_students=top_students,
        msg=msg
    )

    conn.close()
    return render_template(
        'super_admin.html',school=school,
        all_schools=all_schools,
        joint_list=joint_list,
        sel_jid=sel_jid,
        school_rankings=school_rankings,
        top_students=top_students,
        msg=msg
    )

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()

    stats = {}
    for f in ['Form One', 'Form Two', 'Form Three', 'Form Four']:
        b = conn.execute("""SELECT COUNT(*) AS cnt FROM students 
                            WHERE school_id=? AND form_level=? AND gender IN ('BOY','M','MALE') 
                            AND status IN ('ACTIVE','TRANSFERRED_IN')""", (sid, f)).fetchone()['cnt']
        g = conn.execute("""SELECT COUNT(*) AS cnt FROM students 
                            WHERE school_id=? AND form_level=? AND gender IN ('GIRL','F','FEMALE') 
                            AND status IN ('ACTIVE','TRANSFERRED_IN')""", (sid, f)).fetchone()['cnt']
        stats[f] = {'boys': b, 'girls': g, 'total': b + g}

    tot_s = conn.execute("SELECT COUNT(*) AS cnt FROM students WHERE school_id=? AND status IN ('ACTIVE','TRANSFERRED_IN')", (sid,)).fetchone()['cnt']
    tot_t = conn.execute("SELECT COUNT(*) AS cnt FROM teachers WHERE school_id=?", (sid,)).fetchone()['cnt']
    male_t = conn.execute("SELECT COUNT(*) AS cnt FROM teachers WHERE school_id=? AND gender IN ('MALE','M')", (sid,)).fetchone()['cnt']
    female_t = conn.execute("SELECT COUNT(*) AS cnt FROM teachers WHERE school_id=? AND gender IN ('FEMALE','F')", (sid,)).fetchone()['cnt']
    conn.close()

    return render_template('dashboard.html',
                           school=school, stats=stats,
                           total_students=tot_s, total_teachers=tot_t,
                           male_teachers=male_t, female_teachers=female_t)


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
        try: conn.execute(f"ALTER TABLE students ADD COLUMN {col} {ctype}")
        except Exception: pass
    conn.commit()

def resolve_distance(conn, sid, village, sub_village, manual_dist=0.0):
    if manual_dist and float(manual_dist) > 0:
        return round(float(manual_dist), 2)
    if sub_village:
        row = conn.execute("SELECT distance_km FROM school_locations WHERE school_id=? AND UPPER(sub_village)=?", (sid, sub_village.upper())).fetchone()
        if row: return row['distance_km']
    if village:
        row = conn.execute("SELECT AVG(distance_km) AS avg_d FROM school_locations WHERE school_id=? AND UPPER(village)=?", (sid, village.upper())).fetchone()
        if row and row['avg_d'] is not None: return round(row['avg_d'], 2)
    return 0.0


# ==============================================================================
# SEHEMU YA 4: SAJILI SHULE (TAARIFA, MAENEO, MASOMO, MIKONDO, WALIMU & MWF)
# ==============================================================================
def ensure_school_extra_cols(conn):
    extra = [
        ("council", "TEXT DEFAULT 'MOROGORO DC'"),
        ("village", "TEXT DEFAULT 'KIBUNGO'"),
        ("sub_village", "TEXT DEFAULT 'KIZABI'"),
        ("reg_date", "TEXT DEFAULT '15/03/2007'"),
        ("location_type", "TEXT DEFAULT 'KIJIJINI'"),
        ("school_gender_type", "TEXT DEFAULT 'MCHANGANYIKO (ME & KE)'"),
        ("boarding_type", "TEXT DEFAULT 'DAY SCHOOL'"),
        ("necta_reg_no", "TEXT DEFAULT 'S3218'"),
        ("ministry_name", "TEXT DEFAULT \"PRIME MINISTER'S OFFICE, REGIONAL ADMINISTRATION AND LOCAL GOVERNMENT\""),
        ("owner_name", "TEXT DEFAULT 'SERIKALI'"),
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
    if 'user_id' not in session: return redirect(url_for('login'))
    sid = session['school_id']
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('ADMIN', 'HEAD') for r in u_roles):
        return redirect(url_for('dashboard'))
    conn = get_db()
    ensure_school_extra_cols(conn)
    ensure_student_columns(conn)

    conn.execute('''CREATE TABLE IF NOT EXISTS class_teachers (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        form_level TEXT, stream TEXT, teacher_id INTEGER,
                        UNIQUE(school_id, form_level, stream))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS teacher_subjects (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        teacher_id INTEGER, subject_id INTEGER, form_level TEXT, stream TEXT,
                        UNIQUE(school_id, teacher_id, subject_id, form_level, stream))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS student_subjects (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        student_id INTEGER, subject_id INTEGER,
                        UNIQUE(school_id, student_id, subject_id))''')
    conn.commit()
    active_tab = request.args.get('tab', 'tab1')
    st_filter = request.args.get('status_filter', 'ALL')
    sub_view = request.args.get('sub_view', 'class_teacher_view')
    msg = request.args.get('msg', '')
    
    if request.method == 'POST':
        act = request.form.get('action')
        active_tab = request.form.get('current_tab', 'tab1')
        st_filter = request.form.get('current_status_filter', 'ALL')
        if act == 'update_school_gps':
            conn.execute("""
                UPDATE schools SET
                    name=?, reg_number=?, reg_date=?, necta_reg_no=?, level=?,
                    region=?, district=?, council=?, division=?, ward=?, village=?, sub_village=?,
                    location_type=?, school_gender_type=?, boarding_type=?,
                    ministry_name=?, owner_name=?, report_title=?, latitude=?, longitude=?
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
                sid
            ))
            conn.commit()
     
        elif act == 'save_selected_subjects':
            for item in request.form.getlist('chosen_subjects'):
                code, name, cat = item.split('|')
                conn.execute("INSERT OR IGNORE INTO subjects (school_id, code, name, category) VALUES (?, ?, ?, ?)", (sid, code, name, cat))
            conn.commit()

        elif act == 'delete_selected_subjects':
            sub_ids = request.form.getlist('remove_sub_ids')
            if sub_ids:
                conn.execute(f"DELETE FROM subjects WHERE id IN ({','.join('?'*len(sub_ids))}) AND school_id=?", (*sub_ids, sid))
                conn.commit()

        elif act == 'add_location':
            try:
                conn.execute("ALTER TABLE school_locations ADD COLUMN latitude REAL DEFAULT 0")
                conn.execute("ALTER TABLE school_locations ADD COLUMN longitude REAL DEFAULT 0")
                conn.commit()
            except Exception:
                try:
                    conn._conn.rollback()
                except Exception:
                    pass
            v_lat = float(request.form.get('v_lat') or school['latitude'] or -6.8235)
            v_lon = float(request.form.get('v_lon') or school['longitude'] or 37.6612)
            man_dist = request.form.get('manual_distance_km', '').strip()
            if man_dist:
                dist_km = round(float(man_dist), 2)
            else:
                import math
                s_lat = float(school['latitude'] or -6.8235)
                s_lon = float(school['longitude'] or 37.6612)
                r = 6371.0
                dlat = math.radians(v_lat - s_lat)
                dlon = math.radians(v_lon - s_lon)
                a = math.sin(dlat/2)**2 + math.cos(math.radians(s_lat)) * math.cos(math.radians(v_lat)) * math.sin(dlon/2)**2
                dist_km = round(r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)

            conn.execute("""
                INSERT INTO school_locations (school_id, region, district, division, ward, village, sub_village, distance_km, latitude, longitude)
                VALUES (?,?,?,?,?,?,?,?,?,?)
            """, (
                sid,
                request.form.get('region', 'MOROGORO').strip().upper(),
                request.form.get('district', 'MOROGORO').strip().upper(),
                request.form.get('division', 'MATOMBO').strip().upper(),
                request.form.get('ward', 'KIBUNGO').strip().upper(),
                request.form.get('village', '').strip().upper(),
                request.form.get('sub_village', '').strip().upper(),
                dist_km, v_lat, v_lon
            ))
            conn.commit()

        elif act == 'edit_location':
            loc_id = request.form.get('loc_id')
            new_vil = request.form.get('village', '').strip().upper()
            new_sub = request.form.get('sub_village', '').strip().upper()
            new_dist = round(float(request.form.get('distance_km') or 0), 2)
            conn.execute("UPDATE school_locations SET village=?, sub_village=?, distance_km=? WHERE id=? AND school_id=?", (new_vil, new_sub, new_dist, loc_id, sid))
            conn.commit()

        elif act == 'add_setting':
            val = request.form['value'].strip().upper()
            if val:
                conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?, ?, ?)", (sid, request.form['setting_type'], val))
                conn.commit()
        elif act == 'assign_class_teacher':
            tid = request.form['teacher_id']
            f_levels = request.form.getlist('form_levels')
            strms = request.form.getlist('streams')
            for fl in f_levels:
                for st in strms:
                    conn.execute('''INSERT OR REPLACE INTO class_teachers (school_id, form_level, stream, teacher_id) VALUES (?, ?, ?, ?)''',
                                 (sid, fl, st, tid))
            conn.commit()
            return redirect(url_for('school_setup', tab='tab5', sub_view='class_teacher_view', msg="Mwalimu wa darasa amepangwa!"))

        elif act == 'assign_teacher_subject':
            tid = request.form['teacher_id']
            sub_ids = request.form.getlist('subject_ids')
            f_levels = request.form.getlist('form_levels')
            strms = request.form.getlist('streams')

            if len(f_levels) > 1 and len(strms) > 1:
                conn.close()
                return redirect(url_for('school_setup', tab='tab5', sub_view='subject_teacher_view', msg="KOSA: CHAGUA MKONDO UNAOFANANA TU!"))

            for sb in sub_ids:
                for fl in f_levels:
                    for st in strms:
                        conn.execute('''INSERT OR IGNORE INTO teacher_subjects (school_id, teacher_id, subject_id, form_level, stream) VALUES (?, ?, ?, ?, ?)''',
                                     (sid, tid, sb, fl, st))
            conn.commit()
            return redirect(url_for('school_setup', tab='tab5', sub_view='subject_teacher_view', msg="Mwalimu amepangiwa masomo kikamilifu!"))
        
        elif act == 'assign_student_bulk':
            s_ids = request.form.getlist('student_ids')
            sub_ids = request.form.getlist('subject_ids')
            new_cls = request.form.get('assign_form_level')
            new_str = request.form.get('assign_stream')
            new_cmb = request.form.get('assign_combination')
            for st_id in s_ids:
                if new_cls: conn.execute("UPDATE students SET form_level=? WHERE id=? AND school_id=?", (new_cls, st_id, sid))
                if new_str: conn.execute("UPDATE students SET stream=? WHERE id=? AND school_id=?", (new_str, st_id, sid))
                if new_cmb: conn.execute("UPDATE students SET combination=? WHERE id=? AND school_id=?", (new_cmb, st_id, sid))
                for sb_id in sub_ids:
                    conn.execute("INSERT OR IGNORE INTO student_subjects (school_id, student_id, subject_id) VALUES (?, ?, ?)", (sid, st_id, sb_id))
            conn.commit()

        elif act == 'set_incoming_transfer':
            s_ids = request.form.getlist('transfer_student_ids')
            from_school = request.form['from_school'].strip().upper()
            if s_ids and from_school:
                ph = ','.join('?'*len(s_ids))
                conn.execute(f"UPDATE students SET status='TRANSFERRED_IN', transfer_from=? WHERE id IN ({ph}) AND school_id=?", (from_school, *s_ids, sid))
                conn.commit()

        elif act == 'update_student_status':
            conn.execute("UPDATE students SET status=? WHERE id=? AND school_id=?", (request.form['new_status'], request.form['student_id'], sid))
            conn.commit()

        elif act == 'edit_full_student':
            fn = request.form['first_name'].strip().upper()
            mn = request.form.get('middle_name', '').strip().upper()
            ln = request.form['last_name'].strip().upper()
            full_n = f"{fn} {mn} {ln}".replace("  ", " ").strip()
            vil = request.form.get('village', '').strip().upper()
            sub_v = request.form.get('sub_village', '').strip().upper()
            man_d = float(request.form.get('distance_from_home') or 0.0)
            dist_km = resolve_distance(conn, sid, vil, sub_v, man_d)
            vals = (
                request.form['reg_no'].strip().upper(), request.form.get('prems_number', '').strip().upper(),
                fn, mn, ln, full_n, request.form['gender'], request.form.get('date_of_birth', ''),
                request.form.get('birth_cert', '').strip().upper(), request.form.get('place_of_birth', '').strip().upper(),
                int(request.form.get('umri') or 0), request.form.get('admitted_class', ''), request.form.get('is_repeater', 'HAPANA'),
                request.form.get('orphan_status', 'HAPANA'), request.form.get('parent_name', '').strip().upper(),
                request.form.get('parent_phone', '').strip(), request.form.get('region', '').upper(),
                request.form.get('district', '').upper(), request.form.get('ward', '').upper(), vil, sub_v,
                dist_km, request.form.get('home_address', '').strip().upper(), request.form['student_id'], sid
            )
            conn.execute('''UPDATE students SET reg_no=?, prems_number=?, first_name=?, middle_name=?, last_name=?, full_name=?,
                            gender=?, date_of_birth=?, birth_cert=?, place_of_birth=?, umri=?, admitted_class=?, is_repeater=?,
                            orphan_status=?, parent_name=?, parent_phone=?, region=?, district=?, ward=?, village=?, sub_village=?,
                            distance_km=?, home_address=? WHERE id=? AND school_id=?''', vals)
            conn.commit()
        elif act == 'bulk_delete_students':
            ids = request.form.getlist('delete_student_ids')
            if ids:
                ph = ','.join('?'*len(ids))
                conn.execute(f"DELETE FROM student_subjects WHERE student_id IN ({ph}) AND school_id=?", (*ids, sid))
                conn.execute(f"DELETE FROM students WHERE id IN ({ph}) AND school_id=?", (*ids, sid))
                conn.commit()

        elif act == 'edit_student_academic':
            conn.execute("UPDATE students SET form_level=?, stream=?, combination=? WHERE id=? AND school_id=?",
                         (request.form['form_level'], request.form['stream'], request.form['combination'], request.form['student_id'], sid))
            conn.commit()

        elif act == 'remove_student_subject':
            conn.execute("DELETE FROM student_subjects WHERE student_id=? AND subject_id=? AND school_id=?",
                         (request.form['student_id'], request.form['subject_id'], sid))
            conn.commit()
        elif act == 'bulk_modal_update_students':
            raw_ids = request.form.get('target_student_ids', '')
            st_ids = [x.strip() for x in raw_ids.split(',') if x.strip()]
            new_cmb = request.form.get('modal_combination', '')
            add_subs = request.form.getlist('modal_add_subject_ids')
            rem_subs = request.form.getlist('modal_rem_subject_ids')

            for st_id in st_ids:
                if new_cmb == 'CLEAR_COMB':
                    conn.execute("UPDATE students SET combination='GENERAL' WHERE id=? AND school_id=?", (st_id, sid))
                elif new_cmb:
                    conn.execute("UPDATE students SET combination=? WHERE id=? AND school_id=?", (new_cmb, st_id, sid))
                for sb_id in rem_subs:
                    conn.execute("DELETE FROM student_subjects WHERE school_id=? AND student_id=? AND subject_id=?", (sid, st_id, sb_id))
                for sb_id in add_subs:
                    conn.execute("INSERT OR IGNORE INTO student_subjects (school_id, student_id, subject_id) VALUES (?, ?, ?)", (sid, st_id, sb_id))
            conn.commit()
            return redirect(url_for('school_setup', tab='tab5', msg=f"Mabadiliko ya masomo na mchepuo yamekamilika kwa wanafunzi {len(st_ids)} waliowekewa tiki!"))

        elif act in ['delete_item', 'edit_class_teacher', 'edit_teacher_subject', 'bulk_delete_assigned']:
            if act == 'delete_item' and request.form['table'] in ['subjects', 'school_locations', 'school_settings', 'class_teachers', 'teacher_subjects']:
                conn.execute(f"DELETE FROM {request.form['table']} WHERE id=? AND school_id=?", (request.form['item_id'], sid))
            elif act == 'edit_class_teacher':
                conn.execute("UPDATE class_teachers SET form_level=?, stream=?, teacher_id=? WHERE id=? AND school_id=?",
                             (request.form['form_level'], request.form['stream'], request.form['teacher_id'], request.form['item_id'], sid))
            elif act == 'edit_teacher_subject':
                conn.execute("UPDATE teacher_subjects SET teacher_id=?, subject_id=?, form_level=?, stream=? WHERE id=? AND school_id=?",
                             (request.form['teacher_id'], request.form['subject_id'], request.form['form_level'], request.form['stream'], request.form['item_id'], sid))
            elif act == 'bulk_delete_assigned':
                ids = request.form.getlist('selected_assigned_ids')
                if ids and request.form['table'] in ['class_teachers', 'teacher_subjects']:
                    conn.execute(f"DELETE FROM {request.form['table']} WHERE id IN ({','.join('?'*len(ids))}) AND school_id=?", (*ids, sid))
            conn.commit()

        return redirect(url_for('school_setup', tab=active_tab, status_filter=st_filter))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY code", (sid,)).fetchall()
    locations = conn.execute("SELECT * FROM school_locations WHERE school_id=? ORDER BY village, sub_village", (sid,)).fetchall()
    streams = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='STREAM'", (sid,)).fetchall()
    combinations = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='COMBINATION'", (sid,)).fetchall()
    teachers = conn.execute("SELECT * FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()
    
    stu_q = "SELECT s.*, COUNT(ss.subject_id) AS sub_count FROM students s LEFT JOIN student_subjects ss ON s.id = ss.student_id WHERE s.school_id=?"
    stu_p = [sid]
    if st_filter == 'ORPHAN': stu_q += " AND s.orphan_status != 'HAPANA'"
    elif st_filter != 'ALL':
        stu_q += " AND s.status=?"
        stu_p.append(st_filter)
    stu_q += " GROUP BY s.id ORDER BY s.form_level, s.stream, s.full_name"
    students = conn.execute(stu_q, stu_p).fetchall()

    stu_subs_rows = conn.execute("SELECT ss.student_id, sub.id AS sub_id, sub.code, sub.name FROM student_subjects ss JOIN subjects sub ON ss.subject_id = sub.id WHERE ss.school_id=?", (sid,)).fetchall()
    stu_subs_map = {}
    for r in stu_subs_rows:
        stu_subs_map.setdefault(r['student_id'], []).append({'id': r['sub_id'], 'code': r['code'], 'name': r['name']})

    c_teachers = conn.execute("SELECT ct.*, t.full_name FROM class_teachers ct JOIN teachers t ON ct.teacher_id=t.id WHERE ct.school_id=? ORDER BY ct.form_level, ct.stream", (sid,)).fetchall()
    t_subjects = conn.execute("SELECT ts.*, t.full_name, s.name AS subject_name FROM teacher_subjects ts JOIN teachers t ON ts.teacher_id=t.id JOIN subjects s ON ts.subject_id=s.id WHERE ts.school_id=? ORDER BY t.full_name", (sid,)).fetchall()

    master_subjects =[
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
    combinations = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='COMBINATION' ORDER BY value ASC", (sid,)).fetchall()
    teachers = conn.execute("SELECT id, full_name FROM users WHERE school_id=? AND role NOT IN ('SUPER_ADMIN', 'PARENT') ORDER BY full_name ASC", (sid,)).fetchall()
    c_teachers = conn.execute("SELECT ct.*, u.full_name FROM class_teachers ct JOIN users u ON ct.teacher_id=u.id WHERE ct.school_id=? ORDER BY ct.form_level ASC, ct.stream ASC", (sid,)).fetchall()
    t_subjects = conn.execute("SELECT ts.*, u.full_name, s.name AS subject_name FROM teacher_subjects ts JOIN users u ON ts.teacher_id=u.id JOIN subjects s ON ts.subject_id=s.id WHERE ts.school_id=? ORDER BY u.full_name ASC", (sid,)).fetchall()
    students = conn.execute("SELECT id, reg_no, full_name, form_level, stream, combination FROM students WHERE school_id=? AND status='ACTIVE' ORDER BY form_level ASC, full_name ASC", (sid,)).fetchall()

    stu_subs_rows = conn.execute("SELECT ss.student_id, s.id AS sub_id, s.code, s.name FROM student_subjects ss JOIN subjects s ON ss.subject_id=s.id WHERE s.school_id=?", (sid,)).fetchall()
    stu_subs_map = {}
    for r in stu_subs_rows:
        k = str(r['student_id'])
        stu_subs_map.setdefault(k, []).append({'id': r['sub_id'], 'code': r['code'], 'name': r['name']})

    conn.close()
    return render_template('school_setup.html', school=school, active_tab=active_tab,
                           master_subjects=master_subjects, subjects=subjects,
                           all_regions=all_regions, locations=locations,
                           streams=streams, combinations=combinations,
                           teachers=teachers, c_teachers=c_teachers,
                           t_subjects=t_subjects, students=students,
                           stu_subs_map=stu_subs_map, msg=msg)
    
# ==============================================================================
# SEHEMU YA 5: WANAFUNZI (STUDENTS)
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
    f_form = request.args.get('form_level', 'ALL')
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

    # Vuta wanafunzi wote ACTIVE wa shule (vidato vyote) pamoja na idadi ya masomo
    q = """
        SELECT s.*,
               (SELECT COUNT(*) FROM student_subjects ss WHERE ss.student_id=s.id AND ss.school_id=s.school_id) AS sub_cnt
        FROM students s
        WHERE s.school_id=? AND UPPER(COALESCE(s.status, 'ACTIVE'))='ACTIVE'
    """
    params = [sid]
    if f_form and f_form != 'ALL':
        q += " AND s.form_level=?"
        params.append(f_form)
    if f_stream and f_stream != 'ALL':
        q += " AND s.stream=?"
        params.append(f_stream)
    if f_gender and f_gender != 'ALL':
        q += " AND UPPER(s.gender)=?"
        params.append(f_gender.upper())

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

@app.route('/sajili_shule')
def sajili_shule_redirect():
    return redirect(url_for('school_setup'))

    # ==========================================================================
    # SECTION 1: SAFU MPYA ZA DATABASE (UZITO, UREFU, UMBALI, CHETI, NIDA, PICHA)
    # ==========================================================================
    for col_ddl in [
        "ALTER TABLE students ADD COLUMN weight_kg TEXT DEFAULT ''",
        "ALTER TABLE students ADD COLUMN height_cm TEXT DEFAULT ''",
        "ALTER TABLE students ADD COLUMN distance_km TEXT DEFAULT ''",
        "ALTER TABLE students ADD COLUMN birth_cert_no TEXT DEFAULT ''",
        "ALTER TABLE students ADD COLUMN parent_nida TEXT DEFAULT ''",
        "ALTER TABLE students ADD COLUMN photo_url TEXT DEFAULT ''"
    ]:
        try:
            conn.execute(col_ddl)
            conn.commit()
        except Exception:
            try:
                conn._conn.rollback()
            except Exception:
                pass

    # ==========================================================================
    # SECTION 2: LEBO ZA HALI (STATUS LABELS) ZINAZOWEZA KUHAKIKIWA NA MKUU
    # ==========================================================================
    import json
    default_labels = {
        'ATTENDED': 'ATTENDED',
        'ACTIVE': 'ACTIVE',
        'TRANSFERRED': 'TRANSFERRED',
        'DROPPED': 'DROPPED',
        'DECEASED': 'DECEASED',
        'COMPLETED': 'COMPLETED',
        'AMEHAMIA': 'AMEHAMIA'
    }
    lbl_row = conn.execute(
        "SELECT value FROM school_settings WHERE school_id=? AND setting_type='ADM_STATUS_LABELS'",
        (sid,)
    ).fetchone()
    status_labels = default_labels.copy()
    if lbl_row and lbl_row['value']:
        try:
            status_labels.update(json.loads(lbl_row['value']))
        except Exception:
            pass

    def lookup_location_distance(vil_txt, sub_txt):
        v_clean = str(vil_txt or '').strip().upper()
        s_clean = str(sub_txt or '').strip().upper()
        if s_clean:
            row_l = conn.execute(
                "SELECT distance_km FROM school_locations WHERE school_id=? AND UPPER(TRIM(sub_village))=? LIMIT 1",
                (sid, s_clean)
            ).fetchone()
            if row_l and row_l['distance_km'] is not None:
                return str(row_l['distance_km'])
        if v_clean:
            row_l = conn.execute(
                "SELECT distance_km FROM school_locations WHERE school_id=? AND UPPER(TRIM(village))=? LIMIT 1",
                (sid, v_clean)
            ).fetchone()
            if row_l and row_l['distance_km'] is not None:
                return str(row_l['distance_km'])
        return ''

    def normalize_form_lvl(raw_f):
        s = str(raw_f or '').strip().upper().replace('.', '').replace('-', ' ')
        if any(k in s for k in ('FOUR', 'F4', 'FORM 4', 'IV')) or s == '4':
            return 'Form Four'
        if any(k in s for k in ('THREE', 'F3', 'FORM 3', 'III')) or s == '3':
            return 'Form Three'
        if any(k in s for k in ('TWO', 'F2', 'FORM 2', 'II')) or s == '2':
            return 'Form Two'
        if 'COMPLET' in s:
            return 'COMPLETED'
        return 'Form One'

    # ==========================================================================
    # SECTION 3: SHERIA YA VIDATO F1-F4 (FORM 4 IKIMALIZA -> F4=ATTENDED & ACTIVE)
    # ==========================================================================
    def compute_f1_f4_statuses(form_lvl, main_status='ACTIVE'):
        st = (main_status or 'ACTIVE').upper()
        if form_lvl == 'Form One':
            return st, '', '', ''
        if form_lvl == 'Form Two':
            return 'ATTENDED', st, '', ''
        if form_lvl == 'Form Three':
            return 'ATTENDED', 'ATTENDED', st, ''
        if form_lvl == 'Form Four':
            return 'ATTENDED', 'ATTENDED', 'ATTENDED', st
        if form_lvl == 'COMPLETED':
            return 'ATTENDED', 'ATTENDED', 'ATTENDED', 'ATTENDED'
        return st, '', '', ''


    def verify_head_password(pwd_input):
        if not pwd_input:
            return False
        from werkzeug.security import check_password_hash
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


    if request.method == 'POST':
        act = request.form.get('action', '')
        if act == 'add_admission':
            reg_no = request.form.get('reg_no', '').strip().upper()
            prems_no = request.form.get('prems_number', '').strip().upper()
            date_adm = request.form.get('date_admitted', '').strip()
            full_name = request.form.get('full_name', '').strip().upper()
            gender = request.form.get('gender', 'ME').strip().upper()
            dob = request.form.get('dob', '').strip()
            pob = request.form.get('place_of_birth', '').strip().upper()
            pri_sch = request.form.get('primary_school', '').strip().upper()
            form_lvl = normalize_form_lvl(request.form.get('form_level', 'Form One'))
            stream = request.form.get('stream', 'A').strip().upper()
            transfer_from = request.form.get('transfer_from', '').strip().upper()
            parent_name = request.form.get('parent_name', '').strip().upper()
            parent_phone = request.form.get('parent_phone', '').strip()
            parent_edu = request.form.get('parent_education', '').strip()
            parent_occ = request.form.get('parent_occupation', '').strip().upper()
            village = request.form.get('village', '').strip().upper()
            sub_village = request.form.get('sub_village', '').strip().upper()
            w_kg = request.form.get('weight_kg', '').strip()
            h_cm = request.form.get('height_cm', '').strip()
            dist_km = request.form.get('distance_km', '').strip() or lookup_location_distance(village, sub_village)
            orphan_st = request.form.get('orphan_status', 'HAPANA').strip()
            disab_st = request.form.get('disability_status', 'HAPANA').strip()
            sponsor = request.form.get('sponsor_org', '').strip().upper()
            adm_year = int(request.form.get('admission_year') or datetime.now().year)
            f1, f2, f3, f4 = compute_f1_f4_statuses(form_lvl, 'ACTIVE')
            custom_rem = request.form.get('admission_remarks', '').strip()
            rem = custom_rem if custom_rem else (f"Amehamia kutoka {transfer_from} mwaka {adm_year} ({form_lvl})" if transfer_from else f"Amesajiliwa {form_lvl} ({adm_year})")
            try:
                conn.execute("""
                    INSERT INTO students (
                        school_id, reg_no, prems_number, full_name, gender, form_level, stream,
                        dob, place_of_birth, primary_school, parent_name, parent_phone, parent_education,
                        parent_occupation, village, sub_village, weight_kg, height_cm, distance_km,
                        orphan_status, disability_status, sponsor_org, transfer_from, date_admitted,
                        admission_year, f1_status, f2_status, f3_status, f4_status, admission_remarks, status
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ACTIVE')
                """, (sid, reg_no, prems_no, full_name, gender, form_lvl, stream, dob, pob, pri_sch, parent_name, parent_phone, parent_edu, parent_occ, village, sub_village, w_kg, h_cm, dist_km, orphan_st, disab_st, sponsor, transfer_from, date_adm, adm_year, f1, f2, f3, f4, rem))
                conn.commit()
                msg = f"✅ Mwanafunzi {full_name} ({reg_no}) amesajiliwa kwenye {form_lvl}!"
            except Exception as e:
                msg = f"⚠️ Hitilafu: {str(e)}"

        elif act == 'delete_selected':
            head_pwd = request.form.get('head_password', '').strip()
            ids = [x for x in request.form.getlist('selected_ids') if str(x).strip()]
            if not verify_head_password(head_pwd):
                msg = "🔒 KOSA: Password ya Mkuu wa Shule si sahihi! Kufuta wanafunzi kumesitishwa."
            elif not ids:
                msg = "⚠️ Weka tiki kwenye checkbox za wanafunzi unaotaka kuwafuta kwanza."
            else:
                ph = ','.join(['?'] * len(ids))
                stu_tables = ['marks', 'results', 'student_marks', 'assessment_marks', 'student_subjects', 'attendance', 'fee_payments']
                for tbl in stu_tables:
                    try:
                        conn.execute(f"DELETE FROM {tbl} WHERE student_id IN ({ph})", ids)
                    except Exception:
                        try:
                            conn._conn.rollback()
                        except Exception:
                            pass

                conn.execute(f"DELETE FROM students WHERE school_id=? AND id IN ({ph})", [sid] + ids)

                # Safisha mabaki yote yatima ya wanafunzi na walimu waliofutwa kwenye database
                for tbl in stu_tables:
                    try:
                        conn.execute(f"DELETE FROM {tbl} WHERE student_id NOT IN (SELECT id FROM students)")
                    except Exception:
                        try:
                            conn._conn.rollback()
                        except Exception:
                            pass

                for t_tbl, col_n in [('teacher_subjects', 'teacher_id'), ('teacher_subjects', 'user_id'), ('class_teachers', 'teacher_id'), ('class_teachers', 'user_id')]:
                    try:
                        conn.execute(f"DELETE FROM {t_tbl} WHERE {col_n} NOT IN (SELECT id FROM users)")
                    except Exception:
                        try:
                            conn._conn.rollback()
                        except Exception:
                            pass

                conn.commit()
                msg = f"🗑️ Wanafunzi {len(ids)} wamefutwa kabisa kwenye database pamoja na mabaki yote yatima!"
       

        elif act == 'bulk_status_update':
            ids = request.form.getlist('selected_ids')
            new_st = request.form.get('bulk_new_status', '').strip().upper()
            rem_note = request.form.get('bulk_status_remark', '').strip()
            if not ids:
                msg = "⚠️ Weka tiki kwenye checkbox za wanafunzi unaotaka kuwabadilishia Status."
            elif new_st in ('ACTIVE', 'DROPPED', 'TRANSFERRED', 'DECEASED', 'COMPLETED'):
                ph = ','.join(['?'] * len(ids))
                for rw in conn.execute(f"SELECT id, form_level, admission_remarks FROM students WHERE school_id=? AND id IN ({ph})", [sid] + ids).fetchall():
                    f1, f2, f3, f4 = compute_f1_f4_statuses(rw['form_level'], new_st)
                    conn.execute("UPDATE students SET status=?, f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?",
                                 (new_st, f1, f2, f3, f4, rem_note or rw['admission_remarks'] or new_st, rw['id'], sid))
                conn.commit()
                msg = f"✅ Status ya wanafunzi {len(ids)} imebadilishwa kuwa {new_st}!"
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
                n_pri = keep_or_new('primary_school', True)
                raw_f = request.form.get('form_level', '').strip()
                n_form = normalize_form_lvl(raw_f) if raw_f else old['form_level']
                n_str = keep_or_new('stream', True, 'A')
                n_pname = keep_or_new('parent_name', True)
                n_pphone = keep_or_new('parent_phone', False)
                n_pedu = keep_or_new('parent_education', False)
                n_pocc = keep_or_new('parent_occupation', True)
                n_vil = keep_or_new('village', True)
                n_sub = keep_or_new('sub_village', True)
                n_w = keep_or_new('weight_kg', False)
                n_h = keep_or_new('height_cm', False)
                n_dist = keep_or_new('distance_km', False) or lookup_location_distance(n_vil, n_sub)
                n_orp = keep_or_new('orphan_status', False, 'HAPANA')
                n_dis = keep_or_new('disability_status', False, 'HAPANA')
                n_spo = keep_or_new('sponsor_org', True)
                n_st = keep_or_new('status', True, 'ACTIVE')
                n_rem = keep_or_new('admission_remarks', False)
                f1, f2, f3, f4 = compute_f1_f4_statuses(n_form, n_st)

                conn.execute("""
                    UPDATE students SET
                        reg_no=?, prems_number=?, date_admitted=?, full_name=?, gender=?,
                        dob=?, place_of_birth=?, primary_school=?, form_level=?, stream=?,
                        parent_name=?, parent_phone=?, parent_education=?, parent_occupation=?,
                        village=?, sub_village=?, weight_kg=?, height_cm=?, distance_km=?,
                        orphan_status=?, disability_status=?, sponsor_org=?, status=?,
                        f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=?
                    WHERE id=? AND school_id=?
                """, (
                    n_reg, n_prems, n_date, n_name, n_sex, n_dob, n_pob, n_pri, n_form, n_str,
                    n_pname, n_pphone, n_pedu, n_pocc, n_vil, n_sub, n_w, n_h, n_dist,
                    n_orp, n_dis, n_spo, n_st, f1, f2, f3, f4, n_rem, stu_id, sid
                ))
                conn.commit()
                msg = f"✅ Taarifa za {n_name} zimesasishwa!"
 
        elif act in ('bulk_upload_admission', 'confirm_bulk_duplicates'):
            import pandas as pd, json
            pending_rows = []
            decision = request.form.get('dup_decision', 'SKIP').strip().upper()

            if act == 'bulk_upload_admission':
                f = request.files.get('excel_file')
                if f and f.filename:
                    df = pd.read_excel(f).fillna('')
                    df.columns = [str(c).strip().upper() for c in df.columns]
                    for _, r in df.iterrows():
                        r_no = str(r.get('ADM NO', '')).strip().upper()
                        fname = str(r.get('JINA LA MWANAFUNZI', '')).strip().upper()
                        if not r_no or not fname:
                            continue
                        vil_v = str(r.get('KIJIJI', '')).strip().upper()
                        sub_v = str(r.get('KITONGOJI', '')).strip().upper()
                        pending_rows.append({
                            'reg_no': r_no,
                            'prems_number': str(r.get('PREMS NO', '')).strip().upper(),
                            'date_admitted': str(r.get('TAREHE YA KUPOKELEWA', '')).strip(),
                            'full_name': fname,
                            'gender': str(r.get('JINSI', 'ME')).strip().upper(),
                            'dob': str(r.get('TAREHE YA KUZALIWA', '')).strip(),
                            'place_of_birth': str(r.get('MAHALI ALIPOZALIWA', '')).strip().upper(),
                            'primary_school': str(r.get('SHULE YA MSINGI', '')).strip().upper(),
                            'form_level': normalize_form_lvl(r.get('KIDATO', 'Form One')),
                            'stream': str(r.get('MKONDO', 'A')).strip().upper(),
                            'admission_year': int(r.get('MWAKA') or datetime.now().year),
                            'transfer_from': str(r.get('SHULE ALIYOTOKA', '')).strip().upper(),
                            'parent_name': str(r.get('JINA LA MZAZI', '')).strip().upper(),
                            'parent_phone': str(r.get('SIMU YA MZAZI', '')).strip(),
                            'parent_education': str(r.get('ELIMU YA MZAZI', '')).strip(),
                            'parent_occupation': str(r.get('KAZI YA MZAZI', '')).strip().upper(),
                            'village': vil_v,
                            'sub_village': sub_v,
                            'weight_kg': str(r.get('UZITO (KG)', r.get('UZITO', r.get('WEIGHT', '')))).strip(),
                            'height_cm': str(r.get('UREFU (CM)', r.get('UREFU', r.get('HEIGHT', '')))).strip(),
                            'distance_km': str(r.get('UMBALI (KM)', r.get('UMBALI', r.get('DISTANCE', '')))).strip() or lookup_location_distance(vil_v, sub_v),
                            'orphan_status': str(r.get('YATIMA', 'HAPANA')).strip(),
                            'disability_status': str(r.get('ULEMAVU', 'HAPANA')).strip(),
                            'sponsor_org': str(r.get('SHIRIKA', '')).strip().upper(),
                            'admission_remarks': str(r.get('REMARKS', '')).strip()
                        })
            else:
                raw_json = request.form.get('staged_duplicates_json', '[]')
                try:
                    pending_rows = json.loads(raw_json)
                except Exception:
                    pending_rows = []
            existing_stus = conn.execute("SELECT id, reg_no, prems_number, full_name FROM students WHERE school_id=?", (sid,)).fetchall()
            exact_3_blocked = []
            partial_dups = []
            added_cnt = 0

            for item in pending_rows:
                i_reg = item['reg_no']
                i_prems = item['prems_number']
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
                        reasons = []
                        if same_name: reasons.append("Majina Matatu")
                        if same_prems: reasons.append("PREMS NO")
                        if same_reg: reasons.append("ADM NO")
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

                flvl = item['form_level']
                ayr = item['admission_year']
                tfrom = item['transfer_from']
                rem = item['admission_remarks'] or (f"Amehamia kutoka {tfrom} ({ayr})" if tfrom else f"Amesajiliwa {flvl} ({ayr})")
                f1, f2, f3, f4 = compute_f1_f4_statuses(flvl, 'ACTIVE')
                conn.execute("""
                    INSERT INTO students (
                        school_id, reg_no, prems_number, date_admitted, full_name, gender, dob,
                        place_of_birth, primary_school, form_level, stream, transfer_from,
                        parent_name, parent_phone, parent_education, parent_occupation,
                        village, sub_village, weight_kg, height_cm, distance_km,
                        orphan_status, disability_status, sponsor_org,
                        admission_year, f1_status, f2_status, f3_status, f4_status, admission_remarks, status
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ACTIVE')
                """, (
                    sid, i_reg, i_prems, item['date_admitted'], i_name, item['gender'], item['dob'],
                    item['place_of_birth'], item['primary_school'], flvl, item['stream'], tfrom,
                    item['parent_name'], item['parent_phone'], item['parent_education'], item['parent_occupation'],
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
                parts_msg.append(f"⛔ WAMEKATALIWA (ADM NO, PREMS NO na Majina vyote 3 vinafanana — hakiki taarifa zao): {', '.join(exact_3_blocked[:5])}.")
            if partial_dups:
                parts_msg.append(f"⚠️ Wanafunzi {len(partial_dups)} wana baadhi ya taarifa zinazofanana — tafadhali amua chini kama upakie au uruke!")
            msg = " ".join(parts_msg)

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
                msg = f"🎓 Wanafunzi {cnt} wa SIS Form One wamepakiwa!"

        elif act == 'admit_from_sis':
            pool_id = request.form.get('pool_id')
            p_row = conn.execute("SELECT * FROM sis_form_one_pool WHERE id=? AND school_id=?", (pool_id, sid)).fetchone()
            if p_row and not p_row['is_admitted']:
                yr = p_row['admission_year'] or datetime.now().year
                tot_cnt = conn.execute("SELECT COUNT(*) AS c FROM students WHERE school_id=?", (sid,)).fetchone()['c'] + 1
                reg_code = (school['reg_number'] or 'S2878').replace('.', '').upper()
                auto_adm = f"{reg_code}/{tot_cnt:04d}/{yr}"
                today_str = datetime.now().strftime('%Y-%m-%d')
                dist_v = lookup_location_distance(p_row['village'], p_row['sub_village'])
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
                msg = f"✅ {p_row['full_name']} amekubaliwa (ADMITTED) kwa Namba {auto_adm}!"
        elif act == 'promote_smart':
            head_pwd = request.form.get('head_password', '').strip()
            if not verify_head_password(head_pwd):
                msg = "🔒 KOSA: Password ya Mkuu wa Shule si sahihi! Kupandisha vidato kumesitishwa."
            else:
                ids = [x for x in request.form.getlist('selected_ids') if str(x).strip()]
                from_form_sel = request.form.get('from_form', '').strip()
                to_form_sel = request.form.get('to_form', '').strip()
                y_filter = request.form.get('filter_year', 'ALL').strip()
                next_map = {'Form One': 'Form Two', 'Form Two': 'Form Three', 'Form Three': 'Form Four', 'Form Four': 'COMPLETED'}

                if ids:
                    ph = ','.join(['?'] * len(ids))
                    targets = conn.execute(f"SELECT id, form_level FROM students WHERE school_id=? AND status='ACTIVE' AND id IN ({ph})", [sid] + ids).fetchall()
                elif from_form_sel:
                    q_p = "SELECT id, form_level FROM students WHERE school_id=? AND status='ACTIVE' AND form_level=?"
                    p_list = [sid, from_form_sel]
                    if y_filter and y_filter != 'ALL':
                        q_p += " AND CAST(COALESCE(admission_year, 2026) AS TEXT)=?"
                        p_list.append(y_filter)
                    targets = conn.execute(q_p, tuple(p_list)).fetchall()
                else:
                    targets = []

                if not targets:
                    msg = "⚠️ HAKUNA ALIYEPANDISHWA: Tafadhali weka tiki kwenye checkbox au chagua 'Kidato Anachotoka'!"
                else:
                    p_cnt = 0
                    for t in targets:
                        cur_norm = normalize_form_lvl(t['form_level'])
                        target_nxt = to_form_sel if to_form_sel else next_map.get(cur_norm)
                        if cur_norm == 'Form Four' and target_nxt == 'Form Four':
                            conn.execute(
                                "UPDATE students SET f1_status='ATTENDED', f2_status='ATTENDED', f3_status='ATTENDED', f4_status='ATTENDED', admission_remarks='ACTIVE', status='ACTIVE' WHERE id=? AND school_id=?",
                                (t['id'], sid)
                            )
                            p_cnt += 1
                        elif target_nxt and target_nxt != cur_norm:
                            st_new = 'COMPLETED' if target_nxt == 'COMPLETED' else 'ACTIVE'
                            f1, f2, f3, f4 = compute_f1_f4_statuses(target_nxt, st_new)
                            rem_new = 'COMPLETED' if target_nxt == 'COMPLETED' else 'ACTIVE'
                            conn.execute(
                                "UPDATE students SET form_level=?, status=?, f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?",
                                (target_nxt, st_new, f1, f2, f3, f4, rem_new, t['id'], sid)
                            )
                            p_cnt += 1
                    conn.commit()
                    if p_cnt > 0:
                        msg = f"🎓 MAFANIKIO: Wanafunzi {p_cnt} wamepandishwa hadi {to_form_sel or 'Kidato Kinachofuata'}!"
                    else:
                        msg = "⚠️ HAKUNA ALIYEBADILIKA: Hakikisha 'Kidato Anachoenda' ni cha juu kuliko alichopo sasa."

        elif act == 'demote_smart':
            head_pwd = request.form.get('head_password', '').strip()
            if not verify_head_password(head_pwd):
                msg = "🔒 KOSA: Password ya Mkuu wa Shule si sahihi! Kurudisha nyuma kumesitishwa."
            else:
                ids = [x for x in request.form.getlist('selected_ids') if str(x).strip()]
                single_id = request.form.get('single_student_id', '').strip()
                if single_id and single_id not in ids:
                    ids.append(single_id)
                demote_mode = request.form.get('demote_mode', 'REPEATER').strip().upper()
                from_form_sel = request.form.get('from_form', '').strip()
                to_form_sel = request.form.get('to_form', '').strip()
                prev_map = {'Form Two': 'Form One', 'Form Three': 'Form Two', 'Form Four': 'Form Three', 'COMPLETED': 'Form Four'}

                if ids:
                    ph = ','.join(['?'] * len(ids))
                    targets = conn.execute(f"SELECT id, form_level FROM students WHERE school_id=? AND id IN ({ph})", [sid] + ids).fetchall()
                elif from_form_sel:
                    targets = conn.execute("SELECT id, form_level FROM students WHERE school_id=? AND form_level=? AND status='ACTIVE'", (sid, from_form_sel)).fetchall()
                else:
                    targets = []

                if not targets:
                    msg = "⚠️ HAKUNA ALIYERUDISHWA: Tafadhali weka tiki (Checkbox) kwenye wanafunzi au chagua 'Kidato Anachotoka'!"
                else:
                    d_cnt = 0
                    for t in targets:
                        cur_norm = normalize_form_lvl(t['form_level'])
                        target_prv = to_form_sel if to_form_sel else prev_map.get(cur_norm)
                        if target_prv and target_prv != cur_norm:
                            f1, f2, f3, f4 = compute_f1_f4_statuses(target_prv, 'ACTIVE')
                            rem_val = 'REPEATER' if demote_mode == 'REPEATER' else 'ACTIVE'
                            conn.execute(
                                "UPDATE students SET form_level=?, status='ACTIVE', f1_status=?, f2_status=?, f3_status=?, f4_status=?, admission_remarks=? WHERE id=? AND school_id=?",
                                (target_prv, f1, f2, f3, f4, rem_val, t['id'], sid)
                            )
                            d_cnt += 1
                    conn.commit()
                    if d_cnt > 0:
                        msg = f"✅ MAFANIKIO: Wanafunzi {d_cnt} wamerudishwa hadi {to_form_sel or 'Kidato cha Nyuma'} (Remarks: {'REPEATER' if demote_mode=='REPEATER' else 'ACTIVE'})!"
                    else:
                        msg = "⚠️ HAKUNA ALIYEBADILIKA: Hakikisha 'Kidato Anachorudishwa' ni cha chini kuliko alichopo sasa."

    sel_year = request.args.get('year', 'ALL')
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

    return render_template('admission_book.html', school=school, students=students_list, sis_pool=sis_pool, sel_year=sel_year, sel_form=sel_form, years=[str(r['y']) for r in years_rows] or [str(datetime.now().year)], msg=msg)


def build_styled_excel(headers, rows, sheet_name="Sheet1", unlock_from_col=None):
    import io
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

    # 1. Andika Vichwa (Headers) - Vimefungwa (Locked) visiharibiwe
    ws.append(headers)
    for col_idx, h_val in enumerate(headers, start=1):
        c = ws.cell(row=1, column=col_idx)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.border = cell_border
        c.protection = Protection(locked=True)

    # 2. Andika Data & Weka Borders + Fungua Seli Zinazoruhusiwa
    for r_idx, r_data in enumerate(rows, start=2):
        ws.append(list(r_data))
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=r_idx, column=col_idx)
            c.font = body_font
            c.border = cell_border
            c.alignment = Alignment(vertical='center', wrap_text=True)
            is_unlocked = (unlock_from_col is not None and col_idx >= unlock_from_col)
            c.protection = Protection(locked=not is_unlocked)

    # Fungua mistari 200 ya ziada chini ikiwa karatasi imeruhusiwa kujazwa
    if unlock_from_col is not None:
        start_extra = len(rows) + 2
        for r_idx in range(start_extra, start_extra + 200):
            for col_idx in range(unlock_from_col, len(headers) + 1):
                ws.cell(row=r_idx, column=col_idx).protection = Protection(locked=False)

    # 3. Tanua Kila Safu (Auto-Fit Column Width)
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
        rows = conn.execute("""SELECT reg_no AS 'Admission No', prems_number AS 'PREMS No', full_name AS 'Majina Kamili',
                                      gender AS 'Jinsi', umri AS 'Umri', form_level AS 'Kidato', stream AS 'Mkondo',
                                      combination AS 'Mchepuo', village AS 'Kijiji', sub_village AS 'Kitongoji',
                                      distance_km AS 'Umbali (Km)', parent_name AS 'Mzazi', parent_phone AS 'Simu ya Mzazi'
                               FROM students WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY full_name""", (sid, cls_filter)).fetchall()
        filename = f"Wanafunzi_{cls_filter.replace(' ', '_')}.xlsx"
    else:
        rows = conn.execute("""SELECT reg_no AS 'Admission No', prems_number AS 'PREMS No', full_name AS 'Majina Kamili',
                                      gender AS 'Jinsi', umri AS 'Umri', form_level AS 'Kidato', stream AS 'Mkondo',
                                      combination AS 'Mchepuo', village AS 'Kijiji', sub_village AS 'Kitongoji',
                                      distance_km AS 'Umbali (Km)', parent_name AS 'Mzazi', parent_phone AS 'Simu ya Mzazi'
                               FROM students WHERE school_id=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY form_level, full_name""", (sid,)).fetchall()
        filename = "Wanafunzi_Wote.xlsx"
    conn.close()

    data = [dict(r) for r in rows] or [{'Admission No': 'KBJ/S0001/2026', 'PREMS No': '', 'Majina Kamili': 'MFANO WA MWANAFUNZI', 'Jinsi': 'M', 'Umri': '14', 'Kidato': cls_filter or 'Form One', 'Mkondo': 'A', 'Mchepuo': 'GENERAL', 'Kijiji': '', 'Kitongoji': '', 'Umbali (Km)': 0, 'Mzazi': '', 'Simu ya Mzazi': ''}]
    headers = list(data[0].keys())
    rows_list = [[d.get(h, '') for h in headers] for d in data]
    excel_io = build_styled_excel(headers, rows_list, sheet_name='Wanafunzi')
    return send_file(excel_io, download_name=filename, as_attachment=True, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ==============================================================================
# SEHEMU YA 6: WALIMU (STAFF - SAFU 18 ZA UTUMISHI/PEPMIS, UPDATE & EXCEL)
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
        ("status", "TEXT DEFAULT 'ACTIVE'")
    ]
    for c, t in cols:
        try: conn.execute(f"ALTER TABLE teachers ADD COLUMN {c} {t}")
        except Exception: pass
    conn.commit()

@app.route('/teachers', methods=['GET', 'POST'])
def teachers():
    if 'user_id' not in session: return redirect(url_for('login'))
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
                                    current_rank, rank_date, phone, work_station, email, nida_no, role_title, status
                                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ACTIVE')''', (sid, *vals))
                conn.commit()
                msg = "Mwalimu amesajiliwa kikamilifu!"
            else:
                conn.execute('''UPDATE teachers SET first_name=?, middle_name=?, last_name=?, full_name=?, gender=?,
                                tsc_no=?, check_no=?, date_of_birth=?, employment_date=?, confirmation_date=?,
                                education_level=?, salary_scale=?, current_rank=?, rank_date=?, phone=?,
                                work_station=?, email=?, nida_no=?, role_title=?, status=?
                                WHERE id=? AND school_id=?''', (*vals, request.form.get('status', 'ACTIVE'), request.form['teacher_id'], sid))
                conn.commit()
                msg = "Taarifa zote za mwalimu zimesasishwa!"
            return redirect(url_for('teachers', msg=msg))

        elif act == 'bulk_delete_teachers':
            ids = request.form.getlist('selected_teacher_ids')
            if ids:
                ph = ','.join('?'*len(ids))
                conn.execute(f"DELETE FROM teachers WHERE id IN ({ph}) AND school_id=?", (*ids, sid))
                conn.commit()
            return redirect(url_for('teachers', msg="Mwalimu/Walimu wamefutwa!"))

        elif act == 'bulk_upload_teachers' and 'excel_file' in request.files:
            df = pd.read_excel(request.files['excel_file']).fillna('')
            for _, r in df.iterrows():
                fn = str(r.get('jina_la_kwanza', '')).strip().upper()
                ln = str(r.get('jina_la_mwisho', '')).strip().upper()
                if not fn or not ln: continue
                mn = str(r.get('jina_la_kati', '')).strip().upper()
                gen = 'M' if str(r.get('jinsi', 'M')).strip().upper() in ['M', 'ME', 'MALE'] else 'F'
                phn = str(r.get('namba_ya_simu', '')).replace('.0', '').strip()
                if phn and not phn.startswith('0') and len(phn) == 9: phn = '0' + phn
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

@app.route('/teachers/download_excel')
def download_teachers_excel():
    if 'user_id' not in session: return redirect(url_for('login'))
    conn = get_db()
    ensure_teacher_columns(conn)
    sql = '''SELECT first_name AS jina_la_kwanza, middle_name AS jina_la_kati, last_name AS jina_la_mwisho,
                    gender AS jinsi, tsc_no AS tsc_na, check_no AS check_namba,
                    date_of_birth AS tarehe_ya_kuzaliwa, employment_date AS tarehe_ya_kuajiriwa,
                    confirmation_date AS tarehe_ya_kuthibitishwa_kazini, education_level AS elimu,
                    salary_scale AS ngazi_ya_mshahara, current_rank AS cheo_cha_muundo_cha_sasa,
                    rank_date AS tarehe_ya_cheo_cha_sasa, phone AS namba_ya_simu,
                    work_station AS kituo_cha_kazi, email AS barua_pepe, nida_no AS nida
             FROM teachers WHERE school_id=? ORDER BY id ASC'''
    df = pd.read_sql_query(sql, conn, params=(session['school_id'],))
    conn.close()
    if df.empty:
        cols = ['jina_la_kwanza','jina_la_kati','jina_la_mwisho','jinsi','tsc_na','check_namba','tarehe_ya_kuzaliwa','tarehe_ya_kuajiriwa','tarehe_ya_kuthibitishwa_kazini','elimu','ngazi_ya_mshahara','cheo_cha_muundo_cha_sasa','tarehe_ya_cheo_cha_sasa','namba_ya_simu','kituo_cha_kazi','barua_pepe','nida']
        df = pd.DataFrame(columns=cols)
    headers = list(data[0].keys())
    rows_list = [[d.get(h, '') for h in headers] for d in data]
    excel_io = build_styled_excel(headers, rows_list, sheet_name='Walimu')
    return send_file(excel_io, download_name=filename, as_attachment=True, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ==============================================================================
# SEHEMU YA 7: USIMAMIZI WA WATUMIAJI (MANAGE USERS)
# ==============================================================================
@app.route('/users', methods=['GET', 'POST'])
def users():
    return redirect(url_for('users_admin'))
    
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()

    if request.method == 'POST':
        action = request.form.get('action', '')

        if action == 'add_user':
            fn = request.form.get('full_name', '').strip()
            un = request.form.get('username', '').strip().lower()
            rl = request.form.get('role', 'subject teacher')
            if fn and un:
                try:
                    conn.execute("INSERT INTO users (school_id, username, password, full_name, role) VALUES (?, ?, '1234', ?, ?)",
                                 (sid, un, fn, rl))
                    conn.commit()
                except sqlite3.IntegrityError:
                    pass

        elif action == 'update_role':
            uid = request.form.get('user_id')
            new_role = request.form.get('role')
            conn.execute("UPDATE users SET role=? WHERE id=? AND school_id=?", (new_role, uid, sid))
            conn.commit()

        elif action == 'toggle_status':
            uid = request.form.get('user_id')
            curr = conn.execute("SELECT status FROM users WHERE id=?", (uid,)).fetchone()
            if curr:
                new_st = 'Inactive' if curr['status'] == 'Active' else 'Active'
                conn.execute("UPDATE users SET status=? WHERE id=? AND school_id=?", (new_st, uid, sid))
                conn.commit()

        elif action == 'reset_password':
            uid = request.form.get('user_id')
            conn.execute("UPDATE users SET password='1234' WHERE id=? AND school_id=?", (uid, sid))
            conn.commit()

        return redirect(url_for('users'))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    user_list = conn.execute("SELECT * FROM users WHERE school_id=? ORDER BY id", (sid,)).fetchall()
    conn.close()
    return render_template('users.html', school=school, users=user_list)

# ==============================================================================
# SEHEMU YA 8: SCHOOL INVENTORY (VITABU VYA SHULE, UGAWAJI & MAREJESHO)
# ==============================================================================
@app.route('/inventory', methods=['GET', 'POST'])
def inventory():
    if 'user_id' not in session: return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('ADMIN', 'HEAD', 'SUPERADMIN', 'PRINCIPAL') for r in u_roles):
        return redirect(url_for('dashboard'))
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
                b_name = ''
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
            issue_id = int(request.form['issue_id'])
            conn.execute("UPDATE book_issues SET status='LOST' WHERE id=? AND school_id=?", (issue_id, sid))
            conn.commit()

        elif act == 'delete_book':
            conn.execute("DELETE FROM school_books WHERE id=? AND school_id=?", (request.form['book_id'], sid))
            conn.commit()

        return redirect(url_for('inventory', tab=active_tab))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY name", (sid,)).fetchall()
    books = conn.execute("SELECT * FROM school_books WHERE school_id=? ORDER BY form_level, subject_name, title", (sid,)).fetchall()
    teachers = conn.execute("SELECT id, full_name FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()
    students = conn.execute("SELECT id, reg_no, full_name, form_level, stream FROM students WHERE school_id=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY form_level, stream, full_name", (sid,)).fetchall()
    issues = conn.execute('''SELECT bi.*, sb.title AS book_title, sb.subject_name, sb.form_level
                             FROM book_issues bi JOIN school_books sb ON bi.book_id = sb.id
                             WHERE bi.school_id=? ORDER BY bi.id DESC''', (sid,)).fetchall()
    conn.close()
    return render_template('inventory.html', school=school, subjects=subjects, books=books,
                           teachers=teachers, students=students, issues=issues, active_tab=active_tab)

# ==============================================================================
# SEHEMU YA 9: RATIBA YA VIPINDI (TEMPLATE HEADER, VIGEZO, ACTIVITIES & GENERAL)
# ==============================================================================
def format_teacher_tt(full_name):
    if not full_name: return ''
    parts = [p.strip() for p in full_name.split() if p.strip()]
    if len(parts) == 1:
        return f"({parts[0].capitalize()})"
    initials = ".".join([p[0].upper() for p in parts[:-1]]) + "."
    surname = parts[-1].capitalize()
    return f"({initials} {surname})"

@app.route('/timetable', methods=['GET', 'POST'])
def timetable():
    if 'user_id' not in session: return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('ADMIN', 'HEAD', 'SUPERADMIN', 'PRINCIPAL') for r in u_roles):
        return redirect(url_for('dashboard'))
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
    try: conn.execute("ALTER TABLE timetable_periods ADD COLUMN period_label TEXT DEFAULT ''")
    except Exception: pass
    try: conn.execute("ALTER TABLE timetable_periods ADD COLUMN slot_type TEXT DEFAULT 'PERIOD'")
    except Exception: pass
    try: conn.execute("ALTER TABLE timetable_allocations ADD COLUMN form_level TEXT DEFAULT 'Form One'")
    except Exception: pass
    try: conn.execute("ALTER TABLE schools ADD COLUMN tt_locked INTEGER DEFAULT 0")
    except Exception: pass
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

    if request.method == 'POST':
        act = request.form.get('action')
        view_mode = request.form.get('view_mode', view_mode)
        sel_cls = request.form.get('form_level', sel_cls)
        sel_str = request.form.get('stream', sel_str)
        is_locked = conn.execute("SELECT tt_locked FROM schools WHERE id=?", (sid,)).fetchone()['tt_locked']
        if act == 'toggle_lock':
            new_st = 0 if is_locked else 1
            conn.execute("UPDATE schools SET tt_locked=? WHERE id=?", (new_st, sid))
            conn.commit()
            msg = "🔒 Ratiba imefungwa (LOCKED)! Haitabadilika hadi uifungue." if new_st else "🔓 Ratiba imefunguliwa (UNLOCKED) kwa marekebisho."
            return redirect(url_for('timetable', view=view_mode, form_level=sel_cls, stream=sel_str, teacher_id=sel_tch, student_id=sel_stu, msg=msg))

        if is_locked and act in ('auto_generate', 'add_slot', 'delete_slot', 'assign_bulk_activity'):
            return redirect(url_for('timetable', view=view_mode, form_level=sel_cls, stream=sel_str, teacher_id=sel_tch, student_id=sel_stu, msg="⚠️ Ratiba IMEFUNGWA (LOCKED)! Bonyeza 'Unlock Ratiba' kwanza."))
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
                    if ex: conn.execute("UPDATE timetable_allocations SET periods_per_week=?, rule_type=? WHERE id=?", (cnt, rules_str, ex['id']))
                    else: conn.execute("INSERT INTO timetable_allocations (school_id, item_type, form_level, subject_id, periods_per_week, rule_type) VALUES (?,'SUBJECT',?,?,?,?)", (sid, target_fl, sub_id, cnt, rules_str))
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

        elif act == 'auto_generate':
            import random
            conn.commit()
            conn.execute("DELETE FROM school_timetable WHERE school_id=? AND custom_label=''", (sid,))
            all_p = conn.execute("SELECT period_no, slot_type FROM timetable_periods WHERE school_id=? ORDER BY period_no", (sid,)).fetchall()
            teaching_p = [r['period_no'] for r in all_p if r['slot_type'] != 'BREAK']
            valid_pairs = [(all_p[i]['period_no'], all_p[i+1]['period_no']) for i in range(len(all_p) - 1)
                           if all_p[i]['slot_type'] != 'BREAK' and all_p[i+1]['slot_type'] != 'BREAK']

            early_morn_p = teaching_p[:4]
            late_morn_p = teaching_p[4:6]
            aft_p = teaching_p[6:]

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
    conn.close()
    days = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY']
    return render_template('timetable.html', school=school, streams=streams, subjects=subjects, teachers=teachers,
                           students=students, grid=grid, days=days, periods=periods, view_mode=view_mode,
                           sel_cls=sel_cls, sel_str=sel_str, sel_tch=sel_tch, sel_stu=sel_stu,
                           student_obj=student_obj, student_sub_ids=student_sub_ids,
                           sub_allocs=sub_allocs, activities=activities, format_teacher_tt=format_teacher_tt, msg=msg)

# ==============================================================================
# SEHEMU YA 10: MITIHANI, ALAMA & PICHA/SAINI/MUHURI (EXAMS & UPLOADS)
# ==============================================================================
def calc_necta_grade(score):
    if score is None or score == '': return ('-', 0)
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

    import pandas as pd, io
    from flask import send_file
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
        for st in stus:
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
    sheet_type = request.args.get('sheet_type', 'isal')  # 'isal' au 'collective'
    out_fmt = request.args.get('fmt', 'html')            # 'html' (PDF/Print) au 'excel'

    ex_obj = conn.execute("SELECT * FROM school_exams WHERE id=? AND school_id=?", (ex_id, sid)).fetchone()
    if not ex_obj:
        conn.close()
        return redirect(url_for('exams', tab='tab4', msg="Chagua mtihani kwanza!"))

    sub_obj = conn.execute("SELECT * FROM subjects WHERE id=?", (sub_id,)).fetchone() if sub_id else None
    sub_name = sub_obj['name'] if sub_obj else 'ALL SUBJECTS'

    # Vuta watahiniwa waliosajiliwa kwenye mtihani huu (S0001...)
    cands = conn.execute('''SELECT ec.sn, ec.candidate_no, st.id AS student_id, st.full_name, st.gender, st.stream
                            FROM exam_candidates ec
                            JOIN students st ON ec.student_id = st.id
                            WHERE ec.exam_id=? AND ec.school_id=?
                            ORDER BY ec.sn ASC''', (ex_id, sid)).fetchall()

    if sheet_type == 'collective':
        # Mitihani yote ya kidato, muhula na mwaka huo (TEST1, TEST2, MIDI, EXAM1...)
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
            import pandas as pd, io
            from flask import send_file
            df = pd.DataFrame(rows)
            headers = list(df.columns)
            rows_list = df.fillna('').values.tolist()
            excel_io = build_styled_excel(headers, rows_list, sheet_name='Marks', unlock_from_col=4)
            fname = f"Marks_{ex_obj['form_level'].replace(' ','')}_{ex_obj['exam_name'].replace(' ','_')}.xlsx"
            return send_file(excel_io, as_attachment=True, download_name=fname, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

        conn.close()
        return render_template('print_exam_sheet.html', school=school, ex=ex_obj, sub_name=sub_name,
                               sheet_type='collective', cols=[te['exam_name'].upper() for te in all_term_exams], rows=rows)

    else:
        # ISAL (INDIVIDUAL SUBJECT ATTENDANCE LIST)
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
            from flask import send_file
            df = pd.DataFrame(rows)
            headers = list(df.columns)
            rows_list = df.fillna('').values.tolist()
            excel_io = build_styled_excel(headers, rows_list, sheet_name='ISAL')
            conn.close()
            return send_file(excel_io, as_attachment=True, download_name=f"ISAL_{sub_name}_{ex_obj['form_level']}.xlsx",
                             mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
  
        conn.close()
        return render_template('print_exam_sheet.html', school=school, ex=ex_obj, sub_name=sub_name,
                               sheet_type='isal', cols=[], rows=rows)


@app.route('/exams', methods=['GET', 'POST'])
def exams():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    u_role = session.get('role', '')
    scope = get_user_scope(conn, sid)

    can_manage_exams = (u_role in ('ADMIN', 'HEAD'))
    is_admin_head = can_manage_exams

    for sql_col in [
        "ALTER TABLE schools ADD COLUMN logo_path TEXT DEFAULT ''",
        "ALTER TABLE school_exams ADD COLUMN is_locked INTEGER DEFAULT 1",
        "ALTER TABLE exam_marks ADD COLUMN entered_by TEXT DEFAULT ''"
    ]:
        try:
            conn.execute(sql_col)
        except Exception:
            pass
    conn.execute("UPDATE school_exams SET exam_year=? WHERE exam_year IS NULL OR exam_year=''", (datetime.now().year,))
    conn.execute("UPDATE school_exams SET is_locked=1 WHERE is_locked IS NULL")

    conn.execute('''CREATE TABLE IF NOT EXISTS exam_global_locks (
        school_id INTEGER, item_type TEXT, item_val TEXT, is_active INTEGER DEFAULT 0,
        PRIMARY KEY (school_id, item_type, item_val)
    )''')
    cur_yr = datetime.now().year
    avail_years = [str(cur_yr), str(cur_yr - 1)]
    avail_forms = ['Form One', 'Form Two', 'Form Three', 'Form Four']
    avail_terms = ['Term I', 'Term II']

    for y in avail_years:
        def_y = 1 if y == str(cur_yr) else 0
        conn.execute("INSERT OR IGNORE INTO exam_global_locks (school_id, item_type, item_val, is_active) VALUES (?,?,?,?)", (sid, 'YEAR', y, def_y))
    for f in avail_forms:
        conn.execute("INSERT OR IGNORE INTO exam_global_locks (school_id, item_type, item_val, is_active) VALUES (?,?,?,0)", (sid, 'FORM', f))
    for t in avail_terms:
        conn.execute("INSERT OR IGNORE INTO exam_global_locks (school_id, item_type, item_val, is_active) VALUES (?,?,?,0)", (sid, 'TERM', t))
    conn.commit()

    gl_rows = conn.execute("SELECT item_type, item_val, is_active FROM exam_global_locks WHERE school_id=?", (sid,)).fetchall()
    global_locks = {'YEAR': {}, 'FORM': {}, 'TERM': {}}
    for gr in gl_rows:
        global_locks[gr['item_type']][gr['item_val']] = gr['is_active']

    msg = request.args.get('msg', '')
    tab = request.args.get('tab', 'tab1')
    sel_exam_id = request.args.get('exam_id', '')
    sel_sub_id = request.args.get('subject_id', '')
    sel_stream = request.args.get('stream', 'ALL')

    t3_year = request.args.get('t3_year', 'ALL')
    t3_form = request.args.get('t3_form', 'ALL')
    t3_term = request.args.get('t3_term', 'ALL')

    if request.method == 'POST':
        act = request.form.get('action')

        if act == 'register_candidates' and (can_manage_exams or u_role == 'ACADEMIC'):
            ex_id_c = request.form.get('exam_id')
            sort_mode = request.form.get('sort_mode', 'F_FIRST')
            prefix_str = request.form.get('cand_prefix', 'S').strip().upper() or 'S'
            start_num = int(request.form.get('start_num', 1) or 1)

            ex_obj = conn.execute("SELECT * FROM school_exams WHERE id=? AND school_id=?", (ex_id_c, sid)).fetchone()
            if not ex_obj:
                return redirect(url_for('exams', tab='tab1', msg="Tafadhali chagua mtihani kwanza!"))

            # Vuta wanafunzi ACTIVE wa kidato husika kutoka kwenye hifadhi ya wanafunzi waliodahiliwa
            stus = conn.execute('''SELECT id, reg_no, full_name, gender, stream FROM students
                                   WHERE school_id=? AND form_level=? AND status='ACTIVE' ''',
                                (sid, ex_obj['form_level'])).fetchall()

            if sort_mode == 'F_FIRST':
                stus = sorted(stus, key=lambda x: (0 if str(x['gender']).upper().startswith('F') else 1, str(x['full_name']).upper()))
            elif sort_mode == 'M_FIRST':
                stus = sorted(stus, key=lambda x: (0 if str(x['gender']).upper().startswith('M') else 1, str(x['full_name']).upper()))
            elif sort_mode == 'ALPHA':
                stus = sorted(stus, key=lambda x: str(x['full_name']).upper())
            else:
                stus = sorted(stus, key=lambda x: str(x['reg_no']).upper())

            conn.execute("DELETE FROM exam_candidates WHERE exam_id=? AND school_id=?", (ex_id_c, sid))
            for idx, st in enumerate(stus, start=1):
                num_val = start_num + idx - 1
                c_no = f"{prefix_str}{num_val:04d}"
                conn.execute('''INSERT INTO exam_candidates (school_id, exam_id, student_id, candidate_no, sn)
                                VALUES (?,?,?,?,?)''', (sid, ex_id_c, st['id'], c_no, idx))
            conn.commit()
            return redirect(url_for('exams', tab='tab1', exam_id=ex_id_c,
                                    msg=f"Watahiniwa {len(stus)} wa {ex_obj['form_level']} wamesajiliwa ({prefix_str}{start_num:04d} - {prefix_str}{(start_num+len(stus)-1):04d})!"))

        elif act == 'create_exam' and can_manage_exams:
            ex_name = request.form['exam_name'].strip()
            f_lvls = request.form.getlist('form_levels')
            term_vals = request.form.getlist('terms')
            yr_val = int(request.form.get('exam_year', cur_yr))
            sub_ids = request.form.getlist('subject_ids')

            if not f_lvls or not term_vals:
                return redirect(url_for('exams', tab='tab2', msg="Tafadhali chagua angalau Kidato kimoja na Muhula mmoja!"))

            created_cnt = 0
            for f_lvl in f_lvls:
                for t_val in term_vals:
                    cur = conn.execute('''INSERT INTO school_exams (school_id, exam_name, exam_category, form_level, term, exam_year, is_locked)
                                          VALUES (?,?,?,?,?,?,1)''', (sid, ex_name, 'SCHOOL', f_lvl, t_val, yr_val))
                    new_ex_id = cur.lastrowid
                    for s_id in sub_ids:
                        conn.execute("INSERT OR IGNORE INTO exam_subjects (exam_id, subject_id) VALUES (?,?)", (new_ex_id, s_id))
                    created_cnt += 1
            conn.commit()
            return redirect(url_for('exams', tab='tab2', msg=f"Mitihani {created_cnt} ya '{ex_name}' imesajiliwa (LOCKED)!"))

        elif act == 'toggle_exam_lock' and can_manage_exams:
            ex_id_lk = request.form.get('exam_id')
            new_st = int(request.form.get('new_lock_state', 1))
            conn.execute("UPDATE school_exams SET is_locked=? WHERE id=? AND school_id=?", (new_st, ex_id_lk, sid))
            conn.commit()
            st_lbl = "ACTIVE (Umefunguliwa)" if new_st == 0 else "LOCKED (Umefungwa)"
            return redirect(url_for('exams', tab='tab2', msg=f"Hali ya mtihani imebadilishwa kuwa: {st_lbl}"))

        elif act == 'toggle_global_lock' and can_manage_exams:
            i_type = request.form.get('item_type')
            i_val = request.form.get('item_val')
            new_act = int(request.form.get('new_active', 1))
            conn.execute("UPDATE exam_global_locks SET is_active=? WHERE school_id=? AND item_type=? AND item_val=?",
                         (new_act, sid, i_type, i_val))
            conn.commit()
            st_msg = f"{i_val} imefunguliwa (ACTIVE - Kijani)!" if new_act == 1 else f"{i_val} imefungwa (LOCKED - Nyekundu)!"
            return redirect(url_for('exams', tab='tab2', msg=st_msg))
        elif act == 'delete_selected_exams' and can_manage_exams:
            del_ids = request.form.getlist('del_exam_ids')
            for did in del_ids:
                conn.execute("DELETE FROM exam_marks WHERE exam_id=? AND school_id=?", (did, sid))
                conn.execute("DELETE FROM exam_subjects WHERE exam_id=?", (did,))
                conn.execute("DELETE FROM exam_candidates WHERE exam_id=? AND school_id=?", (did, sid))
                conn.execute("DELETE FROM school_exams WHERE id=? AND school_id=?", (did, sid))
            conn.commit()
            return redirect(url_for('exams', tab='tab2', msg=f"Mitihani {len(del_ids)} imefutwa!"))

        elif act == 'upload_assets' and can_manage_exams:
            up_dir = os.path.join(BASE_DIR, 'static', 'uploads')
            os.makedirs(up_dir, exist_ok=True)
            logo_f = request.files.get('school_logo')
            sign_f, stamp_f, stu_f = request.files.get('head_sign'), request.files.get('school_stamp'), request.files.get('student_photo')
            stu_id_up = request.form.get('photo_student_id')
            if logo_f and logo_f.filename:
                logo_f.save(os.path.join(up_dir, f"logo_{sid}.png"))
                conn.execute("UPDATE schools SET logo_path=? WHERE id=?", (f"uploads/logo_{sid}.png", sid))
            if sign_f and sign_f.filename:
                sign_f.save(os.path.join(up_dir, f"sign_{sid}.png"))
                conn.execute("UPDATE schools SET head_sign=? WHERE id=?", (f"uploads/sign_{sid}.png", sid))
            if stamp_f and stamp_f.filename:
                stamp_f.save(os.path.join(up_dir, f"stamp_{sid}.png"))
                conn.execute("UPDATE schools SET school_stamp=? WHERE id=?", (f"uploads/stamp_{sid}.png", sid))
            if stu_f and stu_f.filename and stu_id_up:
                stu_f.save(os.path.join(up_dir, f"stu_{stu_id_up}.png"))
                conn.execute("UPDATE students SET photo_path=? WHERE id=?", (f"uploads/stu_{stu_id_up}.png", stu_id_up))
            conn.commit()
            return redirect(url_for('exams', tab='tab3', msg="Nembo / Picha / Saini / Muhuri vimepakiwa!"))

        elif act == 'save_marks':
            ex_id_m = request.form['exam_id']
            sub_id_m = request.form['subject_id']
            ex_chk = conn.execute("SELECT is_locked FROM school_exams WHERE id=? AND school_id=?", (ex_id_m, sid)).fetchone()
            if ex_chk and ex_chk['is_locked'] == 1 and not can_manage_exams:
                return redirect(url_for('exams', tab='tab4', msg="Mtihani huu umefungwa (LOCKED)!"))

            u_row = conn.execute("SELECT full_name, username FROM users WHERE id=?", (session['user_id'],)).fetchone()
            entered_name = (u_row['full_name'] or u_row['username']) if u_row else session.get('username', '')

            stu_ids = request.form.getlist('student_ids')
            for st_id in stu_ids:
                raw_val = request.form.get(f"mark_{st_id}", '').strip().upper()
                if raw_val == '':
                    conn.execute("DELETE FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?",
                                 (sid, ex_id_m, st_id, sub_id_m))
                elif raw_val == 'X':
                    conn.execute("DELETE FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?",
                                 (sid, ex_id_m, st_id, sub_id_m))
                    conn.execute("INSERT INTO exam_marks (school_id, exam_id, student_id, subject_id, score, grade, points, entered_by) VALUES (?,?,?,?,-1,'X',5,?)",
                                 (sid, ex_id_m, st_id, sub_id_m, entered_name))
                else:
                    try:
                        sc = float(raw_val)
                        if 0 <= sc <= 100:
                            grd, pts = calc_necta_grade(sc)
                            conn.execute("DELETE FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?",
                                         (sid, ex_id_m, st_id, sub_id_m))
                            conn.execute("INSERT INTO exam_marks (school_id, exam_id, student_id, subject_id, score, grade, points, entered_by) VALUES (?,?,?,?,?,?,?,?)",
                                         (sid, ex_id_m, st_id, sub_id_m, sc, grd, pts, entered_name))
                    except ValueError:
                        pass
            conn.commit()
            return redirect(url_for('exams', tab='tab4', exam_id=ex_id_m, subject_id=sub_id_m, stream=sel_stream,
                                    t3_year=t3_year, t3_form=t3_form, t3_term=t3_term,
                                    msg=f"Alama zimehifadhiwa na {entered_name}!"))

        elif act == 'bulk_upload_marks':
            ex_id_b = request.form.get('exam_id')
            sub_id_b = request.form.get('subject_id', '')
            f_excel = request.files.get('marks_excel')
            if f_excel and f_excel.filename:
                import pandas as pd
                df = pd.read_excel(f_excel)
                df.columns = [str(c).strip().upper() for c in df.columns]
                u_row = conn.execute("SELECT full_name, username FROM users WHERE id=?", (session['user_id'],)).fetchone()
                entered_name = (u_row['full_name'] or u_row['username']) if u_row else session.get('username', '')

                cand_map = {str(r['candidate_no']).strip().upper(): r['student_id'] for r in conn.execute("SELECT candidate_no, student_id FROM exam_candidates WHERE exam_id=? AND school_id=?", (ex_id_b, sid)).fetchall()}
                stu_map = {str(r['reg_no']).strip().upper(): r['id'] for r in conn.execute("SELECT id, reg_no FROM students WHERE school_id=?", (sid,)).fetchall()}
                sub_map = {}
                for s in conn.execute("SELECT id, code, name FROM subjects WHERE school_id=?", (sid,)).fetchall():
                    if s['code']:
                        sub_map[str(s['code']).strip().upper()] = s['id']
                    sub_map[str(s['name']).strip().upper()] = s['id']

                saved_cnt = 0
                for _, row in df.iterrows():
                    c_val = str(row.get('CAND_NO', row.get('CAND. NO', ''))).strip().upper()
                    r_val = str(row.get('REG_NO', '')).strip().upper()
                    st_id = cand_map.get(c_val) or stu_map.get(r_val)
                    if not st_id:
                        continue
                    if 'SCORE' in df.columns or 'MARKS' in df.columns:
                        raw_v = str(row.get('SCORE', row.get('MARKS', ''))).strip().upper()
                        targets = [(sub_id_b, raw_v)] if sub_id_b else []
                    else:
                        targets = [(s_id, str(row.get(col_k, '')).strip().upper()) for col_k, s_id in sub_map.items() if col_k in df.columns]

                    for t_sub_id, rv in targets:
                        if not t_sub_id or rv in ('', 'NAN', 'NONE'):
                            continue
                        if rv == 'X':
                            conn.execute("DELETE FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?", (sid, ex_id_b, st_id, t_sub_id))
                            conn.execute("INSERT INTO exam_marks (school_id, exam_id, student_id, subject_id, score, grade, points, entered_by) VALUES (?,?,?,?,-1,'X',5,?)",
                                         (sid, ex_id_b, st_id, t_sub_id, entered_name))
                            saved_cnt += 1
                        else:
                            try:
                                sc = float(rv)
                                if 0 <= sc <= 100:
                                    grd, pts = calc_necta_grade(sc)
                                    conn.execute("DELETE FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?", (sid, ex_id_b, st_id, t_sub_id))
                                    conn.execute("INSERT INTO exam_marks (school_id, exam_id, student_id, subject_id, score, grade, points, entered_by) VALUES (?,?,?,?,?,?,?,?)",
                                                 (sid, ex_id_b, st_id, t_sub_id, sc, grd, pts, entered_name))
                                    saved_cnt += 1
                            except ValueError:
                                pass
                conn.commit()
                return redirect(url_for('exams', tab='tab4', exam_id=ex_id_b, subject_id=sub_id_b, stream=sel_stream,
                                        t3_year=t3_year, t3_form=t3_form, t3_term=t3_term,
                                        msg=f"Bulk Upload imekamilika: Alama {saved_cnt} zimepakiwa na {entered_name}!"))
    all_subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY id", (sid,)).fetchall()
    raw_exams = conn.execute("SELECT * FROM school_exams WHERE school_id=? ORDER BY is_locked ASC, exam_year DESC, id DESC", (sid,)).fetchall()

    allowed_class_forms = {d['form_level'] for d in scope['class_duties']}
    allowed_sub_forms = {d['form_level'] for d in scope['sub_duties']}
    my_sub_ids = {d['subject_id'] for d in scope['sub_duties']}

    filtered_exams = []
    tab4_exams = []

    for ex in raw_exams:
        ex_yr_s = str(ex['exam_year'] or '').strip()
        ex_fm_s = str(ex['form_level'] or '').strip()
        ex_tm_s = str(ex['term'] or '').strip()
        if ex_yr_s not in avail_years:
            continue

        yr_open = (global_locks['YEAR'].get(ex_yr_s, 0) == 1)
        fm_open = (global_locks['FORM'].get(ex_fm_s, 0) == 1)
        tm_open = (global_locks['TERM'].get(ex_tm_s, 0) == 1)
        globally_open = (yr_open and fm_open and tm_open and ex['is_locked'] == 0)

        if not can_manage_exams and u_role != 'ACADEMIC':
            if ex_fm_s not in (allowed_class_forms | allowed_sub_forms):
                continue
        if not can_manage_exams and not globally_open:
            continue

        cand_cnt_row = conn.execute("SELECT COUNT(*) AS cnt FROM exam_candidates WHERE exam_id=? AND school_id=?", (ex['id'], sid)).fetchone()
        cand_cnt = cand_cnt_row['cnt'] if cand_cnt_row else 0

        ex_subs = conn.execute('''SELECT s.id, s.name, s.code FROM exam_subjects es
                                  JOIN subjects s ON es.subject_id=s.id WHERE es.exam_id=? ORDER BY s.id''', (ex['id'],)).fetchall()
        if not ex_subs:
            ex_subs = all_subjects
        if not can_manage_exams and u_role != 'ACADEMIC' and ex_fm_s not in allowed_class_forms:
            ex_subs = [s for s in ex_subs if s['id'] in my_sub_ids]

        sub_badges = []
        for s in ex_subs:
            tot_reg = cand_cnt
            mk_row = conn.execute('''SELECT COUNT(*) AS cnt FROM exam_marks m
                                     JOIN exam_candidates ec ON m.student_id=ec.student_id AND m.exam_id=ec.exam_id
                                     WHERE m.school_id=? AND m.exam_id=? AND m.subject_id=?
                                     AND (m.score IS NOT NULL OR m.grade='X')''', (sid, ex['id'], s['id'])).fetchone()
            entered_cnt = mk_row['cnt'] if mk_row else 0
            if tot_reg > 0 and entered_cnt >= tot_reg:
                bg_color, txt_color = '#16a34a', '#ffffff'
            elif entered_cnt > 0:
                bg_color, txt_color = '#facc15', '#0f172a'
            else:
                bg_color, txt_color = '#e2e8f0', '#334155'
            sub_badges.append({'id': s['id'], 'name': s['name'], 'code': s['code'], 'entered': entered_cnt, 'total': tot_reg, 'bg': bg_color, 'fg': txt_color})

        ex_dict = dict(ex)
        ex_dict['sub_badges'] = sub_badges
        ex_dict['cand_cnt'] = cand_cnt
        filtered_exams.append(ex_dict)

        if globally_open:
            if t3_year != 'ALL' and ex_yr_s != t3_year:
                continue
            if t3_form != 'ALL' and ex_fm_s != t3_form:
                continue
            if t3_term != 'ALL' and ex_tm_s != t3_term:
                continue
            tab4_exams.append(ex_dict)

    cand_exam_id = sel_exam_id or (str(next(iter(filtered_exams))['id']) if filtered_exams else '')
    registered_cands = []
    if cand_exam_id:
        registered_cands = conn.execute('''SELECT ec.sn, ec.candidate_no, st.reg_no, st.full_name, st.gender, st.stream
                                         FROM exam_candidates ec JOIN students st ON ec.student_id=st.id
                                         WHERE ec.exam_id=? AND ec.school_id=? ORDER BY ec.sn ASC''', (cand_exam_id, sid)).fetchall()

    active_exam = None
    exam_subjects_tab4 = []
    students_marks = []
    streams_list = []
    can_edit_tab4 = False

    if tab4_exams:
        first_ex = next(iter(tab4_exams))
        if not sel_exam_id:
            sel_exam_id = str(first_ex['id'])
        for fe in tab4_exams:
            if str(fe['id']) == str(sel_exam_id):
                active_exam = fe
                exam_subjects_tab4 = fe['sub_badges']
                break
        if not active_exam:
            active_exam = first_ex
            sel_exam_id = str(active_exam['id'])
            exam_subjects_tab4 = active_exam['sub_badges']

    if active_exam and exam_subjects_tab4:
        first_sb = next(iter(exam_subjects_tab4))
        if not sel_sub_id:
            sel_sub_id = str(first_sb['id'])
        is_my_class = any(d['form_level'] == active_exam['form_level'] for d in scope['class_duties'])
        is_my_sub = any(d['form_level'] == active_exam['form_level'] and str(d['subject_id']) == str(sel_sub_id) for d in scope['sub_duties'])
        can_edit_tab4 = bool(can_manage_exams or u_role == 'ACADEMIC' or is_my_class or is_my_sub)

        st_rows = conn.execute('''SELECT DISTINCT st.stream FROM exam_candidates ec
                                  JOIN students st ON ec.student_id=st.id
                                  WHERE ec.exam_id=? AND ec.school_id=? ORDER BY st.stream''', (active_exam['id'], sid)).fetchall()
        streams_list = [r['stream'] for r in st_rows if r['stream']]

        q_stu = '''SELECT ec.sn, ec.candidate_no, st.*, m.score,
                          CASE WHEN m.score=-1 OR m.grade='X' THEN 1 ELSE 0 END AS is_absent,
                          m.entered_by
                   FROM exam_candidates ec
                   JOIN students st ON ec.student_id = st.id
                   LEFT JOIN exam_marks m ON m.student_id=st.id AND m.exam_id=ec.exam_id AND m.subject_id=? AND m.school_id=?
                   WHERE ec.exam_id=? AND ec.school_id=?'''
        params = [sel_sub_id, sid, active_exam['id'], sid]
        if sel_stream != 'ALL':
            q_stu += " AND st.stream=?"
            params.append(sel_stream)
        q_stu += " ORDER BY ec.sn ASC"
        students_marks = conn.execute(q_stu, params).fetchall()

    all_students_tab3 = conn.execute('''SELECT id, reg_no, full_name, form_level, stream FROM students
                                        WHERE school_id=? AND status='ACTIVE' ORDER BY form_level, stream, full_name''', (sid,)).fetchall()
    cand_year = request.args.get('cand_year', '').strip()
    cand_form = request.args.get('cand_form', '').strip()
    cand_type = request.args.get('cand_type', '').strip()

    cand_years = sorted({str(e['exam_year']) for e in filtered_exams if e['exam_year']}, reverse=True)
    cand_forms = sorted({str(e['form_level']) for e in filtered_exams if e['form_level']})
    cand_types = sorted({str(e['exam_name']) for e in filtered_exams if e['exam_name']})

    filtered_cand_exams = [
        e for e in filtered_exams
        if (not cand_year or str(e['exam_year']) == cand_year)
        and (not cand_form or str(e['form_level']) == cand_form)
        and (not cand_type or str(e['exam_name']) == cand_type)
    ]

    valid_cand_ids = {str(e['id']) for e in filtered_cand_exams}
    if str(cand_exam_id) not in valid_cand_ids:
        cand_exam_id = str(next(iter(filtered_cand_exams))['id']) if filtered_cand_exams else ''

    registered_cands = []
    if cand_exam_id:
        registered_cands = conn.execute('''SELECT ec.sn, ec.candidate_no, st.reg_no, st.full_name, st.gender, st.stream
                                         FROM exam_candidates ec JOIN students st ON ec.student_id=st.id
                                         WHERE ec.exam_id=? AND ec.school_id=? ORDER BY ec.sn ASC''', (cand_exam_id, sid)).fetchall()

    conn.close()

    return render_template('exams.html', school=school, all_subjects=all_subjects,
                           filtered_exams=filtered_exams, tab4_exams=tab4_exams, active_exam=active_exam,
                           exam_subjects_tab4=exam_subjects_tab4, students_marks=students_marks,
                           streams_list=streams_list, all_students_tab3=all_students_tab3,
                           registered_cands=registered_cands, cand_exam_id=cand_exam_id,
                           sel_exam_id=sel_exam_id, sel_sub_id=sel_sub_id, sel_stream=sel_stream,
                           avail_years=avail_years, avail_forms=avail_forms, avail_terms=avail_terms,
                           global_locks=global_locks, t3_year=t3_year, t3_form=t3_form, t3_term=t3_term,
                           can_manage_exams=can_manage_exams, is_admin_head=is_admin_head,
                           can_edit_tab4=can_edit_tab4, tab=tab, msg=msg,
                           cand_year=cand_year, cand_form=cand_form, cand_type=cand_type,
                           cand_years=cand_years, cand_forms=cand_forms, cand_types=cand_types,
                           filtered_cand_exams=filtered_cand_exams)

# ==============================================================================
# SEHEMU YA 11: USER PROFILE & BADILI NENO LA SIRI (CHANGE PASSWORD)
# ==============================================================================
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session: return redirect(url_for('login'))
    sid = session['school_id']
    uid = session['user_id']
    conn = get_db()
    msg = ''
    if request.method == 'POST':
        act = request.form.get('action')
        if act == 'update_profile':
            conn.execute("UPDATE users SET full_name=?, phone=?, email=? WHERE id=?",
                         (request.form['full_name'].strip().upper(), request.form.get('phone', '').strip(),
                          request.form.get('email', '').strip().lower(), uid))
            conn.commit()
            session['full_name'] = request.form['full_name'].strip().upper()
            msg = "Taarifa zako za Profile zimesasishwa!"
        elif act == 'change_password':
            old_p = request.form['old_password']
            new_p = request.form['new_password']
            usr = conn.execute("SELECT password FROM users WHERE id=?", (uid,)).fetchone()
            if usr and usr['password'] == old_p:
                conn.execute("UPDATE users SET password=? WHERE id=?", (new_p, uid))
                conn.commit()
                msg = "Neno la siri (Password) limebadilishwa kikamilifu!"
            else:
                msg = "KOSA: Neno la siri la zamani si sahihi!"

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    return render_template('profile.html', school=school, user=user, msg=msg)
# ==============================================================================
# SEHEMU YA 12: RESULT REPORTS (BROADSHEET & STUDENT REPORT CARDS - NECTA)
# ==============================================================================
def get_division(best7_pts, sub_count):
    if sub_count < 7: return 'INC'
    if 7 <= best7_pts <= 17: return 'DIV I'
    elif 18 <= best7_pts <= 21: return 'DIV II'
    elif 22 <= best7_pts <= 25: return 'DIV III'
    elif 26 <= best7_pts <= 33: return 'DIV IV'
    else: return 'DIV 0'
# ==============================================================================
# SEHEMU YA 13: RESULT ANALYSIS, RIPOTI YA MZAZI & BULK SMS GATEWAY (TZ)
# ==============================================================================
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
def send_tz_sms(conn, sid, phone, message_text, sms_type='GENERAL'):
    fmt_phone = format_tz_phone(phone)
    if not fmt_phone:
        return False, "Namba ya simu si sahihi (tumia 07XXXXXXXX au 2557XXXXXXXX)"
    cfg = conn.execute("SELECT * FROM sms_settings WHERE school_id=?", (sid,)).fetchone()
    status_res = "HAIJATUMWA (Weka API URL na API Key kwanza)"
    if cfg and cfg['api_url'] and cfg['api_key']:
        try:
            import urllib.request, urllib.error, json, base64
            raw_url = cfg['api_url'].strip()
            if 'beem.africa' in raw_url.lower():
                url = 'https://beem.africa' + '/v1/send'
            elif 'nextsms.co.tz' in raw_url.lower():
                url = 'https://nextsms.co.tz' + '/api/sms/v1/text/single'
            else:
                url = 'https://messaging-service.co.tz' + '/api/sms/v1/text/single'


            raw_key = cfg['api_key'].strip()
            if ':' in raw_key and not raw_key.startswith('Basic ') and not raw_key.startswith('Bearer '):
                b64 = base64.b64encode(raw_key.encode('utf-8')).decode('utf-8')
                auth_header = f"Basic {b64}"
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
            if not url.endswith('/single') and not url.endswith('/send'): url = url.rstrip('/') + '/api/sms/v1/text/single'
            req = urllib.request.Request(url, data=payload, method='POST')
            req.add_header('Content-Type', 'application/json')
            req.add_header('Accept', 'application/json')
            req.add_header('Authorization', auth_header)
            with urllib.request.urlopen(req, timeout=15) as resp:
                resp_txt = resp.read().decode('utf-8', errors='ignore')
                try:
                    j_res = json.loads(resp_txt)
                    msg_id = ''
                    if isinstance(j_res.get('messages'), list) and j_res['messages']:
                        msg_id = j_res['messages'][0].get('messageId', '')
                    status_res = f"SENT: ✅ Ujumbe umetumwa kikamilifu kwenda {fmt_phone} (Inasubiri kupokelewa kwenye simu | ID: {msg_id})"
                except Exception:
                    status_res = f"SENT: ✅ Ujumbe umetumwa kikamilifu kwenda {fmt_phone}"

        except urllib.error.HTTPError as he:
            err_body = he.read().decode('utf-8', errors='ignore')
            status_res = f"FAILED ({he.code}) [{url}]: {err_body[:75]}"
        except Exception as e:
            status_res = f"FAILED [{url}]: {str(e)[:65]}"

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
        return jsonify({'ok': False, 'error': 'Weka API URL na API Key kwenye Mipangilio ya SMS (Panga Shule Tab 6)'})

    try:
        import urllib.request, urllib.error, json, base64
        raw_url = (cfg['api_url'] or 'https://messaging-service.co.tz').strip().lower()
        if 'beem.africa' in raw_url:
            bal_url = 'https://beem.africa'
        else:
            bal_url = 'https://messaging-service.co.tz'

        raw_key = cfg['api_key'].strip()
        if ':' in raw_key and not raw_key.startswith('Basic '):
            auth_header = 'Basic ' + base64.b64encode(raw_key.encode('utf-8')).decode('utf-8')
        elif raw_key.startswith('Basic '):
            auth_header = raw_key
        else:
            auth_header = 'Basic ' + raw_key

        req = urllib.request.Request(bal_url, method='GET')
        req.add_header('Accept', 'application/json')
        req.add_header('User-Agent', 'Mozilla/5.0')
        req.add_header('Authorization', auth_header)

        with urllib.request.urlopen(req, timeout=12) as resp:
            raw_txt = resp.read().decode('utf-8', errors='ignore').strip()
            if not raw_txt:
                return jsonify({'ok': False, 'error': 'Seva ya SMS imerudisha jibu tupu (hakiki API Key yako)'})
            data = json.loads(raw_txt)
            if 'display' in data or 'sms_balance' in data:
                bal_txt = data.get('display') or f"{data.get('sms_balance')} SMS"
                return jsonify({'ok': True, 'balance': bal_txt})
            if 'data' in data and isinstance(data['data'], dict) and 'credit_balance' in data['data']:
                return jsonify({'ok': True, 'balance': f"{data['data']['credit_balance']} SMS"})
            return jsonify({'ok': False, 'error': str(data.get('message', 'Salio halikupatikana'))})
    except urllib.error.HTTPError as he:
        return jsonify({'ok': False, 'error': f'Kosa la API ({he.code}): Hakiki Username:Password au API Key'})
    except Exception as e:
        return jsonify({'ok': False, 'error': f'Tatizo la salio: {str(e)[:65]}'})

def get_necta_division(best7_pts, sub_count):
    if sub_count < 7: return 'INCOMPLETE'
    if 7 <= best7_pts <= 17: return 'Division I'
    elif 18 <= best7_pts <= 21: return 'Division II'
    elif 22 <= best7_pts <= 25: return 'Division III'
    elif 26 <= best7_pts <= 33: return 'Division IV'
    else: return 'Division 0'

@app.route('/reports', methods=['GET', 'POST'])
def reports():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    sid = session['school_id']

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    u_role = session.get('role', '')
    cur_yr = datetime.now().year

    msg = request.args.get('msg', '')
    rtab = request.args.get('rtab', 'home')  # home, monthly, test, midterm, term_exam, overall, other, ct_remarks, char_tab, ht_remarks, sms_tab
    sms_page = max(1, int(request.args.get('sms_page', 1) or 1))
    r_year = request.args.get('r_year', '')
    r_term = request.args.get('r_term', '')
    r_form = request.args.get('r_form', '')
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
            return redirect(url_for('reports', rtab='sms_tab', msg="✅ Mipangilio ya SMS imehifadhiwa kikamilifu!"))

        elif act == 'send_bulk_sms':
            t_grp = request.form.get('target_group', 'SINGLE')
            s_ph = request.form.get('single_phone', '').strip()
            m_txt = request.form.get('sms_message', '').strip()
            if m_txt:
                if t_grp == 'SINGLE':
                    ok, st_msg = send_tz_sms(conn, sid, s_ph, m_txt, 'DIRECT')
                    conn.commit()
                    clean_msg = st_msg.replace("SENT: ", "")
                    return redirect(url_for('reports', rtab='sms_tab', msg=clean_msg))

                else:
                    q_s = "SELECT parent_phone FROM students WHERE school_id=? AND status='ACTIVE' AND parent_phone IS NOT NULL AND parent_phone!=''"
                    p_s = [sid]
                    if t_grp != 'ALL':
                        q_s += " AND form_level=?"
                        p_s.append(t_grp)
                    rows_p = conn.execute(q_s, tuple(p_s)).fetchall()
                    sent_c = 0
                    for rp in rows_p:
                        ok, _ = send_tz_sms(conn, sid, rp['parent_phone'], m_txt, t_grp.upper())
                        if ok:
                            sent_c += 1
                    conn.commit()
                    return redirect(url_for('reports', rtab='sms_tab', msg=f"✅ SMS zimetumwa kwa wazazi {sent_c} kati ya {len(rows_p)}!"))
  
        elif act == 'send_result_sms_batch':
            if not can_view_ht:
                return redirect(url_for('reports', rtab=rtab, r_year=r_year, r_term=r_term, r_form=r_form, r_stream=r_stream, msg="⛔ Mkuu wa Shule na Admin pekee ndio wanaoruhusiwa kutuma SMS!"))
            selected_items = request.form.getlist('res_sms_item')
            sent_c = 0
            for item_str in selected_items:
                if '||' in item_str:
                    ph_val, msg_val = item_str.split('||', 1)
                    ok, _ = send_tz_sms(conn, sid, ph_val.strip(), msg_val.strip(), 'MATOKEO')
                    if ok:
                        sent_c += 1
            conn.commit()
            ret_tab = request.form.get('return_rtab', 'overall')
            return redirect(url_for('reports', rtab=ret_tab, r_year=r_year, r_term=r_term, r_form=r_form, r_stream=r_stream, exam_id=sel_exam_id, msg=f"✅ Ujumbe wa matokeo umetumwa kwa wazazi {sent_c} kati ya {len(selected_items)} walioteuliwa!"))
 
        elif act == 'check_sms_delivery':
            cfg = conn.execute("SELECT * FROM sms_settings WHERE school_id=?", (sid,)).fetchone()
            if cfg and cfg['api_key']:
                import urllib.request, json, base64, re
                raw_key = cfg['api_key'].strip()
                if ':' in raw_key and not raw_key.startswith('Basic '):
                    auth_header = 'Basic ' + base64.b64encode(raw_key.encode('utf-8')).decode('utf-8')
                elif raw_key.startswith('Basic '):
                    auth_header = raw_key
                else:
                    auth_header = 'Basic ' + raw_key

                # Vuta ripoti zote za hivi karibuni kutoka NextSMS kwa ombi moja
                reps_by_id = {}
                reps_by_phone = {}
                for ep in (
                    "https://messaging-service.co.tz",
                    "https://messaging-service.co.tz"
                ):
                    try:
                        req = urllib.request.Request(ep, method='GET')
                        req.add_header('Accept', 'application/json')
                        req.add_header('User-Agent', 'Mozilla/5.0')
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
                                    if mid_v:
                                        reps_by_id[mid_v] = (g_name, desc)
                                    if to_v and to_v not in reps_by_phone:
                                        reps_by_phone[to_v] = (g_name, desc)
                                break
                    except Exception:
                        continue

                recent_logs = conn.execute(
                    "SELECT id, phone, status FROM sms_logs WHERE school_id=? ORDER BY id DESC LIMIT 30",
                    (sid,)
                ).fetchall()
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
                            new_st = f"FAILED: ❌ HAUJAPOKELEWA / Simu Imezimwa ({desc}){id_tag}"
                        else:
                            new_st = f"SENT: ⏳ Bado Unatumwa ({desc}){id_tag}"
                        conn.execute("UPDATE sms_logs SET status=? WHERE id=?", (new_st, lg['id']))
                conn.commit()
                return redirect(url_for('reports', rtab='sms_tab', msg=f"🔄 Ukaguzi umekamilika: Jumbe {deliv_cnt} zimethibitishwa kupokelewa kwenye simu za wazazi!"))
            return redirect(url_for('reports', rtab='sms_tab', msg="⚠️ Weka kwanza mipangilio ya SMS."))

               
        ex_id_p = int(request.form.get('exam_id', 0) or 0)
        fm_p = request.form.get('form_level', r_form)

        if act == 'save_ct_remarks':
            if not can_edit_ct_char:
                return redirect(url_for('reports', rtab='ct_remarks', r_year=r_year, r_term=r_term, r_form=fm_p,
                                        msg="Zuio: Sehemu hii inajazwa na Mwalimu wa Darasa husika pekee!"))
            for gr in ['A', 'B', 'C', 'D', 'F']:
                ct_rem = request.form.get(f"ct_{gr}", '').strip()
                ex_r = conn.execute("SELECT id FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND grade_letter=?",
                                    (sid, ex_id_p, fm_p, gr)).fetchone()
                if ex_r:
                    conn.execute("UPDATE grade_remarks SET class_teacher_remark=? WHERE id=?", (ct_rem, ex_r['id']))
                else:
                    conn.execute("INSERT INTO grade_remarks (school_id, exam_id, form_level, grade_letter, class_teacher_remark) VALUES (?,?,?,?,?)",
                                 (sid, ex_id_p, fm_p, gr, ct_rem))
            conn.commit()
            return redirect(url_for('reports', rtab='ct_remarks', r_year=r_year, r_term=r_term, r_form=fm_p,
                                    exam_id=ex_id_p, msg="Maoni ya Mwalimu wa Darasa yamehifadhiwa!"))

        elif act == 'save_ht_remarks':
            if not can_edit_ht:
                return redirect(url_for('reports', rtab='ht_remarks', r_year=r_year, r_term=r_term, r_form=fm_p,
                                        msg="Zuio: Sehemu hii inajazwa na Mkuu wa Shule pekee!"))
            close_dt = request.form.get('closing_date', '').strip()
            open_dt = request.form.get('opening_date', '').strip()
            for gr in ['A', 'B', 'C', 'D', 'F']:
                ht_rem = request.form.get(f"ht_{gr}", '').strip()
                ex_r = conn.execute("SELECT id FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND grade_letter=?",
                                    (sid, ex_id_p, fm_p, gr)).fetchone()
                if ex_r:
                    conn.execute("UPDATE grade_remarks SET head_teacher_remark=?, closing_date=?, opening_date=? WHERE id=?",
                                 (ht_rem, close_dt, open_dt, ex_r['id']))
                else:
                    conn.execute('''INSERT INTO grade_remarks (school_id, exam_id, form_level, grade_letter, head_teacher_remark, closing_date, opening_date)
                                    VALUES (?,?,?,?,?,?,?)''', (sid, ex_id_p, fm_p, gr, ht_rem, close_dt, open_dt))
            conn.commit()
            return redirect(url_for('reports', rtab='ht_remarks', r_year=r_year, r_term=r_term, r_form=fm_p,
                                    exam_id=ex_id_p, msg="Maoni ya Mkuu wa Shule na Tarehe zimehifadhiwa!"))

        elif act == 'save_character':
            if not can_edit_ct_char:
                return redirect(url_for('reports', rtab='char_tab', r_year=r_year, r_term=r_term, r_form=fm_p,
                                        msg="Zuio: Tathmini ya Tabia inajazwa na Mwalimu wa Darasa husika pekee!"))
            st_ids = request.form.getlist('char_student_ids')
            codes = ['c901', 'c902', 'c903', 'c904', 'c905', 'c906', 'c907', 'c908', 'c909', 'c910', 'c911']
            for st_id in st_ids:
                vals = [request.form.get(f"{cd}_{st_id}", 'B').strip().upper() or 'B' for cd in codes]
                conn.execute("DELETE FROM character_assessments WHERE school_id=? AND exam_id=? AND student_id=?", (sid, ex_id_p, st_id))
                conn.execute('''INSERT INTO character_assessments
                                (school_id, exam_id, student_id, c901, c902, c903, c904, c905, c906, c907, c908, c909, c910, c911)
                                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', [sid, ex_id_p, st_id] + vals)
            conn.commit()
            return redirect(url_for('reports', rtab='char_tab', r_year=r_year, r_term=r_term, r_form=fm_p,
                                    exam_id=ex_id_p, msg="Tathmini ya Tabia (901–911) imehifadhiwa!"))

    avail_years = [str(cur_yr), str(cur_yr - 1)]
    avail_forms = ['Form One', 'Form Two', 'Form Three', 'Form Four']
    avail_terms = ['Term I', 'Term II']
    all_subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY id", (sid,)).fetchall()
    streams_list = [r['stream'] for r in conn.execute("SELECT DISTINCT stream FROM students WHERE school_id=? AND stream IS NOT NULL ORDER BY stream", (sid,)).fetchall()]

    # Kiolezo (Template) kiwe tupu hadi Mwaka, Muhula na Kidato vichaguliwe
    ready_to_show = bool(r_year and r_term and r_form)
    matching_exams = []
    active_exam = None
    results_rows = []
    remarks_map = {g: {'ct': '', 'ht': ''} for g in ['A', 'B', 'C', 'D', 'F']}
    char_map = {}
    div_summary = {k: {'M': 0, 'F': 0, 'T': 0} for k in ('I', 'II', 'III', 'IV', '0', 'INC')}
    centre_stats = {'reg': {'M': 0, 'F': 0, 'T': 0}, 'sat': {'M': 0, 'F': 0, 'T': 0}, 'abs': {'M': 0, 'F': 0, 'T': 0}, 'passed': 0, 'failed': 0, 'pass_pct': 0, 'i_iii_pct': 0, 'gpa': '0.0000'}
    sub_analysis, best_10, poor_10 = [], [], []
    closing_date, opening_date = '', ''

    if ready_to_show:
        all_term_ex = conn.execute('''SELECT * FROM school_exams
                                      WHERE school_id=? AND exam_year=? AND term=? AND form_level=?
                                      ORDER BY id ASC''', (sid, r_year, r_term, r_form)).fetchall()

        test_exs = [e for e in all_term_ex if 'TEST' in str(e['exam_name']).upper() and 'MID' not in str(e['exam_name']).upper()]
        mid_exs = [e for e in all_term_ex if 'MID' in str(e['exam_name']).upper()]
        term_exs = [e for e in all_term_ex if any(k in str(e['exam_name']).upper() for k in ('TERMINAL', 'ANNUAL'))]
        other_exs = [e for e in all_term_ex if e not in test_exs and e not in mid_exs and e not in term_exs]

        if rtab == 'monthly':
            matching_exams = test_exs
        elif rtab == 'midterm':
            matching_exams = mid_exs
        elif rtab == 'term_exam':
            matching_exams = term_exs
        elif rtab == 'other':
            matching_exams = other_exs
        else:
            matching_exams = term_exs or mid_exs or test_exs or all_term_ex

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
        # Chuja masomo yaliyosajiliwa kwenye mtihani/darasa husika pekee
        target_ex_ids = [e['id'] for e in all_term_ex] if rtab == 'overall' else ([active_exam['id']] if active_exam else [])
        if target_ex_ids:
            q_marks_ph = ','.join('?' * len(target_ex_ids))
            reg_sub_rows = conn.execute(f'''SELECT DISTINCT s.* FROM subjects s
                                            WHERE s.school_id=? AND (
                                                s.id IN (SELECT subject_id FROM exam_subjects WHERE exam_id IN ({q_marks_ph}))
                                                OR s.id IN (SELECT subject_id FROM exam_marks WHERE exam_id IN ({q_marks_ph}) AND score >= 0)
                                            )
                                            ORDER BY s.id''', [sid] + target_ex_ids + target_ex_ids).fetchall()
            if reg_sub_rows:
                # Ondoa masomo ambayo hayana hata mwanafunzi mmoja aliyefanya kwenye kidato hiki ikiwa yapo masomo mengine yenye alama
                active_sub_rows = [sr for sr in reg_sub_rows if conn.execute(
                    f"SELECT 1 FROM exam_marks WHERE school_id=? AND subject_id=? AND exam_id IN ({q_marks_ph}) AND score >= 0 LIMIT 1",
                    [sid, sr['id']] + target_ex_ids).fetchone()]
                all_subjects = active_sub_rows if active_sub_rows else reg_sub_rows


        # Vuta wanafunzi wa kidato husika (pamoja na Candidate No kama ipo)
        ref_ex_id = active_exam['id'] if active_exam else (next(iter(all_term_ex))['id'] if all_term_ex else 0)
        q_st = '''SELECT st.id, st.reg_no, st.full_name, st.gender, st.stream, ec.candidate_no, ec.sn
                  FROM students st
                  LEFT JOIN exam_candidates ec ON ec.student_id=st.id AND ec.exam_id=?
                  WHERE st.school_id=? AND st.form_level=? AND st.status IN ('ACTIVE','TRANSFERRED_IN')'''
        p_st = [ref_ex_id, sid, r_form]
        if r_stream != 'ALL':
            q_st += " AND st.stream=?"
            p_st.append(r_stream)
        if r_gender != 'ALL':
            q_st += " AND UPPER(st.gender)=?"
            p_st.append(r_gender.upper())
        stus = conn.execute(q_st, p_st).fetchall()

        # Kokotoa alama za kila mwanafunzi
        for st in stus:
            cand_label = st['candidate_no'] if st['candidate_no'] else st['reg_no']
            sub_scores = {}
            sub_details = {}
            valid_marks = []
            pts_list = []

            for s in all_subjects:
                s_id = s['id']
                if rtab == 'overall':
                    # 1. Wastani wa Tests (kuanzia 2+) -> 10%
                    t_vals = []
                    for te in test_exs:
                        m_t = conn.execute("SELECT score FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=? AND score>=0",
                                           (sid, te['id'], st['id'], s_id)).fetchone()
                        if m_t and m_t['score'] is not None:
                            t_vals.append(float(m_t['score']))
                    avr_test = (sum(t_vals) / len(t_vals)) if len(t_vals) >= 2 else ((sum(t_vals) / len(t_vals)) if t_vals else None)

                    # 2. Mid-Term -> 15%
                    mid_val = None
                    if mid_exs:
                        m_m = conn.execute("SELECT score FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=? AND score>=0",
                                           (sid, mid_exs[-1]['id'], st['id'], s_id)).fetchone()
                        if m_m and m_m['score'] is not None:
                            mid_val = float(m_m['score'])

                    # 3. Terminal / Annual -> 75%
                    trm_val = None
                    if term_exs:
                        m_tr = conn.execute("SELECT score FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=? AND score>=0",
                                            (sid, term_exs[-1]['id'], st['id'], s_id)).fetchone()
                        if m_tr and m_tr['score'] is not None:
                            trm_val = float(m_tr['score'])

                    if avr_test is not None or mid_val is not None or trm_val is not None:
                        c10 = (avr_test or 0.0) * 0.10
                        c15 = (mid_val or 0.0) * 0.15
                        c75 = (trm_val or 0.0) * 0.75
                        tot_ov = round(c10 + c15 + c75, 1)
                        grd, pts = calc_necta_grade(tot_ov)
                        sub_scores[s_id] = {'sc': tot_ov, 'grd': grd, 'pts': pts, 'pos': '-'}
                        sub_details[s_id] = {
                            'avr_test': round(avr_test, 1) if avr_test is not None else '-',
                            'mid': round(mid_val, 1) if mid_val is not None else '-',
                            'term': round(trm_val, 1) if trm_val is not None else '-',
                            'overall': tot_ov, 'grd': grd, 'pos': '-'
                        }
                        valid_marks.append(tot_ov)
                        pts_list.append(pts)
                    else:
                        sub_scores[s_id] = {'sc': None, 'grd': '-', 'pts': 5, 'pos': '-'}
                else:
                    ex_target_id = active_exam['id'] if active_exam else 0
                    mk = conn.execute("SELECT score, grade, points FROM exam_marks WHERE school_id=? AND exam_id=? AND student_id=? AND subject_id=?",
                                      (sid, ex_target_id, st['id'], s_id)).fetchone()
                    if mk and mk['score'] is not None and mk['score'] >= 0:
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
            if not valid_marks:
                div_str = '-'
            elif div_pts <= 17:
                div_str = f"I ({div_pts})"
            elif div_pts <= 21:
                div_str = f"II ({div_pts})"
            elif div_pts <= 25:
                div_str = f"III ({div_pts})"
            elif div_pts <= 33:
                div_str = f"IV ({div_pts})"
            else:
                div_str = f"0 ({div_pts})"

            results_rows.append({
                'student_id': st['id'], 'cand_no': cand_label, 'reg_no': st['reg_no'],
                'full_name': st['full_name'], 'gender': st['gender'], 'stream': st['stream'],
                'sub_scores': sub_scores, 'sub_details': sub_details,
                'total': tot_marks, 'avg': avg_marks, 'avg_grd': avg_grd,
                'div': div_str, 'div_pts': div_pts, 'has_marks': bool(valid_marks), 'pos': '-'
            })
        # Kokotoa Nafasi ya Kila Somo (Subject Position)
        for s in all_subjects:
            s_id = s['id']
            scored_list = [r for r in results_rows if isinstance(r['sub_scores'][s_id]['sc'], (int, float))]
            scored_list.sort(key=lambda x: x['sub_scores'][s_id]['sc'], reverse=True)
            for idx, item in enumerate(scored_list, start=1):
                item['sub_scores'][s_id]['pos'] = f"{idx}/{len(scored_list)}"
                if s_id in item['sub_details']:
                    item['sub_details'][s_id]['pos'] = f"{idx}/{len(scored_list)}"
       
       # Kokotoa Nafasi ya Jumla (Overall Position) & Linganisha na Mtihani wa Nyuma (Status)
        ranked = [r for r in results_rows if r['has_marks']]
        ranked.sort(key=lambda x: x['avg'], reverse=True)
        for idx, item in enumerate(ranked, start=1):
            item['pos'] = f"{idx}/{len(ranked)}"
        
        # Uchambuzi wa Division (M, F, T), GPA, % I-IV, % I-III
        div_summary = {k: {'M': 0, 'F': 0, 'T': 0} for k in ('I', 'II', 'III', 'IV', '0', 'INC')}
        reg_m = sum(1 for r in results_rows if str(r['gender']).upper().startswith('M'))
        reg_f = sum(1 for r in results_rows if str(r['gender']).upper().startswith('F'))
        sat_m = sum(1 for r in results_rows if r['has_marks'] and str(r['gender']).upper().startswith('M'))
        sat_f = sum(1 for r in results_rows if r['has_marks'] and str(r['gender']).upper().startswith('F'))
        abs_m, abs_f = reg_m - sat_m, reg_f - sat_f

        for r in results_rows:
            sx = 'F' if str(r['gender']).upper().startswith('F') else 'M'
            if not r['has_marks']:
                d_k = 'INC'
            elif r['div'].startswith('I '):
                d_k = 'I'
            elif r['div'].startswith('II '):
                d_k = 'II'
            elif r['div'].startswith('III '):
                d_k = 'III'
            elif r['div'].startswith('IV '):
                d_k = 'IV'
            else:
                d_k = '0'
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
                    if sx == 'M':
                        s_sat_m += 1
                    else:
                        s_sat_f += 1
            s_abs_m, s_abs_f = reg_m - s_sat_m, reg_f - s_sat_f
            s_pass = sum(g_cnt[g]['T'] for g in ('A', 'B', 'C', 'D'))
            s_pct = round((s_pass / tot_sat) * 100) if tot_sat > 0 else 0
            s_gpa = round(tot_pts / tot_sat, 2) if tot_sat > 0 else 5.00
            if tot_sat == 0:
                comp_lbl, comp_bg = '-', '#ffffff'
            elif s_gpa <= 1.49:
                comp_lbl, comp_bg = 'Grade A (Excellent)', '#16a34a'
            elif s_gpa <= 2.49:
                comp_lbl, comp_bg = 'Grade B (Very Good)', '#22c55e'
            elif s_gpa <= 3.49:
                comp_lbl, comp_bg = 'Grade C (GOOD)', '#86efac'
            elif s_gpa <= 4.49:
                comp_lbl, comp_bg = 'Grade D (Satisfactory)', '#fde047'
            else:
                comp_lbl, comp_bg = 'Grade F (Fail)', '#ef4444'

            sub_analysis.append({
                'name': s['name'].upper(),
                'reg': {'M': reg_m, 'F': reg_f, 'T': reg_m + reg_f},
                'sat': {'M': s_sat_m, 'F': s_sat_f, 'T': tot_sat},
                'abs': {'M': s_abs_m, 'F': s_abs_f, 'T': s_abs_m + s_abs_f},
                'grades': g_cnt, 'pass': s_pass, 'pct': s_pct,
                'gpa': f"{s_gpa:.2f}", 'comp_lbl': comp_lbl, 'comp_bg': comp_bg
            })
        
        # Tambua Top 10 (light green) & Poor 10 (light red) kwa safu ya POS
        top10_ids = {r['student_id'] for r in ranked[:10]}
        poor10_ids = {r['student_id'] for r in ranked[-10:]} if len(ranked) > 10 else set()

        for r in results_rows:
            r['pos_tier'] = 'top10' if r['student_id'] in top10_ids else ('poor10' if r['student_id'] in poor10_ids else '')
            # Mwanafunzi ambaye hajafanya mtihani hata mmoja -> weka X kwenye masomo yote
            if not r['has_marks']:
                for s in all_subjects:
                    r['sub_scores'][s['id']] = {'sc': 'X', 'grd': 'X', 'pts': 5, 'pos': '-'}

        # Tafuta mtihani uliotangulia (Previous Exam) ili kupima IMPROVED / DROPPED / RETAINED
        prev_ex_id = None
        if active_exam:
            prev_row = conn.execute('''SELECT id FROM school_exams
                                       WHERE school_id=? AND form_level=? AND id < ?
                                       ORDER BY id DESC LIMIT 1''', (sid, r_form, active_exam['id'])).fetchone()
            if prev_row:
                prev_ex_id = prev_row['id']

        for item in results_rows:
            item['trend'] = '-'
            if prev_ex_id and item['has_marks']:
                pm = conn.execute('''SELECT AVG(score) AS p_avg FROM exam_marks
                                     WHERE school_id=? AND exam_id=? AND student_id=? AND score>=0''',
                                  (sid, prev_ex_id, item['student_id'])).fetchone()
                if pm and pm['p_avg'] is not None:
                    diff = round(item['avg'] - float(pm['p_avg']), 1)
                    if diff > 0.5:
                        item['trend'] = f"▲ IMPROVED (+{diff})"
                    elif diff < -0.5:
                        item['trend'] = f"▼ DROPPED ({diff})"
                    else:
                        item['trend'] = "● RETAINED"

        # 3. Best 10 & Poor 10
        best_10 = ranked[:10]
        poor_10 = list(reversed(ranked[-10:])) if len(ranked) > 10 else list(reversed(ranked))

        # Panga orodha kuu kulingana na chaguo la mtumiaji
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
        if 'reg' not in centre_stats:
            centre_stats = {'reg': {'M': len(results_rows), 'F': 0, 'T': len(results_rows)}, 'sat': {'M': len(ranked), 'F': 0, 'T': len(ranked)}, 'abs': {'M': 0, 'F': 0, 'T': 0}, 'passed': len(ranked), 'failed': 0, 'pass_pct': 0, 'i_iii_pct': 0, 'gpa': '0.0000'}

        ex_ref = active_exam['id'] if active_exam else 0
        for gr in ['A', 'B', 'C', 'D', 'F']:

            rm = conn.execute("SELECT class_teacher_remark, head_teacher_remark FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND grade_letter=?",
                              (sid, ex_ref, r_form, gr)).fetchone()
            if rm:
                remarks_map[gr] = {'ct': rm['class_teacher_remark'] or '', 'ht': rm['head_teacher_remark'] or ''}

        dt_row = conn.execute("SELECT closing_date, opening_date FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND (closing_date!='' OR opening_date!='') LIMIT 1",
                              (sid, ex_ref, r_form)).fetchone()
        closing_date = dt_row['closing_date'] if dt_row else ''
        opening_date = dt_row['opening_date'] if dt_row else ''

        for st in stus:
            ca = conn.execute("SELECT * FROM character_assessments WHERE school_id=? AND exam_id=? AND student_id=?",
                              (sid, ex_ref, st['id'])).fetchone()
            char_map[st['id']] = dict(ca) if ca else {f"c{k}": 'B' for k in range(901, 912)}
    else:
        div_summary = {k: {'M': 0, 'F': 0, 'T': 0} for k in ('I', 'II', 'III', 'IV', '0', 'INC')}
        centre_stats = {'reg': {'M': 0, 'F': 0, 'T': 0}, 'sat': {'M': 0, 'F': 0, 'T': 0}, 'abs': {'M': 0, 'F': 0, 'T': 0}, 'passed': 0, 'failed': 0, 'pass_pct': 0, 'i_iii_pct': 0, 'gpa': '0.0000'}
        sub_analysis, best_10, poor_10 = [], [], []
        closing_date, opening_date = '', ''
    
    # Futa kiotomatiki historia ya SMS iliyozidi siku 30 (mwezi mmoja)
    try:
        conn.execute("DELETE FROM sms_logs WHERE school_id=? AND sent_at < datetime('now', '-30 days')", (sid,))
        conn.commit()
    except Exception:
        pass

    sms_page = max(1, int(request.args.get('sms_page', 1) or 1))
    sms_cfg = conn.execute("SELECT * FROM sms_settings WHERE school_id=?", (sid,)).fetchone()
    total_sms_row = conn.execute("SELECT COUNT(*) AS cnt FROM sms_logs WHERE school_id=?", (sid,)).fetchone()
    total_sms_logs = total_sms_row['cnt'] if total_sms_row else 0
    sms_offset = (sms_page - 1) * 30
    sms_logs = conn.execute("SELECT * FROM sms_logs WHERE school_id=? ORDER BY id DESC LIMIT 30 OFFSET ?", (sid, sms_offset)).fetchall()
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
                                  ORDER BY id ASC''', (sid, r_year, r_term, r_form)).fetchall()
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

    # Chagua mwanafunzi mmoja au wote wa kidato/mkondo
    if st_id_raw == 'ALL':
        target_stus = [s for s in class_stus if (r_stream == 'ALL' or s['stream'] == r_stream)]
    else:
        target_stus = [s for s in class_stus if str(s['id']) == st_id_raw]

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
        cards_data.append({
        'stu': stu, 'cand_no': cand_no, 'sub_rows': sub_rows, 'tot_sc': tot_sc, 'avg_sc': avg_sc, 'avg_grd': avg_grd, 'div_lbl': div_lbl, 'overall_pos': overall_pos, 'ct_remark': ct_remark, 'ht_remark': ht_remark, 'char_items': char_items})
    dt_r = conn.execute("SELECT closing_date, opening_date FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=? AND (closing_date!='' OR opening_date!='') LIMIT 1",
                     (sid, ex_ref, r_form)).fetchone()
    closing_date = dt_r['closing_date'] if dt_r else ''
    opening_date = dt_r['opening_date'] if dt_r else ''

    conn.close()
    return render_template('student_report_card.html', school=school, cards_data=cards_data,
                           rtab=rtab, r_year=r_year, r_term=r_term, r_form=r_form, active_ex=active_ex,
                           closing_date=closing_date, opening_date=opening_date)

# ==============================================================================
# SEHEMU YA 13: ADMIN - USIMAMIZI WA WATUMIAJI & VYEO VINGI (MULTI-ROLE RBAC)
# ==============================================================================
@app.route('/users_admin', methods=['GET', 'POST'])
def users_admin():
    if 'user_id' not in session: return redirect(url_for('login'))
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('ADMIN', 'HEAD') for r in u_roles):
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
            try:
                conn.execute("INSERT INTO users (school_id, full_name, username, password, role, teacher_id) VALUES (?,?,?,?,?,?)",
                             (sid, fname, uname, pwd, role_str, tid))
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
            uid_del = request.form['del_user_id']
            if str(uid_del) != str(session.get('user_id')):
                conn.execute("DELETE FROM users WHERE id=? AND school_id=?", (uid_del, sid))
                conn.commit()
                msg = "Akaunti ya mtumiaji imefutwa."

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
    from flask import send_file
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
    return redirect(url_for('users_admin', msg="Tafadhali chagua faili sahihi la .db!"))

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
