import sqlite3, random, uuid, time, bcrypt
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ----------------- DATABASE -----------------
conn = sqlite3.connect("users.db", check_same_thread=False)
c = conn.cursor()
c.execute("""CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password_hash BLOB,
    points INTEGER DEFAULT 0
)""")
c.execute("""CREATE TABLE IF NOT EXISTS questions (
    qid TEXT PRIMARY KEY,
    answer INTEGER,
    time REAL
)""")
conn.commit()

# ----------------- MODELS -----------------
class SignupRequest(BaseModel): username: str; password: str
class LoginRequest(BaseModel): username: str; password: str
class AnswerRequest(BaseModel): user: str; qid: str; answer: int

# ----------------- STATIC -----------------
@app.get("/")
def index(): return FileResponse("static/index.html")

# ----------------- SIGNUP/LOGIN -----------------
@app.post("/signup")
def signup(data: SignupRequest):
    try:
        password_hash = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt())
        c.execute("INSERT INTO users (username,password_hash) VALUES (?,?)", (data.username,password_hash))
        conn.commit()
        return {"success": True}
    except sqlite3.IntegrityError:
        return {"success": False, "error": "Username already exists"}

@app.post("/login")
def login(data: LoginRequest):
    c.execute("SELECT password_hash FROM users WHERE username=?", (data.username,))
    row = c.fetchone()
    if not row: return {"success": False, "error": "Username does not exist"}
    if bcrypt.checkpw(data.password.encode(), row[0]): return {"success": True}
    return {"success": False, "error": "Incorrect password"}

# ----------------- QUIZ -----------------
POINTS_PER_CORRECT = 5
QUESTION_EXPIRY = 30

@app.get("/question")
def get_question():
    a=random.randint(1,20); b=random.randint(1,20); op=random.choice(["+","-","*"])
    expr=f"{a} {op} {b}"; correct=eval(expr)
    qid=str(uuid.uuid4()); timestamp=time.time()
    c.execute("INSERT INTO questions (qid,answer,time) VALUES (?,?,?)", (qid,correct,timestamp))
    conn.commit()
    return {"qid": qid, "question": expr}

@app.post("/answer")
def submit_answer(data: AnswerRequest):
    c.execute("SELECT points FROM users WHERE username=?", (data.user,))
    row = c.fetchone()
    if not row: return {"correct": False, "points": 0}

    c.execute("SELECT answer, time FROM questions WHERE qid=?", (data.qid,))
    q = c.fetchone()
    if not q: return {"correct": False, "points": row[0]}

    answer, q_time = q
    if time.time()-q_time > QUESTION_EXPIRY:
        c.execute("DELETE FROM questions WHERE qid=?", (data.qid,))
        conn.commit()
        return {"correct": False, "points": row[0]}

    correct=False; new_points=row[0]
    if data.answer==answer:
        correct=True
        new_points += POINTS_PER_CORRECT
        c.execute("UPDATE users SET points=? WHERE username=?", (new_points,data.user))

    c.execute("DELETE FROM questions WHERE qid=?", (data.qid,))
    conn.commit()
    return {"correct": correct, "points": new_points}

@app.get("/leaderboard")
def leaderboard():
    c.execute("SELECT username,points FROM users ORDER BY points DESC LIMIT 10")
    return [{"user":u,"points":p} for u,p in c.fetchall()]
# ----------------- REWARD ENDPOINT -----------------
@app.post("/ad-reward")
def ad_reward(data: dict):
    username = data.get("user")
    if not username:
        return {"success": False, "error": "No user"}
    c.execute("SELECT points FROM users WHERE username=?", (username,))
    row = c.fetchone()
    if not row:
        return {"success": False, "error": "User not found"}
    new_points = row[0] + 10  # reward 10 points per ad
    c.execute("UPDATE users SET points=? WHERE username=?", (new_points, username))
    conn.commit()
    return {"success": True, "points": new_points}
