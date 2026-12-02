from . import models


def post_init_hook(env):
    env["bakery.process"]._load_default_content()
