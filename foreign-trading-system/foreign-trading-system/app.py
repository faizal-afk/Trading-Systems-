import os, json, time, sqlite3
from urllib.request import urlopen
from urllib.error import URLError
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "replace-this-secret-key")
DB = os.path.join(os.path.dirname(__file__), "trading.db")

# ---------------- Live exchange rates (Frankfurter API, ECB data, no API key) ----------------
RATE_API = "https://api.frankfurter.dev/v1/latest?base=INR&symbols={symbols}"
RATE_TTL = 3600  # seconds to reuse a fetched rate before calling the API again
# Approximate INR value of 1 unit of each currency; used ONLY if the API and the cache both fail.
FALLBACK_RATES = {"JPY": 0.57, "KRW": 0.062, "EUR": 97.0, "GBP": 113.0,
                  "USD": 85.0, "CNY": 11.8, "CHF": 104.0, "INR": 1.0}
_rate_cache = {"rates": {}, "fetched_at": 0, "date": None}

# country, name, category, description, price in local currency, currency, tags
SAMPLE = [
("Japan","Wireless Earbuds","Electronics","Bluetooth audio earbuds with charging case",4500,"JPY","audio bluetooth wireless"),
("Japan","Digital Camera","Electronics","Compact camera for travel photography",32000,"JPY","camera photography travel"),
("South Korea","Smart Watch","Electronics","Fitness tracking smartwatch",85000,"KRW","watch fitness wearable"),
("Germany","Mechanical Keyboard","Electronics","Mechanical computer keyboard for gaming",40,"EUR","keyboard computer gaming"),
("Italy","Leather Wallet","Fashion","Leather wallet with card slots",20,"EUR","wallet leather fashion"),
("France","Skincare Set","Beauty","Daily skincare and face care products",30,"EUR","skincare beauty face care"),
("United Kingdom","Travel Backpack","Accessories","Durable backpack for travel",30,"GBP","backpack travel bag"),
("United States","Running Shoes","Fashion","Lightweight running shoes for exercise",65,"USD","shoes running sports"),
("China","Desk Lamp","Home","LED desk lamp with adjustable brightness",110,"CNY","lamp led lighting"),
("Switzerland","Wrist Watch","Fashion","Minimal stainless steel wrist watch",80,"CHF","watch fashion accessory")]

def get_rates():
    """Return ({currency: INR per 1 unit}, source, date). Order: fresh cache -> live API -> stale cache -> fallback."""
    now = time.time()
    if _rate_cache["rates"] and now - _rate_cache["fetched_at"] < RATE_TTL:
        return _rate_cache["rates"], "cached", _rate_cache["date"]
    symbols = ",".join(c for c in FALLBACK_RATES if c != "INR")
    try:
        with urlopen(RATE_API.format(symbols=symbols), timeout=4) as r:
            data = json.loads(r.read().decode())
        # API returns foreign units per 1 INR, so invert to get INR per 1 foreign unit.
        rates = {cur: 1.0 / v for cur, v in data["rates"].items() if v}
        rates["INR"] = 1.0
        _rate_cache.update(rates=rates, fetched_at=now, date=data.get("date"))
        return rates, "live", data.get("date")
    except (URLError, OSError, ValueError, KeyError):
        if _rate_cache["rates"]:
            return _rate_cache["rates"], "stale cache", _rate_cache["date"]
        return FALLBACK_RATES, "offline estimate", None

def with_inr(row, rates):
    """Turn a product row into a dict that includes the converted INR price."""
    p = dict(row)
    rate = rates.get(p["currency"], FALLBACK_RATES.get(p["currency"], 1.0))
    p["fx_rate"] = rate
    p["price_inr"] = round(p["price_foreign"] * rate, 2)
    return p

# ---------------- Database ----------------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error):
    con = g.pop("db", None)
    if con: con.close()

def add_column(con, table, col, ddl):
    if col not in {r[1] for r in con.execute(f"PRAGMA table_info({table})")}:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")

def init_db():
    con = sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT,email TEXT UNIQUE,password_hash TEXT,role TEXT DEFAULT 'buyer');
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,country TEXT,name TEXT,category TEXT,description TEXT,price_inr REAL,tags TEXT);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,user_id INTEGER,product_id INTEGER,quantity INTEGER,total_inr REAL,status TEXT,fraud_score INTEGER DEFAULT 0,fraud_reasons TEXT DEFAULT '',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    """)
    # Migrations so an existing trading.db keeps working
    add_column(con, "orders", "fraud_score", "INTEGER DEFAULT 0")
    add_column(con, "orders", "fraud_reasons", "TEXT DEFAULT ''")
    add_column(con, "orders", "currency", "TEXT")
    add_column(con, "orders", "fx_rate", "REAL")
    add_column(con, "products", "price_foreign", "REAL")
    add_column(con, "products", "currency", "TEXT")
    if con.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        con.executemany("INSERT INTO products(country,name,category,description,price_foreign,currency,tags,price_inr) VALUES(?,?,?,?,?,?,?,0)", SAMPLE)
    else:  # old database: fill in local-currency prices for the sample products
        for country, name, _, _, price, cur, _ in SAMPLE:
            con.execute("UPDATE products SET price_foreign=?, currency=? WHERE name=? AND price_foreign IS NULL", (price, cur, name))
    con.commit(); con.close()

def login_required(fn):
    @wraps(fn)
    def wrap(*a, **kw):
        if not session.get("uid"):
            flash("Please log in first.", "warning"); return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrap

# ---------------- Recommendations (TF-IDF + cosine similarity) ----------------
def recommend(pid, limit=4):
    products = db().execute("SELECT * FROM products").fetchall()
    if len(products) < 2: return []
    texts = [f"{p['name']} {p['category']} {p['description']} {p['tags']}" for p in products]
    matrix = TfidfVectorizer(stop_words="english").fit_transform(texts)
    sims = cosine_similarity(matrix, matrix)
    idx = {p["id"]: i for i, p in enumerate(products)}.get(pid)
    if idx is None: return []
    ranked = sorted([(i, float(sims[idx][i])) for i in range(len(products)) if i != idx], key=lambda x: x[1], reverse=True)
    rates, _, _ = get_rates()
    return [dict(with_inr(products[i], rates), similarity=s) for i, s in ranked[:limit] if s > 0]

# ---------------- Rule-based fraud screening (NOT a trained ML model) ----------------
def fraud_check(uid, qty, total):
    score = 0; reasons = []
    if total >= 50000: score += 40; reasons.append("High transaction value (₹50,000+)")
    if qty >= 6: score += 25; reasons.append("High quantity (6+ units)")
    if qty >= 10: score += 15; reasons.append("Very high quantity (10+ units)")
    recent = db().execute("SELECT COUNT(*) FROM orders WHERE user_id=? AND datetime(created_at)>=datetime('now','-10 minutes')", (uid,)).fetchone()[0]
    if recent >= 3: score += 30; reasons.append("Multiple recent orders in 10 minutes")
    score = min(score, 100)
    status = "Pending manual review" if score >= 50 else "Order placed"
    return score, reasons, status

# ---------------- Routes ----------------
@app.context_processor
def inject_rate_info():
    """Templates can show {{ rate_source }} and {{ rate_date }} (e.g. 'Live ECB rates, 2026-06-18')."""
    _, source, date = get_rates()
    return {"rate_source": source, "rate_date": date}

@app.route("/")
def home():
    q = request.args.get("q", "").strip(); cat = request.args.get("category", "").strip()
    sql = "SELECT * FROM products WHERE 1=1"; args = []
    if q:
        sql += " AND (name LIKE ? OR country LIKE ? OR description LIKE ? OR tags LIKE ?)"
        args += [f"%{q}%"] * 4
    if cat: sql += " AND category=?"; args.append(cat)
    rates, _, _ = get_rates()
    products = [with_inr(r, rates) for r in db().execute(sql + " ORDER BY name", args).fetchall()]
    cats = [r[0] for r in db().execute("SELECT DISTINCT category FROM products ORDER BY category")]
    return render_template("home.html", products=products, categories=cats, q=q, cat=cat)

@app.route("/product/<int:pid>")
def product(pid):
    row = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not row: flash("Product not found.", "danger"); return redirect(url_for("home"))
    rates, _, _ = get_rates()
    return render_template("product.html", p=with_inr(row, rates), recommendations=recommend(pid))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip(); email = request.form.get("email", "").strip().lower(); pw = request.form.get("password", "")
        if not name or not email or len(pw) < 8: flash("Enter details; password must be at least 8 characters.", "danger")
        else:
            try:
                db().execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)", (name, email, generate_password_hash(pw))); db().commit()
                flash("Account created. Please log in.", "success"); return redirect(url_for("login"))
            except sqlite3.IntegrityError: flash("Email already registered.", "danger")
    return render_template("auth.html", mode="Register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE email=?", (request.form.get("email", "").strip().lower(),)).fetchone()
        if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
            session.clear(); session["uid"] = u["id"]; session["name"] = u["name"]; session["role"] = u["role"]
            return redirect(url_for("home"))
        flash("Invalid email or password.", "danger")
    return render_template("auth.html", mode="Login")

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("home"))

@app.route("/buy/<int:pid>", methods=["POST"])
@login_required
def buy(pid):
    row = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not row: flash("Product not found.", "danger"); return redirect(url_for("home"))
    rates, source, _ = get_rates()
    p = with_inr(row, rates)  # price converted at today's rate
    try: qty = int(request.form.get("quantity", 1))
    except ValueError: qty = 1
    qty = max(1, min(qty, 20)); total = round(p["price_inr"] * qty, 2)
    score, reasons, status = fraud_check(session["uid"], qty, total)
    reason = "; ".join(reasons) if reasons else "No demo risk rules triggered"
    cur = db().execute("INSERT INTO orders(user_id,product_id,quantity,total_inr,status,fraud_score,fraud_reasons,currency,fx_rate) VALUES(?,?,?,?,?,?,?,?,?)",
                       (session["uid"], pid, qty, total, status, score, reason, p["currency"], p["fx_rate"]))
    db().commit()
    flash(f"Order #{cur.lastrowid}: {status}. Total ₹{total:,.2f} (1 {p['currency']} = ₹{p['fx_rate']:.4f}, {source}). Risk score {score}/100. No real payment was taken.",
          "warning" if score >= 50 else "success")
    return redirect(url_for("orders"))

@app.route("/orders")
@login_required
def orders():
    rows = db().execute("""SELECT o.*,p.name product_name FROM orders o JOIN products p ON p.id=o.product_id WHERE o.user_id=? ORDER BY o.created_at DESC""", (session["uid"],)).fetchall()
    return render_template("orders.html", orders=rows)

@app.route("/admin")
@login_required
def admin():
    if session.get("role") != "admin": flash("Admin only.", "danger"); return redirect(url_for("home"))
    flagged = db().execute("""SELECT o.*,u.name buyer,p.name product_name FROM orders o JOIN users u ON u.id=o.user_id JOIN products p ON p.id=o.product_id WHERE o.status='Pending manual review'""").fetchall()
    return render_template("admin.html", flagged=flagged)

@app.route("/admin/review/<int:oid>", methods=["POST"])
@login_required
def review(oid):
    if session.get("role") != "admin": return redirect(url_for("home"))
    status = "Approved after review" if request.form.get("decision") == "approve" else "Rejected after review"
    db().execute("UPDATE orders SET status=? WHERE id=? AND status='Pending manual review'", (status, oid)); db().commit()
    return redirect(url_for("admin"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
