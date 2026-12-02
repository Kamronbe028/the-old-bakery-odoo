from odoo import api, fields, models

IDEA_STATES = [
    ("new", "Yangi"),
    ("review", "Ko'rib chiqilmoqda"),
    ("approved", "Tasdiqlandi"),
    ("done", "Joriy qilindi"),
    ("rejected", "Rad etildi"),
]


class BakeryIdea(models.Model):
    _name = "bakery.idea"
    _description = "Yaxshilash g'oyasi"
    _inherit = ["mail.thread"]
    _order = "priority desc, create_date desc"

    name = fields.Char("G'oya", required=True, tracking=True)
    description = fields.Html("Batafsil")
    author_id = fields.Many2one("res.users", "Muallif", default=lambda self: self.env.user, tracking=True)
    process_id = fields.Many2one("bakery.process", "Qaysi jarayonga tegishli")
    state = fields.Selection(IDEA_STATES, "Holat", default="new", required=True, tracking=True,
                             group_expand="_expand_states")
    priority = fields.Selection([("0", "Oddiy"), ("1", "Muhim"), ("2", "Juda muhim")], default="0")
    impact = fields.Selection([("time", "Vaqt tejaydi"), ("money", "Pul tejaydi"),
                               ("quality", "Sifatni oshiradi"), ("customer", "Mijoz uchun")],
                              "Foydasi")
    expected_saving = fields.Monetary("Kutilgan tejash (oyiga)")
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id)
    color = fields.Integer()

    def _expand_states(self, states, domain):
        return [key for key, _label in IDEA_STATES]

    @api.model
    def _atlas_stats(self):
        groups = self._read_group([], ["state"], ["__count"])
        counts = {state: count for state, count in groups}
        return [{"key": k, "name": n, "count": counts.get(k, 0)} for k, n in IDEA_STATES]
