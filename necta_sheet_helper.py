import re
EX_NAMES = {'ftna':'FORM TWO NATIONAL ASSESSMENT (FTNA)','csee':'CERTIFICATE OF SECONDARY EDUCATION EXAMINATION (CSEE)','acsee':'ADVANCED CERTIFICATE OF SECONDARY EDUCATION EXAMINATION (ACSEE)','psle':'PRIMARY SCHOOL LEAVING EXAMINATION (PSLE)','sfna':'STANDARD FOUR NATIONAL ASSESSMENT (SFNA)'}
SUB_NAMES = {'CIV':'011 - CIVICS','HIST':'012 - HISTORY','GEO':'013 - GEOGRAPHY','HIST TZ':'060 - HISTORIA YA TANZANIA NA MAADILI','KISW':'021 - KISWAHILI','ENGL':'022 - ENGLISH LANGUAGE','PHY':'031 - PHYSICS','CHEM':'032 - CHEMISTRY','BIO':'033 - BIOLOGY','COMP':'037 - COMPUTER SCIENCE','B/MATH':'041 - BASIC MATHEMATICS','MATH':'043 - MATHEMATICS','B/STUDIES':'065 - BUSINESS STUDIES'}
def analyze_necta_sheet(rows, exam_type, exam_year, centre_no, fetched_title, school_name):
    et = str(exam_type or 'ftna').lower().strip()
    ex_title = f"{EX_NAMES.get(et, et.upper())} - {exam_year}"
    ft = str(fetched_title or '').upper()
    c_line = f"{str(centre_no).upper()} - {str(school_name or '').upper()}"
    ds = {k: {'M':0,'F':0,'T':0} for k in ('REG','SAT','ABS','I','II','III','IV','0')}
    sub_keys, sub_map, cands = [], {}, []
    for r in rows:
        sx = 'F' if str(r.get('sex','')).upper().startswith('F') else 'M'
        dv_raw = str(r.get('div','')).upper().strip()
        s_txt = str(r.get('subjects','')).strip()
        is_abs = (dv_raw in ('ABS','WITHHELD','NO-CA') or s_txt.upper() in ('ABS','WITHHELD','NO-CA'))
        dv = '0' if dv_raw in ('0','O','REFERRED','FLD','FAIL') else dv_raw
        ds['REG'][sx] += 1; ds['REG']['T'] += 1
        if is_abs: ds['ABS'][sx] += 1; ds['ABS']['T'] += 1
        else:
            ds['SAT'][sx] += 1; ds['SAT']['T'] += 1
            if dv in ds: ds[dv][sx] += 1; ds[dv]['T'] += 1
        g_dict = {}
        for sk, gr in re.findall(r"([A-Z/ ]+?)-'([A-F])'", s_txt.upper()):
            sk = sk.strip(); g_dict[sk] = gr
            if sk not in sub_map:
                sub_keys.append(sk)
                sub_map[sk] = {'key':sk,'label':SUB_NAMES.get(sk,sk),'REG':{'M':0,'F':0,'T':0},'SAT':{'M':0,'F':0,'T':0},'ABS':{'M':0,'F':0,'T':0},'A':{'M':0,'F':0,'T':0},'B':{'M':0,'F':0,'T':0},'C':{'M':0,'F':0,'T':0},'D':{'M':0,'F':0,'T':0},'F':{'M':0,'F':0,'T':0}}
            sub_map[sk]['REG'][sx] += 1; sub_map[sk]['REG']['T'] += 1
            sub_map[sk]['SAT'][sx] += 1; sub_map[sk]['SAT']['T'] += 1
            sub_map[sk][gr][sx] += 1; sub_map[sk][gr]['T'] += 1
        ag_n = int(r['aggt']) if str(r.get('aggt','')).isdigit() else 999
        st_lbl = 'ABS' if is_abs else ('PASSED' if dv in ('I','II','III','IV') else 'FAILED')
        cands.append({'cno':r['cno'],'name':r['name'],'sex':sx,'grades':g_dict,'aggt':r['aggt'],'ag_n':ag_n,'div':('ABS' if is_abs else dv),'status':st_lbl})
    sub_list = []
    for sk in sub_keys:
        sm = sub_map[sk]; sat_t = max(1, sm['SAT']['T'])
        ps = sm['A']['T']+sm['B']['T']+sm['C']['T']+sm['D']['T']
        pct = round((ps*100.0)/sat_t, 1) if sm['SAT']['T'] else 0.0
        gpa = round((sm['A']['T']*1+sm['B']['T']*2+sm['C']['T']*3+sm['D']['T']*4+sm['F']['T']*5)/float(sat_t), 4) if sm['SAT']['T'] else 5.0
        sm['PASS'], sm['PCT'], sm['GPA'] = ps, pct, f"{gpa:.4f}"
        sm['COMP'] = 'Grade A (Excellent)' if gpa<=1.5 else ('Grade B (Very Good)' if gpa<=2.5 else ('Grade C (Good)' if gpa<=3.5 else ('Grade D (Satisfactory)' if gpa<4.6 else 'Grade F (Fail)')))
        sub_list.append(sm)
    sat_all = max(1, ds['SAT']['T'])
    m_g = re.search(r'GPA\s*[:\-]?\s*([0-9]+\.[0-9]{4})', ft)
    if m_g: sch_gpa = float(m_g.group(1))
    else:
        c_ok = [c for c in cands if c['ag_n']<999]
        g_b7 = sum(c['ag_n'] for c in c_ok)/float(max(1,len(c_ok)*7)) if c_ok else 0.0
        g_dv = (ds['I']['T']*1+ds['II']['T']*2+ds['III']['T']*3+ds['IV']['T']*4+ds['0']['T']*5)/float(max(1,ds['SAT']['T'])) if ds['SAT']['T'] else 0.0
        sch_gpa = round((g_b7*0.721 + g_dv*0.279), 4) if c_ok else 0.0
    passed_t = ds['I']['T']+ds['II']['T']+ds['III']['T']+ds['IV']['T']
    ranked = sorted([c for c in cands if c['ag_n']<999], key=lambda x: x['ag_n'])
    for idx, c in enumerate(ranked, 1): c['pos'] = idx
    for c in cands: c.setdefault('pos', '-')
    return {'ex_title':ex_title, 'c_line':c_line, 'ds':ds, 'subs':sub_list, 'cands':cands, 'gpa':f"{sch_gpa:.4f}", 'passed':passed_t, 'failed':ds['0']['T'], 'pass_pct':round((passed_t*100.0)/sat_all,1) if ds['SAT']['T'] else 0.0}
