from datetime import date, timedelta
import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required

# Configure application
app = Flask(__name__)

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///data.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


def is_valid_iso_date(value):
    """Return True if value is a valid YYYY-MM-DD date string"""
    if not value:
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def get_user_stats(user_id):
    """Compute daily breakdown, 70% goal days, average completion, streak, and extra highlights"""
    rows = db.execute(
        """
        SELECT task_date,
               COUNT(*) AS total,
               SUM(CASE WHEN is_done = 1 THEN 1 ELSE 0 END) AS done
        FROM tasks
        WHERE user_id = ?
        GROUP BY task_date
        ORDER BY task_date DESC
        """,
        user_id,
    )

    daily_history = []
    qualified_by_date = {}
    total_tasks_all = 0
    done_tasks_all = 0
    qualified_days_count = 0
    pct_sum = 0.0
    best_day_pct = 0.0
    best_day_date = None

    for row in rows:
        total = row["total"] or 0
        done = row["done"] or 0
        pct = round((done / total) * 100, 1) if total > 0 else 0.0
        qualified = total > 0 and pct >= 70.0

        qualified_by_date[row["task_date"]] = qualified
        total_tasks_all += total
        done_tasks_all += done
        pct_sum += pct
        if qualified:
            qualified_days_count += 1

        if best_day_date is None or pct > best_day_pct:
            best_day_pct = pct
            best_day_date = row["task_date"]

        daily_history.append(
            {
                "task_date": row["task_date"],
                "total": total,
                "done": done,
                "pct": pct,
                "qualified": qualified,
            }
        )

    avg_daily_pct = round(pct_sum / len(daily_history), 1) if daily_history else 0.0
    pending_tasks_all = max(total_tasks_all - done_tasks_all, 0)
    overall_completion_pct = (
        round((done_tasks_all / total_tasks_all) * 100, 1) if total_tasks_all > 0 else 0.0
    )
    last_active_date = rows[0]["task_date"] if rows else None

    # Calculate current streak based on consecutive days with >= 70% completion
    streak = 0
    if qualified_by_date:
        today_str = date.today().isoformat()
        yesterday_str = (date.today() - timedelta(days=1)).isoformat()
        earliest_date_str = rows[-1]["task_date"]

        if qualified_by_date.get(today_str):
            current_day = date.today()
        elif qualified_by_date.get(yesterday_str):
            current_day = date.today() - timedelta(days=1)
        else:
            current_day = None

        while current_day is not None:
            day_str = current_day.isoformat()
            if day_str < earliest_date_str:
                break
            if day_str in qualified_by_date:
                if qualified_by_date[day_str]:
                    streak += 1
                    current_day -= timedelta(days=1)
                else:
                    break
            else:
                current_day -= timedelta(days=1)

    return {
        "streak": streak,
        "qualified_days": qualified_days_count,
        "recorded_days": len(daily_history),
        "total_tasks": total_tasks_all,
        "done_tasks": done_tasks_all,
        "pending_tasks": pending_tasks_all,
        "overall_completion_pct": overall_completion_pct,
        "avg_daily_pct": avg_daily_pct,
        "best_day_pct": best_day_pct,
        "best_day_date": best_day_date,
        "last_active_date": last_active_date,
        "daily_history": daily_history,
    }


@app.route("/")
@login_required
def index():
    """Show tasks for selected date (defaults to today), 70% streak status, and quick summary"""
    user_id = session["user_id"]
    today_str = date.today().isoformat()
    requested_date = (request.args.get("date") or "").strip()
    selected_date = requested_date if is_valid_iso_date(requested_date) else today_str
    is_today = selected_date == today_str

    tasks = db.execute(
        """
        SELECT id, title, task_date, is_done
        FROM tasks
        WHERE user_id = ? AND task_date = ?
        ORDER BY id DESC
        """,
        user_id,
        selected_date,
    )

    total_tasks = len(tasks)
    done_tasks = sum(1 for t in tasks if t["is_done"] == 1)
    completion_pct = round((done_tasks / total_tasks) * 100, 1) if total_tasks > 0 else 0.0
    goal_met_today = total_tasks > 0 and completion_pct >= 70.0
    user_stats = get_user_stats(user_id)

    return render_template(
        "index.html",
        tasks=tasks,
        today=today_str,
        selected_date=selected_date,
        is_today=is_today,
        total_tasks=total_tasks,
        done_tasks=done_tasks,
        completion_pct=completion_pct,
        goal_met_today=goal_met_today,
        streak=user_stats["streak"],
    )


@app.route("/stats")
@login_required
def stats():
    """Show user performance statistics and daily 70% breakdown"""
    user_stats = get_user_stats(session["user_id"])
    return render_template("stats.html", stats=user_stats)


@app.route("/leaderboard")
@login_required
def leaderboard():
    """Rank users by current streak, 70%+ days, and total completed tasks"""
    users = db.execute("SELECT id, username FROM users")
    rankings = []

    for u in users:
        u_stats = get_user_stats(u["id"])
        rankings.append(
            {
                "user_id": u["id"],
                "username": u["username"],
                "streak": u_stats["streak"],
                "qualified_days": u_stats["qualified_days"],
                "recorded_days": u_stats["recorded_days"],
                "total_tasks": u_stats["total_tasks"],
                "done_tasks": u_stats["done_tasks"],
                "pending_tasks": u_stats["pending_tasks"],
                "overall_completion_pct": u_stats["overall_completion_pct"],
                "avg_daily_pct": u_stats["avg_daily_pct"],
                "best_day_pct": u_stats["best_day_pct"],
                "best_day_date": u_stats["best_day_date"],
                "last_active_date": u_stats["last_active_date"],
            }
        )

    rankings.sort(
        key=lambda item: (
            item["streak"],
            item["qualified_days"],
            item["done_tasks"],
        ),
        reverse=True,
    )

    for idx, entry in enumerate(rankings, start=1):
        entry["rank"] = idx

    return render_template(
        "leaderboard.html",
        rankings=rankings,
        current_user_id=session["user_id"],
    )


@app.route("/add", methods=["POST"])
@login_required
def add_task():
    """Add a new task for today"""
    title = (request.form.get("title") or "").strip()
    if not title:
        return apology("must provide task title", 400)

    today_str = date.today().isoformat()
    db.execute(
        "INSERT INTO tasks (user_id, title, task_date, is_done) VALUES (?, ?, ?, 0)",
        session["user_id"],
        title,
        today_str,
    )
    flash("Task added for today.", "success")
    return redirect("/")


@app.route("/edit/<int:task_id>", methods=["POST"])
@login_required
def edit_task(task_id):
    """Update the title of an existing user task if changed"""
    new_title = (request.form.get("title") or "").strip()
    if not new_title:
        return apology("must provide task title", 400)

    rows = db.execute(
        "SELECT id, title, task_date FROM tasks WHERE id = ? AND user_id = ?",
        task_id,
        session["user_id"],
    )
    if len(rows) != 1:
        return apology("task not found", 404)

    old_title = (rows[0]["title"] or "").strip()
    task_date = rows[0]["task_date"]
    today_str = date.today().isoformat()
    redirect_url = "/" if task_date == today_str else f"/?date={task_date}"

    if new_title == old_title:
        flash("No changes made to the task title.", "info")
        return redirect(redirect_url)

    db.execute(
        "UPDATE tasks SET title = ? WHERE id = ? AND user_id = ?",
        new_title,
        task_id,
        session["user_id"],
    )
    flash("Task title updated.", "success")
    return redirect(redirect_url)


@app.route("/toggle/<int:task_id>", methods=["POST"])
@login_required
def toggle_task(task_id):
    """Toggle task completion status between 0 and 1 only for today's tasks"""
    rows = db.execute(
        "SELECT id, is_done, task_date FROM tasks WHERE id = ? AND user_id = ?",
        task_id,
        session["user_id"],
    )
    if len(rows) != 1:
        return apology("task not found", 404)

    task_date = rows[0]["task_date"]
    today_str = date.today().isoformat()
    if task_date != today_str:
        flash("Status changes are only allowed for today's tasks.", "warning")
        return redirect(f"/?date={task_date}")

    new_status = 0 if rows[0]["is_done"] == 1 else 1
    db.execute(
        "UPDATE tasks SET is_done = ? WHERE id = ? AND user_id = ?",
        new_status,
        task_id,
        session["user_id"],
    )
    flash(
        "Task marked as completed." if new_status == 1 else "Task marked as pending.",
        "info",
    )
    return redirect("/")


@app.route("/delete/<int:task_id>", methods=["POST"])
@login_required
def delete_task(task_id):
    """Delete a user's task only if it belongs to today"""
    rows = db.execute(
        "SELECT id, task_date FROM tasks WHERE id = ? AND user_id = ?",
        task_id,
        session["user_id"],
    )
    if len(rows) != 1:
        return apology("task not found", 404)

    task_date = rows[0]["task_date"]
    today_str = date.today().isoformat()
    if task_date != today_str:
        flash("Deleting tasks is only allowed for today's tasks.", "warning")
        return redirect(f"/?date={task_date}")

    db.execute(
        "DELETE FROM tasks WHERE id = ? AND user_id = ?",
        task_id,
        session["user_id"],
    )
    flash("Task deleted.", "warning")
    return redirect("/")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""
    session.clear()

    if request.method == "POST":
        if not request.form.get("username"):
            return apology("must provide username", 403)
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        session["user_id"] = rows[0]["id"]
        flash("Welcome back!", "success")
        return redirect("/")
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect("/")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username:
            return apology("must provide username", 400)
        if not password:
            return apology("must provide password", 400)
        if not confirmation:
            return apology("must confirm password", 400)
        if password != confirmation:
            return apology("passwords do not match", 400)

        hash_pw = generate_password_hash(password)

        try:
            new_user_id = db.execute(
                "INSERT INTO users (username, hash) VALUES (?, ?)",
                username,
                hash_pw,
            )
        except ValueError:
            return apology("username already exists", 400)

        session["user_id"] = new_user_id
        flash("Account created successfully!", "success")
        return redirect("/")
    else:
        return render_template("register.html")