from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
from zoneinfo import ZoneInfo
import random
import os

SGT = ZoneInfo("Asia/Singapore")
app = Flask(__name__)
visit_count = 0
name_history = []

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///app.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
greetings = [
    'Hello!',
    'Welcome!',
    'Hi!',
    'Nice to meet you!'
]

# Models

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(SGT))
    visits = db.relationship("Visit", backref="user", lazy=True)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

class Visit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    mood = db.Column(db.String(80), nullable=False, default='happy')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now(SGT))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

with app.app_context():
    db.create_all()

# Helpers

def time_based_greeting():
    hour = datetime.now(SGT).hour
    if 5 <= hour < 12:
        return "Good Morning"
    elif 12 <= hour < 18:
        return "Good Afternoon"
    elif 18 <= hour < 23:
        return "Good Evening"
    else:
        return "Go to sleep now and stop playing your device!"

def mood_message(mood: str) -> str:
    mood_map = {
        "happy": "I'm happy for you for being happy! I know it sounds awkward but...",
        "excited": "What are you so excited about? Surely something interesting right?",
        "sleepy": "Aww...I empathise with you. Go sleep now, and you'll wake up feeling energetic!",
        "hungry": "Umm...sorry! I do not have any food with me. You can be a beggar and beg for food on the streets!"
    }
    return mood_map.get(mood, "")

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_user():
    user = None
    if "user_id" in session:
        user = User.query.get(session["user_id"])
    return dict(current_user=user)

with app.app_context():
    db.create_all()


@app.get("/")
def index():
    return render_template("index.html")

@app.get("/history")
@login_required
def history():
    user_id = session["user_id"]

    all_visits = (
        Visit.query
        .filter_by(user_id=user_id)
        .order_by(Visit.created_at.desc())
        .all()
    )

    mood_counts = {}
    for v in all_visits:
        # mood_counts.get(v.mood, 0) returns the current count, or 0 if not there yet.
        # Then we add 1 to it.
        mood_counts[v.mood] = mood_counts.get(v.mood, 0) + 1
    return render_template("history.html", visits=all_visits, mood_counts=mood_counts)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""

        if not username or not password:
            flash("P13453 3N73R TH3 C0RR3C7 U53RN4M3 4ND P455W0RD!")
            return redirect(url_for("register"))

        if len(username) > 80:
            flash ("Username must be less than 80 characters.")
            return redirect(url_for("register"))

        if User.query.filter_by(username=username).first():
            flash ("Username already exists!")
            redirect(url_for("register"))

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        session["user_id"] = user.id
        return redirect(url_for("index"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip().lower()
        password = (request.form.get("password") or "")

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session["user_id"] = user.id
            return redirect(url_for("index"))

        flash("Invalid credentials.")
        return redirect(url_for("login"))

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("You have been logged out.")
    return redirect(url_for("index"))

@app.post("/hello")
@login_required
def hello():
    name = (request.form.get("name") or "Stranger").strip()
    mood = (request.form.get("mood") or "happy").strip().lower()

    if len(name) > 80:
        name = name[:80]


    allowed_moods = {"happy", "excited", "sleepy", "hungry"}
    if mood not in allowed_moods:
        mood = "happy"

    v = Visit(name=name, mood=mood, user_id=session["user_id"])
    db.session.add(v)
    db.session.commit()

    user_id = session["user_id"]

    total_visits = Visit.query.filter_by(user_id=user_id).count()

    recent = (
        Visit.query
        .filter_by(user_id=user_id)
        .order_by(Visit.created_at.desc())
        .limit(5)
        .all()
    )

    greeting = f"{time_based_greeting()}! {random.choice(greetings)}, {name}. {mood_message(mood)}"

    return render_template(
        "hello.html",
        name=name,
        count=total_visits,
        greeting=greeting,
        history=recent,
        mood=mood
    )

if __name__ == "__main__":
    app.run(debug=True)
