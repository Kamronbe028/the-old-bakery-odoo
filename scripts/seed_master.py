"""The Old Bakery: asosiy ma'lumotlar (master data).

Odoo shell ichida ishga tushadi (`env` tayyor bo'ladi):
    python odoo-bin shell -c odoo.conf -d the_old_bakery --no-http < seed_master.py

Qayta ishga tushirish xavfsiz: har bir yozuv `old_bakery_seed.<nom>` xml id bilan
saqlanadi va qayta yaratilmaydi.
"""
from datetime import timedelta

from odoo import fields

SEED = "old_bakery_seed"
IMD = env["ir.model.data"]


def ref(name):
    return env.ref(f"{SEED}.{name}", raise_if_not_found=False)


def upsert(name, model, vals):
    rec = ref(name)
    if rec:
        return rec
    rec = env[model].create(vals)
    IMD.create({"module": SEED, "name": name, "model": model, "res_id": rec.id, "noupdate": True})
    return rec


UOM = {
    "dona": env.ref("uom.product_uom_unit"),
    "kg": env.ref("uom.product_uom_kgm"),
    "g": env.ref("uom.product_uom_gram"),
    "l": env.ref("uom.product_uom_litre"),
}
company = env.company

# ---------------------------------------------------------------------------
# 1. Sozlamalar: lot, yaroqlilik muddati, ish markazlari, narxlar ro'yxati
# ---------------------------------------------------------------------------
settings = env["res.config.settings"].create({
    "group_stock_production_lot": True,
    "group_mrp_routings": True,
    "group_uom": True,
    "group_product_pricelist": True,
})
settings.execute()
env["ir.config_parameter"].set_param("old_bakery.seed_settings", "1")
print("Sozlamalar yoqildi")

# ---------------------------------------------------------------------------
# 2. Kategoriyalar
# ---------------------------------------------------------------------------
all_categ = env.ref("product.product_category_goods")
cat_raw = upsert("categ_raw", "product.category", {"name": "Xomashyo", "parent_id": all_categ.id})
cat_pack = upsert("categ_pack", "product.category", {"name": "Qadoq", "parent_id": all_categ.id})
cat_fg = upsert("categ_fg", "product.category", {"name": "Tayyor mahsulot", "parent_id": all_categ.id})
for c in (cat_raw, cat_pack, cat_fg):
    c.property_cost_method = "average"

pos_cat = {
    "non": upsert("poscat_bread", "pos.category", {"name": "Nonlar", "color": 3}),
    "pishiriq": upsert("poscat_pastry", "pos.category", {"name": "Pishiriqlar", "color": 5}),
    "tort": upsert("poscat_cake", "pos.category", {"name": "Tortlar", "color": 9}),
    "shirinlik": upsert("poscat_sweet", "pos.category", {"name": "Pechenye", "color": 2}),
}
web_cat = {
    "non": upsert("webcat_bread", "product.public.category", {"name": "Nonlar"}),
    "pishiriq": upsert("webcat_pastry", "product.public.category", {"name": "Pishiriqlar"}),
    "tort": upsert("webcat_cake", "product.public.category", {"name": "Tortlar"}),
    "shirinlik": upsert("webcat_sweet", "product.public.category", {"name": "Pechenye"}),
}

# ---------------------------------------------------------------------------
# 3. Yetkazib beruvchilar va mijozlar (to'qima kompaniyalar)
# ---------------------------------------------------------------------------
uz = env.ref("base.uz")


def partner(name, key, **vals):
    return upsert(key, "res.partner", {"name": name, "is_company": True, "country_id": uz.id,
                                       "city": vals.pop("city", "Toshkent"), **vals})


suppliers = {
    "un": partner("Bobur Tegirmon MChJ", "sup_mill", supplier_rank=1, phone="+998 71 200 11 22",
                  street="Sergeli tumani, Yangi Sergeli 4", comment="Asosiy un yetkazib beruvchi"),
    "sut": partner("Oq Sut Zavodi MChJ", "sup_dairy", supplier_rank=1, phone="+998 71 200 33 44",
                   street="Qibray tumani, Sanoat zonasi"),
    "bakaleya": partner("Shirin Hayot Savdo", "sup_grocery", supplier_rank=1, phone="+998 71 200 55 66",
                        street="Chilonzor, Bunyodkor shoh ko'chasi 18"),
    "qadoq": partner("PackPro Qadoq MChJ", "sup_pack", supplier_rank=1, phone="+998 71 200 77 88",
                     street="Yangihayot sanoat hududi"),
}

b2b = upsert("pl_b2b", "product.pricelist", {
    "name": "B2B ulgurji (-15%)", "currency_id": company.currency_id.id,
    "item_ids": [(0, 0, {"applied_on": "3_global", "compute_price": "percentage", "percent_price": 15})],
})
cafe = upsert("pl_cafe", "product.pricelist", {
    "name": "Kafe va restoranlar (-10%)", "currency_id": company.currency_id.id,
    "item_ids": [(0, 0, {"applied_on": "3_global", "compute_price": "percentage", "percent_price": 10})],
})

customers = {
    "sharq": partner("Sharq Kafe", "cus_sharq_cafe", customer_rank=1, street="Yunusobod, Amir Temur 107",
                     property_product_pricelist=cafe.id),
    "morning": partner("Morning Coffee", "cus_morning", customer_rank=1, street="Mirobod, Shahrisabz 5",
                       property_product_pricelist=cafe.id),
    "gumbaz": partner("Ko'k Gumbaz restorani", "cus_gumbaz", customer_rank=1, street="Shayxontohur, Navoiy 30",
                      property_product_pricelist=cafe.id),
    "oila": partner("Oila Supermarket", "cus_oila", customer_rank=1, street="Chilonzor 9-kvartal",
                    property_product_pricelist=b2b.id),
    "barakat": partner("Barakat oziq-ovqat do'koni", "cus_barakat", customer_rank=1,
                       street="Olmazor, Qorasaroy 12", property_product_pricelist=b2b.id),
    "toyxona": partner("Navro'z to'yxonasi", "cus_toyxona", customer_rank=1, street="Sergeli, Yangi hayot 2",
                       property_product_pricelist=cafe.id),
}
print("Hamkorlar:", len(suppliers), "yetkazib beruvchi,", len(customers), "B2B mijoz")

# ---------------------------------------------------------------------------
# 4. Xomashyo
# ---------------------------------------------------------------------------
RAW = [
    # key, nom, uom, tannarx (so'm), yetkazib beruvchi, lot+muddat (kun), min, max
    ("flour", "Un, oliy nav", "kg", 6500, "un", 180, 300, 1500),
    ("flour1", "Un, 1-nav", "kg", 5200, "un", 180, 150, 800),
    ("rye", "Javdar uni", "kg", 9000, "un", 180, 40, 200),
    ("sugar", "Shakar", "kg", 12000, "bakaleya", 0, 50, 250),
    ("salt", "Osh tuzi", "kg", 3000, "bakaleya", 0, 15, 60),
    ("yeast", "Quruq xamirturush", "kg", 60000, "bakaleya", 365, 5, 25),
    ("butter", "Sariyog' 82%", "kg", 95000, "sut", 30, 25, 120),
    ("milk", "Sut 3.2%", "l", 11000, "sut", 5, 40, 200),
    ("cream", "Qaymoq 33%", "l", 45000, "sut", 7, 10, 50),
    ("eggs", "Tuxum", "dona", 1500, "sut", 21, 300, 1500),
    ("oil", "O'simlik yog'i", "l", 22000, "bakaleya", 0, 20, 100),
    ("sesame", "Kunjut", "kg", 40000, "bakaleya", 0, 5, 25),
    ("nigella", "Sedana", "kg", 45000, "bakaleya", 0, 3, 15),
    ("cocoa", "Kakao kukuni", "kg", 80000, "bakaleya", 0, 3, 15),
    ("choco", "Qora shokolad", "kg", 120000, "bakaleya", 0, 5, 25),
    ("honey", "Asal", "kg", 85000, "bakaleya", 0, 5, 25),
    ("condmilk", "Quyultirilgan sut", "kg", 38000, "sut", 90, 10, 40),
    ("bag", "Qog'oz paket", "dona", 300, "qadoq", 0, 1000, 5000),
    ("box", "Tort qutisi", "dona", 4000, "qadoq", 0, 30, 150),
    ("cbox", "Pechenye qutisi", "dona", 1800, "qadoq", 0, 100, 500),
]

raw = {}
for key, name, uom, cost, sup, life, mn, mx in RAW:
    vals = {
        "name": name, "type": "consu", "is_storable": True, "uom_id": UOM[uom].id,
        "categ_id": (cat_pack if uom == "dona" and key in ("bag", "box", "cbox") else cat_raw).id,
        "standard_price": cost, "sale_ok": False, "purchase_ok": True,
        "seller_ids": [(0, 0, {"partner_id": suppliers[sup].id, "price": cost, "delay": 1 if sup == "sut" else 2})],
    }
    if life:
        vals.update({"tracking": "lot", "use_expiration_date": True, "expiration_time": life,
                     "removal_time": 0, "alert_time": max(1, life // 5)})
    tmpl = upsert(f"raw_{key}", "product.template", vals)
    raw[key] = tmpl.product_variant_id
    upsert(f"op_{key}", "stock.warehouse.orderpoint", {
        "product_id": raw[key].id, "product_min_qty": mn, "product_max_qty": mx,
        "location_id": env.ref("stock.warehouse0").lot_stock_id.id,
    })
print("Xomashyo:", len(raw))

# ---------------------------------------------------------------------------
# 5. Ish markazlari (uskunalar)
# ---------------------------------------------------------------------------
WC = [
    ("mixer", "Xamir qorgich", 45000, 5, 5),
    ("proof", "Tindirish shkafi", 15000, 0, 0),
    ("shape", "Shakl berish stoli", 60000, 0, 0),
    ("oven", "Konveksion pech", 80000, 15, 0),
    ("tandir", "Tandir", 70000, 20, 0),
    ("confect", "Qandolat sexi", 90000, 0, 0),
    ("pack", "Sovutish va qadoqlash", 40000, 0, 0),
]
wc = {}
for key, name, cost, tstart, tstop in WC:
    wc[key] = upsert(f"wc_{key}", "mrp.workcenter", {
        "name": name, "code": key.upper()[:6], "costs_hour": cost, "time_start": tstart, "time_stop": tstop,
        "time_efficiency": 100, "oee_target": 85,
    })
print("Ish markazlari:", len(wc))

# ---------------------------------------------------------------------------
# 6. Tayyor mahsulotlar va retseptlar (BoM)
# ---------------------------------------------------------------------------
# key, nom, narx, kategoriya, muddat (kun), partiya hajmi, komponentlar, operatsiyalar, tavsif
BREAD_OPS = [("Xamir qorish", "mixer", 15), ("Tindirish", "proof", 50), ("Shakl berish", "shape", 25),
             ("Pishirish", "oven", 30), ("Sovutish va qadoqlash", "pack", 30)]
TANDIR_OPS = [("Xamir qorish", "mixer", 15), ("Tindirish", "proof", 40), ("Zuvala va naqsh", "shape", 35),
              ("Tandirda pishirish", "tandir", 25), ("Sovutish va qadoqlash", "pack", 20)]
PASTRY_OPS = [("Xamir qorish", "mixer", 20), ("Qatlamlash va shakl", "shape", 60), ("Tindirish", "proof", 90),
              ("Pishirish", "oven", 20), ("Sovutish va qadoqlash", "pack", 25)]
CAKE_OPS = [("Korjlar pishirish", "oven", 40), ("Krem tayyorlash", "confect", 30),
            ("Yig'ish va bezash", "confect", 60), ("Qadoqlash", "pack", 10)]
COOKIE_OPS = [("Xamir tayyorlash", "mixer", 15), ("Shakl berish", "shape", 30), ("Pishirish", "oven", 15),
              ("Qutiga joylash", "pack", 20)]

FG = [
    ("patir", "Patir non", 6000, "non", 3, 50,
     {"flour": 12, "milk": 4, "butter": 1.2, "salt": 0.2, "yeast": 0.15, "sesame": 0.3, "bag": 50}, TANDIR_OPS,
     "Tandirda pishirilgan, sutli va sariyog'li an'anaviy patir."),
    ("obi", "Obi non", 4000, "non", 2, 60,
     {"flour1": 12, "salt": 0.25, "yeast": 0.15, "nigella": 0.15, "bag": 60}, TANDIR_OPS,
     "Har kungi dasturxon noni, sedana sepilgan."),
    ("baton", "Baton (oq)", 5000, "non", 3, 50,
     {"flour": 15, "sugar": 0.5, "salt": 0.3, "yeast": 0.2, "oil": 0.5, "bag": 50}, BREAD_OPS,
     "Klassik oq baton, yumshoq ichli."),
    ("rye", "Qora non (javdar)", 9000, "non", 5, 30,
     {"rye": 9, "flour1": 3, "salt": 0.2, "yeast": 0.1, "honey": 0.3, "bag": 30}, BREAD_OPS,
     "Javdar uni va asal bilan, uzoq saqlanadi."),
    ("sesbun", "Kunjutli bulochka", 3500, "pishiriq", 2, 80,
     {"flour": 6, "milk": 2.5, "sugar": 0.6, "butter": 0.5, "eggs": 10, "yeast": 0.1, "sesame": 0.3, "bag": 80},
     BREAD_OPS, "Kunjut sepilgan yumshoq bulochka."),
    ("milkbun", "Sutli bulochka", 3000, "pishiriq", 2, 80,
     {"flour": 6, "milk": 3, "sugar": 0.8, "butter": 0.4, "eggs": 8, "yeast": 0.1, "bag": 80}, BREAD_OPS,
     "Bolalar sevadigan shirin sutli bulochka."),
    ("croissant", "Kruassan (sariyog'li)", 12000, "pishiriq", 2, 40,
     {"flour": 4, "butter": 2.2, "milk": 1, "sugar": 0.4, "eggs": 6, "yeast": 0.08, "salt": 0.08, "bag": 40},
     PASTRY_OPS, "Fransuzcha qatlamli kruassan, 82% sariyog'da."),
    ("chococroissant", "Shokoladli kruassan", 15000, "pishiriq", 2, 40,
     {"flour": 4, "butter": 2.2, "milk": 1, "sugar": 0.4, "eggs": 6, "yeast": 0.08, "choco": 1.2, "bag": 40},
     PASTRY_OPS, "Ichida qora shokolad."),
    ("medovik", "Medovik torti", 180000, "tort", 4, 4,
     {"flour": 2, "honey": 0.6, "sugar": 1, "eggs": 24, "butter": 0.8, "cream": 2, "condmilk": 1.2, "box": 4},
     CAKE_OPS, "Asalli qatlamlar va qaymoqli krem. 1.5 kg."),
    ("napoleon", "Napoleon torti", 160000, "tort", 3, 4,
     {"flour": 2.4, "butter": 1.6, "milk": 3, "sugar": 1, "eggs": 16, "box": 4},
     CAKE_OPS, "Qatlamli xamir va qaymoqli krem. 1.4 kg."),
    ("cookie", "Sariyog'li pechenye (300 g)", 25000, "shirinlik", 30, 50,
     {"flour": 8, "butter": 4.5, "sugar": 3, "eggs": 30, "cbox": 50}, COOKIE_OPS,
     "Uyda pishgandek, qutida 300 g."),
    ("chococookie", "Shokoladli pechenye (300 g)", 28000, "shirinlik", 30, 50,
     {"flour": 7, "butter": 4, "sugar": 3, "eggs": 30, "cocoa": 0.8, "choco": 1.5, "cbox": 50}, COOKIE_OPS,
     "Kakao va shokolad bo'laklari bilan."),
]

fg = {}
for key, name, price, cat, life, batch, comps, ops, desc in FG:
    tmpl = upsert(f"fg_{key}", "product.template", {
        "name": name, "type": "consu", "is_storable": True, "uom_id": UOM["dona"].id, "categ_id": cat_fg.id,
        "list_price": price, "sale_ok": True, "purchase_ok": False, "invoice_policy": "delivery",
        "tracking": "lot", "use_expiration_date": True, "expiration_time": life,
        "removal_time": 0 if life <= 3 else 2, "alert_time": 1, "use_time": 0,
        "available_in_pos": True, "pos_categ_ids": [(6, 0, [pos_cat[cat].id])],
        "public_categ_ids": [(6, 0, [web_cat[cat].id])], "is_published": True,
        "description_sale": desc,
        "route_ids": [(6, 0, [env.ref("mrp.route_warehouse0_manufacture").id])],
    })
    fg[key] = tmpl.product_variant_id
    bom = upsert(f"bom_{key}", "mrp.bom", {
        "product_tmpl_id": tmpl.id, "product_qty": batch, "type": "normal", "consumption": "flexible",
        "code": f"{key.upper()}-{batch}",
        "bom_line_ids": [(0, 0, {"product_id": raw[c].id, "product_qty": q}) for c, q in comps.items()],
        "operation_ids": [(0, 0, {"name": n, "workcenter_id": wc[w].id, "time_mode": "manual",
                                  "time_cycle_manual": t, "sequence": i * 10})
                          for i, (n, w, t) in enumerate(ops)],
    })
    # Tannarx = retsept bo'yicha xomashyo narxi / partiya
    tmpl.standard_price = round(sum(raw[c].standard_price * q for c, q in comps.items()) / batch, 0)
print("Tayyor mahsulotlar va retseptlar:", len(fg))

# ---------------------------------------------------------------------------
# 7. Xodimlar
# ---------------------------------------------------------------------------
DEPTS = {
    "boshqaruv": "Boshqaruv", "ishlab": "Ishlab chiqarish", "savdo": "Savdo", "ombor": "Ombor va logistika",
    "moliya": "Moliya", "hr": "Kadrlar",
}
dept = {k: upsert(f"dept_{k}", "hr.department", {"name": v}) for k, v in DEPTS.items()}
JOBS = [
    ("director", "Direktor", "boshqaruv"), ("chief", "Bosh novvoy", "ishlab"), ("baker", "Novvoy", "ishlab"),
    ("confect", "Qandolatchi", "ishlab"), ("cashier", "Kassir", "savdo"), ("sales", "Sotuv menejeri", "savdo"),
    ("store", "Omborchi", "ombor"), ("buyer", "Xarid menejeri", "ombor"), ("driver", "Haydovchi-ekspeditor", "ombor"),
    ("acc", "Buxgalter", "moliya"), ("hr", "HR menejer", "hr"),
]
job = {k: upsert(f"job_{k}", "hr.job", {"name": n, "department_id": dept[d].id}) for k, n, d in JOBS}
EMP = [
    ("e1", "Jahongir Rasulov", "director", None),
    ("e2", "Sobir Xolmatov", "chief", "e1"),
    ("e3", "Anvar Qodirov", "baker", "e2"), ("e4", "Dilshod Yusupov", "baker", "e2"),
    ("e5", "Sherzod Karimov", "baker", "e2"), ("e6", "Bekzod Ergashev", "baker", "e2"),
    ("e7", "Nilufar Saidova", "confect", "e2"),
    ("e8", "Madina Tursunova", "cashier", "e1"), ("e9", "Gulnora Abdullayeva", "cashier", "e1"),
    ("e10", "Rustam Nazarov", "sales", "e1"),
    ("e11", "Olim Mirzayev", "store", "e1"), ("e12", "Akmal Sodiqov", "buyer", "e1"),
    ("e13", "Ulug'bek Hamroyev", "driver", "e11"), ("e14", "Farrux Toshpulatov", "driver", "e11"),
    ("e15", "Zarina Aliyeva", "acc", "e1"), ("e16", "Kamola Rahimova", "hr", "e1"),
]
emp = {}
for key, name, jk, parent in EMP:
    emp[key] = upsert(f"emp_{key}", "hr.employee", {
        "name": name, "job_id": job[jk].id, "job_title": job[jk].name, "department_id": job[jk].department_id.id,
        "parent_id": emp[parent].id if parent else False, "work_email": f"{key}@theoldbakery.uz",
    })
for d in dept.values():
    if not d.manager_id:
        d.manager_id = emp["e2"] if d == dept["ishlab"] else emp["e1"]
print("Xodimlar:", len(emp))

# ---------------------------------------------------------------------------
# 8. POS kassa
# ---------------------------------------------------------------------------
pos = ref("pos_shop")
if not pos:
    journal, pm_ids = env["pos.config"]._create_journal_and_payment_methods(
        cash_journal_vals={"name": "Do'kon kassasi (naqd)"})
    pos = upsert("pos_shop", "pos.config", {
        "name": "Do'kon kassasi", "journal_id": journal.id,
        "payment_method_ids": [(6, 0, pm_ids.ids if hasattr(pm_ids, "ids") else list(pm_ids))],
        "limit_categories": True, "iface_available_categ_ids": [(6, 0, [c.id for c in pos_cat.values()])],
    })
    for pm in pos.payment_method_ids:
        pm.name = "Naqd" if pm.is_cash_count else ("Karta (Humo/Uzcard)" if pm.journal_id.type == "bank" else pm.name)
print("POS:", pos.name, [p.name for p in pos.payment_method_ids])

env.cr.commit()
print("TAYYOR: asosiy ma'lumotlar yuklandi")
