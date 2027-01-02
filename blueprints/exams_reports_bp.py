import os
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def register_routes(app):
    from app import get_db, get_user_scope, ensure_rbac_tables, ensure_multischool_tables, ensure_school_extra_cols, ensure_teacher_columns, ensure_student_columns, calc_necta_grade, init_advanced_exam_tables, build_styled_excel, MASTER_SUBJECTS, render_template, request, redirect, url_for, session, send_file, jsonify, os, io, math, json, datetime, timedelta
    import re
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
                                             WHERE school_id=? AND form_level=? AND term=? AND CAST(exam_year AS TEXT)=?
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
        is_leadership = (is_admin_or_head or is_academic)
        scope = get_user_scope(conn, sid)
        my_class_forms = {d['form_level'] for d in scope['class_duties']}
        is_class_teacher_any = bool(my_class_forms)
        can_see_tab1 = is_leadership
        can_see_tab2 = is_leadership or is_class_teacher_any or any(r not in ('TEACHER','STAFF','STUDENT','PARENT') for r in u_roles)
    
        active_tab = request.args.get('tab', 'launcher')
        sub_step = request.args.get('step', 'A')
        msg = request.args.get('msg', '')
    
        sel_year = request.args.get('year', str(datetime.now().year))
        sel_form = request.args.get('form', 'Form One')
        sel_term = request.args.get('term', 'Term I')
        sel_exam_id = int(request.args.get('exam_id') or 0)
        sel_sub_id = int(request.args.get('subject_id') or 0)
        sel_stream = request.args.get('stream', 'ALL')
        if request.method == 'POST':
            act = request.form.get('action', '')
            active_tab = request.form.get('current_tab', active_tab)
            sub_step = request.form.get('current_step', sub_step)
    
            if act == 'create_exam':
                if not is_leadership:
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
    
        act_ex = [e for e in all_exams if str(e['status']).upper()=='ACTIVE']
        ex_avail_years = sorted(list({str(e['exam_year']) for e in act_ex}), reverse=True)
        if sel_year not in ex_avail_years: sel_year = ex_avail_years[0] if ex_avail_years else ''
        ex_yr_list = [e for e in act_ex if str(e['exam_year'])==sel_year]
        ex_avail_terms = [t for t in ('Term I','Term II') if any(e['term']==t for e in ex_yr_list)]
        if sel_term not in ex_avail_terms: sel_term = ex_avail_terms[0] if ex_avail_terms else ''
        ex_tm_list = [e for e in ex_yr_list if e['term']==sel_term]
        ex_avail_forms = [f for f in ('Form One','Form Two','Form Three','Form Four') if any(e['form_level']==f for e in ex_tm_list)]
        if sel_form not in ex_avail_forms: sel_form = ex_avail_forms[0] if ex_avail_forms else ''
        can_view_progress = is_leadership or (is_class_teacher_any and sel_form in my_class_forms)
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
        if not can_view_progress:
            exam_subjects = [sb for sb in exam_subjects if sb['id'] in allowed_sub_ids]
    
        if not any(s['id'] == sel_sub_id for s in exam_subjects) and exam_subjects:
            if not is_leadership and allowed_sub_ids:
                my_subs = [s for s in exam_subjects if s['id'] in allowed_sub_ids]
                sel_sub_id = my_subs[0]['id'] if my_subs else exam_subjects[0]['id']
            else:
                sel_sub_id = exam_subjects[0]['id']
    
        can_edit_marks = is_academic or ((not is_leadership) and (sel_sub_id in allowed_sub_ids))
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
    
        cand_cnt_1q = {r['exam_id']: r['c'] for r in conn.execute("SELECT exam_id, COUNT(*) AS c FROM exam_candidates GROUP BY exam_id").fetchall()}
        mk_sub_1q = {(r['exam_id'], r['subject_id']): r['c'] for r in conn.execute("SELECT exam_id, subject_id, COUNT(*) AS c FROM exam_marks WHERE school_id=? GROUP BY exam_id, subject_id", (sid,)).fetchall()}
        mk_ex_1q = {r['exam_id']: r['c'] for r in conn.execute("SELECT exam_id, COUNT(*) AS c FROM exam_marks WHERE school_id=? GROUP BY exam_id", (sid,)).fetchall()}
        subject_progress = []
        if active_exam:
            tot_cands = cand_cnt_1q.get(active_exam['id'], 0)
            for sb in exam_subjects:
                cnt_m = mk_sub_1q.get((active_exam['id'], sb['id']), 0)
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
    
        exam_bars = []
        for me in matching_exams:
            t_c = cand_cnt_1q.get(me['id'], 0) or conn.execute("SELECT COUNT(*) AS c FROM students WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN')", (sid, sel_form)).fetchone()['c']
            e_c = mk_sub_1q.get((me['id'], sel_sub_id), 0) if sel_sub_id else 0
            pct = round((e_c / t_c) * 100, 1) if t_c else 0.0
            col = ('#fee2e2','#dc2626','#7f1d1d') if e_c==0 else (('#fce7f3','#ec4899','#831843') if pct<=30 else (('#fef9c3','#eab308','#713f12') if pct<=50 else (('#dcfce7','#4ade80','#14532d') if pct<=75 else ('#bbf7d0','#15803d','#ffffff'))))
            exam_bars.append({'id': me['id'], 'name': me['exam_name'], 'total': t_c, 'entered': e_c, 'pct': pct, 'bg': col[0], 'fill': col[1], 'txt': col[2]})
        leadership_matrix = []
        if can_view_progress and sel_form:
            st_cnt = conn.execute("SELECT COUNT(*) AS c FROM students WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN')", (sid, sel_form)).fetchone()['c']
            for me in [e for e in all_exams if e['form_level']==sel_form and str(e['exam_year'])==str(sel_year) and e['term']==sel_term and str(e['status']).upper()=='ACTIVE']:
                tc = cand_cnt_1q.get(me['id'], 0) or st_cnt
                sc = conn.execute("SELECT COUNT(DISTINCT subject_id) AS c FROM exam_marks WHERE school_id=? AND exam_id=?", (sid, me['id'])).fetchone()['c'] or conn.execute("SELECT COUNT(*) AS c FROM exam_subjects WHERE exam_id=?", (me['id'],)).fetchone()['c'] or len(exam_subjects)
                mc = mk_ex_1q.get(me['id'], 0)
                exp = max(tc * sc, mc)
                pct = round((mc / exp) * 100, 1) if exp else 0.0
                col = ('#fee2e2','#dc2626','#7f1d1d') if mc==0 else (('#fce7f3','#ec4899','#831843') if pct<=30 else (('#fef9c3','#eab308','#713f12') if pct<=50 else (('#dcfce7','#4ade80','#14532d') if pct<=75 else ('#bbf7d0','#15803d','#14532d'))))
                leadership_matrix.append({'exam_name': me['exam_name'], 'form_level': me['form_level'], 'entered': mc, 'expected': exp, 'pct': pct, 'bg': col[0], 'fill': col[1], 'txt': col[2]})
        base_names = ['MONTHLY TEST 1', 'MONTHLY TEST 2', 'MONTHLY TEST 3', 'MONTHLY TEST 4', 'MONTHLY TEST 5', 'MID TERM TEST', 'TERMINAL EXAMINATION', 'ANNUAL EXAMINATION']
        for e in all_exams:
            en = str(e['exam_name']).strip().upper()
            if en and en not in base_names: base_names.append(en)
        if active_tab == 'tab3' and sub_step == 'B' and ((not is_academic) and (is_leadership or is_class_teacher_any or not can_edit_marks)):
            sub_step = 'A'
        vault_docs = conn.execute("SELECT * FROM academic_vault WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall()
        conn.close()
        return render_template('exams.html', exam_bars=exam_bars, leadership_matrix=leadership_matrix, reg_exam_names=base_names, ex_avail_years=ex_avail_years, ex_avail_terms=ex_avail_terms, ex_avail_forms=ex_avail_forms, school=school, active_tab=active_tab, sub_step=sub_step,
                               sel_year=sel_year, sel_form=sel_form, sel_term=sel_term,
                               sel_exam_id=sel_exam_id, sel_sub_id=sel_sub_id, sel_stream=sel_stream,
                               all_exams=all_exams, matching_exams=matching_exams, active_exam=active_exam,
                               all_subjects=all_subjects, exam_subjects=exam_subjects, streams_list=streams_list,
                               candidates_rows=candidates_rows, subject_progress=subject_progress,
                               vault_docs=vault_docs, is_leadership=is_leadership, can_see_tab1=can_see_tab1, can_see_tab2=can_see_tab2, can_view_progress=can_view_progress, is_class_teacher_any=is_class_teacher_any, is_academic=is_academic, is_admin_or_head=is_admin_or_head,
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
    
            conn.execute("CREATE TABLE IF NOT EXISTS results_visibility_locks (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, lock_year TEXT DEFAULT 'ALL', lock_term TEXT DEFAULT 'ALL', lock_form TEXT DEFAULT 'ALL', lock_group TEXT DEFAULT 'ALL', locked_by TEXT DEFAULT '', locked_at TEXT DEFAULT '')")
            conn.commit()
            if request.method == 'POST' and request.form.get('action') in ('lock_results_rule', 'unlock_results_rule'):
                if not is_head:
                    conn.close()
                    return redirect(url_for('reports', rtab=rtab, r_year=r_year, r_term=r_term, r_form=r_form, msg='⛔ Mkuu wa Shule pekee ndiye mwenye mamlaka ya kufunga au kufungua matokeo!'))
                if request.form.get('action') == 'lock_results_rule':
                    ly = request.form.get('lock_year', 'ALL').strip() or 'ALL'
                    lt_v = request.form.get('lock_term', 'ALL').strip() or 'ALL'
                    lf = request.form.get('lock_form', 'ALL').strip() or 'ALL'
                    lg = request.form.get('lock_group', 'ALL').strip() or 'ALL'
                    conn.execute("DELETE FROM results_visibility_locks WHERE school_id=? AND lock_year=? AND lock_term=? AND lock_form=? AND lock_group=?", (sid, ly, lt_v, lf, lg))
                    conn.execute("INSERT INTO results_visibility_locks(school_id,lock_year,lock_term,lock_form,lock_group,locked_by,locked_at) VALUES(?,?,?,?,?,?,?)", (sid, ly, lt_v, lf, lg, session.get('full_name','MKUU WA SHULE'), datetime.now().strftime('%d/%m/%Y %H:%M')))
                    conn.commit(); conn.close()
                    return redirect(url_for('reports', rtab=rtab, r_year=r_year, r_term=r_term, r_form=r_form, msg=f'🔒 Matokeo yamefungwa na Mkuu wa Shule ({ly} | {lt_v} | {lf} | {lg})!'))
                else:
                    lid = request.form.get('lock_id', '0')
                    if lid == 'ALL': conn.execute("DELETE FROM results_visibility_locks WHERE school_id=?", (sid,))
                    else: conn.execute("DELETE FROM results_visibility_locks WHERE school_id=? AND id=?", (sid, lid))
                    conn.commit(); conn.close()
                    return redirect(url_for('reports', rtab=rtab, r_year=r_year, r_term=r_term, r_form=r_form, msg='🔓 Matokeo yameruhusiwa kuangaliwa na wote!'))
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
            if rtab == 'home': rtab = 'monthly'
            if r_form == 'Form Four' and not request.args.get('r_form'): r_form = ''
            valid_ex_all = conn.execute("SELECT se.* FROM school_exams se WHERE se.school_id=? AND EXISTS (SELECT 1 FROM exam_marks m WHERE m.school_id=se.school_id AND m.exam_id=se.id AND m.score>=0) ORDER BY se.exam_year DESC, se.id ASC", (sid,)).fetchall()
            avail_years = sorted(list({str(e['exam_year']) for e in valid_ex_all}), reverse=True)
            if r_year not in avail_years: r_year = avail_years[0] if avail_years else ''
            ex_yr = [e for e in valid_ex_all if str(e['exam_year']) == r_year]
            avail_terms = [t for t in ('Term I', 'Term II') if any(str(e['term']) == t for e in ex_yr)]
            if r_term not in avail_terms: r_term = avail_terms[0] if avail_terms else ''
            ex_tm = [e for e in ex_yr if str(e['term']) == r_term]
            avail_forms = [f for f in ('Form One', 'Form Two', 'Form Three', 'Form Four') if any(str(e['form_level']) == f for e in ex_tm)]
            if r_form not in avail_forms: r_form = avail_forms[0] if avail_forms else ''
            all_subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY id", (sid,)).fetchall()
            streams_list = [r['stream'] for r in conn.execute("SELECT DISTINCT stream FROM students WHERE school_id=? AND stream IS NOT NULL ORDER BY stream", (sid,)).fetchall()]
            ready_to_show = bool(r_year and r_term and r_form); overall_incomplete_msg = ''
            matching_exams, active_exam, results_rows = [], None, []
            remarks_map = {g: {'ct': '', 'ht': ''} for g in ['A', 'B', 'C', 'D', 'F']}; char_map = {}
            div_summary = {k: {'M': 0, 'F': 0, 'T': 0} for k in ('I', 'II', 'III', 'IV', '0', 'INC')}
            centre_stats = {'reg': {'M': 0, 'F': 0, 'T': 0}, 'sat': {'M': 0, 'F': 0, 'T': 0}, 'abs': {'M': 0, 'F': 0, 'T': 0}, 'passed': 0, 'failed': 0, 'pass_pct': 0, 'i_iii_pct': 0, 'gpa': '0.0000'}
            sub_analysis, best_10, poor_10 = [], [], []; closing_date, opening_date = '', ''
            active_locks = conn.execute("SELECT * FROM results_visibility_locks WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall()
            if not is_head and ready_to_show:
                for lk in active_locks:
                    if lk['lock_year'] in ('ALL', r_year) and lk['lock_term'] in ('ALL', r_term) and lk['lock_form'] in ('ALL', r_form) and lk['lock_group'] in ('ALL', rtab):
                        ready_to_show = False
                        overall_incomplete_msg = 'MATOKEO HAYA YAMEFUNGWA NA MKUU WA SHULE - HAYARUHUSIWI KUANGALIWA KWA SASA.'
                        break
            if ready_to_show:
                all_term_ex = [e for e in ex_tm if str(e['form_level']) == r_form]
                test_exs = [e for e in all_term_ex if 'TEST' in str(e['exam_name']).upper() and 'MID' not in str(e['exam_name']).upper()]
                mid_exs = [e for e in all_term_ex if 'MID' in str(e['exam_name']).upper()]
                term_exs = [e for e in all_term_ex if any(k in str(e['exam_name']).upper() for k in ('TERMINAL', 'ANNUAL'))]
                other_exs = [e for e in all_term_ex if e not in test_exs and e not in mid_exs and e not in term_exs]
                if rtab == 'monthly': matching_exams = test_exs
                elif rtab == 'midterm': matching_exams = mid_exs
                elif rtab == 'term_exam': matching_exams = term_exs
                elif rtab == 'other': matching_exams = other_exs
                elif rtab == 'overall':
                    matching_exams = [{'id': 'OVERALL_'+r_term.replace(' ','_'), 'exam_name': f'OVERALL {r_term.upper()} ({r_year})'}]
                    t_ids = [e['id'] for e in test_exs]; m_ids = [e['id'] for e in mid_exs]; e_ids = [e['id'] for e in term_exs]; has_ov = False
                    if len(t_ids) >= 2 and m_ids and e_ids:
                        q1 = "SELECT student_id FROM exam_marks WHERE school_id=? AND exam_id IN (%s) AND score>=0 GROUP BY student_id HAVING COUNT(DISTINCT exam_id)>=2" % ",".join(["?"]*len(t_ids))
                        q2 = "SELECT DISTINCT student_id FROM exam_marks WHERE school_id=? AND exam_id IN (%s) AND score>=0" % ",".join(["?"]*len(m_ids))
                        q3 = "SELECT DISTINCT student_id FROM exam_marks WHERE school_id=? AND exam_id IN (%s) AND score>=0" % ",".join(["?"]*len(e_ids))
                        t_st = {r[0] for r in conn.execute(q1, [sid]+t_ids).fetchall()}; m_st = {r[0] for r in conn.execute(q2, [sid]+m_ids).fetchall()}; e_st = {r[0] for r in conn.execute(q3, [sid]+e_ids).fetchall()}
                        has_ov = bool(t_st.intersection(m_st, e_st))
                    if not has_ov: ready_to_show = False; overall_incomplete_msg = 'ASSESSMENT HAIJAKAMILIKA'
                if matching_exams and rtab != 'overall':
                    if not sel_exam_id: sel_exam_id = str(matching_exams[0]['id'])
                    active_exam = next((me for me in matching_exams if str(me['id']) == str(sel_exam_id)), matching_exams[0]); sel_exam_id = str(active_exam['id'])
                elif rtab != 'overall': ready_to_show = False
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
                if target_ex_ids:
                    _ph = ','.join(['?']*len(target_ex_ids))
                    q_st = f'''SELECT DISTINCT st.id, st.reg_no, st.full_name, st.gender, st.stream, ec.candidate_no, ec.sn FROM students st LEFT JOIN exam_candidates ec ON ec.student_id=st.id AND ec.exam_id=? WHERE st.school_id=? AND (st.id IN (SELECT DISTINCT student_id FROM exam_marks WHERE school_id=? AND exam_id IN ({_ph})) OR st.id IN (SELECT DISTINCT student_id FROM exam_candidates WHERE exam_id IN ({_ph})))'''
                    p_st = [ref_ex_id, sid, sid] + target_ex_ids + target_ex_ids
                else:
                    q_st = '''SELECT st.id, st.reg_no, st.full_name, st.gender, st.stream, ec.candidate_no, ec.sn FROM students st LEFT JOIN exam_candidates ec ON ec.student_id=st.id AND ec.exam_id=? WHERE st.school_id=? AND st.form_level=? AND st.status IN ('ACTIVE','TRANSFERRED_IN')'''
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
            return render_template('assessment_results.html', is_head=is_head, active_locks=active_locks, overall_incomplete_msg=overall_incomplete_msg, school=school, sms_cfg=sms_cfg,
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
        raw_eid = str(request.args.get('exam_id', '') or '').strip()
        sel_exam_id = int(raw_eid) if raw_eid.isdigit() else 0
        if session.get('role', '') != 'HEAD':
            for lk in conn.execute("SELECT * FROM results_visibility_locks WHERE school_id=?", (sid,)).fetchall():
                if lk['lock_year'] in ('ALL', str(r_year)) and lk['lock_term'] in ('ALL', r_term) and lk['lock_form'] in ('ALL', r_form) and lk['lock_group'] in ('ALL', rtab):
                    conn.close()
                    return '<div style="padding:30px;text-align:center;font-family:sans-serif;color:#991b1b;font-weight:bold;">🔒 MATOKEO HAYA YAMEFUNGWA NA MKUU WA SHULE - HAYARUHUSIWI KUANGALIWA KWA SASA.</div>', 403
    
        all_term_ex = conn.execute('''SELECT * FROM school_exams
                                      WHERE school_id=? AND CAST(exam_year AS TEXT)=? AND term=? AND form_level=?
                                      ORDER BY id ASC''', (sid, str(r_year), r_term, r_form)).fetchall()
       
        test_exs = [e for e in all_term_ex if 'TEST' in str(e['exam_name']).upper() and 'MID' not in str(e['exam_name']).upper()]
        mid_exs = [e for e in all_term_ex if 'MID' in str(e['exam_name']).upper()]
        term_exs = [e for e in all_term_ex if any(k in str(e['exam_name']).upper() for k in ('TERMINAL', 'ANNUAL'))]
    
        other_exs = [e for e in all_term_ex if e not in test_exs and e not in mid_exs and e not in term_exs]
        grp_fallback = test_exs if rtab=='monthly' else (mid_exs if rtab=='midterm' else (term_exs if rtab=='term_exam' else (other_exs if rtab=='other' else all_term_ex)))
        active_ex = conn.execute("SELECT * FROM school_exams WHERE id=?", (sel_exam_id,)).fetchone() if sel_exam_id else (grp_fallback[-1] if grp_fallback else (all_term_ex[-1] if all_term_ex else None))
        ex_ref = active_ex['id'] if active_ex else 0
    
        all_subjects = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY id", (sid,)).fetchall()
        class_stus = conn.execute(f"SELECT * FROM students WHERE school_id=? AND id IN (SELECT DISTINCT student_id FROM exam_marks WHERE school_id=? AND exam_id IN ({','.join(['?']*len(ex_ids_1q))})) ORDER BY full_name ASC", [sid, sid]+ex_ids_1q).fetchall() if ex_ids_1q else conn.execute("SELECT * FROM students WHERE school_id=? AND form_level=? AND status IN ('ACTIVE','TRANSFERRED_IN') ORDER BY full_name ASC", (sid, r_form)).fetchall()
    
        ex_ids_1q = list({e['id'] for e in all_term_ex} | ({ex_ref} if ex_ref else set()))
        marks_1q = {}
        if ex_ids_1q:
            ph = ','.join(['?']*len(ex_ids_1q))
            for mr in conn.execute(f"SELECT exam_id, student_id, subject_id, score, grade FROM exam_marks WHERE school_id=? AND exam_id IN ({ph})", [sid]+ex_ids_1q).fetchall():
                marks_1q[(mr['exam_id'], mr['student_id'], mr['subject_id'])] = mr
        cand_1q = {r['student_id']: r['candidate_no'] for r in conn.execute("SELECT student_id, candidate_no FROM exam_candidates WHERE exam_id=?", (ex_ref,)).fetchall()}
        rem_1q = {r['grade_letter']: r for r in conn.execute("SELECT grade_letter, class_teacher_remark, head_teacher_remark FROM grade_remarks WHERE school_id=? AND exam_id=? AND form_level=?", (sid, ex_ref, r_form)).fetchall()}
        char_1q = {r['student_id']: dict(r) for r in conn.execute("SELECT * FROM character_assessments WHERE school_id=? AND exam_id=?", (sid, ex_ref)).fetchall()}
        all_stu_scores = {}
        for cs in class_stus:
            cs_id = cs['id']
            all_stu_scores[cs_id] = {'subs': {}, 'valid': [], 'pts': []}
            for s in all_subjects:
                s_id = s['id']
                if rtab == 'overall':
                    t_vals = [float(mt['score']) for te in test_exs for mt in [([m for m in [marks_1q.get((te['id'], cs_id, s_id))] if m and m['score'] is not None and m['score']>=0] or [None])[0]] if mt and mt['score'] is not None]
                    avr_t = (sum(t_vals) / len(t_vals)) if t_vals else None
                    mm = marks_1q.get((mid_exs[-1]['id'], cs_id, s_id)) if mid_exs else None
                    mid_v = float(mm['score']) if (mm and mm['score'] is not None) else None
                    mtr = marks_1q.get((term_exs[-1]['id'], cs_id, s_id)) if term_exs else None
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
                    mk = marks_1q.get((ex_ref, cs_id, s_id))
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
            cand_no = cand_1q.get(st_id) or stu['reg_no']
    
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
    
            rm = rem_1q.get(avg_grd)
            ct_remark = rm['class_teacher_remark'] if (rm and rm['class_teacher_remark']) else "Endelea kufanya bidii katika masomo yako."
            ht_remark = rm['head_teacher_remark'] if (rm and rm['head_teacher_remark']) else "Matokeo yamehakikiwa. Ongeza juhudi muhula ujao."
    
            ca_dict = char_1q.get(st_id) or {f"c{k}": 'B' for k in range(901, 912)}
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
