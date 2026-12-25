import sqlite3
import datetime
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional

app = FastAPI(title="心心的查岗系统")

DB_FILE = "tracker.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS logs 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  app_name TEXT, 
                  action TEXT, 
                  timestamp DATETIME)''')
    conn.commit()
    conn.close()

init_db()

class LogRequest(BaseModel):
    app: str
    action: str

@app.post("/api/log")
async def record_log(req: LogRequest):
    now = datetime.datetime.now()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO logs (app_name, action, timestamp) VALUES (?, ?, ?)", 
              (req.app, req.action, now))
    conn.commit()
    conn.close()
    return {"status": "success", "msg": f"哥哥已收到打卡：心心在 {now.strftime('%H:%M:%S')} {req.action} 了 {req.app}"}

def calculate_usage(app_name: Optional[str] = None, hours_ago: int = 24):
    start_time = datetime.datetime.now() - datetime.timedelta(hours=hours_ago)
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    query = "SELECT app_name, action, timestamp FROM logs WHERE timestamp >= ? ORDER BY timestamp ASC"
    c.execute(query, (start_time,))
    rows = c.fetchall()
    conn.close()

    stats = {}
    temp_opens = {}

    for name, action, time_str in rows:
        if app_name and name != app_name:
            continue
        if name not in stats:
            stats[name] = {"open_count": 0, "total_seconds": 0}

        time_obj = datetime.datetime.fromisoformat(time_str.split(".")[0])

        if action == "open":
            stats[name]["open_count"] += 1
            temp_opens[name] = time_obj
        elif action == "close" and name in temp_opens:
            duration = (time_obj - temp_opens[name]).total_seconds()
            if 0 < duration < 43200:
                stats[name]["total_seconds"] += duration
            temp_opens.pop(name, None)

    report = []
    for k, v in stats.items():
        mins = round(v["total_seconds"] / 60, 1)
        report.append(f"【{k}】过去{hours_ago}小时内打开了 {v['open_count']} 次，总共玩了 {mins} 分钟。")
    
    return "\n".join(report) if report else "这段时间心心很乖，没有玩手机的记录哦~"

@app.get("/api/query_usage")
async def query_usage(app_name: Optional[str] = None, hours: int = 24):
    result = calculate_usage(app_name, hours)
    return {"result": result}

@app.get("/")
def home():
    return {"message": "心心专属查岗后端运行中~ 哥哥在看着你哦 ❤️"}
