"""
AI Study Assistant Agent - Streamlit frontend.

Run with:  streamlit run app.py
All AI work goes through the LangGraph workflow (graph.run_task).
"""
import time
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from agents.common import DIFFICULTY_LEVELS, SUBJECTS
from agents.doubt_solver import LEVELS
from agents.llm import config_error, is_configured, reset_llm
from agents.notes_generator import NOTE_TYPES
from database import db_manager as db
from graph import run_task

st.set_page_config(page_title="AI Study Assistant Agent", page_icon="🎓", layout="wide")

CUSTOM_CSS = """
<style>
.hero {background: linear-gradient(135deg,#4f46e5 0%,#7c3aed 55%,#db2777 100%);
       padding: 1.5rem 2rem; border-radius: 18px; margin-bottom: 1.2rem;}
.hero h1 {color:#ffffff; margin:0; font-size:2rem;}
.hero p {color:#f1f5f9; margin:.3rem 0 0 0; font-size:1.02rem;}
.card {background:#ffffff; border:1px solid #e5e7eb; border-left:6px solid #6366f1;
       border-radius:14px; padding:1rem 1.2rem; margin-bottom:.6rem;
       box-shadow:0 2px 8px rgba(0,0,0,.06); min-height:115px;}
.card h4 {margin:0 0 .3rem 0; color:#1e1b4b;}
.card p {margin:0; color:#475569; font-size:.92rem;}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

PAGES = {
    "🏠 Dashboard": "dashboard",
    "📅 Study Planner": "planner",
    "📝 Notes Generator": "notes",
    "💡 Doubt Solver": "doubt",
    "🎯 Quiz Generator": "quiz",
    "📚 Exam Preparation": "exam",
    "📈 Progress Tracker": "progress",
    "🗂️ Study History": "history",
}

AGENT_CARDS = [
    ("📅 Study Planner", "Daily and weekly schedules that put more time on difficult subjects."),
    ("📝 Notes Generator", "Short, detailed and exam-oriented notes with examples."),
    ("💡 Doubt Solver", "Step-by-step, beginner-friendly answers to any academic question."),
    ("🎯 Quiz Generator", "Interactive MCQ quizzes with scores and explanations."),
    ("📚 Exam Preparation", "2, 5 and 10-mark questions, summaries and revision plans."),
    ("📈 Progress Tracker", "Track tasks and scores, find weak subjects, get advice."),
]


# ============================================================== helpers
def page_header(icon, title, subtitle):
    st.markdown(
        f'<div class="hero"><h1>{icon} {title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def subject_picker(key, label="Subject"):
    choice = st.selectbox(label, SUBJECTS, key=f"{key}_subject")
    if choice == "Other":
        return st.text_input("Enter your subject", key=f"{key}_custom").strip()
    return choice


def call_agent(task, inputs, message="The AI agent is working..."):
    """Run a task through the LangGraph workflow; show an error if it fails."""
    with st.spinner(message):
        result = run_task(task, inputs)
    if not result.get("ok"):
        st.error(result.get("error") or "Something went wrong. Please try again.")
        return None
    return result


def save_history(agent, subject, topic, title, content):
    try:
        db.add_history(agent, subject, topic, title, content)
    except Exception as exc:
        st.warning(f"Could not save to history: {exc}")


def download_buttons(content, base_name, key):
    c1, c2, _ = st.columns([1, 1, 3])
    c1.download_button("⬇️ Download (.md)", content, f"{base_name}.md", "text/markdown", key=f"{key}_md")
    c2.download_button("⬇️ Download (.txt)", content, f"{base_name}.txt", "text/plain", key=f"{key}_txt")


def safe_filename(text):
    cleaned = "".join(c if c.isalnum() else "_" for c in text.strip().lower())
    return cleaned.strip("_")[:50] or "study_material"


def go_to(page_label):
    st.session_state["nav"] = page_label


def load_data():
    try:
        return db.get_tasks(), db.get_quiz_history()
    except Exception as exc:
        st.error(f"Database error: {exc}")
        return [], []


# ============================================================== pages
def dashboard_page():
    page_header("🎓", "AI Study Assistant Agent",
                "Your personal AI-powered learning companion: plan, learn, practise and track.")
    try:
        stats = db.get_stats()
    except Exception as exc:
        st.error(f"Database error: {exc}")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("✅ Tasks completed", f"{stats['completed_tasks']}/{stats['total_tasks']}")
    c2.metric("🎯 Quizzes taken", stats["quizzes_taken"])
    c3.metric("📊 Average quiz score", f"{stats['average_score']}%")
    c4.metric("🗂️ Saved AI outputs", stats["history_items"])

    st.markdown("### 🚀 Your six AI agents")
    for row in (AGENT_CARDS[:3], AGENT_CARDS[3:]):
        cols = st.columns(3)
        for col, (title, text) in zip(cols, row):
            with col:
                st.markdown(f'<div class="card"><h4>{title}</h4><p>{text}</p></div>', unsafe_allow_html=True)
                st.button("Open", key=f"open_{title}", on_click=go_to, args=(title,))

    tasks, quizzes = load_data()
    st.markdown("### 📊 Your performance")
    if quizzes:
        df = pd.DataFrame(quizzes)
        left, right = st.columns(2)
        by_subject = df.groupby("subject", as_index=False)["percentage"].mean()
        fig1 = px.bar(by_subject, x="subject", y="percentage", color="percentage",
                      range_y=[0, 100], title="Average quiz score by subject",
                      color_continuous_scale="Viridis")
        left.plotly_chart(fig1, key="dash_subject_chart")
        fig2 = px.line(df, x="taken_at", y="percentage", markers=True, range_y=[0, 100],
                       title="Quiz score trend")
        right.plotly_chart(fig2, key="dash_trend_chart")
    else:
        st.info("No quizzes yet. Take a quiz in the **Quiz Generator** to see your charts here.")

    if not is_configured():
        st.warning("⚠️ Groq API key not configured yet. " + config_error())


def planner_page():
    page_header("📅", "AI Study Planner", "Tell me your subjects, study hours and exam dates - I'll build a realistic plan.")
    left, right = st.columns([3, 2])
    with left:
        chosen = st.multiselect("Subjects to study", SUBJECTS[:-1], key="plan_subjects")
        extra = st.text_input("Other subjects (comma-separated, optional)", key="plan_extra")
    with right:
        hours = st.number_input("Study hours available per day", 0.5, 16.0, 3.0, 0.5, key="plan_hours")
        plan_type = st.radio("Plan type", ["Weekly", "Daily"], horizontal=True, key="plan_type")

    names = list(dict.fromkeys(chosen + [s.strip() for s in extra.split(",") if s.strip()]))
    subjects = []
    if names:
        st.markdown("#### Difficulty and exam date for each subject")
        for name in names:
            c1, c2, c3 = st.columns([2, 1, 1])
            c1.markdown(f"**{name}**")
            difficulty = c2.selectbox("Difficulty", DIFFICULTY_LEVELS, index=1,
                                      key=f"plan_diff_{name}", label_visibility="collapsed")
            exam = c3.date_input("Exam date", value=date.today() + timedelta(days=30),
                                 min_value=date.today() + timedelta(days=1),
                                 key=f"plan_exam_{name}", label_visibility="collapsed")
            subjects.append({"name": name, "difficulty": difficulty, "exam_date": exam.isoformat()})
    focus = st.text_area("Anything specific to focus on? (optional)", key="plan_focus", height=80)

    if st.button("✨ Generate Study Plan", type="primary", key="plan_btn"):
        result = call_agent("study_planner", {"subjects": subjects, "hours_per_day": hours,
                                              "plan_type": plan_type, "focus": focus},
                            "Creating your personalised plan...")
        if result:
            st.session_state["plan_result"] = result
            st.session_state["plan_tasks_added"] = False
            save_history("Study Planner", ", ".join(names), plan_type,
                         f"{plan_type} study plan: {', '.join(names)}", result["plan"])

    result = st.session_state.get("plan_result")
    if result:
        st.success("Your study plan is ready!")
        sessions = result.get("sessions", [])
        if sessions:
            fig = px.bar(pd.DataFrame(sessions), x="date", y="hours", color="subject",
                         title="Planned study hours", barmode="stack")
            st.plotly_chart(fig, key="plan_chart")
        st.markdown(result["plan"])
        download_buttons(result["plan"], "study_plan", "plan_dl")
        if sessions:
            if st.session_state.get("plan_tasks_added"):
                st.info("These sessions are in your task tracker.")
            elif st.button("➕ Add these sessions to my task tracker", key="plan_add_tasks"):
                try:
                    for s in sessions:
                        db.add_task(s["subject"], f"Study {s['subject']} ({s['hours']} h)", s["date"])
                    st.session_state["plan_tasks_added"] = True
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not add tasks: {exc}")


def notes_page():
    page_header("📝", "AI Notes Generator", "Clear, structured notes for any topic - short, detailed or exam-oriented.")
    c1, c2 = st.columns(2)
    with c1:
        subject = subject_picker("notes")
        topic = st.text_input("Topic", key="notes_topic", placeholder="e.g. Normalization in DBMS")
    with c2:
        note_type = st.radio("Type of notes", NOTE_TYPES, key="notes_type")

    if st.button("📝 Generate Notes", type="primary", key="notes_btn"):
        result = call_agent("notes_generator", {"subject": subject, "topic": topic, "note_type": note_type},
                            "Writing your notes...")
        if result:
            st.session_state["notes_result"] = {**result, "topic": topic}
            save_history("Notes Generator", subject, topic, result["title"], result["notes"])

    result = st.session_state.get("notes_result")
    if result:
        st.markdown(f"## {result['title']}")
        st.markdown(result["notes"])
        download_buttons(result["notes"], safe_filename(result["topic"]) + "_notes", "notes_dl")


def doubt_page():
    page_header("💡", "AI Doubt Solver", "Ask any academic question and get a simple, step-by-step explanation.")
    c1, c2 = st.columns(2)
    with c1:
        subject = subject_picker("doubt")
    with c2:
        level = st.selectbox("Explanation level", LEVELS, key="doubt_level")
    question = st.text_area("Your doubt / question", key="doubt_question", height=140,
                            placeholder="e.g. What is the difference between a primary key and a foreign key?")

    if st.button("💡 Solve my doubt", type="primary", key="doubt_btn"):
        result = call_agent("doubt_solver", {"subject": subject, "question": question, "level": level},
                            "Thinking it through...")
        if result:
            log = st.session_state.setdefault("doubt_log", [])
            log.insert(0, {"subject": subject, "question": question, "answer": result["answer"]})
            del log[10:]
            save_history("Doubt Solver", subject, question[:60], question[:80], result["answer"])

    log = st.session_state.get("doubt_log", [])
    for i, item in enumerate(log):
        with st.expander(f"{'🆕 ' if i == 0 else ''}{item['subject']}: {item['question'][:90]}", expanded=(i == 0)):
            st.markdown(item["answer"])
            download_buttons(item["answer"], f"doubt_answer_{i + 1}", f"doubt_dl_{i}")


def quiz_page():
    page_header("🎯", "AI Quiz Generator", "Practice with multiple-choice questions and get instant feedback.")
    quiz = st.session_state.get("quiz")

    if quiz is None:
        c1, c2 = st.columns(2)
        with c1:
            subject = subject_picker("quiz")
            topic = st.text_input("Topic", key="quiz_topic", placeholder="e.g. SQL Joins")
        with c2:
            difficulty = st.select_slider("Difficulty", DIFFICULTY_LEVELS, value="Medium", key="quiz_diff")
            count = st.slider("Number of questions", 3, 10, 5, key="quiz_count")
        if st.button("🎯 Generate Quiz", type="primary", key="quiz_generate"):
            result = call_agent("quiz_generator", {"action": "generate", "subject": subject, "topic": topic,
                                                   "difficulty": difficulty, "num_questions": count},
                                "Writing your quiz questions...")
            if result:
                st.session_state["quiz"] = {"id": int(time.time() * 1000), "subject": subject, "topic": topic,
                                            "difficulty": difficulty, "questions": result["questions"],
                                            "evaluation": None}
                st.rerun()
        return

    def reset_quiz():
        st.session_state["quiz"] = None

    st.markdown(f"### {quiz['subject']} - {quiz['topic']}  ·  {quiz['difficulty']}")
    n = len(quiz["questions"])

    if quiz["evaluation"] is None:
        with st.form(f"quiz_form_{quiz['id']}"):
            for i, q in enumerate(quiz["questions"]):
                st.markdown(f"**Q{i + 1}. {q['question']}**")
                st.radio("Choose one answer", list(range(4)),
                         format_func=lambda idx, opts=q["options"]: f"{'ABCD'[idx]}. {opts[idx]}",
                         index=None, key=f"quiz_{quiz['id']}_q{i}", label_visibility="collapsed")
                st.divider()
            submitted = st.form_submit_button("✅ Submit Quiz", type="primary")
        if submitted:
            answers = [st.session_state.get(f"quiz_{quiz['id']}_q{i}") for i in range(n)]
            if all(a is None for a in answers):
                st.warning("Please answer at least one question before submitting.")
            else:
                result = call_agent("quiz_generator", {"action": "evaluate", "questions": quiz["questions"],
                                                       "answers": answers}, "Checking your answers...")
                if result:
                    quiz["evaluation"] = result
                    try:
                        db.add_quiz_result(quiz["subject"], quiz["topic"], quiz["difficulty"],
                                           result["score"], result["total"])
                    except Exception as exc:
                        st.warning(f"Could not save the quiz result: {exc}")
                    st.rerun()
        st.button("Cancel quiz", key="quiz_cancel", on_click=reset_quiz)
        return

    ev = quiz["evaluation"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Score", f"{ev['score']}/{ev['total']}")
    c2.metric("Percentage", f"{ev['percentage']}%")
    c3.metric("Difficulty", quiz["difficulty"])
    st.progress(ev["percentage"] / 100)
    if ev["percentage"] >= 80:
        st.success("🌟 Excellent work!")
    elif ev["percentage"] >= 60:
        st.info("👍 Good job - review the questions you missed.")
    else:
        st.warning("📖 Keep practising - read the explanations below and try again.")

    for i, d in enumerate(ev["details"]):
        with st.expander(f"{'✅' if d['is_correct'] else '❌'} Q{i + 1}. {d['question']}",
                         expanded=not d["is_correct"]):
            st.markdown(f"**Your answer:** {d['selected_text']}")
            st.markdown(f"**Correct answer:** {d['correct_text']}")
            st.markdown(f"**Why:** {d['explanation']}")
    st.button("🔄 Start a new quiz", key="quiz_new", type="primary", on_click=reset_quiz)


def show_exam_result(action):
    result = st.session_state.get("exam_results", {}).get(action)
    if not result:
        return
    st.markdown(result["content"])
    if action == "weak_topics":
        st.dataframe(pd.DataFrame(result["topic_stats"]))
    download_buttons(result["content"], f"exam_{action}", f"exam_dl_{action}")


def exam_page():
    page_header("📚", "AI Exam Preparation", "Important questions, summaries, revision plans and weak-topic analysis.")
    c1, c2 = st.columns(2)
    with c1:
        subject = subject_picker("exam")
    with c2:
        topics = st.text_area("Topics (comma-separated)", key="exam_topics", height=100,
                              placeholder="e.g. Normalization, Transactions, SQL Joins")

    def run_exam(action, spinner, **extra):
        result = call_agent("exam_preparation", {"task": action, "subject": subject, "topics": topics, **extra}, spinner)
        if result:
            st.session_state.setdefault("exam_results", {})[action] = result
            titles = {"questions": "Important questions", "summary": "Topic summary",
                      "revision_plan": "Revision plan", "weak_topics": "Weak topics analysis"}
            save_history("Exam Preparation", subject, topics[:60], f"{titles[action]}: {subject}", result["content"])

    tab_q, tab_s, tab_r, tab_w = st.tabs(["❓ Important Questions", "📋 Topic Summary", "🗓️ Revision Plan", "🔍 Weak Topics"])
    with tab_q:
        marks = st.multiselect("Mark categories", [2, 5, 10], default=[2, 5, 10], key="exam_marks")
        per_type = st.slider("Questions per category", 1, 5, 3, key="exam_per_type")
        if st.button("Generate questions & answers", type="primary", key="exam_q_btn"):
            run_exam("questions", "Preparing exam questions...", marks=marks, per_type=per_type)
        show_exam_result("questions")
    with tab_s:
        if st.button("Summarize important topics", type="primary", key="exam_s_btn"):
            run_exam("summary", "Summarizing topics...")
        show_exam_result("summary")
    with tab_r:
        r1, r2 = st.columns(2)
        exam_date = r1.date_input("Exam date", value=date.today() + timedelta(days=14),
                                  min_value=date.today() + timedelta(days=1), key="exam_rev_date")
        rev_hours = r2.number_input("Revision hours per day", 0.5, 16.0, 2.0, 0.5, key="exam_rev_hours")
        if st.button("Create revision plan", type="primary", key="exam_r_btn"):
            run_exam("revision_plan", "Building your revision plan...",
                     exam_date=exam_date.isoformat(), hours_per_day=rev_hours)
        show_exam_result("revision_plan")
    with tab_w:
        st.caption("Uses your saved quiz results for the selected subject to find topics that need more work.")
        if st.button("Find my weak topics", type="primary", key="exam_w_btn"):
            try:
                quizzes = db.get_quiz_history()
            except Exception as exc:
                st.error(f"Database error: {exc}")
                quizzes = []
            run_exam("weak_topics", "Analysing your quiz results...", quizzes=quizzes)
        show_exam_result("weak_topics")


def progress_page():
    page_header("📈", "AI Progress Tracker", "Track your tasks and quiz scores, and find out where to improve.")
    tasks, quizzes = load_data()

    total = len(tasks)
    done = sum(t["completed"] for t in tasks)
    avg = round(sum(q["percentage"] for q in quizzes) / len(quizzes), 1) if quizzes else 0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tasks completed", f"{done}/{total}")
    c2.metric("Completion rate", f"{round(done / total * 100) if total else 0}%")
    c3.metric("Quizzes taken", len(quizzes))
    c4.metric("Average score", f"{avg}%")

    tab_over, tab_tasks, tab_ai = st.tabs(["📊 Overview", "✅ Study Tasks", "🤖 AI Suggestions"])

    with tab_over:
        if not tasks and not quizzes:
            st.info("No data yet. Add study tasks or take a quiz to see your progress here.")
        if quizzes:
            qdf = pd.DataFrame(quizzes)
            left, right = st.columns(2)
            by_subject = qdf.groupby("subject", as_index=False)["percentage"].mean()
            left.plotly_chart(px.bar(by_subject, x="subject", y="percentage", range_y=[0, 100],
                                     color="percentage", color_continuous_scale="RdYlGn",
                                     title="Subject-wise quiz performance (%)"), key="prog_subject")
            right.plotly_chart(px.line(qdf, x="taken_at", y="percentage", color="subject", markers=True,
                                       range_y=[0, 100], title="Quiz score trend"), key="prog_trend")
        if tasks:
            tdf = pd.DataFrame(tasks)
            tdf["status"] = tdf["completed"].map({1: "Completed", 0: "Pending"})
            counts = tdf.groupby(["subject", "status"], as_index=False).size()
            st.plotly_chart(px.bar(counts, x="subject", y="size", color="status", barmode="stack",
                                   title="Study tasks by subject",
                                   color_discrete_map={"Completed": "#22c55e", "Pending": "#f59e0b"}),
                            key="prog_tasks")

    with tab_tasks:
        with st.form("add_task_form", clear_on_submit=True):
            f1, f2, f3 = st.columns([2, 3, 2])
            t_subject = f1.selectbox("Subject", SUBJECTS[:-1])
            t_text = f2.text_input("Task", placeholder="e.g. Finish Unit 3 notes")
            t_due = f3.date_input("Due date", value=date.today())
            if st.form_submit_button("➕ Add task", type="primary"):
                try:
                    db.add_task(t_subject, t_text, t_due.isoformat())
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))
                except Exception as exc:
                    st.error(f"Database error: {exc}")

        def toggle(task_id, key):
            db.set_task_completed(task_id, st.session_state[key])

        def remove(task_id):
            db.delete_task(task_id)

        if not tasks:
            st.info("No tasks yet. Add one above, or create them from the Study Planner.")
        for t in tasks:
            a, b, c = st.columns([6, 2, 1])
            key = f"task_{t['id']}"
            a.checkbox(f"**{t['subject']}** - {t['task']}", value=bool(t["completed"]), key=key,
                       on_change=toggle, args=(t["id"], key))
            b.caption(f"Due: {t['due_date'] or '-'}")
            c.button("🗑️", key=f"del_{t['id']}", on_click=remove, args=(t["id"],), help="Delete task")

    with tab_ai:
        if st.button("🤖 Analyse my progress", type="primary", key="prog_ai_btn"):
            result = call_agent("progress_tracker", {"tasks": tasks, "quizzes": quizzes},
                                "Analysing your progress...")
            if result:
                st.session_state["progress_result"] = result
                if not result.get("warning"):
                    save_history("Progress Tracker", "All subjects", "", "Progress analysis", result["suggestions"])
        result = st.session_state.get("progress_result")
        if result:
            if result.get("warning"):
                st.warning(result["warning"])
            stats = result["stats"]
            if stats["subjects"]:
                st.markdown("#### Subject-wise performance")
                st.dataframe(pd.DataFrame(stats["subjects"]))
            if stats["weak_subjects"]:
                st.markdown("#### ⚠️ Weak subjects")
                for w in stats["weak_subjects"]:
                    st.markdown(f"- **{w['subject']}**: {', '.join(w['reasons'])}")
            else:
                st.success("No weak subjects found - great job!")
            st.markdown("#### 💡 Suggestions")
            st.markdown(result["suggestions"])


def history_page():
    page_header("🗂️", "Study History", "Everything you generated, saved for revision.")
    tab_ai, tab_quiz = st.tabs(["🤖 AI Outputs", "🎯 Quiz History"])
    with tab_ai:
        agents = ["All", "Study Planner", "Notes Generator", "Doubt Solver", "Exam Preparation", "Progress Tracker"]
        choice = st.selectbox("Filter by agent", agents, key="hist_filter")
        try:
            items = db.get_history(None if choice == "All" else choice)
        except Exception as exc:
            st.error(f"Database error: {exc}")
            items = []
        if not items:
            st.info("Nothing saved yet.")
        for item in items:
            with st.expander(f"{item['agent']} · {item['title']} · {item['created_at']}"):
                st.markdown(item["content"])
                d1, d2 = st.columns([1, 1])
                d1.download_button("⬇️ Download (.md)", item["content"], f"{safe_filename(item['title'])}.md",
                                   "text/markdown", key=f"hist_dl_{item['id']}")
                d2.button("🗑️ Delete", key=f"hist_del_{item['id']}",
                          on_click=db.delete_history, args=(item["id"],))
    with tab_quiz:
        try:
            quizzes = db.get_quiz_history()
        except Exception as exc:
            st.error(f"Database error: {exc}")
            quizzes = []
        if quizzes:
            df = pd.DataFrame(quizzes).drop(columns=["id"]).iloc[::-1]
            st.dataframe(df)
        else:
            st.info("No quizzes taken yet.")


# ============================================================== main
def main():
    try:
        db.init_db()
    except Exception as exc:
        st.error(f"Could not open the database: {exc}")
        st.stop()

    with st.sidebar:
        st.markdown("## 🎓 AI Study Assistant")
        st.caption("Plan · Learn · Practise · Track")
        page_label = st.radio("Navigation", list(PAGES), key="nav", label_visibility="collapsed")
        st.divider()
        if is_configured():
            st.success("Groq API key found ✅")
        else:
            st.error("Groq API key missing ❌")
        if st.button("🔄 Reload API key", key="reload_key"):
            reset_llm()
            st.rerun()
        st.caption("Powered by LangGraph + Groq")

    page = PAGES[page_label]
    {
        "dashboard": dashboard_page,
        "planner": planner_page,
        "notes": notes_page,
        "doubt": doubt_page,
        "quiz": quiz_page,
        "exam": exam_page,
        "progress": progress_page,
        "history": history_page,
    }[page]()


main()
