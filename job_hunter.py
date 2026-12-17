#!/usr/bin/env python3
"""Option C job hunter. Python 3.10+, standard library only.

Run: export JOB_BOARDS='verified_greenhouse_board_token,...'
     python3 job_hunter_option_c.py scan
     python3 job_hunter_option_c.py list
     python3 job_hunter_option_c.py approve JOB_ID
     python3 job_hunter_option_c.py reject JOB_ID
     python3 job_hunter_option_c.py notify

Configure SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASSWORD
for notification email. Schedule `scan` then `notify` at 08:00 Asia/Kolkata.
Does not submit applications. Approval is recorded locally; user completes
submission through the official application link.
"""
import argparse, csv, hashlib, html, json, os, re, smtplib, ssl
from pathlib import Path
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.request import Request, urlopen

BASE=Path(os.getenv('JOB_HUNTER_HOME',str(Path.home()/'.job_hunter')))
DB=BASE/'jobs.json'; OUT=BASE/'applications'
EMAIL='19bcs1407@gmail.com'
LOCATIONS=('gurgaon','gurugram','noida','bengaluru','bangalore','pune','hyderabad','chandigarh')
ROLES=('c++ developer','c developer','software engineer','software developer','associate developer','embedded software','adas engineer','automotive software','engineer')
SKILLS=('c++','c programming','python','adas','autonomous parking','gtest','google test','vector canape','carmaker','matlab','azure','mlops','typescript','sil testing')
PROFILE={
 'name':'Arshdeep Singh','experience':'3+ years','degree':'Bachelor of Engineering, Computer Science and Engineering, Chandigarh University (2019-2023)',
 'employer':'Bosch Global Software Technologies','position':'Software Engineer','start':'January 2024',
 'skills':['C++','C','Python','Microsoft Azure','Vector CANape','MATLAB','GitHub Copilot','Google Test (GTest)','CarMaker','TypeScript'],
 'work':['Developed sensor field-of-view improvements for ultrasonic-sensor parking scenarios.',
 'Contributed to Maneuver Steering Support feature development.',
 'Developed TypeScript visualization tools for vehicle feature analysis.',
 'Resolved bugs and performed root-cause analysis for autonomous parking software.',
 'Implemented unit tests using Google Test and executed SIL scenarios using CarMaker.',
 'Supported MLOps pipeline troubleshooting and implementation changes.',
 'Automated routine tasks and documented technical procedures.']}

def read_db():
 try:return json.loads(DB.read_text(encoding='utf-8'))
 except (FileNotFoundError,ValueError):return {}
def save_db(db):
 BASE.mkdir(parents=True,exist_ok=True)
 DB.write_text(json.dumps(db,indent=2,ensure_ascii=False),encoding='utf-8')
def strip_tags(s):return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',s or ''))).strip()
def fetch(board):
 req=Request(f'https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true',headers={'User-Agent':'PersonalJobAlerts/1.0'})
 with urlopen(req,timeout=25) as r:return json.load(r).get('jobs',[])
def assess(title,location,description):
 t=title.lower(); body=description.lower()
 if not any(x in location.lower() for x in LOCATIONS):return None
 if 'intern' in t or 'internship' in t:return None
 role_hits=[x for x in ROLES if x in t]
 if not role_hits:return None
 skill_hits=[x for x in SKILLS if x in body or x in t]
 score=5*len(role_hits)+2*len(skill_hits)
 flags=[]
 if re.search(r'\b(?:5|6|7|8|9|10)\+?\s*(?:years|yrs)\b',body):flags.append('Check experience requirement; may exceed 3 years')
 if not skill_hits:flags.append('No specific technical skill match detected')
 return score,skill_hits,flags

def prepare(row):
 OUT.mkdir(parents=True,exist_ok=True)
 d=OUT/row['id'];d.mkdir(exist_ok=True)
 focus=', '.join(row['skills']) if row['skills'] else 'C/C++ software development'
 resume=f'''# {PROFILE['name']} | Tailored Resume Draft\n\nTarget: {row['title']} at {row['company']}\n\n## Professional Summary\nSoftware Engineer with {PROFILE['experience']} of experience in automotive software, C/C++ development, testing and debugging. Relevant focus for this opportunity: {focus}.\n\n## Skills\n{', '.join(PROFILE['skills'])}\n\n## Experience\n**{PROFILE['position']} | {PROFILE['employer']} | {PROFILE['start']} - Present**\n'''
 for item in PROFILE['work']:resume+='- '+item+'\n'
 resume+='\n## Education\n'+PROFILE['degree']+'\n\n> Review against the original resume before using. No new credentials or outcomes have been added.\n'
 (d/'resume_draft.md').write_text(resume,encoding='utf-8')
 cover=f'''# Application Preparation: {row['title']}\n\nCompany: {row['company']}\nLocation: {row['location']}\nJob URL: {row['url']}\n\n## Suggested cover note\nDear Hiring Team,\n\nI am interested in the {row['title']} position. I have 3+ years of software engineering experience at Bosch Global Software Technologies, including C/C++ development, autonomous parking software, debugging, unit testing with Google Test, and SIL validation with CarMaker. I would welcome the opportunity to discuss how my experience could contribute to your team.\n\nSincerely,\nArshdeep Singh\n\n## Before submitting\n- Verify the posting is open and the experience requirement fits.\n- Confirm notice period, salary expectations, work authorization and other form answers yourself.\n- Review and export the resume draft to the format required by the employer.\n- Open the official job URL and submit manually after approval.\n- Record submission status separately.\n\nFlags: {', '.join(row['flags']) or 'None detected automatically'}\n'''
 (d/'application_notes.md').write_text(cover,encoding='utf-8')
 return str(d)
def scan():
 boards=[b.strip() for b in os.getenv('JOB_BOARDS','').split(',') if b.strip()]
 if not boards:raise SystemExit('Set JOB_BOARDS to verified Greenhouse board tokens before scanning.')
 db=read_db(); added=0
 for board in boards:
  try:jobs=fetch(board)
  except Exception as e:print(f'Warning: {board}: {e}');continue
  for job in jobs:
   title=job.get('title',''); location=(job.get('location') or {}).get('name','');url=job.get('absolute_url','')
   description=strip_tags(job.get('content',''))
   result=assess(title,location,description)
   if not url or result is None:continue
   ident=hashlib.sha256(url.encode()).hexdigest()[:12]
   if ident in db:continue
   score,skills,flags=result
   row={'id':ident,'company':board,'title':title,'location':location,'url':url,'score':score,'skills':skills,'flags':flags,'status':'pending_review','notified':False,'found_at':datetime.now(timezone.utc).isoformat()}
   db[ident]=row;prepare(row);added+=1
 save_db(db);print(f'Added {added} jobs to review queue.')
def listing():
 for row in sorted(read_db().values(),key=lambda x:x['score'],reverse=True):print(f"{row['id']} | {row['status']} | {row['score']} | {row['company']} | {row['title']} | {row['location']}\n  {row['url']}")
def change(ident,status):
 db=read_db()
 if ident not in db:raise SystemExit('Unknown job ID')
 db[ident]['status']=status;save_db(db);print(f'{ident}: {status}. No application was submitted.')
def notify():
 db=read_db();rows=sorted((r for r in db.values() if not r['notified']),key=lambda x:x['score'],reverse=True)[:20]
 if not rows:print('No new jobs to notify.');return
 host=os.getenv('SMTP_HOST');user=os.getenv('SMTP_USER');pw=os.getenv('SMTP_PASSWORD');port=int(os.getenv('SMTP_PORT','587'))
 if not all([host,user,pw]):raise SystemExit('Set SMTP_HOST, SMTP_USER, SMTP_PASSWORD. No email sent.')
 msg=EmailMessage();msg['Subject']=f'Job Hunter: {len(rows)} applications ready for review';msg['From']=user;msg['To']=EMAIL
 msg.set_content('Review required. Nothing has been submitted.\n\n'+'\n\n'.join(f"{r['title']} | {r['company']} | {r['location']}\nScore: {r['score']} (heuristic only) | ID: {r['id']}\n{r['url']}\nFlags: {', '.join(r['flags']) or 'None'}" for r in rows))
 if port==465:
  with smtplib.SMTP_SSL(host,port,context=ssl.create_default_context(),timeout=30) as s:s.login(user,pw);s.send_message(msg)
 else:
  with smtplib.SMTP(host,port,timeout=30) as s:s.starttls(context=ssl.create_default_context());s.login(user,pw);s.send_message(msg)
 for r in rows:db[r['id']]['notified']=True
 save_db(db);print(f'Sent {len(rows)} review notifications to {EMAIL}')
def main():
 p=argparse.ArgumentParser();p.add_argument('command',choices=['scan','list','approve','reject','notify']);p.add_argument('job_id',nargs='?');a=p.parse_args()
 if a.command=='scan':scan()
 elif a.command=='list':listing()
 elif a.command=='notify':notify()
 elif not a.job_id:p.error('job_id required')
 else:change(a.job_id,'approved_for_manual_submission' if a.command=='approve' else 'rejected')
if __name__=='__main__':main()
