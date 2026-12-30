import os, json, urllib.request
def ensure_tin_tables(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS teacher_tins (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, teacher_id INTEGER, teacher_name TEXT, subject_id INTEGER, subject_code TEXT, subject_name TEXT, form_level TEXT, topic_title TEXT, notes_tie_75 TEXT, notes_necta_25 TEXT, questions_block TEXT, answers_block TEXT, source_badge TEXT, created_at TEXT)""")
    conn.commit()
def _get_gemini_key():
    k = os.environ.get('GEMINI_API_KEY', '').strip()
    if not k and os.path.exists('.env'):
        for ln in open('.env', encoding='utf-8'):
            if ln.strip().startswith('GEMINI_API_KEY='): k = ln.split('=',1)[1].strip()
    return k
def _tie_rows(sub_code, sub_name, form_lvl, topic_title):
    try:
        from tie_full_syllabus import get_full_tie_topics
        rows = get_full_tie_topics(sub_code, sub_name, form_lvl, term_filter='ALL')
        m = [r for r in rows if any(w in (str(r.get('main_competence'))+str(r.get('specific_competence'))).lower() for w in topic_title.lower().split() if len(w)>3)]
        return m if m else rows[:4]
    except Exception: return []
def generate_tin_content(sub_code, sub_name, form_lvl, topic_title):
    rows = _tie_rows(sub_code, sub_name, form_lvl, topic_title)
    is_sw = any(k in sub_name.upper() for k in ('KISWAHILI','HISTORIA YA TANZANIA'))
    lang = 'Kiswahili' if is_sw else 'English'
    tctx = '\n'.join([str(r.get('main_competence'))+chr(124)+str(r.get('specific_competence'))+chr(124)+str(r.get('teaching_activities')) for r in rows])
    key = _get_gemini_key()
    if key:
        for mdl in ('gemini-2.5-flash', 'gemini-3-flash-preview', 'gemini-flash-latest', 'gemini-2.5-pro'):
            try:
                host = 'https://generativelanguage' + '.googleapis.com/v1beta/models/' + mdl + ':generateContent'
                pr = f"Act as a senior Tanzania Secondary School teacher writing a neatly OUTLINED classroom replacement for a textbook strictly in {lang} ONLY across all explanations, headings, examples, questions, and answers - NEVER mix languages, EXCEPT keep exact terms, quotes, or titles that belong directly to the topic itself unchanged for {form_lvl} {sub_name} ({sub_code}), Topic: {topic_title}. FORMAT RULES: Use clean numbered headings, subheadings, bullet points, and blank lines between paragraphs (NEVER write a dense block of text). Generate as many pages as needed so every concept and calculation is crystal clear. CONTENT RULES: (1) notes_tie_75: Well-outlined concise summary of TIE textbook (75%) with clear definitions, rules/formulas, and AT LEAST 10 fully solved WORKED EXAMPLES (Examples 1 to 10, mostly adapted from NECTA Form 2 FTNA and Form 4 CSEE past papers), showing EVERY mathematical calculation step clearly (Given, Formula, Substitution, Step-by-step working, Final Answer). (2) notes_necta_25: Well-outlined extra reference notes (25%) and NECTA exam tips. (3) questions_block: AT LEAST 10 numbered NECTA examination questions (Questions 1 to 10) for students to practice after class. (4) answers_block: Complete step-by-step Marking Scheme for Questions 1 to 10. Syllabus: {tctx}. Return ONLY valid JSON with keys: notes_tie_75, notes_necta_25, questions_block, answers_block."
                body = json.dumps({'contents': [{'parts': [{'text': pr}]}], 'generationConfig': {'responseMimeType': 'application/json'}}).encode('utf-8')
                req = urllib.request.Request(host, data=body, headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
                with urllib.request.urlopen(req, timeout=55) as resp:
                    raw = json.loads(resp.read().decode('utf-8'))['candidates'][0]['content']['parts'][0]['text'].strip()
                    if raw.startswith('```'): raw = raw.split('\n',1)[1].rsplit('```',1)[0].strip()
                    d = json.loads(raw)
                    if isinstance(d, list): d = d[0]
                    d['source_badge'] = '75% TIE Textbook + 25% NECTA and Reference (AI)'
                    return d
            except Exception: pass
    pts = []
    for idx, r in enumerate(rows, 1):
        mc = str(r.get('main_competence','')).strip()
        sc = str(r.get('specific_competence','')).strip()
        ta = str(r.get('teaching_activities','')).strip()
        la = str(r.get('learning_activities','')).strip()
        if is_sw:
            pts.append(f"{idx}. {sc} (Umahiri Mkuu: {mc})\n   Maelezo ya Kufundishia Darasani na Mifano (TIE): {ta}. Wanafunzi washirikishwe kupitia: {la}.")
        else:
            pts.append(f"{idx}. {sc} (Main Competence: {mc})\n   Classroom Explanation and Examples (TIE Textbook): {ta}. Practical learner engagement: {la}.")
    body_txt = '\n\n'.join(pts) if pts else topic_title
    if is_sw:
        q10 = "\n".join([f"{i}. (NECTA Form 2/4) {q_txt}" for i, q_txt in enumerate([f"Eleza maana na dhana kuu za {topic_title} kwa mifano halisi.", f"Taja na fafanua vipengele vinne muhimu vya {topic_title}.", f"Chambua umuhimu wa {topic_title} katika maisha ya kila siku nchini Tanzania.", f"Tofautisha dhana kuu mbili zinazohusiana na {topic_title}.", f"Eleza hatua tano za vitendo zinazotumika katika {topic_title}.", f"Bainisha changamoto nne zinazoweza kujitokeza katika {topic_title} na utatuzi wake.", f"Kwa kutumia mfano halisi wa mazingira ya shule, eleza matumizi ya {topic_title}.", f"Fafanua uhusiano uliopo kati ya {topic_title} na maendeleo ya jamii.", f"Eleza kanuni au sifa kuu nne za {topic_title} kulingana na kitabu cha TIE.", f"(Insha ya Umahiri - NECTA) Jadili kwa kina namna ujuzi wa {topic_title} unavyosaidia kutatua matatizo halisi katika jamii."], 1)])
        a10 = "\n".join([f"{i}. Mwongozo wa Jibu la Swali la {i}: Toa ufafanuzi sahihi wa dhana, hoja zilizokamilika na mfano halisi kulingana na kitabu cha TIE." for i in range(1, 11)])
        return {'notes_tie_75': f"MADA: {topic_title} ({form_lvl} - {sub_name})\n\n{body_txt}", 'notes_necta_25': "Nyongeza ya Vitabu Rejea na Mbinu za Mitihani ya NECTA (Form 2 FTNA na Form 4 CSEE).", 'questions_block': q10, 'answers_block': a10, 'source_badge': '75% TIE + 25% NECTA (Kiswahili)'}
    q10_en = "\n".join([f"{i}. (NECTA Form 2/4 Style) {q_txt}" for i, q_txt in enumerate([f"Define the core concepts of {topic_title} and give two real-life examples.", f"Identify and explain four major components or types associated with {topic_title}.", f"Explain four practical applications of {topic_title} in everyday life in Tanzania.", f"Distinguish clearly between two key terms or processes under {topic_title}.", f"Outline five step-by-step procedures involved in applying {topic_title}.", f"State four common challenges encountered in {topic_title} and suggest solutions.", f"Using a school or community scenario, illustrate how {topic_title} operates in practice.", f"Explain four characteristics or principles governing {topic_title} according to the TIE textbook.", f"Analyse the relationship between {topic_title} and socio-economic development.", f"(NECTA Section C Competence Essay) Discuss in detail how mastery of {topic_title} solves real-world problems in Tanzania."], 1)])
    a10_en = "\n".join([f"{i}. Model Answer for Question {i}: Provide a clear TIE-aligned definition, well-explained points with concrete examples, and accurate technical terminology." for i in range(1, 11)])
    return {'notes_tie_75': f"TOPIC: {topic_title} ({form_lvl} - {sub_name})\n\n{body_txt}", 'notes_necta_25': "Extra Reference Notes and NECTA Examination Focus (25% Past Papers - Form Two FTNA and Form Four CSEE).", 'questions_block': q10_en, 'answers_block': a10_en, 'source_badge': '75% TIE + 25% NECTA (English)'}
