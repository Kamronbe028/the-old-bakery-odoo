import logging
from datetime import datetime, time, timedelta

import pytz
import requests

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

TOKEN_PARAM = "bakery_telegram.bot_token"
CUTOFF_HOUR = 18  # ertangi kun uchun buyurtma shu soatgacha
DELIVERY_HOUR = 7


def _fmt(amount):
    return f"{amount:,.0f}".replace(",", " ")


class ResPartner(models.Model):
    _inherit = "res.partner"

    telegram_chat_id = fields.Char("Telegram chat ID", copy=False, index=True)
    telegram_username = fields.Char("Telegram username", copy=False)

    def _telegram_send(self, text):
        """Bot API orqali xabar. Token kodda emas, ir.config_parameter da saqlanadi."""
        token = self.env["ir.config_parameter"].sudo().get_param(TOKEN_PARAM)
        for partner in self.filtered("telegram_chat_id"):
            if not token:
                _logger.info("Telegram token sozlanmagan, xabar yuborilmadi: %s", partner.name)
                continue
            try:
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=10, json={
                    "chat_id": partner.telegram_chat_id, "text": text, "parse_mode": "HTML",
                })
            except requests.RequestException as e:  # tarmoq xatosi buyurtmani buzmasin
                _logger.warning("Telegram xabari yuborilmadi (%s): %s", partner.name, e)


class SaleOrder(models.Model):
    _inherit = "sale.order"

    bakery_channel = fields.Selection([("telegram", "Telegram bot")], "Kanal", copy=False, index=True)

    def _telegram_partner(self):
        return self.partner_id.commercial_partner_id

    def action_confirm(self):
        res = super().action_confirm()
        for order in self.filtered(lambda o: o._telegram_partner().telegram_chat_id):
            when = order.commitment_date and fields.Datetime.context_timestamp(order, order.commitment_date)
            order._telegram_partner()._telegram_send(_(
                "✅ <b>%(name)s</b> tasdiqlandi\n"
                "Yetkazish: %(when)s\nSumma: %(amount)s so'm\n\nNovvoylarimiz tungi smenada pishiradi 🔥",
                name=order.name, when=when.strftime("%d.%m %H:%M") if when else "-",
                amount=_fmt(order.amount_total)))
        return res

    # ------------------------------------------------------------------
    # Bot uchun API (bot JSON-RPC orqali chaqiradi)
    # ------------------------------------------------------------------
    @api.model
    def bakery_bot_customers(self):
        """Ro'yxatdan o'tish uchun B2B mijozlar (demo rejim)."""
        partners = self.env["res.partner"].search([
            ("is_company", "=", True), ("customer_rank", ">", 0)], order="name")
        return [{"id": p.id, "name": p.name, "linked": bool(p.telegram_chat_id)} for p in partners]

    @api.model
    def bakery_bot_link(self, chat_id, partner_id, username=False):
        partner = self.env["res.partner"].browse(partner_id).exists()
        if not partner:
            raise UserError(_("Mijoz topilmadi"))
        self.env["res.partner"].search([("telegram_chat_id", "=", str(chat_id))]).telegram_chat_id = False
        partner.write({"telegram_chat_id": str(chat_id), "telegram_username": username or False})
        partner.message_post(body=_("Telegram bot ulandi (@%s)", username or chat_id))
        return {"id": partner.id, "name": partner.name}

    @api.model
    def bakery_bot_me(self, chat_id):
        partner = self.env["res.partner"].search([("telegram_chat_id", "=", str(chat_id))], limit=1)
        return {"id": partner.id, "name": partner.name} if partner else False

    @api.model
    def bakery_bot_catalog(self, chat_id):
        partner = self.env["res.partner"].search([("telegram_chat_id", "=", str(chat_id))], limit=1)
        pricelist = partner.property_product_pricelist
        products = self.env["product.product"].search([
            ("sale_ok", "=", True), ("is_published", "=", True), ("bom_ids", "!=", False)], order="list_price")
        items = []
        for p in products:
            price = pricelist._get_product_price(p, 1.0) if pricelist else p.lst_price
            items.append({"id": p.id, "name": p.name, "price": price, "list_price": p.lst_price})
        return {"pricelist": pricelist.name or "", "items": items}

    @api.model
    def bakery_bot_create_order(self, chat_id, lines, day_offset=1, note=False):
        partner = self.env["res.partner"].search([("telegram_chat_id", "=", str(chat_id))], limit=1)
        if not partner:
            raise UserError(_("Avval ro'yxatdan o'ting: /start"))
        tz = pytz.timezone(self.env.user.tz or "Asia/Tashkent")
        now_local = datetime.now(tz)
        if day_offset < 1 or (day_offset == 1 and now_local.hour >= CUTOFF_HOUR):
            raise UserError(_("Ertangi kun uchun buyurtma %s:00 gacha qabul qilinadi. Indinga buyurtma bering.",
                              CUTOFF_HOUR))
        day = now_local.date() + timedelta(days=day_offset)
        delivery = tz.localize(datetime.combine(day, time(DELIVERY_HOUR))).astimezone(pytz.utc).replace(tzinfo=None)
        order = self.create({
            "partner_id": partner.id,
            "commitment_date": delivery,
            "origin": "Telegram bot",
            "bakery_channel": "telegram",
            "note": note or False,
            "order_line": [(0, 0, {"product_id": int(l["product_id"]), "product_uom_qty": float(l["qty"])})
                           for l in lines if float(l.get("qty", 0)) > 0],
        })
        order.message_post(body=_("Buyurtma Telegram bot orqali keldi."))
        order.action_confirm()
        return {"id": order.id, "name": order.name, "amount": order.amount_total,
                "delivery": day.strftime("%d.%m.%Y")}

    @api.model
    def bakery_bot_orders(self, chat_id, limit=5):
        partner = self.env["res.partner"].search([("telegram_chat_id", "=", str(chat_id))], limit=1)
        if not partner:
            return []
        orders = self.search([("partner_id", "child_of", partner.id), ("state", "in", ["sale", "done"])],
                             order="id desc", limit=limit)
        res = []
        for o in orders:
            if o.delivery_status == "full":
                status = "📦 Yetkazildi"
            elif o.picking_ids.filtered(lambda p: p.state == "assigned"):
                status = "🚐 Jo'natishga tayyor"
            else:
                status = "🔥 Tayyorlanmoqda"
            paid = {"paid": "✅ to'langan", "in_payment": "⏳ to'lov jarayonda",
                    "partial": "🟡 qisman to'langan"}.get(o.invoice_ids[:1].payment_state, "")
            when = o.commitment_date and fields.Datetime.context_timestamp(o, o.commitment_date)
            res.append({"name": o.name, "amount": o.amount_total, "status": status, "paid": paid,
                        "date": when.strftime("%d.%m") if when else "",
                        "lines": [f"{l.product_id.name} × {l.product_uom_qty:g}" for l in o.order_line]})
        return res


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _action_done(self):
        res = super()._action_done()
        for picking in self.filtered(lambda p: p.picking_type_code == "outgoing" and p.sale_id):
            partner = picking.sale_id._telegram_partner()
            if partner.telegram_chat_id:
                items = "\n".join(f"• {m.product_id.name} × {m.quantity:g}" for m in picking.move_ids)
                partner._telegram_send(_("📦 <b>%(name)s</b> yetkazildi\n%(items)s\n\nYoqimli ishtaha! 🥖",
                                         name=picking.sale_id.name, items=items))
        return res
