from flask import Flask, render_template, request, redirect, url_for, session, flash
from asgiref.wsgi import WsgiToAsgi
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import datetime
app = Flask(__name__)
app.secret_key = "supersecretkey123"
def get_connection():
    conn = sqlite3.connect("database.db", check_same_thread=False, timeout=30)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn
def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE,
            password TEXT
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS news (
            id INTEGER PRIMARY KEY,
            title TEXT,
            text TEXT,
            link TEXT,
            genre TEXT,
            time INTEGER
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY,
            username TEXT,
            news_id INTEGER,
            created_at INTEGER,
            UNIQUE(username, news_id),
            FOREIGN KEY(news_id) REFERENCES news(id) ON DELETE CASCADE
        );
    """)
    conn.commit()
    conn.close()
def get_news():
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    news = conn.execute("SELECT * FROM news ORDER BY time DESC;").fetchall()
    conn.close()
    return news
def get_all_genres():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT genre FROM news;")
    result = cursor.fetchall()
    conn.close()
    genres = [g[0].strip() for g in result if g[0]]
    corrections = {
        "Присшествия": "Происшествия",
        "Социально-политическая ситуация": "Политика",
    }
    cleaned_genres = []
    for g in genres:
        if len(g) > 30 or ":" in g or "\n" in g:
            continue
        g = corrections.get(g, g)
        cleaned_genres.append(g)
    return sorted(set(cleaned_genres))
def get_bookmarked_ids(username: str) -> set[int]:
    """Вернёт множество id новостей, добавленных пользователем в закладки."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT news_id FROM bookmarks WHERE username = ?;",
        (username,)
    ).fetchall()
    conn.close()
    return {row["news_id"] for row in rows}
@app.template_filter("format_time")
def format_time_filter(ts):
    try:
        return datetime.datetime.fromtimestamp(int(ts)).strftime("%H:%M %d.%m.%y")
    except Exception:
        return ts
@app.route("/")
def index():
    if "user" not in session:
        return redirect(url_for("login"))
    news_list = get_news()
    genres = get_all_genres()
    all_genres = [
        "Политика", "Экономика", "Происшествия", "Спорт", "Культура",
        "Наука", "Технологии", "Здоровье", "Путешествия", "Образование",
    ]
    bookmarked_ids = get_bookmarked_ids(session["user"])
    return render_template(
        "index.html",
        news=news_list,
        genres=genres,
        all_genres=all_genres,
        user=session["user"],
        bookmarked_ids=bookmarked_ids,   
    )
@app.post("/bookmark/add/<int:news_id>")
def bookmark_add(news_id: int):
    if "user" not in session:
        return redirect(url_for("login"))
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO bookmarks (username, news_id, created_at) VALUES (?, ?, ?);",
            (session["user"], news_id, int(datetime.datetime.now().timestamp()))
        )
        conn.commit()
    finally:
        conn.close()
    return redirect(request.referrer or url_for("index"))
@app.post("/bookmark/remove/<int:news_id>")
def bookmark_remove(news_id: int):
    if "user" not in session:
        return redirect(url_for("login"))
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM bookmarks WHERE username = ? AND news_id = ?;",
            (session["user"], news_id)
        )
        conn.commit()
    finally:
        conn.close()
    return redirect(request.referrer or url_for("index"))
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if not username or not password:
            flash("Укажите логин и пароль", "danger")
            return render_template("auth.html", mode="register")
        hashed_password = generate_password_hash(password)
        try:
            conn = get_connection()
            conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?);",
                (username, hashed_password),
            )
            conn.commit()
            conn.close()
            session["user"] = username
            return redirect(url_for("index"))
        except sqlite3.IntegrityError:
            flash("Такой пользователь уже существует", "danger")
    return render_template("auth.html", mode="register")
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        conn = get_connection()
        conn.row_factory = sqlite3.Row
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?;",
            (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user"] = username
            return redirect(url_for("index"))
        else:
            flash("Неверный логин или пароль", "danger")
    return render_template("auth.html", mode="login")
@app.route("/logout")
def logout():
    session.pop("user", None)
    flash("Вы вышли из аккаунта", "info")
    return redirect(url_for("login"))
init_db()
app = WsgiToAsgi(app)