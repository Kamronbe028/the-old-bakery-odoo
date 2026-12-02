from odoo import fields, models


class MrpProduction(models.Model):
    _inherit = "mrp.production"

    bakery_plan_id = fields.Many2one("bakery.production.plan", "Kunlik reja", index=True, copy=False,
                                     ondelete="set null")


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    bakery_plan_id = fields.Many2one("bakery.production.plan", "Kunlik reja", index=True, copy=False,
                                     ondelete="set null")
