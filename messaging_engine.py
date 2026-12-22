from datetime import datetime

def get_rank(role_str, is_ct=False):
    r = (role_str or '').upper()
    if any(k in r for k in ('DSEO','DPEO','ADMIN','SUPER_ADMIN','SUPERADMIN')): return 5
    if any(k in r for k in ('AEK','WEO')): return 4
    if any(k in r for k in ('HEAD','MKUU','PRINCIPAL')): return 3
    if 'ACADEMIC' in r: return 2
    if is_ct or 'CLASS_TEACHER' in r: return 1
    return 0

_MSG_READY = False
def ensure_msg_tables(conn):
    global _MSG_READY
    if _MSG_READY: return
    conn.execute("CREATE TABLE IF NOT EXISTS leadership_notes (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, author_id INTEGER DEFAULT 0, author_name TEXT, author_role TEXT, recipient_id INTEGER DEFAULT 0, recipient_name TEXT DEFAULT 'WOTE', target_code TEXT DEFAULT 'GRP:ALL', area_topic TEXT, message_text TEXT, created_at TEXT)")
    for sql in ('ALTER TABLE leadership_notes ADD COLUMN author_id INTEGER DEFAULT 0','ALTER TABLE leadership_notes ADD COLUMN recipient_id INTEGER DEFAULT 0','ALTER TABLE leadership_notes ADD COLUMN recipient_name TEXT DEFAULT "WOTE"','ALTER TABLE leadership_notes ADD COLUMN target_code TEXT DEFAULT "GRP:ALL"'):
        try: conn.execute(sql)
        except Exception: pass
    conn.execute("CREATE TABLE IF NOT EXISTS leadership_note_reads (id INTEGER PRIMARY KEY AUTOINCREMENT, note_id INTEGER, user_id INTEGER, reader_name TEXT, reader_role TEXT, read_at TEXT, UNIQUE(note_id, user_id))")
    conn.commit()
    _MSG_READY = True

def is_user_ct(conn, sid, full_name):
    t = conn.execute("SELECT id FROM teachers WHERE school_id=? AND UPPER(TRIM(full_name))=?", (sid, (full_name or '').strip().upper())).fetchone()
    if not t: return False
    return bool(conn.execute("SELECT 1 FROM class_teachers WHERE school_id=? AND teacher_id=?", (sid, t['id'])).fetchone())

def get_allowed_targets(conn, sid, uid, role_str, full_name):
    rk = get_rank(role_str, is_user_ct(conn, sid, full_name))
    if rk <= 0: return []
    opts = [('GRP:ALL', '📢 Walimu Wote kwa Pamoja')]
    if rk >= 5: opts.append(('GRP:AEK', '🏛️ Afisa Elimu Kata (AEK)'))
    if rk >= 4: opts.append(('GRP:HEAD', '🎓 Mkuu wa Shule'))
    if rk >= 3: opts.append(('GRP:ACADEMIC', '📊 Mtaaluma'))
    if rk >= 2: opts.append(('GRP:CLASS_TEACHER', '🏫 Walimu wa Madarasa'))
    for u in conn.execute("SELECT id, full_name, role FROM users WHERE (school_id=? OR UPPER(role) IN ('AEK','DSEO','DPEO')) AND id!=? ORDER BY full_name ASC", (sid, uid)).fetchall():
        urk = get_rank(u['role'], is_user_ct(conn, sid, u['full_name']))
        if urk < rk:
            opts.append((f'USR:{u["id"]}', f'👤 {u["full_name"]} ({u["role"]})'))
    return opts

def load_user_inbox(conn, sid, uid, role_str, full_name):
    ensure_msg_tables(conn)
    rk = get_rank(role_str, is_user_ct(conn, sid, full_name))
    r_up = (role_str or '').upper(); unm = (full_name or '').strip().upper()
    rows = conn.execute("SELECT * FROM leadership_notes WHERE school_id=? OR COALESCE(school_id,0)=0 OR UPPER(TRIM(target_code)) LIKE 'GRP:%' ORDER BY id DESC LIMIT 30", (sid,)).fetchall()
    vis = []
    for r in rows:
        tc = (r['target_code'] or ('GRP:ALL' if not r['recipient_id'] else f'USR:{r["recipient_id"]}')).strip()
        mine = (int(r['author_id'] or 0) == int(uid)) or ((r['author_name'] or '').strip().upper() == unm)
        ok = mine or tc == 'GRP:ALL' or tc == f'USR:{uid}'
        if not ok and tc == 'GRP:HEAD' and rk == 3: ok = True
        if not ok and tc == 'GRP:ACADEMIC' and rk == 2: ok = True
        if not ok and tc == 'GRP:CLASS_TEACHER' and rk == 1: ok = True
        if not ok and tc == 'GRP:AEK' and rk == 4: ok = True
        if not ok: continue
        rds = [dict(x) for x in conn.execute("SELECT reader_name, reader_role, read_at FROM leadership_note_reads WHERE note_id=? ORDER BY id ASC", (r['id'],)).fetchall()]
        d = dict(r); d['is_mine'] = mine; d['readers'] = rds; d['read_count'] = len(rds); vis.append(d)
    return vis, rk

def record_note_reads(conn, sid, uid, role_str, full_name):
    vis, _ = load_user_inbox(conn, sid, uid, role_str, full_name)
    now_s = datetime.now().strftime('%Y-%m-%d %H:%M')
    for d in vis:
        if not d['is_mine']:
            try:
                conn.execute("INSERT OR IGNORE INTO leadership_note_reads (note_id, user_id, reader_name, reader_role, read_at) VALUES (?,?,?,?,?)", (d['id'], uid, full_name, role_str, now_s))
            except Exception:
                pass
    conn.commit()
