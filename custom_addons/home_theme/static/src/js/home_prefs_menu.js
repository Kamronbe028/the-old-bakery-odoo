/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { session } from "@web/session";

/**
 * Per-user Home options in the user menu, next to the Theme switch.
 *
 * The home screen is Enterprise-clean by default (just the app grid). Each
 * user can turn on the greeting block and the home search bar from here —
 * no add-on needed.
 */
export class HomePrefsSelector extends Component {
    static template = "home_theme.HomePrefsSelector";
    static props = {};

    setup() {
        this.state = useState({
            ht_home_hero: user.settings.ht_home_hero === true,
            ht_home_tools: user.settings.ht_home_tools === true,
        });
    }

    get options() {
        return [
            { field: "ht_home_hero", label: _t("Greeting"), icon: "fa-user-o" },
            { field: "ht_home_tools", label: _t("Search"), icon: "fa-search" },
        ];
    }

    async toggle(ev, field) {
        ev.stopPropagation();
        ev.preventDefault();
        const value = !this.state[field];
        this.state[field] = value;
        await user.setUserSettings(field, value);
        // Only the home screen shows these blocks: refresh it when it is the
        // current screen, anywhere else the next visit picks the change up.
        if (document.querySelector(".o_home_screen_dashboard")) {
            browser.location.reload();
        }
    }
}

// Hidden when the legacy Pro add-on is still installed: its Theme-settings
// dialog already holds these two options (same ``home_theme_pro`` flag as
// the Theme switch).
registry.category("user_menuitems").add("home_theme_home_prefs", () => ({
    type: "component",
    contentComponent: HomePrefsSelector,
    sequence: 28,
    hide: !!session.home_theme_pro,
}));
