import uuid
from werkzeug.security import check_password_hash, generate_password_hash

from config import MOVIES, ALL_SEATS, CONFIRMED, CANCELLED
from database import Database
from domain import TicketFactory, Addon
from discounts import best_discount
from notifications import notifier

#(Facade)
class BookingFacade:
    @staticmethod
    def taken(movie_id, time):
        rows = Database.get().q("SELECT seats FROM bookings WHERE movie_id=? AND time=? AND status=?",
                                (movie_id, time, CONFIRMED)).fetchall()
        return {s for r in rows for s in r["seats"].split(",")}

    @staticmethod
    def quote(kind, addons, n, time, promo=""):
        ticket = TicketFactory.create(kind)
        for key in addons:
            ticket = Addon(ticket, key)
        subtotal = ticket.cost() * n
        rule = best_discount({"n": n, "time": time, "promo": promo})
        discount = round(subtotal * rule.rate)
        return {"desc": ticket.desc(), "unit": ticket.cost(), "subtotal": subtotal,
                "discount": discount, "rule": rule.name, "total": subtotal - discount}

    @staticmethod
    def book(user_id, movie_id, time, seats, kind, addons, promo=""):
        if movie_id not in MOVIES or time not in MOVIES[movie_id]["times"]:
            raise ValueError("Сеанс не найден")
        if not seats:
            raise ValueError("Выберите места")
        if len(set(seats)) != len(seats) or any(s not in ALL_SEATS for s in seats):
            raise ValueError("Некорректные места")
        busy = sorted(set(seats) & BookingFacade.taken(movie_id, time))
        if busy:
            raise ValueError("Места уже заняты: " + ", ".join(busy))
        q = BookingFacade.quote(kind, addons, len(seats), time, promo)
        code = "T" + uuid.uuid4().hex[:8].upper()
        Database.get().q(
            "INSERT INTO bookings(code,user_id,movie_id,time,seats,kind,addons,rule,total,status) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (code, user_id, movie_id, time, ",".join(seats), kind, ",".join(addons),
             q["rule"], q["total"], CONFIRMED))
        notifier.notify(user_id, f"Билет {code} подтверждён: {q['total']} ₸")
        return code

    @staticmethod
    def cancel(user_id, code):
        row = Database.get().q("SELECT id FROM bookings WHERE code=? AND user_id=? AND status=?",
                               (code, user_id, CONFIRMED)).fetchone()
        if not row:
            raise ValueError("Бронь не найдена")
        Database.get().q("UPDATE bookings SET status=? WHERE id=?", (CANCELLED, row["id"]))
        notifier.notify(user_id, f"Бронь {code} отменена, места свободны")

#Аккаунты
class Auth:
    @staticmethod
    def register(login, password):
        login = login.strip()
        if len(login) < 3 or len(password) < 4:
            raise ValueError("Логин от 3 символов, пароль от 4")
        db = Database.get()
        if db.q("SELECT 1 FROM users WHERE login=?", (login,)).fetchone():
            raise ValueError("Такой логин уже занят")
        return db.q("INSERT INTO users(login, pw) VALUES(?, ?)",
                    (login, generate_password_hash(password))).lastrowid

    @staticmethod
    def login(login, password):
        row = Database.get().q("SELECT * FROM users WHERE login=?", (login.strip(),)).fetchone()
        if not row or not check_password_hash(row["pw"], password):
            raise ValueError("Неверный логин или пароль")
        return row["id"]