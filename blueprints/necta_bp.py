def register_routes(app):
    from app import get_db, get_user_scope, ensure_rbac_tables, ensure_multischool_tables, ensure_school_extra_cols, ensure_teacher_columns, ensure_student_columns, calculate_gps_distance, MASTER_SUBJECTS, render_template, request, redirect, url_for, session, send_file, jsonify, os, io, math, json, datetime, timedelta
    import re
    @app.route('/necta_results', methods=['GET', 'POST'])
    def necta_results():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        conn = get_db()
        sid = session['school_id']
        school = conn.execute("SELECT * FROM schools WHERE id=?", (sid,)).fetchone()
    
        for ddl in [
            """CREATE TABLE IF NOT EXISTS necta_candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, centre_no TEXT,
                exam_year TEXT, cno TEXT, full_name TEXT)""",
            """CREATE TABLE IF NOT EXISTS necta_results_archive (
                id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, centre_no TEXT,
                exam_type TEXT, exam_year TEXT, fetched_title TEXT, cno TEXT, sex TEXT,
                aggt TEXT, div_val TEXT, subjects TEXT)"""
        ]:
            try:
                conn.execute(ddl)
                conn.commit()
            except Exception:
                try:
                    conn._conn.rollback()
                except Exception:
                    pass
    
        if request.args.get('download_template') == '1':
            sample_cno = (request.args.get('centre_no') or (school['necta_reg_no'] if school else '') or 'S3218').strip().upper()
            headers = ['CNO (Namba ya Mtihani)', 'CANDIDATE NAME (Jina Kamili)']
            sample_rows = [[f'{sample_cno}/0001', 'JINA LA MTAHINIWA WA KWANZA'], [f'{sample_cno}/0002', 'JINA LA MTAHINIWA WA PILI']]
            excel_io = build_styled_excel(headers, sample_rows, sheet_name="NECTA_Names", unlock_from_col=1)
            conn.close()
            return send_file(excel_io, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name=f"NECTA_Candidates_Template_{sample_cno}.xlsx")
    # ==============================================================================
    # MWENDELEZO WA SECTION YA 5: NECTA RESULTS (UPLOAD NAMES & HTML)
    # ==============================================================================
        query_in = (request.form.get('centre_no') or request.args.get('centre_no') or (school['necta_reg_no'] if school else '') or '').strip()
        exam_type = (request.form.get('exam_type') or request.args.get('exam_type') or 'csee').strip().lower()
        exam_year = (request.form.get('exam_year') or request.args.get('exam_year') or str(datetime.now().year - 1)).strip()
        act = request.form.get('action', 'fetch')
        load_saved = (request.args.get('load_saved') == '1')
    
        results_rows = []
        div_summary = {'I': 0, 'II': 0, 'III': 0, 'IV': 0, '0': 0}
        err_msg = ''
        ok_msg = ''
        fetched_title = ''
        resolved_cno = query_in.upper()
    
        if request.method == 'POST' and act == 'upload_necta_names':
            f_up = request.files.get('names_file')
            up_cno = (request.form.get('up_centre_no') or resolved_cno or 'S3218').strip().upper()
            up_yr = (request.form.get('up_exam_year') or exam_year).strip()
            if f_up and f_up.filename:
                try:
                    import pandas as pd
                    fname = f_up.filename.lower()
                    df = pd.read_csv(f_up) if fname.endswith('.csv') else pd.read_excel(f_up)
                    df.columns = [str(c).strip().upper() for c in df.columns]
                    cno_col = next((c for c in df.columns if any(k in c for k in ('CNO', 'CAND', 'EXAM', 'NAMBA', 'INDEX'))), df.columns[0])
                    name_col = next((c for c in df.columns if any(k in c for k in ('NAME', 'JINA', 'STUDENT', 'MTAHINIWA'))), df.columns[1] if len(df.columns) > 1 else df.columns[0])
    
                    saved_c = 0
                    for _, row in df.iterrows():
                        raw_c = str(row.get(cno_col, '') or '').strip().upper()
                        raw_n = str(row.get(name_col, '') or '').strip().upper()
                        if not raw_c or raw_c == 'NAN' or not raw_n or raw_n == 'NAN':
                            continue
                        if '/' not in raw_c and raw_c.isdigit():
                            raw_c = f"{up_cno}/{raw_c.zfill(4)}"
                        conn.execute("DELETE FROM necta_candidates WHERE school_id=? AND exam_year=? AND cno=?", (sid, up_yr, raw_c))
                        conn.execute("INSERT INTO necta_candidates (school_id, centre_no, exam_year, cno, full_name) VALUES (?,?,?,?,?)", (sid, up_cno, up_yr, raw_c, raw_n))
                        saved_c += 1
                    conn.commit()
                    ok_msg = f"✅ Majina {saved_c} ya kituo {up_cno} ({up_yr}) yamehifadhiwa milele kwenye database!"
                    resolved_cno, exam_year, load_saved = up_cno, up_yr, True
                except Exception as e:
                    err_msg = f"⚠️ Hitilafu wakati wa kusoma faili la majina: {str(e)}"
    
        if request.method == 'POST' and act == 'delete_necta_archive':
            conn.execute("DELETE FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=?", (sid, resolved_cno, exam_type, exam_year))
            conn.commit(); ok_msg = f'🗑️ Matokeo ya {resolved_cno} ({exam_type.upper()} {exam_year}) yamefutwa!'
    
        def build_name_map(target_cno, target_yr):
            import re
            nm = {}
            for st in conn.execute("SELECT reg_no, prems_number, full_name FROM students WHERE school_id=?", (sid,)).fetchall():
                rn_u = str(st['reg_no'] or '').upper().strip()
                m_ix = re.search(r'[/\\-](\d{4})(?:[/\\-]\d{2,4})?$', rn_u)
                if m_ix: nm.setdefault(f'{target_cno}/{m_ix.group(1)}', st['full_name'])
                for k_v in (st['reg_no'], st['prems_number']):
                    c_v = re.sub(r'\s+', '', str(k_v or '').upper())
                    if c_v: nm[c_v] = st['full_name']; nm[c_v.replace('-','/')] = st['full_name']
            for cd in conn.execute("SELECT cno, full_name FROM necta_candidates WHERE school_id=? AND exam_year=?", (sid, target_yr)).fetchall():
                c_clean = str(cd['cno'] or '').upper().strip().replace('-','/')
                if c_clean: nm[c_clean] = cd['full_name']; nm[f'{target_cno}/{c_clean.split("/")[-1]}'] = cd['full_name']
            return nm
        if request.method == 'POST' and act == 'upload_necta_html':
            f_htm = request.files.get('necta_html_file')
            up_cno = (request.form.get('htm_centre_no') or resolved_cno or 'S3218').strip().upper()
            up_tp = (request.form.get('htm_exam_type') or exam_type).strip().lower()
            up_yr = (request.form.get('htm_exam_year') or exam_year).strip()
            if f_htm and f_htm.filename:
                try:
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(f_htm.read().decode('utf-8', errors='ignore'), 'html.parser')
                    h_tag = soup.find(['h1', 'h2', 'h3', 'font'])
                    fetched_title = h_tag.get_text(" ", strip=True) if h_tag else f"{up_cno} - {up_tp.upper()} {up_yr}"
                    name_map = build_name_map(up_cno, up_yr)
                    parsed = []
                    for tr in soup.find_all('tr'):
                        cols = [td.get_text(" ", strip=True) for td in tr.find_all(['td', 'th'])]
                        if len(cols) >= 5 and '/' in cols[0]:
                            cno, sex, aggt, div_v, sub_str = cols[0].upper().strip(), cols[1].upper().strip(), cols[2].strip(), cols[3].upper().strip(), cols[-1].strip()
                            matched_name = cols[4].strip() if len(cols) >= 6 else ''
                            if not matched_name or matched_name.upper() in ('F', 'M', 'S', 'P'):
                                matched_name = name_map.get(cno) or '-'
                            parsed.append((cno, matched_name, sex, aggt, div_v, sub_str))
                    if parsed:
                        conn.execute("DELETE FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=?", (sid, up_cno, up_tp, up_yr))
                        for cno, m_name, sex, aggt, div_v, sub_str in parsed:
                            conn.execute("INSERT INTO necta_results_archive (school_id, centre_no, exam_type, exam_year, fetched_title, cno, sex, aggt, div_val, subjects) VALUES (?,?,?,?,?,?,?,?,?,?)",
                                         (sid, up_cno, up_tp, up_yr, fetched_title, cno, sex, aggt, div_v, sub_str))
                            if div_v in div_summary:
                                div_summary[div_v] += 1
                            results_rows.append({'cno': cno, 'name': m_name, 'sex': sex, 'aggt': aggt, 'div': div_v, 'subjects': sub_str})
                        conn.commit()
                        resolved_cno, exam_type, exam_year = up_cno, up_tp, up_yr
                        ok_msg = f"✅ Matokeo {len(parsed)} kutoka faili la NECTA yamesomwa na kuhifadhiwa milele!"
                    else:
                        err_msg = "⚠️ Faili hilo halikuwa na jedwali la matokeo ya NECTA."
                except Exception as e:
                    err_msg = f"⚠️ Hitilafu kusoma faili la NECTA: {str(e)}"
    # ==============================================================================
    # MWENDELEZO WA SECTION YA 5: NECTA RESULTS (FETCH ONLINE & ARCHIVE)
    # ==============================================================================
        if request.method == 'POST' and act == 'fetch' and query_in:
            import re, requests, urllib3
            from bs4 import BeautifulSoup
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
            last_err = ['']
            def fetch_necta_url(target_url):
                try:
                    r = requests.get(target_url, headers={'User-Agent': 'Mozilla/5.0'}, verify=False, timeout=45)
                    if r.status_code == 200:
                        return r.text
                    last_err[0] = f"HTTP {r.status_code}"
                    return ''
                except Exception as ex:
                    last_err[0] = str(ex)[:65]
                    return ''
    
            clean_q = query_in.strip().lower().replace('.', '')
            if not re.match(r'^[sp]\d{4}$', clean_q):
                first_ch = clean_q[0] if clean_q and clean_q[0].isalpha() else 'a'
                idx_urls = [
                    f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/index.htm",
                    f"https://matokeo.necta.go.tz/results/{exam_year}/{exam_type}/index_{first_ch}.htm"
                ]
                found_code = ''
                q_nospace = query_in.upper().replace(' ', '')
                for iu in idx_urls:
                    idx_html = fetch_necta_url(iu)
                    if idx_html:
                        s_idx = BeautifulSoup(idx_html, 'html.parser')
                        for a_tag in s_idx.find_all('a', href=True):
                            txt_all = a_tag.get_text(" ", strip=True).upper()
                            if query_in.upper() in txt_all or q_nospace in txt_all.replace(' ', ''):
                                m_c = re.search(r'(PS\d{5,8}|[SP]\d{4})', txt_all) or re.search(r'(ps\d{5,8}|[sp]\d{4})', a_tag['href'])
                                if m_c:
                                    found_code = m_c.group(1).lower()
                                    break
                        if found_code:
                            break
                if found_code:
                    clean_q, resolved_cno = found_code, found_code.upper()
                else:
                    err_msg = f"⚠️ Shule '{query_in.upper()}' haikupatikana kwenye orodha ya NECTA ({exam_type.upper()} {exam_year}) [{last_err[0]}]."
    
            if not err_msg:
                name_map = build_name_map(resolved_cno, exam_year)
                up_q = clean_q.upper()
                d1, d2 = "matokeo."+"necta.go.tz", "onlinesys."+"necta.go.tz"
                urls_to_try = [f"https://{d1}/results/{exam_year}/{exam_type}/results/{clean_q}.htm", f"https://{d1}/results/{exam_year}/{exam_type}/results/{up_q}.htm", f"http://{d1}/results/{exam_year}/{exam_type}/results/{clean_q}.htm", f"https://{d2}/results/{exam_year}/{exam_type}/results/{up_q}.htm", f"https://{d2}/results/{exam_year}/{exam_type}/results/{clean_q}.htm"]
                html_text = ''
                for u in urls_to_try:
                    txt = fetch_necta_url(u)
                    if txt and '<table' in txt.lower():
                        html_text = txt
                        break
    
                if not html_text:
                    load_saved = True
                    err_msg = f"⚠️ Haikuweza kuunganisha NECTA ({last_err[0]}); inakagua kumbukumbu za database za {resolved_cno} ({exam_year})..."
                else:
                    soup = BeautifulSoup(html_text, 'html.parser')
                    h_tag = soup.find(['h1', 'h2', 'h3', 'font'])
                    fetched_title = h_tag.get_text(" ", strip=True) if h_tag else f"{resolved_cno} - {exam_type.upper()} {exam_year}"
                    parsed = []
                    parsed = []
                    pg_txt = soup.get_text("\n")
                    for blk in re.split(r'(?=(?:PS\d{5,8}|[SP]\d{4})[/\\-]\d{4})', pg_txt):
                        lns = [x.strip() for x in blk.splitlines() if x.strip()]
                        if len(lns) < 3 or not re.match(r'^(?:PS\d{5,8}|[SP]\d{4})[/\\-]\d{4}$', lns[0].upper()): continue
                        cno = lns[0].upper().replace('-','/')
                        idx = 1; prem_v = ''
                        if idx < len(lns) and re.match(r'^\d{8,14}$', lns[idx]): prem_v = lns[idx]; idx += 1
                        sex = lns[idx].upper() if idx < len(lns) else '-'; idx += 1
                        if idx < len(lns) and lns[idx].upper() in ('ABS','WITHHELD','NO-CA'):
                            aggt, div_v, sub_str = '-', lns[idx].upper(), lns[idx].upper()
                        else:
                            aggt = lns[idx] if idx < len(lns) else '-'; div_v = lns[idx+1].upper() if idx+1 < len(lns) else '-'; sub_str = lns[idx+2] if idx+2 < len(lns) else '-'
                        matched_name = (name_map.get(prem_v) if prem_v else None) or name_map.get(cno) or '-'
                        parsed.append((cno, matched_name, sex, aggt, div_v, sub_str))
                    if parsed:
                        conn.execute("DELETE FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=?", (sid, resolved_cno, exam_type, exam_year))
                        for cno, m_name, sex, aggt, div_v, sub_str in parsed:
                            conn.execute("INSERT INTO necta_results_archive (school_id, centre_no, exam_type, exam_year, fetched_title, cno, sex, aggt, div_val, subjects) VALUES (?,?,?,?,?,?,?,?,?,?)",
                                         (sid, resolved_cno, exam_type, exam_year, fetched_title, cno, sex, aggt, div_v, sub_str))
                            if div_v in div_summary:
                                div_summary[div_v] += 1
                            results_rows.append({'cno': cno, 'name': m_name, 'sex': sex, 'aggt': aggt, 'div': div_v, 'subjects': sub_str})
                        conn.commit()
                        ok_msg = f"✅ Matokeo ya {resolved_cno} ({exam_type.upper()} {exam_year}) yamevutwa na kuhifadhiwa kwenye database milele!"
                    else:
                        err_msg = "⚠️ Ukurasa wa NECTA umefunguka lakini muundo wa jedwali haukuwa na safu za watahiniwa."
    
        if not results_rows and not err_msg and request.method == 'GET' and not load_saved:
            last_a = conn.execute("SELECT centre_no, exam_type, exam_year FROM necta_results_archive WHERE school_id=? ORDER BY exam_year DESC, id DESC LIMIT 1", (sid,)).fetchone()
            if last_a: resolved_cno, exam_type, exam_year, load_saved = last_a['centre_no'], last_a['exam_type'], last_a['exam_year'], True
        if (load_saved or (request.method == 'POST' and act == 'link_necta_names')) and resolved_cno:
            arch = conn.execute("SELECT * FROM necta_results_archive WHERE school_id=? AND centre_no=? AND exam_type=? AND exam_year=? ORDER BY id ASC",
                                (sid, resolved_cno, exam_type, exam_year)).fetchall()
            if arch:
                err_msg = ''
                fetched_title = arch[0]['fetched_title'] or f"{resolved_cno} - {exam_type.upper()} {exam_year} (Saved Archive)"
                name_map = build_name_map(resolved_cno, exam_year)
                for a in arch:
                    dv = (a['div_val'] or '').upper()
                    if dv in div_summary:
                        div_summary[dv] += 1
                    results_rows.append({'cno': a['cno'], 'name': name_map.get(a['cno']) or '-', 'sex': a['sex'], 'aggt': a['aggt'], 'div': dv, 'subjects': a['subjects']})
    
        saved_archives = conn.execute("SELECT centre_no, exam_type, exam_year, COUNT(*) AS cnt FROM necta_results_archive WHERE school_id=? GROUP BY centre_no, exam_type, exam_year ORDER BY exam_year DESC, centre_no ASC", (sid,)).fetchall()
        conn.close()
        from necta_sheet_helper import analyze_necta_sheet
        ana = analyze_necta_sheet(results_rows, exam_type, exam_year, resolved_cno, fetched_title, school['name'] if school else '')
        return render_template('necta_results.html', ana=ana, school=school, centre_no=resolved_cno, exam_type=exam_type, exam_year=exam_year,
                               results_rows=results_rows, div_summary=div_summary, fetched_title=fetched_title,
                               err_msg=err_msg, ok_msg=ok_msg, saved_archives=saved_archives)
