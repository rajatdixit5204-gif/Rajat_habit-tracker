import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import hashlib
import os
from datetime import date, datetime, time, timedelta
from calendar import monthrange
from pathlib import Path

try:
    from supabase import create_client
except Exception:
    create_client = None

st.set_page_config(page_title="LifeSync | Habit Tracker", page_icon="🌿", layout="wide")

# ---------- Theme ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp { background: #f7f7fb; }
.block-container { padding-top: 1.4rem; max-width: 1500px; }
h1, h2, h3 { color: #28283b; }
.main-title { font-family: 'Playfair Display', serif; font-size: 2.35rem; font-weight: 700; color: #29283b; }
.subtle { color: #77778a; font-size: .92rem; }
.metric-card { background: white; border: 1px solid #e8e7ef; border-radius: 15px; padding: 15px 17px; }
.metric-label { color: #77778a; font-size: .82rem; }
.metric-value { color: #29283b; font-size: 1.65rem; font-weight: 700; }
.week-head { background: #e8e5f6; border-radius: 9px; padding: 8px 12px; color: #4b466c; font-weight: 700; margin: 8px 0; }
div[data-testid="stForm"] { background: white; border: 1px solid #e8e7ef; padding: 16px; border-radius: 14px; }
div[data-testid="stVerticalBlockBorderWrapper"] { background: white; border-radius: 14px; }
.stButton>button { border-radius: 9px; }
[data-testid="stDataFrame"] { background: white; }
</style>
""", unsafe_allow_html=True)

# ---------- Secrets / storage ----------
def get_secret(key, default=None):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return os.getenv(key, default)

def get_supabase():
    url = get_secret("SUPABASE_URL")
    key = get_secret("SUPABASE_KEY")
    if url and key and create_client:
        try:
            return create_client(url, key)
        except Exception:
            return None
    return None

SUPABASE = get_supabase()
DB_PATH = Path("lifesync_local.db")

def db_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_sqlite():
    with db_conn() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT, name TEXT, category TEXT,
            color TEXT DEFAULT '#dcd8f2', reminder TEXT DEFAULT '', active INTEGER DEFAULT 1,
            created_at TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS completions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT, habit_id INTEGER, day TEXT,
            done INTEGER DEFAULT 0, UNIQUE(owner, habit_id, day))""")
        con.execute("""CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT, title TEXT, due TEXT,
            priority TEXT, repeat_rule TEXT, reminder TEXT, done INTEGER DEFAULT 0,
            created_at TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT, day TEXT, content TEXT,
            UNIQUE(owner, day))""")

init_sqlite()

def rows_sql(query, params=()):
    with db_conn() as con:
        return pd.read_sql_query(query, con, params=params)

def execute_sql(query, params=()):
    with db_conn() as con:
        con.execute(query, params)
        con.commit()

def all_habits(owner):
    if SUPABASE:
        return SUPABASE.table("habits").select("*").eq("owner", owner).eq("active", True).order("id").execute().data
    return rows_sql("SELECT * FROM habits WHERE owner=? AND active=1 ORDER BY id", (owner,)).to_dict("records")

def add_habit(owner, name, category, color, reminder):
    item = {"owner": owner, "name": name, "category": category, "color": color, "reminder": reminder, "active": True, "created_at": datetime.now().isoformat()}
    if SUPABASE:
        SUPABASE.table("habits").insert(item).execute()
    else:
        execute_sql("INSERT INTO habits(owner,name,category,color,reminder,active,created_at) VALUES(?,?,?,?,?,1,?)",
                    (owner, name, category, color, reminder, item["created_at"]))

def delete_habit(owner, habit_id):
    if SUPABASE:
        SUPABASE.table("habits").update({"active": False}).eq("owner", owner).eq("id", habit_id).execute()
    else:
        execute_sql("UPDATE habits SET active=0 WHERE owner=? AND id=?", (owner, habit_id))

def is_done(owner, habit_id, day):
    if SUPABASE:
        data = SUPABASE.table("completions").select("done").eq("owner", owner).eq("habit_id", habit_id).eq("day", str(day)).execute().data
        return bool(data and data[0]["done"])
    df = rows_sql("SELECT done FROM completions WHERE owner=? AND habit_id=? AND day=?", (owner, habit_id, str(day)))
    return bool(len(df) and df.iloc[0]["done"])

def set_done(owner, habit_id, day, value):
    item = {"owner": owner, "habit_id": int(habit_id), "day": str(day), "done": bool(value)}
    if SUPABASE:
        SUPABASE.table("completions").upsert(item, on_conflict="owner,habit_id,day").execute()
    else:
        execute_sql("""INSERT INTO completions(owner,habit_id,day,done) VALUES(?,?,?,?)
                    ON CONFLICT(owner,habit_id,day) DO UPDATE SET done=excluded.done""",
                    (owner, int(habit_id), str(day), int(value)))

def completion_records(owner, start, end):
    if SUPABASE:
        return SUPABASE.table("completions").select("*").eq("owner", owner).gte("day", str(start)).lte("day", str(end)).execute().data
    return rows_sql("SELECT * FROM completions WHERE owner=? AND day>=? AND day<=?", (owner, str(start), str(end))).to_dict("records")

def all_tasks(owner):
    if SUPABASE:
        return SUPABASE.table("tasks").select("*").eq("owner", owner).order("id", desc=True).execute().data
    return rows_sql("SELECT * FROM tasks WHERE owner=? ORDER BY id DESC", (owner,)).to_dict("records")

def add_task(owner, title, due, priority, repeat_rule, reminder):
    item = {"owner": owner, "title": title, "due": str(due), "priority": priority, "repeat_rule": repeat_rule, "reminder": reminder, "done": False, "created_at": datetime.now().isoformat()}
    if SUPABASE:
        SUPABASE.table("tasks").insert(item).execute()
    else:
        execute_sql("INSERT INTO tasks(owner,title,due,priority,repeat_rule,reminder,done,created_at) VALUES(?,?,?,?,?,?,0,?)",
                    (owner, title, str(due), priority, repeat_rule, reminder, item["created_at"]))

def set_task_done(owner, task_id, value):
    if SUPABASE:
        SUPABASE.table("tasks").update({"done": bool(value)}).eq("owner", owner).eq("id", task_id).execute()
    else:
        execute_sql("UPDATE tasks SET done=? WHERE owner=? AND id=?", (int(value), owner, task_id))

def delete_task(owner, task_id):
    if SUPABASE:
        SUPABASE.table("tasks").delete().eq("owner", owner).eq("id", task_id).execute()
    else:
        execute_sql("DELETE FROM tasks WHERE owner=? AND id=?", (owner, task_id))

def get_note(owner, day):
    if SUPABASE:
        data = SUPABASE.table("notes").select("content").eq("owner", owner).eq("day", str(day)).execute().data
        return data[0]["content"] if data else ""
    df = rows_sql("SELECT content FROM notes WHERE owner=? AND day=?", (owner, str(day)))
    return df.iloc[0]["content"] if len(df) else ""

def save_note(owner, day, content):
    if SUPABASE:
        SUPABASE.table("notes").upsert({"owner": owner, "day": str(day), "content": content}, on_conflict="owner,day").execute()
    else:
        execute_sql("""INSERT INTO notes(owner,day,content) VALUES(?,?,?)
                    ON CONFLICT(owner,day) DO UPDATE SET content=excluded.content""", (owner, str(day), content))

# ---------- Login ----------
def password_ok(candidate):
    expected_hash = get_secret("LOGIN_PASSWORD_SHA256")
    expected_plain = get_secret("LOGIN_PASSWORD")
    if expected_hash:
        return hashlib.sha256(candidate.encode()).hexdigest() == str(expected_hash)
    if expected_plain:
        return candidate == str(expected_plain)
    # Local demo fallback; change this before public deployment.
    return candidate == "ChangeMe123!"

def login_screen():
    st.markdown("<div style='height:5vh'></div>", unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1.15, 1])
    with center:
        st.markdown("<div style='text-align:center;font-size:2.2rem'>🌿</div><div class='main-title' style='text-align:center'>LifeSync</div><p class='subtle' style='text-align:center'>Your private habit & productivity space</p>", unsafe_allow_html=True)
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Unlock my dashboard", use_container_width=True)
        if submitted:
            allowed_user = str(get_secret("LOGIN_USERNAME", "rajat"))
            if username.strip() == allowed_user and password_ok(password):
                st.session_state["authenticated"] = True
                st.session_state["owner"] = allowed_user
                st.rerun()
            else:
                st.error("Username or password is incorrect.")
        st.caption("First-time local demo login: username `rajat`, password `ChangeMe123!`. Set your own credentials in Streamlit Secrets before publishing.")
    st.stop()

if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False
if not st.session_state["authenticated"]:
    login_screen()

owner = st.session_state["owner"]

# ---------- Header / navigation ----------
left, right = st.columns([4, 1])
with left:
    st.markdown("<div class='main-title'>LifeSync <span style='font-size:1.1rem'>🌿</span></div><div class='subtle'>A calmer way to build consistent days</div>", unsafe_allow_html=True)
with right:
    if st.button("Log out", use_container_width=True):
        st.session_state["authenticated"] = False
        st.rerun()

today = date.today()
habits = all_habits(owner)
tasks = all_tasks(owner)
tabs = st.tabs(["📅 Monthly Tracker", "＋ Habits", "✓ Tasks", "📊 Analytics", "📝 Notes & Reminders"])

# ---------- Monthly Tracker ----------
with tabs[0]:
    ycol, mcol, spacer = st.columns([1, 1, 3])
    with ycol:
        year = st.selectbox("Year", list(range(today.year - 2, today.year + 3)), index=2, key="tracker_year")
    with mcol:
        month = st.selectbox("Month", list(range(1, 13)), index=today.month - 1, format_func=lambda m: datetime(year, m, 1).strftime("%B"), key="tracker_month")
    days_in_month = monthrange(year, month)[1]
    first_day = date(year, month, 1)
    last_day = date(year, month, days_in_month)
    recs = completion_records(owner, first_day, last_day)
    completed_set = {(int(r["habit_id"]), str(r["day"])) for r in recs if r["done"]}
    total_possible = len(habits) * days_in_month
    total_done = len(completed_set)
    pct = int(round(100 * total_done / total_possible)) if total_possible else 0
    c1, c2, c3, c4 = st.columns(4)
    for col, label, value in [
        (c1, "MONTHLY COMPLETION", f"{pct}%"),
        (c2, "HABITS", str(len(habits))),
        (c3, "CHECK-INS", str(total_done)),
        (c4, "DAYS IN MONTH", str(days_in_month))
    ]:
        with col:
            st.markdown(f"<div class='metric-card'><div class='metric-label'>{label}</div><div class='metric-value'>{value}</div></div>", unsafe_allow_html=True)
    st.markdown("")
    if not habits:
        st.info("Start by adding your first habit in the ＋ Habits tab.")
    else:
        # Render compact weekly spreadsheet blocks; every checkbox saves immediately.
        for week_num, start_day in enumerate(range(1, days_in_month + 1, 7), start=1):
            end_day = min(start_day + 6, days_in_month)
            st.markdown(f"<div class='week-head'>WEEK {week_num} &nbsp; · &nbsp; {start_day:02d} – {end_day:02d} {datetime(year, month, 1).strftime('%b').upper()}</div>", unsafe_allow_html=True)
            header = st.columns([2.2] + [1] * (end_day - start_day + 1))
            header[0].markdown("**DAILY HABITS**")
            for idx, day_num in enumerate(range(start_day, end_day + 1), start=1):
                d = date(year, month, day_num)
                header[idx].markdown(f"<div style='text-align:center;font-size:.78rem;color:#777'>{d.strftime('%a')}<br><b>{day_num:02d}</b></div>", unsafe_allow_html=True)
            for h in habits:
                row = st.columns([2.2] + [1] * (end_day - start_day + 1))
                row[0].markdown(f"<div style='padding-top:7px;font-size:.88rem;font-weight:600'>{h['name']}</div><div style='font-size:.72rem;color:#888'>{h.get('category','')}</div>", unsafe_allow_html=True)
                for idx, day_num in enumerate(range(start_day, end_day + 1), start=1):
                    d = date(year, month, day_num)
                    key = f"check_{h['id']}_{d.isoformat()}"
                    if key not in st.session_state:
                        st.session_state[key] = (int(h["id"]), str(d)) in completed_set
                    def save_checkbox(hid=int(h["id"]), day_value=d, state_key=key):
                        set_done(owner, hid, day_value, st.session_state[state_key])
                    row[idx].checkbox(" ", key=key, on_change=save_checkbox, label_visibility="collapsed")
    st.caption("Tip: click any square to mark a habit complete or incomplete. Each click is saved immediately.")
    # Small progress list
    if habits:
        st.markdown("#### Habit progress this month")
        prog_rows = []
        for h in habits:
            done_count = sum(1 for r in recs if int(r["habit_id"]) == int(h["id"]) and r["done"])
            prog_rows.append({"Habit": h["name"], "Completed": done_count, "Target": days_in_month, "Progress": f"{round(done_count/days_in_month*100)}%"})
        st.dataframe(pd.DataFrame(prog_rows), use_container_width=True, hide_index=True)

# ---------- Habits ----------
with tabs[1]:
    st.subheader("Build your own habit list")
    with st.form("add_habit_form", clear_on_submit=True):
        name = st.text_input("Habit name", placeholder="e.g. Exercise for 30 minutes")
        category = st.selectbox("Category", ["Health", "Study", "Fitness", "Mindfulness", "Personal", "Other"])
        color = st.selectbox("Pastel colour", ["#dcd8f2", "#d7eee4", "#f7e0e8", "#f8edce", "#dceaf5"])
        reminder = st.time_input("Reminder time (optional)", value=time(7, 0))
        add = st.form_submit_button("＋ Add habit", use_container_width=True)
    if add:
        if name.strip():
            add_habit(owner, name.strip(), category, color, reminder.strftime("%H:%M"))
            st.success("Habit added.")
            st.rerun()
        else:
            st.error("Please enter a habit name.")
    st.divider()
    st.markdown("#### Your active habits")
    habits = all_habits(owner)
    if habits:
        for h in habits:
            c1, c2, c3 = st.columns([4, 2, 1])
            c1.markdown(f"**{h['name']}**")
            c2.caption(f"{h.get('category','Other')} · Reminder {h.get('reminder') or 'off'}")
            if c3.button("Delete", key=f"del_h_{h['id']}"):
                delete_habit(owner, h["id"])
                st.rerun()
    else:
        st.info("No habits yet. Add one above.")

# ---------- Tasks ----------
with tabs[2]:
    st.subheader("Task manager")
    with st.form("add_task_form", clear_on_submit=True):
        task_title = st.text_input("Task name", placeholder="e.g. Complete DSA assignment")
        t1, t2 = st.columns(2)
        due = t1.date_input("Due date", value=today)
        priority = t2.selectbox("Priority", ["Low", "Medium", "High"], index=1)
        t3, t4 = st.columns(2)
        repeat_rule = t3.selectbox("Repeat", ["One-time", "Daily", "Weekdays", "Weekly", "Monthly"])
        task_reminder = t4.time_input("Reminder time", value=time(18, 0))
        submit_task = st.form_submit_button("＋ Add task", use_container_width=True)
    if submit_task:
        if task_title.strip():
            add_task(owner, task_title.strip(), due, priority, repeat_rule, task_reminder.strftime("%H:%M"))
            st.success("Task added.")
            st.rerun()
        else:
            st.error("Please enter a task name.")
    st.divider()
    tasks = all_tasks(owner)
    if tasks:
        for task in tasks:
            row = st.columns([0.65, 4, 1.3, 1.1, 0.8])
            done_key = f"task_done_{task['id']}"
            row[0].checkbox(" ", value=bool(task["done"]), key=done_key, label_visibility="collapsed",
                            on_change=lambda tid=task["id"], k=done_key: set_task_done(owner, tid, st.session_state[k]))
            title_text = f"~~{task['title']}~~" if task["done"] else f"**{task['title']}**"
            row[1].markdown(title_text)
            row[2].caption(str(task.get("due", "")))
            row[3].caption(f"{task.get('priority','Medium')} · {task.get('reminder','')}")
            if row[4].button("✕", key=f"del_task_{task['id']}"):
                delete_task(owner, task["id"])
                st.rerun()
    else:
        st.info("No tasks yet. Add your first task above.")

# ---------- Analytics ----------
with tabs[3]:
    st.subheader("Your performance overview")
    start = date(today.year, today.month, 1)
    end = today
    data = completion_records(owner, start, end)
    if data:
        df = pd.DataFrame(data)
        df["day"] = pd.to_datetime(df["day"])
        daily = df.groupby("day", as_index=False)["done"].sum()
        daily = daily.rename(columns={"done": "Completed habits"})
        fig = px.line(daily, x="day", y="Completed habits", markers=True, title="Daily habit completion")
        fig.update_layout(paper_bgcolor="white", plot_bgcolor="white", margin=dict(l=15,r=15,t=45,b=15))
        st.plotly_chart(fig, use_container_width=True)
        if habits:
            by_habit = df.groupby("habit_id", as_index=False)["done"].sum()
            names = {int(h["id"]): h["name"] for h in habits}
            by_habit["Habit"] = by_habit["habit_id"].map(names).fillna("Archived habit")
            fig2 = px.bar(by_habit, x="Habit", y="done", title="Habit-wise monthly completion", text="done")
            fig2.update_layout(paper_bgcolor="white", plot_bgcolor="white", margin=dict(l=15,r=15,t=45,b=15))
            st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("Complete a few habits to unlock your performance graphs.")
    tasks = all_tasks(owner)
    if tasks:
        done_tasks = sum(bool(t["done"]) for t in tasks)
        task_pct = round(done_tasks / len(tasks) * 100)
        st.markdown(f"### Task completion: {task_pct}%")
        st.progress(task_pct / 100)
        st.caption(f"{done_tasks} of {len(tasks)} tasks completed.")

# ---------- Notes & Reminders ----------
with tabs[4]:
    st.subheader("Notes & reminder centre")
    note_day = st.date_input("Note date", value=today, key="note_date")
    note_text = st.text_area("Your notes and goals", value=get_note(owner, note_day), height=160, placeholder="Write your goals, thoughts or reminders...")
    if st.button("Save note"):
        save_note(owner, note_day, note_text)
        st.success("Note saved.")
    st.divider()
    st.markdown("#### Today's reminders")
    today_habits = [h for h in all_habits(owner) if h.get("reminder")]
    today_tasks = [t for t in all_tasks(owner) if t.get("due") == str(today) and not t.get("done") and t.get("reminder")]
    if not today_habits and not today_tasks:
        st.info("No reminders configured for today.")
    for h in today_habits:
        st.write(f"🌿 **{h['name']}** — {h['reminder']}")
    for t in today_tasks:
        st.write(f"🔔 **{t['title']}** — {t['reminder']} · {t['priority']} priority")
    st.caption("Reminder times are shown here in the app. Browser push notifications while the app is closed require a separate push-notification service and setup.")

st.markdown("<hr><div class='subtle' style='text-align:center'>LifeSync · Your progress, one day at a time</div>", unsafe_allow_html=True)
