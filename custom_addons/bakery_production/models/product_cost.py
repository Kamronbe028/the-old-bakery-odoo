from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    bakery_bom_id = fields.Many2one("mrp.bom", "Retsept", compute="_compute_bakery_cost")
    bakery_batch_qty = fields.Float("Partiya hajmi", compute="_compute_bakery_cost")
    bakery_material_cost = fields.Monetary("Xomashyo (1 dona)", compute="_compute_bakery_cost")
    bakery_labor_cost = fields.Monetary("Ish markazi (1 dona)", compute="_compute_bakery_cost",
                                        help="Uskuna va ish vaqti: soatlik xarajat × operatsiya vaqti / partiya")
    bakery_unit_cost = fields.Monetary("Tannarx (1 dona)", compute="_compute_bakery_cost")
    bakery_price_excl = fields.Monetary("Narx (QQSsiz)", compute="_compute_bakery_cost")
    bakery_margin = fields.Monetary("Marja (1 dona)", compute="_compute_bakery_cost")
    bakery_margin_pct = fields.Float("Marja %", compute="_compute_bakery_cost")

    @api.depends("list_price", "taxes_id", "bom_ids", "bom_ids.bom_line_ids", "bom_ids.operation_ids")
    def _compute_bakery_cost(self):
        for tmpl in self:
            bom = tmpl.bom_ids.filtered(lambda b: b.type == "normal")[:1]
            costs = tmpl._bakery_cost_breakdown(bom) if bom else {}
            price_excl = tmpl._bakery_price_excl()
            unit = costs.get("unit", 0.0)
            tmpl.bakery_bom_id = bom
            tmpl.bakery_batch_qty = bom.product_qty if bom else 0.0
            tmpl.bakery_material_cost = costs.get("material", 0.0)
            tmpl.bakery_labor_cost = costs.get("labor", 0.0)
            tmpl.bakery_unit_cost = unit
            tmpl.bakery_price_excl = price_excl
            tmpl.bakery_margin = price_excl - unit if bom else 0.0
            tmpl.bakery_margin_pct = (price_excl - unit) / price_excl * 100 if bom and price_excl else 0.0

    def _bakery_price_excl(self, price=None):
        self.ensure_one()
        price = self.list_price if price is None else price
        taxes = self.taxes_id.filtered(lambda t: t.company_id == self.env.company)
        if not taxes:
            return price
        return taxes.compute_all(price, self.env.company.currency_id, 1.0, product=self)["total_excluded"]

    def _bakery_cost_breakdown(self, bom, price_overrides=None):
        """Bir dona tannarxi. price_overrides: {product.product id: yangi narx} (simulyator uchun)."""
        self.ensure_one()
        price_overrides = price_overrides or {}
        batch = bom.product_qty or 1.0
        material = 0.0
        for line in bom.bom_line_ids:
            comp = line.product_id
            price = price_overrides.get(comp.id, comp.standard_price)
            qty = line.product_uom_id._compute_quantity(line.product_qty, comp.uom_id)
            material += qty * price
        labor = 0.0
        for op in bom.operation_ids:
            wc = op.workcenter_id
            minutes = op.time_cycle_manual + (wc.time_start or 0.0) + (wc.time_stop or 0.0)
            labor += minutes / 60.0 * (wc.costs_hour or 0.0)
        return {
            "material": material / batch,
            "labor": labor / batch,
            "unit": (material + labor) / batch,
        }
