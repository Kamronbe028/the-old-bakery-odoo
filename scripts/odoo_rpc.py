"""Kichik JSON-RPC yordamchisi: The Old Bakery bazasi bilan ishlash uchun.

Sozlamalar muhit o'zgaruvchilaridan olinadi:
    ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD (parol majburiy, kodda saqlanmaydi)
"""
import json
import os
import urllib.request

URL = os.environ.get("ODOO_URL", "http://localhost:8069")
DB = os.environ.get("ODOO_DB", "the_old_bakery")
USER = os.environ.get("ODOO_USER", "admin")
PASSWORD = os.environ.get("ODOO_PASSWORD", "")


def _call(service, method, *args):
    payload = {"jsonrpc": "2.0", "method": "call",
               "params": {"service": service, "method": method, "args": args}}
    req = urllib.request.Request(URL + "/jsonrpc", json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        data = json.load(resp)
    if data.get("error"):
        err = data["error"]
        raise RuntimeError(err.get("data", {}).get("message") or err.get("message"))
    return data["result"]


class Odoo:
    def __init__(self):
        if not PASSWORD:
            raise RuntimeError("ODOO_PASSWORD muhit o'zgaruvchisini o'rnating")
        self.uid = _call("common", "login", DB, USER, PASSWORD)
        if not self.uid:
            raise RuntimeError("Login muvaffaqiyatsiz")

    def __call__(self, model, method, *args, **kwargs):
        return _call("object", "execute_kw", DB, self.uid, PASSWORD, model, method, list(args), kwargs)

    def ref(self, xmlid):
        module, name = xmlid.split(".")
        rec = self("ir.model.data", "search_read",
                   [("module", "=", module), ("name", "=", name)], fields=["res_id"])
        return rec[0]["res_id"] if rec else False
