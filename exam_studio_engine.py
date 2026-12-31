import os, json
from datetime import datetime
from tin_studio_engine import _call_gemini_json, _tie_rows, _pdf_ctx
def ensure_exam_studio_table(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS teacher_ai_exams (id INTEGER PRIMARY KEY AUTOINCREMENT, school_id INTEGER, teacher_id INTEGER, teacher_name TEXT, exam_title TEXT, academic_year TEXT, term_name TEXT, form_level TEXT, subject_code TEXT, subject_name TEXT, duration_text TEXT, instructions_text TEXT, exam_format TEXT, topics_text TEXT, teacher_prompt TEXT, questions_json TEXT, total_marks INTEGER DEFAULT 100, marking_scheme_text TEXT, source_badge TEXT, status TEXT DEFAULT 'DRAFT', created_at TEXT)""")
    conn.commit()
def generate_exam_draft(sub_code, sub_name, form_lvl, exam_title, duration_txt, exam_fmt, num_q, topics_txt, teacher_prompt):
    rows = _tie_rows(sub_code, sub_name, form_lvl, topics_txt or sub_name)
    is_sw = any(k in sub_name.upper() for k in ('KISWAHILI','HISTORIA YA TANZANIA'))
    lang = 'Kiswahili' if is_sw else 'English'
    tctx = '\n'.join([str(r.get('main_competence'))+chr(124)+str(r.get('specific_competence')) for r in rows])
    pctx, has_b, has_e = _pdf_ctx(sub_name, topics_txt or sub_name)
    mix = "SOURCE RATIO: 50% Kapu Exams, 30% TIE Books, 20% AI." if (has_b or has_e) else "SOURCE RATIO: 60% AI + 40% TIE Syllabus."
    bdg = '📕 Kitabu TIE + 📝 Mitihani + 🧠 AI (50%/30%/20%)' if (has_b or has_e) else '🧠 60% Idea ya AI + 📚 40% Mtaala TIE'
    nq = 11 if ('CSEE' in exam_fmt or 'TAHOSA' in exam_fmt) else (10 if ('FTNA' in exam_fmt or 'ISESE' in exam_fmt) else max(1, min(20, int(num_q or 10))))
    pr = f"Generate a REAL print-ready {exam_title} paper strictly in {lang} ONLY for {form_lvl} {sub_name} ({sub_code}), Time: {duration_txt}. Format: {exam_fmt}. Topics: {topics_txt or 'Core TIE syllabus'}. Instructions: {teacher_prompt}. {mix} Syllabus: {tctx}. Docs: {pctx}. Write EXACTLY {nq} complete questions numbered 1 to {nq} with A-D/E options for MCQs, LIST A/B for Matching, and ANSWERS box. Return ONLY valid JSON with key questions: list of {nq} objects with keys q_no (int), section (str), q_text (str), marks (int)."
    qs = None
    for _ in range(2):
        res = _call_gemini_json(pr)
        cand = res.get('questions') if isinstance(res, dict) else None
        if isinstance(cand, list) and len(cand) >= min(3, nq): qs = cand; break
    if not qs: return [], 'ERR_AI_TIMEOUT'
    return [{'q_no': i+1, 'section': str(x.get('section') or '').strip(), 'q_text': str(x.get('q_text') or '').strip(), 'marks': max(1, int(x.get('marks') or 10))} for i, x in enumerate(qs[:nq])], bdg
def generate_marking_scheme_for_exam(sub_name, form_lvl, exam_title, questions_list):
    is_sw = any(k in str(sub_name).upper() for k in ('KISWAHILI','HISTORIA YA TANZANIA'))
    lang = 'Kiswahili' if is_sw else 'English'
    q_dump = '\n\n'.join([f"Question {x['q_no']} [{x['section']}] [EXACT MARKS = {x['marks']}]: {x['q_text']}" for x in questions_list])
    tot_m = sum(int(x.get('marks') or 0) for x in questions_list)
    pr = f"Write an official MARKING GUIDE strictly in {lang} ONLY for {form_lvl} {sub_name} ({exam_title}), Total = {tot_m} Marks, with Section A answer grids, Section B sub-marks per point summing to exact question marks, and Section C (Introduction, Main Body 6 points, Conclusion). Questions:\n{q_dump}\nReturn ONLY valid JSON with key marking_scheme: formatted text."
    res = _call_gemini_json(pr)
    if isinstance(res, dict) and res.get('marking_scheme'): return str(res['marking_scheme']).strip()
    return '\n\n'.join([f"QUESTION {x['q_no']} ({x['marks']} Marks): Model answer and breakdown = [{x['marks']} Marks]" for x in questions_list])
