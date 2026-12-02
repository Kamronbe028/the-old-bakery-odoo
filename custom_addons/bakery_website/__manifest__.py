{
    "name": "Bakery Website Branding",
    "summary": "The Old Bakery: brendlangan sayt — logotip, ranglar, bosh sahifa, sarlavha va futer",
    "version": "19.0.1.0.0",
    "category": "Website",
    "author": "The Old Bakery",
    "license": "LGPL-3",
    "depends": ["website_sale"],
    "data": [
        "views/layout_templates.xml",
        "views/homepage_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "bakery_website/static/src/scss/bakery_website.scss",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
}
