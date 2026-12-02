import base64

from odoo import _, fields, models
from odoo.exceptions import UserError


class StockLot(models.Model):
    _inherit = "stock.lot"

    def _bakery_qr_value(self):
        self.ensure_one()
        exp = self.expiration_date.strftime("%Y-%m-%d") if self.expiration_date else "-"
        return f"THE OLD BAKERY|{self.product_id.display_name}|LOT:{self.name}|EXP:{exp}"

    def _bakery_qr_data_uri(self):
        png = self.env["ir.actions.report"].barcode("QR", self._bakery_qr_value(), width=220, height=220, quiet=False)
        return "data:image/png;base64," + base64.b64encode(png).decode()


class MrpProduction(models.Model):
    _inherit = "mrp.production"

    bakery_plan_id = fields.Many2one("bakery.production.plan", "Kunlik reja", index=True, copy=False,
                                     ondelete="set null")

    def action_print_bakery_labels(self):
        lots = self.lot_producing_ids
        if not lots:
            raise UserError(_("Bu buyurtmada hali partiya (lot) yo'q. Avval ishlab chiqarishni yakunlang."))
        return self.env.ref("bakery_production.action_report_bakery_lot_label").report_action(lots)


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    bakery_plan_id = fields.Many2one("bakery.production.plan", "Kunlik reja", index=True, copy=False,
                                     ondelete="set null")
