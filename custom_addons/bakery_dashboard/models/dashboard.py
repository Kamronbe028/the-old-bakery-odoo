from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models

PERIOD_DAYS = 30


class BakeryDashboard(models.AbstractModel):
    _name = "bakery.dashboard"
    _description = "Rahbar paneli ma'lumotlari"

    # ------------------------------------------------------------------
    # Vaqt yordamchilari (Toshkent vaqti bo'yicha kunlar)
    # ------------------------------------------------------------------
    def _tz(self):
        return pytz.timezone(self.env.user.tz or "Asia/Tashkent")

    def _local_date(self, dt):
        return pytz.utc.localize(dt).astimezone(self._tz()).date()

    def _utc_start(self, day):
        return self._tz().localize(datetime.combine(day, time(0))).astimezone(pytz.utc).replace(tzinfo=None)

    # ------------------------------------------------------------------
    @api.model
    def get_dashboard_data(self):
        company = self.env.company
        today = fields.Date.context_today(self.with_context(tz=self._tz().zone))
        start = today - timedelta(days=PERIOD_DAYS - 1)
        days = [start + timedelta(days=i) for i in range(PERIOD_DAYS)]
        start_utc = self._utc_start(start)

        # --- Do'kon (POS) ---
        pos_orders = self.env["pos.order"].search([
            ("date_order", ">=", start_utc), ("state", "in", ["paid", "done", "invoiced"]),
            ("company_id", "=", company.id),
        ])
        pos_by_day = defaultdict(float)
        pos_count_by_day = defaultdict(int)
        # Bugun hali tugamagan: o'tgan hafta bilan shu soatgacha solishtiramiz
        now_local = pytz.utc.localize(fields.Datetime.now()).astimezone(self._tz())
        week_ago = today - timedelta(days=7)
        week_ago_until_now = 0.0
        for o in pos_orders:
            local = pytz.utc.localize(o.date_order).astimezone(self._tz())
            d = local.date()
            pos_by_day[d] += o.amount_total
            pos_count_by_day[d] += 1
            if d == week_ago and local.time() <= now_local.time():
                week_ago_until_now += o.amount_total

        # --- B2B (mijoz hisob-fakturalari) ---
        invoices = self.env["account.move"].search([
            ("move_type", "=", "out_invoice"), ("state", "=", "posted"),
            ("invoice_date", ">=", start), ("company_id", "=", company.id),
        ])
        b2b_by_day = defaultdict(float)
        for inv in invoices:
            b2b_by_day[inv.invoice_date] += inv.amount_total

        # --- Mahsulotlar bo'yicha tushum va marja (QQSsiz) ---
        revenue = defaultdict(float)
        qty = defaultdict(float)
        for line in pos_orders.lines:
            revenue[line.product_id] += line.price_subtotal
            qty[line.product_id] += line.qty
        for line in invoices.invoice_line_ids.filtered(lambda l: l.product_id and l.display_type == "product"):
            revenue[line.product_id] += line.price_subtotal
            qty[line.product_id] += line.quantity
        cogs = sum(q * p.product_tmpl_id.bakery_unit_cost for p, q in qty.items())
        revenue_total = sum(revenue.values())
        top = sorted(revenue.items(), key=lambda kv: -kv[1])[:6]

        # --- Ishlab chiqarish va chiqindi (dona, tayyor mahsulot) ---
        fg_domain = [("product_id.product_tmpl_id.bom_ids", "!=", False)]
        produced = self.env["mrp.production"].search([
            ("state", "=", "done"), ("date_finished", ">=", start_utc), ("company_id", "=", company.id),
        ])
        produced_qty = sum(produced.mapped("qty_produced"))
        scraps = self.env["stock.scrap"].search([
            ("state", "=", "done"), ("date_done", ">=", start_utc)] + fg_domain)
        waste_by_product = defaultdict(float)
        waste_value = 0.0
        for s in scraps:
            waste_by_product[s.product_id] += s.scrap_qty
            waste_value += s.scrap_qty * s.product_id.product_tmpl_id.bakery_unit_cost
        waste_qty = sum(waste_by_product.values())
        waste_top = sorted(waste_by_product.items(), key=lambda kv: -kv[1])[:6]

        # --- Qarzdorlar ---
        open_inv = self.env["account.move"].search([
            ("move_type", "=", "out_invoice"), ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]), ("company_id", "=", company.id),
        ])
        debt = defaultdict(lambda: {"amount": 0.0, "count": 0, "oldest": None})
        for inv in open_inv:
            row = debt[inv.partner_id]
            row["amount"] += inv.amount_residual
            row["count"] += 1
            if not row["oldest"] or inv.invoice_date < row["oldest"]:
                row["oldest"] = inv.invoice_date
        debtors = sorted(debt.items(), key=lambda kv: -kv[1]["amount"])

        # --- Bugungi ishlab chiqarish ---
        today_utc, tomorrow_utc = self._utc_start(today), self._utc_start(today + timedelta(days=1))
        mo_today = self.env["mrp.production"].search([
            ("date_start", ">=", today_utc), ("date_start", "<", tomorrow_utc), ("state", "!=", "cancel")])

        today_rev = pos_by_day[today] + b2b_by_day[today]
        week_ago_rev = week_ago_until_now + b2b_by_day[week_ago]
        pos_total = sum(pos_by_day.values())
        b2b_total = sum(b2b_by_day.values())
        checks = sum(pos_count_by_day.values())

        return {
            "company": company.name,
            "currency": company.currency_id.symbol or company.currency_id.name,
            "today": today.isoformat(),
            "today_start_utc": fields.Datetime.to_string(today_utc),
            "period_days": PERIOD_DAYS,
            "kpi": {
                "today_revenue": today_rev,
                "today_vs_week": (today_rev - week_ago_rev) / week_ago_rev * 100 if week_ago_rev else None,
                "today_checks": pos_count_by_day[today],
                "period_revenue": pos_total + b2b_total,
                "pos_share": pos_total / (pos_total + b2b_total) * 100 if pos_total + b2b_total else 0,
                "avg_check": pos_total / checks if checks else 0,
                "margin_pct": (revenue_total - cogs) / revenue_total * 100 if revenue_total else 0,
                "gross_profit": revenue_total - cogs,
                "waste_pct": waste_qty / produced_qty * 100 if produced_qty else 0,
                "waste_qty": waste_qty,
                "waste_value": waste_value,
                "receivable": sum(r["amount"] for r in debt.values()),
                "receivable_count": len(open_inv),
                "mo_today_done": len(mo_today.filtered(lambda m: m.state == "done")),
                "mo_today_total": len(mo_today),
                "produced_qty": produced_qty,
            },
            "trend": {
                "labels": [d.strftime("%d.%m") for d in days],
                "weekday": [d.weekday() for d in days],
                "pos": [round(pos_by_day[d]) for d in days],
                "b2b": [round(b2b_by_day[d]) for d in days],
            },
            "top_products": [{"name": p.name, "revenue": round(v), "qty": qty[p]} for p, v in top],
            "waste_products": [{"name": p.name, "qty": q,
                                "pct": q / max(1.0, sum(produced.filtered(lambda m: m.product_id == p)
                                                        .mapped("qty_produced"))) * 100}
                               for p, q in waste_top],
            "debtors": [{
                "partner_id": p.id, "name": p.name, "amount": round(r["amount"]), "count": r["count"],
                "days": (today - r["oldest"]).days if r["oldest"] else 0,
            } for p, r in debtors],
        }
