from . import models
from . import wizard

# Atlas diagrammasidagi qadamlarni shu modul ekranlariga ulash
ATLAS_LINKS = [
    ("PLAN2PROD", "demand", "bakery_production.action_bakery_production_plan"),
    ("R2R", "cost", "bakery_production.action_bakery_cost_analysis"),
]


def post_init_hook(env):
    Step = env["bakery.process.step"]
    for code, key, xmlid in ATLAS_LINKS:
        Step.search([("process_id.code", "=", code), ("key", "=", key)]).write({"action_xmlid": xmlid})


def uninstall_hook(env):
    env["bakery.process.step"].search(
        [("action_xmlid", "in", [x for _c, _k, x in ATLAS_LINKS])]).write({"action_xmlid": False})
