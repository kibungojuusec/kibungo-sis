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
import sqlite3
try:
    from mtaa import tanzania
except ImportError:
    tanzania = None

app = Flask(__name__)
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

@app.after_request
def compress_response(response):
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

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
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
@app.route('/', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        u = request.form['username'].strip().lower()
        p = request.form['password'].strip()
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE LOWER(username)=? AND password=? AND status='Active'", (u, p)).fetchone()
        conn.close()
        if user:
            session.update({
                'user_id': user['id'],
                'school_id': user['school_id'],
                'full_name': user['full_name'],
                'role': user['role']
            })
            return redirect(url_for('dashboard'))
        error = "Jina la mtumiaji au neno la siri si sahihi!"
    return render_template('login.html', error=error)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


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
@app.route('/school_setup', methods=['GET', 'POST'])
def school_setup():
    if 'user_id' not in session: return redirect(url_for('login'))
    sid = session['school_id']
    u_roles = [r.strip() for r in str(session.get('role', '')).upper().split(',')]
    if not any(r in ('ADMIN', 'HEAD') for r in u_roles):
        return redirect(url_for('dashboard'))
    conn = get_db()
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
            conn.execute('''UPDATE schools SET name=?, reg_number=?, region=?, district=?, division=?, ward=?, latitude=?, longitude=? WHERE id=?''',
                         (request.form['name'].upper(), request.form['reg_number'].upper(), request.form['region'].upper(),
                          request.form['district'].upper(), request.form.get('division', '').upper(), request.form['ward'].upper(),
                          float(request.form['latitude']), float(request.form['longitude']), sid))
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
            school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
            v_lat, v_lon = float(request.form['v_lat']), float(request.form['v_lon'])
            dist = calculate_gps_distance(school['latitude'], school['longitude'], v_lat, v_lon)
            conn.execute('''INSERT INTO school_locations (school_id, region, district, division, ward, village, sub_village, latitude, longitude, distance_km)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                         (sid, request.form['region'].upper(), request.form['district'].upper(), request.form.get('division', '').upper(),
                          request.form['ward'].upper(), request.form['village'].strip().upper(), request.form['sub_village'].strip().upper(), v_lat, v_lon, dist))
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
    conn.close()
    return render_template('school_setup.html', school=school, subjects=subjects, locations=locations, streams=streams,
                           combinations=combinations, teachers=teachers, students=students, c_teachers=c_teachers,
                           t_subjects=t_subjects, all_regions=all_regions, master_subjects=master_subjects,
                           active_tab=active_tab, stu_subs_map=stu_subs_map, st_filter=st_filter,
                           sub_view=sub_view, msg=msg)
    
# ==============================================================================
# SEHEMU YA 5: WANAFUNZI (STUDENTS, BULK UPLOAD & DOWNLOAD EXCEL)
# ==============================================================================
@app.route('/students', methods=['GET', 'POST'])
def students():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()
    msg = request.args.get('msg', '')
    cls_filter = request.args.get('form_filter', 'Form One') or 'Form One'
    scope = get_user_scope(conn, sid)
    can_edit = scope['is_full']

    if request.method == 'POST':
        if not can_edit:
            conn.close()
            return redirect(url_for('students', form_filter=cls_filter, msg="⚠️ Huna ruhusa (ADMIN au MKUU WA SHULE pekee)!"))

        action = request.form.get('action', 'add_student')

        if action == 'add_student':
            reg_no = request.form.get('reg_no', '').strip().upper()
            fn = request.form.get('first_name', '').strip().upper()
            mn = request.form.get('middle_name', '').strip().upper()
            ln = request.form.get('last_name', '').strip().upper()
            full_name = " ".join(filter(None, [fn, mn, ln]))
            fl = request.form.get('form_level', 'Form One')
            try:
                conn.execute("""INSERT INTO students (
                                    school_id, reg_no, prems_number, first_name, middle_name, last_name, full_name,
                                    gender, dob, umri, birth_cert_no, place_of_birth, form_level, stream, combination,
                                    is_repeater, orphan_status, parent_name, parent_phone, region, district, ward,
                                    village, sub_village, distance_km, home_address, status
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')""", (
                    sid, reg_no, request.form.get('prems_number', '').strip().upper(), fn, mn, ln, full_name,
                    request.form.get('gender', 'M'), request.form.get('dob', ''), request.form.get('umri', ''),
                    request.form.get('birth_cert_no', '').strip().upper(), request.form.get('place_of_birth', '').strip().upper(), fl,
                    request.form.get('stream', 'A').strip().upper(), request.form.get('combination', 'GENERAL').strip().upper(),
                    request.form.get('is_repeater', 'HAPANA'), request.form.get('orphan_status', 'HAPANA'),
                    request.form.get('parent_name', '').strip().upper(), request.form.get('parent_phone', '').strip(),
                    request.form.get('region', '').upper(), request.form.get('district', '').upper(), request.form.get('ward', '').upper(),
                    request.form.get('village', '').strip().upper(), request.form.get('sub_village', '').strip().upper(),
                    float(request.form.get('distance_km') or 0), request.form.get('home_address', '').strip().upper()
                ))
                conn.commit()
                msg = f"Mwanafunzi {full_name} amesajiliwa kikamilifu!"
                cls_filter = fl
            except sqlite3.IntegrityError:
                msg = f"Hitilafu: Namba ya usajili {reg_no} tayari ipo kwenye mfumo!"

        elif action == 'edit_student':
            st_id = request.form['student_id']
            fn = request.form.get('first_name', '').strip().upper()
            mn = request.form.get('middle_name', '').strip().upper()
            ln = request.form.get('last_name', '').strip().upper()
            full_name = " ".join(filter(None, [fn, mn, ln])) or request.form.get('full_name', '').strip().upper()
            fl = request.form.get('form_level', 'Form One')
            conn.execute("""UPDATE students SET reg_no=?, prems_number=?, first_name=?, middle_name=?, last_name=?, full_name=?,
                            gender=?, dob=?, umri=?, form_level=?, stream=?, combination=?, parent_name=?, parent_phone=?,
                            village=?, sub_village=?, distance_km=? WHERE id=? AND school_id=?""", (
                request.form.get('reg_no', '').strip().upper(), request.form.get('prems_number', '').strip().upper(),
                fn, mn, ln, full_name, request.form.get('gender', 'M'), request.form.get('dob', ''),
                request.form.get('umri', ''), fl, request.form.get('stream', 'A').strip().upper(),
                request.form.get('combination', 'GENERAL').strip().upper(), request.form.get('parent_name', '').strip().upper(),
                request.form.get('parent_phone', '').strip(), request.form.get('village', '').strip().upper(),
                request.form.get('sub_village', '').strip().upper(), float(request.form.get('distance_km') or 0), st_id, sid
            ))
            conn.commit()
            msg = f"Taarifa za mwanafunzi {full_name} zimesasishwa!"
            cls_filter = fl

        elif action == 'bulk_delete_students':
            ids = request.form.getlist('selected_student_ids')
            if ids:
                ph = ','.join('?' * len(ids))
                conn.execute(f"DELETE FROM student_subjects WHERE student_id IN ({ph}) AND school_id=?", (*ids, sid))
                conn.execute(f"DELETE FROM students WHERE id IN ({ph}) AND school_id=?", (*ids, sid))
                conn.commit()
                msg = f"Wanafunzi {len(ids)} wamefutwa kikamilifu!"
            cls_filter = request.form.get('current_form', cls_filter)

        elif action == 'bulk_upload':
            file = request.files.get('excel_file')
            if file and file.filename.endswith(('.xlsx', '.xls')):
                try:
                    df = pd.read_excel(file).fillna('')
                    added = 0
                    for _, row in df.iterrows():
                        reg = str(row.get('Admission No', row.get('Reg No', ''))).strip().upper()
                        name = str(row.get('Full Name', row.get('Majina', ''))).strip().upper()
                        gender = str(row.get('Gender', row.get('Jinsi', 'M'))).strip().upper()
                        fl = str(row.get('Form', row.get('Kidato', 'Form One'))).strip()
                        st = str(row.get('Stream', row.get('Mkondo', 'A'))).strip().upper()
                        if reg and name:
                            try:
                                conn.execute("INSERT INTO students (school_id, reg_no, full_name, gender, form_level, stream, status) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE')",
                                             (sid, reg, name, gender, fl, st))
                                added += 1
                            except sqlite3.IntegrityError:
                                pass
                    conn.commit()
                    msg = f"Wanafunzi {added} wamepakiwa kutoka Excel!"
                except Exception as e:
                    msg = f"Imeshindikana kusoma faili la Excel: {str(e)}"
            else:
                msg = "Tafadhali chagua faili sahihi la Excel (.xlsx)."

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    locations = conn.execute("SELECT * FROM school_locations WHERE school_id=?", (sid,)).fetchall()
    f_map = {'Form One': ('FORM ONE', 'FORM 1', 'FORM I', '1'), 'Form Two': ('FORM TWO', 'FORM 2', 'FORM II', '2'),
             'Form Three': ('FORM THREE', 'FORM 3', 'FORM III', '3'), 'Form Four': ('FORM FOUR', 'FORM 4', 'FORM IV', '4')}
    valid_forms = f_map.get(cls_filter, (cls_filter.upper(),))
    student_list = [r for r in conn.execute("""SELECT s.*, (SELECT COUNT(*) FROM student_subjects ss WHERE ss.student_id = s.id) AS sub_count
                                               FROM students s WHERE s.school_id=? AND (s.status IS NULL OR s.status IN ('', 'ACTIVE', 'TRANSFERRED_IN'))
                                               ORDER BY s.full_name""", (sid,)).fetchall()
                    if str(r['form_level']).strip().upper() in valid_forms]

    if not scope['is_acad']:
        allowed_pairs = {(d['form_level'], d['stream']) for d in scope['class_duties']}
        allowed_forms = {d['form_level'] for d in scope['sub_duties']}
        student_list = [s for s in student_list if (s['form_level'], s['stream']) in allowed_pairs or s['form_level'] in allowed_forms]
    conn.close()
    return render_template('students.html', school=school, students=student_list, cls_filter=cls_filter, locations=locations, can_edit=can_edit, msg=msg)

@app.route('/students/download_excel')
def download_students_excel():
    if 'user_id' not in session:
        return redirect(url_for('login'))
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
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        pd.DataFrame(data).to_excel(writer, index=False, sheet_name='Wanafunzi')
    output.seek(0)
    return send_file(output, download_name=filename, as_attachment=True)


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
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine='openpyxl') as w: df.to_excel(w, index=False)
    out.seek(0)
    return send_file(out, download_name="Walimu_Kibungo_Juu_Template.xlsx", as_attachment=True)

# ==============================================================================
# SEHEMU YA 7: USIMAMIZI WA WATUMIAJI (MANAGE USERS)
# ==============================================================================
@app.route('/users', methods=['GET', 'POST'])
def users():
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
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Marks')
    buf.seek(0)
    fname = f"Marks_{ex_obj['form_level'].replace(' ','')}_{ex_obj['exam_name'].replace(' ','_')}.xlsx"
    return send_file(buf, as_attachment=True, download_name=fname, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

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

        if act == 'create_exam' and can_manage_exams:
            ex_name = request.form['exam_name'].strip()
            f_lvls = request.form.getlist('form_levels')
            term_vals = request.form.getlist('terms')
            yr_val = int(request.form.get('exam_year', cur_yr))
            sub_ids = request.form.getlist('subject_ids')

            if not f_lvls or not term_vals:
                return redirect(url_for('exams', tab='tab1', msg="Tafadhali chagua angalau Kidato kimoja na Muhula mmoja!"))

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
            return redirect(url_for('exams', tab='tab1', msg=f"Mitihani {created_cnt} ya '{ex_name}' imesajiliwa (LOCKED). I-unlock ikiwa tayari!"))

        elif act == 'toggle_exam_lock' and can_manage_exams:
            ex_id_lk = request.form.get('exam_id')
            new_st = int(request.form.get('new_lock_state', 1))
            conn.execute("UPDATE school_exams SET is_locked=? WHERE id=? AND school_id=?", (new_st, ex_id_lk, sid))
            conn.commit()
            st_lbl = "ACTIVE (Umefunguliwa kwa walimu)" if new_st == 0 else "LOCKED (Umefungwa)"
            return redirect(url_for('exams', tab='tab1', msg=f"Hali ya mtihani imebadilishwa kuwa: {st_lbl}"))

        elif act == 'toggle_global_lock' and can_manage_exams:
            i_type = request.form.get('item_type')
            i_val = request.form.get('item_val')
            new_act = int(request.form.get('new_active', 1))
            conn.execute("UPDATE exam_global_locks SET is_active=? WHERE school_id=? AND item_type=? AND item_val=?",
                         (new_act, sid, i_type, i_val))
            conn.commit()
            st_msg = f"{i_val} imefunguliwa (ACTIVE - Kijani) kwa walimu!" if new_act == 1 else f"{i_val} imefungwa (LOCKED - Nyekundu)!"
            return redirect(url_for('exams', tab='tab1', msg=st_msg))
        
        elif act == 'delete_selected_exams' and can_manage_exams:
            del_ids = request.form.getlist('del_exam_ids')
            for did in del_ids:
                conn.execute("DELETE FROM exam_marks WHERE exam_id=? AND school_id=?", (did, sid))
                conn.execute("DELETE FROM exam_subjects WHERE exam_id=?", (did,))
                conn.execute("DELETE FROM school_exams WHERE id=? AND school_id=?", (did, sid))
            conn.commit()
            return redirect(url_for('exams', tab='tab1', msg=f"Mitihani {len(del_ids)} imefutwa!"))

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
            return redirect(url_for('exams', tab='tab2', msg="Nembo / Picha / Saini / Muhuri vimepakiwa kikamilifu!"))

        elif act == 'save_marks':
            ex_id_m = request.form['exam_id']
            sub_id_m = request.form['subject_id']
            ex_chk = conn.execute("SELECT is_locked FROM school_exams WHERE id=? AND school_id=?", (ex_id_m, sid)).fetchone()
            if ex_chk and ex_chk['is_locked'] == 1 and not can_manage_exams:
                return redirect(url_for('exams', tab='tab1', msg="Mtihani huu umefungwa (LOCKED) na Mkuu wa Shule!"))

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
            return redirect(url_for('exams', tab='tab3', exam_id=ex_id_m, subject_id=sub_id_m, stream=sel_stream,
                                    t3_year=t3_year, t3_form=t3_form, t3_term=t3_term,
                                    msg=f"Alama zimehifadhiwa kikamilifu na {entered_name}!"))

        elif act == 'bulk_upload_marks':
            ex_id_b = request.form.get('exam_id')
            sub_id_b = request.form.get('subject_id', '')
            f_excel = request.files.get('marks_excel')
            ex_chk = conn.execute("SELECT is_locked FROM school_exams WHERE id=? AND school_id=?", (ex_id_b, sid)).fetchone()
            if ex_chk and ex_chk['is_locked'] == 1:
                return redirect(url_for('exams', tab='tab3', msg="Mtihani huu umefungwa (LOCKED)! Ufungue kwanza kwenye Tab 1."))

            if f_excel and f_excel.filename:
                import pandas as pd
                df = pd.read_excel(f_excel)
                df.columns = [str(c).strip().upper() for c in df.columns]
                u_row = conn.execute("SELECT full_name, username FROM users WHERE id=?", (session['user_id'],)).fetchone()
                entered_name = (u_row['full_name'] or u_row['username']) if u_row else session.get('username', '')

                stu_map = {str(r['reg_no']).strip().upper(): r['id'] for r in conn.execute("SELECT id, reg_no FROM students WHERE school_id=?", (sid,)).fetchall()}
                sub_map = {}
                for s in conn.execute("SELECT id, code, name FROM subjects WHERE school_id=?", (sid,)).fetchall():
                    if s['code']:
                        sub_map[str(s['code']).strip().upper()] = s['id']
                    sub_map[str(s['name']).strip().upper()] = s['id']

                saved_cnt = 0
                for _, row in df.iterrows():
                    reg_val = str(row.get('REG_NO', row.get('ADM_NO', ''))).strip().upper()
                    st_id = stu_map.get(reg_val)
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
                return redirect(url_for('exams', tab='tab3', exam_id=ex_id_b, subject_id=sub_id_b, stream=sel_stream,
                                        t3_year=t3_year, t3_form=t3_form, t3_term=t3_term,
                                        msg=f"Bulk Upload imekamilika: Alama {saved_cnt} zimepakiwa na {entered_name}!"))
    all_subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY id", (sid,)).fetchall()
    raw_exams = conn.execute("SELECT * FROM school_exams WHERE school_id=? ORDER BY is_locked ASC, exam_year DESC, id DESC", (sid,)).fetchall()

    allowed_class_forms = {d['form_level'] for d in scope['class_duties']}
    allowed_sub_forms = {d['form_level'] for d in scope['sub_duties']}
    my_sub_ids = {d['subject_id'] for d in scope['sub_duties']}

    filtered_exams = []
    tab3_exams = []

    for ex in raw_exams:
        ex_yr_s = str(ex['exam_year'] or '').strip()
        ex_fm_s = str(ex['form_level'] or '').strip()
        ex_tm_s = str(ex['term'] or '').strip()

        if ex_yr_s not in avail_years:
            continue

        # Angalia kufuli la shule nzima (1 = ACTIVE/Kijani, 0 = LOCKED/Nyekundu)
        yr_open = (global_locks['YEAR'].get(ex_yr_s, 0) == 1)
        fm_open = (global_locks['FORM'].get(ex_fm_s, 0) == 1)
        tm_open = (global_locks['TERM'].get(ex_tm_s, 0) == 1)
        globally_open = (yr_open and fm_open and tm_open and ex['is_locked'] == 0)

        # Mamlaka ya Mwalimu wa Darasa / Somo
        if not can_manage_exams and u_role != 'ACADEMIC':
            if ex_fm_s not in (allowed_class_forms | allowed_sub_forms):
                continue

        # Watumiaji wengine (Mtaaluma/Walimu) huona vilivyofunguliwa (ACTIVE) tu
        if not can_manage_exams and not globally_open:
            continue

        # Chukua masomo ya mtihani na hesabu rangi (Njano = Imeanza, Kijani = Imekamilika 100% ikiwemo 'X')
        ex_subs = conn.execute('''SELECT s.id, s.name, s.code FROM exam_subjects es
                                  JOIN subjects s ON es.subject_id=s.id
                                  WHERE es.exam_id=? ORDER BY s.id''', (ex['id'],)).fetchall()
        if not ex_subs:
            ex_subs = conn.execute('''SELECT DISTINCT s.id, s.name, s.code FROM subjects s
                                      WHERE s.school_id=? AND (
                                          EXISTS (SELECT 1 FROM exam_marks em WHERE em.exam_id=? AND em.subject_id=s.id)
                                          OR EXISTS (SELECT 1 FROM student_subjects ss JOIN students st ON ss.student_id=st.id
                                                     WHERE st.school_id=? AND st.form_level=? AND ss.subject_id=s.id)
                                      ) ORDER BY s.id''', (sid, ex['id'], sid, ex_fm_s)).fetchall()
        if not ex_subs:
            ex_subs = all_subjects

        if not can_manage_exams and u_role != 'ACADEMIC' and ex_fm_s not in allowed_class_forms:
            ex_subs = [s for s in ex_subs if s['id'] in my_sub_ids]

        sub_badges = []
        for s in ex_subs:
            reg_row = conn.execute('''SELECT COUNT(*) AS cnt FROM student_subjects ss
                                      JOIN students st ON ss.student_id=st.id
                                      WHERE st.school_id=? AND st.form_level=? AND st.status IN ('ACTIVE','TRANSFERRED_IN')
                                      AND ss.subject_id=?''', (sid, ex_fm_s, s['id'])).fetchone()
            tot_reg = reg_row['cnt'] if reg_row else 0
            if tot_reg == 0:
                reg_row2 = conn.execute('''SELECT COUNT(*) AS cnt FROM students
                                           WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN')''',
                                        (sid, ex_fm_s)).fetchone()
                tot_reg = reg_row2['cnt'] if reg_row2 else 0

            mk_row = conn.execute('''SELECT COUNT(*) AS cnt FROM exam_marks m
                                     JOIN students st ON m.student_id=st.id
                                     WHERE m.school_id=? AND m.exam_id=? AND m.subject_id=?
                                     AND st.status IN ('ACTIVE','TRANSFERRED_IN')
                                     AND (m.score IS NOT NULL OR m.grade='X')''', (sid, ex['id'], s['id'])).fetchone()
            entered_cnt = mk_row['cnt'] if mk_row else 0

            if tot_reg > 0 and entered_cnt >= tot_reg:
                bg_color, txt_color = '#16a34a', '#ffffff'
            elif entered_cnt > 0:
                bg_color, txt_color = '#facc15', '#0f172a'
            else:
                bg_color, txt_color = '#e2e8f0', '#334155'

            sub_badges.append({
                'id': s['id'], 'name': s['name'], 'code': s['code'],
                'entered': entered_cnt, 'total': tot_reg,
                'bg': bg_color, 'fg': txt_color
            })

        ex_dict = dict(ex)
        ex_dict['sub_badges'] = sub_badges
        filtered_exams.append(ex_dict)

        # Tab 3 huonyesha mitihani iliyo ACTIVE & iliyofunguliwa na Mkuu wa Shule tu, ikichujwa na vichujio vya ndani ya Tab 3
        if globally_open:
            if t3_year != 'ALL' and ex_yr_s != t3_year:
                continue
            if t3_form != 'ALL' and ex_fm_s != t3_form:
                continue
            if t3_term != 'ALL' and ex_tm_s != t3_term:
                continue
            tab3_exams.append(ex_dict)

    active_exam = None
    exam_subjects_tab3 = []
    students_marks = []
    streams_list = []
    can_edit_tab3 = False

    if tab3_exams:
        first_ex = next(iter(tab3_exams))
        if not sel_exam_id:
            sel_exam_id = str(first_ex['id'])
        for fe in tab3_exams:
            if str(fe['id']) == str(sel_exam_id):
                active_exam = fe
                exam_subjects_tab3 = fe['sub_badges']
                break
        if not active_exam:
            active_exam = first_ex
            sel_exam_id = str(active_exam['id'])
            exam_subjects_tab3 = active_exam['sub_badges']

    if active_exam and exam_subjects_tab3:
        first_sb = next(iter(exam_subjects_tab3))
        if not sel_sub_id:
            sel_sub_id = str(first_sb['id'])
        is_my_class = any(d['form_level'] == active_exam['form_level'] for d in scope['class_duties'])
        is_my_sub = any(d['form_level'] == active_exam['form_level'] and str(d['subject_id']) == str(sel_sub_id) for d in scope['sub_duties'])
        can_edit_tab3 = bool(can_manage_exams or u_role == 'ACADEMIC' or is_my_class or is_my_sub)

        st_rows = conn.execute('''SELECT DISTINCT stream FROM students
                                  WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN')
                                  ORDER BY stream''', (sid, active_exam['form_level'])).fetchall()
        streams_list = [r['stream'] for r in st_rows if r['stream']]

        if not can_manage_exams and u_role != 'ACADEMIC' and is_my_class:
            my_streams = [d['stream'] for d in scope['class_duties'] if d['form_level'] == active_exam['form_level']]
            if my_streams:
                streams_list = [s for s in streams_list if s in my_streams]
                if sel_stream == 'ALL' and len(streams_list) == 1:
                    sel_stream = next(iter(streams_list))

        q_stu = '''SELECT st.*, m.score,
                          CASE WHEN m.score=-1 OR m.grade='X' THEN 1 ELSE 0 END AS is_absent,
                          m.entered_by
                   FROM students st
                   LEFT JOIN exam_marks m ON m.student_id=st.id AND m.exam_id=? AND m.subject_id=? AND m.school_id=?
                   WHERE st.school_id=? AND st.form_level=? AND st.status IN ('ACTIVE','TRANSFERRED_IN')'''
        params = [active_exam['id'], sel_sub_id, sid, sid, active_exam['form_level']]
        if sel_stream != 'ALL':
            q_stu += " AND st.stream=?"
            params.append(sel_stream)
        q_stu += " ORDER BY st.stream, st.full_name"
        students_marks = conn.execute(q_stu, params).fetchall()

    all_students_tab2 = conn.execute('''SELECT id, reg_no, full_name, form_level, stream FROM students
                                        WHERE school_id=? AND status IN ('ACTIVE','TRANSFERRED_IN')
                                        ORDER BY form_level, stream, full_name''', (sid,)).fetchall()
    conn.close()
    return render_template('exams.html', school=school, all_subjects=all_subjects,
                           filtered_exams=filtered_exams, tab3_exams=tab3_exams, active_exam=active_exam,
                           exam_subjects_tab3=exam_subjects_tab3, students_marks=students_marks,
                           streams_list=streams_list, all_students_tab2=all_students_tab2,
                           sel_exam_id=sel_exam_id, sel_sub_id=sel_sub_id, sel_stream=sel_stream,
                           avail_years=avail_years, avail_forms=avail_forms, avail_terms=avail_terms,
                           global_locks=global_locks, t3_year=t3_year, t3_form=t3_form, t3_term=t3_term,
                           can_manage_exams=can_manage_exams, is_admin_head=is_admin_head,
                           can_edit_tab3=can_edit_tab3, tab=tab, msg=msg)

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
                status_res = f"SENT ({resp.status}): {resp_txt[:55]}"
        except urllib.error.HTTPError as he:
            err_body = he.read().decode('utf-8', errors='ignore')
            status_res = f"FAILED ({he.code}) [{url}]: {err_body[:75]}"
        except Exception as e:
            status_res = f"FAILED [{url}]: {str(e)[:65]}"

    conn.execute("INSERT INTO sms_logs (school_id, phone, sms_type, message, status) VALUES (?,?,?,?,?)",
                 (sid, fmt_phone, sms_type, message_text, status_res))
    return status_res.startswith("SENT"), status_res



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
    sid = session['school_id']
    conn = get_db()

    conn.execute('''CREATE TABLE IF NOT EXISTS school_exams (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        exam_name TEXT, exam_category TEXT DEFAULT 'TERMINAL',
                        form_level TEXT, term TEXT DEFAULT 'Term I',
                        exam_year TEXT DEFAULT '2026')''')
    conn.execute('''CREATE TABLE IF NOT EXISTS exam_marks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        exam_id INTEGER, student_id INTEGER, subject_id INTEGER,
                        score REAL, grade TEXT, points INTEGER,
                        UNIQUE(exam_id, student_id, subject_id))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS sms_settings (
                        school_id INTEGER PRIMARY KEY, sender_id TEXT DEFAULT 'SCHOOL-SIS',
                        api_url TEXT DEFAULT '', api_key TEXT DEFAULT '')''')
    conn.execute('''CREATE TABLE IF NOT EXISTS sms_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                        phone TEXT, sms_type TEXT, message TEXT, status TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS report_remarks (
                     id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER,
                     exam_id INTEGER, student_id INTEGER,
                     character_note TEXT DEFAULT '', class_teacher_note TEXT DEFAULT '',
                     head_teacher_note TEXT DEFAULT '', closing_date TEXT DEFAULT '',
                     opening_date TEXT DEFAULT '',
                     UNIQUE(exam_id, student_id))''')
    conn.commit()

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    exams_list = conn.execute("SELECT * FROM school_exams WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall()
    streams = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='STREAM' ORDER BY value", (sid,)).fetchall()
    subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY code", (sid,)).fetchall()

    msg = request.args.get('msg', '')
    sel_exam = request.args.get('exam_id', str(exams_list[0]['id']) if exams_list else '')
    sel_str = request.args.get('stream', 'ALL')
    rep_mode = request.args.get('mode', 'analysis')
    sel_stu = request.args.get('student_id', '')
    print_scope = request.args.get('print_scope', 'one')
    results_data, subject_analysis, exam_obj = [], [], None
    div_summary, best_10, poor_10, sub_totals = {}, [], [], None

    if sel_exam:
        exam_obj = conn.execute("SELECT * FROM school_exams WHERE id=? AND school_id=?", (sel_exam, sid)).fetchone()
        if exam_obj:
            fl, trm, yr = exam_obj['form_level'], exam_obj['term'], exam_obj['exam_year']
            reg_subs = conn.execute('''SELECT DISTINCT s.* FROM subjects s
                                       JOIN student_subjects ss ON s.id = ss.subject_id
                                       JOIN students st ON ss.student_id = st.id
                                       WHERE s.school_id=? AND st.form_level=? AND st.status IN ('ACTIVE','TRANSFERRED_IN')
                                       ORDER BY s.code''', (sid, fl)).fetchall()
            if reg_subs:
                subjects = reg_subs

            q = "SELECT * FROM students WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN')"
            p = [sid, fl]
            if sel_str != 'ALL':
                q += " AND stream=?"
                p.append(sel_str)
            stus = conn.execute(q + " ORDER BY full_name", p).fetchall()

            cur_marks = {(m['student_id'], m['subject_id']): m['score']
                         for m in conn.execute("SELECT student_id, subject_id, score FROM exam_marks WHERE school_id=? AND exam_id=?", (sid, exam_obj['id'])).fetchall()}

            prev_exam = conn.execute("SELECT id FROM school_exams WHERE school_id=? AND form_level=? AND id < ? ORDER BY id DESC LIMIT 1",
                                     (sid, fl, exam_obj['id'])).fetchone()
            prev_avg_map = {}
            if prev_exam:
                p_rows = conn.execute("SELECT student_id, AVG(score) AS p_avg FROM exam_marks WHERE school_id=? AND exam_id=? GROUP BY student_id",
                                      (sid, prev_exam['id'])).fetchall()
                prev_avg_map = {r['student_id']: round(r['p_avg'], 2) for r in p_rows if r['p_avg'] is not None}

            stu_reg_map = {}
            for r in conn.execute("SELECT student_id, subject_id FROM student_subjects WHERE school_id=?", (sid,)).fetchall():
                stu_reg_map.setdefault(r['student_id'], set()).add(r['subject_id'])

            sub_scores_pool = {sub['id']: [] for sub in subjects}
            temp_students = []
            for s in stus:
                stu_subs = {}
                my_reg = stu_reg_map.get(s['id'], set())
                for sub in subjects:
                    sid_sub = sub['id']
                    sc = cur_marks.get((s['id'], sid_sub))
                    is_reg = (sid_sub in my_reg) or (sc is not None)
                    if sc is not None:
                        grd, pts = calc_necta_grade(sc)
                        sc_disp = int(sc) if float(sc).is_integer() else round(sc, 1)
                        stu_subs[sid_sub] = {'avg': sc, 'disp': f"{sc_disp}-{grd}", 'grade': grd, 'points': pts, 'pos': '-', 'is_reg': True}
                        sub_scores_pool[sid_sub].append((s['id'], sc))
                    else:
                        stu_subs[sid_sub] = {'avg': None, 'disp': '-', 'grade': 'ABS' if is_reg else '-', 'points': 0, 'pos': '-', 'is_reg': is_reg}
                temp_students.append((s, stu_subs))

            sub_pos_map = {}
            for sub in subjects:
                ranked = sorted(sub_scores_pool[sub['id']], key=lambda x: -x[1])
                tot_sat = len(ranked)
                for idx, (st_id, _) in enumerate(ranked, 1):
                    sub_pos_map[(st_id, sub['id'])] = f"{idx}/{tot_sat}"
            for s, stu_subs in temp_students:
                avgs, pts_list = [], []
                for sub in subjects:
                    d = stu_subs[sub['id']]
                    if d['avg'] is not None:
                        d['pos'] = sub_pos_map.get((s['id'], sub['id']), '-')
                        avgs.append(d['avg'])
                        pts_list.append(d['points'])

                for sub in subjects:
                    d = stu_subs[sub['id']]
                    if d['avg'] is None and d['is_reg']:
                        d['disp'] = '-' if len(avgs) > 0 else 'X'

                ov_tot = round(sum(avgs), 2) if avgs else 0
                ov_mean = round(ov_tot / len(avgs), 2) if avgs else 0
                ov_grd, _ = calc_necta_grade(ov_mean) if avgs else ('-', 0)
                best7 = sum(sorted(pts_list)[:7]) if len(pts_list) >= 7 else sum(pts_list)

                if len(avgs) == 0:
                    div_short = 'Absent'
                elif len(avgs) < 7:
                    div_short = 'Incomplete'
                elif 7 <= best7 <= 17: div_short = 'I'
                elif 18 <= best7 <= 21: div_short = 'II'
                elif 22 <= best7 <= 25: div_short = 'III'
                elif 26 <= best7 <= 33: div_short = 'IV'
                else: div_short = '0'

                status_txt, status_cls = '', ''
                if prev_exam and len(avgs) > 0 and s['id'] in prev_avg_map:
                    diff = round(ov_mean - prev_avg_map[s['id']], 1)
                    if diff > 0:
                        status_txt, status_cls = f"Improved (+{diff}%)", "st-imp"
                    elif diff < 0:
                        status_txt, status_cls = f"Dropped ({diff}%)", "st-drp"
                    else:
                        status_txt, status_cls = "Retained (0.0%)", "st-ret"

                results_data.append({
                    'student': s, 'subs': stu_subs, 'total': ov_tot, 'avg': ov_mean, 'grade': ov_grd,
                    'points': best7 if len(avgs) >= 7 else '-', 'division': div_short, 'sat': len(avgs),
                    'status_txt': status_txt, 'status_cls': status_cls
                })

            def div_order(dv):
                return {'I': 1, 'II': 2, 'III': 3, 'IV': 4, '0': 5, 'Incomplete': 6, 'Absent': 7}.get(dv, 8)

            results_data.sort(key=lambda x: (div_order(x['division']), x['points'] if isinstance(x['points'], int) else 999, -x['avg']))
            tot_class = len([x for x in results_data if x['sat'] >= 7])
            pos_counter = 0
            for r in results_data:
                if r['sat'] >= 7:
                    pos_counter += 1
                    r['rank'] = pos_counter
                elif r['sat'] > 0:
                    r['rank'] = 'Inc'
                else:
                    r['rank'] = 'abs'
                r['tot_class'] = tot_class

                sub_lines = []
                for sub in subjects:
                    d = r['subs'][sub['id']]
                    sc_txt = f"{d['avg']};{d['grade']}" if d['avg'] is not None else "-;-"
                    sub_lines.append(f"{sub['name']} - '{sc_txt}'")
                trm_sw = "WA KWANZA" if trm == 'Term I' else "WA PILI"
                fl_sw = {'Form One': 'KWANZA', 'Form Two': 'PILI', 'Form Three': 'TATU', 'Form Four': 'NNE'}.get(fl, fl)
                r['sms_text'] = (f"Ndugu Mzazi/Mlezi wa {r['student']['full_name']}: POKEA MATOKEO YA {exam_obj['exam_name']} MUHULA {trm_sw} "
                                 f"KIDATO CHA {fl_sw} {yr} " + " ".join(sub_lines) +
                                 f" Wastani:-{r['grade']} Division: {r['division']}, Nafasi: {r['rank']}/{tot_class}.")

            complete_stus = [r for r in results_data if r['sat'] >= 7]
            best_10 = complete_stus[:10]
            poor_10 = list(reversed(complete_stus[-10:])) if len(complete_stus) > 0 else []

            best_ids = {b['student']['id'] for b in best_10}
            poor_ids = {p['student']['id'] for p in poor_10 if p['student']['id'] not in best_ids}
            for r in results_data:
                sid_cur = r['student']['id']
                if sid_cur in best_ids:
                    r['pos_bg'] = '#dcfce7; color:#166534;'
                elif sid_cur in poor_ids:
                    r['pos_bg'] = '#fee2e2; color:#991b1b;'
                else:
                    r['pos_bg'] = ''

            results_data.sort(key=lambda x: str(x['student']['full_name'] or '').upper())
            div_keys = ['REG', 'SAT', 'ABS', 'INC', 'I', 'II', 'III', 'IV', '0']
            div_summary = {k: {'M': 0, 'F': 0, 'T': 0} for k in div_keys}
            for r in results_data:
                g_key = 'M' if str(r['student']['gender']).upper() in ('M', 'BOY', 'MALE') else 'F'
                div_summary['REG'][g_key] += 1
                div_summary['REG']['T'] += 1
                if r['sat'] == 0:
                    div_summary['ABS'][g_key] += 1
                    div_summary['ABS']['T'] += 1
                else:
                    div_summary['SAT'][g_key] += 1
                    div_summary['SAT']['T'] += 1
                    dv = r['division']
                    if dv == 'Incomplete':
                        div_summary['INC'][g_key] += 1
                        div_summary['INC']['T'] += 1
                    elif dv in div_summary:
                        div_summary[dv][g_key] += 1
                        div_summary[dv]['T'] += 1

            div_summary['PASSED'] = div_summary['I']['T'] + div_summary['II']['T'] + div_summary['III']['T'] + div_summary['IV']['T']
            div_summary['FAILED'] = div_summary['0']['T']
            div_summary['PASS_PCT'] = round((div_summary['PASSED'] / div_summary['SAT']['T']) * 100) if div_summary['SAT']['T'] > 0 else 0
            div_summary['I_III_PCT'] = round(((div_summary['I']['T'] + div_summary['II']['T'] + div_summary['III']['T']) / div_summary['SAT']['T']) * 100) if div_summary['SAT']['T'] > 0 else 0
            tot_div_pts = (div_summary['I']['T']*1) + (div_summary['II']['T']*2) + (div_summary['III']['T']*3) + (div_summary['IV']['T']*4) + (div_summary['0']['T']*5)
            tot_div_cnt = div_summary['PASSED'] + div_summary['FAILED']
            div_summary['DIV_GPA'] = round(tot_div_pts / tot_div_cnt, 4) if tot_div_cnt > 0 else 0.0

            sub_totals = {g: {'M': 0, 'F': 0, 'T': 0} for g in ['A', 'B', 'C', 'D', 'F']}
            sub_totals['ALL_AF'] = 0
            for sub in subjects:
                reg_m = reg_f = sat_m = sat_f = abs_m = abs_f = 0
                g_cnt = {g: {'M': 0, 'F': 0, 'T': 0} for g in ['A', 'B', 'C', 'D', 'F']}
                pts_sum, sat_tot = 0, 0
                for r in results_data:
                    d = r['subs'][sub['id']]
                    if not d['is_reg']:
                        continue
                    gk = 'M' if str(r['student']['gender']).upper() in ('M', 'BOY', 'MALE') else 'F'
                    if gk == 'M':
                        reg_m += 1
                    else:
                        reg_f += 1
                    if d['avg'] is not None:
                        if gk == 'M':
                            sat_m += 1
                        else:
                            sat_f += 1
                        g_cnt[d['grade']][gk] += 1
                        g_cnt[d['grade']]['T'] += 1
                        sub_totals[d['grade']][gk] += 1
                        sub_totals[d['grade']]['T'] += 1
                        sub_totals['ALL_AF'] += 1
                        pts_sum += d['points']
                        sat_tot += 1
                    else:
                        if gk == 'M':
                            abs_m += 1
                        else:
                            abs_f += 1
                if (reg_m + reg_f) > 0:
                    pass_cnt = sat_tot - g_cnt['F']['T']
                    pass_rt = round((pass_cnt / sat_tot) * 100) if sat_tot > 0 else 0
                    gpa = round(pts_sum / sat_tot, 2) if sat_tot > 0 else 0.0
                    if gpa <= 1.49 and sat_tot > 0:
                        comp, c_bg = "Grade A (Excellent)", "#16a34a"
                    elif gpa <= 2.49 and sat_tot > 0:
                        comp, c_bg = "Grade B (Very Good)", "#22c55e"
                    elif gpa <= 3.49 and sat_tot > 0:
                        comp, c_bg = "Grade C (GOOD)", "#86efac"
                    elif gpa <= 4.49 and sat_tot > 0:
                        comp, c_bg = "Grade D (Satisfactory)", "#fde047"
                    else:
                        comp, c_bg = "Grade F (Fail)", "#ef4444"
                    subject_analysis.append({
                        'subject': sub, 'reg': {'M': reg_m, 'F': reg_f, 'T': reg_m + reg_f},
                        'sat': {'M': sat_m, 'F': sat_f, 'T': sat_tot}, 'abs': {'M': abs_m, 'F': abs_f, 'T': abs_m + abs_f},
                        'grades': g_cnt, 'pass': pass_cnt, 'pass_rate': pass_rt, 'gpa': gpa, 'comp': comp, 'comp_bg': c_bg
                    })

    if request.method == 'POST':
        act_sms = request.form.get('action')
        if act_sms == 'save_report_remarks':
            st_rep_id = request.form.get('student_id')
            ex_rep_id = request.form.get('exam_id', sel_exam)
            char_nt = request.form.get('character_note', '').strip()
            ct_nt = request.form.get('class_teacher_note', '').strip()
            ht_nt = request.form.get('head_teacher_note', '').strip()
            cl_dt = request.form.get('closing_date', '').strip()
            op_dt = request.form.get('opening_date', '').strip()

            conn.execute('''INSERT INTO report_remarks (school_id, exam_id, student_id, character_note, class_teacher_note, head_teacher_note, closing_date, opening_date)
                            VALUES (?,?,?,?,?,?,?,?)
                            ON CONFLICT(exam_id, student_id) DO UPDATE SET
                            character_note=excluded.character_note,
                            class_teacher_note=excluded.class_teacher_note,
                            head_teacher_note=excluded.head_teacher_note,
                            closing_date=excluded.closing_date,
                            opening_date=excluded.opening_date''',
                         (sid, ex_rep_id, st_rep_id, char_nt, ct_nt, ht_nt, cl_dt, op_dt))
            if cl_dt or op_dt:
                conn.execute("UPDATE report_remarks SET closing_date=?, opening_date=? WHERE school_id=? AND exam_id=?",
                             (cl_dt, op_dt, sid, ex_rep_id))
            conn.commit()
            return redirect(url_for('reports', exam_id=ex_rep_id, stream=sel_str, mode='individual', student_id=st_rep_id,
                                    msg="Taarifa za Tabia, Maoni na Tarehe zimehifadhiwa kwenye Ripoti!"))

        elif act_sms == 'save_sms_api':
            conn.execute('''INSERT OR REPLACE INTO sms_settings (school_id, sender_id, api_url, api_key)
                            VALUES (?,?,?,?)''', (sid, request.form['sender_id'].strip().upper(),
                                                  request.form['api_url'].strip(), request.form['api_key'].strip()))
            conn.commit()
            return redirect(url_for('reports', exam_id=sel_exam, stream=sel_str, mode='sms', msg="Mipangilio ya SMS Gateway imehifadhiwa!"))

        elif act_sms == 'send_test_sms':
            test_ph = request.form.get('test_phone', '').strip()
            test_msg = request.form.get('test_message', '').strip()
            ok, st_msg = send_tz_sms(conn, sid, test_ph, test_msg, 'TEST_SMS')
            conn.commit()
            return redirect(url_for('reports', exam_id=sel_exam, stream=sel_str, mode='sms',
                                    msg=f"{'Imefanikiwa' if ok else 'Imeshindikana'}: {st_msg}"))

        elif act_sms == 'send_single_sms':
            ph = request.form.get('single_phone', '').strip()
            txt = request.form.get('single_message', '').strip()
            ok, st_msg = send_tz_sms(conn, sid, ph, txt, 'SINGLE_SMS')
            conn.commit()
            return redirect(url_for('reports', exam_id=sel_exam, stream=sel_str, mode='sms',
                                    msg=f"{'SMS Imetumwa' if ok else 'Hitilafu'}: {st_msg}"))

        elif act_sms == 'send_selected_sms':
            sel_stu_ids = request.form.getlist('sms_student_ids')
            custom_notice = request.form.get('custom_notice', '').strip()
            sent_c, fail_c, last_err = 0, 0, ''
            for r in results_data:
                st_id_str = str(r['student']['id'])
                if st_id_str in sel_stu_ids:
                    ph = request.form.get(f"phone_{st_id_str}", r['student']['parent_phone'] or '').strip()
                    txt = custom_notice if custom_notice else request.form.get(f"msg_{st_id_str}", r['sms_text']).strip()
                    if ph and txt:
                        ok, st_msg = send_tz_sms(conn, sid, ph, txt, 'BULK_SMS')
                        if ok:
                            sent_c += 1
                        else:
                            fail_c += 1
                            last_err = st_msg
            conn.commit()
            err_note = f" | Sababu: {last_err}" if last_err else ""
            return redirect(url_for('reports', exam_id=sel_exam, stream=sel_str, mode='sms',
                                    msg=f"Matokeo ya SMS: Zimetumwa {sent_c}, Zimeshindikana {fail_c}{err_note}"))

    scope = get_user_scope(conn, sid)
    u_role = session.get('role', '')
    is_admin_role = (u_role == 'ADMIN')
    is_head_role = (u_role in ('HEAD', 'ACADEMIC') or scope['is_acad'])
    is_ct_role = bool(scope['class_duties'])
    can_view_individual = bool(is_admin_role or is_head_role or is_ct_role)

    if not scope['is_acad']:
        allowed_pairs = {(d['form_level'], d['stream']) for d in scope['class_duties']}
        my_sub_ids = {d['subject_id'] for d in scope['sub_duties']}
        my_forms = {d['form_level'] for d in scope['sub_duties']}
        results_data = [r for r in results_data if (r['student']['form_level'], r['student']['stream']) in allowed_pairs or r['student']['form_level'] in my_forms]
        if not allowed_pairs and my_sub_ids:
            subjects = [s for s in subjects if s['id'] in my_sub_ids]
            subject_analysis = [sa for sa in subject_analysis if sa['subject']['id'] in my_sub_ids]

    ind_student_res = None
    if results_data:
        for r in results_data:
            if str(r['student']['id']) == str(sel_stu):
                ind_student_res = r
                break
        if not ind_student_res:
            ind_student_res = next(iter(results_data))
            sel_stu = str(ind_student_res['student']['id'])

    remarks_map = {}
    default_dates = {'closing_date': '04/12/2026', 'opening_date': '11/01/2027'}
    if exam_obj:
        for rm in conn.execute("SELECT * FROM report_remarks WHERE school_id=? AND exam_id=?", (sid, exam_obj['id'])).fetchall():
            remarks_map[rm['student_id']] = rm
            if rm['closing_date']:
                default_dates['closing_date'] = rm['closing_date']
            if rm['opening_date']:
                default_dates['opening_date'] = rm['opening_date']

    remark_obj = remarks_map.get(ind_student_res['student']['id']) if ind_student_res else None
    sms_cfg = conn.execute("SELECT * FROM sms_settings WHERE school_id=?", (sid,)).fetchone()
    sms_logs = conn.execute("SELECT * FROM sms_logs WHERE school_id=? ORDER BY id DESC LIMIT 50", (sid,)).fetchall()
    conn.close()
    return render_template('reports.html', school=school, exams_list=exams_list, streams=streams, subjects=subjects,
                           results_data=results_data, subject_analysis=subject_analysis, sub_totals=sub_totals,
                           div_summary=div_summary, best_10=best_10, poor_10=poor_10, exam_obj=exam_obj,
                           sel_exam=sel_exam, sel_str=sel_str, rep_mode=rep_mode, sel_stu=sel_stu,
                           print_scope=print_scope, ind_student_res=ind_student_res, remark_obj=remark_obj,
                           remarks_map=remarks_map, default_dates=default_dates,
                           can_view_individual=can_view_individual, is_admin_role=is_admin_role,
                           can_edit_ct=(is_admin_role or is_ct_role), can_edit_ht=(is_admin_role or is_head_role),
                           sms_cfg=sms_cfg, sms_logs=sms_logs, msg=msg)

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
