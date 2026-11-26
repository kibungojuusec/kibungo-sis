# ==============================================================================
# SEHEMU YA 1: MAKTABA MUHIMU (IMPORTS) NA KUWASHA MFUMO
# ==============================================================================
from flask import Flask, render_template, request, redirect, url_for, session, send_file, jsonify
import sqlite3
import io
import math
import pandas as pd

try:
    from mtaa import tanzania
except ImportError:
    tanzania = None

app = Flask(__name__)
app.secret_key = 'kibungo_juu_secret_key_2026'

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
def get_db():
    conn = sqlite3.connect('kibungo_school.db')
    conn.row_factory = sqlite3.Row
    return conn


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


# ==============================================================================
# SEHEMU YA 4: SAJILI SHULE & MIPANGILIO (SCHOOL SETUP - SEHEMU YA A)
# ==============================================================================
@app.route('/school_setup', methods=['GET', 'POST'])
def school_setup():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()
    active_tab = request.args.get('tab', 'tab1')

    if request.method == 'POST':
        action = request.form.get('action', '')
        active_tab = request.form.get('current_tab', 'tab1')

        if action == 'update_school_gps':
            conn.execute("""UPDATE schools SET name=?, reg_number=?, region=?, district=?, division=?, ward=?, latitude=?, longitude=?
                            WHERE id=?""", (
                request.form.get('name'), request.form.get('reg_number'),
                request.form.get('region'), request.form.get('district'),
                request.form.get('division', ''), request.form.get('ward'),
                float(request.form.get('latitude') or -6.8235),
                float(request.form.get('longitude') or 37.6612), sid
            ))
            conn.commit()

        elif action == 'add_location':
            school_row = conn.execute("SELECT latitude, longitude FROM schools WHERE id=?", (sid,)).fetchone()
            lat = float(request.form.get('latitude') or 0)
            lon = float(request.form.get('longitude') or 0)
            dist = calculate_gps_distance(school_row['latitude'], school_row['longitude'], lat, lon) if (lat and lon) else 0.0
            conn.execute("""INSERT INTO school_locations (school_id, region, district, ward, village, sub_village, latitude, longitude, distance_km)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
                sid, request.form.get('region', ''), request.form.get('district', ''),
                request.form.get('ward', ''), request.form.get('village', ''),
                request.form.get('sub_village', ''), lat, lon, dist
            ))
            conn.commit()

        elif action == 'delete_location':
            conn.execute("DELETE FROM school_locations WHERE id=? AND school_id=?", (request.form.get('loc_id'), sid))
            conn.commit()

        elif action == 'save_subjects':
            for item in request.form.getlist('selected_subjects'):
                parts = item.split('|')
                if len(parts) == 3:
                    code, name, cat = parts
                    if not conn.execute("SELECT id FROM subjects WHERE school_id=? AND code=?", (sid, code)).fetchone():
                        conn.execute("INSERT INTO subjects (school_id, code, name, category) VALUES (?, ?, ?, ?)", (sid, code, name, cat))
            conn.commit()

        elif action == 'delete_subjects':
            for sub_id in request.form.getlist('sub_ids'):
                conn.execute("DELETE FROM subjects WHERE id=? AND school_id=?", (sub_id, sid))
                conn.execute("DELETE FROM student_subjects WHERE subject_id=?", (sub_id,))
            conn.commit()
        elif action == 'add_setting':
            stype = request.form.get('setting_type')
            val = request.form.get('value', '').strip().upper()
            if val:
                conn.execute("INSERT INTO school_settings (school_id, setting_type, value) VALUES (?, ?, ?)", (sid, stype, val))
                conn.commit()

        elif action == 'delete_setting':
            conn.execute("DELETE FROM school_settings WHERE id=? AND school_id=?", (request.form.get('setting_id'), sid))
            conn.commit()

        elif action == 'assign_class_teacher':
            tid = request.form.get('teacher_id')
            fl = request.form.get('form_level')
            st = request.form.get('stream')
            if tid and fl and st:
                conn.execute("DELETE FROM class_teachers WHERE school_id=? AND form_level=? AND stream=?", (sid, fl, st))
                conn.execute("INSERT INTO class_teachers (school_id, teacher_id, form_level, stream) VALUES (?, ?, ?, ?)", (sid, tid, fl, st))
                conn.commit()

        elif action == 'delete_class_teachers':
            for cid in request.form.getlist('ct_ids'):
                conn.execute("DELETE FROM class_teachers WHERE id=? AND school_id=?", (cid, sid))
            conn.commit()

        elif action == 'assign_subject_teacher':
            tid = request.form.get('teacher_id')
            sub_id = request.form.get('subject_id')
            fl = request.form.get('form_level')
            st = request.form.get('stream')
            if tid and sub_id and fl and st:
                conn.execute("INSERT INTO teacher_subjects (school_id, teacher_id, subject_id, form_level, stream) VALUES (?, ?, ?, ?, ?)",
                             (sid, tid, sub_id, fl, st))
                conn.commit()

        elif action == 'delete_subject_teachers':
            for tsid in request.form.getlist('ts_ids'):
                conn.execute("DELETE FROM teacher_subjects WHERE id=? AND school_id=?", (tsid, sid))
            conn.commit()

        elif action == 'bulk_assign_students':
            stu_ids = request.form.getlist('student_ids')
            fl = request.form.get('form_level')
            st = request.form.get('stream')
            cb = request.form.get('combination')
            sub_ids = request.form.getlist('assign_subject_ids')
            for st_id in stu_ids:
                if fl:
                    conn.execute("UPDATE students SET form_level=? WHERE id=? AND school_id=?", (fl, st_id, sid))
                if st:
                    conn.execute("UPDATE students SET stream=? WHERE id=? AND school_id=?", (st, st_id, sid))
                if cb:
                    conn.execute("UPDATE students SET combination=? WHERE id=? AND school_id=?", (cb, st_id, sid))
                for sub_id in sub_ids:
                    if not conn.execute("SELECT id FROM student_subjects WHERE student_id=? AND subject_id=?", (st_id, sub_id)).fetchone():
                        conn.execute("INSERT INTO student_subjects (student_id, subject_id) VALUES (?, ?)", (st_id, sub_id))
            conn.commit()

        elif action == 'set_incoming_transfer':
            t_from = request.form.get('transfer_from', '').strip()
            for st_id in request.form.getlist('student_ids'):
                conn.execute("UPDATE students SET status='TRANSFERRED_IN', transfer_from=? WHERE id=? AND school_id=?", (t_from, st_id, sid))
            conn.commit()

        elif action == 'delete_students':
            for st_id in request.form.getlist('student_ids'):
                conn.execute("DELETE FROM students WHERE id=? AND school_id=?", (st_id, sid))
                conn.execute("DELETE FROM student_subjects WHERE student_id=?", (st_id,))
            conn.commit()

        elif action == 'change_student_status':
            st_id = request.form.get('student_id')
            new_status = request.form.get('status')
            if st_id and new_status:
                conn.execute("UPDATE students SET status=? WHERE id=? AND school_id=?", (new_status, st_id, sid))
                conn.commit()

        elif action == 'update_full_student':
            st_id = request.form.get('student_id')
            fn = request.form.get('first_name', '').strip()
            mn = request.form.get('middle_name', '').strip()
            ln = request.form.get('last_name', '').strip()
            full_name = " ".join(filter(None, [fn, mn, ln]))
            conn.execute("""UPDATE students SET reg_no=?, prems_number=?, gender=?, first_name=?, middle_name=?, last_name=?,
                            full_name=?, dob=?, umri=?, birth_cert_no=?, place_of_birth=?, form_level=?, is_repeater=?,
                            orphan_status=?, parent_name=?, parent_phone=?, region=?, district=?, ward=?, village=?,
                            sub_village=?, distance_km=?, home_address=? WHERE id=? AND school_id=?""", (
                request.form.get('reg_no'), request.form.get('prems_number', ''), request.form.get('gender'),
                fn, mn, ln, full_name, request.form.get('dob', ''), request.form.get('umri', ''),
                request.form.get('birth_cert_no', ''), request.form.get('place_of_birth', ''),
                request.form.get('form_level', 'HAJAPANGIWA'), request.form.get('is_repeater', 'HAPANA'),
                request.form.get('orphan_status', 'HAPANA'), request.form.get('parent_name', ''),
                request.form.get('parent_phone', ''), request.form.get('region', ''), request.form.get('district', ''),
                request.form.get('ward', ''), request.form.get('village', ''), request.form.get('sub_village', ''),
                float(request.form.get('distance_km') or 0), request.form.get('home_address', ''), st_id, sid
            ))
            conn.commit()

        return redirect(url_for('school_setup', tab=active_tab))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    locations = conn.execute("SELECT * FROM school_locations WHERE school_id=? ORDER BY village, sub_village", (sid,)).fetchall()
    subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY code", (sid,)).fetchall()
    streams = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='STREAM' ORDER BY value", (sid,)).fetchall()
    combinations = conn.execute("SELECT * FROM school_settings WHERE school_id=? AND setting_type='COMBINATION' ORDER BY value", (sid,)).fetchall()
    teachers = conn.execute("SELECT * FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()
    c_teachers = conn.execute("SELECT ct.id, ct.form_level, ct.stream, t.full_name FROM class_teachers ct JOIN teachers t ON ct.teacher_id = t.id WHERE ct.school_id=?", (sid,)).fetchall()
    t_subjects = conn.execute("SELECT ts.id, ts.form_level, ts.stream, t.full_name, s.name AS subject_name FROM teacher_subjects ts JOIN teachers t ON ts.teacher_id = t.id JOIN subjects s ON ts.subject_id = s.id WHERE ts.school_id=?", (sid,)).fetchall()
    students = conn.execute("SELECT s.*, (SELECT COUNT(*) FROM student_subjects ss WHERE ss.student_id = s.id) AS sub_count FROM students s WHERE s.school_id=? ORDER BY s.full_name", (sid,)).fetchall()
    all_regions = sorted(list(tanzania.keys())) if tanzania else ['ARUSHA', 'DAR ES SALAAM', 'DODOMA', 'GEITA', 'IRINGA', 'KAGERA', 'KATAVI', 'KIGOMA', 'KILIMANJARO', 'LINDI', 'MANYARA', 'MARA', 'MBEYA', 'MOROGORO', 'MTWARA', 'MWANZA', 'NJOMBE', 'PWANI', 'RUKWA', 'RUVUMA', 'SHINYANGA', 'SIMIYU', 'SINGIDA', 'SONGWE', 'TABORA', 'TANGA']
    conn.close()
    return render_template('setup.html', school=school, active_tab=active_tab, locations=locations, subjects=subjects, master_subjects=MASTER_SUBJECTS, streams=streams, combinations=combinations, teachers=teachers, c_teachers=c_teachers, t_subjects=t_subjects, students=students, all_regions=all_regions)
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
    cls_filter = request.args.get('form_filter', '')

    if request.method == 'POST':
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
                                    gender, dob, umri, birth_cert_no, place_of_birth, form_level, is_repeater,
                                    orphan_status, parent_name, parent_phone, region, district, ward,
                                    village, sub_village, distance_km, home_address
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
                    sid, reg_no, request.form.get('prems_number', '').strip(), fn, mn, ln, full_name,
                    request.form.get('gender', 'M'), request.form.get('dob', ''), request.form.get('umri', ''),
                    request.form.get('birth_cert_no', ''), request.form.get('place_of_birth', ''), fl,
                    request.form.get('is_repeater', 'HAPANA'), request.form.get('orphan_status', 'HAPANA'),
                    request.form.get('parent_name', ''), request.form.get('parent_phone', ''),
                    request.form.get('region', ''), request.form.get('district', ''), request.form.get('ward', ''),
                    request.form.get('village', ''), request.form.get('sub_village', ''),
                    float(request.form.get('distance_km') or 0), request.form.get('home_address', '')
                ))
                conn.commit()
                msg = f"Mwanafunzi {full_name} amesajiliwa kikamilifu!"
                cls_filter = fl
            except sqlite3.IntegrityError:
                msg = f"Hitilafu: Namba ya usajili {reg_no} tayari ipo kwenye mfumo!"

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
                                conn.execute("INSERT INTO students (school_id, reg_no, full_name, gender, form_level, stream) VALUES (?, ?, ?, ?, ?, ?)",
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
    student_list = conn.execute("""SELECT s.*, (SELECT COUNT(*) FROM student_subjects ss WHERE ss.student_id = s.id) AS sub_count
                                   FROM students s WHERE s.school_id=? AND s.form_level=? AND s.status IN ('ACTIVE','TRANSFERRED_IN')
                                   ORDER BY s.full_name""", (sid, cls_filter)).fetchall() if cls_filter else []
    conn.close()
    return render_template('students.html', school=school, students=student_list, cls_filter=cls_filter, locations=locations, msg=msg)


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
    return send_file(output, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name=filename)
# ==============================================================================
# SEHEMU YA 6: WALIMU (STAFF REGISTRY)
# ==============================================================================
@app.route('/teachers', methods=['GET', 'POST'])
def teachers():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    sid = session['school_id']
    conn = get_db()

    if request.method == 'POST':
        action = request.form.get('action', 'add_teacher')

        if action == 'add_teacher':
            nin = request.form.get('nin', '').strip()
            full_name = request.form.get('full_name', '').strip().upper()
            gender = request.form.get('gender', 'MALE')
            phone = request.form.get('phone', '').strip()
            email = request.form.get('email', '').strip()
            emp_type = request.form.get('employment_type', 'PERMANENT')
            roles_list = request.form.getlist('roles')
            roles = ", ".join(roles_list) if roles_list else 'SUBJECT TEACHER'

            try:
                conn.execute("""INSERT INTO teachers (school_id, nin, full_name, gender, phone, email, employment_type, roles)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", (sid, nin, full_name, gender, phone, email, emp_type, roles))
                if phone:
                    conn.execute("""INSERT OR IGNORE INTO users (school_id, username, password, full_name, role)
                                    VALUES (?, ?, '1234', ?, 'subject teacher')""", (sid, phone, full_name))
                conn.commit()
            except sqlite3.IntegrityError:
                pass

        elif action == 'update_teacher':
            tid = request.form.get('teacher_id')
            conn.execute("""UPDATE teachers SET nin=?, gender=?, full_name=?, phone=?, email=?, employment_type=?, status=?, roles=?
                            WHERE id=? AND school_id=?""", (
                request.form.get('nin', '').strip(), request.form.get('gender'),
                request.form.get('full_name', '').strip().upper(), request.form.get('phone', '').strip(),
                request.form.get('email', '').strip(), request.form.get('employment_type'),
                request.form.get('status'), request.form.get('roles', 'SUBJECT TEACHER'), tid, sid
            ))
            conn.commit()

        elif action == 'delete_teachers':
            for tid in request.form.getlist('teacher_ids'):
                conn.execute("DELETE FROM teachers WHERE id=? AND school_id=?", (tid, sid))
            conn.commit()

        return redirect(url_for('teachers'))

    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    teacher_list = conn.execute("SELECT * FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()
    conn.close()
    return render_template('teachers.html', school=school, teachers=teacher_list)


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
# SEHEMU YA 8: KUWASHA SEVA (RUN SERVER)
# ==============================================================================
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
