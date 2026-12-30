from datetime import datetime, date, timedelta
def ensure_attendance_tables(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS school_term_calendar (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, academic_year TEXT, term_no INTEGER, open_date TEXT, mid_break_start TEXT, mid_break_end TEXT, close_date TEXT, holidays_csv TEXT, updated_by TEXT, updated_at TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS daily_attendance_records (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, att_date TEXT, person_type TEXT, person_id INTEGER, form_level TEXT, stream TEXT, status TEXT, recorded_by TEXT, recorded_role TEXT, recorded_at TEXT, UNIQUE(school_id, att_date, person_type, person_id))""")
    conn.commit()
def _parse_dt(s):
    try: return datetime.strptime(str(s).strip()[:10], '%Y-%m-%d').date()
    except Exception: return None
def count_working_days(open_s, close_s, mb_start='', mb_end='', holidays_csv='', up_to_today=False):
    d1, d2 = _parse_dt(open_s), _parse_dt(close_s)
    if not d1 or not d2 or d2 < d1: return 0
    end_d = min(d2, date.today()) if up_to_today else d2
    if end_d < d1: return 0
    ms, me = _parse_dt(mb_start), _parse_dt(mb_end)
    hols = set([x.strip() for x in str(holidays_csv or '').split(',') if x.strip()])
    cnt, cur = 0, d1
    while cur <= end_d:
        if cur.weekday() < 5 and cur.isoformat() not in hols:
            if not (ms and me and ms < cur < me): cnt += 1
        cur += timedelta(days=1)
    return cnt
def get_term_cards(conn, sid):
    rows = conn.execute("SELECT * FROM school_term_calendar WHERE school_id=? ORDER BY term_no ASC", (sid,)).fetchall()
    if not rows:
        sc = conn.execute("SELECT level FROM schools WHERE id=?", (sid,)).fetchone()
        lv = str(sc['level'] if sc else '').upper()
        apply_official_2027_calendar(conn, sid, 'PRIMARY_OLEVEL', 'Wizara 2027/2028')
        rows = conn.execute("SELECT * FROM school_term_calendar WHERE school_id=? ORDER BY term_no ASC", (sid,)).fetchall()
    out = {}
    for r in rows:
        tot = count_working_days(r['open_date'], r['close_date'], r['mid_break_start'], r['mid_break_end'], r['holidays_csv'], False)
        elap = count_working_days(r['open_date'], r['close_date'], r['mid_break_start'], r['mid_break_end'], r['holidays_csv'], True)
        d1, d2 = _parse_dt(r['open_date']), _parse_dt(r['close_date'])
        td_now = date.today()
        if d1 and d2 and d1 <= td_now <= d2:
            st_lbl, c_bg, c_bd, c_fg = 'ACTIVE', '#dcfce7', '#15803d', '#14532d'
        elif d2 and td_now > d2:
            st_lbl, c_bg, c_bd, c_fg = 'CLOSED', '#fee2e2', '#dc2626', '#7f1d1d'
        else:
            st_lbl, c_bg, c_bd, c_fg = 'NON-ACTIVE', '#dbeafe', '#1d4ed8', '#1e3a8a'
        out[int(r['term_no'])] = dict(r, total_days=tot, elapsed_days=elap, state_lbl=st_lbl, card_bg=c_bg, card_bd=c_bd, card_fg=c_fg, open_sw=_sw_date(r['open_date']), close_sw=_sw_date(r['close_date']))
    return out
def carry_forward_status(conn, sid, att_date, person_type, person_id):
    cur = conn.execute("SELECT status FROM daily_attendance_records WHERE school_id=? AND att_date=? AND person_type=? AND person_id=?", (sid, att_date, person_type, person_id)).fetchone()
    if cur: return cur['status']
    prev = conn.execute("SELECT status FROM daily_attendance_records WHERE school_id=? AND att_date<? AND person_type=? AND person_id=? ORDER BY att_date DESC LIMIT 1", (sid, att_date, person_type, person_id)).fetchone()
    return prev['status'] if prev else 'Yupo'
def apply_official_2027_calendar(conn, sid, preset='PRIMARY_OLEVEL', by_user=''):
    conn.execute("DELETE FROM school_term_calendar WHERE school_id=?", (sid,))
    if preset == 'ALEVEL':
        rows = [(1, '2027/2028', '2027-07-12', '2027-09-10', '2027-09-20', '2027-12-03'), (2, '2027/2028', '2028-01-10', '2028-04-07', '2028-04-18', '2028-06-06')]
    else:
        rows = [(1, '2027', '2027-01-11', '2027-03-25', '2027-04-05', '2027-06-08'), (2, '2027', '2027-07-12', '2027-09-10', '2027-09-20', '2027-12-03')]
    for tno, yr, op, ms, me, cl in rows:
        conn.execute("INSERT INTO school_term_calendar (school_id, academic_year, term_no, open_date, mid_break_start, mid_break_end, close_date, holidays_csv, updated_by, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)", (sid, yr, tno, op, ms, me, cl, '', by_user, '2027 Official'))
    conn.commit()
def att_badge_style(pct):
    if pct < 25: return ('#dc2626', '#ffffff', 'Chini ya Robo (<25%)')
    if pct < 50: return ('#ec4899', '#ffffff', 'Chini ya Nusu (25-49%)')
    if abs(pct - 50.0) <= 0.5: return ('#facc15', '#0f172a', 'Nusu Kamili (50%)')
    if pct < 75: return ('#4ade80', '#0f172a', 'Zaidi ya Nusu (51-74%)')
    return ('#15803d', '#ffffff', 'Zaidi ya Robo Tatu (>=75%)')
def get_person_att_stats(conn, sid, person_type, person_id, req_days=0):
    rows = conn.execute("SELECT status FROM daily_attendance_records WHERE school_id=? AND person_type=? AND person_id=?", (sid, person_type, person_id)).fetchall()
    cnt = {'Yupo':0, 'Mtoro':0, 'Ruhusa':0, 'Mgonjwa':0, 'Amehama':0}
    for r in rows:
        st = r['status'] if r['status'] in cnt else 'Yupo'
        cnt[st] += 1
    tot_rec = sum(cnt.values())
    req = max(int(req_days or 0), tot_rec)
    pct = round((cnt['Yupo'] * 100.0 / req), 1) if req != 0 else 100.0
    bg, fg, lbl = att_badge_style(pct)
    return dict(cnt, attended=cnt['Yupo'], required=req, pct=pct, bg=bg, fg=fg, band=lbl)
def upgrade_attendance_v2(conn):
    try: conn.execute("ALTER TABLE daily_attendance_records ADD COLUMN is_auto INTEGER DEFAULT 0")
    except Exception: pass
    conn.execute("""CREATE TABLE IF NOT EXISTS attendance_holidays (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, hol_date TEXT, scope_type TEXT, form_level TEXT, stream TEXT, reason TEXT, recorded_by TEXT, recorded_at TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS monthly_register_signoffs (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, year_month TEXT, person_type TEXT, form_level TEXT, stream TEXT, signed_by TEXT, signed_role TEXT, signed_at TEXT, UNIQUE(school_id, year_month, person_type, form_level, stream))""")
    conn.commit()
def is_weekend_date(att_date):
    d = _parse_dt(att_date)
    return bool(d and d.weekday() >= 5)
def can_edit_att_date(att_date):
    d = _parse_dt(att_date)
    if not d: return False
    td = date.today()
    if d > td: return False
    if d.year == td.year and d.month == td.month: return True
    prev_y = td.year if td.month > 1 else td.year - 1
    prev_m = td.month - 1 if td.month > 1 else 12
    return (d.year == prev_y and d.month == prev_m and td.day <= 5)
def can_sign_month(ym):
    try: y, m = int(ym[:4]), int(ym[5:7])
    except Exception: return False
    td = date.today()
    nxt_y = y if m < 12 else y + 1
    nxt_m = m + 1 if m < 12 else 1
    import calendar
    last_d = date(y, m, calendar.monthrange(y, m)[1])
    if td == last_d: return True
    return (td.year == nxt_y and td.month == nxt_m and td.day <= 5)
def run_auto_559pm_attendance(conn, sid, att_date=None):
    upgrade_attendance_v2(conn)
    eat_now = datetime.utcnow() + timedelta(hours=3)
    td = eat_now.date()
    d = _parse_dt(att_date) if att_date else td
    if not d or d.weekday() >= 5 or d > td: return
    if d == td and (eat_now.hour, eat_now.minute) < (17, 59): return
    ds = d.isoformat()
    if get_school_closed_reason(conn, sid, ds): return
    hol_t = conn.execute("SELECT 1 FROM attendance_holidays WHERE school_id=? AND hol_date=? AND scope_type IN ('all','teacher')", (sid, ds)).fetchone()
    if not hol_t:
        for t in conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(COALESCE(status,'ACTIVE'))='ACTIVE'", (sid,)).fetchall():
            ex = conn.execute("SELECT 1 FROM daily_attendance_records WHERE school_id=? AND att_date=? AND person_type='teacher' AND person_id=?", (sid, ds, t['id'])).fetchone()
            if not ex:
                st = carry_forward_status(conn, sid, ds, 'teacher', t['id'])
                conn.execute("INSERT OR IGNORE INTO daily_attendance_records (school_id, att_date, person_type, person_id, form_level, stream, status, recorded_by, recorded_role, recorded_at, is_auto) VALUES (?,?,?,?,?,?,?,?,?,?,1)", (sid, ds, 'teacher', t['id'], '', '', st, 'Mfumo Otomatiki (5:59 PM)', 'AUTO_559PM', '17:59 EAT'))
    for s in conn.execute("SELECT id, form_level, stream FROM students WHERE school_id=?", (sid,)).fetchall():
        fl, sm = s['form_level'] or '', s['stream'] or ''
        hol_s = conn.execute("SELECT 1 FROM attendance_holidays WHERE school_id=? AND hol_date=? AND (scope_type='all' OR (scope_type='student' AND form_level=? AND COALESCE(stream,'') IN ('',?)))", (sid, ds, fl, sm)).fetchone()
        if hol_s: continue
        ex = conn.execute("SELECT 1 FROM daily_attendance_records WHERE school_id=? AND att_date=? AND person_type='student' AND person_id=?", (sid, ds, s['id'])).fetchone()
        if not ex:
            st = carry_forward_status(conn, sid, ds, 'student', s['id'])
            conn.execute("INSERT OR IGNORE INTO daily_attendance_records (school_id, att_date, person_type, person_id, form_level, stream, status, recorded_by, recorded_role, recorded_at, is_auto) VALUES (?,?,?,?,?,?,?,?,?,?,1)", (sid, ds, 'student', s['id'], fl, sm, st, 'Mfumo Otomatiki (5:59 PM)', 'AUTO_559PM', '17:59 EAT'))
    conn.commit()

def is_emergency_unlocked(conn, sid):
    conn.execute("CREATE TABLE IF NOT EXISTS attendance_emergency_locks (school_id INTEGER PRIMARY KEY, is_open INTEGER DEFAULT 0, reason TEXT, updated_by TEXT, updated_at TEXT)")
    r = conn.execute("SELECT is_open, reason, updated_by, updated_at FROM attendance_emergency_locks WHERE school_id=?", (sid,)).fetchone()
    return dict(r) if (r and int(r['is_open'] or 0) == 1) else None
def set_emergency_unlock(conn, sid, is_open, reason='', by_user=''):
    conn.execute("CREATE TABLE IF NOT EXISTS attendance_emergency_locks (school_id INTEGER PRIMARY KEY, is_open INTEGER DEFAULT 0, reason TEXT, updated_by TEXT, updated_at TEXT)")
    conn.execute("INSERT OR REPLACE INTO attendance_emergency_locks (school_id, is_open, reason, updated_by, updated_at) VALUES (?,?,?,?,?)", (sid, 1 if is_open else 0, reason, by_user, datetime.now().strftime('%d/%m/%Y %H:%M')))
    conn.commit()
def _sw_date(ds):
    d = _parse_dt(ds)
    if not d: return str(ds)
    ms = ['Januari','Februari','Machi','Aprili','Mei','Juni','Julai','Agosti','Septemba','Oktoba','Novemba','Desemba']
    return f'{ms[d.month-1]} {d.day}, {d.year}'
def get_school_closed_reason(conn, sid, att_date):
    if is_emergency_unlocked(conn, sid): return ''
    d = _parse_dt(att_date)
    if not d: return 'Tarehe batili'
    if d.weekday() >= 5: return '🔒 Tarehe hii ni WIKENDI (Jumamosi / Jumapili) - Hakuna mahudhurio.'
    tcards = get_term_cards(conn, sid)
    if not tcards: return ''
    in_term = None
    for tc in tcards.values():
        d1, d2 = _parse_dt(tc.get('open_date')), _parse_dt(tc.get('close_date'))
        if d1 and d2 and d1 <= d <= d2:
            in_term = tc; break
    if not in_term:
        nxt = sorted([tc.get('open_date') for tc in tcards.values() if _parse_dt(tc.get('open_date')) and _parse_dt(tc.get('open_date')) > d])
        nx_s = f' hadi {_sw_date(nxt[0])}' if nxt else ''
        return f'🔒 Shule ipo LIKIZO kwa mujibu wa Kalenda ya Muhula - Mahudhurio yamefungwa{nx_s}.'
    ms, me = _parse_dt(in_term.get('mid_break_start')), _parse_dt(in_term.get('mid_break_end'))
    if ms and me and ms <= d <= me:
        return f'🔒 Shule ipo LIKIZO FUPI ({_sw_date(ms)} hadi {_sw_date(me)}) - Mahudhurio yamefungwa.'
    hols = set([x.strip() for x in str(in_term.get('holidays_csv') or '').split(',') if x.strip()])
    if d.isoformat() in hols:
        return '🔒 Siku ya Sikukuu / Mapumziko kwenye Kalenda ya Muhula - Mahudhurio yamefungwa.'
    return ''
