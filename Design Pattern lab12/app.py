import os
from functools import wraps
from flask import (Flask, abort, flash, get_flashed_messages,
                   redirect, render_template, request, session, url_for)
from jinja2 import DictLoader
from config import MOVIES, ALL_SEATS, CONFIRMED, CANCELLED, ADDONS, TICKET_TYPES
from database import Database
from services import BookingFacade, Auth

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")

TEMPLATES = {
    "base.html": """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Smart Cinema</title>
<style>
body{font:16px/1.5 Georgia,serif;background:#f6f3ee;color:#1d1b22;margin:0}
main{max-width:860px;margin:auto;padding:16px}
nav{display:flex;gap:12px;flex-wrap:wrap;align-items:center;padding:12px 16px;background:#7b1e3a}
nav a,nav b{color:#fff;text-decoration:none}
.card{background:#fff;border:1px solid #ddd7cf;border-radius:8px;padding:14px;margin:0 0 12px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}
button,.btn,input,select{font:inherit;padding:8px 12px;border:1px solid #ddd7cf;border-radius:6px;background:#fff}
button.pri{background:#7b1e3a;color:#fff;border-color:#7b1e3a;cursor:pointer}
.seats{display:grid;grid-template-columns:repeat(8,1fr);gap:6px;max-width:380px;margin:auto}
.seat{text-align:center;padding:8px 0;border:1px solid #ddd7cf;border-radius:6px;background:#e8e3da;cursor:pointer;font-size:.85rem}
.seat input{display:none}.seat:has(input:checked){background:#7b1e3a;color:#fff}
.seat.taken{opacity:.35;text-decoration:line-through;cursor:not-allowed}
.screen{height:6px;background:#7b1e3a;width:70%;margin:12px auto}
.ok{color:#1f7a4d}.err{color:#b3261e}.mu{color:#6b6775}
table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #ddd7cf;padding:6px;text-align:left}
</style></head><body>
<nav><b>Smart Cinema</b><a href="{{ url_for('films') }}">Афиша</a>
{% if session.uid %}<a href="{{ url_for('cabinet') }}">Кабинет ({{ session.login }})</a>
<a href="{{ url_for('logout') }}">Выйти</a>
{% else %}<a href="{{ url_for('login') }}">Вход</a><a href="{{ url_for('register') }}">Регистрация</a>{% endif %}</nav>
<main>{% for cat, m in get_flashed_messages(with_categories=true) %}<div class="card {{ cat }}">{{ m }}</div>{% endfor %}
{% block c %}{% endblock %}</main></body></html>""",

    "films.html": """{% extends "base.html" %}{% block c %}<h2>Афиша</h2><div class="grid">
{% for id, m in movies.items() %}<div class="card"><h3>{{ m.title }}</h3>
<div class="mu">{{ m.genre }}, {{ m.dur }} мин</div><p>
{% for t in m.times %}<a class="btn" href="{{ url_for('session_view', mid=id, time=t) }}">{{ t }}</a> {% endfor %}</p></div>
{% endfor %}</div>{% endblock %}""",

    "session.html": """{% extends "base.html" %}{% block c %}
<h2>{{ m.title }}, {{ time }}</h2>
<form method="post"><div class="card"><div class="screen"></div><p class="mu" style="text-align:center">экран</p>
<div class="seats">{% for s in all_seats %}
<label class="seat {{ 'taken' if s in taken }}"><input type="checkbox" name="seats" value="{{ s }}"
{{ 'disabled' if s in taken }} {{ 'checked' if s in chosen }}>{{ s }}</label>{% endfor %}</div></div>
<div class="card"><p><label>Билет <select name="kind">{% for k, v in types.items() %}
<option value="{{ k }}" {{ 'selected' if k == kind }}>{{ v[0] }} ({{ v[1] }} ₸)</option>{% endfor %}</select></label>
<input name="promo" placeholder="Промокод" value="{{ promo }}"></p>
<p>{% for k, v in addons.items() %}<label><input type="checkbox" name="addons" value="{{ k }}"
{{ 'checked' if k in chosen_addons }}> {{ v[0] }} +{{ v[1] }} ₸</label> {% endfor %}</p>
{% if q %}<p>{{ q.desc }} × {{ chosen|length }}: {{ q.subtotal }} ₸<br>{{ q.rule }}: −{{ q.discount }} ₸<br>
<b>Итого: {{ q.total }} ₸</b></p>{% endif %}
<button name="action" value="quote">Рассчитать</button>
<button class="pri" name="action" value="book">Забронировать</button></div></form>{% endblock %}""",

    "auth.html": """{% extends "base.html" %}{% block c %}<div class="card"><h2>{{ title }}</h2>
<form method="post"><p><input name="login" placeholder="Логин" required></p>
<p><input name="password" type="password" placeholder="Пароль" required></p>
<button class="pri">{{ title }}</button></form></div>{% endblock %}""",

    "cabinet.html": """{% extends "base.html" %}{% block c %}
<div class="card"><h2>Кабинет: {{ session.login }}</h2>
Активных броней: {{ active }}, потрачено: {{ spent }} ₸</div>
<h3>Мои брони</h3>{% for b in bookings %}<div class="card"><a href="{{ url_for('ticket', code=b.code) }}"><b>{{ b.code }}</b></a>
{{ movies[b.movie_id].title }}, {{ b.time }}, места {{ b.seats }}<br>{{ b.total }} ₸,
<span class="{{ 'ok' if b.status == 'Подтверждён' else 'err' }}">{{ b.status }}</span>
{% if b.status == 'Подтверждён' %}<form method="post" action="{{ url_for('cancel', code=b.code) }}" style="display:inline">
<button>Отменить</button></form>{% endif %}</div>
{% else %}<p class="mu">Броней пока нет. Выберите сеанс в афише.</p>{% endfor %}
<h3>Уведомления</h3>{% for n in notes %}<div class="mu">{{ n.created }}: {{ n.msg }}</div>
{% else %}<p class="mu">Пусто.</p>{% endfor %}{% endblock %}""",

    "ticket.html": """{% extends "base.html" %}{% block c %}<div class="card" style="border:2px dashed #7b1e3a">
<h2>Электронный билет {{ b.code }}</h2><p>{{ m.title }}, {{ b.time }}<br>Места: {{ b.seats }}<br>
Сумма: {{ b.total }} ₸ ({{ b.rule }})<br>Статус: {{ b.status }}</p></div>{% endblock %}""",
}
app.jinja_loader = DictLoader(TEMPLATES)

def login_required(f):
    @wraps(f)
    def wrap(*a, **kw):
        if not session.get("uid"):
            flash("Войдите в аккаунт", "err")
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrap

@app.route("/")
def films():
    return render_template("films.html", movies=MOVIES)

@app.route("/session/<int:mid>/<time>", methods=["GET", "POST"])
def session_view(mid, time):
    m = MOVIES.get(mid)
    if not m or time not in m["times"]:
        abort(404)
    f = request.form
    chosen, addons = f.getlist("seats"), f.getlist("addons")
    kind, promo, q = f.get("kind", "adult"), f.get("promo", "").strip().upper(), None
    if request.method == "POST":
        try:
            if f.get("action") == "book":
                if not session.get("uid"):
                    raise ValueError("Войдите в аккаунт, чтобы бронировать")
                code = BookingFacade.book(session["uid"], mid, time, chosen, kind, addons, promo)
                return redirect(url_for("ticket", code=code))
            if not chosen:
                raise ValueError("Выберите места")
            q = BookingFacade.quote(kind, addons, len(chosen), time, promo)
        except ValueError as e:
            flash(str(e), "err")
    return render_template("session.html", m=m, time=time, all_seats=ALL_SEATS,
                           taken=BookingFacade.taken(mid, time), chosen=chosen, chosen_addons=addons,
                           kind=kind, promo=promo, q=q, types=TICKET_TYPES, addons=ADDONS)

def auth_view(title, action):
    if request.method == "POST":
        try:
            uid = action(request.form["login"], request.form["password"])
            session["uid"], session["login"] = uid, request.form["login"].strip()
            return redirect(url_for("cabinet"))
        except ValueError as e:
            flash(str(e), "err")
    return render_template("auth.html", title=title)

@app.route("/register", methods=["GET", "POST"])
def register():
    return auth_view("Регистрация", Auth.register)

@app.route("/login", methods=["GET", "POST"])
def login():
    return auth_view("Вход", Auth.login)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("films"))

@app.route("/cabinet")
@login_required
def cabinet():
    db, uid = Database.get(), session["uid"]
    bookings = db.q("SELECT * FROM bookings WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
    notes = db.q("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
    ok = [b for b in bookings if b["status"] == CONFIRMED]
    return render_template("cabinet.html", bookings=bookings, notes=notes, movies=MOVIES,
                           active=len(ok), spent=sum(b["total"] for b in ok))

@app.route("/ticket/<code>")
@login_required
def ticket(code):
    b = Database.get().q("SELECT * FROM bookings WHERE code=? AND user_id=?",
                         (code, session["uid"])).fetchone()
    if not b:
        abort(404)
    return render_template("ticket.html", b=b, m=MOVIES[b["movie_id"]])

@app.route("/cancel/<code>", methods=["POST"])
@login_required
def cancel(code):
    try:
        BookingFacade.cancel(session["uid"], code)
    except ValueError as e:
        flash(str(e), "err")
    return redirect(url_for("cabinet"))

if __name__ == "__main__":
    app.run(debug=True, port=5001)