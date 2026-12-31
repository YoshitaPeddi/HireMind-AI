# HireMind AI

A Windows interview practice studio with a local language model, repeatable coding tests and a saved study history. The default setup runs on localhost without paid APIs.

## Start on Windows

1. Install [Python 3.12](https://www.python.org/downloads/release/python-31210/) for 64-bit Windows with the Python launcher enabled.
2. On GitHub choose **Code → Download ZIP**. Extract the ZIP and open the folder containing `start.bat`.
3. Choose a mode below. The first run needs internet access to install packages. You do not need a GitHub account, Hugging Face token, Docker, Railway or a paid API key.

**Quick practice**

Double-click **start.bat**. Keep the console open. The app opens at http://127.0.0.1:8765. Press Ctrl+C in the console to stop it. If that port is busy, stop the other instance first.

**Offline AI**

Run **install-ai.bat** once for local AI (about 1.12 GB for the model plus packages). This downloads the official [Qwen2.5 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) Q4_K_M file and verifies its SHA-256. The model and virtual environment are excluded from the source package. Without AI installed, all six tracks still work with deterministic scoring.

After installation, reopen **start.bat** and check **Use AI feedback** when setting up an interview. If the model download is interrupted, rerun **install-ai.bat**. Model generation speed varies by processor.

## Quick verification

From PowerShell in the extracted folder, after the first launch:

```powershell
.\.venv\Scripts\python.exe test_engine.py
.\.venv\Scripts\python.exe test_flow.py
# Optional after install-ai.bat
.\.venv\Scripts\python.exe test_local_ai.py
```

The first two commands check the app without model weights. The last runs an interview on synthetic data. To verify the web server, visit [the health endpoint](http://127.0.0.1:8765/health) while the app is running and look for `{"status":"ready"}`.

## Linux or macOS

These commands require Python 3.12 and SQLite with loadable extension support. The Windows setup is the tested path.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

For optional AI on other systems, install a compatible llama-cpp-python build in the environment and run `python install_model.py` before restarting the app. Hardware support varies.

## Demo in three minutes

1. Open Profile and create a local account to retain your guest history. Choose a preferred track.
2. Start Python. Paste a short project description and a job description, or upload a selectable-text résumé PDF. The reader uses the first four pages, up to 3 MB.
3. Select **Use AI feedback** to run Qwen locally. With no text supplied, the question bank is used directly. On CPU allow extra time for each model call. Leave AI unchecked for fast keyword practice.
4. Submit a partial answer and review the follow-up. Leave the session, refresh and resume through History. Finish to see the transcript, per-answer feedback, study references and suggested practice. Use Print / Save PDF to export.
5. Try Python Lab. For the first task complete the return line with words[::-1] and run tests. SQL Lab compares results against two in-memory datasets.
6. Check Profile for per-track averages. Compare results within the same scoring mode. Keyword percentages count term matches, not factual correctness. Model feedback is approximate and should not be used for hiring decisions.

## Behind the interface

- Plain JavaScript, CSS and HTML call FastAPI. The API explorer is at /docs. GET /health checks database access.
- The LangGraph turn workflow routes coding tasks to deterministic tests. Other turns retrieve two study notes, evaluate the answer, optionally insert one follow-up and produce a final plan. Planning, evaluation and coaching use separate prompts on one shared CPU model. The model is lazy-loaded and inference is serialized. The app never executes model-generated commands.
- The study corpus consists of question-bank reference notes. Retrieval uses normalized hashed word vectors, 256 dimensions, with cosine search in sqlite-vec or pgvector. This is lexical retrieval, so synonyms can be missed.
- SQLAlchemy stores members, login sessions, interview state and reference vectors. Argon2 hashes passwords. Login cookies are HTTP-only. Updates check the interview owner and expected question number. The default SQLite file is practice.sqlite3. Older unowned v1 sessions remain in the legacy table and are not exposed to new accounts.
- Python Lab interprets a small, allowlisted expression subset via the syntax tree. No arbitrary Python, imports or filesystem operations. SQL uses a separate in-memory database with a statement budget and restricted functions.
- Voice interview mode reads the question and submits the recognized text after a pause. Use Chrome and allow microphone access. Browser speech recognition may send audio to the browser provider. Use typed answers for fully offline practice. Playback synthesizes the transcript, not a recording of your original voice.

## Privacy and deployment

Designed for trusted local use. Use only trusted PDFs. Answers and transcripts are stored in plaintext in the database. Use History to delete an interview. Guest access is tied to the browser cookie. Register before switching browsers or signing in to another account. There is no email recovery. Account isolation does not protect against someone with filesystem access.

For PostgreSQL set DATABASE_URL in a local .env file to a database that supports the vector extension. The app role needs permission to create tables and enable vector on first run. Switching databases does not migrate existing data.

Optional Docker Compose starts PostgreSQL with pgvector and the web app. Put a long random alphanumeric POSTGRES_PASSWORD in .env, then run docker compose up --build. Compose uses port 8765 and excludes the local model. Stop the Windows launcher first. Before any public deployment, add HTTPS, secure cookies, restricted hosts, rate limits, request size caps, monitoring and database backups. No hosting account is required locally.

## Tests

From the project folder use .venv\Scripts\python.exe followed by a test filename.

| Test | Scope |
|---|---|
| test_engine.py | Query restrictions, ranking and mocked evaluation |
| test_flow.py | SQLite, account isolation, stale requests and simulated AI |
| test_flow.py --pg | Same checks with an isolated PostgreSQL server (optional pgserver 0.1.4) |
| test_browser.py | Chrome flows including sign-in, history, coding and simulated voice (requires Playwright) |
| test_local_ai.py | Real Qwen planning, one graded answer and final coaching with sample data |

The GitHub Actions workflow runs unit, API and syntax checks and a Docker build on push or pull request. The original terminal practice exercise is in practice_cli.py. Running python main.py starts the web app.
