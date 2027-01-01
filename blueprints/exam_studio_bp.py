import os, json, sqlite3
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, session
from exam_studio_engine import ensure_exam_studio_table, generate_exam_draft, generate_marking_scheme_for_exam
exam_studio_bp = Blueprint('exam_studio_bp', __name__)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, 'kibungo_school.db')
def _exam_studio_access(conn, sid, uid):
    urow = conn.execute("SELECT role FROM users WHERE id=?", (uid,)).fetchone()
    raw_r = str(urow['role'] if urow else session.get('role','')).upper()
    roles = {x.strip() for x in raw_r.replace(';',',').split(',') if x.strip()}
    is_acad = 'ACADEMIC' in roles
    is_tchr = bool(roles & {'SUBJECT_TEACHER','CLASS_TEACHER','TEACHER'})
    all_subs = conn.execute("SELECT * FROM subjects WHERE school_id=? ORDER BY code ASC", (sid,)).fetchall()
    if is_acad: return True, True, all_subs, ['Form One','Form Two','Form Three','Form Four','Form Five','Form Six']
    if is_tchr:
        tid_r = conn.execute("SELECT id FROM teachers WHERE user_id=? AND school_id=?", (uid, sid)).fetchone()
        tid = tid_r['id'] if tid_r else 0
        sids = {r[0] for r in conn.execute("SELECT subject_id FROM teacher_subjects WHERE teacher_id=?", (tid,)).fetchall()}
        fms = [r[0] for r in conn.execute("SELECT DISTINCT form_level FROM teacher_subjects WHERE teacher_id=? AND COALESCE(form_level,'')!=''", (tid,)).fetchall()]
        for r in conn.execute("SELECT DISTINCT subject_id, form_level FROM school_timetable WHERE school_id=? AND teacher_id=?", (sid, tid)).fetchall():
            if r[0]: sids.add(r[0])
            if r[1] and r[1] not in fms: fms.append(r[1])
        my_subs = [s for s in all_subs if s['id'] in sids]
        return True, False, my_subs, (fms or ['Form One','Form Two','Form Three','Form Four'])
    return False, False, [], []
@exam_studio_bp.route('/studio_mtihani', methods=['GET', 'POST'])
def studio_mtihani():
    if 'user_id' not in session: return redirect(url_for('login'))
    sid = session.get('school_id') or 1
    uid = session.get('user_id')
    uname = session.get('full_name') or session.get('username') or 'Mwalimu'
    from app import get_db; conn = get_db()
    ensure_exam_studio_table(conn)
    can_create, is_acad, allowed_subjects, allowed_forms = _exam_studio_access(conn, sid, uid)
    msg = request.args.get('msg', '')
    if request.method == 'POST':
        act = request.form.get('action', '')
        if not can_create and act in ('ai_generate_exam_draft','save_final_ai_exam','delete_ai_exam'):
            conn.close(); return redirect(url_for('exam_studio_bp.studio_mtihani', msg='⛔ Hauruhusiwi kutengeneza mtihani.'))
        if act == 'ai_generate_exam_draft':
            sub_id = int(request.form.get('subject_id') or 0)
            flvl = request.form.get('form_level','Form Two')
            if not is_acad and sub_id not in {s['id'] for s in allowed_subjects}:
                conn.close(); return redirect(url_for('exam_studio_bp.studio_mtihani', stage='setup', msg='⛔ Chagua somo lako ulilopangiwa tu!'))
            srow = conn.execute("SELECT code, name FROM subjects WHERE id=?", (sub_id,)).fetchone()
            scode, sname = (srow['code'], srow['name']) if srow else ('','SOMO')
            etitle = request.form.get('exam_title','MID-TERM EXAMINATION').strip().upper()
            trm = request.form.get('term_name','TERM I - 2027').strip()
            dur = request.form.get('duration_text','2:30 Hours').strip()
            inst = request.form.get('instructions_text','Answer all questions.').strip()
            efmt = request.form.get('exam_format','').strip()
            nq = int(request.form.get('num_questions') or 10)
            tpcs = request.form.get('topics_text','').strip()
            prmt = request.form.get('teacher_prompt','').strip()
            from bg_jobs import start_bg_job
            def _job_fn(prog):
                prog(35, '🤖 AI inachambua mtaala wa TIE na kuandaa maswali...')
                qs, bdg = generate_exam_draft(scode, sname, flvl, etitle, dur, efmt, nq, tpcs, prmt)
                if not qs: return url_for('exam_studio_bp.studio_mtihani', stage='setup', msg='⚠️ Mtandao umesuasua. Jaribu tena!')
                prog(85, '💾 Inahifadhi rasimu ya mtihani...')
                c3 = get_db(); tot_m = sum(int(x['marks']) for x in qs)
                cur = c3.execute("INSERT INTO teacher_ai_exams (school_id, teacher_id, teacher_name, exam_title, academic_year, term_name, form_level, subject_code, subject_name, duration_text, instructions_text, exam_format, topics_text, teacher_prompt, questions_json, total_marks, marking_scheme_text, source_badge, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (sid, uid, uname, etitle, str(datetime.now().year), trm, flvl, scode, sname, dur, inst, efmt, tpcs, prmt, json.dumps(qs, ensure_ascii=False), tot_m, '', bdg, 'DRAFT', datetime.now().strftime('%d/%m/%Y %H:%M')))
                c3.commit(); eid = cur.lastrowid; c3.close()
                return url_for('exam_studio_bp.studio_mtihani', exam_id=eid, stage='prompt_check')
            jid = start_bg_job(_job_fn, '⏳ AI imeanza kuandaa mtihani nyuma ya pazia...')
            conn.close(); return redirect(url_for('exam_studio_bp.studio_mtihani', stage='generating', job_id=jid))
            if not qs:
                conn.close(); return redirect(url_for('exam_studio_bp.studio_mtihani', stage='setup', msg='⚠️ Mtandao umesuasua. Jaribu tena!'))
            tot_m = sum(int(x['marks']) for x in qs)
            cur = conn.execute("INSERT INTO teacher_ai_exams (school_id, teacher_id, teacher_name, exam_title, academic_year, term_name, form_level, subject_code, subject_name, duration_text, instructions_text, exam_format, topics_text, teacher_prompt, questions_json, total_marks, marking_scheme_text, source_badge, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (sid, uid, uname, etitle, str(datetime.now().year), trm, flvl, scode, sname, dur, inst, efmt, tpcs, prmt, json.dumps(qs, ensure_ascii=False), tot_m, '', bdg, 'DRAFT', datetime.now().strftime('%d/%m/%Y %H:%M')))
            conn.commit(); eid = cur.lastrowid; conn.close()
            return redirect(url_for('exam_studio_bp.studio_mtihani', exam_id=eid, stage='prompt_check'))
        elif act == 'save_final_ai_exam':
            eid = int(request.form.get('exam_id') or 0)
            go_prev = request.form.get('next_step','') == 'preview'
            erow = conn.execute("SELECT * FROM teacher_ai_exams WHERE id=? AND school_id=?", (eid, sid)).fetchone()
            if erow:
                old_qs = json.loads(erow['questions_json'] or '[]')
                new_qs = [{ 'q_no': i+1, 'section': request.form.get(f"q_sec_{i+1}", oq.get('section','')).strip(), 'q_text': request.form.get(f"q_text_{i+1}", oq.get('q_text','')).strip(), 'marks': max(1, int(request.form.get(f"q_marks_{i+1}") or oq.get('marks') or 1)) } for i, oq in enumerate(old_qs)]
                tot_m = sum(x['marks'] for x in new_qs)
                if go_prev:
                    conn.execute("UPDATE teacher_ai_exams SET questions_json=?, total_marks=? WHERE id=?", (json.dumps(new_qs, ensure_ascii=False), tot_m, eid)); conn.commit(); conn.close()
                    return redirect(url_for('exam_studio_bp.studio_mtihani', exam_id=eid, stage='preview'))
                ms_txt = generate_marking_scheme_for_exam(erow['subject_name'], erow['form_level'], erow['exam_title'], new_qs)
                conn.execute("UPDATE teacher_ai_exams SET questions_json=?, total_marks=?, marking_scheme_text=?, status='SAVED' WHERE id=?", (json.dumps(new_qs, ensure_ascii=False), tot_m, ms_txt, eid)); conn.commit()
            conn.close()
            return redirect(url_for('exam_studio_bp.studio_mtihani', exam_id=eid, stage='view', msg='✅ Mtihani na Marking Scheme vimehifadhiwa kikamilifu!'))
        elif act == 'delete_ai_exam':
            conn.execute("DELETE FROM teacher_ai_exams WHERE id=? AND school_id=?", (request.form.get('exam_id'), sid)); conn.commit(); conn.close()
            return redirect(url_for('exam_studio_bp.studio_mtihani', msg='🗑️ Mtihani umefutwa kikamilifu.'))
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    ai_exams_list = conn.execute("SELECT * FROM teacher_ai_exams WHERE school_id=? ORDER BY id DESC", (sid,)).fetchall() if is_acad or not can_create else conn.execute("SELECT * FROM teacher_ai_exams WHERE school_id=? AND teacher_id=? ORDER BY id DESC", (sid, uid)).fetchall()
    sel_eid = int(request.args.get('exam_id') or 0)
    active_ai_exam = conn.execute("SELECT * FROM teacher_ai_exams WHERE id=? AND school_id=?", (sel_eid, sid)).fetchone() if sel_eid else None
    active_ai_questions = json.loads(active_ai_exam['questions_json']) if active_ai_exam else []
    exam_stage = request.args.get('stage', 'view' if (active_ai_exam and active_ai_exam['status']=='SAVED') else ('prompt_check' if active_ai_exam else 'list'))
    conn.close()
    job_id = request.args.get('job_id','')
    return render_template('studio_mtihani.html', job_id=job_id, school=school, can_create=can_create, is_acad=is_acad, allowed_subjects=allowed_subjects, allowed_forms=allowed_forms, ai_exams_list=ai_exams_list, active_ai_exam=active_ai_exam, active_ai_questions=active_ai_questions, exam_stage=exam_stage, msg=msg)

@exam_studio_bp.route('/studio_mtihani_job/<jid>')
def studio_mtihani_job(jid):
    from flask import jsonify
    from bg_jobs import get_job_status
    return jsonify(get_job_status(jid))
