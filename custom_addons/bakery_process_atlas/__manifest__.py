{
    "name": "Bakery Process Atlas",
    "summary": "The Old Bakery: biznes g'oyadan tortib har bir jarayongacha interaktiv diagrammalar",
    "description": """
Biznes jarayonlar atlasi
========================
* Biznes g'oya: Business Model Canvas, missiya, vizyon
* G'oyadan ochilishgacha bo'lgan yo'l xaritasi
* Qiymat zanjiri (Porter value chain)
* Swimlane jarayon diagrammalari (P2P, Plan-to-Produce, O2C, POS, ...)
* Har bir qadam jonli Odoo ma'lumotiga ulangan
* Rollar matritsasi, lug'at va g'oyalar banki
""",
    "version": "19.0.1.0.0",
    "category": "Productivity",
    "author": "The Old Bakery",
    "license": "LGPL-3",
    "depends": ["base", "web", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/atlas_action.xml",
        "views/process_views.xml",
        "views/idea_views.xml",
        "views/menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "bakery_process_atlas/static/src/atlas/**/*",
        ],
    },
    "post_init_hook": "post_init_hook",
    "application": True,
    "installable": True,
}
