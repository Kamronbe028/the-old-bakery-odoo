"""Tannarx va narxlarni realistik qilish (2026-yil dekabr, Toshkent).

Uskuna-soat xarajati: ish haqi + amortizatsiya + gaz/elektr. Pech va tandir bir vaqtda
bir nechta partiya pishiradi, shuning uchun soatlik xarajat partiyaga bo'lib olinadi.
"""
SEED = "old_bakery_seed"
r = lambda n: env.ref(f"{SEED}.{n}")
for key, cost in {"mixer": 20000, "proof": 5000, "shape": 30000, "oven": 35000,
                  "tandir": 30000, "confect": 40000, "pack": 18000}.items():
    r(f"wc_{key}").costs_hour = cost
# Patir: sariyog' 1.2 kg -> 0.6 kg (an'anaviy retsept)
line = r("bom_patir").bom_line_ids.filtered(lambda l: l.product_id == r("raw_butter").product_variant_id)
line.product_qty = 0.6
PRICES = {"patir": 9000, "obi": 4500, "baton": 6000, "rye": 12000, "sesbun": 4500, "milkbun": 4000,
          "croissant": 16000, "chococroissant": 19000, "medovik": 220000, "napoleon": 190000,
          "cookie": 32000, "chococookie": 35000}
for k, p in PRICES.items():
    r(f"fg_{k}").list_price = p
env.cr.commit()
for t in env["product.template"].search([("bom_ids", "!=", False), ("sale_ok", "=", True)]):
    print(f"{t.name[:28]:28} tannarx {t.bakery_unit_cost:8.0f} narx(QQSsiz) {t.bakery_price_excl:8.0f} marja {t.bakery_margin_pct:5.1f}%")
