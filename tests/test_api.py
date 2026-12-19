from fastapi.testclient import TestClient
from app import app
client=TestClient(app)
def test_home(): assert client.get('/').status_code==200

def test_demo():
    r=client.post('/api/chat',json={'messages':[{'role':'user','content':'Проверь 2027-05-01 — 2027-05-04'}]})
    assert r.status_code==200 and r.json()['trace'][0]['result']['runs']==13

def test_live_without_key(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    r=client.post('/api/chat',json={'mode':'live','messages':[{'role':'user','content':'Привет'}]})
    assert r.status_code==400

def test_last_role():
    assert client.post('/api/chat',json={'messages':[{'role':'assistant','content':'x'}]}).status_code==422
