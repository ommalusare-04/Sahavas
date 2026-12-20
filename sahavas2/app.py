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


# ============ Auth helpers ============
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        uid = session.get("user_id")
        if not uid or not current_user():
            session.clear()
            if request.path.startswith("/api/"):
                return jsonify(ok=False, error="Session expired — please log in"), 401
            flash("Your session expired. Please log in again.", "error")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return query("""
        SELECT id, name, email, role, phone, avatar, bio,
               cleanliness, sleep_schedule, food_habit, smoking, drinking,
               social_style, guests, work_type, pets
        FROM users WHERE id=%s
    """, (uid,), one=True)


# (Used by later routes — keep it now so you don't re-add it tomorrow.)
def role_required(*allowed_roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if session.get("role") not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify(ok=False, error="Forbidden"), 403
                flash("You don't have permission to view that page.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.context_processor
def inject_globals():
    user = current_user()
    pending = unread = my_deals = 0
    if user:
        try:
            unread = query(
                "SELECT COUNT(*) c FROM messages WHERE receiver_id=%s AND is_read=0",
                (user["id"],), one=True)["c"]
            if user["role"] == "owner":
                pending = query(
                    "SELECT COUNT(*) c FROM requests WHERE owner_id=%s AND status='pending'",
                    (user["id"],), one=True)["c"]
                my_deals = query(
                    "SELECT COUNT(*) c FROM deals WHERE owner_id=%s "
                    "AND status='pending' AND owner_confirmed=0",
                    (user["id"],), one=True)["c"]
            else:
                my_deals = query(
                    "SELECT COUNT(*) c FROM deals WHERE seeker_id=%s "
                    "AND status='pending' AND seeker_confirmed=0",
                    (user["id"],), one=True)["c"]
        except Exception as e:
            print("[inject_globals]", e)
    return dict(current_user=user, pending_requests=pending,
                unread_messages=unread, my_pending_deals=my_deals,
                scope_city=SCOPE_CITY)


# ============ Validation ============
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
NAME_RE  = re.compile(r"^[A-Za-z\s\.\-']+$")


def validate_registration(name, email, password):
    errors = []
    if not name: errors.append("Full name is required.")
    elif len(name) < 2 or len(name) > 120: errors.append("Name must be 2–120 characters.")
    elif not NAME_RE.match(name): errors.append("Name can only contain letters, spaces, dots, hyphens and apostrophes.")
    if not email: errors.append("Email is required.")
    elif not EMAIL_RE.match(email): errors.append("Please enter a valid email address.")
    if not password: errors.append("Password is required.")
    elif len(password) < 8: errors.append("Password must be at least 8 characters.")
    elif not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        errors.append("Password must include at least one letter and one number.")
    return errors


def clean_lifestyle(form):
    out = {}
    for field, valid in LIFESTYLE_VALID.items():
        v = form.get(field, "").strip()
        out[field] = v if v in valid else None
    out["bio"] = (form.get("bio", "") or "").strip()[:1000] or None
    return out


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


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "seeker")
        if role not in ("seeker", "owner"): role = "seeker"
        errors = validate_registration(name, email, password)
        if not errors and query("SELECT id FROM users WHERE email=%s", (email,), one=True):
            errors.append("That email is already registered. Try signing in instead.")
        if errors:
            for e in errors: flash(e, "error")
        else:
            ls = clean_lifestyle(request.form) if role == "seeker" else {"bio": None, **{f: None for f in LIFESTYLE_VALID}}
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


# ============ Pages ============
@app.route("/")
@app.route("/dashboard")
@login_required
def dashboard():
    uid, role = session["user_id"], session["role"]

    # Global stats
    stats = {
        "total_listings":   query("SELECT COUNT(*) c FROM listings", one=True)["c"],
        "available_rooms":  query("SELECT COUNT(*) c FROM listings WHERE is_active=1", one=True)["c"],
        "successful_deals": query("SELECT COUNT(*) c FROM deals WHERE status='confirmed'", one=True)["c"],
        "avg_rent":         int(query(
            "SELECT COALESCE(AVG(rent),0) a FROM listings WHERE is_active=1",
            one=True)["a"] or 0),
    }

    # Personal confirmed-deals count
    personal = query(
        "SELECT COUNT(*) c FROM deals WHERE %s=%%s AND status='confirmed'"
        % ("owner_id" if role == "owner" else "seeker_id"),
        (uid,), one=True)["c"]

    # Recent confirmed deals (public feed)
    recent_deals = query("""
        SELECT d.*, l.title, l.city, l.area, l.rent,
               s.name AS seeker_name, o.name AS owner_name
        FROM deals d
        JOIN listings l ON l.id = d.listing_id
        JOIN users s ON s.id = d.seeker_id
        JOIN users o ON o.id = d.owner_id
        WHERE d.status = 'confirmed'
        ORDER BY d.confirmed_at DESC
        LIMIT 5
    """)

    return render_template(
        "dashboard.html",
        stats=stats,
        personal_deals=personal,
        recent_deals=recent_deals,
    )


if __name__ == "__main__":
    app.run(debug=True)