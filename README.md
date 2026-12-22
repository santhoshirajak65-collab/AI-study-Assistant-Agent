# 🎓 AI Study Assistant Agent

An AI-powered personal learning assistant for college students, built with **Streamlit**, **LangGraph**,
**LangChain** and the **Groq API**. Six AI agents work through one LangGraph workflow:

| Agent | What it does |
|---|---|
| 📅 Study Planner | Daily/weekly schedules; more time for harder subjects and nearer exams |
| 📝 Notes Generator | Short, detailed and exam-oriented notes with examples |
| 💡 Doubt Solver | Step-by-step, beginner-friendly answers |
| 🎯 Quiz Generator | Easy/Medium/Hard MCQs, scoring, correct answers and explanations |
| 📚 Exam Preparation | 2/5/10-mark questions with answers, summaries, revision plans, weak topics |
| 📈 Progress Tracker | Task and quiz tracking, subject-wise charts, weak subjects, suggestions |

Study tasks, quiz scores and saved AI outputs are stored locally in a **SQLite** database
(`study_assistant.db`, created automatically).

---

## 1. Requirements

- Windows 10/11 (also works on macOS/Linux)
- **Python 3.10 or newer** - check with `python --version`
- A free **Groq API key**
- VS Code (recommended)

## 2. Get a Groq API key

1. Go to https://console.groq.com and sign up / log in.
2. Open **API Keys** (https://console.groq.com/keys) and click **Create API Key**.
3. Copy the key (it starts with `gsk_`). You will only see it once.

## 3. Install (Windows PowerShell)

Open the project folder in VS Code (`File > Open Folder`), open the terminal (**Ctrl + `**) and run:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell says *"running scripts is disabled"*, run this once and activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

## 4. Add your API key

Open the file **`.env`** and replace the placeholder:

```
GROQ_API_KEY=gsk_your_real_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

Save the file. The key stays on your computer: `.env` is listed in `.gitignore`, and the key is only
read by `agents/llm.py` - it is never put in the user interface or the source code.

## 5. Run the app

```powershell
streamlit run app.py
```

Your browser opens at http://localhost:8501. To stop the app press **Ctrl + C** in the terminal.
Next time you only need:

```powershell
.\venv\Scripts\Activate.ps1
streamlit run app.py
```

## 6. How to use it

1. **Dashboard** - overview, statistics and charts.
2. **Study Planner** - pick subjects, set difficulty and exam date for each, enter daily hours, generate and
   download your plan. Click *Add these sessions to my task tracker* to turn it into a checklist.
3. **Notes Generator** - choose a subject and topic, pick the note type, download the notes.
4. **Doubt Solver** - ask any question and choose how simple the explanation should be.
5. **Quiz Generator** - generate a quiz, answer the questions, submit, and see your score with explanations.
6. **Exam Preparation** - important questions with answers, topic summary, revision plan, and weak-topic analysis
   (needs at least one finished quiz).
7. **Progress Tracker** - manage study tasks, view charts, and get AI suggestions.
8. **Study History** - every saved AI output and quiz result.

## 7. Project structure

```
AI_Study_Assistant_Agent/
├── app.py                  Streamlit user interface
├── graph.py                LangGraph workflow (state, nodes, conditional routing, error handling)
├── agents/
│   ├── __init__.py         Registry of the six agents
│   ├── llm.py              ONE shared Groq LLM + API key validation
│   ├── common.py           Input validation, safe LLM calls, JSON parsing, result format
│   ├── study_planner.py
│   ├── notes_generator.py
│   ├── doubt_solver.py
│   ├── quiz_generator.py
│   ├── exam_preparation.py
│   └── progress_tracker.py
├── database/
│   ├── __init__.py
│   └── db_manager.py       SQLite tables and queries
├── requirements.txt
├── .env.example            Template for your private .env
├── .gitignore
└── README.md
```

### How the LangGraph workflow works

```
START -> router -> (conditional routing) -> study_planner | notes_generator | doubt_solver
                                           | quiz_generator | exam_preparation | progress_tracker -> END
                         \-> error_handler (unknown task / invalid input) -> END
```

The frontend calls `run_task("notes_generator", {...})`. The router checks the request, the conditional edge
picks the right agent node, the agent uses the shared LLM from `agents/llm.py`, and the result comes back
in a common format: `{"ok": True/False, "error": ..., ...data}`.

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognized | Reinstall Python from python.org and tick **Add Python to PATH**; reopen the terminal |
| `Activate.ps1 cannot be loaded` | Run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` |
| `streamlit` is not recognized | Activate the virtual environment first: `.\venv\Scripts\Activate.ps1` |
| `ModuleNotFoundError` | Activate `venv`, then run `pip install -r requirements.txt` again |
| "Groq API key missing" in the sidebar | Create `.env` from `.env.example`, paste the key, save, click **Reload API key** |
| "Groq rejected your API key" | Create a new key at console.groq.com/keys and update `.env` |
| "Groq rate limit reached" | Wait about a minute (free tier limits) and try again |
| "The selected Groq model is not available" | Set `GROQ_MODEL` in `.env` to a current model from console.groq.com/docs/models |
| "Could not reach Groq" | Check your internet connection, VPN or firewall |
| Quiz says "could not create valid questions" | Click **Generate Quiz** again - the AI occasionally returns malformed output |
| Port 8501 already in use | `streamlit run app.py --server.port 8502` |
| Want a fresh start | Stop the app and delete `study_assistant.db` |

## 9. Notes

- Free Groq plans have usage limits; very long requests (e.g. detailed 10-mark answers) can take 10-30 seconds.
- AI answers can contain mistakes - always verify important facts with your textbook or teacher.
