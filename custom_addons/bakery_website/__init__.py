import base64

from odoo.tools.misc import file_open

TELEGRAM_BOT = "TheOldBakeryBot"
PALETTE = {
    "o-color-1": "#8b4513",  # asosiy (tugmalar, havolalar)
    "o-color-2": "#c4702c",  # ikkinchi darajali (karamel)
    "o-color-3": "#fdf6ec",  # och fon (xamir rangi)
    "o-color-4": "#ffffff",
    "o-color-5": "#2b1608",  # to'q matn / to'q bo'limlar
}

HOMEPAGE_ARCH = """<t name="Home" t-name="website.homepage">
    <t t-call="website.layout">
        <t t-set="pageName" t-value="'homepage'"/>
        <div id="wrap" class="oe_structure oe_empty">
            <t t-call="bakery_website.homepage_content"/>
        </div>
    </t>
</t>"""


def _img(path):
    with file_open(f"bakery_website/static/src/img/{path}", "rb") as f:
        return base64.b64encode(f.read())


def _safe(name):
    return "".join(ch if ch.isalnum() else "_" for ch in name).strip("_").lower()


def set_product_images(env):
    """Rasmi yo'q mahsulotlarga static/src/img/products dagi mos rasmni qo'yadi (nom bo'yicha)."""
    for tmpl in env["product.template"].search([("sale_ok", "=", True), ("image_1920", "=", False)]):
        try:
            tmpl.image_1920 = _img(f"products/{_safe(tmpl.name)}.jpg")
        except FileNotFoundError:
            continue


def post_init_hook(env):
    set_product_images(env)
    logo = _img("logo.png")
    emblem = _img("emblem.png")
    company = env.ref("base.main_company")
    company.logo = emblem
    for website in env["website"].search([]):
        website.write({
            "name": "The Old Bakery",
            "logo": logo,
            "favicon": _img("favicon.png"),
            "social_instagram": "https://instagram.com/theoldbakery.uz",
            "social_facebook": False,
            "social_twitter": False,
            "social_linkedin": False,
            "social_youtube": False,
            "social_github": False,
        })
        # Bosh sahifa: saytga xos nusxa bo'lsa, o'shani yangilaymiz
        views = env["ir.ui.view"].with_context(active_test=False).search(
            [("key", "=", "website.homepage"), ("website_id", "in", [website.id, False])])
        for view in views:
            view.write({"arch_db": HOMEPAGE_ARCH})
        menu_names = {"/": "Bosh sahifa", "/shop": "Do'kon", "/contactus": "Bog'lanish"}
        for menu in env["website.menu"].search([("website_id", "=", website.id), ("url", "in", list(menu_names))]):
            menu.name = menu_names[menu.url]
        env["website.assets"].with_context(website_id=website.id).make_scss_customization(
            "/website/static/src/scss/options/colors/user_color_palette.scss", PALETTE)
