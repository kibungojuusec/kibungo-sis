import os, json, urllib.request
def ensure_tin_tables(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS teacher_tins (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, teacher_id INTEGER, teacher_name TEXT, subject_id INTEGER, subject_code TEXT, subject_name TEXT, form_level TEXT, topic_title TEXT, notes_tie_75 TEXT, notes_necta_25 TEXT, questions_block TEXT, answers_block TEXT, source_badge TEXT, created_at TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS tin_quality_standards (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, subject_code TEXT, rating INTEGER, criteria_text TEXT, updated_at TEXT)""")
    conn.commit()
def _get_gemini_key():
    k = os.environ.get('GEMINI_API_KEY', '').strip()
    if not k and os.path.exists('.env'):
        for ln in open('.env', encoding='utf-8'):
            if ln.strip().startswith('GEMINI_API_KEY='): k = ln.split('=',1)[1].strip()
    return k
def _call_gemini_json(pr):
    key = _get_gemini_key()
    if not key: return None
    for mdl in ('gemini-2.5-flash', 'gemini-3-flash-preview', 'gemini-flash-latest', 'gemini-2.5-pro'):
        try:
            host = 'https://generativelanguage' + '.googleapis.com/v1beta/models/' + mdl + ':generateContent'
            body = json.dumps({'contents': [{'parts': [{'text': pr}]}], 'generationConfig': {'responseMimeType': 'application/json'}}).encode('utf-8')
            req = urllib.request.Request(host, data=body, headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = json.loads(resp.read().decode('utf-8'))['candidates'][0]['content']['parts'][0]['text'].strip()
                if raw.startswith('```'): raw = raw.split('\n',1)[1].rsplit('```',1)[0].strip()
                d = json.loads(raw)
                return d[0] if isinstance(d, list) else d
        except Exception: pass
    return None
def _tie_rows(sub_code, sub_name, form_lvl, topic_title):
    try:
        from tie_full_syllabus import get_full_tie_topics
        rows = get_full_tie_topics(sub_code, sub_name, form_lvl, term_filter='ALL')
        m = [r for r in rows if any(w in (str(r.get('main_competence'))+str(r.get('specific_competence'))).lower() for w in topic_title.lower().split() if len(w)>3)]
        return m if m else rows[:4]
    except Exception: return []
def _pdf_ctx(sub_name, topic_title):
    hits = []
    for fd in ('static/uploads/vault', 'static/uploads/schemes'):
        if not os.path.isdir(fd): continue
        for fn in os.listdir(fd):
            if fn.lower().endswith('.pdf') and any(w in fn.lower() for w in sub_name.lower().split()[:1]):
                try:
                    from pypdf import PdfReader
                    for pg in PdfReader(os.path.join(fd, fn)).pages[:15]:
                        tx = pg.extract_text() or ''
                        if any(k in tx.lower() for k in topic_title.lower().split() if len(k)>3):
                            hits.append(fn + ': ' + tx[:650]); break
                except Exception: pass
    return '\n'.join(hits[:2])
def generate_tin_content(sub_code, sub_name, form_lvl, topic_title, extra_rules=''):
    rows = _tie_rows(sub_code, sub_name, form_lvl, topic_title)
    is_sw = any(k in sub_name.upper() for k in ('KISWAHILI','HISTORIA YA TANZANIA'))
    lang = 'Kiswahili' if is_sw else 'English'
    tctx = '\n'.join([str(r.get('main_competence'))+chr(124)+str(r.get('specific_competence'))+chr(124)+str(r.get('teaching_activities')) for r in rows])
    pctx = _pdf_ctx(sub_name, topic_title)
    rl = f" SCHOOL QUALITY STANDARDS: {extra_rules}" if extra_rules else ''
    d1 = _call_gemini_json(f"PASS 1 (DEEP NOTES AND 10+ NECTA EXAMPLES): Write neatly OUTLINED, comprehensive classroom teaching notes strictly in {lang} ONLY (never mix languages, keep exact topic terms unchanged) for {form_lvl} {sub_name} ({sub_code}), Topic: {topic_title}.{rl} Use numbered headings, bullet points, and blank lines. Include: (1) notes_tie_75: Deep summary of TIE textbook (75%) with clear definitions, formulas/rules, and AT LEAST 10 fully solved WORKED EXAMPLES (Examples 1 to 10, mostly from NECTA Form 2 FTNA and Form 4 CSEE past papers, showing EVERY calculation step clearly). (2) notes_necta_25: Extra reference notes (25%) and NECTA exam tips. Syllabus: {tctx}. PDFs: {pctx}. Return ONLY valid JSON with keys: notes_tie_75, notes_necta_25.")
    d2 = _call_gemini_json(f"PASS 2 (10+ NECTA QUESTIONS AND MARKING SCHEME): Strictly in {lang} ONLY for {form_lvl} {sub_name} ({sub_code}), Topic: {topic_title}.{rl} Write: (1) questions_block: AT LEAST 10 numbered examination questions (Questions 1 to 10) modeled on NECTA Form 2 FTNA and Form 4 CSEE past papers (Section A objective, Section B structured short answers/calculations, Section C competence essay). (2) answers_block: Complete step-by-step Marking Scheme for Questions 1 to 10. Return ONLY valid JSON with keys: questions_block, answers_block.")
    if d1 and d2:
        return {'notes_tie_75': d1.get('notes_tie_75',''), 'notes_necta_25': d1.get('notes_necta_25',''), 'questions_block': d2.get('questions_block',''), 'answers_block': d2.get('answers_block',''), 'source_badge': '2-Pass Deep AI (75% TIE + 25% NECTA)'}
    fb_q = "\n".join([f"{i}. (NECTA Form 2/4) Explain and apply key concept {i} of {topic_title} with a concrete example." for i in range(1, 11)])
    fb_a = "\n".join([f"{i}. Model Answer {i}: Clear TIE-aligned explanation, step-by-step calculation/reasoning, and real-life example." for i in range(1, 11)])
    return {'notes_tie_75': f"TOPIC: {topic_title} ({form_lvl} - {sub_name})\n\n{tctx}", 'notes_necta_25': 'NECTA Form 2 FTNA and Form 4 CSEE Examination Focus.', 'questions_block': fb_q, 'answers_block': fb_a, 'source_badge': '75% TIE Syllabus (Offline Fallback)'}
def upgrade_tin_section(tn, mode):
    sub_name = str(tn['subject_name'])
    is_sw = any(k in sub_name.upper() for k in ('KISWAHILI','HISTORIA YA TANZANIA'))
    lang = 'Kiswahili' if is_sw else 'English'
    if mode == 'deepen_notes':
        r = _call_gemini_json(f"Expand and deepen these classroom teaching notes strictly in {lang} ONLY for {tn['form_level']} {sub_name}, Topic: {tn['topic_title']}. Add clearer step-by-step explanations, comparison tables, and deeper TIE textbook detail while keeping everything neatly outlined. Existing notes: {tn['notes_tie_75'][:2500]}. Return ONLY JSON with key: expanded_notes.")
        return {'notes_tie_75': r['expanded_notes']} if (r and r.get('expanded_notes')) else {}
    if mode == 'add_5_examples':
        r = _call_gemini_json(f"Write 5 NEW fully solved WORKED EXAMPLES (Numbered Example 11 to 15) strictly in {lang} ONLY for {tn['form_level']} {sub_name}, Topic: {tn['topic_title']}, adapted from NECTA Form 2 and Form 4 past papers, showing EVERY mathematical calculation step clearly. Return ONLY JSON with key: new_examples.")
        return {'notes_tie_75': str(tn['notes_tie_75']) + '\n\n--- ADDITIONAL NECTA WORKED EXAMPLES ---\n' + r['new_examples']} if (r and r.get('new_examples')) else {}
    if mode == 'add_5_questions':
        r = _call_gemini_json(f"Write 5 NEW NECTA Form 2 FTNA and Form 4 CSEE examination questions (Numbered 11 to 15) and their complete step-by-step Marking Scheme answers strictly in {lang} ONLY for {tn['form_level']} {sub_name}, Topic: {tn['topic_title']}. Return ONLY JSON with keys: new_q, new_a.")
        return {'questions_block': str(tn['questions_block']) + '\n\n' + r['new_q'], 'answers_block': str(tn['answers_block']) + '\n\n' + r['new_a']} if (r and r.get('new_q')) else {}
    return {}
