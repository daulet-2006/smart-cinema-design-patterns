from config import TICKET_TYPES, ADDONS

#(Factory Method)
class Ticket:
    def __init__(self, name, price):
        self.name, self.price = name, price

    def cost(self):
        return self.price

    def desc(self):
        return self.name

class TicketFactory:
    @classmethod
    def create(cls, kind):
        if kind not in TICKET_TYPES:
            raise ValueError("Неизвестный тип билета")
        return Ticket(*TICKET_TYPES[kind])

#(Decorator)
class Addon:
    def __init__(self, wrapped, key):
        if key not in ADDONS:
            raise ValueError("Неизвестное дополнение")
        self.wrapped, self.key = wrapped, key

    def cost(self):
        return self.wrapped.cost() + ADDONS[self.key][1]

    def desc(self):
        return f"{self.wrapped.desc()} + {ADDONS[self.key][0]}"