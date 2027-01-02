from datetime import datetime, date, timedelta
import calendar
_ATT_DDL_DONE = False
def ensure_attendance_tables(conn):
    global _ATT_DDL_DONE
    if _ATT_DDL_DONE: return
    conn.execute("""CREATE TABLE IF NOT EXISTS school_term_calendar (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, academic_year TEXT, term_no INTEGER, open_date TEXT, mid_break_start TEXT, mid_break_end TEXT, close_date TEXT, holidays_csv TEXT, updated_by TEXT, updated_at TEXT, track TEXT DEFAULT 'PRIMARY_OLEVEL')""")
    try: conn.execute("ALTER TABLE school_term_calendar ADD COLUMN track TEXT DEFAULT 'PRIMARY_OLEVEL'")
    except Exception: pass
    conn.execute("""CREATE TABLE IF NOT EXISTS daily_attendance_records (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, att_date TEXT, person_type TEXT, person_id INTEGER, form_level TEXT, stream TEXT, status TEXT, recorded_by TEXT, recorded_role TEXT, recorded_at TEXT, is_auto INTEGER DEFAULT 0, UNIQUE(school_id, att_date, person_type, person_id))""")
    _ATT_DDL_DONE = True
    conn.commit()
def _parse_dt(s):
    txt = str(s or '').strip()[:10]
    for fmt in ('%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d'):
        try: return datetime.strptime(txt, fmt).date()
        except Exception: pass
    return None
def _parse_hol_set(csv_s):
    out = set()
    for x in str(csv_s or '').split(','):
        d = _parse_dt(x)
        if d: out.add(d.isoformat())
    return out
def _sw_date(ds):
    d = _parse_dt(ds)
    if not d: return str(ds)
    ms = ['Januari','Februari','Machi','Aprili','Mei','Juni','Julai','Agosti','Septemba','Oktoba','Novemba','Desemba']
    return f'{ms[d.month-1]} {d.day}, {d.year}'
def count_working_days(open_s, close_s, mb_start='', mb_end='', holidays_csv='', up_to_today=False):
    d1, d2 = _parse_dt(open_s), _parse_dt(close_s)
    if not d1 or not d2 or d2 < d1: return 0
    end_d = min(d2, date.today()) if up_to_today else d2
    if end_d < d1: return 0
    ms, me = _parse_dt(mb_start), _parse_dt(mb_end)
    hols = _parse_hol_set(holidays_csv)
    cnt, cur = 0, d1
    while cur <= end_d:
        if cur.weekday() < 5 and cur.isoformat() not in hols:
            if not (ms and me and ms < cur < me): cnt += 1
        cur += timedelta(days=1)
    return cnt
def _school_tracks(conn, sid):
    sc = conn.execute("SELECT level FROM schools WHERE id=?", (sid,)).fetchone()
    lv = str(sc['level'] if sc else '').upper()
    has_al = ('A-LEVEL' in lv or 'ADVANCE' in lv or '5' in lv)
    has_ol = ('O-LEVEL' in lv or 'PRIMARY' in lv or 'MSINGI' in lv or not has_al)
    res = []
    if has_ol: res.append('PRIMARY_OLEVEL')
    if has_al: res.append('ALEVEL')
    return res or ['PRIMARY_OLEVEL']
def apply_official_2027_calendar(conn, sid, preset='PRIMARY_OLEVEL', by_user='Wizara 2027'):
    ensure_attendance_tables(conn)
    now_s = datetime.now().strftime('%d/%m/%Y %H:%M')
    conn.execute("DELETE FROM school_term_calendar WHERE school_id=? AND COALESCE(track,'PRIMARY_OLEVEL')=?", (sid, preset))
    if preset == 'ALEVEL':
        rows = [(sid, '2027/2028', 1, '2027-07-12', '2027-09-10', '2027-09-20', '2027-12-03', '2027-10-14', by_user, now_s, 'ALEVEL'), (sid, '2027/2028', 2, '2028-01-10', '2028-03-30', '2028-04-10', '2028-06-06', '2028-01-12,2028-02-28,2028-04-07,2028-04-14,2028-04-26,2028-05-01', by_user, now_s, 'ALEVEL')]
    else:
        rows = [(sid, '2027', 1, '2027-01-11', '2027-03-25', '2027-04-05', '2027-06-08', '2027-01-12,2027-03-10,2027-03-11,2027-04-05,2027-04-07,2027-04-26,2027-05-17', by_user, now_s, 'PRIMARY_OLEVEL'), (sid, '2027', 2, '2027-07-12', '2027-09-10', '2027-09-20', '2027-12-03', '2027-10-14', by_user, now_s, 'PRIMARY_OLEVEL')]
    conn.executemany("INSERT INTO school_term_calendar (school_id, academic_year, term_no, open_date, mid_break_start, mid_break_end, close_date, holidays_csv, updated_by, updated_at, track) VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
def _build_card(r):
    tot = count_working_days(r['open_date'], r['close_date'], r['mid_break_start'], r['mid_break_end'], r['holidays_csv'], False)
    elap = count_working_days(r['open_date'], r['close_date'], r['mid_break_start'], r['mid_break_end'], r['holidays_csv'], True)
    d1, d2 = _parse_dt(r['open_date']), _parse_dt(r['close_date'])
    td_now = date.today()
    if d1 and d2 and d1 <= td_now <= d2: st_lbl, c_bg, c_bd, c_fg = 'ACTIVE', '#dcfce7', '#15803d', '#14532d'
    elif d2 and td_now > d2: st_lbl, c_bg, c_bd, c_fg = 'CLOSED', '#fee2e2', '#dc2626', '#7f1d1d'
    else: st_lbl, c_bg, c_bd, c_fg = 'NON-ACTIVE', '#dbeafe', '#1d4ed8', '#1e3a8a'
    return dict(r, total_days=tot, elapsed_days=elap, state_lbl=st_lbl, card_bg=c_bg, card_bd=c_bd, card_fg=c_fg, open_sw=_sw_date(r['open_date']), close_sw=_sw_date(r['close_date']))
def get_term_cards(conn, sid):
    ensure_attendance_tables(conn)
    trks = _school_tracks(conn, sid)
    for tr in trks:
        ex = conn.execute("SELECT 1 FROM school_term_calendar WHERE school_id=? AND COALESCE(track,'PRIMARY_OLEVEL')=?", (sid, tr)).fetchone()
        if not ex: apply_official_2027_calendar(conn, sid, tr, 'Wizara 2027')
    rows = conn.execute("SELECT * FROM school_term_calendar WHERE school_id=? AND COALESCE(track,'PRIMARY_OLEVEL')=? ORDER BY term_no ASC", (sid, trks[0])).fetchall()
    return {int(r['term_no']): _build_card(r) for r in rows}
def get_all_track_cards(conn, sid):
    ensure_attendance_tables(conn)
    trks = _school_tracks(conn, sid)
    get_term_cards(conn, sid)
    out = []
    for tr in trks:
        lbl = 'Msingi / Sekondari O-Level' if tr=='PRIMARY_OLEVEL' else 'Advance Level (Kidato 5 & 6)'
        rows = conn.execute("SELECT * FROM school_term_calendar WHERE school_id=? AND COALESCE(track,'PRIMARY_OLEVEL')=? ORDER BY term_no ASC", (sid, tr)).fetchall()
        out.append({'track': tr, 'label': lbl, 'terms': {int(r['term_no']): _build_card(r) for r in rows}})
    return out
def is_calendar_holiday(conn, sid, att_date, ptype='student', fl='', sm=''):
    d = _parse_dt(att_date)
    if not d: return False
    ds = d.isoformat()
    for r in conn.execute("SELECT holidays_csv FROM school_term_calendar WHERE school_id=?", (sid,)).fetchall():
        if ds in _parse_hol_set(r['holidays_csv']): return True
    if ptype == 'teacher':
        h = conn.execute("SELECT 1 FROM attendance_holidays WHERE school_id=? AND hol_date=? AND scope_type IN ('all','teacher')", (sid, ds)).fetchone()
    else:
        h = conn.execute("SELECT 1 FROM attendance_holidays WHERE school_id=? AND hol_date=? AND (scope_type='all' OR (scope_type='student' AND COALESCE(form_level,'') IN ('',?) AND COALESCE(stream,'') IN ('',?)))", (sid, ds, fl or '', sm or '')).fetchone()
    return bool(h)
def carry_forward_status(conn, sid, att_date, ptype, pid, fl='', sm=''):
    if is_calendar_holiday(conn, sid, att_date, ptype, fl, sm): return 'Mapumziko'
    cur = conn.execute("SELECT status FROM daily_attendance_records WHERE school_id=? AND att_date=? AND person_type=? AND person_id=?", (sid, att_date, ptype, pid)).fetchone()
    if cur: return cur['status']
    prev = conn.execute("SELECT status FROM daily_attendance_records WHERE school_id=? AND att_date < ? AND person_type=? AND person_id=? AND status != 'Mapumziko' ORDER BY att_date DESC LIMIT 1", (sid, att_date, ptype, pid)).fetchone()
    return prev['status'] if prev else 'Yupo'
def get_person_att_stats(conn, sid, ptype, pid, req_days=0):
    rows = conn.execute("SELECT status, COUNT(*) AS c FROM daily_attendance_records WHERE school_id=? AND person_type=? AND person_id=? GROUP BY status", (sid, ptype, pid)).fetchall()
    cnts = {k: 0 for k in ('Yupo','Mtoro','Ruhusa','Mgonjwa','Amehama','Mapumziko')}
    for r in rows:
        if r['status'] in cnts: cnts[r['status']] = int(r['c'] or 0)
    att = cnts['Yupo'] + cnts['Ruhusa']
    req = max(int(req_days or 0), att + cnts['Mtoro'] + cnts['Mgonjwa'] + cnts['Amehama'])
    pct = round((att * 100.0 / req), 1) if req else 0.0
    if pct < 25: bg, fg, bnd = '#dc2626', '#fff', 'Chini ya Robo (<25%)'
    elif pct < 50: bg, fg, bnd = '#ec4899', '#fff', 'Chini ya Nusu (25-49%)'
    elif pct == 50: bg, fg, bnd = '#facc15', '#0f172a', 'Nusu Kamili (50%)'
    elif pct < 75: bg, fg, bnd = '#4ade80', '#0f172a', 'Zaidi ya Nusu (51-74%)'
    else: bg, fg, bnd = '#15803d', '#fff', 'Zaidi ya Robo Tatu (>=75%)'
    return dict(cnts, attended=att, required=req, pct=pct, bg=bg, fg=fg, band=bnd)
_ATT_V2_DONE = False
def upgrade_attendance_v2(conn):
    global _ATT_V2_DONE
    if _ATT_V2_DONE: return
    ensure_attendance_tables(conn)
    try: conn.execute("ALTER TABLE daily_attendance_records ADD COLUMN is_auto INTEGER DEFAULT 0")
    except Exception: pass
    conn.execute("""CREATE TABLE IF NOT EXISTS attendance_holidays (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, hol_date TEXT, scope_type TEXT, form_level TEXT, stream TEXT, reason TEXT, recorded_by TEXT, recorded_at TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS monthly_register_signoffs (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, year_month TEXT, person_type TEXT, form_level TEXT, stream TEXT, signed_by TEXT, signed_role TEXT, signed_at TEXT, status TEXT DEFAULT 'PENDING_HEAD', approved_by TEXT, approved_at TEXT, UNIQUE(school_id, year_month, person_type, form_level, stream))""")
    _ATT_V2_DONE = True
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
    py = td.year if td.month > 1 else td.year - 1
    pm = td.month - 1 if td.month > 1 else 12
    return (d.year == py and d.month == pm and td.day <= 5)
def can_sign_month(ym):
    try: y, m = int(ym[:4]), int(ym[5:7])
    except Exception: return False
    td = date.today()
    ny = y if m < 12 else y + 1
    nm = m + 1 if m < 12 else 1
    last_d = date(y, m, calendar.monthrange(y, m)[1])
    return True if td == last_d else (td.year == ny and td.month == nm and td.day <= 5)
def is_emergency_unlocked(conn, sid):
    conn.execute("CREATE TABLE IF NOT EXISTS attendance_emergency_locks (school_id INTEGER PRIMARY KEY, is_open INTEGER DEFAULT 0, reason TEXT, updated_by TEXT, updated_at TEXT)")
    r = conn.execute("SELECT is_open, reason, updated_by, updated_at FROM attendance_emergency_locks WHERE school_id=?", (sid,)).fetchone()
    return dict(r) if (r and int(r['is_open'] or 0) == 1) else None
def set_emergency_unlock(conn, sid, is_open, reason='', by_user=''):
    conn.execute("CREATE TABLE IF NOT EXISTS attendance_emergency_locks (school_id INTEGER PRIMARY KEY, is_open INTEGER DEFAULT 0, reason TEXT, updated_by TEXT, updated_at TEXT)")
    conn.execute("INSERT OR REPLACE INTO attendance_emergency_locks (school_id, is_open, reason, updated_by, updated_at) VALUES (?,?,?,?,?)", (sid, 1 if is_open else 0, reason, by_user, datetime.now().strftime('%d/%m/%Y %H:%M')))
    conn.commit()
def sync_calendar_holidays_to_attendance(conn, sid):
    upgrade_attendance_v2(conn)
    now_s = datetime.now().strftime('%d/%m/%Y %H:%M')
    hdates = set()
    for r in conn.execute("SELECT holidays_csv FROM school_term_calendar WHERE school_id=?", (sid,)).fetchall():
        hdates |= _parse_hol_set(r['holidays_csv'])
    if not hdates: return
    ts = conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(COALESCE(status,'ACTIVE'))='ACTIVE'", (sid,)).fetchall()
    ss = conn.execute("SELECT id, form_level, stream FROM students WHERE school_id=?", (sid,)).fetchall()
    for ds in sorted(hdates):
        conn.execute("DELETE FROM attendance_holidays WHERE school_id=? AND hol_date=? AND scope_type='all'", (sid, ds))
        conn.execute("INSERT INTO attendance_holidays (school_id, hol_date, scope_type, form_level, stream, reason, recorded_by, recorded_at) VALUES (?,?,?,?,?,?,?,?)", (sid, ds, 'all', '', '', 'Siku ya Mapumziko (Kalenda ya Muhula)', 'Kalenda ya Muhula', now_s))
        for t in ts:
            conn.execute("INSERT OR REPLACE INTO daily_attendance_records (school_id, att_date, person_type, person_id, form_level, stream, status, recorded_by, recorded_role, recorded_at, is_auto) VALUES (?,?,?,?,?,?,?,?,?,?,0)", (sid, ds, 'teacher', t['id'], '', '', 'Mapumziko', 'Kalenda ya Muhula', 'CALENDAR', now_s))
        for st in ss:
            conn.execute("INSERT OR REPLACE INTO daily_attendance_records (school_id, att_date, person_type, person_id, form_level, stream, status, recorded_by, recorded_role, recorded_at, is_auto) VALUES (?,?,?,?,?,?,?,?,?,?,0)", (sid, ds, 'student', st['id'], st['form_level'] or '', st['stream'] or '', 'Mapumziko', 'Kalenda ya Muhula', 'CALENDAR', now_s))
    conn.commit()
def get_school_closed_reason(conn, sid, att_date):
    if is_emergency_unlocked(conn, sid): return ''
    d = _parse_dt(att_date)
    if not d: return 'Tarehe batili'
    if d.weekday() >= 5: return '🔒 Tarehe hii ni WIKENDI (Jumamosi / Jumapili) - Hakuna mahudhurio.'
    if is_calendar_holiday(conn, sid, d.isoformat()): return '🔒 Siku ya Mapumziko kwenye Kalenda ya Muhula - Mahudhurio yamewekwa Mapumziko kwa walimu na wanafunzi.'
    tcards = get_term_cards(conn, sid)
    in_term = None
    for tc in tcards.values():
        d1, d2 = _parse_dt(tc.get('open_date')), _parse_dt(tc.get('close_date'))
        if d1 and d2 and d1 <= d <= d2: in_term = tc; break
    if not in_term:
        nxt = sorted([tc.get('open_date') for tc in tcards.values() if _parse_dt(tc.get('open_date')) and _parse_dt(tc.get('open_date')) > d])
        nx_s = f' hadi {_sw_date(nxt[0])}' if nxt else ''
        return f'🔒 Shule ipo LIKIZO kwa mujibu wa Kalenda ya Muhula - Mahudhurio yamefungwa{nx_s}.'
    ms, me = _parse_dt(in_term.get('mid_break_start')), _parse_dt(in_term.get('mid_break_end'))
    if ms and me and ms <= d <= me: return f'🔒 Shule ipo LIKIZO FUPI ({_sw_date(ms)} hadi {_sw_date(me)}) - Mahudhurio yamefungwa.'
    return ''
def run_auto_559pm_attendance(conn, sid, att_date=None):
    upgrade_attendance_v2(conn)
    eat_now = datetime.utcnow() + timedelta(hours=3)
    td = eat_now.date()
    d = _parse_dt(att_date) if att_date else td
    if not d or d.weekday() >= 5 or d > td: return
    if d == td and (eat_now.hour, eat_now.minute) < (17, 59): return
    ds = d.isoformat()
    if get_school_closed_reason(conn, sid, ds): return
