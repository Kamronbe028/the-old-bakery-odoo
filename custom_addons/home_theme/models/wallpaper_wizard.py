"""Home Screen Theme - Wallpaper picker wizard.

A tiny transient wizard so picking a bundled wallpaper never fights the
Settings form: choose the mode (light / dark), click an image, done.
"""
from odoo import fields, models


class HomeWallpaperWizard(models.TransientModel):
    _name = 'home_theme.wallpaper.wizard'
    _description = 'Home Wallpaper Picker'

    target = fields.Selection(
        selection=[('light', 'Light mode'), ('dark', 'Dark mode')],
        string='Apply To',
        default='light',
        required=True,
    )

    def action_pick(self):
        """Apply the clicked wallpaper (context ``wallpaper``) to the mode
        currently selected on the wizard, then reload."""
        self.ensure_one()
        return self.env['res.config.settings'].with_context(
            wallpaper=self.env.context.get('wallpaper'),
            wallpaper_target=self.target,
        ).action_apply_wallpaper()
