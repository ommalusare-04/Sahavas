import os
import re
import uuid
from functools import wraps
from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, jsonify, g)
from werkzeug.security import generate_password_hash, check_password_hash
import pymysql
from pymysql.cursors import DictCursor

from config import Config

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)



# ---- Pune-only scope ----
SCOPE_CITY = "Pune"

# ============ Lifestyle field definitions ============
LIFESTYLE_VALID = {
    "cleanliness":    ["Very Tidy", "Tidy", "Relaxed", "Messy"],
    "sleep_schedule": ["Early Bird", "Flexible", "Night Owl"],
    "food_habit":     ["Veg", "Eggetarian", "Non-Veg", "Vegan"],
    "smoking":        ["Non-Smoker", "Occasional", "Regular"],
    "drinking":       ["Never", "Socially", "Regularly"],
    "social_style":   ["Introvert", "Balanced", "Extrovert"],
    "guests":         ["Rarely", "Sometimes", "Often"],
    "work_type":      ["Student", "Working Professional", "Freelancer", "Other"],
    "pets":           ["No Pets", "Pet Friendly", "Have Pets"],
}

# ============ DB helpers ============
def get_db():
    if "db" not in g:
        g.db = pymysql.connect(
            host=app.config["MYSQL_HOST"], port=app.config["MYSQL_PORT"],
            user=app.config["MYSQL_USER"], password=app.config["MYSQL_PASSWORD"],
            database=app.config["MYSQL_DB"], cursorclass=DictCursor,
            autocommit=True, charset="utf8mb4",
        )
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=None, one=False):
    with get_db().cursor() as cur:
        cur.execute(sql, params or ())
        return cur.fetchone() if one else cur.fetchall()


def execute(sql, params=None):
    with get_db().cursor() as cur:
        cur.execute(sql, params or ())
        return cur.lastrowid


# ============ Compatibility helper (needed by register) ============
def clean_lifestyle(form):
    out = {}
    for field, valid in LIFESTYLE_VALID.items():
        v = form.get(field, "").strip()
        out[field] = v if v in valid else None
    out["bio"] = (form.get("bio", "") or "").strip()[:1000] or None
    return out


# ============ Validation ============
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
NAME_RE  = re.compile(r"^[A-Za-z\s\.\-']+$")


def validate_registration(name, email, password):
    errors = []
    if not name:
        errors.append("Full name is required.")
    elif len(name) < 2 or len(name) > 120:
        errors.append("Name must be 2–120 characters.")
    elif not NAME_RE.match(name):
        errors.append("Name can only contain letters, spaces, dots, hyphens and apostrophes.")
    if not email:
        errors.append("Email is required.")
    elif not EMAIL_RE.match(email):
        errors.append("Please enter a valid email address.")
    if not password:
        errors.append("Password is required.")
    elif len(password) < 8:
        errors.append("Password must be at least 8 characters.")
    elif not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        errors.append("Password must include at least one letter and one number.")
    return errors

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "seeker")
        if role not in ("seeker", "owner"):
            role = "seeker"
        errors = validate_registration(name, email, password)
        if not errors and query("SELECT id FROM users WHERE email=%s", (email,), one=True):
            errors.append("That email is already registered. Try signing in instead.")
        if errors:
            for e in errors:
                flash(e, "error")
        else:
            ls = clean_lifestyle(request.form) if role == "seeker" else \
                 {"bio": None, **{f: None for f in LIFESTYLE_VALID}}
            execute("""
                INSERT INTO users (name, email, password_hash, role,
                    cleanliness, sleep_schedule, food_habit, smoking, drinking,
                    social_style, guests, work_type, pets, bio)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (name, email, generate_password_hash(password), role,
                  ls["cleanliness"], ls["sleep_schedule"], ls["food_habit"], ls["smoking"],
                  ls["drinking"], ls["social_style"], ls["guests"], ls["work_type"],
                  ls["pets"], ls["bio"]))
            flash("Account created — please log in.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")



@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ============ Auth routes ============
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = query("SELECT * FROM users WHERE email=%s", (email,), one=True)
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Invalid email or password", "error")
    return render_template("login.html")

