"""Execute the twelve SQLite queries and emit a verified GitHub Markdown answer table."""
from __future__ import annotations
import json,sqlite3,re
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
queries=(ROOT/'sql/answers.sql').read_text()
sections=re.split(r'(?=^-- Q\d+:)',queries,flags=re.M)
sections=[s for s in sections if s.strip()]
assert len(sections)==12
cn=sqlite3.connect(ROOT/'data/processed/zippto.sqlite')
res=[]
for n, section in enumerate(sections,1):
    first,*rem=section.strip().splitlines()
    assert first.startswith(f'-- Q{n}:')
    q='\n'.join(rem).strip().rstrip(';')
    frame=pd.read_sql_query(q,cn)
    res.append({'question':n,'label':first.split(': ',1)[-1],'query':q+';', 'result':frame.to_dict('records')})
cn.close()
(ROOT/'data/processed/answers.json').write_text(json.dumps(res,indent=2,allow_nan=False))

def pretty(a):
    rows=a['result']
    # Compact but complete fields, with semicolons between fields/rows
    return ' | '.join(', '.join(f'{k}={v:,}' if isinstance(v,int) else f'{k}={v}' for k,v in item.items()) for item in rows)

lines=['# Zippto Night Owl - validated answer table','',
       '**Basis:** Delivered orders, one per order ID, after excluding tests; all hours in IST. Since launch = 28 Sep 2026 00:00 IST. Monetary amounts INR.','',
       '| # | Business question | Answer from SQLite | Exact query |','|---|---|---|---|']
for a in res:
    q=a['query'].replace('\n',' ').replace('|','\\|').replace('`','')
    answer=pretty(a).replace('|','\\|')
    lines.append(f"| {a['question']} | {a['label']} | {answer} | `{q}` |")
lines.extend(['','## Executable queries (readable, unminified)','',
              'These are the exact statements run against `data/processed/zippto.sqlite`.',''])
for a in res:
    lines.extend([f"### Q{a['question']} - {a['label']}",'', '```sql',a['query'],'```',''])
(ROOT/'reports/answers.md').write_text('\n'.join(lines))
print('\n'.join(f"Q{a['question']}: {pretty(a)}" for a in res))
