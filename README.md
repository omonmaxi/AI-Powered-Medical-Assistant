# AI-Powered Medical Assistant — Multi-turn

FastAPI + Streamlit + OpenAI + SQLite. Educational demo only; not for clinical use.

## Local run
1. `python -m venv .venv`
2. Activate: Windows PowerShell `.venv\Scripts\Activate.ps1` / macOS/Linux `source .venv/bin/activate`
3. `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and set `OPENAI_API_KEY`.
5. Terminal 1: `uvicorn main:app --reload`
6. Terminal 2: `streamlit run frontend.py`
7. API docs: http://localhost:8000/docs ; UI: http://localhost:8501

## Endpoints
- `GET /health`
- `POST /assess` — legacy single-turn structured response
- `POST /chat` — multi-turn, accepts `{ "message": "...", "conversation_id": null }` for a new chat; reuse returned `conversation_id` for subsequent turns
- `GET /conversations` — list chats
- `GET /conversations/{id}/messages` — load chat
- `DELETE /conversations/{id}` — delete chat

## Container build (backend)
`docker build -f Dockerfile.prod -t medical-assistant-api .`
`docker run --rm -p 8000:8000 --env-file .env -v medical-chat-data:/app/data medical-assistant-api`

## Deployment and security
This demo's SQLite file is local to the backend host. In Azure Container Apps, the container filesystem is ephemeral; attach a persistent Azure Files volume for SQLite with **one replica**, or preferably migrate conversation storage to managed PostgreSQL before production/multiple replicas. Streamlit Community Cloud must set `API_URL` in app secrets to the public FastAPI HTTPS base URL. The backend requires authentication and per-user ownership checks before exposing chat history publicly. As written, anyone who can reach the API can list/read/delete chats. **Do not deploy this demo publicly with real patient information.** Add encryption, consent, retention/deletion policies, audit controls, clinical safety testing, and appropriate regulatory/privacy review before real use.

Conversation memory uses the last `MAX_HISTORY_MESSAGES` stored messages; older messages remain in SQLite but are not automatically included in LLM context. Unlimited stored turns do not imply unlimited model context.
