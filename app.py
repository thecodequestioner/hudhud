from pathlib import Path
from threading import Lock
import logging
import os
import secrets
import sqlite3
import tempfile

from collections import deque
from time import monotonic
import hashlib
from werkzeug.middleware.proxy_fix import ProxyFix

import pandas as pd
from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, url_for

from google_drive_utils import download_file_from_google_drive, upload_file_to_google_drive
from input_validation import LANGUAGES, safe_web_url, utc_now_text, validate_feedback_form, validate_program_form
from sql_statements import (
    command_create_table_feedback,
    ddl_commnad_list,
    query_select_chosen_program,
    query_select_chosen_provider,
    query_select_program_with_provider,
)

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
DB_PROGRAMS = BASE_DIR / "programs.db"
DB_SUBMISSIONS = BASE_DIR / "submissions.db"
DB_FEEDBACK = BASE_DIR / "feedback.db"
FILE_ID_PROGRAMS = os.getenv("FILE_ID_PROGRAMS")
FILE_ID_SUBMISSIONS = os.getenv("FILE_ID_SUBMISSIONS")
FILE_ID_FEEDBACK = os.getenv("FILE_ID_FEEDBACK")

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
app.config["MAX_CONTENT_LENGTH"] = 128 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
IS_PRODUCTION = os.getenv("APP_ENV", "").lower() == "production" or bool(os.getenv("RENDER"))
app.config["SESSION_COOKIE_SECURE"] = IS_PRODUCTION

secret_key = os.getenv("FLASK_SECRET_KEY")
if IS_PRODUCTION:
    required_environment = [
        "FLASK_SECRET_KEY", "GOOGLE_APPLICATION_CREDENTIALS",
        "FILE_ID_PROGRAMS", "FILE_ID_SUBMISSIONS", "FILE_ID_FEEDBACK",
    ]
    missing_environment = [name for name in required_environment if not os.getenv(name)]
    if missing_environment:
        raise RuntimeError("Missing required production settings: " + ", ".join(missing_environment))
app.secret_key = secret_key or secrets.token_hex(32)

# This lock only coordinates threads in this one process. Run one web worker.
WRITE_LOCK = Lock()

RATE_LIMITS = {"submit": 10, "feedback": 20}
RATE_WINDOW = 60 * 60  # one hour
RATE_EVENTS = {}
RATE_LOCK = Lock()
RATE_SALT = secrets.token_bytes(32)


def rate_limited(form_type):
    now = monotonic()
    address = request.remote_addr or "unknown"
    address_hash = hashlib.sha256(RATE_SALT + address.encode()).hexdigest()
    key = (form_type, address_hash)

    with RATE_LOCK:
        for old_key in list(RATE_EVENTS):
            events = RATE_EVENTS[old_key]
            while events and now - events[0] >= RATE_WINDOW:
                events.popleft()
            if not events:
                del RATE_EVENTS[old_key]

        events = RATE_EVENTS.setdefault(key, deque())
        if len(events) >= RATE_LIMITS[form_type]:
            return True

        events.append(now)
        return False



def get_db_connection(path):
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def check_database(path, required_tables=()):
    path = Path(path)
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError("The database file is missing or empty.")
    conn = sqlite3.connect(str(path), timeout=15)
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError("The database integrity check failed.")
        existing = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = set(required_tables) - existing
        if missing:
            raise RuntimeError("The database is missing required tables: " + ", ".join(sorted(missing)))
    finally:
        conn.close()


def ensure_program_database():
    required = {"tbl_program", "tbl_provider", "tbl_provider_assignment", "tbl_program_language", "tbl_language"}
    if DB_PROGRAMS.is_file() and DB_PROGRAMS.stat().st_size:
        check_database(DB_PROGRAMS, required)
        return
    if not FILE_ID_PROGRAMS:
        raise RuntimeError("FILE_ID_PROGRAMS is not configured and no local database exists.")
    download_file_from_google_drive(FILE_ID_PROGRAMS, DB_PROGRAMS)
    check_database(DB_PROGRAMS, required)


def ensure_write_schema(conn, kind):
    if kind == "submit":
        for ddl in ddl_commnad_list:
            conn.execute(ddl)
    if kind == "feedback":
        conn.execute(command_create_table_feedback)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS app_submission_receipts ("
        "submission_key TEXT PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    conn.commit()


def valid_submission_key(value):
    return bool(value and 20 <= len(value) <= 100 and all(ch.isascii() and (ch.isalnum() or ch in "_-") for ch in value))


def write_database(kind, file_id, local_path, submission_key, operation):
    """Apply one write to a fresh Drive copy, then publish only after upload succeeds."""
    with WRITE_LOCK:
        work_path = None
        use_drive = bool(file_id)
        if IS_PRODUCTION and not file_id:
            raise RuntimeError("The Google Drive file ID is required in production.")
        if use_drive:
            fd, name = tempfile.mkstemp(prefix=local_path.stem + ".work-", suffix=".db", dir=str(BASE_DIR))
            os.close(fd)
            os.unlink(name)
            work_path = Path(name)
            try:
                download_file_from_google_drive(file_id, work_path)
            except Exception:
                if work_path.exists():
                    work_path.unlink()
                raise
            target_path = work_path
        else:
            target_path = Path(local_path)

        conn = None
        try:
            if target_path.exists() and target_path.stat().st_size:
                check_database(target_path)
            conn = get_db_connection(target_path)
            ensure_write_schema(conn, kind)
            existing = conn.execute(
                "SELECT 1 FROM app_submission_receipts WHERE submission_key = ?",
                (submission_key,),
            ).fetchone()
            if existing:
                conn.close()
                conn = None
                if use_drive:
                    os.replace(work_path, local_path)
                return "duplicate"

            conn.execute("BEGIN IMMEDIATE")
            result = operation(conn)
            conn.execute(
                "INSERT INTO app_submission_receipts(submission_key) VALUES (?)",
                (submission_key,),
            )
            conn.commit()
            conn.close()
            conn = None

            if use_drive:
                upload_file_to_google_drive(file_id, str(work_path))
                os.replace(work_path, local_path)
            return result
        except Exception:
            if conn is not None:
                conn.rollback()
                conn.close()
            raise
        finally:
            if work_path is not None and work_path.exists():
                work_path.unlink()


def submission_form_context(submission_key=None):
    return {"submission_key": submission_key or secrets.token_urlsafe(24)}


def database_unavailable():
    logger.exception("Database operation failed.")
    abort(503)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    return response


@app.errorhandler(413)
def too_large(_error):
    return "The form is too large. Please shorten the text and try again.", 413


@app.errorhandler(503)
def unavailable(_error):
    return render_template("service_unavailable.html"), 503


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/find", methods=["GET"])
def find():
    try:
        ensure_program_database()
        conn = get_db_connection(DB_PROGRAMS)
        try:
            df = pd.read_sql_query(query_select_program_with_provider, conn, params={"now": utc_now_text()})
        finally:
            conn.close()
    except Exception:
        database_unavailable()

    gender = request.args.get("gender", "")
    level = request.args.get("level", "")
    language = request.args.get("language", "")
    if gender == "female":
        df = df[df["eligible gender"].isin(["female", "any"])]
    elif gender == "male":
        df = df[df["eligible gender"].isin(["male", "any"])]
    elif gender not in {"", "any"}:
        gender = ""
    if level:
        df = df[df["level"] == level]
    if language in LANGUAGES:
        df = df[df["taught in"].str.contains(language, regex=False, na=False)]
    elif language:
        language = ""

    return render_template(
        "find.html",
        combined=df.to_dict(orient="records"),
        gender=gender,
        level=level,
        language=language,
    )


@app.route("/program_details/<int:p_id>")
def program_details(p_id):
    try:
        ensure_program_database()
        conn = get_db_connection(DB_PROGRAMS)
        try:
            program_data = conn.execute(query_select_chosen_program, {"p_id": p_id}).fetchone()
            provider_data = conn.execute(query_select_chosen_provider, {"p_id": p_id}).fetchall()
        finally:
            conn.close()
    except Exception:
        database_unavailable()
    if not program_data:
        return render_template("not_found.html"), 404

    program = list(program_data)
    program[13] = safe_web_url(program[13])
    providers = []
    for row in provider_data:
        provider = list(row)
        provider[6] = safe_web_url(provider[6])
        providers.append(provider)
    return render_template("program_details.html", program=program, providers=providers)


def insert_program(conn, fields):
    cursor = conn.execute(
        "INSERT INTO tbl_provider (pr_name, pr_description, pr_type, city, country, pr_url, pr_note) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (fields["pr_name"], fields["pr_description"], fields["pr_type"], fields["city"],
         fields["country"], fields["pr_url"], fields["pr_note"]),
    )
    provider_id = cursor.lastrowid
    cursor = conn.execute(
        "INSERT INTO tbl_program (pm_name, pm_description, level, pm_type, theme, duration, duration_type, "
        "eligible_gender, app_start_date, app_end_date, start_date, end_date, pm_url, delivery, "
        "instruction_medium, pm_note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (fields["pm_name"], fields["pm_description"], fields["level"], fields["pm_type"],
         fields["theme"], fields["duration"], fields["duration_type"], fields["eligible_gender"],
         fields["app_start_date"], fields["app_end_date"], fields["start_date"], fields["end_date"],
         fields["pm_url"], fields["delivery"], fields["instruction_medium"], fields["pm_note"]),
    )
    program_id = cursor.lastrowid
    conn.execute(
        "INSERT INTO tbl_provider_assignment (program_id, provider_id) VALUES (?, ?)",
        (program_id, provider_id),
    )
    return program_id


@app.route("/submit", methods=["GET", "POST"])
def submit():
    if request.method == "GET":
        return render_template("submit.html", **submission_form_context())

    submission_key = request.form.get("submission_key", "")
    if not valid_submission_key(submission_key):
        flash("Please reload the form and submit it again.", "error")
        return render_template("submit.html", **submission_form_context()), 400
    if request.form.get("website", "").strip():
        return redirect(url_for("submit"))
    fields, error = validate_program_form(request.form)
    if error:
        flash(error, "error")
        return render_template("submit.html", **submission_form_context(submission_key)), 400

    if rate_limited("submit"):
        flash("Too many submissions. Please wait before trying again.", "error")
        return render_template(
            "submit.html",
            **submission_form_context(submission_key)
        ), 429

    try:
        result = write_database(
            "submit", FILE_ID_SUBMISSIONS, DB_SUBMISSIONS, submission_key,
            lambda conn: insert_program(conn, fields),
        )
    except Exception:
        logger.exception("Program submission could not be confirmed in Google Drive.")
        flash("We could not confirm the save. You may send this form again using this page; duplicate submissions are checked.", "error")
        return render_template("submit.html", **submission_form_context(submission_key)), 503

    if result == "duplicate":
        flash("This submission was already received; no duplicate was added.", "success")
    else:
        flash("Thank you. Your program information was saved for review.", "success")
    return redirect(url_for("submit"))


@app.route("/feedback", methods=["GET", "POST"])
def feedback():
    if request.method == "GET":
        return render_template("feedback.html", **submission_form_context())

    submission_key = request.form.get("submission_key", "")
    if not valid_submission_key(submission_key):
        flash("Please reload the form and submit it again.", "error")
        return render_template("feedback.html", **submission_form_context()), 400
    if request.form.get("website", "").strip():
        return redirect(url_for("feedback"))
    fields, error = validate_feedback_form(request.form)
    if error:
        flash(error, "error")
        return render_template("feedback.html", **submission_form_context(submission_key)), 400

    if rate_limited("feedback"):
        flash("Too many messages. Please wait before trying again.", "error")
        return render_template(
            "feedback.html",
            **submission_form_context(submission_key)
        ), 429

    def insert_feedback(conn):
        cursor = conn.execute(
            "INSERT INTO tbl_feedback (fb_user, fb_email, fb_message) VALUES (?, ?, ?)",
            (fields["fb_user"], fields["fb_email"], fields["fb_message"]),
        )
        return cursor.lastrowid

    try:
        result = write_database(
            "feedback", FILE_ID_FEEDBACK, DB_FEEDBACK, submission_key, insert_feedback,
        )
    except Exception:
        logger.exception("Feedback could not be confirmed in Google Drive.")
        flash("We could not confirm the save. You may send this form again using this page; duplicate messages are checked.", "error")
        return render_template("feedback.html", **submission_form_context(submission_key)), 503

    if result == "duplicate":
        flash("This message was already received; no duplicate was added.", "success")
    else:
        flash("Thank you. Your message was received.", "success")
    return redirect(url_for("feedback"))


@app.route("/about")
def about():
    return render_template("about.html")


if __name__ == "__main__":
    app.run(debug=False)
