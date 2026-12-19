import pytest
from engine import audit, plan, search, offline, days

def test_audit_may():
    a=audit('2027-05-01','2027-05-04')
    assert (a['nonworking_days'],a['processes'],a['runs'],a['needs_review'])==(4,5,13,5)
    assert not any(r['id']=='WF-07' for r in a['rows'])

def test_plan_dates():
    p=plan('2027-05-01','2027-05-04')['actions']
    finance=next(x for x in p if x['id']=='WF-01')
    assert finance['target_date']=='2027-04-30' and len(finance['original_dates'])==2
    assert next(x for x in p if x['id']=='WF-03')['target_date']=='2027-05-05'
    assert next(x for x in p if x['id']=='WF-04')['target_date'] is None

def test_no_invented_boundary():
    p=plan('2027-01-01','2027-01-08')['actions']
    assert next(x for x in p if x['id']=='WF-01')['target_date'] is None

def test_workday(): assert audit('2027-05-05','2027-05-05')['runs']==0

@pytest.mark.parametrize('a,b',[('2027-05-04','2027-05-01'),('2026-01-01','2026-01-01'),('2027-01-01','2027-12-01'),('2027-02-30','2027-03-01')])
def test_invalid(a,b):
    with pytest.raises(ValueError): days(a,b)

def test_rag():
    assert search('резервное копирование')[0]['id']=='KB-01'
    assert search('абракадабраxyz')==[]

def test_followup():
    r=offline([{'role':'user','content':'Проверь 2027-05-01 — 2027-05-04'},{'role':'assistant','content':'готово'},{'role':'user','content':'Составь план'}])
    assert r['mode']=='demo' and [t['tool'] for t in r['trace']]==['audit_schedule','search_policy','make_plan']
    assert '2027-04-30' in r['answer']

def test_ask_dates():
    assert not offline([{'role':'user','content':'Проверь расписания'}])['trace']
