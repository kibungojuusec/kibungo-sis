import os, sqlite3
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, session
from werkzeug.utils import secure_filename
vault_bp = Blueprint('vault_bp', __name__)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, 'kibungo_school.db')
@vault_bp.route('/vitabu_mitihani', methods=['GET', 'POST'])
def vitabu_mitihani():
    if 'user_id' not in session: return redirect(url_for('login'))
    sid = session.get('school_id') or 1
    uname = session.get('full_name') or session.get('username') or 'Mtumiaji'
    urole = str(session.get('role') or '').upper()
    from app import get_db; conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS academic_vault (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, category TEXT, title TEXT, form_level TEXT, subject_name TEXT, exam_year TEXT, file_path TEXT, uploaded_by TEXT, uploaded_at TEXT)")
    msg = request.args.get('msg', '')
    sec = request.args.get('sec', 'ALL')
    if request.method == 'POST':
        act = request.form.get('action', '')
        if act == 'upload_doc':
            cat = 'KITABU' if request.form.get('category') == 'KITABU' else 'MTIHANI'
            f_doc = request.files.get('vault_file')
            if f_doc and f_doc.filename:
                v_dir = os.path.join(BASE_DIR, 'static', 'uploads', 'academic_vault')
                os.makedirs(v_dir, exist_ok=True)
                fn = f"vault_{sid}_{int(datetime.now().timestamp())}_{secure_filename(f_doc.filename)}"
                from file_compressor import compress_and_save_upload; compress_and_save_upload(f_doc, os.path.join(v_dir, fn))
                conn.execute("DELETE FROM academic_vault WHERE school_id=? AND UPPER(TRIM(title))=UPPER(TRIM(?)) AND UPPER(TRIM(form_level))=UPPER(TRIM(?))", (sid, request.form.get('title',''), request.form.get('form_level','')))
                conn.execute("INSERT INTO academic_vault (school_id, category, title, form_level, subject_name, exam_year, file_path, uploaded_by, uploaded_at) VALUES (?,?,?,?,?,?,?,?,DATE('now'))", (sid, cat, request.form.get('title','').strip().upper(), request.form.get('form_level','Form One'), request.form.get('subject_name','').strip().upper(), request.form.get('exam_year',str(datetime.now().year)), f"/static/uploads/academic_vault/{fn}", f"{uname} ({urole})"))
                conn.commit()
                msg = '✅ Kitabu kimepakiwa kwenye eneo la Vitabu!' if cat=='KITABU' else '✅ Mtihani umepakiwa kwenye eneo la Mitihani!'
        elif act == 'delete_doc':
            did = request.form.get('doc_id')
            row = conn.execute("SELECT uploaded_by FROM academic_vault WHERE id=? AND school_id=?", (did, sid)).fetchone()
            is_ldr = any(r in urole for r in ('ADMIN','HEAD','ACADEMIC','SECOND_MASTER','SUPER_ADMIN'))
            if row and (is_ldr or uname in str(row['uploaded_by'])):
                conn.execute("DELETE FROM academic_vault WHERE id=? AND school_id=?", (did, sid)); conn.commit()
                msg = '🗑️ Nyaraka imefutwa.'
        conn.close()
        return redirect(url_for('vault_bp.vitabu_mitihani', sec=sec, msg=msg))
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    books_list = conn.execute("SELECT * FROM academic_vault WHERE school_id=? AND UPPER(COALESCE(category,''))='KITABU' ORDER BY id DESC", (sid,)).fetchall()
    exams_list = conn.execute("SELECT * FROM academic_vault WHERE school_id=? AND UPPER(COALESCE(category,''))!='KITABU' ORDER BY id DESC", (sid,)).fetchall()
    conn.close()
    return render_template('vitabu_mitihani.html', school=school, books_list=books_list, exams_list=exams_list, sec=sec, msg=msg, uname=uname, urole=urole)
