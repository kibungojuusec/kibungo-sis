from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify
from datetime import datetime, date
from attendance_calendar_engine import ensure_attendance_tables, get_term_cards, carry_forward_status, apply_official_2027_calendar, get_person_att_stats, upgrade_attendance_v2, is_weekend_date, can_edit_att_date, can_sign_month, run_auto_559pm_attendance, get_school_closed_reason, is_emergency_unlocked, set_emergency_unlock, get_all_track_cards, sync_calendar_holidays_to_attendance
attendance_bp = Blueprint('attendance_bp', __name__)
def _db():
    from app import get_db
    return get_db()
def _has_crit(conn, sid, role_str, uid, perm_key):
    rl = str(role_str or '').upper()
    if any(k in rl for k in ('HEAD','ADMIN','SUPER_ADMIN','DSEO')): return True
    if perm_key in ('ATTENDANCE_TEACHERS','ATTENDANCE_STUDENTS','TERM_CALENDAR') and 'SECOND_MASTER' in rl: return True
    if perm_key == 'ATTENDANCE_STUDENTS' and 'CLASS_TEACHER' in rl: return True
    if perm_key == 'TERM_CALENDAR' and 'ACADEMIC' in rl: return True
    rnames = [x.strip() for x in rl.split(',') if x.strip()]
    for rn in rnames:
        row = conn.execute("SELECT is_allowed FROM role_permissions WHERE school_id=? AND role_name=? AND perm_key=?", (sid, rn, perm_key)).fetchone()
        if row and int(row['is_allowed'] or 0) == 1: return True
    return False
@attendance_bp.route('/attendance/person_drawer')
def person_drawer():
    if not session.get('user_id'): return jsonify({'ok':False}), 401
    sid = session.get('school_id')
    ptype = request.args.get('ptype','student')
    pid = int(request.args.get('pid') or 0)
    conn = _db()
    ensure_attendance_tables(conn)
    upgrade_attendance_v2(conn)
    tcards = get_term_cards(conn, sid)
    req_d = sum(v['elapsed_days'] for v in tcards.values())
    st = get_person_att_stats(conn, sid, ptype, pid, req_days=req_d)
    hist = [dict(r) for r in conn.execute("SELECT att_date, status, recorded_by, recorded_at FROM daily_attendance_records WHERE school_id=? AND person_type=? AND person_id=? ORDER BY att_date DESC LIMIT 12", (sid, ptype, pid)).fetchall()]
    conn.close()
    return jsonify(dict(st, ok=True, history=hist))
@attendance_bp.route('/attendance', methods=['GET','POST'])
def attendance_studio():
    if not session.get('user_id'): return redirect(url_for('login'))
    sid = session.get('school_id')
    uid = session.get('user_id')
    uname = session.get('full_name') or session.get('username') or 'User'
    urole = session.get('role') or ''
    conn = _db()
    ensure_attendance_tables(conn)
    school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    tab = request.args.get('tab', 'students')
    att_date = request.values.get('att_date') or date.today().isoformat()
    msg = request.args.get('msg', '')
    if request.method == 'POST':
        act = request.form.get('action', '')
        if act == 'seed_official_2027' and _has_crit(conn, sid, urole, uid, 'TERM_CALENDAR'):
            apply_official_2027_calendar(conn, sid, request.form.get('preset','PRIMARY_OLEVEL'), uname)
            conn.close(); return redirect(url_for('attendance_bp.attendance_studio', tab='calendar', msg='✅ Kalenda rasmi ya Wizara 2027 imepakiwa!'))
        elif act == 'save_calendar' and _has_crit(conn, sid, urole, uid, 'TERM_CALENDAR'):
            trk = request.form.get('track','PRIMARY_OLEVEL')
            for tno in (1, 2):
                op = request.form.get(f't{tno}_open','').strip()
                ms = request.form.get(f't{tno}_mbs','').strip()
                me = request.form.get(f't{tno}_mbe','').strip()
                cl = request.form.get(f't{tno}_close','').strip()
                hl = request.form.get(f't{tno}_hols','').strip()
                conn.execute("DELETE FROM school_term_calendar WHERE school_id=? AND term_no=? AND COALESCE(track,'PRIMARY_OLEVEL')=?", (sid, tno, trk))
                if op and cl:
                    conn.execute("INSERT INTO school_term_calendar (school_id, academic_year, term_no, open_date, mid_break_start, mid_break_end, close_date, holidays_csv, updated_by, updated_at, track) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (sid, op[:4], tno, op, ms, me, cl, hl, uname, datetime.now().strftime('%d/%m/%Y %H:%M'), trk))
            conn.commit(); conn.close(); return redirect(url_for('attendance_bp.attendance_studio', tab='calendar', msg='✅ Kalenda ya muhula imehifadhiwa na siku za mapumziko zimewekwa kwenye mahudhurio!'))
        elif act == 'set_holiday':
            sc_t = request.form.get('scope_type','student')
            fl = request.form.get('form_level','')
            st_m = request.form.get('stream','')
            rsn = request.form.get('reason','').strip() or 'Siku ya Mapumziko'
            now_s = datetime.now().strftime('%d/%m/%Y %H:%M')
            conn.execute("DELETE FROM attendance_holidays WHERE school_id=? AND hol_date=? AND scope_type=? AND COALESCE(form_level,'')=? AND COALESCE(stream,'')=?", (sid, att_date, sc_t, fl, st_m))
            conn.execute("INSERT INTO attendance_holidays (school_id, hol_date, scope_type, form_level, stream, reason, recorded_by, recorded_at) VALUES (?,?,?,?,?,?,?,?)", (sid, att_date, sc_t, fl, st_m, rsn, uname, now_s))
            if sc_t in ('all','teacher'):
                for t in conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(COALESCE(status,'ACTIVE'))='ACTIVE'", (sid,)).fetchall():
                    conn.execute("INSERT OR REPLACE INTO daily_attendance_records (school_id, att_date, person_type, person_id, form_level, stream, status, recorded_by, recorded_role, recorded_at, is_auto) VALUES (?,?,?,?,?,?,?,?,?,?,0)", (sid, att_date, 'teacher', t['id'], '', '', 'Mapumziko', uname, urole, now_s))
            if sc_t in ('all','student'):
                q_s = "SELECT id, form_level, stream FROM students WHERE school_id=?" + ("" if sc_t=='all' else " AND UPPER(TRIM(form_level))=UPPER(TRIM(?)) AND UPPER(TRIM(COALESCE(stream,'')))=UPPER(TRIM(?))")
                prm = (sid,) if sc_t=='all' else (sid, fl, st_m)
                for st_r in conn.execute(q_s, prm).fetchall():
                    conn.execute("INSERT OR REPLACE INTO daily_attendance_records (school_id, att_date, person_type, person_id, form_level, stream, status, recorded_by, recorded_role, recorded_at, is_auto) VALUES (?,?,?,?,?,?,?,?,?,?,0)", (sid, att_date, 'student', st_r['id'], st_r['form_level'] or '', st_r['stream'] or '', 'Mapumziko', uname, urole, now_s))
            conn.commit(); conn.close(); return redirect(url_for('attendance_bp.attendance_studio', tab='holidays', att_date=att_date, msg='🏖️ Siku ya mapumziko na sababu zimehifadhiwa!'))
        elif act == 'sign_monthly_register':
            ym = request.form.get('ym','')
            ptype = request.form.get('person_type','student')
            fl = '' if ptype=='teacher' else request.form.get('form_level','')
            st_m = '' if ptype=='teacher' else request.form.get('stream','')
            ok_role = ('SECOND_MASTER' in str(urole).upper()) if ptype=='teacher' else ('CLASS_TEACHER' in str(urole).upper())
            ex_s = conn.execute("SELECT status FROM monthly_register_signoffs WHERE school_id=? AND year_month=? AND person_type=? AND COALESCE(form_level,'')=? AND COALESCE(stream,'')=?", (sid, ym, ptype, fl, st_m)).fetchone()
            if ok_role and can_sign_month(ym) and (not ex_s or ex_s['status'] != 'APPROVED'):
                now_s = datetime.now().strftime('%d/%m/%Y %H:%M')
                conn.execute("INSERT OR REPLACE INTO monthly_register_signoffs (school_id, year_month, person_type, form_level, stream, signed_by, signed_role, signed_at, status) VALUES (?,?,?,?,?,?,?,?,?)", (sid, ym, ptype, fl, st_m, uname, urole, now_s, 'PENDING_HEAD'))
                conn.commit()
            conn.close(); return redirect(url_for('attendance_bp.attendance_studio', tab='monthly', ym=ym, mtype=ptype, form_level=fl, stream=st_m, msg='✍️ Karatasi ya mwezi imefungwa na kutumwa kwa Mkuu wa Shule kwa idhini!'))
        elif act == 'approve_monthly_register':
            ym = request.form.get('ym','')
            ptype = request.form.get('person_type','student')
            fl = '' if ptype=='teacher' else request.form.get('form_level','')
            st_m = '' if ptype=='teacher' else request.form.get('stream','')
            if 'HEAD' in str(urole).upper():
                now_s = datetime.now().strftime('%d/%m/%Y %H:%M')
                conn.execute("UPDATE monthly_register_signoffs SET status='APPROVED', approved_by=?, approved_at=? WHERE school_id=? AND year_month=? AND person_type=? AND COALESCE(form_level,'')=? AND COALESCE(stream,'')=?", (uname, now_s, sid, ym, ptype, fl, st_m))
                conn.commit()
            conn.close(); return redirect(url_for('attendance_bp.attendance_studio', tab='monthly', ym=ym, mtype=ptype, form_level=fl, stream=st_m, msg='🔒 Mkuu wa Shule ameidhinisha (APPROVED) - Mwezi umefungwa rasmi!'))
        elif act == 'emergency_toggle' and 'SUPER_ADMIN' in str(urole).upper():
            md = request.form.get('mode','lock')
            rsn = request.form.get('reason','').strip() or 'Dharura ya Shule'
            set_emergency_unlock(conn, sid, md == 'open', rsn, uname)
            conn.close(); return redirect(url_for('attendance_bp.attendance_studio', tab=tab, att_date=att_date, msg=('🔓 Mahudhurio yamefunguliwa kwa dharura na Super Admin!' if md=='open' else '🔒 Mahudhurio yamefungwa tena kwa kufuata Kalenda ya Muhula.')))
        elif act == 'save_attendance':
            ptype = request.form.get('person_type','student')
            fl = request.form.get('form_level','')
            st_m = request.form.get('stream','')
            is_app = conn.execute("SELECT 1 FROM monthly_register_signoffs WHERE school_id=? AND year_month=? AND person_type=? AND COALESCE(form_level,'')=? AND COALESCE(stream,'')=? AND status='APPROVED'", (sid, att_date[:7], ptype, '' if ptype=='teacher' else fl, '' if ptype=='teacher' else st_m)).fetchone()
            cl_r = get_school_closed_reason(conn, sid, att_date)
            if is_app or cl_r or not can_edit_att_date(att_date):
                conn.close(); return redirect(url_for('attendance_bp.attendance_studio', tab=(ptype+'s'), att_date=att_date, form_level=fl, stream=st_m, msg='🔒 Tarehe hii imefungwa (Wikendi au baada ya tarehe 5 ya mwezi mpya).'))
            now_s = datetime.now().strftime('%d/%m/%Y %H:%M')
            batch_rows = [(sid, att_date, ptype, int(pid), fl, st_m, request.form.get(f'st_{pid}', 'Yupo'), uname, urole, now_s) for pid in request.form.getlist('person_ids')]
            conn.executemany("INSERT OR REPLACE INTO daily_attendance_records (school_id, att_date, person_type, person_id, form_level, stream, status, recorded_by, recorded_role, recorded_at, is_auto) VALUES (?,?,?,?,?,?,?,?,?,?,0)", batch_rows)
            conn.commit(); conn.close(); return redirect(url_for('attendance_bp.attendance_studio', tab=(ptype+'s'), att_date=att_date, form_level=fl, stream=st_m, msg='✅ Mahudhurio yamehifadhiwa kikamilifu!'))
    can_t = _has_crit(conn, sid, urole, uid, 'ATTENDANCE_TEACHERS')
    can_s = _has_crit(conn, sid, urole, uid, 'ATTENDANCE_STUDENTS')
    can_c = _has_crit(conn, sid, urole, uid, 'TERM_CALENDAR')
    can_a = any(k in str(urole).upper() for k in ('HEAD','ADMIN','SUPER_ADMIN','DSEO'))
    tcards = get_term_cards(conn, sid)
    req_d = sum(v['elapsed_days'] for v in tcards.values())
    u_row = conn.execute("SELECT teacher_id FROM users WHERE id=?", (uid,)).fetchone()
    tid_u = int(u_row['teacher_id'] or 0) if u_row else 0
    ct_rows = conn.execute("SELECT DISTINCT form_level, stream FROM class_teachers WHERE school_id=? AND teacher_id=?", (sid, tid_u)).fetchall()
    all_cls = conn.execute("SELECT DISTINCT form_level, stream FROM students WHERE school_id=? ORDER BY form_level, stream", (sid,)).fetchall()
    avail_cls = all_cls if (can_t or can_a or not ct_rows) else ct_rows
    fl = request.args.get('form_level') or (avail_cls[0]['form_level'] if avail_cls else 'Form One')
    st_m = request.args.get('stream') if 'stream' in request.args else (avail_cls[0]['stream'] if avail_cls else '')
    t_list = conn.execute("SELECT id, full_name, subject, phone, role_title FROM teachers WHERE school_id=? AND UPPER(COALESCE(status,'ACTIVE'))='ACTIVE' ORDER BY full_name", (sid,)).fetchall() if tab in ('teachers','monthly','analytics') else []
    teachers_att = [dict(t, today_st=carry_forward_status(conn, sid, att_date, 'teacher', t['id']), st=get_person_att_stats(conn, sid, 'teacher', t['id'], req_d)) for t in t_list]
    s_list = conn.execute("SELECT id, COALESCE(NULLIF(TRIM(reg_no),''), NULLIF(TRIM(prems_number),''), CAST(id AS TEXT)) AS reg_no, COALESCE(NULLIF(TRIM(full_name),''), NULLIF(TRIM(COALESCE(first_name,'')||' '||COALESCE(middle_name,'')||' '||COALESCE(last_name,'')),''), 'Mwanafunzi #'||CAST(id AS TEXT)) AS full_name, gender, form_level, stream, status FROM students WHERE school_id=? AND (TRIM(COALESCE(full_name,''))!='' OR TRIM(COALESCE(first_name,''))!='') AND UPPER(TRIM(form_level))=UPPER(TRIM(?)) AND UPPER(TRIM(COALESCE(stream,'')))=UPPER(TRIM(?)) ORDER BY full_name", (sid, fl, st_m or '')).fetchall() if tab=='students' else []
    _tm = {r['person_id']: r['status'] for r in conn.execute("SELECT person_id, status FROM daily_attendance_records WHERE school_id=? AND att_date=? AND person_type='student'", (sid, att_date)).fetchall()} if s_list else {}
    _sm = {}
    for r in (conn.execute("SELECT person_id, status, COUNT(*) AS c FROM daily_attendance_records WHERE school_id=? AND person_type='student' GROUP BY person_id, status", (sid,)).fetchall() if s_list else []):
        _sm.setdefault(r['person_id'], {})[r['status']] = int(r['c'] or 0)
    def _mk_st(pid):
        d = _sm.get(pid, {}); pr = d.get('Yupo',0)+d.get('Ruhusa',0)+d.get('Mgonjwa',0); ab = d.get('Mtoro',0); tot = max(req_d, pr+ab); pct = round((pr/tot)*100,1) if tot>0 else 0.0
        return {'present':pr, 'absent':ab, 'required':tot, 'pct':pct}
    students_att = [dict(s, today_st=_tm.get(s['id'], 'Yupo'), st=_mk_st(s['id'])) for s in s_list]
    rec_t = conn.execute("SELECT recorded_by, recorded_role, recorded_at FROM daily_attendance_records WHERE school_id=? AND att_date=? AND person_type='teacher' LIMIT 1", (sid, att_date)).fetchone()
    rec_s = conn.execute("SELECT recorded_by, recorded_role, recorded_at FROM daily_attendance_records WHERE school_id=? AND att_date=? AND person_type='student' AND UPPER(TRIM(form_level))=UPPER(TRIM(?)) AND UPPER(TRIM(COALESCE(stream,'')))=UPPER(TRIM(?)) LIMIT 1", (sid, att_date, fl, st_m or '')).fetchone()
    all_s = conn.execute("SELECT id, COALESCE(NULLIF(TRIM(reg_no),''), NULLIF(TRIM(prems_number),''), CAST(id AS TEXT)) AS reg_no, COALESCE(NULLIF(TRIM(full_name),''), NULLIF(TRIM(COALESCE(first_name,'')||' '||COALESCE(middle_name,'')||' '||COALESCE(last_name,'')),''), 'Mwanafunzi #'||CAST(id AS TEXT)) AS full_name, gender, form_level, stream FROM students WHERE school_id=? ORDER BY form_level, stream, full_name", (sid,)).fetchall() if (can_a and tab=='analytics') else []
    all_s_att = [dict(s, st=get_person_att_stats(conn, sid, 'student', s['id'], req_d)) for s in all_s]
    if tab in ('students','teachers'): run_auto_559pm_attendance(conn, sid, att_date)
    closed_reason = get_school_closed_reason(conn, sid, att_date)
    emg_info = is_emergency_unlocked(conn, sid)
    is_wkd = is_weekend_date(att_date)
    can_ed = (not is_wkd) and can_edit_att_date(att_date)
    ym = request.args.get('ym') or att_date[:7]
    mtype = request.args.get('mtype', 'student')
    import calendar
    yy, mm = int(ym[:4]), int(ym[5:7])
    m_wdays = [(d, ['Jtt','Jnn','Jtn','Alh','Ijm'][date(yy,mm,d).weekday()], f'{ym}-{d:02d}') for d in range(1, calendar.monthrange(yy,mm)[1]+1) if date(yy,mm,d).weekday() < 5 and not get_school_closed_reason(conn, sid, f'{ym}-{d:02d}')]
    m_people = teachers_att if mtype == 'teacher' else students_att
    m_recs = conn.execute("SELECT person_id, att_date, status, recorded_by, recorded_at, COALESCE(is_auto,0) AS is_auto FROM daily_attendance_records WHERE school_id=? AND person_type=? AND att_date LIKE ?", (sid, mtype, ym+'-%')).fetchall()
    rmap, dlog = {}, {}
    for mr in m_recs:
        rmap[(mr['person_id'], mr['att_date'])] = dict(mr)
        if mr['att_date'] not in dlog: dlog[mr['att_date']] = f"{mr['recorded_by']} ({mr['recorded_at']})"
    m_sign = conn.execute("SELECT * FROM monthly_register_signoffs WHERE school_id=? AND year_month=? AND person_type=? AND COALESCE(form_level,'')=? AND COALESCE(stream,'')=?", (sid, ym, mtype, '' if mtype=='teacher' else fl, '' if mtype=='teacher' else (st_m or ''))).fetchone()
    hols_list = conn.execute("SELECT * FROM attendance_holidays WHERE school_id=? ORDER BY hol_date DESC, id DESC", (sid,)).fetchall()
    conn.close()
    return render_template('attendance_studio.html', school=school, tab=tab, att_date=att_date, msg=msg, tcards=tcards, can_t=can_t, can_s=can_s, can_c=can_c, can_a=can_a, avail_cls=avail_cls, fl=fl, st_m=st_m, teachers_att=teachers_att, students_att=students_att, rec_t=rec_t, rec_s=rec_s, all_s_att=all_s_att, closed_reason=closed_reason, emg_info=emg_info, is_wkd=is_wkd, can_ed=can_ed, ym=ym, mtype=mtype, m_wdays=m_wdays, m_people=m_people, rmap=rmap, dlog=dlog, m_sign=m_sign, can_sign=can_sign_month(ym), hols_list=hols_list)
