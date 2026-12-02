{
    "name": "Bakery Production Planning",
    "summary": "The Old Bakery: kunlik ishlab chiqarish rejasi, xomashyo kerakliligi va tannarx kalkulyatori",
    "description": """
Novvoyxona ishlab chiqarishi
============================
* **Kunlik reja**: B2B buyurtmalar + o'tgan 4 haftaning shu kunidagi do'kon savdosi
  + xavfsizlik zaxirasi − yaroqli qoldiq − allaqachon rejalashtirilgan MO = taklif.
  Bir tugma bilan ishlab chiqarish buyurtmalari (MO) yaratiladi.
* **Xomashyo kerakliligi**: reja bo'yicha qancha un, sariyog', sut kerak; yetishmasa RFQ yaratiladi.
* **Tannarx tahlili**: retsept (BoM) xomashyosi + ish markazlari vaqti = bir dona tannarxi, marja.
* **Narx simulyatori**: "un 15% qimmatlasa nima bo'ladi?" — har bir mahsulotga ta'siri va
  marjani saqlab qolish uchun yangi narx.
* Har kuni 20:00 da ertangi kun uchun reja avtomatik tuziladi.
""",
    "version": "19.0.1.0.0",
    "category": "Manufacturing",
    "author": "The Old Bakery",
    "license": "LGPL-3",
    "depends": ["mrp", "sale_stock", "purchase_stock", "point_of_sale", "product_expiry", "bakery_process_atlas"],
    "data": [
        "security/ir.model.access.csv",
        "data/cron.xml",
        "views/production_plan_views.xml",
        "views/cost_views.xml",
        "views/cost_simulation_views.xml",
        "views/menus.xml",
        "views/mrp_production_views.xml",
        "report/lot_label.xml",
    ],
    "post_init_hook": "post_init_hook",
    "uninstall_hook": "uninstall_hook",
    "installable": True,
}
