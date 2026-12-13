from functools import wraps
from flask import flash, has_request_context
from database import Database

#(Observer)
class Notifier:
    def __init__(self):
        self._observers = []

    def subscribe(self, fn):
        self._observers.append(fn)

    def notify(self, user_id, msg):
        for fn in self._observers:
            fn(user_id, msg)

notifier = Notifier()

notifier.subscribe(lambda uid, msg: Database.get().q(
    "INSERT INTO notifications(user_id, msg) VALUES(?, ?)", (uid, msg)))
notifier.subscribe(lambda uid, msg: flash(msg, "ok") if has_request_context() else None)