def register_routes(app):
    from app import get_db, request, session, jsonify
    @app.route('/api/offline/bootstrap')
    def offline_bootstrap():
        if 'user_id' not in session: return jsonify({'ok':False}), 401
        sid = session.get('school_id', 1); conn = get_db()
        try:
            stus = [dict(r) for r in conn.execute("SELECT id, reg_no, prems_number, full_name, gender, form_level, stream, status FROM students WHERE school_id=? AND status='ACTIVE' ORDER BY full_name", (sid,)).fetchall()]
            subs = [dict(r) for r in conn.execute("SELECT id, code, name FROM subjects WHERE school_id=? ORDER BY code", (sid,)).fetchall()]
            tchs = [dict(r) for r in conn.execute("SELECT id, full_name, gender, phone, subject, roles, status FROM teachers WHERE school_id=? ORDER BY full_name", (sid,)).fetchall()]
            exms = [dict(r) for r in conn.execute("SELECT id, exam_name, exam_year, term, is_locked FROM school_exams WHERE school_id=? ORDER BY id DESC LIMIT 12", (sid,)).fetchall()]
        except Exception: stus, subs, tchs, exms = [], [], [], []
        conn.close()
        return jsonify({'ok':True, 'students':stus, 'subjects':subs, 'teachers':tchs, 'exams':exms})
    @app.route('/api/offline/sync', methods=['POST'])
    def offline_sync():
        if 'user_id' not in session: return jsonify({'ok':False}), 401
        sid = session.get('school_id', 1); items = (request.get_json(silent=True) or {}).get('items', []); conn = get_db(); synced = 0
        for it in items:
            kind, d = it.get('kind',''), it.get('data', {})
            try:
                if kind == 'add_student':
                    fn = f"{d.get('first_name','')} {d.get('middle_name','')} {d.get('last_name','')}".strip() or d.get('full_name','')
                    conn.execute("INSERT OR IGNORE INTO students (school_id, reg_no, prems_number, full_name, gender, form_level, stream, status) VALUES (?,?,?,?,?,?,?,'ACTIVE')", (sid, d.get('reg_no',''), d.get('prems_number',''), fn.upper(), d.get('gender','M'), d.get('form_level','FORM I'), d.get('stream','A')))
                elif kind == 'add_teacher':
                    conn.execute("INSERT OR IGNORE INTO teachers (school_id, nin, full_name, gender, phone, subject, status) VALUES (?,?,?,?,?,?,'VERIFIED')", (sid, d.get('nin',''), str(d.get('full_name','')).upper(), d.get('gender','M'), d.get('phone',''), d.get('subject','')))
                elif kind == 'save_mark':
                    conn.execute("DELETE FROM exam_marks WHERE school_id=? AND exam_id=? AND subject_id=? AND student_id=?", (sid, d.get('exam_id'), d.get('subject_id'), d.get('student_id')))
                    conn.execute("INSERT INTO exam_marks (school_id, exam_id, subject_id, student_id, score) VALUES (?,?,?,?,?)", (sid, d.get('exam_id'), d.get('subject_id'), d.get('student_id'), float(d.get('score', 0))))
                elif kind == 'save_scheme':
                    conn.execute("INSERT INTO teacher_schemes (school_id, teacher_id, subject_name, form_level, term, year, status) VALUES (?,?,?,?,?,?,'DRAFT')", (sid, session.get('teacher_id',0), d.get('subject_name',''), d.get('form_level',''), d.get('term','Term I'), d.get('year',2026)))
                synced += 1
            except Exception: pass
        conn.commit(); conn.close(); return jsonify({'ok':True, 'synced':synced})
