import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()
DB_PATH = os.getenv('DB_PATH', 'data/conversations.db')
MODEL = os.getenv('OPENAI_MODEL', 'gpt-4o-mini')
MAX_HISTORY_MESSAGES = int(os.getenv('MAX_HISTORY_MESSAGES', '20'))
DISCLAIMER = 'Educational information only; not a diagnosis or prescription. For emergencies, seek immediate medical care.'
INSTRUCTIONS = ("You are a cautious medical information assistant, not a clinician. "
    "Maintain context from the supplied conversation. Ask focused follow-up questions when important details are missing. "
    "Offer possible explanations only with uncertainty, not definitive diagnoses. "
    "Do not prescribe drugs or provide personalized dosing. Explain general medication precautions only when asked. "
    "If the user describes potentially life-threatening symptoms, advise immediate emergency care; do not delay for follow-up questions. "
    "Do not assume missing medical history. Do not claim you can remember information that was not supplied. "
    "Keep replies clear and concise. Always remind users that this is educational information, not a diagnosis.")
app = FastAPI(title='AI Medical Assistant — Multi-turn API', version='2.0')

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None

class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    disclaimer: str = DISCLAIMER

class SymptomRequest(BaseModel):
    symptoms: str = Field(min_length=3, max_length=2000)

class Assessment(BaseModel):
    possible_conditions: list[str]
    follow_up_questions: list[str]
    general_treatment_information: list[str]
    medication_safety_considerations: list[str]
    when_to_seek_care: str
    disclaimer: str

@contextmanager
def db():
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()

def initialize_db():
    with db() as conn:
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY(conversation_id) REFERENCES conversations(id))')

initialize_db()

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def require_key():
    if not os.getenv('OPENAI_API_KEY'):
        raise HTTPException(status_code=503, detail='OPENAI_API_KEY not configured')

@app.get('/health')
def health():
    return {'status': 'ok'}

@app.post('/assess', response_model=Assessment)
def assess(request: SymptomRequest):
    require_key()
    try:
        response = OpenAI().responses.parse(
            model=MODEL,
            instructions=INSTRUCTIONS + ' Return the requested structured assessment.',
            input=f'User-reported symptoms: {request.symptoms}',
            text_format=Assessment,
        )
        if response.output_parsed is None:
            raise ValueError('No parsed response')
        return response.output_parsed
    except Exception as exc:
        raise HTTPException(status_code=502, detail='AI service request failed') from exc

@app.post('/chat', response_model=ChatResponse)
def chat(request: ChatRequest):
    require_key()
    conversation_id = request.conversation_id or str(uuid.uuid4())
    with db() as conn:
        existing = conn.execute('SELECT id FROM conversations WHERE id = ?', (conversation_id,)).fetchone()
        if request.conversation_id and not existing:
            raise HTTPException(status_code=404, detail='Conversation not found')
        rows = conn.execute('SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT ?', (conversation_id, MAX_HISTORY_MESSAGES)).fetchall()
        history = [dict(row) for row in reversed(rows)]
    # Recent-message window: all messages remain stored, but only recent ones are sent to the LLM.
    # For longer histories, add a carefully validated summary or retrieval layer later.
    try:
        response = OpenAI().responses.create(
            model=MODEL,
            instructions=INSTRUCTIONS,
            input=history + [{'role': 'user', 'content': request.message}],
        )
        reply = response.output_text.strip()
        if not reply:
            raise ValueError('Empty AI response')
    except Exception as exc:
        raise HTTPException(status_code=502, detail='AI service request failed') from exc
    with db() as conn:
        if not existing:
            conn.execute('INSERT INTO conversations(id,title,created_at) VALUES(?,?,?)', (conversation_id, request.message[:70], timestamp()))
        conn.execute('INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)', (conversation_id, 'user', request.message, timestamp()))
        conn.execute('INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)', (conversation_id, 'assistant', reply, timestamp()))
    return ChatResponse(conversation_id=conversation_id, reply=reply)

@app.get('/conversations')
def list_conversations():
    with db() as conn:
        rows = conn.execute('SELECT id, title, created_at FROM conversations ORDER BY created_at DESC').fetchall()
    return [dict(row) for row in rows]

@app.get('/conversations/{conversation_id}/messages')
def get_messages(conversation_id: str):
    with db() as conn:
        if not conn.execute('SELECT 1 FROM conversations WHERE id = ?', (conversation_id,)).fetchone():
            raise HTTPException(status_code=404, detail='Conversation not found')
        rows = conn.execute('SELECT role, content, created_at FROM messages WHERE conversation_id = ? ORDER BY id', (conversation_id,)).fetchall()
    return [dict(row) for row in rows]

@app.delete('/conversations/{conversation_id}', status_code=204)
def delete_conversation(conversation_id: str):
    with db() as conn:
        conn.execute('DELETE FROM messages WHERE conversation_id = ?', (conversation_id,))
        deleted = conn.execute('DELETE FROM conversations WHERE id = ?', (conversation_id,))
        if deleted.rowcount == 0:
            raise HTTPException(status_code=404, detail='Conversation not found')
