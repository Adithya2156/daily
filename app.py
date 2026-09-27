"""
Daily — a minimalist notes & reminders app.

This is the ONLY Python file in the project. It does three jobs:
  1. Talks to the SQLite database (init_db, get_db, and small helper functions)
  2. Defines Flask routes (the URLs the browser can visit or POST to)
  3. Renders Jinja2 templates, passing them the data they need

Flask concept notes are sprinkled through as comments — look for "FLASK NOTE".
"""

from flask import Flask, render_template, request, redirect, url_for, flash, session
from functools import wraps
import sqlite3
import os
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash

# FLASK NOTE: __name__ tells Flask where this file lives, so it can find the
# templates/ and static/ folders that sit next to it.
app = Flask(__name__)

# In production, set the SECRET_KEY environment variable on Render.
# Locally it falls back to the dev key.
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-this-in-production")

DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")


# ---------------------------------------------------------------------------
# DATABASE HELPERS
# ---------------------------------------------------------------------------

def get_db():
    """Open a new connection to the SQLite file.

    We open a fresh connection per request instead of keeping one global
    connection around — SQLite connections aren't safe to share across
    Flask's request threads.
    """
    conn = sqlite3.connect(DATABASE)
    # This makes rows behave like dictionaries (row["title"]) instead of
    # plain tuples (row[0]) — much easier to read in templates.
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the users, notes, and reminders tables if they don't exist yet.

    Because this only runs CREATE TABLE IF NOT EXISTS, it's safe to call
    every time the app starts — existing data is never wiped, which is why
    notes/reminders survive a server restart.
    """
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            important INTEGER NOT NULL DEFAULT 0,
            reminder_date TEXT,
            reminder_time TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            reminder_date TEXT NOT NULL,
            reminder_time TEXT,
            completed INTEGER NOT NULL DEFAULT 0,
            important INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    conn.commit()
    conn.close()


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def today_iso():
    return date.today().isoformat()


# ---------------------------------------------------------------------------
# AUTH HELPERS
# ---------------------------------------------------------------------------

def login_required(f):
    """Decorator that redirects to /login if the user is not signed in."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


def get_current_user_id():
    """Return the logged-in user's id from the session."""
    return session.get("user_id")


# ---------------------------------------------------------------------------
# ROUTES — AUTH (LOGIN / SIGNUP / LOGOUT)
# ---------------------------------------------------------------------------

@app.route("/signup", methods=["GET", "POST"])
def signup():
    """Registration page — create a new account."""
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        confirm = request.form.get("confirm_password", "").strip()

        if not username or not password:
            flash("Username and password are required.", "error")
            return redirect(url_for("signup"))

        if len(username) < 3:
            flash("Username must be at least 3 characters.", "error")
            return redirect(url_for("signup"))

        if len(password) < 4:
            flash("Password must be at least 4 characters.", "error")
            return redirect(url_for("signup"))

        if password != confirm:
            flash("Passwords don't match.", "error")
            return redirect(url_for("signup"))

        conn = get_db()
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()

        if existing:
            conn.close()
            flash("That username is already taken.", "error")
            return redirect(url_for("signup"))

        password_hash = generate_password_hash(password)
        conn.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (username, password_hash, now_iso()),
        )
        conn.commit()

        # Auto-login after signup.
        user = conn.execute(
            "SELECT id, username FROM users WHERE username = ?", (username,)
        ).fetchone()
        conn.close()

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        flash(f"Welcome, {username}! Your account is ready.", "success")
        return redirect(url_for("index"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Login page — authenticate an existing user."""
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not password:
            flash("Please enter both username and password.", "error")
            return redirect(url_for("login"))

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        conn.close()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "error")
            return redirect(url_for("login"))

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        flash(f"Welcome back, {username}!", "success")
        return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    """Clear the session and redirect to login."""
    session.clear()
    flash("You've been logged out.", "success")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# ROUTES — DASHBOARD
# ---------------------------------------------------------------------------

@app.route("/")
@login_required
def index():
    """Home/dashboard: greeting, today's stats, quick note, today's reminders, recent notes."""
    conn = get_db()
    today = today_iso()
    uid = get_current_user_id()

    notes_today = conn.execute(
        "SELECT COUNT(*) FROM notes WHERE user_id = ? AND substr(created_at, 1, 10) = ?", (uid, today)
    ).fetchone()[0]

    pending_reminders = conn.execute(
        "SELECT COUNT(*) FROM reminders WHERE user_id = ? AND completed = 0", (uid,)
    ).fetchone()[0]

    completed_today = conn.execute(
        "SELECT COUNT(*) FROM reminders WHERE user_id = ? AND completed = 1 AND reminder_date = ?", (uid, today)
    ).fetchone()[0]

    todays_reminders = conn.execute(
        "SELECT * FROM reminders WHERE user_id = ? AND reminder_date = ? ORDER BY completed ASC, reminder_time ASC",
        (uid, today),
    ).fetchall()

    recent_notes = conn.execute(
        "SELECT * FROM notes WHERE user_id = ? ORDER BY created_at DESC LIMIT 6", (uid,)
    ).fetchall()

    conn.close()

    # Greeting changes with the time of day.
    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good morning"
    elif hour < 18:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    return render_template(
        "index.html",
        greeting=greeting,
        today_display=datetime.now().strftime("%A, %B %d"),
        notes_today=notes_today,
        pending_reminders=pending_reminders,
        completed_today=completed_today,
        todays_reminders=todays_reminders,
        recent_notes=recent_notes,
        active_page="today",
    )


# ---------------------------------------------------------------------------
# ROUTES — NOTES
# ---------------------------------------------------------------------------

@app.route("/notes")
@login_required
def notes():
    """Full notes list page."""
    conn = get_db()
    uid = get_current_user_id()
    all_notes = conn.execute(
        "SELECT * FROM notes WHERE user_id = ? ORDER BY created_at DESC", (uid,)
    ).fetchall()
    conn.close()
    return render_template("notes.html", notes=all_notes, active_page="notes")


@app.route("/notes/create", methods=["POST"])
@login_required
def create_note():
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    important = 1 if request.form.get("important") else 0
    reminder_date = request.form.get("reminder_date") or None
    reminder_time = request.form.get("reminder_time") or None

    # FLASK NOTE: always validate on the server too — a user can submit a
    # form with client-side validation removed via devtools.
    if not title or not content:
        flash("A note needs both a title and some content.", "error")
        return redirect(request.referrer or url_for("index"))

    conn = get_db()
    timestamp = now_iso()
    conn.execute(
        """INSERT INTO notes (user_id, title, content, created_at, updated_at, important, reminder_date, reminder_time)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (get_current_user_id(), title, content, timestamp, timestamp, important, reminder_date, reminder_time),
    )
    conn.commit()
    conn.close()
    flash("Note saved.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/notes/edit/<int:note_id>", methods=["POST"])
@login_required
def edit_note(note_id):
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    important = 1 if request.form.get("important") else 0
    reminder_date = request.form.get("reminder_date") or None
    reminder_time = request.form.get("reminder_time") or None

    if not title or not content:
        flash("A note needs both a title and some content.", "error")
        return redirect(request.referrer or url_for("notes"))

    conn = get_db()
    conn.execute(
        """UPDATE notes SET title = ?, content = ?, updated_at = ?, important = ?,
           reminder_date = ?, reminder_time = ? WHERE id = ? AND user_id = ?""",
        (title, content, now_iso(), important, reminder_date, reminder_time, note_id, get_current_user_id()),
    )
    conn.commit()
    conn.close()
    flash("Note updated.", "success")
    return redirect(request.referrer or url_for("notes"))


@app.route("/notes/delete/<int:note_id>", methods=["POST"])
@login_required
def delete_note(note_id):
    conn = get_db()
    conn.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, get_current_user_id()))
    conn.commit()
    conn.close()
    flash("Note deleted.", "success")
    return redirect(request.referrer or url_for("notes"))


# ---------------------------------------------------------------------------
# ROUTES — REMINDERS
# ---------------------------------------------------------------------------

@app.route("/reminders")
@login_required
def reminders():
    """Full reminders page, split into upcoming and completed."""
    conn = get_db()
    uid = get_current_user_id()
    upcoming = conn.execute(
        "SELECT * FROM reminders WHERE user_id = ? AND completed = 0 ORDER BY reminder_date ASC, reminder_time ASC",
        (uid,),
    ).fetchall()
    completed = conn.execute(
        "SELECT * FROM reminders WHERE user_id = ? AND completed = 1 ORDER BY reminder_date DESC",
        (uid,),
    ).fetchall()
    conn.close()
    return render_template(
        "reminders.html", upcoming=upcoming, completed=completed, active_page="reminders"
    )


@app.route("/reminders/create", methods=["POST"])
@login_required
def create_reminder():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    reminder_date = request.form.get("reminder_date") or today_iso()
    reminder_time = request.form.get("reminder_time") or None
    important = 1 if request.form.get("important") else 0

    if not title:
        flash("A reminder needs a title.", "error")
        return redirect(request.referrer or url_for("index"))

    conn = get_db()
    conn.execute(
        """INSERT INTO reminders (user_id, title, description, reminder_date, reminder_time, completed, important, created_at)
           VALUES (?, ?, ?, ?, ?, 0, ?, ?)""",
        (get_current_user_id(), title, description, reminder_date, reminder_time, important, now_iso()),
    )
    conn.commit()
    conn.close()
    flash("Reminder created.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/reminders/edit/<int:reminder_id>", methods=["POST"])
@login_required
def edit_reminder(reminder_id):
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    reminder_date = request.form.get("reminder_date") or today_iso()
    reminder_time = request.form.get("reminder_time") or None
    important = 1 if request.form.get("important") else 0

    if not title:
        flash("A reminder needs a title.", "error")
        return redirect(request.referrer or url_for("reminders"))

    conn = get_db()
    conn.execute(
        """UPDATE reminders SET title = ?, description = ?, reminder_date = ?,
           reminder_time = ?, important = ? WHERE id = ? AND user_id = ?""",
        (title, description, reminder_date, reminder_time, important, reminder_id, get_current_user_id()),
    )
    conn.commit()
    conn.close()
    flash("Reminder updated.", "success")
    return redirect(request.referrer or url_for("reminders"))


@app.route("/reminders/delete/<int:reminder_id>", methods=["POST"])
@login_required
def delete_reminder(reminder_id):
    conn = get_db()
    conn.execute("DELETE FROM reminders WHERE id = ? AND user_id = ?", (reminder_id, get_current_user_id()))
    conn.commit()
    conn.close()
    flash("Reminder deleted.", "success")
    return redirect(request.referrer or url_for("reminders"))


@app.route("/reminders/complete/<int:reminder_id>", methods=["POST"])
@login_required
def toggle_reminder(reminder_id):
    """Flip a reminder between completed / not completed."""
    conn = get_db()
    row = conn.execute(
        "SELECT completed FROM reminders WHERE id = ? AND user_id = ?",
        (reminder_id, get_current_user_id()),
    ).fetchone()
    if row is not None:
        new_state = 0 if row["completed"] else 1
        conn.execute(
            "UPDATE reminders SET completed = ? WHERE id = ? AND user_id = ?",
            (new_state, reminder_id, get_current_user_id()),
        )
        conn.commit()
    conn.close()
    return redirect(request.referrer or url_for("index"))


# ---------------------------------------------------------------------------
# ENTRY POINT
# ---------------------------------------------------------------------------

# Always create tables on startup — works for both `python app.py` and gunicorn.
init_db()

if __name__ == "__main__":
    # debug=True gives auto-reload and helpful error pages during development.
    # Turn this off before deploying anywhere public.
    app.run(debug=True)
