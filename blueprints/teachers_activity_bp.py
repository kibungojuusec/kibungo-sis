import json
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
        "ALTER TABLE teacher_schemes ADD COLUMN uploaded_file TEXT DEFAULT ''", "ALTER TABLE teacher_schemes ADD COLUMN pending_replace_file TEXT DEFAULT ''", "ALTER TABLE teacher_schemes ADD COLUMN last_update_note TEXT DEFAULT ''", "ALTER TABLE teacher_lesson_plans ADD COLUMN last_update_note TEXT DEFAULT ''", "ALTER TABLE class_journals ADD COLUMN last_update_note TEXT DEFAULT ''", "ALTER TABLE subject_logbooks ADD COLUMN last_update_note TEXT DEFAULT ''",
        "ALTER TABLE teacher_lesson_plans ADD COLUMN is_customized INTEGER DEFAULT 0",
        "ALTER TABLE class_journals ADD COLUMN is_customized INTEGER DEFAULT 1",
        "ALTER TABLE subject_logbooks ADD COLUMN is_customized INTEGER DEFAULT 0"

    ):
        try:
            conn.execute(alt_ta)
        except Exception:
            pass        
    conn.commit()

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


_TA_DDL_READY = False
def register_routes(app):
    from app import get_db, get_user_scope, ensure_rbac_tables, ensure_multischool_tables, ensure_school_extra_cols, ensure_teacher_columns, ensure_student_columns, calculate_gps_distance, MASTER_SUBJECTS, render_template, request, redirect, url_for, session, send_file, jsonify, os, io, math, json, datetime, timedelta
    import re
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
            from tin_studio_engine import ensure_tin_tables; ensure_tin_tables(conn)
            from exam_studio_engine import ensure_exam_studio_table; ensure_exam_studio_table(conn)
            conn.execute("CREATE TABLE IF NOT EXISTS academic_vault (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, category TEXT, title TEXT, form_level TEXT, subject_name TEXT, exam_year TEXT, file_path TEXT, uploaded_by TEXT, uploaded_at TEXT)")
            import threading; threading.Thread(target=lambda: (lambda c: (__import__("tie_scheme_engine").seed_tie_scheme_bank(c), c.close()))(get_db()), daemon=True).start()
            _TA_DDL_READY = True
            import threading; threading.Thread(target=lambda: (lambda c: (__import__("tie_scheme_engine").seed_tie_scheme_bank(c), c.close()))(get_db()), daemon=True).start()
       
        is_admin = any(r in ('ADMIN', 'SUPER_ADMIN', 'SUPERADMIN') for r in u_roles)
        is_head = any(r in ('HEAD', 'MKUU') for r in u_roles)
        is_head_or_admin = is_head
        is_academic = ('ACADEMIC' in u_roles)
        is_edu_officer = any(r in ('AEK', 'DSEO', 'DPEO', 'DEO', 'WEO', 'QA', 'AFISA') for r in u_roles)
        is_leadership = is_head or is_academic or is_edu_officer or any(r in ('SECOND','DEPUTY','MAKAMU','DISCIPLINE','NIDHAMU','HOD','ADMIN','PRINCIPAL') for r in u_roles)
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
                    dup_sc = conn.execute("SELECT id, status, is_customized, uploaded_file FROM teacher_schemes WHERE school_id=? AND teacher_id=? AND subject_id=? AND form_level=? AND academic_year=? AND term=?",
                                          (sid, uid, sub_id, fl, yr, tm)).fetchone()
                    if dup_sc and (int(dup_sc['is_customized'] or 0)==1 or (dup_sc['uploaded_file'] or '').strip()):
                        active_tab, slide_no, sel_scheme_id = 'tab1', 2, dup_sc['id']
                        msg = '🛡️ ULINZI WA MABORESHO: Scheme yako iliyoboreshwa/kupakiwa imefunguliwa bila kufutwa!'
                    elif dup_sc and confirm_dup_sc != '1':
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
            elif act == 'ai_generate_exam_draft':
                sub_id = int(request.form.get('subject_id') or 0)
                srow = conn.execute("SELECT code, name FROM subjects WHERE id=?", (sub_id,)).fetchone()
                scode = srow['code'] if srow else ''
                sname = srow['name'] if srow else request.form.get('subject_name','SOMO')
                flvl = request.form.get('form_level','Form One')
                etitle = request.form.get('exam_title','MID-TERM EXAMINATION').strip().upper()
                ayr = request.form.get('academic_year',str(datetime.now().year)).strip()
                trm = request.form.get('term_name','TERM I').strip()
                dur = request.form.get('duration_text','2:30 Hours').strip()
                inst = request.form.get('instructions_text','Jibu maswali yote kulingana na maelekezo ya kila sehemu.').strip()
                efmt = request.form.get('exam_format','Mchanganyiko (MCQ, Matching, Short Answers & Essay)').strip()
                nq = int(request.form.get('num_questions') or 10)
                tpcs = request.form.get('topics_text','').strip()
                prmt = request.form.get('teacher_prompt','').strip()
                qs, bdg = generate_exam_draft(scode, sname, flvl, etitle, dur, efmt, nq, tpcs, prmt)
                if not qs:
                    conn.close()
                    return redirect(url_for('teachers_activity', tab='tab6', stage='setup', msg='RED_ERR|⚠️ Mtandao umesuasua kidogo wakati AI ikiandaa maswali. Tafadhali bofya Tengeneza Mtihani Sasa tena!'))
                tot_m = sum(int(x['marks']) for x in qs)
                cur_ex = conn.execute("INSERT INTO teacher_ai_exams (school_id, teacher_id, teacher_name, exam_title, academic_year, term_name, form_level, subject_code, subject_name, duration_text, instructions_text, exam_format, topics_text, teacher_prompt, questions_json, total_marks, marking_scheme_text, source_badge, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (sid, uid, u_name, etitle, ayr, trm, flvl, scode, sname, dur, inst, efmt, tpcs, prmt, json.dumps(qs, ensure_ascii=False), tot_m, '', bdg, 'DRAFT', datetime.now().strftime('%d/%m/%Y %H:%M')))
                conn.commit(); eid = cur_ex.lastrowid; conn.close()
                return redirect(url_for('teachers_activity', tab='tab6', exam_id=eid, stage='prompt_check'))
            elif act == 'save_final_ai_exam':
                eid = int(request.form.get('exam_id') or 0)
                erow = conn.execute("SELECT * FROM teacher_ai_exams WHERE id=? AND school_id=?", (eid, sid)).fetchone()
                if erow:
                    old_qs = json.loads(erow['questions_json'] or '[]')
                    new_qs = []
                    for i, oq in enumerate(old_qs):
                        qt = request.form.get(f"q_text_{i+1}", oq.get('q_text','')).strip()
                        qm = max(1, int(request.form.get(f"q_marks_{i+1}") or oq.get('marks') or 1))
                        qsec = request.form.get(f"q_sec_{i+1}", oq.get('section','')).strip()
                        new_qs.append({'q_no': i+1, 'section': qsec, 'q_text': qt, 'marks': qm})
                    tot_m = sum(x['marks'] for x in new_qs)
                    ms_txt = generate_marking_scheme_for_exam(erow['subject_name'], erow['form_level'], erow['exam_title'], new_qs)
                    conn.execute("UPDATE teacher_ai_exams SET questions_json=?, total_marks=?, marking_scheme_text=?, status='SAVED' WHERE id=?", (json.dumps(new_qs, ensure_ascii=False), tot_m, ms_txt, eid))
                    conn.commit()
                conn.close()
                return redirect(url_for('teachers_activity', tab='tab6', exam_id=eid, stage='view', msg='✅ Mtihani na Marking Scheme vimehifadhiwa kikamilifu!'))
            elif act == 'delete_ai_exam':
                conn.execute("DELETE FROM teacher_ai_exams WHERE id=? AND school_id=?", (request.form.get('exam_id'), sid)); conn.commit(); conn.close()
                return redirect(url_for('teachers_activity', tab='tab6', msg='🗑️ Mtihani umeondolewa.'))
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
            elif act == 'upload_teacher_scheme':
                import os, werkzeug.utils
                sub_id=int(request.form.get('subject_id') or 0); fl=request.form.get('form_level','Form Two'); yr=int(request.form.get('academic_year') or 2026); tm=request.form.get('term','Term I & II'); fobj=request.files.get('scheme_file'); pend_fn=request.form.get('pending_fn',''); c_dup=request.form.get('dup_choice','')
                if ((fobj and fobj.filename) or pend_fn) and (is_admin or (sub_id,fl) in allowed_pairs):
                    os.makedirs('static/uploads/schemes',exist_ok=True)
                    fn=pend_fn if pend_fn else f'{sid}_{uid}_{sub_id}_{werkzeug.utils.secure_filename(fobj.filename)}'
                    fpath=os.path.join('static/uploads/schemes',fn)
                    if not pend_fn: fobj.save(fpath)
                    sub_r=conn.execute('SELECT id,code,name FROM subjects WHERE id=? AND school_id=?',(sub_id,sid)).fetchone()
                    from official_syllabus_engine import check_scheme_pdf_valid
                    v_st=check_scheme_pdf_valid(open(fpath,'rb'), fn, sub_r['code'] if sub_r else '', sub_r['name'] if sub_r else '', fl)
                    ex=conn.execute('SELECT id FROM teacher_schemes WHERE school_id=? AND teacher_id=? AND subject_id=? AND form_level=?',(sid,uid,sub_id,fl)).fetchone()
                    if v_st=='NOT_SCHEME':
                        try: os.remove(fpath)
                        except Exception: pass
                        active_tab,slide_no='tab1',1; msg='RED_ERR|⚠️ ZUIO: Document uliyopakia SIYO Scheme of Work! Tafadhali pakia faili halisi la Scheme of Work / Azimio la Kazi.'
                    elif v_st=='WRONG_SUB_OR_FORM':
                        try: os.remove(fpath)
                        except Exception: pass
                        active_tab,slide_no='tab1',1; msg=f'RED_ERR|⚠️ ZUIO: Scheme unayopakia si ya Kidato ulichochagua ({fl}) au si ya Somo ulilochagua ({sub_r["name"] if sub_r else ""})! Hakikisha umechagua somo na kidato sahihi.'
                    elif c_dup=='cancel':
                        try: os.remove(fpath)
                        except Exception: pass
                        active_tab,slide_no='tab1',1; msg='ℹ️ Upakiaji wa Scheme umesitishwa - hakuna kilichobadilishwa.'
                    elif ex and not c_dup:
                        active_tab,slide_no='tab1',1; msg=f'DUP_UP_SC|{sub_id}|{fl}|{yr}|{tm}|{fn}|{sub_r["name"] if sub_r else ""}'
                    elif ex and c_dup=='req_replace':
                        _ts=datetime.now().strftime('%d/%m/%Y %H:%M')
                        conn.execute('UPDATE teacher_schemes SET pending_replace_file=?,unlock_requested=1,last_update_note=? WHERE id=?',(fn,f'Ombi la kubadili Scheme limetumwa na {u_name} ({_ts})',ex['id']))
                        conn.commit(); active_tab,slide_no='launcher',1; msg=f'🔔 Ombi la kubadili Scheme of Work iliyopo ya {sub_r["name"]} ({fl}) limetumwa kwa Mkuu wa Shule! Itabadilika akishaidhinisha.'
                    else:
                        _ts=datetime.now().strftime('%d/%m/%Y %H:%M')
                        if sub_r:
                            c2=conn.execute("INSERT INTO teacher_schemes(school_id,teacher_id,teacher_name,subject_id,subject_code,subject_name,form_level,academic_year,term,status,is_saved,is_customized,uploaded_file,last_update_note,created_at) VALUES(?,?,?,?,?,?,?,?,?,'DRAFT',1,1,?,?,DATE('now'))",(sid,uid,u_name,sub_r['id'],sub_r['code'],sub_r['name'],fl,yr,tm,fn,f'Nakala mpya ilipakiwa na {u_name} ({_ts})')); sel_scheme_id=c2.lastrowid
                        from official_syllabus_engine import parse_teacher_scheme_pdf
                        from tie_full_syllabus import get_full_tie_topics
                        p_rows = parse_teacher_scheme_pdf(open(os.path.join('static/uploads/schemes',fn),'rb')) if fn.lower().endswith('.pdf') else []
                        is_scan = False
                        if not p_rows and sub_r:
                            is_scan = True
                            tie_r = get_full_tie_topics(sub_r['code'], sub_r['name'], fl, term_filter='ALL')
                            p_rows = [(r.get('main_competence',''),r.get('specific_competence',''),r.get('teaching_activities',''),r.get('learning_activities',''),r.get('specific_activities',''),r.get('month_name',''),r.get('week_no',''),int(r.get('periods_cnt') or 0),r.get('methods',''),r.get('resources',''),r.get('assessment_tools',''),r.get('references_txt','')) for r in tie_r]
                        if p_rows and sel_scheme_id:
                            conn.execute('DELETE FROM teacher_scheme_rows WHERE scheme_id=?',(sel_scheme_id,))
                            for idx_r,(mc,sc,ta,la,sa,mo,wk,pds,mth,res,ass,ref) in enumerate(p_rows,1):
                                conn.execute("INSERT INTO teacher_scheme_rows (scheme_id,row_order,main_competence,specific_competence,teaching_activities,learning_activities,specific_activities,month_name,week_no,periods_cnt,methods,resources,assessment_tools,references_txt,remarks) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(sel_scheme_id,idx_r,mc,sc,ta,la,sa,mo,wk,pds,mth,res,ass,ref,''))
                        conn.commit(); active_tab,slide_no='tab1',2; tot_p=sum(r[7] for r in p_rows); msg=f"🎉 Hongera! Faili lako la CamScanner/Scan PDF la {sub_r['name']} ({fl}) limepokelewa! Mfumo umehifadhi nakala yako halisi NA kujaza mada {len(p_rows)} ({tot_p} vipindi) kiotomatiki (Remarks imeachwa tupu). Hakiki kisha ubofye Hifadhi!" if is_scan else f"🎉 Hongera! Scheme of Work yako ya {sub_r['name']} ({fl}) yenye mada {len(p_rows)} na vipindi {tot_p} imepokelewa kikamilifu (Remarks imeachwa tupu)!"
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
                        conn.execute("UPDATE teacher_schemes SET is_saved=1, is_customized=1, last_update_note=? WHERE id=?", (f"Imefanyiwa maboresho na {u_name} ({datetime.now().strftime('%d/%m/%Y %H:%M')})", sc_id))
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
                     conn.execute("UPDATE teacher_schemes SET status='SUBMITTED_ACADEMIC', is_certified=1, rollback_reason='', last_update_note=? WHERE id=? AND school_id=?", (f"Ombi la kufungua/kurekebisha limetumwa kwa Mkuu na Mwl. {u_name} ({datetime.now().strftime('%d/%m/%Y %H:%M')})", sc_id, sid))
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
                    conn.execute("UPDATE teacher_schemes SET status='SUBMITTED_HEAD', academic_name=?, academic_date=?, rollback_reason='', last_update_note=? WHERE id=? AND school_id=?",
                                 (ac_name, today_s, f"Imekaguliwa na kutumwa kwa Mkuu na Mtaaluma {ac_name} ({datetime.now().strftime('%d/%m/%Y %H:%M')})", sc_id, sid))
                    conn.commit()
                    sel_scheme_id, slide_no = sc_id, 3
                    msg = "✅ Scheme of Work imekaguliwa na kutumwa kwa Mkuu wa Shule kwa uthibitisho!"
    
            elif act == 'rollback_scheme':
                if is_leadership:
                    sc_id = int(request.form.get('scheme_id') or 0)
                    rsn = request.form.get('rollback_reason', '').strip() or 'Tafadhali fanya marekebisho yaliyoelekezwa.'
                    conn.execute("UPDATE teacher_schemes SET status='RETURNED', rollback_reason=?, last_update_note=? WHERE id=? AND school_id=?", (rsn, f"Imerudishwa (Roll Back) na {u_name} ({datetime.now().strftime('%d/%m/%Y %H:%M')})", sc_id, sid))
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
                            status='APPROVED', head_name=?, head_sign=?, head_date=?, unlock_requested=0, rollback_reason='', last_update_note=? WHERE id=? AND school_id=?""", (hd_name, hd_sign, today_s, f"Imeidhinishwa (APPROVED) na Mkuu {hd_name} ({datetime.now().strftime('%d/%m/%Y %H:%M')})", sc_id, sid))
                    conn.commit()
                    sel_scheme_id, slide_no = sc_id, 3
                    msg = "🏆 Scheme of Work imeidhinishwa (APPROVED) na Mkuu wa Shule! Safu 12 zimefungwa (isipokuwa Remarks) na Lesson Plan/Log Book zimefunguliwa!"
    
            elif act == 'request_scheme_unlock':
                sc_id = int(request.form.get('scheme_id') or 0)
                conn.execute("UPDATE teacher_schemes SET unlock_requested=1, last_update_note=? WHERE id=? AND school_id=?", (f"Ombi la kufungua/kurekebisha limetumwa kwa Mkuu na Mwl. {u_name} ({datetime.now().strftime('%d/%m/%Y %H:%M')})", sc_id, sid))
                conn.commit()
                sel_scheme_id = sc_id
                msg = "🔔 Ombi la kufunguliwa Scheme of Work limetumwa kwa Mkuu wa Shule!"
    
            elif act == 'unlock_scheme_edit':
                if is_head_or_admin:
                    import os
                    sc_id = int(request.form.get('scheme_id') or 0)
                    sc_u = conn.execute('SELECT * FROM teacher_schemes WHERE id=? AND school_id=?',(sc_id,sid)).fetchone()
                    _ts = datetime.now().strftime('%d/%m/%Y %H:%M')
                    p_fn = (sc_u['pending_replace_file'] or '') if (sc_u and 'pending_replace_file' in sc_u.keys()) else ''
                    if p_fn and os.path.exists(os.path.join('static/uploads/schemes',p_fn)):
                        from official_syllabus_engine import parse_teacher_scheme_pdf
                        from tie_full_syllabus import get_full_tie_topics
                        p_rows = parse_teacher_scheme_pdf(open(os.path.join('static/uploads/schemes',p_fn),'rb')) if p_fn.lower().endswith('.pdf') else []
                        if not p_rows: p_rows = [(r.get('main_competence',''),r.get('specific_competence',''),r.get('teaching_activities',''),r.get('learning_activities',''),r.get('specific_activities',''),r.get('month_name',''),r.get('week_no',''),int(r.get('periods_cnt') or 0),r.get('methods',''),r.get('resources',''),r.get('assessment_tools',''),r.get('references_txt','')) for r in get_full_tie_topics(sc_u['subject_code'], sc_u['subject_name'], sc_u['form_level'], term_filter='ALL')]
                        if p_rows:
                            conn.execute('DELETE FROM teacher_scheme_rows WHERE scheme_id=?',(sc_id,))
                            for idx_r,(mc,sc,ta,la,sa,mo,wk,pds,mth,res,ass,ref) in enumerate(p_rows,1): conn.execute("INSERT INTO teacher_scheme_rows (scheme_id,row_order,main_competence,specific_competence,teaching_activities,learning_activities,specific_activities,month_name,week_no,periods_cnt,methods,resources,assessment_tools,references_txt,remarks) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(sc_id,idx_r,mc,sc,ta,la,sa,mo,wk,pds,mth,res,ass,ref,''))
                        conn.execute("UPDATE teacher_schemes SET uploaded_file=?,pending_replace_file='',status='DRAFT',unlock_requested=0,is_customized=1,last_update_note=? WHERE id=? AND school_id=?",(p_fn,f'Ubadilishaji wa Scheme umeidhinishwa na Mkuu {u_name} ({_ts})',sc_id,sid))
                        msg = "✅ Mkuu wa Shule ameidhinisha kubadilishwa kwa Scheme of Work (Remarks imeachwa tupu)!"
                    else:
                        conn.execute("UPDATE teacher_schemes SET status='DRAFT', unlock_requested=0, last_update_note=? WHERE id=? AND school_id=?", (f'Imefunguliwa kwa maboresho na Mkuu {u_name} ({_ts})', sc_id, sid))
                        msg = "🔓 Scheme of Work imefunguliwa na Mkuu wa Shule. Mwalimu sasa anaweza kufanya maboresho."
                    conn.commit(); sel_scheme_id, slide_no = sc_id, 2
    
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
    
            elif act == 'generate_tin':
                from tin_studio_engine import generate_tin_content
                sb_id = int(request.form.get('subject_id') or 0)
                fl = request.form.get('form_level', 'Form One').strip()
                tp = request.form.get('topic_title', '').strip()
                sb = conn.execute("SELECT code, name FROM subjects WHERE id=?", (sb_id,)).fetchone()
                if sb and tp:
                    q_rows = conn.execute("SELECT criteria_text FROM tin_quality_standards WHERE school_id=? AND (subject_code=? OR subject_code='') ORDER BY id DESC LIMIT 5", (sid, sb['code'])).fetchall()
                    extra_r = '; '.join([r['criteria_text'] for r in q_rows if r['criteria_text']])
                    res = generate_tin_content(sb['code'], sb['name'], fl, tp, extra_rules=extra_r)
                    cur_t = conn.execute("INSERT INTO teacher_tins (school_id, teacher_id, teacher_name, subject_id, subject_code, subject_name, form_level, topic_title, notes_tie_75, notes_necta_25, questions_block, answers_block, source_badge, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (sid, uid, u_name, sb_id, sb['code'], sb['name'], fl, tp, res.get('notes_tie_75',''), res.get('notes_necta_25',''), res.get('questions_block',''), res.get('answers_block',''), res.get('source_badge',''), datetime.now().strftime('%d/%m/%Y %H:%M')))
                    conn.commit()
                    return redirect(url_for('teachers_activity', tab='tab5', tin_id=cur_t.lastrowid, msg='✅ TIN imeundwa kikamilifu (75% TIE + 25% NECTA & Majibu)!'))
            elif act == 'upgrade_tin':
                from tin_studio_engine import upgrade_tin_section
                tid = int(request.form.get('tin_id') or 0)
                md = request.form.get('up_mode', 'deepen_notes').strip()
                tn = conn.execute("SELECT * FROM teacher_tins WHERE id=? AND school_id=?", (tid, sid)).fetchone()
                if tn:
                    upd = upgrade_tin_section(dict(tn), md)
                    for col, val in upd.items():
                        conn.execute(f"UPDATE teacher_tins SET {col}=? WHERE id=? AND school_id=?", (val, tid, sid))
                    conn.commit()
                return redirect(url_for('teachers_activity', tab='tab5', tin_id=tid, msg='🚀 TIN imeboreshwa kwa kina zaidi!'))
            elif act == 'save_tin_quality':
                tid = int(request.form.get('tin_id') or 0)
                sc_c = request.form.get('subject_code', '').strip()
                rt = int(request.form.get('rating') or 5)
                cr = request.form.get('criteria_text', '').strip()
                conn.execute("INSERT INTO tin_quality_standards (school_id, subject_code, rating, criteria_text, updated_at) VALUES (?,?,?,?,?)", (sid, sc_c, rt, cr, datetime.now().strftime('%d/%m/%Y %H:%M')))
                conn.commit()
                return redirect(url_for('teachers_activity', tab='tab5', tin_id=tid, msg='⭐ Vigezo vya ubora vimehifadhiwa - TIN zinazofuata zitavizingatia!'))
            elif act == 'save_tin_edits':
                tid = int(request.form.get('tin_id') or 0)
                conn.execute("UPDATE teacher_tins SET topic_title=?, notes_tie_75=?, notes_necta_25=?, questions_block=?, answers_block=? WHERE id=? AND school_id=? AND (teacher_id=? OR UPPER(TRIM(teacher_name))=UPPER(TRIM(?)))", (request.form.get('topic_title',''), request.form.get('notes_tie_75',''), request.form.get('notes_necta_25',''), request.form.get('questions_block',''), request.form.get('answers_block',''), tid, sid, uid, u_name))
                conn.commit()
                return redirect(url_for('teachers_activity', tab='tab5', tin_id=tid, msg='💾 Marekebisho ya TIN yamehifadhiwa!'))
            elif act == 'delete_tin':
                tid = int(request.form.get('tin_id') or 0)
                conn.execute("DELETE FROM teacher_tins WHERE id=? AND school_id=? AND (teacher_id=? OR UPPER(TRIM(teacher_name))=UPPER(TRIM(?)))", (tid, sid, uid, u_name))
                conn.commit()
                return redirect(url_for('teachers_activity', tab='tab5', tin_id=cur_t.lastrowid, msg='🗑️ TIN imeondolewa.'))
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
            leader_allowed_st.extend(['SUBMITTED_ACADEMIC', 'SUBMITTED_HEAD', 'APPROVED'])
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
    
        sel_tin_id = int(request.args.get('tin_id') or 0)
        tins_list = conn.execute("SELECT * FROM teacher_tins WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall() if view_as_leader else conn.execute("SELECT * FROM teacher_tins WHERE school_id=? AND (teacher_id=? OR UPPER(TRIM(teacher_name))=UPPER(TRIM(?))) ORDER BY id DESC", (sid, uid, u_name)).fetchall()
        active_tin = next((t for t in tins_list if t['id']==sel_tin_id), None)
        reg_b_cnt = conn.execute("SELECT COUNT(*) FROM students WHERE school_id=? AND form_level=? AND stream=? AND UPPER(COALESCE(gender,'')) IN ('M','MALE','ME','BOY','BOYS') AND COALESCE(status,'ACTIVE')='ACTIVE'", (sid, sel_form, sel_stream)).fetchone()[0]
        reg_g_cnt = conn.execute("SELECT COUNT(*) FROM students WHERE school_id=? AND form_level=? AND stream=? AND UPPER(COALESCE(gender,'')) IN ('F','FEMALE','KE','GIRL','GIRLS') AND COALESCE(status,'ACTIVE')='ACTIVE'", (sid, sel_form, sel_stream)).fetchone()[0]
        ai_exams_list = conn.execute("SELECT id, school_id, teacher_id, teacher_name, subject_name, form_level, exam_title, academic_year, term_name, subject_code, exam_format, total_marks, source_badge, status, created_at FROM teacher_ai_exams WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall() if active_tab=='tab6' else []
        sel_ai_eid = int(request.args.get('exam_id') or 0)
        active_ai_exam = conn.execute("SELECT * FROM teacher_ai_exams WHERE id=? AND school_id=?", (sel_ai_eid, sid)).fetchone() if sel_ai_eid else None
        active_ai_questions = json.loads(active_ai_exam['questions_json']) if active_ai_exam else []
        exam_stage = request.args.get('stage', 'view' if (active_ai_exam and active_ai_exam['status']=='SAVED') else ('prompt_check' if active_ai_exam else 'list'))
        vault_books = conn.execute("SELECT * FROM academic_vault WHERE school_id=? AND UPPER(COALESCE(category,''))='KITABU' ORDER BY id DESC", (sid,)).fetchall()
        vault_exams = conn.execute("SELECT * FROM academic_vault WHERE school_id=? AND UPPER(COALESCE(category,''))!='KITABU' ORDER BY id DESC", (sid,)).fetchall()
        conn.close()
        return render_template('teachers_activity.html', ai_exams_list=ai_exams_list, active_ai_exam=active_ai_exam, active_ai_questions=active_ai_questions, exam_stage=exam_stage, vault_books=vault_books, vault_exams=vault_exams, school=school, my_class_forms=my_class_forms, active_tab=active_tab, slide_no=slide_no,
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
                               view_as_leader=view_as_leader, tins_list=tins_list, active_tin=active_tin, msg=msg)
       
    #==============================================================================
    # SECTION YA 9: USER PROFILE, SMS GATEWAY, REPORTS, REPORT CARDS, RBAC & BACKUP
    # DEF ZILIZOMO HUMU:
