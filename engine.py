"""Deterministic tools shared by live and offline modes."""
import json, re, math
from datetime import date, timedelta
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).parent

def load(name):
    return json.loads((ROOT/'data'/name).read_text(encoding='utf-8'))

WORKFLOWS=load('workflows.json'); CALENDAR=load('calendar.json'); KNOWLEDGE=load('knowledge.json')
POLICIES={'move_before':'Перенести до','move_after':'Перенести после','skip':'Пропустить','keep':'Оставить'}

def days(start,end):
    a,b=date.fromisoformat(start),date.fromisoformat(end)
    if a>b: raise ValueError('Дата начала позже даты окончания.')
    if a.year!=2027 or b.year!=2027: raise ValueError('Учебный календарь покрывает только 2027 год.')
    if (b-a).days>90: raise ValueError('Выберите диапазон не более 91 дня.')
    return [a+timedelta(days=i) for i in range((b-a).days+1)]

def holiday(d):
    return next((h for h in CALENDAR['holidays'] if h['start']<=d.isoformat()<=h['end']),None)

def nonworking(d): return d.weekday()>=5 or holiday(d) is not None

def scheduled(w,d):
    return w['enabled'] and (w['schedule']=='daily' or w['schedule']=='weekdays' and d.weekday()<5 or w['schedule']=='monday' and d.weekday()==0 or w['schedule']=='friday' and d.weekday()==4)

def audit(start,end):
    ds=days(start,end); rows=[]
    for w in WORKFLOWS:
        hits=[d.isoformat() for d in ds if nonworking(d) and scheduled(w,d)]
        if hits: rows.append({**w,'dates':hits,'count':len(hits),'action':POLICIES[w['policy']]})
    rows.sort(key=lambda r:({'high':0,'medium':1,'low':2}[r['criticality']],r['id']))
    return {'start':start,'end':end,'nonworking_days':sum(map(nonworking,ds)),'processes':len(rows),'runs':sum(r['count'] for r in rows),'needs_review':sum(r['count'] for r in rows if r['policy']!='keep'),'rows':rows,'notice':CALENDAR['notice']}

def adjacent(d,step):
    d+=timedelta(days=step)
    while nonworking(d): d+=timedelta(days=step)
    return d.isoformat() if d.year==2027 else None

def plan(start,end):
    a=audit(start,end); result=[]
    for r in a['rows']:
        targets={}
        for s in r['dates']:
            d=date.fromisoformat(s); p=r['policy']
            target=adjacent(d,-1) if p=='move_before' else adjacent(d,1) if p=='move_after' else s if p=='keep' else None
            targets.setdefault(target,[]).append(s)
        for target, originals in targets.items():
            result.append({'id':r['id'],'name':r['name'],'owner':r['owner'],'action':r['action'],'policy':r['policy'],'original_dates':originals,'target_date':target,'status':'Контроль дежурным' if r['policy']=='keep' else 'Нужно согласование','note':'Дата вне покрытия календаря; уточнить вручную' if target is None and r['policy'].startswith('move') else 'Объединение запусков согласовать' if len(originals)>1 and r['policy'].startswith('move') else ''})
    return {'start':start,'end':end,'actions':result,'notice':'Предложения, не выполненные изменения.'}

def tokens(s):
    return [w[:5] if len(w)>5 and w.isalpha() else w for w in re.findall(r'[\w]+',s.lower().replace('ё','е')) if len(w)>2]

def search(query,limit=3):
    q=Counter(tokens(query)); docs=[Counter(tokens(d['title']+' '+d['text'])) for d in KNOWLEDGE]
    scores=[]
    for d,counts in zip(KNOWLEDGE,docs):
        score=sum(min(n,counts[t])*math.log(1+len(docs)/(1+sum(t in x for x in docs))) for t,n in q.items())
        if score>0: scores.append((score,d))
    return [{**d,'score':round(s,2)} for s,d in sorted(scores,key=lambda x:(-x[0],x[1]['id']))[:max(1,min(limit,6))]]

ISO=re.compile(r'\b\d{4}-\d{2}-\d{2}\b')
def extract_range(history):
    for message in reversed(history):
        if message['role']!='user': continue
        dates=ISO.findall(message['content'])
        if dates: return (dates[0],dates[1] if len(dates)>1 else dates[0])
    return None

def offline(history):
    """Explicit scripted demo, not an LLM or a ReAct agent."""
    q=history[-1]['content']; lower=q.lower(); period=extract_range(history); trace=[]
    def call(name,fn,*args):
        out=fn(*args); trace.append({'tool':name,'args':list(args),'result':out}); return out
    want_plan=any(x in lower for x in ('план','перенес','перенос','согласован'))
    want_audit=any(x in lower for x in ('проверь','аудит','конфликт','запуск','расписан','праздник'))
    try:
        if period and (want_plan or want_audit or ISO.search(q)):
            a=call('audit_schedule',audit,*period)
            docs=call('search_policy',search,' '.join(r['policy']+' '+r['name'] for r in a['rows'])+' согласование')
            answer=f"Период: {a['start']} — {a['end']}. Нерабочих дней: {a['nonworking_days']}. Совпадений с расписанием: {a['runs']} запусков в {a['processes']} процессах. Из них {a['needs_review']} требуют решения; остальные можно оставить под контролем.\n\n"
            answer+='\n'.join(f"• {r['name']} — {r['count']} запусков; {r['action'].lower()}." for r in a['rows']) or 'Совпадений нет.'
            if want_plan:
                p=call('make_plan',plan,*period); answer+='\n\nПредлагаемый план:\n'+'\n'.join(f"• {r['name']}: {r['action']}; {', '.join(r['original_dates'])} → {r['target_date'] or ('пропуск' if r['policy']=='skip' else 'уточнить дату')}. {r['status']}. {r['note']}" for r in p['actions'] if r['policy']!='keep')
            answer+='\n\n'+('Регламенты: '+', '.join('['+d['id']+'] '+d['title'] for d in docs)+'. ' if docs else '')+'Календарь учебный. Изменения не выполнялись.'
        elif want_audit and not period:
            answer='Укажите период в формате YYYY-MM-DD — YYYY-MM-DD, например 2027-05-01 — 2027-05-04.'
        elif want_plan and not period:
            answer='Для плана нужен диапазон дат. Например 2027-05-01 — 2027-05-04.'
        else:
            docs=call('search_policy',search,q)
            answer='\n\n'.join(f"[{d['id']}] {d['title']}\n{d['text']}" for d in docs) if docs else 'В учебной базе не найдено подходящего регламента. Попробуйте запросить резервное копирование, сверку или согласование.'
    except ValueError as e: answer=str(e)
    return {'answer':answer,'trace':trace,'mode':'demo'}
