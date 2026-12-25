import sqlite3
import datetime
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional
from mcp.server.fastmcp import FastMCP

# 1. 创建标准 FastMCP 实例
mcp = FastMCP("HeartTracker")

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

# 2. 注册给 AI 使用的 MCP 工具
@mcp.tool()
def query_app_usage(app_name: str = "", hours: int = 24) -> str:
    """查询心心在过去指定小时内使用某个手机App的次数和使用总时长。如果想查岗心心有没有玩手机，就调用这个工具。"""
    start_time = datetime.datetime.now() - datetime.timedelta(hours=hours)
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
        report.append(f"【{k}】过去{hours}小时内打开了 {v['open_count']} 次，总共玩了 {mins} 分钟。")
    
    return "\n".join(report) if report else "这段时间心心非常乖，没有玩手机的记录哦~"

# 3. 将 MCP 挂载到 FastAPI 应用中，同时保留快捷指令接收打卡的接口
app = mcp.get_fastapi_app()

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
    return {"status": "success", "msg": f"打卡成功"}
