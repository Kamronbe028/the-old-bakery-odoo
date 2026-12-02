"""Kompaniyani "The Old Bakery" sifatida sozlaydi: nom, mamlakat, valyuta, manzil."""
from odoo_rpc import Odoo

odoo = Odoo()
uz = odoo.ref("base.uz")
uzs = odoo.ref("base.UZS")
odoo("res.currency", "write", [uzs], {"active": True})
odoo("res.company", "write", [1], {
    "name": "The Old Bakery",
    "country_id": uz,
    "currency_id": uzs,
    "city": "Toshkent",
    "street": "Eski Shahar ko'chasi, 12",
    "phone": "+998 71 000 00 00",
    "email": "info@theoldbakery.uz",
    "website": "https://theoldbakery.uz",
})
odoo("res.partner", "write", [odoo.ref("base.partner_admin")], {"name": "Bosh menejer"})
print(odoo("res.company", "read", [1], fields=["name", "country_id", "currency_id"]))
