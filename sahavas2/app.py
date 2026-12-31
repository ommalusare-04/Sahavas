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

LIFESTYLE_ORDINAL = {
    "cleanliness":    ["Very Tidy", "Tidy", "Relaxed", "Messy"],
    "sleep_schedule": ["Early Bird", "Flexible", "Night Owl"],
    "smoking":        ["Non-Smoker", "Occasional", "Regular"],
    "drinking":       ["Never", "Socially", "Regularly"],
    "social_style":   ["Introvert", "Balanced", "Extrovert"],
    "guests":         ["Rarely", "Sometimes", "Often"],
}

LIFESTYLE_MATRIX = {
    "food_habit": {
        ("Veg","Veg"):100, ("Non-Veg","Non-Veg"):100,
        ("Eggetarian","Eggetarian"):100, ("Vegan","Vegan"):100,
        ("Veg","Eggetarian"):75, ("Veg","Vegan"):85,
        ("Non-Veg","Eggetarian"):50, ("Veg","Non-Veg"):30,
        ("Non-Veg","Vegan"):20, ("Eggetarian","Vegan"):65,
    },
    "work_type": {
        ("Student","Student"):100,
        ("Working Professional","Working Professional"):100,
        ("Freelancer","Freelancer"):100,
        ("Other","Other"):100,
        ("Student","Freelancer"):65,
        ("Working Professional","Freelancer"):75,
        ("Student","Working Professional"):50,
        ("Other","Freelancer"):65,
        ("Student","Other"):50,
        ("Working Professional","Other"):60,
    },
    "pets": {
        ("No Pets","No Pets"):100,
        ("Pet Friendly","Pet Friendly"):100,
        ("Have Pets","Have Pets"):100,
        ("Pet Friendly","No Pets"):60,
        ("Pet Friendly","Have Pets"):80,
        ("No Pets","Have Pets"):30,
    },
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

# ============ File uploads ============
def _save_file(file):
    if not file or not file.filename:
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext in app.config["ALLOWED_IMAGE_EXTENSIONS"]:
        limit, kind = app.config["MAX_IMAGE_BYTES"], "image"
    elif ext in app.config["ALLOWED_VIDEO_EXTENSIONS"]:
        limit, kind = app.config["MAX_VIDEO_BYTES"], "video"
    else:
        raise ValueError(f"Unsupported file type: .{ext}")
    file.stream.seek(0, os.SEEK_END); size = file.stream.tell(); file.stream.seek(0)
    if size > limit:
        raise ValueError(f"File '{file.filename}' exceeds size limit.")
    fname = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], fname))
    return (f"/static/uploads/{fname}", kind)


def save_uploaded_media(files):
    saved = []
    for f in files:
        if f and f.filename:
            r = _save_file(f)
            if r:
                saved.append({"url": r[0], "media_type": r[1]})
    return saved


@app.errorhandler(413)
def too_large(e):
    if request.path.startswith("/api/"):
        return jsonify(ok=False, error="Upload too large."), 413
    return "File too large", 413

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


# ============ Compatibility engine ============
def has_lifestyle_profile(u):
    if not u:
        return False
    filled = sum(1 for f in LIFESTYLE_VALID if u.get(f))
    return filled >= 6


def compute_compat(a, b):
    if not a or not b:
        return None, [], []
    scores, matches, mismatches = [], [], []

    for field, order in LIFESTYLE_ORDINAL.items():
        va, vb = a.get(field), b.get(field)
        if va in order and vb in order:
            d = abs(order.index(va) - order.index(vb))
            s = max(0, 100 - d * 35)
            scores.append(s)
            if d == 0:
                matches.append(field)
            elif d >= 2:
                mismatches.append(field)

    for field, matrix in LIFESTYLE_MATRIX.items():
        va, vb = a.get(field), b.get(field)
        key = (va, vb) if (va, vb) in matrix else (vb, va) if (vb, va) in matrix else None
        if key:
            s = matrix[key]
            scores.append(s)
            if s >= 90:
                matches.append(field)
            elif s <= 40:
                mismatches.append(field)

    if not scores:
        return None, [], []
    return round(sum(scores) / len(scores)), matches, mismatches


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

# ---------- Forgot password ----------
@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = query("SELECT id, name FROM users WHERE email=%s", (email,), one=True)
        if user:
            token = uuid.uuid4().hex
            execute("""INSERT INTO password_resets (user_id, token, expires_at)
                       VALUES (%s, %s, DATE_ADD(NOW(), INTERVAL 1 HOUR))""",
                    (user["id"], token))
            reset_url = url_for("reset_password", token=token, _external=True)
            flash(f"Reset link generated. Open this link to set a new password: {reset_url}", "success")
        else:
            flash("If that email is registered, a reset link has been generated.", "success")
    return render_template("forgot-password.html")


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    row = query("""SELECT pr.*, u.email FROM password_resets pr
                   JOIN users u ON u.id=pr.user_id
                   WHERE pr.token=%s AND pr.used=0 AND pr.expires_at > NOW()""",
                (token,), one=True)
    if not row:
        flash("This reset link is invalid or has expired.", "error")
        return redirect(url_for("forgot_password"))
    if request.method == "POST":
        pw = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        errors = []
        if len(pw) < 8: errors.append("Password must be at least 8 characters.")
        elif not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
            errors.append("Password must include at least one letter and one number.")
        if pw != confirm: errors.append("Passwords do not match.")
        if errors:
            for e in errors: flash(e, "error")
        else:
            execute("UPDATE users SET password_hash=%s WHERE id=%s",
                    (generate_password_hash(pw), row["user_id"]))
            execute("UPDATE password_resets SET used=1 WHERE id=%s", (row["id"],))
            flash("Password updated — please log in.", "success")
            return redirect(url_for("login"))
    return render_template("reset-password.html", token=token)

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

    stats = {
        "total_listings":   query("SELECT COUNT(*) c FROM listings", one=True)["c"],
        "available_rooms":  query("SELECT COUNT(*) c FROM listings WHERE is_active=1", one=True)["c"],
        "successful_deals": query("SELECT COUNT(*) c FROM deals WHERE status='confirmed'", one=True)["c"],
        "avg_rent":         int(query(
            "SELECT COALESCE(AVG(rent),0) a FROM listings WHERE is_active=1",
            one=True)["a"] or 0),
    }

    personal = query(
        "SELECT COUNT(*) c FROM deals WHERE %s=%%s AND status='confirmed'"
        % ("owner_id" if role == "owner" else "seeker_id"),
        (uid,), one=True)["c"]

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


# ============ Find Rooms ============
@app.route("/find-rooms")
@login_required
def find_rooms():
    return render_template("find-rooms.html")

@app.route("/my-listings")
@login_required
@role_required("owner", "admin")
def my_listings():
    listings = query("SELECT * FROM listings WHERE owner_id=%s ORDER BY created_at DESC",
                     (session["user_id"],))
    for l in listings:
        media = query("SELECT url, media_type FROM listing_media WHERE listing_id=%s ORDER BY sort_order, id",
                      (l["id"],))
        l["media"] = media or ([{"url": l["image"], "media_type": "image"}] if l["image"] else [])
    return render_template("my-listings.html", listings=listings)

@app.route("/api/listings")
@login_required
def api_listings():
    sql = "SELECT * FROM listings WHERE is_active=1 AND city=%s"
    params = [SCOPE_CITY]
    area   = request.args.get("area")
    budget = request.args.get("budget", type=int)
    gender = request.args.get("gender")
    rtype  = request.args.get("type")
    sort   = request.args.get("sort", "match")

    if area:   sql += " AND area=%s";    params.append(area)
    if budget: sql += " AND rent<=%s";   params.append(budget)
    if gender: sql += " AND (gender=%s OR gender='Any')"; params.append(gender)
    if rtype:  sql += " AND room_type=%s"; params.append(rtype)

    sql += " ORDER BY " + {"rentLow": "rent ASC", "rentHigh": "rent DESC",
                           "match": "id DESC"}.get(sort, "id DESC")

    rows = query(sql, params)
    for r in rows:
        r["created_at"] = r["created_at"].isoformat() if r["created_at"] else None
        r["match"] = 70 + (r["id"] * 7) % 30
        r["tags"] = [t.strip() for t in (r.get("tags") or "").split(",") if t.strip()]
        media = query(
            "SELECT url, media_type FROM listing_media "
            "WHERE listing_id=%s ORDER BY sort_order, id", (r["id"],))
        if media:
            r["media"] = media
            r["image"] = next((m["url"] for m in media if m["media_type"] == "image"),
                              r.get("image") or "")
        else:
            r["media"] = [{"url": r["image"], "media_type": "image"}] if r["image"] else []
    return jsonify(rows)

@app.route("/api/listings/<int:lid>")
@login_required
def api_listing_detail(lid):
    r = query("SELECT * FROM listings WHERE id=%s", (lid,), one=True)
    if not r: return jsonify(ok=False, error="Not found"), 404
    r["tags"] = [t.strip() for t in (r.get("tags") or "").split(",") if t.strip()]
    r["created_at"] = r["created_at"].isoformat() if r["created_at"] else None
    media = query("SELECT url, media_type FROM listing_media WHERE listing_id=%s ORDER BY sort_order, id", (lid,))
    r["media"] = media or ([{"url": r["image"], "media_type": "image"}] if r["image"] else [])
    owner = query("SELECT name, avatar FROM users WHERE id=%s", (r["owner_id"],), one=True)
    r["owner_name"] = owner["name"] if owner else "Owner"
    return jsonify(r)


@app.route("/api/listings", methods=["POST"])
@login_required
@role_required("owner", "admin")
def api_create_listing():
    image_url, media = "", []
    if request.content_type and request.content_type.startswith("multipart/"):
        d = request.form.to_dict()
        files = request.files.getlist("media_files")
        if len(files) > app.config["MAX_FILES_PER_LISTING"]:
            return jsonify(ok=False, error=f"Max {app.config['MAX_FILES_PER_LISTING']} files."), 400
        try: media = save_uploaded_media(files)
        except ValueError as e: return jsonify(ok=False, error=str(e)), 400
        if media: image_url = next((m["url"] for m in media if m["media_type"] == "image"), "")
    else:
        d = request.get_json(silent=True) or {}
        image_url = d.get("image", "")
    d["city"] = SCOPE_CITY
    required = ("title", "city", "area", "rent", "room_type")
    if not all(d.get(k) for k in required):
        return jsonify(ok=False, error="Missing required fields"), 400
    try:
        rent = int(d["rent"])
        if rent < 0: raise ValueError
    except (TypeError, ValueError):
        return jsonify(ok=False, error="Rent must be a non-negative number"), 400
    if d["room_type"] not in ("Single", "Shared", "PG", "Flat"):
        return jsonify(ok=False, error="Invalid room type"), 400
    lid = execute("""
        INSERT INTO listings (owner_id, title, description, city, area, rent, room_type,
                              gender, food_habit, smoking, occupation, image, tags)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (session["user_id"], d["title"], d.get("description", ""),
          d["city"], d["area"], rent, d["room_type"],
          d.get("gender", "Any"), d.get("food_habit", "Both"),
          d.get("smoking", "Any"), d.get("occupation", "Any"),
          image_url, d.get("tags", "")))
    for i, m in enumerate(media):
        execute("INSERT INTO listing_media (listing_id,url,media_type,sort_order) VALUES (%s,%s,%s,%s)",
                (lid, m["url"], m["media_type"], i))
    return jsonify(ok=True, id=lid, media=media)

@app.route("/api/listings/<int:lid>", methods=["DELETE"])
@login_required
@role_required("owner", "admin")
def api_delete_listing(lid):
    execute("DELETE FROM listings WHERE id=%s AND owner_id=%s", (lid, session["user_id"]))
    return jsonify(ok=True)




@app.route("/api/seekers")
@login_required
def api_seekers():
    uid = session["user_id"]
    area       = request.args.get("area")
    rtype      = request.args.get("room_type")
    budget     = request.args.get("budget", type=int)
    min_compat = request.args.get("min_compat", type=int)

    me = current_user()
    my_rows = query("""
        SELECT DISTINCT r.listing_id FROM requests r
        JOIN listings l ON l.id=r.listing_id
        WHERE r.seeker_id=%s AND l.city=%s
    """, (uid, SCOPE_CITY))
    my_listing_ids = {r["listing_id"] for r in my_rows}

    sql = """
        SELECT u.id, u.name, u.avatar,
               u.cleanliness, u.sleep_schedule, u.food_habit, u.smoking, u.drinking,
               u.social_style, u.guests, u.work_type, u.pets, u.bio,
          (SELECT COUNT(DISTINCT r.listing_id) FROM requests r
            JOIN listings l ON l.id=r.listing_id
            WHERE r.seeker_id=u.id AND l.city=%s) AS interest_count,
          (SELECT GROUP_CONCAT(DISTINCT l.area ORDER BY l.area SEPARATOR ', ')
            FROM requests r JOIN listings l ON l.id=r.listing_id
            WHERE r.seeker_id=u.id AND l.city=%s) AS areas,
          (SELECT GROUP_CONCAT(DISTINCT l.room_type ORDER BY l.room_type SEPARATOR ', ')
            FROM requests r JOIN listings l ON l.id=r.listing_id
            WHERE r.seeker_id=u.id AND l.city=%s) AS room_types,
          (SELECT MIN(l.rent) FROM requests r JOIN listings l ON l.id=r.listing_id
            WHERE r.seeker_id=u.id AND l.city=%s) AS budget_min,
          (SELECT MAX(l.rent) FROM requests r JOIN listings l ON l.id=r.listing_id
            WHERE r.seeker_id=u.id AND l.city=%s) AS budget_max,
          (SELECT GROUP_CONCAT(DISTINCT r.listing_id) FROM requests r
            JOIN listings l ON l.id=r.listing_id
            WHERE r.seeker_id=u.id AND l.city=%s) AS listing_ids
        FROM users u
        WHERE u.id != %s AND u.role = 'seeker'
          AND EXISTS (SELECT 1 FROM requests r JOIN listings l ON l.id=r.listing_id
                      WHERE r.seeker_id=u.id AND l.city=%s)
    """
    params = [SCOPE_CITY] * 6 + [uid, SCOPE_CITY]

    if area:
        sql += """ AND EXISTS (SELECT 1 FROM requests r JOIN listings l ON l.id=r.listing_id
                      WHERE r.seeker_id=u.id AND l.city=%s AND l.area=%s)"""
        params.extend([SCOPE_CITY, area])
    if rtype:
        sql += """ AND EXISTS (SELECT 1 FROM requests r JOIN listings l ON l.id=r.listing_id
                      WHERE r.seeker_id=u.id AND l.city=%s AND l.room_type=%s)"""
        params.extend([SCOPE_CITY, rtype])
    if budget:
        sql += """ AND EXISTS (SELECT 1 FROM requests r JOIN listings l ON l.id=r.listing_id
                      WHERE r.seeker_id=u.id AND l.city=%s AND l.rent <= %s)"""
        params.extend([SCOPE_CITY, budget])

    rows = query(sql, params)

    from urllib.parse import quote_plus
    for r in rows:
        r["areas"] = [a.strip() for a in (r.get("areas") or "").split(",") if a.strip()]
        r["room_types"] = [t.strip() for t in (r.get("room_types") or "").split(",") if t.strip()]
        ids = {int(x) for x in (r.pop("listing_ids", "") or "").split(",") if x.strip().isdigit()}
        r["shared_count"] = len(my_listing_ids & ids)

        score, matches, mismatches = compute_compat(me, r)
        r["compatibility"]     = score
        r["compat_matches"]    = matches
        r["compat_mismatches"] = mismatches
        r["has_profile"]       = has_lifestyle_profile(r)

        if not r["avatar"]:
            r["avatar"] = (
                f"https://ui-avatars.com/api/?name={quote_plus(r['name'])}"
                f"&background=1e5f8c&color=fff&size=44"
            )

    if min_compat is not None:
        rows = [r for r in rows if (r["compatibility"] or 0) >= min_compat]

    rows.sort(key=lambda r: (-r["shared_count"],
                             -(r["compatibility"] or -1),
                             -r["interest_count"]))
    rows = rows[:40]

    return jsonify(rows)


# ============ Deals Page ============
@app.route("/deals")
@login_required
def deals_page():
    uid, role = session["user_id"], session["role"]

    if role == "owner":
        incoming = query("""
            SELECT r.*, l.title, l.city, l.area, l.rent,
                   u.name AS seeker_name, u.avatar AS seeker_avatar,
                   u.cleanliness AS seeker_cleanliness,
                   u.sleep_schedule AS seeker_sleep,
                   u.food_habit AS seeker_food,
                   u.smoking AS seeker_smoking,
                   u.drinking AS seeker_drinking,
                   u.social_style AS seeker_social,
                   u.guests AS seeker_guests,
                   u.work_type AS seeker_work,
                   u.pets AS seeker_pets,
                   u.bio AS seeker_bio,
                   d.id AS deal_id, d.owner_confirmed, d.seeker_confirmed,
                   d.status AS deal_status, d.confirmed_at
            FROM requests r
            JOIN listings l ON l.id = r.listing_id
            JOIN users u ON u.id = r.seeker_id
            LEFT JOIN deals d ON d.request_id = r.id
            WHERE r.owner_id = %s AND r.status IN ('pending','accepted')
            ORDER BY r.created_at DESC
        """, (uid,))
        outgoing = []
        confirmed = query("""
            SELECT d.*, l.title, l.city, l.area, l.rent,
                   s.name AS seeker_name, o.name AS owner_name
            FROM deals d
            JOIN listings l ON l.id=d.listing_id
            JOIN users s ON s.id=d.seeker_id
            JOIN users o ON o.id=d.owner_id
            WHERE d.owner_id=%s AND d.status='confirmed'
            ORDER BY d.confirmed_at DESC
        """, (uid,))
    else:
        incoming = []
        outgoing = query("""
            SELECT r.*, l.title, l.city, l.area, l.rent, u.name AS owner_name,
                   d.id AS deal_id, d.owner_confirmed, d.seeker_confirmed,
                   d.status AS deal_status, d.confirmed_at
            FROM requests r
            JOIN listings l ON l.id=r.listing_id
            JOIN users u ON u.id=r.owner_id
            LEFT JOIN deals d ON d.request_id=r.id
            WHERE r.seeker_id=%s AND r.status IN ('pending','accepted','rejected')
            ORDER BY r.created_at DESC
        """, (uid,))
        confirmed = query("""
            SELECT d.*, l.title, l.city, l.area, l.rent,
                   s.name AS seeker_name, o.name AS owner_name
            FROM deals d
            JOIN listings l ON l.id=d.listing_id
            JOIN users s ON s.id=d.seeker_id
            JOIN users o ON o.id=d.owner_id
            WHERE d.seeker_id=%s AND d.status='confirmed'
            ORDER BY d.confirmed_at DESC
        """, (uid,))

    return render_template("deals.html", incoming=incoming,
                           outgoing=outgoing, confirmed=confirmed)


# ============ Messages Page ============
@app.route("/messages")
@app.route("/messages/<int:peer_id>")
@login_required
def messages_page(peer_id=None):
    return render_template("messages.html", active_peer=peer_id)


# ============ Reviews ============
@app.route("/reviews", methods=["GET", "POST"])
@login_required
def reviews_page():
    uid = session["user_id"]
    role = session.get("role")

    # --- Seekers submit reviews for confirmed deals they were part of ---
    if request.method == "POST":
        if role != "seeker":
            flash("Only seekers can submit reviews.", "error")
            return redirect(url_for("reviews_page"))

        deal_id = request.form.get("deal_id", type=int)
        rating  = request.form.get("rating", type=int)
        comment = (request.form.get("comment") or "").strip()[:1000]

        if not (deal_id and rating and 1 <= rating <= 5):
            flash("Please choose a rating between 1 and 5.", "error")
            return redirect(url_for("reviews_page"))

        deal = query("""SELECT d.* FROM deals d
                        WHERE d.id=%s AND d.seeker_id=%s AND d.status='confirmed'""",
                     (deal_id, uid), one=True)
        if not deal:
            flash("You can only review confirmed deals you were part of.", "error")
            return redirect(url_for("reviews_page"))

        dup = query("""SELECT id FROM reviews
                       WHERE reviewer_id=%s AND reviewee_id=%s AND listing_id=%s""",
                    (uid, deal["owner_id"], deal["listing_id"]), one=True)
        if dup:
            flash("You've already reviewed this deal.", "error")
            return redirect(url_for("reviews_page"))

        execute("""INSERT INTO reviews (reviewer_id, reviewee_id, listing_id, rating, comment)
                   VALUES (%s,%s,%s,%s,%s)""",
                (uid, deal["owner_id"], deal["listing_id"], rating, comment))
        flash("Thanks for your review!", "success")
        return redirect(url_for("reviews_page"))

    # --- Everyone can view reviews about themselves ---
    received = query("""
        SELECT r.*, u.name AS reviewer_name, l.title AS listing_title
        FROM reviews r JOIN users u ON u.id=r.reviewer_id
        LEFT JOIN listings l ON l.id=r.listing_id
        WHERE r.reviewee_id=%s ORDER BY r.created_at DESC
    """, (uid,))

    # --- Seekers also see the reviews they wrote + deals to review ---
    written = []
    reviewable = []
    if role == "seeker":
        written = query("""
            SELECT r.*, u.name AS reviewee_name, l.title AS listing_title
            FROM reviews r JOIN users u ON u.id=r.reviewee_id
            LEFT JOIN listings l ON l.id=r.listing_id
            WHERE r.reviewer_id=%s ORDER BY r.created_at DESC
        """, (uid,))

        reviewable = query("""
            SELECT d.id AS deal_id, d.confirmed_at,
                   l.title, l.area, l.city, l.rent,
                   o.id AS owner_id, o.name AS owner_name
            FROM deals d
            JOIN listings l ON l.id=d.listing_id
            JOIN users o ON o.id=d.owner_id
            WHERE d.seeker_id=%s AND d.status='confirmed'
              AND NOT EXISTS (
                SELECT 1 FROM reviews r
                WHERE r.reviewer_id=%s
                  AND r.reviewee_id=d.owner_id
                  AND r.listing_id=d.listing_id
              )
            ORDER BY d.confirmed_at DESC
        """, (uid, uid))

    return render_template("reviews.html",
                           reviews=received, written=written,
                           reviewable=reviewable)

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        name  = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        if not name:
            flash("Name is required", "error")
            return redirect(url_for("settings"))
        ls = clean_lifestyle(request.form)
        execute("""
            UPDATE users SET name=%s, phone=%s,
                cleanliness=%s, sleep_schedule=%s, food_habit=%s, smoking=%s, drinking=%s,
                social_style=%s, guests=%s, work_type=%s, pets=%s, bio=%s
            WHERE id=%s
        """, (name, phone,
              ls["cleanliness"], ls["sleep_schedule"], ls["food_habit"], ls["smoking"],
              ls["drinking"], ls["social_style"], ls["guests"], ls["work_type"],
              ls["pets"], ls["bio"], session["user_id"]))
        session["user_name"] = name
        flash("Profile updated", "success")
        return redirect(url_for("settings"))
    return render_template("settings.html")

# ============ Requests API ============
@app.route("/api/requests", methods=["POST"])
@login_required
def api_create_request():
    d = request.get_json() or {}
    lid = d.get("listing_id")
    if not lid:
        return jsonify(ok=False, error="listing_id required"), 400

    listing = query("SELECT owner_id, is_active FROM listings WHERE id=%s",
                    (lid,), one=True)
    if not listing:
        return jsonify(ok=False, error="Listing not found"), 404
    if not listing["is_active"]:
        return jsonify(ok=False, error="This room is no longer available."), 400
    if listing["owner_id"] == session["user_id"]:
        return jsonify(ok=False, error="Cannot request your own listing"), 400

    already = query("""SELECT id FROM requests WHERE listing_id=%s AND seeker_id=%s
                       AND status IN ('pending','accepted','confirmed')""",
                    (lid, session["user_id"]), one=True)
    if already:
        return jsonify(ok=False, error="You already have an active request."), 400

    execute("INSERT INTO requests (listing_id,seeker_id,owner_id,message) "
            "VALUES (%s,%s,%s,%s)",
            (lid, session["user_id"], listing["owner_id"], d.get("message", "")))
    return jsonify(ok=True)


@app.route("/api/requests/<int:rid>", methods=["PATCH"])
@login_required
@role_required("owner", "admin")
def api_update_request(rid):
    """
    Owner confirms or declines a pending request.
    'accepted'  → creates deal with owner_confirmed=1, seeker_confirmed=0
                  (owner's confirm = their accept action; seeker still must confirm)
    'rejected'  → marks request rejected, no deal created
    """
    status = (request.get_json() or {}).get("status")
    if status not in ("accepted", "rejected"):
        return jsonify(ok=False, error="Bad status"), 400

    req = query("SELECT * FROM requests WHERE id=%s AND owner_id=%s",
                (rid, session["user_id"]), one=True)
    if not req:
        return jsonify(ok=False, error="Request not found"), 404
    if req["status"] != "pending":
        return jsonify(ok=False, error="Already handled"), 400

    if status == "accepted":
        execute("UPDATE requests SET status='accepted' WHERE id=%s", (rid,))
        execute("""INSERT INTO deals (request_id, listing_id, seeker_id, owner_id,
                                       owner_confirmed, seeker_confirmed, status)
                   VALUES (%s,%s,%s,%s, 1, 0, 'pending')""",
                (rid, req["listing_id"], req["seeker_id"], req["owner_id"]))
        execute("""INSERT INTO messages (sender_id, receiver_id, body)
                   VALUES (%s,%s,%s)""",
                (req["owner_id"], req["seeker_id"],
                 "✅ The owner has confirmed your request. "
                 "Open Deals to confirm your side and finalize the booking."))
    else:
        execute("UPDATE requests SET status='rejected' WHERE id=%s", (rid,))
        execute("""INSERT INTO messages (sender_id, receiver_id, body)
                   VALUES (%s,%s,%s)""",
                (req["owner_id"], req["seeker_id"],
                 "❌ The owner declined your request for this room. "
                 "Feel free to explore other listings."))

    return jsonify(ok=True)


# ============ Deals API ============
@app.route("/api/deals/<int:deal_id>/confirm", methods=["POST"])
@login_required
def api_confirm_deal(deal_id):
    uid, role = session["user_id"], session["role"]
    deal = query("SELECT * FROM deals WHERE id=%s", (deal_id,), one=True)
    if not deal:
        return jsonify(ok=False, error="Deal not found"), 404
    if deal["status"] != "pending":
        return jsonify(ok=False, error="Already finalized"), 400

    if role == "owner" and deal["owner_id"] == uid:
        execute("UPDATE deals SET owner_confirmed=1 WHERE id=%s", (deal_id,))
    elif role == "seeker" and deal["seeker_id"] == uid:
        execute("UPDATE deals SET seeker_confirmed=1 WHERE id=%s", (deal_id,))
    else:
        return jsonify(ok=False, error="Not your deal"), 403

    deal = query("SELECT * FROM deals WHERE id=%s", (deal_id,), one=True)
    both = deal["owner_confirmed"] and deal["seeker_confirmed"]

    if both:
        execute("UPDATE deals SET status='confirmed', confirmed_at=NOW() WHERE id=%s",
                (deal_id,))
        execute("UPDATE requests SET status='confirmed' WHERE id=%s",
                (deal["request_id"],))
        execute("UPDATE listings SET is_active=0 WHERE id=%s",
                (deal["listing_id"],))
        execute("UPDATE requests SET status='rejected' "
                "WHERE listing_id=%s AND id != %s AND status='pending'",
                (deal["listing_id"], deal["request_id"]))
        execute("INSERT INTO messages (sender_id,receiver_id,body) "
                "VALUES (%s,%s,%s)",
                (deal["owner_id"], deal["seeker_id"],
                 "🎉 Deal confirmed! Your room booking is complete."))
        execute("INSERT INTO messages (sender_id,receiver_id,body) "
                "VALUES (%s,%s,%s)",
                (deal["seeker_id"], deal["owner_id"],
                 "🎉 Deal confirmed! Room is now marked unavailable."))

    return jsonify(ok=True, finalized=bool(both),
                   owner_confirmed=bool(deal["owner_confirmed"]),
                   seeker_confirmed=bool(deal["seeker_confirmed"]))


# ============ Messages API ============
@app.route("/api/messages/<int:peer_id>")
@login_required
def api_messages(peer_id):
    uid = session["user_id"]
    rows = query("""SELECT id, sender_id, receiver_id, body, created_at FROM messages
                    WHERE (sender_id=%s AND receiver_id=%s) OR (sender_id=%s AND receiver_id=%s)
                    ORDER BY created_at ASC""", (uid, peer_id, peer_id, uid))
    execute("UPDATE messages SET is_read=1 WHERE sender_id=%s AND receiver_id=%s",
            (peer_id, uid))
    for r in rows:
        r["created_at"] = r["created_at"].strftime("%I:%M %p")
        r["dir"] = "out" if r["sender_id"] == uid else "in"
    peer = query("SELECT id, name, avatar FROM users WHERE id=%s", (peer_id,), one=True)
    return jsonify(messages=rows, peer=peer)


@app.route("/api/messages", methods=["POST"])
@login_required
def api_send_message():
    d = request.get_json() or {}
    peer_id = d.get("peer_id")
    body = (d.get("body") or "").strip()
    if not (peer_id and body):
        return jsonify(ok=False, error="Missing fields"), 400
    if peer_id == session["user_id"]:
        return jsonify(ok=False, error="Cannot message yourself"), 400
    if not query("SELECT id FROM users WHERE id=%s", (peer_id,), one=True):
        return jsonify(ok=False, error="Recipient not found"), 404
    execute("INSERT INTO messages (sender_id,receiver_id,body) VALUES (%s,%s,%s)",
            (session["user_id"], peer_id, body))
    return jsonify(ok=True)


@app.route("/api/conversations")
@login_required
def api_conversations():
    uid = session["user_id"]
    rows = query("""
        SELECT u.id, u.name, u.avatar,
          (SELECT body FROM messages m WHERE (m.sender_id=u.id AND m.receiver_id=%s)
              OR (m.sender_id=%s AND m.receiver_id=u.id) ORDER BY m.created_at DESC LIMIT 1) AS last_msg,
          (SELECT created_at FROM messages m WHERE (m.sender_id=u.id AND m.receiver_id=%s)
              OR (m.sender_id=%s AND m.receiver_id=u.id) ORDER BY m.created_at DESC LIMIT 1) AS last_at,
          (SELECT COUNT(*) FROM messages m WHERE m.sender_id=u.id AND m.receiver_id=%s AND m.is_read=0) AS unread
        FROM users u
        WHERE u.id IN (SELECT receiver_id FROM messages WHERE sender_id=%s
                       UNION SELECT sender_id FROM messages WHERE receiver_id=%s)
        ORDER BY last_at DESC
    """, (uid, uid, uid, uid, uid, uid, uid))
    for r in rows:
        r["last_at"] = r["last_at"].strftime("%d %b, %H:%M") if r["last_at"] else ""
    return jsonify(rows)


if __name__ == "__main__":
    app.run(debug=True)