import os
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from engine import offline, WORKFLOWS, CALENDAR
from agent import live
ROOT=Path(__file__).parent
load_dotenv(ROOT/'.env')
app=FastAPI(title='FlowGuard')
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
class Message(BaseModel):
    role: Literal['user','assistant']
    content: str=Field(min_length=1,max_length=12000)
class Chat(BaseModel):
    messages:list[Message]=Field(min_length=1,max_length=30)
    mode:Literal['demo','live']='demo'
@app.get('/')
def home(): return FileResponse(ROOT/'static'/'index.html')
@app.get('/api/config')
def config(): return {'live_available':bool(os.getenv('OPENAI_API_KEY')),'workflows':sum(w['enabled'] for w in WORKFLOWS),'calendar':CALENDAR['year']}
@app.post('/api/chat')
async def chat(req:Chat):
    history=[m.model_dump() for m in req.messages]
    if history[-1]['role']!='user': raise HTTPException(422,'Последнее сообщение должно быть от пользователя.')
    if req.mode=='demo': return offline(history)
    if not os.getenv('OPENAI_API_KEY'): raise HTTPException(400,'Добавьте OPENAI_API_KEY в .env и перезапустите сервер.')
    try: return await live(history)
    except ImportError: raise HTTPException(503,'Установите зависимости из requirements.txt.')
    except Exception as e:
        raise HTTPException(502,f'Ошибка модели ({type(e).__name__}). Проверьте ключ, модель и доступ к API.')
