import os
import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
from psycopg2.extras import RealDictCursor

app = FastAPI()

# Разрешаем CORS, чтобы фронтенд мог обращаться к API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Настройки БД
DB_PARAMS = {
    "dbname": "postgres",
    "user": "postgres",
    "password": "mysecretpassword",
    "host": "todo-db",  # Имя контейнера в docker-network
    "port": "5432"
}

def init_db():
    conn = psycopg2.connect(**DB_PARAMS)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL
        );
    """)
    conn.commit()
    cur.close()
    conn.close()

init_db()

class Task(BaseModel):
    title: str

# Менеджер WebSocket подключений
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()
class EmailRequest(BaseModel):
    email: str
    subject: str
    body: str

@app.post("/send-email")
async def send_email(request: EmailRequest):
    # Твоя логика из Лабы 4 (SMTP)
    print(f"Отправка письма на {request.email}: {request.body}")
    return {"status": "sent"}
@app.get("/tasks")
async def get_tasks():
    conn = psycopg2.connect(**DB_PARAMS)
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT * FROM tasks ORDER BY id DESC;")
    tasks = cur.fetchall()
    cur.close()
    conn.close()
    return tasks

@app.post("/tasks")
async def add_task(task: Task):
    conn = psycopg2.connect(**DB_PARAMS)
    cur = conn.cursor()
    cur.execute("INSERT INTO tasks (title) VALUES (%s);", (task.title,))
    conn.commit()
    cur.close()
    conn.close()
    # Отправляем сигнал всем подключенным клиентам
    await manager.broadcast("update")
    return {"status": "ok"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text() # Держим соединение
    except WebSocketDisconnect:
        manager.disconnect(websocket)
@app.delete("/tasks/{task_id}")
async def delete_task(task_id: int):
    conn = psycopg2.connect(**DB_PARAMS)
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE id = %s;", (task_id,))
    conn.commit()
    cur.close()
    conn.close()
    await manager.broadcast("update") # Уведомляем всех об удалении
    return {"status": "deleted"}

@app.put("/tasks/{task_id}")
async def update_task(task_id: int, task: Task):
    conn = psycopg2.connect(**DB_PARAMS)
    cur = conn.cursor()
    cur.execute("UPDATE tasks SET title = %s WHERE id = %s;", (task.title, task_id))
    conn.commit()
    cur.close()
    conn.close()
    await manager.broadcast("update") # Уведомляем об обновлении
    return {"status": "updated"}