import math
from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

FORECAST_WEEKS = 4
PRODUCTION_START_HOUR = 2  # tungi smena 02:00 da boshlanadi


class BakeryProductionPlan(models.Model):
    _name = "bakery.production.plan"
    _description = "Kunlik ishlab chiqarish rejasi"
    _inherit = ["mail.thread"]
    _order = "date desc, id desc"

    name = fields.Char("Reja", compute="_compute_name", store=True)
    date = fields.Date("Ishlab chiqarish kuni", required=True, tracking=True,
                       default=lambda self: fields.Date.context_today(self) + timedelta(days=1))
    state = fields.Selection([
        ("draft", "Qoralama"),
        ("confirmed", "Tasdiqlangan"),
        ("cancel", "Bekor qilingan"),
    ], default="draft", required=True, tracking=True)
    safety_pct = fields.Float("Xavfsizlik zaxirasi %", default=5.0,
                              help="Do'kon prognoziga qo'shiladigan zaxira (kutilmagan talab uchun)")
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    line_ids = fields.One2many("bakery.production.plan.line", "plan_id", "Mahsulotlar", copy=False)
    material_ids = fields.One2many("bakery.production.plan.material", "plan_id", "Xomashyo", copy=False)
    production_ids = fields.One2many("mrp.production", "bakery_plan_id", "Ishlab chiqarish buyurtmalari")
    purchase_ids = fields.One2many("purchase.order", "bakery_plan_id", "Xarid so'rovlari")
    production_count = fields.Integer(compute="_compute_counts")
    purchase_count = fields.Integer(compute="_compute_counts")
    total_units = fields.Float("Jami (dona)", compute="_compute_totals", store=True)
    total_cost = fields.Monetary("Tannarx jami", compute="_compute_totals", store=True)
    expected_revenue = fields.Monetary("Kutilgan tushum (QQSsiz)", compute="_compute_totals", store=True)
    shortage_count = fields.Integer("Yetishmaydigan xomashyo", compute="_compute_shortage_count")
    note = fields.Html("Izoh")

    @api.depends("date")
    def _compute_name(self):
        for plan in self:
            plan.name = _("Reja %s", plan.date.strftime("%d.%m.%Y")) if plan.date else _("Yangi reja")

    @api.depends("production_ids", "purchase_ids")
    def _compute_counts(self):
        for plan in self:
            plan.production_count = len(plan.production_ids)
            plan.purchase_count = len(plan.purchase_ids)

    @api.depends("line_ids.qty_to_produce", "line_ids.cost_total", "line_ids.revenue_total")
    def _compute_totals(self):
        for plan in self:
            plan.total_units = sum(plan.line_ids.mapped("qty_to_produce"))
            plan.total_cost = sum(plan.line_ids.mapped("cost_total"))
            plan.expected_revenue = sum(plan.line_ids.mapped("revenue_total"))

    @api.depends("material_ids.shortage_qty")
    def _compute_shortage_count(self):
        for plan in self:
            plan.shortage_count = len(plan.material_ids.filtered(lambda m: m.shortage_qty > 0))

    @api.constrains("date", "state")
    def _check_one_active_plan(self):
        for plan in self.filtered(lambda p: p.state != "cancel"):
            if self.search_count([("date", "=", plan.date), ("state", "!=", "cancel"), ("id", "!=", plan.id),
                                  ("company_id", "=", plan.company_id.id)]):
                raise ValidationError(_("%s kuni uchun faol reja allaqachon bor.", plan.date))

    # ------------------------------------------------------------------
    # Vaqt yordamchilari
    # ------------------------------------------------------------------
    def _tz(self):
        return pytz.timezone(self.env.user.tz or "Asia/Tashkent")

    def _utc(self, day, hour=0):
        """Mahalliy kun va soatni UTC naive datetime'ga aylantiradi."""
        local = self._tz().localize(datetime.combine(day, time(0)) + timedelta(hours=hour))
        return local.astimezone(pytz.utc).replace(tzinfo=None)

    def _day_range(self, day):
        return self._utc(day), self._utc(day + timedelta(days=1))

    # ------------------------------------------------------------------
    # Talab manbalari
    # ------------------------------------------------------------------
    def _b2b_demand(self):
        start, end = self._day_range(self.date)
        lines = self.env["sale.order.line"].search([
            ("order_id.state", "=", "sale"),
            ("order_id.commitment_date", ">=", start), ("order_id.commitment_date", "<", end),
            ("product_id.type", "=", "consu"),
        ])
        demand = defaultdict(float)
        for line in lines:
            demand[line.product_id.id] += max(0.0, line.product_uom_qty - line.qty_delivered)
        return demand

    def _retail_forecast(self):
        """O'tgan 4 haftaning aynan shu hafta kunidagi o'rtacha do'kon savdosi."""
        totals = defaultdict(float)
        weeks_with_data = 0
        for w in range(1, FORECAST_WEEKS + 1):
            day = self.date - timedelta(weeks=w)
            start, end = self._day_range(day)
            groups = self.env["pos.order.line"]._read_group(
                [("order_id.date_order", ">=", start), ("order_id.date_order", "<", end),
                 ("order_id.state", "in", ["paid", "done", "invoiced"])],
                ["product_id"], ["qty:sum"])
            if groups:
                weeks_with_data += 1
            for product, qty in groups:
                totals[product.id] += qty
        if not weeks_with_data:
            return {}
        return {pid: qty / weeks_with_data for pid, qty in totals.items()}

    def _usable_stock(self, products, at):
        """Ishlab chiqarish vaqtida muddati o'tmagan, band qilinmagan qoldiq."""
        warehouse = self.env["stock.warehouse"].search([("company_id", "=", self.company_id.id)], limit=1)
        quants = self.env["stock.quant"].search([
            ("product_id", "in", products.ids),
            ("location_id", "child_of", warehouse.lot_stock_id.id),
            ("quantity", ">", 0),
        ])
        stock = defaultdict(float)
        for q in quants:
            if q.lot_id and q.lot_id.removal_date and q.lot_id.removal_date <= at:
                continue
            stock[q.product_id.id] += q.quantity - q.reserved_quantity
        return stock

    def _already_planned(self):
        start, end = self._day_range(self.date)
        mos = self.env["mrp.production"].search([
            ("date_start", ">=", start), ("date_start", "<", end),
            ("state", "not in", ["cancel"]),
            ("bakery_plan_id", "!=", self.id),
        ])
        planned = defaultdict(float)
        for mo in mos:
            planned[mo.product_id.id] += mo.product_qty
        return planned

    # ------------------------------------------------------------------
    # Amallar
    # ------------------------------------------------------------------
    def action_compute(self):
        for plan in self:
            if plan.state != "draft":
                raise UserError(_("Faqat qoralama rejani qayta hisoblash mumkin."))
            boms = self.env["mrp.bom"].search([
                ("type", "=", "normal"), ("product_tmpl_id.sale_ok", "=", True),
                ("company_id", "in", [False, plan.company_id.id]),
            ])
            products = boms.product_tmpl_id.product_variant_id
            b2b = plan._b2b_demand()
            forecast = plan._retail_forecast()
            # tayyor mahsulot ertasi kuni ham sotiladi: kun oxirigacha yaroqli bo'lishi kerak
            stock = plan._usable_stock(products, plan._utc(plan.date, 20))
            planned = plan._already_planned()
            plan.line_ids.unlink()
            vals = []
            for bom in boms:
                product = bom.product_tmpl_id.product_variant_id
                rounding = 10.0 if bom.product_qty >= 30 else 1.0
                need = (b2b.get(product.id, 0.0) + forecast.get(product.id, 0.0) * (1 + plan.safety_pct / 100)
                        - stock.get(product.id, 0.0) - planned.get(product.id, 0.0))
                suggested = max(0.0, math.ceil(need / rounding) * rounding) if need > 0 else 0.0
                vals.append({
                    "plan_id": plan.id, "product_id": product.id, "bom_id": bom.id, "rounding": rounding,
                    "b2b_qty": b2b.get(product.id, 0.0), "forecast_qty": round(forecast.get(product.id, 0.0), 1),
                    "stock_qty": stock.get(product.id, 0.0), "planned_qty": planned.get(product.id, 0.0),
                    "suggested_qty": suggested, "qty_to_produce": suggested,
                })
            self.env["bakery.production.plan.line"].create(vals)
            plan.action_compute_materials()
            plan.message_post(body=_("Reja hisoblandi: %(n)s mahsulot, jami %(u)s dona.",
                                     n=len(plan.line_ids.filtered("qty_to_produce")), u=int(plan.total_units)))
        return True

    def action_compute_materials(self):
        for plan in self:
            need = defaultdict(float)
            for line in plan.line_ids.filtered(lambda l: l.qty_to_produce > 0):
                bom = line.bom_id
                factor = line.qty_to_produce / (bom.product_qty or 1.0)
                for bl in bom.bom_line_ids:
                    need[bl.product_id] += bl.product_uom_id._compute_quantity(bl.product_qty * factor,
                                                                               bl.product_id.uom_id)
            products = self.env["product.product"].concat(*need.keys()) if need else self.env["product.product"]
            stock = plan._usable_stock(products, plan._utc(plan.date, PRODUCTION_START_HOUR))
            plan.material_ids.unlink()
            self.env["bakery.production.plan.material"].create([{
                "plan_id": plan.id, "product_id": p.id, "required_qty": qty,
                "available_qty": stock.get(p.id, 0.0),
            } for p, qty in need.items()])
        return True

    def action_confirm(self):
        for plan in self:
            if not plan.line_ids.filtered("qty_to_produce"):
                raise UserError(_("Rejada ishlab chiqariladigan mahsulot yo'q. Avval \"Hisoblash\" ni bosing."))
            start = plan._utc(plan.date, PRODUCTION_START_HOUR)
            for line in plan.line_ids.filtered(lambda l: l.qty_to_produce > 0 and not l.production_id):
                mo = self.env["mrp.production"].create({
                    "product_id": line.product_id.id, "product_qty": line.qty_to_produce,
                    "product_uom_id": line.product_id.uom_id.id, "bom_id": line.bom_id.id,
                    "date_start": start, "origin": plan.name, "bakery_plan_id": plan.id,
                })
                mo.action_confirm()
                line.production_id = mo
            plan.state = "confirmed"
            plan.message_post(body=_("%s ta ishlab chiqarish buyurtmasi yaratildi.", len(plan.production_ids)))
        return True

    def action_create_rfq(self):
        self.ensure_one()
        shortages = self.material_ids.filtered(lambda m: m.shortage_qty > 0)
        if not shortages:
            raise UserError(_("Hamma xomashyo yetarli, xarid kerak emas."))
        by_vendor = defaultdict(list)
        for m in shortages:
            seller = m.product_id._select_seller(quantity=m.shortage_qty)
            if not seller:
                raise UserError(_("%s uchun yetkazib beruvchi ko'rsatilmagan.", m.product_id.display_name))
            by_vendor[seller.partner_id].append((m, seller))
        orders = self.env["purchase.order"]
        for vendor, items in by_vendor.items():
            orders |= self.env["purchase.order"].create({
                "partner_id": vendor.id, "origin": self.name, "bakery_plan_id": self.id,
                "date_planned": self._utc(self.date - timedelta(days=1), 18),
                "order_line": [(0, 0, {
                    "product_id": m.product_id.id,
                    "product_qty": math.ceil(m.shortage_qty),
                    "price_unit": seller.price,
                }) for m, seller in items],
            })
        self.message_post(body=_("%s ta xarid so'rovi (RFQ) yaratildi.", len(orders)))
        return self.action_view_purchases()

    def action_cancel(self):
        for plan in self:
            plan.production_ids.filtered(lambda mo: mo.state in ("draft", "confirmed")).action_cancel()
            plan.state = "cancel"
        return True

    def action_reset_draft(self):
        self.filtered(lambda p: p.state == "cancel").state = "draft"
        return True

    def action_view_productions(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": _("Ishlab chiqarish buyurtmalari"),
            "res_model": "mrp.production", "domain": [("bakery_plan_id", "=", self.id)],
            "views": [[False, "list"], [False, "form"]],
        }

    def action_view_purchases(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": _("Xarid so'rovlari"),
            "res_model": "purchase.order", "domain": [("bakery_plan_id", "=", self.id)],
            "views": [[False, "list"], [False, "form"]],
        }

    @api.model
    def _cron_plan_tomorrow(self):
        """Har kuni kechqurun: ertangi kun uchun reja tuziladi (agar hali yo'q bo'lsa)."""
        tomorrow = fields.Date.context_today(self.with_context(tz="Asia/Tashkent")) + timedelta(days=1)
        if self.search_count([("date", "=", tomorrow), ("state", "!=", "cancel")]):
            return
        self.create({"date": tomorrow}).action_compute()


class BakeryProductionPlanLine(models.Model):
    _name = "bakery.production.plan.line"
    _description = "Kunlik reja qatori"
    _order = "plan_id, id"

    plan_id = fields.Many2one("bakery.production.plan", required=True, ondelete="cascade", index=True)
    currency_id = fields.Many2one(related="plan_id.currency_id")
    product_id = fields.Many2one("product.product", "Mahsulot", required=True)
    bom_id = fields.Many2one("mrp.bom", "Retsept", required=True)
    b2b_qty = fields.Float("B2B buyurtma", readonly=True)
    forecast_qty = fields.Float("Do'kon prognozi", readonly=True,
                                help="O'tgan 4 haftaning shu kunidagi o'rtacha savdo")
    stock_qty = fields.Float("Yaroqli qoldiq", readonly=True)
    planned_qty = fields.Float("Allaqachon rejada", readonly=True,
                               help="Shu kunga boshqa yo'l bilan yaratilgan ishlab chiqarish buyurtmalari")
    suggested_qty = fields.Float("Taklif", readonly=True)
    rounding = fields.Float("Yaxlitlash", default=1.0)
    qty_to_produce = fields.Float("Ishlab chiqarish", help="Taklifni qo'lda o'zgartirish mumkin")
    unit_cost = fields.Monetary("Tannarx (1 dona)", compute="_compute_amounts", store=True)
    cost_total = fields.Monetary("Tannarx jami", compute="_compute_amounts", store=True)
    revenue_total = fields.Monetary("Tushum (QQSsiz)", compute="_compute_amounts", store=True)
    production_id = fields.Many2one("mrp.production", "MO", readonly=True)

    @api.depends("qty_to_produce", "product_id")
    def _compute_amounts(self):
        for line in self:
            tmpl = line.product_id.product_tmpl_id
            line.unit_cost = tmpl.bakery_unit_cost
            line.cost_total = line.qty_to_produce * tmpl.bakery_unit_cost
            line.revenue_total = line.qty_to_produce * tmpl.bakery_price_excl


class BakeryProductionPlanMaterial(models.Model):
    _name = "bakery.production.plan.material"
    _description = "Kunlik reja xomashyo kerakliligi"
    _order = "shortage_qty desc, product_id"

    plan_id = fields.Many2one("bakery.production.plan", required=True, ondelete="cascade", index=True)
    product_id = fields.Many2one("product.product", "Xomashyo", required=True)
    uom_id = fields.Many2one(related="product_id.uom_id", string="O'lchov")
    required_qty = fields.Float("Kerak", digits="Product Unit")
    available_qty = fields.Float("Yaroqli qoldiq", digits="Product Unit")
    shortage_qty = fields.Float("Yetishmaydi", compute="_compute_shortage", store=True, digits="Product Unit")
    coverage_pct = fields.Float("Ta'minlangan %", compute="_compute_shortage", store=True)
    vendor_id = fields.Many2one("res.partner", "Yetkazib beruvchi", compute="_compute_vendor")

    @api.depends("required_qty", "available_qty")
    def _compute_shortage(self):
        for m in self:
            m.shortage_qty = max(0.0, m.required_qty - m.available_qty)
            m.coverage_pct = min(100.0, m.available_qty / m.required_qty * 100) if m.required_qty else 100.0

    def _compute_vendor(self):
        for m in self:
            m.vendor_id = m.product_id.seller_ids[:1].partner_id
