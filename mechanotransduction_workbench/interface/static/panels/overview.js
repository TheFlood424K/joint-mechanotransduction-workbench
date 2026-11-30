/**
 * Overview / Timeline & Progress Panel
 * Shows project roadmap progress and current status
 */

import { state } from '../state.js';
import { api } from '../api.js';
import { ui } from '../ui.js';

export const overview = {
    init(app) {
        this.app = app;
    },

    onShow() {
        console.log("[Overview] onShow called at", new Date().toISOString());
        this.render();
        this.loadStats();
        this.updateDate();
    },

    async render(retries = 5) {
        console.log("[Overview] render called at", new Date().toISOString());
        console.log("[Overview] render called, checking for overview-content element...");

        const container = document.getElementById('overview-content');
        if (!container) {
            console.warn("[Overview] overview-content element NOT FOUND in DOM, retrying...");
            if (retries > 0) {
                await new Promise(r => setTimeout(r, 100));
                return this.render(retries - 1);
            }
            console.error("[Overview] ERROR: overview-content element NOT FOUND in DOM after retries!");
            return;
        }

        console.log("[Overview] Container found, setting innerHTML...");

        const html = `
            <div class="fluent-space-y-60" style="position: fluent-relative;">
                <!-- Header -->
                <div>
                    <fluent-text-h2 class="fluent-text-h2 fluent-text-neutral-l1">Timeline & Progress</fluent-text-h2>
                    <p class="fluent-text-body fluent-text-neutral-l3 fluent-mt-10">Honors project roadmap: 4 milestones over 8 weeks</p>
                </div>

                <!-- Milestone Progress Strip -->
                <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60">
                    <fluent-text-h3 class="fluent-text-h3 fluent-text-neutral-l1 fluent-mb-40">Roadmap Milestones</fluent-text-h3>
                    <div class="fluent-space-y-40" id="overview-milestones">
                        ${this.renderMilestones()}
                    </div>
                </div>

                <!-- Current Phase Detail -->
                <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-h3 fluent-text-neutral-l1">Current Phase</fluent-text-h3>
                        <span id="overview-current-phase-badge" class="inline-fluent-flex fluent-items-center fluent-px-30 fluent-py-10 fluent-rounded-full fluent-text-caption fluent-font-medium fluent-bg-accent-light accent-default border fluent-border-accent-light">Phase 1: Foundation & Literature Mining</span>
                    </div>

                    <div class="fluent-space-y-40">
                        <div>
                            <div class="fluent-flex fluent-justify-between fluent-text-caption fluent-mb-40">
                                <span class="fluent-text-neutral-l1">Phase 1 Progress</span>
                                <span id="overview-phase1-progress" class="fluent-text-caption fluent-font-mono accent-default">0%</span>
                            </div>
                            <div class="fluent-progress-bar fluent-h-4" role="progressbar" aria-valuenow="0" aria-valuemin="0" aria-valuemax="100">
                                <div id="overview-phase1-bar" class="fluent-progress-bar-fill" style="width: 0%"></div>
                            </div>
                        </div>

                        <div class="fluent-grid fluent-grid-cols-1 fluent-md:grid-cols-2 fluent-gap-40">
                            <div class="fluent-bg-input/50 fluent-rounded-lg fluent-p-40">
                                <fluent-text-h4 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1 fluent-mb-40">Week 1-2 Targets (by Oct 23)</fluent-text-h4>
                                <ul class="fluent-space-y-10 fluent-text-caption" id="overview-week-targets">
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg><span>Academic integrity verification layer</span></li>
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg><span>Local Qwen extraction pipeline</span></li>
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg><span>Pipeline orchestration</span></li>
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg><span>FastAPI backend + web dashboard</span></li>
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg><span>Literature collection (30+ studies)</span></li>
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg><span>Initial 500-word review layout</span></li>
                                </ul>
                            </div>

                            <div class="fluent-bg-input/50 fluent-rounded-lg fluent-p-40">
                                <fluent-text-h4 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1 fluent-mb-40">Next Steps</fluent-text-h4>
                                <ul class="fluent-space-y-10 fluent-text-caption" id="overview-next-steps">
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 accent-default" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 7l5 5m0 0l-5 5m5-5H6"/></svg><span>Run Pipeline Controller to collect literature</span></li>
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 7l5 5m0 0l-5 5m5-5H6"/></svg><span>Use Vector Search to explore papers</span></li>
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 7l5 5m0 0l-5 5m5-5H6"/></svg><span>Build causal chains in Tracer panel</span></li>
                                    <li class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-neutral-l3"><svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 7l5 5m0 0l-5 5m5-5H6"/></svg><span>Generate comparison tables in Synthesis</span></li>
                                </ul>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Quick Stats -->
                <div class="fluent-grid fluent-grid-cols-2 fluent-md:grid-cols-4 fluent-gap-40">
                    <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60 center">
                        <div id="overview-stat-papers" class="fluent-text-h3 fluent-font-bold accent-default">0</div>
                        <div class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Papers in Library</div>
                    </div>
                    <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60 center">
                        <div id="overview-stat-chains" class="fluent-text-h3 fluent-font-bold structure">0</div>
                        <div class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Causal Chains</div>
                    </div>
                    <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60 center">
                        <div id="overview-stat-channels" class="fluent-text-h3 fluent-font-bold output">0</div>
                        <div class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Channels Covered</div>
                    </div>
                    <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60 center">
                        <div id="overview-stat-cytokines" class="fluent-text-h3 fluent-font-bold error-dark">0</div>
                        <div class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Cytokines Tracked</div>
                    </div>
                </div>

                <!-- Recent Activity -->
                <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60">
                    <fluent-text-h3 class="fluent-text-h3 fluent-text-neutral-l1 fluent-mb-40">Recent Activity</fluent-text-h3>
                    <div id="overview-activity" class="fluent-space-y-20">
                        <div class="fluent-py-80 center">
                            <p class="fluent-text-neutral-l3">No activity yet. Run the pipeline to get started.</p>
                        </div>
                    </div>
                </div>
            </div>
        `;

        try {
            container.innerHTML = html;
            console.log("[Overview] Content rendered successfully");
        } catch (err) {
            console.error("[Overview] Failed to render content:", err);
        }
        // Re-bind events after innerHTML replacement
        this.bindEvents();
    },

    bindEvents() {
        // Overview panel currently has no interactive elements that need binding
        // Placeholder for future interactivity
    },

    renderMilestones() {
        const milestones = [
            { num: 1, fluent-text-title: 'Foundation & Literature Mining', date: 'Oct 23', status: 'active', progress: 0, tasks: 6 },
            { num: 2, fluent-text-title: 'Data Extraction & Target Profiling', date: 'Nov 6', status: 'pending', progress: 0, tasks: 3 },
            { num: 3, fluent-text-title: 'Computational Pathway Analysis', date: 'Nov 20', status: 'pending', progress: 0, tasks: 3 },
            { num: 4, fluent-text-title: 'Synthesis & Symposium Presentation', date: 'Nov 30', status: 'pending', progress: 0, tasks: 2 },
        ];

        return milestones.map((m, i) => `
            <div class="milestone fluent-relative fluent-flex fluent-items-start fluent-gap-40 ${m.status === 'active' ? 'fluent-border-l-2 fluent-border-accent-default fluent-pl-40' : ''}" data-index="${i}">
                <div class="fluent-shrink-0 fluent-w-10 fluent-h-10 fluent-rounded-full fluent-flex fluent-items-center fluent-justify-center ${m.status === 'active' ? 'fluent-bg-accent-default fluent-text-neutral-l1' : m.status === 'completed' ? 'fluent-bg-success-dark fluent-text-neutral-l1' : 'fluent-bg-input neutral-l4'} fluent-border ${m.status === 'active' ? 'fluent-border-accent-default' : 'fluent-border-neutral-d4'} fluent-font-bold fluent-text-title">
                    ${m.status === 'completed' ? '<svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>' : m.num}
                </div>
                <div class="fluent-flex-1 fluent-pt-10">
                    <div class="fluent-flex fluent-items-center fluent-gap-20">
                        <fluent-text-h4 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1">${m.fluent-text-title}</fluent-text-h4>
                        <span class="fluent-px-20 fluent-py-05 fluent-text-caption fluent-rounded-md ${m.status === 'active' ? 'fluent-bg-accent-light accent-default' : m.status === 'completed' ? 'fluent-bg-success-light success-dark' : 'fluent-bg-input neutral-l4'}">
                            ${m.status === 'completed' ? 'Done' : m.status === 'active' ? 'In Progress' : 'Pending'}
                        </span>
                    </div>
                    <p class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Target: ${m.date} • ${m.tasks} tasks</p>
                    <div class="fluent-progress-bar fluent-h-4.5 fluent-mt-20" role="progressbar" aria-valuenow="${m.progress}" aria-valuemin="0" aria-valuemax="100">
                        <div class="fluent-progress-bar-fill ${m.status === 'active' ? '' : 'fluent-bg-input'}" style="width: ${m.progress}%"></div>
                    </div>
                </div>
            </div>
        `).join('');
    },

    async loadStats() {
        try {
            const stats = await api.getStats();
            console.log("[Overview] loadStats stats:", stats);

            // Update overview stats
            const papersEl = document.getElementById('overview-stat-papers');
            const chainsEl = document.getElementById('overview-stat-chains');
            if (papersEl) papersEl.textContent = stats.papers || 0;
            if (chainsEl) chainsEl.textContent = stats.chains || 0;

            // Calculate unique channels and cytokines from chains
            if (stats.chains_detail) {
                const channels = new Set();
                const cytokines = new Set();
                stats.chains_detail.forEach(c => {
                    c.channels?.forEach(ch => channels.add(ch));
                    c.cytokines?.forEach(cy => cytokines.add(cy));
                });
                const channelsEl = document.getElementById('overview-stat-channels');
                const cytokinesEl = document.getElementById('overview-stat-cytokines');
                if (channelsEl) channelsEl.textContent = channels.size;
                if (cytokinesEl) cytokinesEl.textContent = cytokines.size;
            }

            // Update sidebar
            ui.updateStats(stats);

            // Update phase progress based on actual data
            this.updatePhaseProgress(stats);
        } catch (err) {
            console.error('[Overview] Failed to load stats:', err);
        }
    },

    updatePhaseProgress(stats) {
        const papers = stats.papers || 0;
        const chains = stats.chains || 0;

        // Rough progress: 30 papers target, 100 chains target for phase 1
        const paperProgress = Math.min((papers / 30) * 50, 50);
        const chainProgress = Math.min((chains / 100) * 50, 50);
        const totalProgress = Math.round(paperProgress + chainProgress);

        const progressEl = document.getElementById('overview-phase1-progress');
        const barEl = document.getElementById('overview-phase1-bar');
        if (progressEl) progressEl.textContent = `${totalProgress}%`;
        if (barEl) {
            barEl.style.width = `${totalProgress}%`;
            barEl.setAttribute('aria-valuenow', totalProgress);
            if (totalProgress > 0) barEl.classList.add('fluent-bg-accent-default');
        }

        // Update sidebar progress
        const sidebarEl = document.getElementById('sidebar-progress-text');
        if (sidebarEl) sidebarEl.textContent = `${totalProgress}%`;

        // Update current phase badge to reflect loaded progress
        const badgeEl = document.getElementById('overview-current-phase-badge');
        const phaseName = 'Phase 1: Foundation & Literature Mining';
        if (badgeEl) {
            badgeEl.textContent = totalProgress > 0
                ? `${phaseName} — ${totalProgress}% Complete`
                : phaseName;
        }
    },

    updateDate() {
        const now = new Date();
        const options = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
        document.getElementById('current-date').textContent = now.toLocaleDateString('en-US', options);
    },
};

