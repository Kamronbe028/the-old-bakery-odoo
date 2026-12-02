"""The Old Bakery: oxirgi 30 kunlik "jonli" tarix va bugungi ochiq ishlar.

Odoo shell ichida ishga tushadi:
    python odoo-bin shell -c odoo.conf -d the_old_bakery --no-http < seed_history.py

Har kun uchun haqiqiy biznes ritmi:
    10:00 B2B buyurtmalar (ertangi kun uchun)   14:00 xomashyo xaridi (ertangi reja bo'yicha)
    18:00 xomashyo qabul + yetkazib beruvchi hisobi
    02:00–06:00 ishlab chiqarish (MO, lot, muddat)  06:30 B2B yetkazish   09:00 hisob-faktura
    07:00–20:00 do'kon savdosi (POS)   20:30 kassani yopish   20:45 muddati o'tgan mahsulotni brakka chiqarish
Vaqtlar Toshkent vaqti (UTC+5); freezegun bilan har bir amal o'z vaqtida bajariladi.
"""
import math
import os
import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

SEED = "old_bakery_seed"
DAYS = int(os.environ.get("BAKERY_DAYS", "30"))
DRY_RUN = os.environ.get("BAKERY_DRY_RUN") == "1"
ONLY_TODAY = os.environ.get("BAKERY_ONLY_TODAY") == "1"
random.seed(2026)
TZ = timedelta(hours=5)

if env["ir.config_parameter"].get_param("old_bakery.history_done") and not ONLY_TODAY:
    raise SystemExit("Tarix allaqachon yuklangan (old_bakery.history_done).")


def commit():
    if not DRY_RUN:
        env.cr.commit()


def r(name):
    return env.ref(f"{SEED}.{name}")


def at(day, hh, mm=0):
    """Toshkent vaqtini UTC naive datetime'ga aylantiradi."""
    return datetime.combine(day, time(0, 0)) + timedelta(hours=hh, minutes=mm) - TZ


company = env.company
admin = env.ref("base.user_admin")
admin.tz = "Asia/Tashkent"
admin.lang = "en_US"
stock_loc = env.ref("stock.warehouse0").lot_stock_id
Quant = env["stock.quant"]

FG_KEYS = ["patir", "obi", "baton", "rye", "sesbun", "milkbun", "croissant", "chococroissant",
           "medovik", "napoleon", "cookie", "chococookie"]
RAW_KEYS = ["flour", "flour1", "rye", "sugar", "salt", "yeast", "butter", "milk", "cream", "eggs", "oil",
            "sesame", "nigella", "cocoa", "choco", "honey", "condmilk", "bag", "box", "cbox"]
fg = {k: r(f"fg_{k}").product_variant_id for k in FG_KEYS}
raw = {k: r(f"raw_{k}").product_variant_id for k in RAW_KEYS}
bom = {k: r(f"bom_{k}") for k in FG_KEYS}
cust = {k: r(f"cus_{k}") for k in ["sharq_cafe", "morning", "gumbaz", "oila", "barakat", "toyxona"]}
pos_config = r("pos_shop")
sales_user = admin

# ---------------------------------------------------------------------------
# Tayyorgarlik: FEFO, muddat sozlamalari, POS lotni avtomatik tanlaydi
# ---------------------------------------------------------------------------
fefo = env.ref("product_expiry.removal_fefo")
for c in ("categ_raw", "categ_pack", "categ_fg"):
    r(c).removal_strategy_id = fefo
for k, p in fg.items():
    life = p.expiration_time
    p.product_tmpl_id.write({"removal_time": 0 if life <= 3 else 2, "alert_time": 1, "use_time": 0})
for k, p in raw.items():
    if p.tracking == "lot":
        p.product_tmpl_id.write({"removal_time": 0, "alert_time": max(1, p.expiration_time // 5), "use_time": 0})
# Tez buziladigan xomashyo uchun min/max ni kichraytiramiz
for key, mn, mx in [("milk", 20, 60), ("cream", 4, 12), ("eggs", 200, 700), ("butter", 20, 80)]:
    r(f"op_{key}").write({"product_min_qty": mn, "product_max_qty": mx})
pos_config.picking_type_id.write({"use_create_lots": False, "use_existing_lots": False})
# O'zbekistonda chakana narxlar QQS bilan birga ko'rsatiladi
company.account_sale_tax_id.price_include_override = "tax_included"
company.point_of_sale_update_stock_quantities = "closing"

# Chakana talab (kuniga, dona) va B2B mijozlar profili
# POS uchun debitorlik hisobi (l10n_uz rejasida yo'q)
if not company.account_default_pos_receivable_account_id:
    company.account_default_pos_receivable_account_id = env["account.account"].create({
        "code": "4011", "name": "POS savdolari bo'yicha debitorlik", "account_type": "asset_receivable",
        "reconcile": True,
    })

RETAIL = {"patir": 55, "obi": 110, "baton": 70, "rye": 18, "sesbun": 55, "milkbun": 50, "croissant": 28,
          "chococroissant": 22, "medovik": 2, "napoleon": 2, "cookie": 6, "chococookie": 5}
B2B_PROFILE = {
    "sharq_cafe": {"croissant": (20, 40), "chococroissant": (10, 25), "sesbun": (15, 30)},
    "morning": {"croissant": (25, 45), "chococroissant": (20, 35), "milkbun": (10, 20)},
    "gumbaz": {"patir": (30, 60), "obi": (30, 50)},
    "oila": {"baton": (30, 60), "obi": (40, 80), "rye": (10, 20), "patir": (20, 35)},
    "barakat": {"obi": (30, 50), "baton": (20, 40), "milkbun": (15, 25)},
}
WEEKDAY_FACTOR = [0.9, 0.95, 1.0, 1.0, 1.1, 1.35, 1.25]  # Du..Ya


def available(product, when):
    """Muddati o'tmagan, sotish mumkin bo'lgan qoldiq."""
    quants = Quant.search([("product_id", "=", product.id), ("location_id", "child_of", stock_loc.id),
                           ("quantity", ">", 0)])
    total = 0.0
    for q in quants:
        if q.lot_id and q.lot_id.removal_date and q.lot_id.removal_date <= when:
            continue
        total += q.quantity - q.reserved_quantity
    return total


def b2b_orders_for(day):
    """Ertangi kun (day) uchun B2B buyurtmalar: kecha 10:00–12:00 da keladi."""
    orders = []
    wd = day.weekday()
    for ck, profile in B2B_PROFILE.items():
        if ck in ("sharq_cafe", "morning") and wd == 6:
            continue  # yakshanba kafelar yopiq
        if random.random() < 0.15:
            continue
        lines = [(fg[pk], random.randint(*rng)) for pk, rng in profile.items()]
        if ck in ("oila", "barakat") and wd in (0, 3):
            lines.append((fg["cookie"], random.randint(10, 20)))
            lines.append((fg["chococookie"], random.randint(8, 15)))
        orders.append((cust[ck], lines))
    if wd in (5, 6) and random.random() < 0.6:  # dam olish kunlari to'y
        orders.append((cust["toyxona"], [(fg["patir"], random.choice([150, 200, 250])),
                                         (fg["medovik"], random.randint(2, 4)), (fg["napoleon"], random.randint(2, 4))]))
    created = env["sale.order"]
    for i, (partner, lines) in enumerate(orders):
        t = at(day - timedelta(days=1), 10, 5 + i * 17)
        with freeze_time(t):
            so = env["sale.order"].create({
                "partner_id": partner.id, "user_id": sales_user.id, "date_order": t,
                "commitment_date": at(day, 7),
                "order_line": [(0, 0, {"product_id": p.id, "product_uom_qty": q}) for p, q in lines],
            })
            so.action_confirm()
        created |= so
    return created


def plan_production(day, orders):
    demand = defaultdict(float)
    for so in orders:
        for line in so.order_line:
            demand[line.product_id] += line.product_uom_qty
    factor = WEEKDAY_FACTOR[day.weekday()]
    when = at(day, 2)
    plan = {}
    for k, p in fg.items():
        stock = available(p, when + timedelta(hours=10))
        if k in ("cookie", "chococookie"):
            need = demand[p] + RETAIL[k] * 4 - stock
            qty = 50 if need > 0 else 0
        elif k in ("medovik", "napoleon"):
            qty = max(0, math.ceil(demand[p] + RETAIL[k] * factor + 1 - stock))
        else:
            qty = max(0, math.ceil((demand[p] + RETAIL[k] * factor * 1.05 - stock) / 10) * 10)
        if qty:
            plan[k] = qty
    return plan


def components_needed(plan):
    need = defaultdict(float)
    for k, qty in plan.items():
        b = bom[k]
        for line in b.bom_line_ids:
            need[line.product_id] += line.product_qty * qty / b.product_qty
    return need


def purchase(day, need_by_product, receive=True, confirm=True):
    """Kecha 14:00 da xarid, 18:00 da qabul + hisob."""
    by_supplier = defaultdict(list)
    for p, qty in need_by_product.items():
        if qty <= 0:
            continue
        seller = p.seller_ids[:1]
        by_supplier[seller.partner_id].append((p, qty, seller.price))
    pos_ = env["purchase.order"]
    for i, (sup, lines) in enumerate(by_supplier.items()):
        t = at(day, 14, i * 7)
        with freeze_time(t):
            po = env["purchase.order"].create({
                "partner_id": sup.id, "date_order": t, "date_planned": at(day, 18),
                "order_line": [(0, 0, {"product_id": p.id, "product_qty": q, "price_unit": pr}) for p, q, pr in lines],
            })
            if confirm:
                po.button_confirm()
        pos_ |= po
        if receive and confirm:
            with freeze_time(at(day, 18, i * 5)):
                for picking in po.picking_ids.filtered(lambda pk: pk.state not in ("done", "cancel")):
                    picking.action_assign()
                    for move in picking.move_ids:
                        if move.product_id.tracking == "lot":
                            move.move_line_ids.unlink()
                            env["stock.move.line"].create({
                                "move_id": move.id, "picking_id": picking.id, "product_id": move.product_id.id,
                                "product_uom_id": move.product_uom.id, "quantity": move.product_uom_qty,
                                "location_id": move.location_id.id, "location_dest_id": move.location_dest_id.id,
                                "lot_name": f"{move.product_id.default_code or 'LOT'}-{day:%y%m%d}-{sup.id}",
                            })
                        else:
                            move.quantity = move.product_uom_qty
                        move.picked = True
                    picking.with_context(skip_backorder=True, picking_ids_not_to_backorder=picking.ids).button_validate()
                po.action_create_invoice()
                for bill in po.invoice_ids.filtered(lambda m: m.state == "draft"):
                    bill.write({"invoice_date": day, "ref": f"YB-{sup.id}-{day:%y%m%d}"})
                    bill.action_post()
    return pos_


def restock(day, plan_next):
    need = components_needed(plan_next)
    when = at(day + timedelta(days=1), 2)
    order = {}
    for key, p in raw.items():
        avail = available(p, when + timedelta(days=1))
        op = r(f"op_{key}")
        target = need.get(p, 0) * 1.3 + op.product_min_qty
        if avail < target:
            qty = max(target - avail, op.product_max_qty - avail) if p.tracking != "lot" or p.expiration_time > 30 \
                else target - avail + need.get(p, 0)
            rounding = 1 if p.uom_id.name in ("kg", "L") else 50
            order[p] = math.ceil(qty / rounding) * rounding
    return purchase(day, order)


def produce(day, plan, finish=True):
    mos = env["mrp.production"]
    for i, (k, qty) in enumerate(plan.items()):
        start = at(day, 2, (i * 9) % 60)
        with freeze_time(start):
            mo = env["mrp.production"].create({
                "product_id": fg[k].id, "product_qty": qty, "bom_id": bom[k].id,
                "product_uom_id": fg[k].uom_id.id, "date_start": start, "user_id": admin.id,
                "origin": f"Kunlik reja {day:%d.%m}",
            })
            mo.action_confirm()
            mo.action_assign()
        if finish:
            with freeze_time(at(day, 5, (i * 4) % 60)):
                mo.action_generate_serial()
                res = mo.with_context(skip_consumption=True, skip_backorder=True).button_mark_done()
                if mo.state != "done":
                    raise RuntimeError(f"MO {mo.name} yopilmadi: {res}")
        mos |= mo
    return mos


def deliver_and_invoice(day, orders, leave_last_draft=False):
    for i, so in enumerate(orders):
        with freeze_time(at(day, 6, 30 + i % 25)):
            for picking in so.picking_ids.filtered(lambda pk: pk.state not in ("done", "cancel")):
                picking.action_assign()
                for move in picking.move_ids:
                    if move.quantity < move.product_uom_qty:
                        move.quantity = move.product_uom_qty
                    move.picked = True
                picking.with_context(skip_backorder=True, picking_ids_not_to_backorder=picking.ids,
                                     skip_sms=True).button_validate()
        with freeze_time(at(day, 9, i % 50)):
            inv = so._create_invoices()
            inv.invoice_date = day
            if not (leave_last_draft and so == orders[-1]):
                inv.action_post()


def pay_invoices(day):
    """Mijozlar 3–12 kunda, biz yetkazib beruvchiga 7 kunda to'laymiz."""
    moves = env["account.move"].search([
        ("state", "=", "posted"), ("payment_state", "in", ["not_paid", "partial"]),
        ("move_type", "in", ["out_invoice", "in_invoice"]),
    ])
    for m in moves:
        age = (day - m.invoice_date).days
        due = 7 if m.move_type == "in_invoice" else 3 + (m.id % 10)
        if age >= due:
            with freeze_time(at(day, 11)):
                env["account.payment.register"].with_context(
                    active_model="account.move", active_ids=m.ids).create({"payment_date": day}).action_create_payments()


def tax_amounts(product, price, qty):
    taxes = product.taxes_id.filtered(lambda t: t.company_id == company)
    res = taxes.compute_all(price, company.currency_id, qty, product=product)
    return taxes, res["total_excluded"], res["total_included"]


def pos_day(day, close=True, until_hour=20):
    factor = WEEKDAY_FACTOR[day.weekday()]
    with freeze_time(at(day, 6, 50)):
        session = env["pos.session"].create({"config_id": pos_config.id, "user_id": admin.id})
        session.set_opening_control(0, "")
    cash_pm = pos_config.payment_method_ids.filtered("is_cash_count")[:1]
    card_pm = pos_config.payment_method_ids.filtered(lambda m: m.journal_id.type == "bank")[:1]
    weights = {k: RETAIL[k] * factor for k in FG_KEYS}
    target_units = sum(weights.values()) * random.uniform(0.85, 1.0)
    sold = 0
    times = []
    while sold < target_units:
        n_lines = random.choice([1, 1, 2, 2, 2, 3, 4])
        picks = random.choices(FG_KEYS, weights=[weights[k] for k in FG_KEYS], k=n_lines)
        lines = defaultdict(int)
        for k in picks:
            lines[k] += 1 if k in ("medovik", "napoleon") else random.choice([1, 1, 2, 2, 3, 4] if k == "obi" else [1, 1, 2, 3])
        sold += sum(lines.values())
        times.append(lines)
    hours = sorted(random.uniform(7, min(until_hour, 20)) for _ in times)
    sold_now = defaultdict(float)  # POS ombordan sessiya yopilganda chiqaradi, shuning uchun o'zimiz sanaymiz
    stock_at_open = {k: available(fg[k], at(day, 7)) for k in FG_KEYS}
    for lines, h in zip(times, hours):
        t = at(day, int(h), int((h % 1) * 60))
        with freeze_time(t):
            vals_lines = []
            total = tax = 0.0
            for idx, (k, qty) in enumerate(lines.items()):
                p = fg[k]
                if stock_at_open[k] - sold_now[k] < qty:
                    continue
                sold_now[k] += qty
                taxes, excl, incl = tax_amounts(p, p.lst_price, qty)
                vals_lines.append((0, 0, {
                    "name": f"L{idx}", "product_id": p.id, "qty": qty, "price_unit": p.lst_price,
                    "price_subtotal": excl, "price_subtotal_incl": incl, "tax_ids": [(6, 0, taxes.ids)],
                    "full_product_name": p.name,
                }))
                total += incl
                tax += incl - excl
            if not vals_lines:
                continue
            order = env["pos.order"].create({
                "session_id": session.id, "company_id": company.id, "lines": vals_lines,
                "amount_tax": tax, "amount_total": total, "amount_paid": 0, "amount_return": 0,
                "date_order": t,
            })
            pm = cash_pm if random.random() < 0.55 else card_pm
            order.add_payment({"pos_order_id": order.id, "amount": total, "payment_method_id": pm.id,
                               "payment_date": t})
            order.action_pos_order_paid()
    if close:
        with freeze_time(at(day, 20, 30)):
            session.post_closing_cash_details(session.cash_register_balance_end)
            res = session.close_session_from_ui()
            if not res.get("successful"):
                raise RuntimeError(f"Sessiya yopilmadi: {res}")
    return session


def waste(day):
    """Muddati o'tgan lotlarni brakka chiqarish."""
    when = at(day, 20, 45)
    with freeze_time(when):
        quants = Quant.search([("location_id", "child_of", stock_loc.id), ("quantity", ">", 0),
                               ("lot_id.removal_date", "<=", when + timedelta(hours=6))])
        for q in quants:
            if q.reserved_quantity:
                continue
            scrap = env["stock.scrap"].create({
                "product_id": q.product_id.id, "lot_id": q.lot_id.id, "scrap_qty": q.quantity,
                "product_uom_id": q.product_id.uom_id.id, "location_id": q.location_id.id,
                "origin": "Muddati o'tdi",
            })
            scrap.action_validate()


if not ONLY_TODAY:
    # ---------------------------------------------------------------------------
    # 0-kun: boshlang'ich qoldiq (inventarizatsiya)
    # ---------------------------------------------------------------------------
    today = date.today()
    start = today - timedelta(days=DAYS)
    with freeze_time(at(start - timedelta(days=1), 9)):
        for key, p in raw.items():
            op = r(f"op_{key}")
            qty = op.product_max_qty
            lot = False
            if p.tracking == "lot":
                lot = env["stock.lot"].create({"product_id": p.id, "name": f"BOSH-{key.upper()}"})
            Quant.with_context(inventory_mode=True).create({
                "product_id": p.id, "location_id": stock_loc.id, "inventory_quantity": qty,
                "lot_id": lot.id if lot else False,
            }).action_apply_inventory()
    commit()
    print("Boshlang'ich qoldiq kiritildi")

    # ---------------------------------------------------------------------------
    # Tarix: har kun
    # ---------------------------------------------------------------------------
    orders_next = b2b_orders_for(start)
    plan_next = plan_production(start, orders_next)
    restock(start - timedelta(days=1), plan_next)
    for n in range(DAYS):
        day = start + timedelta(days=n)
        orders, plan = orders_next, plan_next
        produce(day, plan)
        deliver_and_invoice(day, orders)
        pos_day(day)
        # ertangi kun
        tomorrow = day + timedelta(days=1)
        orders_next = b2b_orders_for(tomorrow)
        plan_next = plan_production(tomorrow, orders_next)
        if tomorrow <= today:
            restock(day, plan_next)
        pay_invoices(day)
        waste(day)
        commit()
        print(f"{day}: MO {len(plan)}, B2B {len(orders)}")

else:
    # Tarix oldin yuklangan: bugungi B2B buyurtmalar va rejani bazadan tiklaymiz
    today = date.today()
    orders_next = env["sale.order"].search([
        ("commitment_date", ">=", at(today, 0)), ("commitment_date", "<", at(today, 24)),
        ("state", "=", "sale")], order="id")
    plan_next = plan_production(today, orders_next)

# ---------------------------------------------------------------------------
# Bugun: ochiq ishlar (atlas hisoblagichlari jonli ko'rinishi uchun)
# ---------------------------------------------------------------------------
now_local = datetime.now() + TZ
hour_now = max(8, min(now_local.hour, 19))
# Bugungi ishlab chiqarish: ko'pi tayyor, ikkitasi hali pechda
to_deliver = orders_next[:2]
busy = {fg_key for fg_key, p in fg.items() if p in to_deliver.order_line.product_id}
free = [k for k in plan_next if k not in busy]
running_keys = free[-2:]
produce(today, {k: q for k, q in plan_next.items() if k not in running_keys})
running = produce(today, {k: plan_next[k] for k in running_keys}, finish=False)
with freeze_time(at(today, 5)):
    for mo in running:
        wo = mo.workorder_ids.sorted("sequence")[:1]
        if wo:
            wo.button_start()
# Bugungi B2B: ikkitasi yetkazildi, qolganlari yo'lda (jo'natish kutilmoqda)
deliver_and_invoice(today, to_deliver, leave_last_draft=True)
# Bugungi do'kon savdosi: kassa ochiq
pos_day(today, close=False, until_hour=hour_now)
# Ertangi kun uchun buyurtmalar va reja
tomorrow = today + timedelta(days=1)
orders_tmr = b2b_orders_for(tomorrow)
plan_tmr = plan_production(tomorrow, orders_tmr)
for i, (k, qty) in enumerate(plan_tmr.items()):
    with freeze_time(at(today, 15, i)):
        mo = env["mrp.production"].create({
            "product_id": fg[k].id, "product_qty": qty, "bom_id": bom[k].id, "date_start": at(tomorrow, 2),
            "origin": f"Kunlik reja {tomorrow:%d.%m}",
        })
        if i % 3:
            mo.action_confirm()
# Takliflar (qoralama) – yangi mijozlar uchun
with freeze_time(at(today, 11)):
    for partner, lines in [(cust["toyxona"], [(fg["patir"], 300), (fg["medovik"], 5)]),
                           (cust["gumbaz"], [(fg["rye"], 20), (fg["croissant"], 30)])]:
        env["sale.order"].create({"partner_id": partner.id, "user_id": sales_user.id,
                                  "order_line": [(0, 0, {"product_id": p.id, "product_uom_qty": q}) for p, q in lines]})
# Xarid: ertangi reja uchun – biri tasdiqlangan (qabul kutilmoqda), biri RFQ
need_tmr = components_needed(plan_tmr)
purchase(today, {p: math.ceil(q) for p, q in need_tmr.items() if p.seller_ids[:1].partner_id == r("sup_dairy")},
         receive=False)
purchase(today, {raw["flour"]: 500, raw["sugar"]: 50}, receive=False, confirm=False)
commit()

# ---------------------------------------------------------------------------
# CRM lidlar va g'oyalar banki
# ---------------------------------------------------------------------------
stages = env["crm.stage"].search([], order="sequence")
LEADS = [
    ("Coffee Lab: kruassan yetkazib berish", "Coffee Lab", 0, "lead"),
    ("Yangi ochilgan 'Bahor' kafesi", "Bahor kafe", 0, "lead"),
    ("Maktab oshxonasi: kunlik non", "12-maktab oshxonasi", 1, "opportunity"),
    ("Mehmonxona nonushtasi", "Grand Plaza mehmonxonasi", 2, "opportunity"),
    ("Korporativ tort buyurtmalari", "IT Park rezidentlari", 1, "opportunity"),
    ("Supermarket tarmog'i: qora non", "Yangi Bozor supermarket", 3, "opportunity"),
]
for name, company_name, stage_idx, ltype in LEADS:
    env["crm.lead"].create({
        "name": name, "partner_name": company_name, "type": ltype, "user_id": sales_user.id,
        "stage_id": stages[min(stage_idx, len(stages) - 1)].id if ltype == "opportunity" else False,
        "expected_revenue": random.choice([3, 5, 8, 12, 20]) * 1_000_000,
    })
IDEAS = [
    ("Un qoplarini FEFO bo'yicha javonlarga joylash", "P2P", "quality", "done", "1"),
    ("Kechki 19:00 dan keyin -30% \"oqshom savati\"", "WASTE", "money", "approved", "2"),
    ("Kafelar uchun Telegram orqali buyurtma bot", "O2C", "customer", "review", "2"),
    ("Tandir uchun ikkinchi smena boshlanishini 02:30 ga surish", "PLAN2PROD", "time", "new", "0"),
    ("Tort uchun oldindan to'lov (Click/Payme)", "POS", "money", "new", "1"),
    ("Har chorakda novvoylar o'rtasida \"eng yaxshi non\" tanlovi", "H2R", "quality", "rejected", "0"),
]
procs = {p.code: p for p in env["bakery.process"].search([])}
for name, code, impact, state, prio in IDEAS:
    env["bakery.idea"].create({"name": name, "process_id": procs[code].id, "impact": impact, "state": state,
                               "priority": prio, "expected_saving": random.choice([0, 500_000, 1_200_000, 3_000_000])})

env["ir.config_parameter"].set_param("old_bakery.history_done", str(today))
commit()
print("TAYYOR: tarix yuklandi")
if DRY_RUN:
    env.cr.rollback()
    print("DRY RUN: hammasi bekor qilindi")
