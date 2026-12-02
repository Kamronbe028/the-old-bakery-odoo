import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

// Ranglar: dataviz mos-yozuv palitrasidan tekshirilgan 1–2 slot + brend jigarrang (bitta seriya uchun)
const COLORS = {
    b2b: "#2a78d6",
    pos: "#eb6834",
    brand: "#8b4513",
    brandSoft: "#b08968",
    grid: "#ece4da",
    text: "#52514e",
    surface: "#ffffff",
};

function short(n) {
    const abs = Math.abs(n);
    if (abs >= 1e9) return (n / 1e9).toFixed(1) + " mlrd";
    if (abs >= 1e6) return (n / 1e6).toFixed(1) + " mln";
    if (abs >= 1e3) return Math.round(n / 1e3) + " ming";
    return String(Math.round(n));
}

function full(n) {
    return Math.round(n).toLocaleString("ru-RU").replace(/,/g, " ");
}

export class BakeryDashboard extends Component {
    static template = "bakery_dashboard.Dashboard";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ data: null, loading: false });
        this.trendRef = useRef("trend");
        this.topRef = useRef("top");
        this.wasteRef = useRef("waste");
        this.charts = [];
        this.short = short;
        this.full = full;
        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            await this.load(false);
        });
        onMounted(() => this.renderCharts());
        onWillUnmount(() => this.destroyCharts());
    }

    async load(rerender = true) {
        this.state.loading = true;
        this.state.data = await this.orm.call("bakery.dashboard", "get_dashboard_data", []);
        this.state.loading = false;
        if (rerender) {
            // DOM yangilangach grafiklarni qayta chizamiz
            requestAnimationFrame(() => this.renderCharts());
        }
    }

    get k() {
        return this.state.data.kpi;
    }

    get cur() {
        return this.state.data.currency;
    }

    get maxDebt() {
        return Math.max(1, ...this.state.data.debtors.map((d) => d.amount));
    }

    destroyCharts() {
        this.charts.forEach((c) => c.destroy());
        this.charts = [];
    }

    renderCharts() {
        const Chart = window.Chart;
        const d = this.state.data;
        if (!Chart || !d || !this.trendRef.el) {
            return;
        }
        this.destroyCharts();
        const cur = this.cur;
        const baseFont = { family: "inherit", size: 12 };
        const tooltip = {
            backgroundColor: "#2b1608",
            titleColor: "#fff7ed",
            bodyColor: "#fff7ed",
            padding: 10,
            cornerRadius: 6,
            boxPadding: 4,
        };

        // 1) 30 kunlik tushum: B2B + Do'kon (bitta o'q, ustma-ust ustunlar)
        this.charts.push(new Chart(this.trendRef.el, {
            type: "bar",
            data: {
                labels: d.trend.labels,
                datasets: [
                    {
                        label: "B2B (faktura)", data: d.trend.b2b, backgroundColor: COLORS.b2b,
                        borderColor: COLORS.surface, borderWidth: { top: 2 }, borderSkipped: "bottom",
                        borderRadius: 0, barPercentage: 0.8, categoryPercentage: 0.9,
                    },
                    {
                        label: "Do'kon (POS)", data: d.trend.pos, backgroundColor: COLORS.pos,
                        borderColor: COLORS.surface, borderWidth: 0, borderSkipped: "bottom",
                        borderRadius: { topLeft: 4, topRight: 4 }, barPercentage: 0.8, categoryPercentage: 0.9,
                    },
                ],
            },
            options: {
                maintainAspectRatio: false,
                interaction: { mode: "index", intersect: false },
                plugins: {
                    legend: { position: "top", align: "end", labels: { boxWidth: 12, boxHeight: 12, color: COLORS.text, font: baseFont } },
                    tooltip: {
                        ...tooltip,
                        callbacks: {
                            label: (ctx) => ` ${ctx.dataset.label}: ${full(ctx.parsed.y)} ${cur}`,
                            footer: (items) => `Jami: ${full(items.reduce((s, i) => s + i.parsed.y, 0))} ${cur}`,
                        },
                    },
                },
                scales: {
                    x: { stacked: true, grid: { display: false }, ticks: { color: COLORS.text, font: baseFont, maxRotation: 0, autoSkipPadding: 12 } },
                    y: {
                        stacked: true, border: { display: false }, grid: { color: COLORS.grid },
                        ticks: { color: COLORS.text, font: baseFont, callback: (v) => short(v) },
                    },
                },
            },
        }));

        // 2) Top mahsulotlar (gorizontal, bitta seriya)
        const horizontal = (el, labels, values, color, fmt) => new Chart(el, {
            type: "bar",
            data: {
                labels,
                datasets: [{
                    data: values, backgroundColor: color, borderRadius: { topRight: 4, bottomRight: 4 },
                    borderSkipped: "start", barPercentage: 0.7, categoryPercentage: 0.9,
                }],
            },
            options: {
                indexAxis: "y",
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: { ...tooltip, callbacks: { label: (ctx) => ` ${fmt(ctx.parsed.x)}` } },
                },
                scales: {
                    x: { border: { display: false }, grid: { color: COLORS.grid }, ticks: { color: COLORS.text, font: baseFont, callback: (v) => short(v) } },
                    y: { grid: { display: false }, ticks: { color: COLORS.text, font: baseFont } },
                },
            },
        });
        this.charts.push(horizontal(
            this.topRef.el, d.top_products.map((p) => p.name), d.top_products.map((p) => p.revenue),
            COLORS.brand, (v) => `${full(v)} ${cur} (QQSsiz)`,
        ));
        this.charts.push(horizontal(
            this.wasteRef.el, d.waste_products.map((p) => p.name), d.waste_products.map((p) => p.qty),
            COLORS.brandSoft, (v) => `${full(v)} dona`,
        ));
    }

    // ------------------------------------------------------------------
    // Bosilganda Odoo'dagi tegishli ro'yxat ochiladi
    // ------------------------------------------------------------------
    open(name, resModel, domain) {
        this.action.doAction({
            type: "ir.actions.act_window", name, res_model: resModel, domain,
            views: [[false, "list"], [false, "form"]],
        });
    }

    openTodayPos() {
        this.open("Bugungi cheklar", "pos.order", [["date_order", ">=", this.state.data.today_start_utc]]);
    }

    openReceivables(partnerId = false) {
        const domain = [["move_type", "=", "out_invoice"], ["state", "=", "posted"],
            ["payment_state", "in", ["not_paid", "partial"]]];
        if (partnerId) {
            domain.push(["partner_id", "=", partnerId]);
        }
        this.open("To'lanmagan fakturalar", "account.move", domain);
    }

    openScrap() {
        this.open("Brak / chiqindi", "stock.scrap", [["state", "=", "done"]]);
    }

    openMo() {
        this.open("Ishlab chiqarish buyurtmalari", "mrp.production", [["state", "!=", "cancel"]]);
    }

    openCost() {
        this.action.doAction("bakery_production.action_bakery_cost_analysis");
    }
}

registry.category("actions").add("bakery_dashboard.dashboard", BakeryDashboard);
