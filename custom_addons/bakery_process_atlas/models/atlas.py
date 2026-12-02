import logging

from odoo import api, fields, models
from odoo.tools.safe_eval import safe_eval

from .. import content

_logger = logging.getLogger(__name__)

CHAIN_STAGES = [
    ("journey", "G'oyadan ochilishgacha"),
    ("inbound", "Kiruvchi logistika"),
    ("operations", "Ishlab chiqarish"),
    ("outbound", "Chiquvchi logistika"),
    ("marketing", "Marketing va savdo"),
    ("service", "Xizmat va chiqindi"),
    ("support", "Qo'llab-quvvatlovchi"),
]

CANVAS_KEYS = [
    ("mission", "Missiya"),
    ("vision", "Vizyon"),
    ("key_partners", "Asosiy hamkorlar"),
    ("key_activities", "Asosiy faoliyat"),
    ("key_resources", "Asosiy resurslar"),
    ("value_propositions", "Qiymat taklifi"),
    ("customer_relationships", "Mijoz bilan munosabat"),
    ("channels", "Kanallar"),
    ("customer_segments", "Mijoz segmentlari"),
    ("cost_structure", "Xarajatlar tuzilmasi"),
    ("revenue_streams", "Daromad manbalari"),
]


class BakeryRole(models.Model):
    _name = "bakery.role"
    _description = "Jarayon roli"
    _order = "sequence, id"

    name = fields.Char("Rol", required=True, translate=True)
    code = fields.Char("Kod", required=True)
    sequence = fields.Integer(default=10)
    icon = fields.Char("Belgi", help="Emoji, masalan 🥖")
    color = fields.Char("Rang", default="#64748b")
    description = fields.Text("Mas'uliyati", translate=True)
    step_ids = fields.One2many("bakery.process.step", "role_id", "Qadamlar")
    step_count = fields.Integer(compute="_compute_step_count")

    _code_unique = models.Constraint("UNIQUE(code)", "Rol kodi takrorlanmasligi kerak.")

    @api.depends("step_ids")
    def _compute_step_count(self):
        for role in self:
            role.step_count = len(role.step_ids)


class BakeryCanvasBlock(models.Model):
    _name = "bakery.canvas.block"
    _description = "Biznes model bloki"
    _order = "sequence, id"

    key = fields.Selection(CANVAS_KEYS, required=True)
    name = fields.Char("Sarlavha", required=True, translate=True)
    sequence = fields.Integer(default=10)
    content = fields.Text("Matn", translate=True, help="Har bir qator alohida punkt bo'lib ko'rinadi.")


class BakeryProcess(models.Model):
    _name = "bakery.process"
    _description = "Biznes jarayon"
    _order = "sequence, id"

    name = fields.Char("Jarayon", required=True, translate=True)
    code = fields.Char("Kod", required=True)
    subtitle = fields.Char("Xalqaro nomi", help="Masalan: Procure-to-Pay")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    chain_stage = fields.Selection(CHAIN_STAGES, "Qiymat zanjiridagi o'rni", required=True, default="operations")
    icon = fields.Char("Belgi")
    color = fields.Char("Rang", default="#c2410c")
    summary = fields.Text("Qisqacha", translate=True)
    objective = fields.Text("Maqsad", translate=True)
    trigger = fields.Text("Nima boshlab beradi", translate=True)
    outcome = fields.Text("Natija", translate=True)
    kpis = fields.Text("KPI (har qatorda bittadan)", translate=True)
    step_ids = fields.One2many("bakery.process.step", "process_id", "Qadamlar", copy=True)
    step_count = fields.Integer(compute="_compute_step_count")

    _code_unique = models.Constraint("UNIQUE(code)", "Jarayon kodi takrorlanmasligi kerak.")

    @api.depends("step_ids")
    def _compute_step_count(self):
        for process in self:
            process.step_count = len(process.step_ids)

    def action_open_atlas(self):
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "bakery_process_atlas.atlas",
            "name": "Jarayonlar atlasi",
            "context": {"atlas_process_id": self.id},
        }

    # ------------------------------------------------------------------
    # Atlas sahifasi uchun ma'lumot
    # ------------------------------------------------------------------
    @api.model
    def get_atlas_data(self):
        company = self.env.company
        roles = self.env["bakery.role"].search([])
        processes = self.search([])
        return {
            "company": {"name": company.name, "currency": company.currency_id.name},
            "canvas": [
                {"key": b.key, "name": b.name, "lines": [l.strip() for l in (b.content or "").splitlines() if l.strip()]}
                for b in self.env["bakery.canvas.block"].search([])
            ],
            "chain_stages": [{"key": k, "name": n} for k, n in CHAIN_STAGES],
            "roles": [
                {"id": r.id, "code": r.code, "name": r.name, "icon": r.icon or "", "color": r.color or "#64748b",
                 "description": r.description or ""}
                for r in roles
            ],
            "processes": [p._atlas_dict() for p in processes],
            "glossary": [
                {"term": g.name, "short": g.short or "", "definition": g.definition or ""}
                for g in self.env["bakery.glossary"].search([])
            ],
            "ideas": self.env["bakery.idea"]._atlas_stats(),
        }

    def _atlas_dict(self):
        self.ensure_one()
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "subtitle": self.subtitle or "",
            "chain_stage": self.chain_stage,
            "icon": self.icon or "",
            "color": self.color or "#c2410c",
            "summary": self.summary or "",
            "objective": self.objective or "",
            "trigger": self.trigger or "",
            "outcome": self.outcome or "",
            "kpis": [l.strip() for l in (self.kpis or "").splitlines() if l.strip()],
            "steps": [s._atlas_dict() for s in self.step_ids.sorted(lambda s: (s.col, s.sequence, s.id))],
        }

    # ------------------------------------------------------------------
    # Boshlang'ich kontent
    # ------------------------------------------------------------------
    @api.model
    def _load_default_content(self):
        Role = self.env["bakery.role"]
        roles = {}
        for seq, (code, name, icon, color, desc) in enumerate(content.ROLES):
            role = Role.search([("code", "=", code)], limit=1) or Role.create(
                {"code": code, "name": name, "icon": icon, "color": color, "description": desc,
                 "sequence": seq * 10})
            roles[code] = role

        Block = self.env["bakery.canvas.block"]
        if not Block.search_count([]):
            Block.create([{"key": key, "name": name, "content": text, "sequence": seq * 10}
                          for seq, (key, name, text) in enumerate(content.CANVAS)])

        Glossary = self.env["bakery.glossary"]
        if not Glossary.search_count([]):
            Glossary.create([{"name": term, "short": short, "definition": definition}
                             for term, short, definition in content.GLOSSARY])

        for seq, data in enumerate(content.PROCESSES):
            if self.with_context(active_test=False).search_count([("code", "=", data["code"])]):
                continue
            vals = {k: v for k, v in data.items() if k != "steps"}
            vals["sequence"] = seq * 10
            process = self.create(vals)
            steps = {}
            for sseq, s in enumerate(data["steps"]):
                steps[s["key"]] = self.env["bakery.process.step"].create({
                    "process_id": process.id,
                    "key": s["key"],
                    "name": s["name"],
                    "sequence": sseq * 10,
                    "role_id": roles[s["role"]].id,
                    "step_type": s.get("type", "task"),
                    "col": s.get("col", sseq),
                    "edge_label": s.get("label"),
                    "description": s.get("desc"),
                    "res_model": s.get("model"),
                    "domain": s.get("domain"),
                    "kpi_label": s.get("kpi"),
                    "action_xmlid": s.get("action"),
                })
            for s in data["steps"]:
                if s.get("next"):
                    steps[s["key"]].next_step_ids = [(6, 0, [steps[n].id for n in s["next"]])]
        _logger.info("The Old Bakery jarayonlar atlasi kontenti yuklandi")


class BakeryProcessStep(models.Model):
    _name = "bakery.process.step"
    _description = "Jarayon qadami"
    _order = "process_id, col, sequence, id"

    process_id = fields.Many2one("bakery.process", "Jarayon", required=True, ondelete="cascade", index=True)
    key = fields.Char("Ichki kalit")
    name = fields.Char("Qadam", required=True, translate=True)
    sequence = fields.Integer(default=10)
    col = fields.Integer("Ustun", default=0, help="Diagrammada chapdan o'ngga joylashuvi")
    role_id = fields.Many2one("bakery.role", "Kim bajaradi", required=True, ondelete="restrict")
    step_type = fields.Selection([
        ("start", "Boshlanish"),
        ("task", "Vazifa"),
        ("decision", "Qaror"),
        ("subprocess", "Ichki jarayon"),
        ("end", "Tugash"),
    ], "Turi", required=True, default="task")
    description = fields.Text("Tavsif", translate=True)
    next_step_ids = fields.Many2many(
        "bakery.process.step", "bakery_step_next_rel", "from_id", "to_id", "Keyingi qadamlar",
        domain="[('process_id', '=', process_id), ('id', '!=', id)]")
    edge_label = fields.Char("Strelka yozuvi", help="Shu qadamga kiruvchi strelkadagi yozuv, masalan \"Ha\"")
    res_model = fields.Char("Odoo modeli", help="Jonli hisoblagich uchun, masalan mrp.production")
    domain = fields.Char("Filtr (domain)", default="[]")
    kpi_label = fields.Char("Hisoblagich nomi", help="Masalan: \"rejada\"")
    action_xmlid = fields.Char("Odoo amali (xml id)", help="Masalan: point_of_sale.action_pos_config_kanban")

    def _live_count(self):
        """Modelga ulangan qadam uchun yozuvlar soni; ulab bo'lmasa None."""
        self.ensure_one()
        if not self.res_model or self.res_model not in self.env:
            return None
        Model = self.env[self.res_model]
        if not Model.has_access("read"):
            return None
        try:
            return Model.search_count(safe_eval(self.domain or "[]"))
        except Exception:  # noqa: BLE001 - noto'g'ri domain atlasni buzmasin
            _logger.warning("Qadam %s uchun domain noto'g'ri: %s", self.id, self.domain)
            return None

    def _atlas_dict(self):
        self.ensure_one()
        model_ok = bool(self.res_model and self.res_model in self.env)
        action_ok = bool(self.action_xmlid and self.env.ref(self.action_xmlid, raise_if_not_found=False))
        return {
            "id": self.id,
            "name": self.name,
            "type": self.step_type,
            "col": self.col,
            "role_id": self.role_id.id,
            "description": self.description or "",
            "next": self.next_step_ids.ids,
            "edge_label": self.edge_label or "",
            "count": self._live_count(),
            "kpi_label": self.kpi_label or "",
            "res_model": self.res_model if model_ok else False,
            "domain": self.domain or "[]",
            "action_xmlid": self.action_xmlid if action_ok else False,
        }

    @api.model
    def get_open_action(self, step_id):
        """Qadamni bosganda ochiladigan Odoo amali."""
        step = self.browse(step_id).exists()
        if not step:
            return False
        if step.action_xmlid and self.env.ref(step.action_xmlid, raise_if_not_found=False):
            return step.action_xmlid
        if step.res_model and step.res_model in self.env:
            return {
                "type": "ir.actions.act_window",
                "name": f"{step.name}",
                "res_model": step.res_model,
                "domain": safe_eval(step.domain or "[]"),
                "views": [[False, "list"], [False, "form"]],
                "target": "current",
            }
        return False


class BakeryGlossary(models.Model):
    _name = "bakery.glossary"
    _description = "Atamalar lug'ati"
    _order = "name"

    name = fields.Char("Atama", required=True)
    short = fields.Char("Qisqa ma'nosi", translate=True)
    definition = fields.Text("Izoh", translate=True)
