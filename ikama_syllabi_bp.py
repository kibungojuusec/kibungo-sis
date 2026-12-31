def register_routes(app):
    from app import get_db, get_user_scope, ensure_rbac_tables, ensure_multischool_tables, ensure_school_extra_cols, ensure_teacher_columns, ensure_student_columns, calculate_gps_distance, MASTER_SUBJECTS, render_template, request, redirect, url_for, session, send_file, jsonify, os, io, math, json, datetime, timedelta
    import re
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
        all_t_ik = conn.execute("SELECT id, COALESCE(full_name,'MWALIMU') AS fn, COALESCE(studied_subjects,'') AS ss FROM teachers WHERE school_id=? AND UPPER(TRIM(COALESCE(status,'ACTIVE')))='ACTIVE'", (sid,)).fetchall()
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
            from official_syllabus_engine import get_official_ppw_map
            _opm = get_official_ppw_map()
            t_old = {'041':6,'022':5,'021':3,'031':4,'032':4,'033':4,'013':3,'012':3,'011':2,'037':2}
            wk_pds = 0; p_parts = []
            for sr in stream_rows:
                fl_s = sr['form_level']
                reg_c = conn.execute("SELECT COUNT(DISTINCT ss.student_id) FROM student_subjects ss JOIN students st ON ss.student_id=st.id WHERE st.school_id=? AND st.form_level=? AND UPPER(TRIM(COALESCE(st.status,'ACTIVE')))='ACTIVE' AND ss.subject_id=?", (sid, fl_s, sb['id'])).fetchone()[0] or 0
                if reg_c <= 0: continue
                st_n = math.ceil(reg_c / float(max_stu))
                al_r = conn.execute("SELECT periods_per_week FROM timetable_allocations WHERE school_id=? AND subject_id=? AND form_level=?", (sid, sb['id'], fl_s)).fetchone()
                p_f = int(al_r[0]) if (al_r and al_r[0]) else (_opm.get((sb_cd_raw, fl_s)) or (t_old.get(sb_cd_raw, 4) if fl_s == 'Form Four' else 3))
                wk_pds += st_n * p_f
                p_parts.append(f"{fl_s.replace('Form ','F')}({st_n}×{p_f}={st_n*p_f})")
            if g_key not in grouped_subs:
                grouped_subs[g_key] = {'code': g_code, 'name': g_name, 'codes': {sb_cd_raw}, 'wk_pds': wk_pds, 'parts': p_parts, 'unreg': False}
            else:
                grouped_subs[g_key]['wk_pds'] += wk_pds; grouped_subs[g_key]['parts'].extend(p_parts)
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
        t_assigned = {}
        for ar in conn.execute("SELECT ts.teacher_id, UPPER(COALESCE(s.name,'')) AS sn FROM teacher_subjects ts JOIN subjects s ON ts.subject_id=s.id WHERE ts.school_id=?", (sid,)).fetchall():
            t_assigned.setdefault(ar['teacher_id'], set()).add(norm_sub_tok(ar['sn']))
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
            t_parsed.append((tr['id'], norm_toks))
        ikama_rows = []
        uniq_avail_tids = set()
        sum_req, sum_short, sum_surp = 0, 0, 0
        for g_key, g_info in grouped_subs.items():
            m_tids = []
            for tid, norm_toks in t_parsed:
                hit = (g_key in norm_toks or any(c in norm_toks for c in g_info['codes'] if c)) if g_key in ('MATHEMATICS','ENGLISH') else any(g_key == tk or (tk in g_info['codes'] and tk) or difflib.SequenceMatcher(None, g_key, tk).ratio() >= 0.85 for tk in norm_toks)
                if hit and tid not in m_tids: m_tids.append(tid); uniq_avail_tids.add(tid)
            avail = len(m_tids)
            req_t = 0 if (g_info.get('unreg') or g_info['wk_pds'] <= 0) else math.ceil(g_info['wk_pds'] / float(std_pds))
            shortage = max(0, req_t - avail)
            raw_surp = max(0, avail - req_t)
            t_names = {tr['id']: tr['fn'] for tr in all_t_ik}
            busy_list = [(t_names.get(tid,'Mwalimu'), sorted(ak for ak in t_assigned.get(tid, set()) if ak != g_key)) for tid in m_tids if any(ak != g_key for ak in t_assigned.get(tid, set()))]
            surplus = max(0, raw_surp - len(busy_list)) if raw_surp > 0 else 0
            p_desc = ', '.join(g_info.get('parts',[])) if not g_info.get('unreg') else 'Halijasajiliwa shuleni'
            b_txt = '; '.join('Mwl. '+nm+' amepangiwa '+', '.join(ots) for nm, ots in busy_list)
            z_desc = (' | Ziada ni 0: '+b_txt) if (raw_surp > 0 and surplus == 0 and b_txt) else ((' | Ziada imepungua: '+b_txt) if (raw_surp > surplus and b_txt) else '')
            ikama_rows.append({'code': g_info['code'], 'name': g_info['name'], 'wk_pds': g_info['wk_pds'], 'avail': avail, 'req': req_t, 'shortage': shortage, 'surplus': surplus, 'note': p_desc + z_desc})
            sum_req += req_t; sum_short += shortage; sum_surp += surplus
        sum_avail = len(uniq_avail_tids)
        total_note = f"Waliopo ({sum_avail}) + Pungufu ({sum_short}) = {sum_avail+sum_short} ≠ Mahitaji ({sum_req}) kwa sababu mwalimu anayefundisha masomo 2 amehesabiwa mara 1 tu kwenye Waliopo." if (sum_avail + sum_short != sum_req) else "Waliopo + Pungufu vinalingana na Mahitaji."
        conn.close()
        return render_template('ikama.html', school=school, max_stu=max_stu, std_pds=std_pds, stream_rows=stream_rows, tot_req_streams=tot_req_streams, tot_cur_streams=tot_cur_streams, tot_students_all=tot_students_all, ikama_rows=ikama_rows, sum_avail=sum_avail, sum_req=sum_req, sum_short=sum_short, sum_surp=sum_surp, total_note=total_note)
    
    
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
                    from official_syllabus_engine import parse_tie_syllabus_pdf, extract_book_meta
                    s_cd, s_nm, pm = extract_book_meta(f_up.stream, s_cd, s_nm)
                    pdf_rows = parse_tie_syllabus_pdf(f_up.stream, default_form=f_lv)
                    for fl_r, mc, sc, la, mth, crt, res, pds in pdf_rows:
                        w_p = pm.get(fl_r, ppw)
                        conn.execute("INSERT INTO custom_syllabi_bank (level_type, sub_code, sub_name, form_level, periods_per_week, ppw_f12, ppw_f34, ref_book, main_comp, spec_comp, learn_act, methods, criteria, resources, periods) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (lvl_t, s_cd, s_nm, fl_r, w_p, w_p, w_p, ref_b, mc, sc, la, mth, crt, res, pds))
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
        import os
        from official_syllabus_engine import SYLLABI_BANK, OFFICIAL_NM, sync_official_json_to_db, export_db_to_official_json
        if request.method == 'POST': export_db_to_official_json(conn)
        elif os.environ.get('DATABASE_URL') or not conn.execute('SELECT 1 FROM custom_syllabi_bank LIMIT 1').fetchone(): sync_official_json_to_db(conn)
        ov_map = {(r['level_type'], r['sub_code'], r['form_level']): dict(r) for r in conn.execute("SELECT * FROM syllabi_period_overrides").fetchall()}
        bank_items = []
        sub_names_map = OFFICIAL_NM
        for (lv, cd, fl), info in sorted(SYLLABI_BANK.items()):
            ov = ov_map.get((lv, cd, fl), {}); d_p = info.get('periods_per_week', 4)
            bank_items.append({'source':'TIE 2023 (Built-in)', 'level':lv, 'code':cd, 'name':ov.get('sub_name') or sub_names_map.get(cd, cd), 'form_level':fl, 'ppw':ov.get('ppw_f12') or d_p, 'ppw_f12':ov.get('ppw_f12') or d_p, 'ppw_f34':ov.get('ppw_f34') or d_p, 'rows_cnt':len(info.get('rows',[])), 'ref_book':info.get('ref_book',''), 'rows':info.get('rows',[])})
        cust_groups = conn.execute("SELECT level_type, sub_code, MAX(sub_name) AS sub_name, form_level, MAX(periods_per_week) AS ppw, MAX(ref_book) AS ref_b, COUNT(*) AS cnt FROM custom_syllabi_bank GROUP BY level_type, sub_code, form_level ORDER BY level_type, sub_code, form_level").fetchall()
        is_render = bool(os.environ.get('DATABASE_URL'))
        cust_keys = {(cg['level_type'], cg['sub_code'], cg['form_level']) for cg in cust_groups}
        bank_items = [b for b in bank_items if (b['level'], b['code'], b['form_level']) not in cust_keys]
        for cg in cust_groups:
            c_rows = conn.execute("SELECT main_comp, spec_comp, learn_act, methods, criteria, resources, periods FROM custom_syllabi_bank WHERE level_type=? AND sub_code=? AND form_level=? ORDER BY id ASC", (cg['level_type'], cg['sub_code'], cg['form_level'])).fetchall()
            bank_items.append({'source':('TIE 2023 (Built-in)' if is_render else 'Uploaded (Official TIE)'), 'level':cg['level_type'], 'code':cg['sub_code'], 'name':cg['sub_name'], 'form_level':cg['form_level'], 'ppw':cg['ppw'], 'ppw_f12':cg['ppw'], 'ppw_f34':cg['ppw'], 'rows_cnt':cg['cnt'], 'ref_book':cg['ref_b'], 'rows':[tuple(r) for r in c_rows]})
        my_sch = conn.execute('SELECT * FROM schools WHERE id=?', (session.get('school_id') or 1,)).fetchone()
        conn.close()
        return render_template('syllabi_bank.html', school=my_sch, bank_items=bank_items, msg=msg)
    
