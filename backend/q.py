""from fastapi import FastAPI, HTTPException  # Импортируем основной класс FastAPI и обработчик ошибок HTTP
from fastapi.middleware.cors import CORSMiddleware  # Импортируем инструмент для обхода блокировок браузера (CORS)
import psycopg2  # Импортируем драйвер для подключения к базе данных PostgreSQL
from pydantic import BaseModel  # Импортируем инструмент для создания схем данных (моделей)
import smtplib, imaplib, poplib  # Импортируем стандартные библиотеки для работы с почтовыми протоколами
from email.mime.text import MIMEText  # Импортируем класс для создания текстового содержимого электронного письма

app = FastAPI()  # Создаем экземпляр приложения FastAPI

# Настройка CORS (нужна, чтобы фронтенд на порту 3000 мог общаться с бэкендом на порту 8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Разрешаем запросы с любых адресов
    allow_methods=["*"],  # Разрешаем любые методы (GET, POST, PUT, DELETE)
    allow_headers=["*"],  # Разрешаем любые заголовки
)

# Словарь с параметрами подключения к базе данных Docker
DB_PARAMS = {
    "host": "todo-db",  # Имя контейнера базы данных внутри сети Docker
    "database": "postgres",  # Имя базы данных
    "user": "postgres",  # Имя пользователя
    "password": "mysecretpassword"  # Пароль от базы
}

# Данные для доступа к почтовому серверу Gmail
EMAIL_USER = "v95063199@gmail.com"  # Твой адрес почты
EMAIL_PASS = "jgkygwghhlnglndp"  # 16-значный пароль приложения (App Password)

# Схема данных для задачи (ожидаем от фронтенда объект с полем title)
class Task(BaseModel):
    title: str

# Эндпоинт для получения всех задач (Метод GET)
@app.get("/tasks")
def get_tasks():
    conn = psycopg2.connect(**DB_PARAMS)  # Устанавливаем соединение с базой
    cur = conn.cursor()  # Создаем курсор для выполнения SQL-запросов
    cur.execute("SELECT id, title FROM tasks ORDER BY id;")  # Выполняем SQL-запрос на выборку всех задач
    rows = cur.fetchall()  # Забираем все строки результата из базы
    cur.close()  # Закрываем курсор
    conn.close()  # Закрываем соединение с базой
    return [{"id": r[0], "title": r[1]} for r in rows]  # Возвращаем данные в виде списка словарей

# Эндпоинт для детального просмотра одной задачи по её ID
@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    conn = psycopg2.connect(**DB_PARAMS)  # Подключаемся к базе
    cur = conn.cursor()  # Создаем курсор
    cur.execute("SELECT id, title FROM tasks WHERE id = %s;", (task_id,))  # Ищем задачу по ID
    row = cur.fetchone()  # Забираем одну найденную строку
    cur.close(); conn.close()  # Закрываем ресурсы
    if row: return {"id": row[0], "title": row[1]}  # Если нашли — возвращаем данные
    raise HTTPException(status_code=404, detail="Task not found")  # Если нет — выбрасываем ошибку 404

# Эндпоинт для добавления новой задачи (Метод POST)
@app.post("/tasks")
def add_task(task: Task):
    conn = psycopg2.connect(**DB_PARAMS)  # Подключаемся к базе
    cur = conn.cursor()  # Создаем курсор
    cur.execute("INSERT INTO tasks (title) VALUES (%s);", (task.title,))  # Вставляем новую задачу в таблицу
    conn.commit()  # Обязательно сохраняем изменения в базе
    cur.close(); conn.close()  # Закрываем соединение
    return {"status": "success"}  # Возвращаем статус успешного выполнения

# Эндпоинт для обновления (редактирования) задачи (Метод PUT)
@app.put("/tasks/{task_id}")
def update_task(task_id: int, task: Task):
    conn = psycopg2.connect(**DB_PARAMS)  # Подключаемся
    cur = conn.cursor()  # Создаем курсор
    cur.execute("UPDATE tasks SET title = %s WHERE id = %s;", (task.title, task_id))  # Обновляем текст по ID
    conn.commit()  # Сохраняем изменения
    cur.close(); conn.close()  # Закрываем ресурсы
    return {"status": "updated"}  # Подтверждаем обновление

# Эндпоинт для удаления задачи (Метод DELETE)
@app.delete("/tasks/{task_id}")
def delete_task(task_id: int):
    conn = psycopg2.connect(**DB_PARAMS)  # Подключаемся
    cur = conn.cursor()  # Создаем курсор
    cur.execute("DELETE FROM tasks WHERE id = %s;", (task_id,))  # Удаляем строку из базы по ID
    conn.commit()  # Сохраняем изменения
    cur.close(); conn.close()  # Закрываем ресурсы
    return {"status": "deleted"}  # Подтверждаем удаление

# ЛАБОРАТОРНАЯ 4: Работа с SMTP (Отправка письма)
@app.post("/mail/send/{task_id}")
def send_via_smtp(task_id: int):
    conn = psycopg2.connect(**DB_PARAMS); cur = conn.cursor()  # Подключаемся к базе
    cur.execute("SELECT title FROM tasks WHERE id = %s;", (task_id,))  # Берем заголовок задачи для письма
    task = cur.fetchone()  # Получаем результат
    cur.close(); conn.close()  # Закрываем базу
    
    if not task: return {"error": "Task not found"}  # Проверяем, существует ли такая задача

    msg = MIMEText(f"Напоминание о задаче из ToDo App: {task[0]}")  # Создаем текст письма с заголовком задачи
    msg['Subject'] = 'ToDo Task Notification'  # Указываем тему письма
    msg['From'], msg['To'] = EMAIL_USER, EMAIL_USER  # Указываем отправителя и получателя (себе же)

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:  # Подключаемся к SMTP серверу Google на порт 587
            server.starttls()  # Устанавливаем защищенное соединение (TLS)
            server.login(EMAIL_USER, EMAIL_PASS)  # Авторизуемся с помощью логина и пароля приложения
            server.send_message(msg)  # Отправляем сформированное письмо
        return {"status": "SMTP: Письмо успешно отправлено!"}  # Возвращаем успех
    except Exception as e:
        return {"error": str(e)}  # Если ошибка — возвращаем её описание

# ЛАБОРАТОРНАЯ 4: Работа с IMAP (Проверка ящика)
@app.get("/mail/imap")
def test_imap():
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")  # Подключаемся к IMAP серверу через SSL (порт 993)
        mail.login(EMAIL_USER, EMAIL_PASS)  # Входим в аккаунт
        mail.select("inbox")  # Выбираем папку "Входящие"
        _, data = mail.search(None, 'ALL')  # Ищем все сообщения в папке
        count = len(data[0].split())  # Подсчитываем количество найденных ID писем
        mail.logout()  # Выходим из системы
        return {"status": f"IMAP: Соединение установлено. Писем в ящике: {count}"}  # Возвращаем результат
    except Exception as e: return {"error": str(e)}  # Возвращаем ошибку при сбое

# ЛАБОРАТОРНАЯ 4: Работа с POP3 (Статистика ящика)
@app.get("/mail/pop3")
def test_pop3():
    try:
        server = poplib.POP3_SSL("pop.gmail.com")  # Подключаемся к POP3 серверу через SSL (порт 995)
        server.user(EMAIL_USER)  # Передаем имя пользователя
        server.pass_(EMAIL_PASS)  # Передаем пароль приложения
        count, size = server.stat()  # Запрашиваем количество писем и их общий объем в байтах
        server.quit()  # Разрываем соединение
        return {"status": f"POP3: В ящике {count} писем, общий объем {size} байт"}  # Возвращаем статистику
    except Exception as e: return {"error": str(e)}  # Возвращаем ошибку при сбое """
    