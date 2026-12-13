#(Strategy)
class NoDiscount:
    name, rate = "Без скидки", 0.0

    def applies(self, ctx):
        return True

class PromoDiscount(NoDiscount):
    name, rate = "Промокод KINO10 (-10%)", 0.10

    def applies(self, ctx):
        return ctx["promo"] == "KINO10"

class GroupDiscount(NoDiscount):
    name, rate = "Группа от 4 билетов (-15%)", 0.15

    def applies(self, ctx):
        return ctx["n"] >= 4

class MorningDiscount(NoDiscount):
    name, rate = "Утренний сеанс до 12:00 (-20%)", 0.20

    def applies(self, ctx):
        return int(ctx["time"][:2]) < 12

STRATEGIES = [NoDiscount(), PromoDiscount(), GroupDiscount(), MorningDiscount()]

def best_discount(ctx):
    return max((s for s in STRATEGIES if s.applies(ctx)), key=lambda s: s.rate)