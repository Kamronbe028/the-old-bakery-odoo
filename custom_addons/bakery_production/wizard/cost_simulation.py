from odoo import _, api, fields, models


class BakeryCostSimulation(models.TransientModel):
    _name = "bakery.cost.simulation"
    _description = "Xomashyo narxi o'zgarishi simulyatori"

    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id)
    input_ids = fields.One2many("bakery.cost.simulation.input", "wizard_id", "Xomashyo narxlari")
    result_ids = fields.One2many("bakery.cost.simulation.result", "wizard_id", "Mahsulotlarga ta'siri")
    keep_margin = fields.Boolean("Marjani saqlab qolish uchun narx taklif qilinsin", default=True)
    computed = fields.Boolean()

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        boms = self.env["mrp.bom"].search([("type", "=", "normal"), ("product_tmpl_id.sale_ok", "=", True)])
        components = boms.bom_line_ids.product_id.sorted(lambda p: -p.standard_price * sum(
            boms.bom_line_ids.filtered(lambda l: l.product_id == p).mapped("product_qty")))
        res["input_ids"] = [(0, 0, {"product_id": p.id, "change_pct": 0.0}) for p in components]
        return res

    def action_compute(self):
        self.ensure_one()
        overrides = {i.product_id.id: i.new_price for i in self.input_ids}
        self.result_ids.unlink()
        boms = self.env["mrp.bom"].search([("type", "=", "normal"), ("product_tmpl_id.sale_ok", "=", True)])
        vals = []
        for bom in boms:
            tmpl = bom.product_tmpl_id
            old = tmpl._bakery_cost_breakdown(bom)["unit"]
            new = tmpl._bakery_cost_breakdown(bom, overrides)["unit"]
            price = tmpl._bakery_price_excl()
            old_margin = (price - old) / price * 100 if price else 0.0
            new_margin = (price - new) / price * 100 if price else 0.0
            # marja % saqlansin: yangi narx (QQSsiz) = yangi tannarx / (1 - eski marja)
            suggested_excl = new / (1 - old_margin / 100) if old_margin < 100 else price
            ratio = tmpl.list_price / price if price else 1.0  # QQS bilan narxga qaytarish
            vals.append({
                "wizard_id": self.id, "product_tmpl_id": tmpl.id,
                "old_cost": old, "new_cost": new, "price_excl": price,
                "old_margin_pct": old_margin, "new_margin_pct": new_margin,
                "suggested_price": round(suggested_excl * ratio / 100) * 100,
            })
        self.env["bakery.cost.simulation.result"].create(vals)
        self.computed = True
        return {
            "type": "ir.actions.act_window", "res_model": self._name, "res_id": self.id,
            "view_mode": "form", "target": "new", "name": _("Narx simulyatori"),
        }

    def action_reset(self):
        self.input_ids.write({"change_pct": 0.0})
        return self.action_compute()


class BakeryCostSimulationInput(models.TransientModel):
    _name = "bakery.cost.simulation.input"
    _description = "Simulyator: xomashyo narxi"

    wizard_id = fields.Many2one("bakery.cost.simulation", required=True, ondelete="cascade")
    currency_id = fields.Many2one(related="wizard_id.currency_id")
    product_id = fields.Many2one("product.product", "Xomashyo", required=True, readonly=True)
    uom_id = fields.Many2one(related="product_id.uom_id", string="O'lchov")
    current_price = fields.Monetary("Hozirgi narx", compute="_compute_new_price")
    change_pct = fields.Float("O'zgarish %")
    new_price = fields.Monetary("Yangi narx", compute="_compute_new_price")

    @api.depends("product_id", "change_pct")
    def _compute_new_price(self):
        for i in self:
            i.current_price = i.product_id.standard_price
            i.new_price = i.product_id.standard_price * (1 + i.change_pct / 100)


class BakeryCostSimulationResult(models.TransientModel):
    _name = "bakery.cost.simulation.result"
    _description = "Simulyator: mahsulotga ta'siri"
    _order = "impact_pct desc"

    wizard_id = fields.Many2one("bakery.cost.simulation", required=True, ondelete="cascade")
    currency_id = fields.Many2one(related="wizard_id.currency_id")
    product_tmpl_id = fields.Many2one("product.template", "Mahsulot", readonly=True)
    old_cost = fields.Monetary("Hozirgi tannarx")
    new_cost = fields.Monetary("Yangi tannarx")
    impact_pct = fields.Float("Tannarx o'zgarishi %", compute="_compute_impact", store=True)
    price_excl = fields.Monetary("Narx (QQSsiz)")
    old_margin_pct = fields.Float("Hozirgi marja %")
    new_margin_pct = fields.Float("Yangi marja %")
    list_price = fields.Float(related="product_tmpl_id.list_price", string="Hozirgi narx")
    suggested_price = fields.Monetary("Taklif narx (QQS bilan)",
                                      help="Marja foizi o'zgarmasligi uchun kerak bo'lgan sotuv narxi")

    def action_apply_price(self):
        for r in self:
            r.product_tmpl_id.list_price = r.suggested_price
        return self.wizard_id.action_compute()

    @api.depends("old_cost", "new_cost")
    def _compute_impact(self):
        for r in self:
            r.impact_pct = (r.new_cost - r.old_cost) / r.old_cost * 100 if r.old_cost else 0.0
