import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

// Diagramma o'lchamlari (px)
const LANE_LABEL_W = 180;
const COL_W = 200;
const SLOT_H = 104;
const NODE_W = 160;
const NODE_H = 64;

const TABS = [
    { key: "idea", label: "1. Biznes g'oya", icon: "💡" },
    { key: "journey", label: "2. G'oyadan ochilishgacha", icon: "🧭" },
    { key: "chain", label: "3. Qiymat zanjiri", icon: "🔗" },
    { key: "process", label: "4. Jarayonlar", icon: "🗺️" },
    { key: "roles", label: "5. Rollar", icon: "👥" },
    { key: "glossary", label: "6. Lug'at", icon: "📖" },
];

const STEP_TYPES = {
    start: "Boshlanish",
    task: "Vazifa",
    decision: "Qaror",
    subprocess: "Ichki jarayon",
    end: "Tugash",
};

const PRIMARY_STAGES = ["inbound", "operations", "outbound", "marketing", "service"];

/** Matnni SVG uchun qatorlarga bo'lish. */
function wrapText(text, maxChars, maxLines = 3) {
    const words = (text || "").split(/\s+/);
    const lines = [];
    let line = "";
    for (const word of words) {
        const candidate = line ? `${line} ${word}` : word;
        if (candidate.length > maxChars && line) {
            lines.push(line);
            line = word;
        } else {
            line = candidate;
        }
    }
    if (line) {
        lines.push(line);
    }
    if (lines.length > maxLines) {
        const cut = lines.slice(0, maxLines);
        cut[maxLines - 1] = cut[maxLines - 1].replace(/.{0,2}$/, "…");
        return cut;
    }
    return lines;
}

export class ProcessAtlas extends Component {
    static template = "bakery_process_atlas.ProcessAtlas";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.tabs = TABS;
        this.stepTypes = STEP_TYPES;
        const ctx = this.props.action?.context || {};
        this.state = useState({
            data: null,
            tab: ctx.atlas_process_id ? "process" : "idea",
            processId: ctx.atlas_process_id || false,
            stepId: false,
            glossaryQuery: "",
            loading: false,
        });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.loading = true;
        const data = await this.orm.call("bakery.process", "get_atlas_data", []);
        this.state.data = data;
        if (!this.state.processId) {
            const first = data.processes.find((p) => p.chain_stage !== "journey");
            this.state.processId = first ? first.id : false;
        }
        this.state.loading = false;
    }

    // ------------------------------------------------------------------
    // Umumiy
    // ------------------------------------------------------------------
    get data() {
        return this.state.data;
    }

    get rolesById() {
        return Object.fromEntries(this.data.roles.map((r) => [r.id, r]));
    }

    canvas(key) {
        return this.data.canvas.find((b) => b.key === key) || { name: "", lines: [] };
    }

    setTab(key) {
        this.state.tab = key;
        this.state.stepId = false;
    }

    openProcess(processId) {
        this.state.processId = processId;
        this.state.stepId = false;
        this.state.tab = "process";
    }

    async openStep(step) {
        const action = await this.orm.call("bakery.process.step", "get_open_action", [step.id]);
        if (action) {
            await this.action.doAction(action);
        }
    }

    openIdeas() {
        this.action.doAction("bakery_process_atlas.action_bakery_idea");
    }

    formatCount(count) {
        return count === null || count === undefined ? "" : String(count);
    }

    // ------------------------------------------------------------------
    // Yo'l xaritasi (journey)
    // ------------------------------------------------------------------
    get journey() {
        return this.data.processes.find((p) => p.chain_stage === "journey");
    }

    // ------------------------------------------------------------------
    // Qiymat zanjiri
    // ------------------------------------------------------------------
    get primaryStages() {
        return PRIMARY_STAGES.map((key) => ({
            key,
            name: this.data.chain_stages.find((s) => s.key === key).name,
            processes: this.data.processes.filter((p) => p.chain_stage === key),
        }));
    }

    get supportProcesses() {
        return this.data.processes.filter((p) => p.chain_stage === "support");
    }

    // ------------------------------------------------------------------
    // Jarayon diagrammasi
    // ------------------------------------------------------------------
    get operationalProcesses() {
        return this.data.processes.filter((p) => p.chain_stage !== "journey");
    }

    get process() {
        return this.data.processes.find((p) => p.id === this.state.processId) || this.operationalProcesses[0];
    }

    get selectedStep() {
        return this.process?.steps.find((s) => s.id === this.state.stepId);
    }

    selectStep(step) {
        this.state.stepId = this.state.stepId === step.id ? false : step.id;
    }

    get diagram() {
        const process = this.process;
        if (!process) {
            return null;
        }
        const roles = this.rolesById;
        // Rollar (yo'laklar) birinchi uchragan tartibda
        const laneIds = [];
        for (const step of process.steps) {
            if (!laneIds.includes(step.role_id)) {
                laneIds.push(step.role_id);
            }
        }
        // Bir yo'lakda bir ustunga bir nechta qadam tushsa, yo'lak balandlashadi
        const slotsByLane = {};
        const slotOfStep = {};
        for (const laneId of laneIds) {
            const perCol = {};
            for (const step of process.steps.filter((s) => s.role_id === laneId)) {
                perCol[step.col] = (perCol[step.col] || 0) + 1;
                slotOfStep[step.id] = perCol[step.col] - 1;
            }
            slotsByLane[laneId] = Math.max(1, ...Object.values(perCol));
        }
        const lanes = [];
        let y = 0;
        for (const laneId of laneIds) {
            const height = slotsByLane[laneId] * SLOT_H;
            const role = roles[laneId] || { name: "?", icon: "", color: "#64748b" };
            lanes.push({
                id: laneId,
                y,
                height,
                role,
                labelLines: wrapText(role.name, 18, 2),
                index: lanes.length,
            });
            y += height;
        }
        const laneById = Object.fromEntries(lanes.map((l) => [l.id, l]));
        const maxCol = Math.max(0, ...process.steps.map((s) => s.col));
        const width = LANE_LABEL_W + (maxCol + 1) * COL_W + 20;
        const height = y;

        const nodes = process.steps.map((step) => {
            const lane = laneById[step.role_id];
            const x = LANE_LABEL_W + step.col * COL_W + (COL_W - NODE_W) / 2;
            const ny = lane.y + slotOfStep[step.id] * SLOT_H + (SLOT_H - NODE_H) / 2;
            const isDecision = step.type === "decision";
            const lines = wrapText(step.name, isDecision ? 16 : 20, isDecision ? 2 : 3);
            const lineH = 15;
            const textY = ny + NODE_H / 2 - ((lines.length - 1) * lineH) / 2 + 4;
            return {
                step,
                x,
                y: ny,
                w: NODE_W,
                h: NODE_H,
                cx: x + NODE_W / 2,
                cy: ny + NODE_H / 2,
                lines: lines.map((text, i) => ({ text, y: textY + i * lineH })),
                diamond: `${x + NODE_W / 2},${ny - 8} ${x + NODE_W + 4},${ny + NODE_H / 2} ${x + NODE_W / 2},${ny + NODE_H + 8} ${x - 4},${ny + NODE_H / 2}`,
                hasCount: step.count !== null && step.count !== undefined,
                selected: step.id === this.state.stepId,
                linked: Boolean(step.res_model || step.action_xmlid),
            };
        });
        const nodeById = Object.fromEntries(nodes.map((n) => [n.step.id, n]));

        const edges = [];
        for (const node of nodes) {
            for (const nextId of node.step.next) {
                const target = nodeById[nextId];
                if (!target) {
                    continue;
                }
                let d;
                let labelX;
                let labelY;
                if (target.step.col > node.step.col) {
                    const x1 = node.x + node.w + (node.step.type === "decision" ? 4 : 0);
                    const y1 = node.cy;
                    const x2 = target.x - 2;
                    const y2 = target.cy;
                    const mid = x1 + Math.min(24, (x2 - x1) / 2);
                    d = y1 === y2 ? `M${x1},${y1} H${x2}` : `M${x1},${y1} H${mid} V${y2} H${x2}`;
                    labelX = mid + 6;
                    labelY = y2 - 6;
                } else if (target.step.col === node.step.col) {
                    const down = target.y > node.y;
                    const y1 = down ? node.y + node.h : node.y;
                    const y2 = down ? target.y - 2 : target.y + target.h + 2;
                    d = `M${node.cx},${y1} V${y2}`;
                    labelX = node.cx + 6;
                    labelY = (y1 + y2) / 2;
                } else {
                    // Orqaga qaytuvchi strelka: pastdan aylanib o'tadi
                    const yb = Math.max(node.y + node.h, target.y + target.h) + 16;
                    d = `M${node.cx},${node.y + node.h} V${yb} H${target.cx} V${target.y + target.h + 2}`;
                    labelX = (node.cx + target.cx) / 2;
                    labelY = yb - 4;
                }
                edges.push({
                    key: `${node.step.id}-${nextId}`,
                    d,
                    label: target.step.edge_label,
                    labelX,
                    labelY,
                });
            }
        }

        const columns = [];
        for (let c = 0; c <= maxCol; c++) {
            columns.push({ key: c, x: LANE_LABEL_W + c * COL_W });
        }

        return { width, height, lanes, nodes, edges, columns, color: process.color };
    }

    prevProcess() {
        this._shiftProcess(-1);
    }

    nextProcess() {
        this._shiftProcess(1);
    }

    _shiftProcess(delta) {
        const list = this.operationalProcesses;
        const idx = list.findIndex((p) => p.id === this.process.id);
        const next = list[(idx + delta + list.length) % list.length];
        this.openProcess(next.id);
    }

    // ------------------------------------------------------------------
    // Rollar matritsasi
    // ------------------------------------------------------------------
    roleCount(role, process) {
        return process.steps.filter((s) => s.role_id === role.id).length;
    }

    onMatrixCell(role, process) {
        if (!this.roleCount(role, process)) {
            return;
        }
        if (process.chain_stage === "journey") {
            this.setTab("journey");
        } else {
            this.openProcess(process.id);
        }
    }

    roleTotal(role) {
        return this.data.processes.reduce((sum, p) => sum + this.roleCount(role, p), 0);
    }

    // ------------------------------------------------------------------
    // Lug'at
    // ------------------------------------------------------------------
    get glossary() {
        const q = this.state.glossaryQuery.trim().toLowerCase();
        if (!q) {
            return this.data.glossary;
        }
        return this.data.glossary.filter((g) =>
            `${g.term} ${g.short} ${g.definition}`.toLowerCase().includes(q)
        );
    }

    get ideaTotal() {
        return this.data.ideas.reduce((sum, s) => sum + s.count, 0);
    }
}

registry.category("actions").add("bakery_process_atlas.atlas", ProcessAtlas);
