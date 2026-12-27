import os,re,openpyxl,app
from datetime import datetime
def norm_n(s): return ' '.join(re.sub(r'[^A-Z ]',' ',str(s or '').upper()).split())
SUB_CODES={'MAT':'043','KIS':'021','ENG':'022','BUS':'060','HTM':'065','GEO':'013','CIV':'011','CHE':'032','PHY':'031','BIO':'033','HIS':'012','COP':'037'}
EXAM_OFFSETS=[(3,'Term I','MONTHLY TEST 1'),(4,'Term I','MONTHLY TEST 2'),(5,'Term I','MONTHLY TEST 3'),(6,'Term I','MIDTERM TEST'),(7,'Term I','MONTHLY TEST 4'),(8,'Term I','MONTHLY TEST 5'),(11,'Term I','TERMINAL EXAM'),(15,'Term II','MONTHLY TEST 1'),(16,'Term II','MONTHLY TEST 2'),(17,'Term II','MONTHLY TEST 3'),(18,'Term II','MIDTERM TEST'),(19,'Term II','MONTHLY TEST 4'),(20,'Term II','MONTHLY TEST 5'),(23,'Term II','ANNUAL EXAM')]
COHORT_MAP={('4',0):('Form One',2026),('1',0):('Form One',2025),('1',1):('Form Two',2026),('2',1):('Form Two',2025),('2',2):('Form Three',2026),('3',2):('Form Three',2025),('3',3):('Form Four',2026)}
def extract_all():
  d=os.path.expanduser('~/Desktop/mfumo2026')
  files=[os.path.join(d,f) for f in ('1KIBUNGOJUU RESULT 2026LIVE.xlsx','KIBUNGOJUU RESULT 2026LIVE.xlsx') if os.path.exists(os.path.join(d,f))]
  names={k:{} for k in ('1','2','3','4')}; marks={}
  cols={'4':(3,7,8,9,10),'3':(25,29,30,31,32),'2':(47,51,52,53,54),'1':(69,73,74,75,76)}
  for fp in files:
    wb=openpyxl.load_workbook(fp,data_only=True,read_only=True)
    for sh in ('STUDENT2025','STUDENT2026'):
      if sh not in wb.sheetnames: continue
      for r in list(wb[sh].iter_rows(values_only=True))[4:]:
        for cid,(ci,f1,f2,f3,ff) in cols.items():
          if len(r)>ff and r[ci] and str(r[ci]).strip().upper().startswith('S'):
            fn=norm_n(r[ff]) or norm_n(str(r[f1] or '')+' '+str(r[f2] or '')+' '+str(r[f3] or ''))
            if len(fn.split())>=2: names[cid][str(r[ci]).strip().upper()]=fn
    for sh in wb.sheetnames:
      if len(sh)!=4 or sh[:3] not in SUB_CODES or sh[3] not in names: continue
      cid=sh[3]; scd=SUB_CODES[sh[:3]]
      for r in list(wb[sh].iter_rows(values_only=True))[8:]:
        if not r or not r[1]: continue
        fn=names[cid].get(str(r[1]).strip().upper(),'')
        if not fn: continue
        for bi in range(4):
          if (cid,bi) not in COHORT_MAP: continue
          fl,yr=COHORT_MAP[(cid,bi)]; base=1+bi*26
          for off,tm,exm in EXAM_OFFSETS:
            idx=base+off
            if idx>=len(r) or r[idx] is None: continue
            raw=str(r[idx]).strip().upper()
            if raw in ('','-','NOT REG','SAVED','NONE'): continue
            try: val=-1.0 if raw=='X' else float(raw)
            except Exception: val=None
            if val is not None and (val==-1.0 or 0<=val<=100): marks[(fn,fl,yr,tm,exm,scd)]=val
  return marks
def save_and_import():
  marks=extract_all(); c=app.get_db()
  st_map={norm_n(r[1]):(r[0],r[2]) for r in c.execute('SELECT id,full_name,form_level FROM students WHERE school_id=1')}
  sub_by_cd={str(r[1]).strip():r[0] for r in c.execute('SELECT id,code FROM subjects WHERE school_id=1')}
  wb_out=openpyxl.Workbook(); wb_out.remove(wb_out.active); sheets={}; audit=set(); ins=0; upd=0
  for (fn,fl,yr,tm,exm,scd),val in sorted(marks.items()):
    sh_n=f'{fl} {yr}'[:31]
    if sh_n not in sheets: sheets[sh_n]=wb_out.create_sheet(sh_n); sheets[sh_n].append(['FULL NAME','FORM','YEAR','TERM','EXAM','SUBJECT_CODE','SCORE'])
    sheets[sh_n].append([fn,fl,yr,tm,exm,scd,'X' if val==-1.0 else val])
    st_hit=st_map.get(fn); audit.add((fn,fl,yr,'MATCHED_100%' if st_hit else 'NOT_IN_DB_STUDENTS'))
    nxt_fl={'Form One':'Form Two','Form Two':'Form Three','Form Three':'Form Four'}
    if not st_hit or not ((yr==2026 and st_hit[1]==fl) or (yr==2025 and st_hit[1]==nxt_fl.get(fl))): continue
    sid_db=st_hit[0]; eff_cd='041' if (scd=='043' and fl=='Form Four' and '041' in sub_by_cd) else scd
    sub_id=sub_by_cd.get(eff_cd)
    if not sub_id: continue
    ex_r=c.execute('SELECT id FROM school_exams WHERE school_id=1 AND UPPER(exam_name)=? AND form_level=? AND term=? AND CAST(exam_year AS TEXT)=?',(exm.upper(),fl,tm,str(yr))).fetchone()
    if ex_r: ex_id=ex_r[0]
    else: cat='ANNUAL' if 'ANNUAL' in exm else ('TERMINAL' if 'TERMINAL' in exm else ('MIDTERM' if 'MIDTERM' in exm else 'MONTHLY')); ex_id=c.execute('INSERT INTO school_exams(school_id,exam_name,exam_category,form_level,term,exam_year,status) VALUES(1,?,?,?,?,?,?)',(exm,cat,fl,tm,str(yr),'ACTIVE')).lastrowid
    gr,pts=('X',0) if val==-1.0 else app.calc_necta_grade(val)
    mk_r=c.execute('SELECT id FROM exam_marks WHERE school_id=1 AND exam_id=? AND student_id=? AND subject_id=?',(ex_id,sid_db,sub_id)).fetchone()
    if mk_r: c.execute('UPDATE exam_marks SET score=?,grade=?,points=? WHERE id=?',(val,gr,pts,mk_r[0])); upd+=1
    else: c.execute('INSERT INTO exam_marks(school_id,exam_id,student_id,subject_id,score,grade,points,entered_by) VALUES(1,?,?,?,?,?,?,?)',(ex_id,sid_db,sub_id,val,gr,pts,'EXCEL_2026_IMPORT')); ins+=1
  sh_a=wb_out.create_sheet('UHAKIKI_MAJINA'); sh_a.append(['FULL NAME (3 NAMES)','FORM','YEAR','STATUS'])
  for row_a in sorted(audit): sh_a.append(list(row_a))
  out_p=os.path.join(os.path.expanduser('~/Desktop/mfumo2026'),'KIBUNGO_CLEAN_MARKS_2025_2026.xlsx'); wb_out.save(out_p); c.commit(); c.close()
  print(f'DONE! Excel={out_p} | TotalExtracted={len(marks)} | Inserted={ins} | Updated={upd}')
if __name__=='__main__': save_and_import()
