/**
 * Pipeline Controller Panel
 * Runs literature ingestion pipeline with progress tracking
 */

import { state } from '../state.js';
import { api } from '../api.js';
import { ui } from '../ui.js';
import { voice } from '../voice.js';

export const pipeline = {
    eventSource: null,
    pollInterval: null,

    init(app) {
        this.app = app;
    },

    onShow() {
        this.render();
        this.bindEvents();
        this.loadPipelineStatus();
    },

    render() {
        const container = document.getElementById('pipeline-content');
        if (!container) return;
        const s = state.pipeline;

        container.innerHTML = `
            <div class="fluent-space-y-60" style="position: fluent-relative;">
                <!-- Header -->
                <div class="fluent-flex fluent-flex fluent-flex-col fluent-md:flex-row fluent-md:items-end fluent-md:justify-between fluent-gap-40">
                    <div>
                        <fluent-text-h2 class="fluent-text-h2 fluent-font-bold fluent-text-neutral-l1">Pipeline Controller</fluent-text-h2>
                        <p class="fluent-text-body fluent-text-neutral-l3 fluent-mt-10">Run literature ingestion: search PubMed/Semantic Scholar, extract PDFs, build causal chains</p>
                    </div>
                    <div class="fluent-flex fluent-items-center fluent-gap-30">
                        <span id="pipeline-status-badge" class="inline-fluent-flex fluent-items-center fluent-px-30 fluent-py-10 fluent-rounded-full fluent-text-caption fluent-font-medium ${
                            s.running ? 'fluent-bg-accent-light accent-default fluent-border fluent-border-accent-light' :
                            s.error ? 'fluent-bg-error-light error-dark fluent-border fluent-border-error-light' :
                            s.stats.papers_processed > 0 ? 'fluent-bg-success-light success-dark fluent-border fluent-border-success-light' :
                            'fluent-bg-input neutral-l4 fluent-border fluent-border-neutral-d4'
                        }">
                            ${s.running ? 'Running' : s.error ? 'Error' : s.stats.papers_processed > 0 ? 'Completed' : 'Idle'}
                        </span>
                    </div>
                </div>

                <!-- Configuration -->
                <div class="fluent-bg-card fluent-border fluent-rounded-lg fluent-p-60">
                    <fluent-text-h3 class="fluent-text-h3 fluent-font-semibold fluent-text-neutral-l1 fluent-mb-40">Pipeline Configuration</fluent-text-h3>
                    ${s.running ? '<p class="fluent-text-caption accent-default fluent-mb-40">Configuration locked while pipeline is running.</p>' : ''}

                    <div class="fluent-grid fluent-grid-cols-1 fluent-md:grid-cols-3 fluent-gap-40 fluent-mb-60">
                        <div class="fluent-md:flex-col-span-2">
                            <label class="fluent-block fluent-text-caption fluent-font-semibold fluent-text-neutral-l1 fluent-mb-20">Search Queries (one per line)</label>
                            <div class="fluent-relative">
                                <textarea id="pipeline-queries" rows="4" ${s.running ? 'disabled' : ''} class="fluent-w-full fluent-px-40 fluent-py-30 fluent-pr-120 fluent-bg-input fluent-border fluent-border-neutral-d4 fluent-rounded-lg fluent-text-neutral-l1 fluent-placeholder-neutral-l3 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus:fluent-ring-1 fluent-focus:fluent-focus:ring-1 fluent-resize-none fluent-font-mono fluent-text-caption ${s.running ? 'fluent-bg-input/50 fluent-opacity-70 fluent-cursor-not-allowed' : ''}">${(state.pipeline.queries || []).join('\n')}</textarea>
                                <button id="pipeline-queries-voice-btn" class="voice-input-btn fluent-absolute fluent-right-30 fluent-top-30 fluent-p-20 neutral-l4 fluent-hover:bg-accent-default fluent-transition-colors" aria-label="Voice input for queries" ${s.running ? 'disabled' : ''}>
                                    <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"/></svg>
                                </button>
                            </div>
                            <p class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Default queries target mechanosensitive ion channels in rheumatic conditions</p>
                        </div>
                        <div>
                            <label class="fluent-block fluent-text-caption fluent-font-semibold fluent-text-neutral-l1 fluent-mb-20">Max Results per Query</label>
                            <input type="number" id="pipeline-max-results" value="${state.pipeline.maxResults || 50}" min="1" max="200" class="fluent-w-full fluent-px-40 fluent-py-30 fluent-bg-input fluent-border fluent-border-neutral-d4 fluent-rounded-lg fluent-text-neutral-l1 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus:fluent-ring-1 fluent-focus:fluent-focus:ring-1 ${s.running ? 'fluent-bg-input/50 fluent-opacity-70 fluent-cursor-not-allowed' : ''}" ${s.running ? 'disabled' : ''}>
                        </div>
                    </div>

                    <div class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-30">
                        <label class="fluent-flex fluent-items-center fluent-gap-20 fluent-cursor-pointer">
                            <input type="checkbox" id="pipeline-pubmed" checked class="fluent-w-4 fluent-h-4 fluent-rounded-md fluent-border fluent-border-neutral-d4 fluent-bg-input ${s.running ? 'fluent-opacity-70 fluent-cursor-not-allowed' : ''}" ${s.running ? 'disabled' : ''}>
                            <span class="fluent-text-neutral-l1 fluent-text-caption">PubMed</span>
                        </label>
                        <label class="fluent-flex fluent-items-center fluent-gap-20 fluent-cursor-pointer">
                            <input type="checkbox" id="pipeline-semantic-scholar" checked class="fluent-w-4 fluent-h-4 fluent-rounded-md fluent-border fluent-border-neutral-d4 fluent-bg-input ${s.running ? 'fluent-opacity-70 fluent-cursor-not-allowed' : ''}" ${s.running ? 'disabled' : ''}>
                            <span class="fluent-text-neutral-l1 fluent-text-caption">Semantic Scholar</span>
                        </label>
                        <label class="fluent-flex fluent-items-center fluent-gap-20 fluent-cursor-pointer">
                            <input type="checkbox" id="pipeline-extract-pdfs" class="fluent-w-4 fluent-h-4 fluent-rounded-md fluent-border fluent-border-neutral-d4 fluent-bg-input ${s.running ? 'fluent-opacity-70 fluent-cursor-not-allowed' : ''}" ${s.running ? 'disabled' : ''}>
                            <span class="fluent-text-neutral-l1 fluent-text-caption">Extract PDFs</span>
                        </label>
                        <label class="fluent-flex fluent-items-center fluent-gap-20 fluent-cursor-pointer">
                            <input type="checkbox" id="pipeline-integrity-check" checked class="fluent-w-4 fluent-h-4 fluent-rounded-md fluent-border fluent-border-neutral-d4 fluent-bg-input ${s.running ? 'fluent-opacity-70 fluent-cursor-not-allowed' : ''}" ${s.running ? 'disabled' : ''}>
                            <span class="fluent-text-neutral-l1 fluent-text-caption">Integrity Check</span>
                        </label>
                    </div>
                </div>

                <!-- Progress Section -->
                <div class="fluent-bg-card fluent-border fluent-rounded-lg fluent-p-60">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-h3 fluent-font-semibold fluent-text-neutral-l1">Progress</fluent-text-h3>
                        <div class="fluent-flex fluent-items-center fluent-gap-30 fluent-text-caption fluent-text-neutral-l3">
                            <span>Papers: <span id="pipeline-progress-current" class="fluent-font-mono accent-default">${s.stats.papers_processed}</span> / <span id="pipeline-progress-total" class="fluent-font-mono fluent-text-neutral-l1">${s.total || '?'}</span></span>
                            <span>Chains: <span id="pipeline-chains-count" class="fluent-font-mono structure">${s.stats.chains_extracted}</span></span>
                        </div>
                    </div>

                    <div class="fluent-progress-bar fluent-h-4 fluent-mb-40" role="progressbar" aria-valuenow="${s.progress}" aria-valuemin="0" aria-valuemax="100">
                        <div id="pipeline-progress-fill" class="fluent-progress-bar-fill fluent-bg-accent-default" style="width: ${s.progress}%"></div>
                    </div>

                    <div id="pipeline-current-paper" class="fluent-text-caption fluent-text-neutral-l3 fluent-min-h-[20px] fluent-mb-40">
                        ${s.currentPaper ? `Processing: ${this.escapeHtml(s.currentPaper)}` : 'Waiting to start...'}
                    </div>

                    <div class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-30">
                        <button id="pipeline-run-btn" class="fluent-px-60 fluent-py-30 fluent-bg-accent-default fluent-hover:bg-accent-hover fluent-text-neutral-l1 fluent-font-semibold fluent-rounded-lg fluent-transition-colors fluent-disabled:fluent-opacity-50 fluent-disabled:fluent-cursor-not-allowed fluent-flex fluent-items-center fluent-gap-20" ${s.running ? 'disabled' : ''}>
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"></path><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>
                            <span>${s.running ? 'Running...' : 'Run Pipeline'}</span>
                        </button>
                        <button id="pipeline-cancel-btn" class="fluent-px-60 fluent-py-30 fluent-bg-input fluent-hover:bg-input/70 fluent-text-neutral-l1 fluent-border fluent-border-neutral-d4 fluent-font-semibold fluent-rounded-lg fluent-transition-colors fluent-disabled:fluent-opacity-50 fluent-disabled:fluent-cursor-not-allowed fluent-flex fluent-items-center fluent-gap-20" ${!s.running ? 'disabled' : ''}>
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>
                            <span>Cancel</span>
                        </button>
                        <button id="pipeline-reset-btn" class="fluent-px-60 fluent-py-30 fluent-bg-input fluent-hover:bg-input/70 fluent-text-neutral-l1 fluent-border fluent-border-neutral-d4 fluent-font-semibold fluent-rounded-lg fluent-transition-colors fluent-flex fluent-items-center fluent-gap-20">
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path></svg>
                            <span>Reset</span>
                        </button>
                    </div>
                </div>

                <!-- Live Log -->
                <div class="fluent-bg-card fluent-border fluent-rounded-lg fluent-p-60">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-h3 fluent-font-semibold fluent-text-neutral-l1">Live Log</fluent-text-h3>
                        <div class="fluent-flex fluent-items-center fluent-gap-20">
                            <label class="fluent-flex fluent-items-center fluent-gap-20 fluent-cursor-pointer fluent-text-caption fluent-text-neutral-l3">
                                                            <input type="checkbox" id="pipeline-autoscroll" checked class="fluent-w-4 fluent-h-4 fluent-rounded-md fluent-border fluent-border-neutral-d4 fluent-bg-input ${s.running ? 'fluent-opacity-70 fluent-cursor-not-allowed' : ''}" ${s.running ? 'disabled' : ''}> Auto-scroll
                            </label>
                            <button id="pipeline-clear-log" class="fluent-px-30 fluent-py-10 fluent-text-caption fluent-bg-input fluent-hover:bg-input/70 fluent-text-neutral-l1 fluent-rounded fluent-transition-colors">Clear</button>
                        </div>
                    </div>
                    <div id="pipeline-log" class="fluent-terminal-output fluent-h-96 fluent-overflow-y-auto fluent-flex-1 fluent-bg-neutral-d1 fluent-border fluent-border-neutral-d4 fluent-rounded-lg fluent-p-40 fluent-font-mono fluent-text-caption fluent-text-neutral-l1" role="log" aria-live="polite"></div>
                </div>

                <!-- Summary Stats -->
                <div id="pipeline-summary" class="fluent-hidden fluent-bg-card fluent-border fluent-rounded-lg fluent-p-60">
                    <fluent-text-h3 class="fluent-text-h3 fluent-font-semibold fluent-text-neutral-l1 fluent-mb-40">Pipeline Complete</fluent-text-h3>
                    <div class="fluent-grid fluent-grid-cols-2 fluent-md:grid-cols-5 fluent-gap-40 center">
                        <div class="fluent-bg-input/50 fluent-rounded-lg fluent-p-40"><div id="summary-found" class="2xl fluent-font-bold accent-default">0</div><div class="fluent-text-caption fluent-text-neutral-l3">Papers Found</div></div>
                        <div class="fluent-bg-input/50 fluent-rounded-lg fluent-p-40"><div id="summary-processed" class="2xl fluent-font-bold success-dark">0</div><div class="fluent-text-caption fluent-text-neutral-l3">Processed</div></div>
                        <div class="fluent-bg-input/50 fluent-rounded-lg fluent-p-40"><div id="summary-failed" class="2xl fluent-font-bold error-dark">0</div><div class="fluent-text-caption fluent-text-neutral-l3">Failed</div></div>
                        <div class="fluent-bg-input/50 fluent-rounded-lg fluent-p-40"><div id="summary-chains" class="2xl fluent-font-bold structure">0</div><div class="fluent-text-caption fluent-text-neutral-l3">Chains Extracted</div></div>
                        <div class="fluent-bg-input/50 fluent-rounded-lg fluent-p-40"><div id="summary-stored" class="2xl fluent-font-bold output">0</div><div class="fluent-text-caption fluent-text-neutral-l3">Chains Stored</div></div>
                    </div>
                </div>
            </div>
        `;

        // Re-bind events after innerHTML replacement
        this.bindEvents();
    },

    bindEvents() {
        document.getElementById('pipeline-run-btn')?.addEventListener('click', () => this.run());
        document.getElementById('pipeline-cancel-btn')?.addEventListener('click', () => this.cancel());
        document.getElementById('pipeline-reset-btn')?.addEventListener('click', () => this.reset());
        document.getElementById('pipeline-clear-log')?.addEventListener('click', () => this.clearLog());
        document.getElementById('pipeline-queries')?.addEventListener('change', (e) => {
            state.pipeline.queries = e.target.value.split('\n').map(q => q.trim()).filter(Boolean);
        });
        document.getElementById('pipeline-max-results')?.addEventListener('change', (e) => {
            state.pipeline.maxResults = parseInt(e.target.value) || 50;
        });

        // Voice input for queries textarea
        const queriesTextarea = document.getElementById('pipeline-queries');
        if (queriesTextarea) {
            voice.bindExisting(queriesTextarea, '#pipeline-queries-voice-btn', {
                onResult: (transcript) => {
                    // Append transcript to existing text
                    const current = queriesTextarea.value;
                    queriesTextarea.value = current + (current ? '\n' : '') + transcript;
                    state.pipeline.queries = queriesTextarea.value.split('\n').map(q => q.trim()).filter(Boolean);
                }
            });
        }
    },

    async loadPipelineStatus() {
        try {
            const stats = await api.getStats();
            this.updateStats(stats);
        } catch (err) {
            console.error('[Pipeline] Failed to load stats:', err);
        }
    },

    updateStats(stats) {
        const studiesEl = document.getElementById('stat-studies-count');
        if (studiesEl) studiesEl.textContent = `${stats.papers || 0} / 30+ Studies`;
        const chainsEl = document.getElementById('stat-chains-count');
        if (chainsEl) chainsEl.textContent = stats.chains || 0;
    },

    async run() {
        const queriesText = document.getElementById('pipeline-queries')?.value || '';
        const queries = queriesText.split('\n').map(q => q.trim()).filter(Boolean);
        const maxResults = parseInt(document.getElementById('pipeline-max-results')?.value) || 50;
        const usePubMed = document.getElementById('pipeline-pubmed')?.checked;
        const useSemanticScholar = document.getElementById('pipeline-semantic-scholar')?.checked;
        const extractPDFs = document.getElementById('pipeline-extract-pdfs')?.checked;
        const integrityCheck = document.getElementById('pipeline-integrity-check')?.checked;

        if (queries.length === 0) {
            ui.showToast('Please enter at least one search query', 'warning');
            return;
        }

        state.pipeline.running = true;
        state.pipeline.progress = 0;
        state.pipeline.stats = { papers_found: 0, papers_processed: 0, papers_failed: 0, chains_extracted: 0, chains_stored: 0 };
        state.pipeline.error = null;
        state.pipeline.logs = [];
        this.updateUI();
        ui.updateGlobalStatus('running');

        this.log('info', `Starting pipeline with ${queries.length} queries (max ${maxResults} results each)`);
        this.log('info', `Sources: ${usePubMed ? 'PubMed ' : ''}${useSemanticScholar ? 'Semantic Scholar' : ''}`);

        try {
            // Run the pipeline synchronously and get real results
            const result = await api.runPipelineSync(queries, maxResults);

            if (!result.success) {
                throw new Error(result.errors?.join(', ') || 'Pipeline failed');
            }

            const stats = result.stats || {};
            state.pipeline.progress = 100;
            state.pipeline.stats = {
                papers_found: stats.papers_found || 0,
                papers_processed: stats.papers_processed || 0,
                papers_failed: stats.papers_failed || 0,
                chains_extracted: stats.chains_extracted || 0,
                chains_stored: stats.chains_stored || 0,
            };
            state.pipeline.durationSeconds = stats.duration_seconds;
            state.pipeline.running = false;
            state.pipeline.error = null;

            this.log('info', `Pipeline completed: ${stats.papers_found} papers found, ${stats.papers_processed} processed, ${stats.chains_extracted} chains extracted`);
            if (stats.errors && stats.errors.length) {
                stats.errors.forEach(e => this.log('warn', e));
            }

            this.updateUI();
            this.loadPipelineStatus();
            this.showSummary(state.pipeline.stats);
            ui.updateGlobalStatus('completed');

        } catch (err) {
            state.pipeline.error = err.message;
            this.log('error', `Pipeline failed: ${err.message}`);
            ui.showToast(`Pipeline failed: ${err.message}`, 'error');
            ui.updateGlobalStatus('error');
        } finally {
            state.pipeline.running = false;
            this.updateUI();
            this.loadPipelineStatus();
        }
    },

    cancel() {
        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }
        if (this.pollInterval) {
            clearInterval(this.pollInterval);
            this.pollInterval = null;
        }
        state.pipeline.running = false;
        this.log('warning', 'Pipeline cancelled by user');
        this.updateUI();
        ui.updateGlobalStatus('idle');
    },

    startPolling() {
        console.log('[Pipeline] Starting polling fallback...');
        this.pollInterval = setInterval(async () => {
            try {
                // Try to get status from the backend
                const stats = await api.getStats();
                this.updateStats(stats);

                // Also check if pipeline task is still running
                // This would require a task ID which we don't have in state
                // For now, just update stats
            } catch (err) {
                console.error('[Pipeline] Polling error:', err);
            }
        }, 2000);
    },

    reset() {
        this.cancel();
        state.pipeline.progress = 0;
        state.pipeline.total = 0;
        state.pipeline.currentPaper = null;
        state.pipeline.stats = { papers_found: 0, papers_processed: 0, papers_failed: 0, chains_extracted: 0, chains_stored: 0 };
        state.pipeline.error = null;
        state.pipeline.logs = [];
        document.getElementById('pipeline-summary')?.classList.add('fluent-hidden');
        this.updateUI();
        this.clearLog();
        ui.updateGlobalStatus('idle');
        ui.showToast('Pipeline reset', 'info');
    },

    log(type, message) {
        const timestamp = new Date().toLocaleTimeString();
        const entry = { timestamp, type, message };
        state.pipeline.logs.push(entry);

        const logEl = document.getElementById('pipeline-log');
        if (logEl) {
            const line = document.createElement('div');
            line.className = `fluent-text-${type === 'error' ? 'error-dark' : type === 'success' ? 'success-dark' : type === 'warning' ? 'warning-dark' : 'accent-default'}`;
            line.innerHTML = `<span class="timestamp">[${timestamp}]</span> <span class="${type}">${this.escapeHtml(message)}</span>`;
            logEl.appendChild(line);

            const autoScroll = document.getElementById('pipeline-autoscroll')?.checked;
            if (autoScroll) {
                logEl.scrollTop = logEl.scrollHeight;
            }
        }
    },

    clearLog() {
        const logEl = document.getElementById('pipeline-log');
        if (logEl) logEl.innerHTML = '';
        state.pipeline.logs = [];
    },

    updateUI() {
        const s = state.pipeline;
        const running = s.running;

        document.getElementById('pipeline-run-btn')?.setAttribute('disabled', running);
        document.getElementById('pipeline-run-btn').querySelector('span').textContent = running ? 'Running...' : 'Run Pipeline';
        document.getElementById('pipeline-cancel-btn')?.removeAttribute('disabled', !running);
        document.getElementById('pipeline-progress-fill').style.width = `${s.progress}%`;
        document.getElementById('pipeline-progress-current').textContent = s.stats.papers_processed;
        document.getElementById('pipeline-progress-total').textContent = s.total || '?';
        document.getElementById('pipeline-chains-count').textContent = s.stats.chains_extracted;
        document.getElementById('pipeline-current-paper').textContent = s.currentPaper ? `Processing: ${s.currentPaper}` : (running ? 'Starting...' : 'Waiting to start...');

        const badge = document.getElementById('pipeline-status-badge');
        if (badge) {
            badge.className = `inline-fluent-flex fluent-items-center fluent-px-30 fluent-py-10 fluent-rounded-full fluent-text-caption fluent-font-medium ${
                running ? 'fluent-bg-accent-light accent-default fluent-border fluent-border-accent-light' :
                s.error ? 'fluent-bg-error-light error-dark fluent-border fluent-border-error-light' :
                s.stats.papers_processed > 0 ? 'fluent-bg-success-light success-dark fluent-border fluent-border-success-light' :
                'fluent-bg-input neutral-l4 fluent-border fluent-border-neutral-d4'
            }`;
            badge.textContent = running ? 'Running' : s.error ? 'Error' : s.stats.papers_processed > 0 ? 'Completed' : 'Idle';
        }
    },

    showSummary(stats) {
        const summary = document.getElementById('pipeline-summary');
        if (summary) {
            summary.classList.remove('fluent-hidden');
            document.getElementById('summary-found').textContent = stats.papers_found;
            document.getElementById('summary-processed').textContent = stats.papers_processed;
            document.getElementById('summary-failed').textContent = stats.papers_failed;
            document.getElementById('summary-chains').textContent = stats.chains_extracted;
            document.getElementById('summary-stored').textContent = stats.chains_stored;
        }
    },

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },
};

