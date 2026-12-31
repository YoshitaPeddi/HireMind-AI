# HireMind AI

Practice interviews on your own computer. No paid API, hosting or subscription is required.

## Start on Windows

1. Install Python 3.12 x64. Download the GitHub ZIP and extract it.
2. Run **start.bat** for fast keyword practice and coding tests. Open http://127.0.0.1:8765 if needed.
3. For AI, run **install-ai.bat** once with internet access, then restart **start.bat**. Choose Use AI feedback. Model files total about 1.22 GB plus packages. CPU inference may take a minute per turn.
4. Try Python with a short project description. Submit answers, resume in History and inspect Agent activity and Study references in the report.

On other platforms use a Python 3.12 virtual environment, pip install -r requirements.txt and python main.py. SQLite needs extension support. For AI install a compatible llama-cpp-python wheel plus extras.txt and run install_model.py and install_extras.py. Hardware compatibility varies. Windows is the tested desktop path.

## How it works

- FastAPI, SQLAlchemy, Argon2 and SQLite or PostgreSQL. React powers the dashboard, history and reports. The interview room and profile use plain JavaScript. The bundle is included. To rebuild use npm install then npm run build.
- LangGraph routes a turn through retrieval, Qwen tool selection, evaluation, critique with at most one retry, an interviewer and a final coach. Roles share Qwen2.5 1.5B Instruct Q4_K_M. Read-only tools search notes, read the rubric or recall a previous score. Profile history prioritizes weak and unseen topics.
- SQLite LangGraph checkpoints are compressed inside the app database for unfinished sessions. The API saves progress atomically and removes checkpoints on completion or deletion.
- 40 theory questions and six coding challenges. MiniLM from sentence-transformers/all-MiniLM-L6-v2 runs via ONNX with mean pooling and 384-dimensional normalized vectors. Overlapping passages are reranked by 70% dense similarity and 30% lexical relevance. The small dense index lives in memory. Fallback uses lexical and hashed database search. Scores are approximate practice feedback, unsuitable for hiring decisions.
- Offline Whisper transcribes short English microphone turns locally after a pause. Browser voice mode may send audio to the browser provider. Optional LiveKit rooms use WebRTC and Whisper. Playback synthesizes the transcript.
- Python Lab supports a limited expression subset, SQL Lab uses isolated sample data. Use trusted PDFs only. Answers, checkpoints and transcripts are stored locally in plaintext. Designed for trusted local use.

## Optional services

No external services are enabled by default. For a private worker install services.txt, set HIREMIND_REDIS to a private Redis URL in the environment and run celery -A jobs:queue worker --pool=solo. The API waits for the worker result. Alternatively set POSTGRES_PASSWORD in .env to a long alphanumeric string and run docker compose up --build for PostgreSQL, Redis and Celery in basic mode. The container excludes model weights.

For self-hosted Langfuse tracing install services.txt and configure HIREMIND_LANGFUSE_URL, LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY. Local node timings work without it. For optional self-hosted LiveKit set LIVEKIT_URL, LIVEKIT_API_KEY and LIVEKIT_API_SECRET for a private server before starting. Keep secrets in .env. Never expose a development server publicly.

## Verify

Run each command in the project virtual environment.

    python test_engine.py
    python test_flow.py
    python test_agents.py
    python test_rag.py

The 12-query retrieval benchmark reports Recall@3 and MRR@3. Optional checks include test_local_ai.py after model installation, test_browser.py with Playwright and Chrome, and test_flow.py --pg with pgserver. Set TEST_AUDIO to a synthetic WAV with trailing silence to test browser microphone input. Set HIREMIND_REDIS for the real Celery worker test.
