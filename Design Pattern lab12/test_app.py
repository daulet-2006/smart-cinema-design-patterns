import unittest
from app import app
from database import Database
from services import BookingFacade, Auth

def book(uid, seats, time="19:00", mid=1, kind="adult", addons=(), promo=""):
    return BookingFacade.book(uid, mid, time, list(seats), kind, list(addons), promo)

def total(code):
    return Database.get().q("SELECT total FROM bookings WHERE code=?", (code,)).fetchone()["total"]

class CinemaTests(unittest.TestCase):
    def setUp(self):
        Database.reset(":memory:")
        self.uid = Auth.register("anna", "1234")

    def test_1_register_and_login(self):
        self.assertEqual(Auth.login("anna", "1234"), self.uid)

    def test_2_duplicate_login_and_wrong_password(self):
        with self.assertRaises(ValueError):
            Auth.register("anna", "xxxx")
        with self.assertRaises(ValueError):
            Auth.login("anna", "bad")

    def test_3_price_with_addon(self):
        self.assertEqual(total(book(self.uid, ["A1", "A2"], addons=["popcorn"])), 6600)

    def test_4_taken_seat_rejected(self):
        book(self.uid, ["A1"])
        with self.assertRaises(ValueError):
            book(self.uid, ["A1"])

    def test_5_best_discount_is_chosen(self):
        code = book(self.uid, ["B1", "B2", "B3", "B4"], mid=2, time="16:00", kind="student", promo="KINO10")
        self.assertEqual(total(code), 5950)

    def test_6_morning_discount(self):
        self.assertEqual(BookingFacade.quote("adult", [], 1, "10:00")["total"], 2000)

    def test_7_cancel_frees_seat_and_notifies(self):
        code = book(self.uid, ["C1"])
        BookingFacade.cancel(self.uid, code)
        self.assertNotIn("C1", BookingFacade.taken(1, "19:00"))
        n = Database.get().q("SELECT COUNT(*) c FROM notifications WHERE user_id=?", (self.uid,)).fetchone()["c"]
        self.assertEqual(n, 2)

    def test_8_cabinet_requires_login_and_flow_over_http(self):
        c = app.test_client()
        self.assertEqual(c.get("/cabinet").status_code, 302)
        c.post("/login", data={"login": "anna", "password": "1234"})
        r = c.post("/session/1/19:00", data={"seats": ["D1"], "kind": "adult", "action": "book"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("Подтверждён", c.get("/cabinet").get_data(as_text=True))