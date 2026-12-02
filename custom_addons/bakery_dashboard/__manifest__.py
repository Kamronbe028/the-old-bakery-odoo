{
    "name": "Bakery Executive Dashboard",
    "summary": "The Old Bakery: rahbar paneli — savdo, trend, top mahsulotlar, chiqindi, marja, qarzdorlar",
    "version": "19.0.1.0.0",
    "category": "Productivity",
    "author": "The Old Bakery",
    "license": "LGPL-3",
    "depends": ["bakery_production", "point_of_sale", "sale_stock", "account"],
    "data": [
        "views/dashboard_action.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "bakery_dashboard/static/src/dashboard/**/*",
        ],
    },
    "application": True,
    "installable": True,
}
