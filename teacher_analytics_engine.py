def pct_bg(v):
    v = float(v or 0)
    if v < 35: return 'background:#dc2626;color:#fff;font-weight:bold;'
    if v < 50: return 'background:#ea580c;color:#fff;font-weight:bold;'
    if v < 65: return 'background:#eab308;color:#0f172a;font-weight:bold;'
    if v < 80: return 'background:#4ade80;color:#0f172a;font-weight:bold;'
    return 'background:#15803d;color:#fff;font-weight:bold;'

def _same_t(tid, tnm, r):
    rn = (r['teacher_name'] or '').strip().upper(); tn = tnm.strip().upper()
    return bool(rn and rn == tn)

def _wk_sess(conn, sid, tid, cls_f=None):
    rows = conn.execute("SELECT day_name, form_level, stream, subject_id, period_no FROM school_timetable WHERE school_id=? AND teacher_id=? ORDER BY day_name, form_level, stream, subject_id, period_no", (sid, tid)).fetchall()
    sess = 0; pds = 0; prev = None
    for r in rows:
        d, fl, st, sb, pn = r['day_name'], r['form_level'], r['stream'], r['subject_id'], int(r['period_no'] or 0)
        if cls_f and (fl, st) not in cls_f: continue
        pds += 1
        if prev and prev[0]==d and prev[1]==fl and prev[2]==st and prev[3]==sb and pn == prev[4]+1: prev = None
        else: sess += 1; prev = (d, fl, st, sb, pn)
    return sess, pds

def compute_teacher_analytics(conn, sid, schemes_list, lesson_plans, all_journals, all_logbooks, class_filter=None):
    cls_f = set((r['form_level'], r['stream']) for r in class_filter if not isinstance(r, str)) if class_filter else None
    cls_fls = set(r if isinstance(r, str) else r['form_level'] for r in class_filter) if class_filter else None
    smap = {r['id']: r['name'] for r in conn.execute("SELECT id, name FROM subjects WHERE school_id=?", (sid,)).fetchall()}
    out = []
    for t_r in conn.execute("SELECT id, full_name FROM teachers WHERE school_id=? ORDER BY full_name ASC", (sid,)).fetchall():
        tid = t_r['id']; tnm = t_r['full_name']
        tt_c = [r for r in conn.execute("SELECT DISTINCT subject_id, form_level, stream FROM school_timetable WHERE school_id=? AND teacher_id=? AND subject_id IS NOT NULL", (sid, tid)).fetchall() if not cls_f or (r['form_level'], r['stream']) in cls_f]
        asg = [r for r in conn.execute("SELECT DISTINCT subject_id, form_level, stream FROM teacher_subjects WHERE school_id=? AND teacher_id=?", (sid, tid)).fetchall() if not cls_f or (r['form_level'], r['stream']) in cls_f]
        t_scs = [x for x in schemes_list if _same_t(tid, tnm, x) and (not cls_fls or x['form_level'] in cls_fls)]
        wk_sess, wk_pds = _wk_sess(conn, sid, tid, cls_f)
        if not tt_c and not asg and not wk_sess and not t_scs: continue
        sc_prep = len(t_scs); sc_req = max(len(tt_c) if tt_c else len(asg), sc_prep, 1)
        sc_pct = min(100, round((sc_prep / sc_req) * 100, 1))
        sc_ids = [x['id'] for x in t_scs]
        sc_pds = 0; sc_td = 0
        if sc_ids:
            ph = ','.join('?'*len(sc_ids))
            sc_pds = conn.execute(f"SELECT COALESCE(SUM(periods_cnt),0) FROM teacher_scheme_rows WHERE COALESCE(periods_cnt,0)>0 AND scheme_id IN ({ph})", sc_ids).fetchone()[0] or 0
            sc_td = conn.execute(f"SELECT COALESCE(SUM(periods_cnt),0) FROM teacher_scheme_rows WHERE COALESCE(periods_cnt,0)>0 AND TRIM(COALESCE(remarks,''))!='' AND scheme_id IN ({ph})", sc_ids).fetchone()[0] or 0
        st_mult = max(1, len(set(r['stream'] for r in tt_c)) if tt_c else len(set(r['stream'] for r in asg)))
        eff_pds = (sc_pds * st_mult) if sc_pds > 0 else (wk_pds * 36)
        sc_pds_pct = min(100, round((sc_td / max(1, eff_pds)) * 100, 1)) if eff_pds else 0
        tot_sess = round((eff_pds * wk_sess) / wk_pds) if (wk_pds > 0 and wk_sess > 0 and eff_pds > 0) else (wk_sess * 36 if wk_sess > 0 else eff_pds)
        t_lps = [x for x in lesson_plans if _same_t(tid, tnm, x) and (not cls_f or (x['form_level'], x['stream']) in cls_f)]
        lp_prep = len(t_lps); lp_req = max(tot_sess, lp_prep, 1)
        lp_prep_pct = min(100, round((lp_prep / lp_req) * 100, 1)) if tot_sess else (100 if lp_prep else 0)
        lp_td_pds = sum(max(1, round(int(x['duration_mins'] or 40)/40)) for x in t_lps)
        lp_pds_pct = min(100, round((lp_td_pds / max(1, eff_pds)) * 100, 1)) if eff_pds else 0
        lp_td_sess = lp_prep; lp_sess_pct = min(100, round((lp_td_sess / max(1, tot_sess)) * 100, 1)) if tot_sess else 0
        t_cjs = [x for x in all_journals if _same_t(tid, tnm, x) and (not cls_f or (x['form_level'], x['stream']) in cls_f)]
        cj_pds = sum(int(x['periods_span'] or 1) for x in t_cjs); cj_pds_pct = min(100, round((cj_pds / max(1, eff_pds)) * 100, 1)) if eff_pds else 0
        cj_sess = len(t_cjs); cj_sess_pct = min(100, round((cj_sess / max(1, tot_sess)) * 100, 1)) if tot_sess else 0
        t_lbs = [x for x in all_logbooks if _same_t(tid, tnm, x) and (not cls_fls or x['form_level'] in cls_fls)]
        lb_filled = len(t_lbs); lb_pds = lb_filled * 2; lb_pds_pct = min(100, round((lb_pds / max(1, eff_pds)) * 100, 1)) if eff_pds else 0
        out.append({'name':tnm,'sc_req':sc_req,'sc_prep':sc_prep,'sc_pct':sc_pct,'sc_tot_pds':eff_pds,'sc_taught_pds':sc_td,'sc_pds_pct':sc_pds_pct,'lp_req':lp_req,'lp_prep':lp_prep,'lp_prep_pct':lp_prep_pct,'lp_taught_pds':lp_td_pds,'lp_pds_pct':lp_pds_pct,'tot_sess':tot_sess,'lp_taught_sess':lp_td_sess,'lp_sess_pct':lp_sess_pct,'cj_pds':cj_pds,'cj_pds_pct':cj_pds_pct,'cj_sess':cj_sess,'cj_sess_pct':cj_sess_pct,'lb_pds':lb_pds,'lb_pds_pct':lb_pds_pct,'lb_filled':lb_filled,'pct_bg':pct_bg,'subs':sorted(list(set([smap.get(r['subject_id'],'') for r in (tt_c+asg)]+[x['subject_name'] for x in t_scs]))),'forms':sorted(list(set([r['form_level'] for r in (tt_c or asg)]+[x['form_level'] for x in t_scs])))})
    return out
