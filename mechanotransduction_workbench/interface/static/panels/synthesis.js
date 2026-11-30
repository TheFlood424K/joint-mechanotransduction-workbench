/**
 * Synthesis Workbench Panel
 * Comparative tables, contradiction detection, literature review generation
 */

import { state } from '../state.js';
import { api } from '../api.js';
import { ui } from '../ui.js';
import { voice } from '../voice.js';

export const synthesis = {
    init(app) {
        this.app = app;
    },

    onShow() {
        this.render();
        this.bindEvents();
        this.loadPapers();
    },

    render() {
        const container = document.getElementById('synthesis-content');
        if (!container) return;
        const s = state.synthesis;

        container.innerHTML = `
            <div class="fluent-space-y-60" style="position: fluent-relative;">
                <!-- Header -->
                <div class="fluent-flex fluent-flex fluent-flex-col fluent-md:flex-row fluent-md:items-end fluent-md:justify-between fluent-gap-40">
                    <div>
                        <fluent-text-h2 class="fluent-text-title fluent-font-bold fluent-text-neutral-l1">Synthesis Workbench</fluent-text-h2>
                        <p class="fluent-text-neutral-l3 fluent-mt-10">Generate comparative tables, detect contradictions, and draft literature reviews</p>
                    </div>
                    <div class="fluent-flex fluent-items-center fluent-gap-20">
                        <select id="synthesis-mode" class="fluent-px-40 fluent-py-20 fluent-bg-input fluent-border fluent-border fluent-rounded-lg fluent-text-neutral-l1 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus-ring-1 fluent-focus:ring-1">
                            <option value="comparison" ${s.mode === 'comparison' ? 'selected' : ''}>Comparative Table</option>
                            <option value="contradictions" ${s.mode === 'contradictions' ? 'selected' : ''}>Contradiction Detection</option>
                            <option value="review" ${s.mode === 'review' ? 'selected' : ''}>Literature Review</option>
                        </select>
                    </div>
                </div>

                <!-- Paper Selection -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1">Select Papers</fluent-text-h3>
                        <div class="fluent-flex fluent-items-center fluent-gap-20">
                            <button id="synthesis-select-all" class="fluent-px-30 fluent-py-10 fluent-text-caption fluent-bg-input fluent-hover:bg-input fluent-text-neutral-l1 fluent-rounded-md fluent-transition-colors">Select All</button>
                            <button id="synthesis-clear-selection" class="fluent-px-30 fluent-py-10 fluent-text-caption fluent-bg-input fluent-hover:bg-input fluent-text-neutral-l1 fluent-rounded-md fluent-transition-colors">Clear</button>
                        </div>
                    </div>
                    <div id="synthesis-paper-list" class="fluent-space-y-20 max-fluent-h-full fluent-overflow-auto fluent-flex-1">
                        <div class="empty-state fluent-py-80 center fluent-py-80"><svg class="fluent-w-12 fluent-h-12 mx-fluent-flex-1 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg><p>Loading papers...</p></div>
                    </div>
                    <div class="fluent-mt-40 fluent-flex fluent-items-center fluent-gap-40 fluent-text-caption fluent-text-neutral-l3">
                        <span>Selected: <span id="synthesis-selected-count" class="fluent-font-mono accent-default">0</span> papers</span>
                        <div class="fluent-flex fluent-items-center fluent-gap-20">
                            <label class="fluent-flex fluent-items-center fluent-gap-20 fluent-cursor-pointer">
                                <input type="checkbox" id="synthesis-focus-channels" ${s.focusChannels ? 'checked' : ''} class="fluent-w-4 fluent-h-4  fluent-rounded-md fluent-border fluent-bg-input">
                                <span>Focus Channels</span>
                            </label>
                            <label class="fluent-flex fluent-items-center fluent-gap-20 fluent-cursor-pointer">
                                <input type="checkbox" id="synthesis-focus-cytokines" ${s.focusCytokines ? 'checked' : ''} class="fluent-w-4 fluent-h-4  fluent-rounded-md fluent-border fluent-bg-input">
                                <span>Focus Cytokines</span>
                            </label>
                        </div>
                    </div>
                </div>

                <!-- Action Buttons -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1 fluent-mb-40">Generate</fluent-text-h3>
                    <div class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-30">
                        <button id="synthesis-generate" class="fluent-px-60 fluent-py-30 fluent-bg-accent-default fluent-hover:bg-accent-default fluent-text-neutral-l1 fluent-font-semibold fluent-rounded-lg fluent-transition-colors fluent-disabled-opacity-50 fluent-disabled fluent-cursor-not-allowed fluent-flex fluent-items-center fluent-gap-20" disabled>
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6v6m0 0v6m0-6h6m-6 0H6"/></svg>
                            <span id="synthesis-generate-label">Generate</span>
                        </button>
                        <button id="synthesis-copy" class="fluent-px-60 fluent-py-30 fluent-bg-input fluent-hover:bg-input fluent-text-neutral-l1 fluent-border fluent-border fluent-font-semibold fluent-rounded-lg fluent-transition-colors fluent-disabled-opacity-50 fluent-disabled fluent-cursor-not-allowed fluent-flex fluent-items-center fluent-gap-20" disabled>
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m0 0H10"/></svg>
                            <span>Copy</span>
                        </button>
                        <button id="synthesis-download" class="fluent-px-60 fluent-py-30 fluent-bg-input fluent-hover:bg-input fluent-text-neutral-l1 fluent-border fluent-border fluent-font-semibold fluent-rounded-lg fluent-transition-colors fluent-disabled-opacity-50 fluent-disabled fluent-cursor-not-allowed fluent-flex fluent-items-center fluent-gap-20" disabled>
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
                            <span>Download .md</span>
                        </button>
                        <button id="synthesis-toggle-view" class="fluent-px-40 fluent-py-30 fluent-bg-input fluent-hover:bg-input fluent-text-neutral-l1 fluent-border fluent-border fluent-font-semibold fluent-rounded-lg fluent-transition-colors fluent-flex fluent-items-center fluent-gap-20">
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"/></svg>
                            <span id="synthesis-view-label">Raw</span>
                        </button>
                    </div>

                    <!-- Focus Channel/Cytokine Selectors (conditional) -->
                    <div id="synthesis-focus-selectors" class="fluent-mt-40 fluent-hidden fluent-space-y-30">
                        <div>
                            <label class="fluent-block fluent-text-caption fluent-font-medium fluent-text-neutral-l1 fluent-mb-20">Focus Channels (comma-separated)</label>
                            <div class="fluent-relative">
                                <input type="text" id="synthesis-channels-input" placeholder="PIEZO1, TRPV4, PIEZO2" class="fluent-w-full fluent-px-40 fluent-py-20 fluent-pr-40 fluent-bg-input fluent-border fluent-border fluent-rounded-lg fluent-text-neutral-l1 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus-ring-1 fluent-focus:ring-1" value="${s.focusChannels || ''}">
                                <button id="synthesis-channels-voice-btn" class="voice-input-btn fluent-absolute right-3 top-1/2 -translate-y-1/2 p-2 fluent-text-neutral-l3 fluent-hover:bg-accent-default fluent-transition-colors" aria-label="Voice input for channels">
                                    <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"/></svg>
                                </button>
                            </div>
                        </div>
                        <div>
                            <label class="fluent-block fluent-text-caption fluent-font-medium fluent-text-neutral-l1 fluent-mb-20">Focus Cytokines (comma-separated)</label>
                            <div class="fluent-relative">
                                <input type="text" id="synthesis-cytokines-input" placeholder="IL-6, TNF-α, IL-1β" class="fluent-w-full fluent-px-40 fluent-py-20 fluent-pr-40 fluent-bg-input fluent-border fluent-border fluent-rounded-lg fluent-text-neutral-l1 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus-ring-1 fluent-focus:ring-1" value="${s.focusCytokines || ''}">
                                <button id="synthesis-cytokines-voice-btn" class="voice-input-btn fluent-absolute right-3 top-1/2 -translate-y-1/2 p-2 fluent-text-neutral-l3 fluent-hover:bg-accent-default fluent-transition-colors" aria-label="Voice input for cytokines">
                                    <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"/></svg>
                                </button>
                            </div>
                        </div>
                    </div>

                    <!-- Review Topic (for review mode) -->
                    <div id="synthesis-review-topic" class="fluent-mt-40 fluent-hidden">
                        <label class="fluent-block fluent-text-caption fluent-font-medium fluent-text-neutral-l1 fluent-mb-20">Review Topic</label>
                        <div class="fluent-relative">
                            <input type="text" id="synthesis-topic-input" placeholder="Mechanosensitive Ion Channels in Rheumatic Conditions" class="fluent-w-full fluent-px-40 fluent-py-20 fluent-pr-40 fluent-bg-input fluent-border fluent-border fluent-rounded-lg fluent-text-neutral-l1 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus-ring-1 fluent-focus:ring-1" value="${s.topic || 'Mechanosensitive Ion Channels in Rheumatic Conditions'}">
                            <button id="synthesis-topic-voice-btn" class="voice-input-btn fluent-absolute right-3 top-1/2 -translate-y-1/2 p-2 fluent-text-neutral-l3 fluent-hover:bg-accent-default fluent-transition-colors" aria-label="Voice input for review topic">
                                <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"/></svg>
                            </button>
                        </div>
                    </div>
                </div>

                <!-- Output -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1">Output</fluent-text-h3>
                        <div class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-caption fluent-text-neutral-l3">
                            <span id="synthesis-word-count" class="fluent-font-mono structure">0 words</span>
                            <span id="synthesis-status" class="fluent-px-20 fluent-py-5 fluent-bg-input fluent-rounded-md fluent-text-caption">Ready</span>
                        </div>
                    </div>

                    <div id="synthesis-output" class="min-h-[400px] max-h-[600px] fluent-overflow-auto fluent-flex-1">
                        <div class="empty-state fluent-py-80 center">
                            <svg class="fluent-w-12 fluent-h-12 mx-fluent-flex-1 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
                            <fluent-text-h3>No output yet</fluent-text-h3>
                            <p class="fluent-text-caption">Select papers and click Generate</p>
                        </div>
                    </div>
                </div>
            </div>
        `;

        // Re-bind events after innerHTML replacement
        this.bindEvents();
    },

    bindEvents() {
        const modeSelect = document.getElementById('synthesis-mode');
        const generateBtn = document.getElementById('synthesis-generate');
        const copyBtn = document.getElementById('synthesis-copy');
        const downloadBtn = document.getElementById('synthesis-download');
        const toggleBtn = document.getElementById('synthesis-toggle-view');
        const selectAllBtn = document.getElementById('synthesis-select-all');
        const clearBtn = document.getElementById('synthesis-clear-selection');
        const focusChannelsInput = document.getElementById('synthesis-channels-input');
        const focusCytokinesInput = document.getElementById('synthesis-cytokines-input');
        const topicInput = document.getElementById('synthesis-topic-input');

        // Voice input for focus fields
        voice.bindExisting(focusChannelsInput, '#synthesis-channels-voice-btn');
        voice.bindExisting(focusCytokinesInput, '#synthesis-cytokines-voice-btn');
        voice.bindExisting(topicInput, '#synthesis-topic-voice-btn');

        modeSelect.addEventListener('change', (e) => {
            state.synthesis.mode = e.target.value;
            this.updateUIForMode();
            this.updateGenerateButton();
        });

        generateBtn.addEventListener('click', () => this.generate());

        copyBtn.addEventListener('click', () => this.copyOutput());

        downloadBtn.addEventListener('click', () => this.downloadOutput());

        toggleBtn.addEventListener('click', () => this.toggleView());

        selectAllBtn.addEventListener('click', () => this.toggleSelectAll(true));

        clearBtn.addEventListener('click', () => this.toggleSelectAll(false));

        focusChannelsInput.addEventListener('change', (e) => {
            state.synthesis.focusChannels = e.target.value.split(',').map(s => s.trim()).filter(Boolean);
        });

        focusCytokinesInput.addEventListener('change', (e) => {
            state.synthesis.focusCytokines = e.target.value.split(',').map(s => s.trim()).filter(Boolean);
        });

        // Autocomplete suggestions for focus inputs
        this.bindAutocomplete(focusChannelsInput, [
            'PIEZO1', 'PIEZO2', 'TRPV4', 'TRPA1', 'TRPM7', 'TRPC1', 'TRPM3', 'TRPP2'
        ]);
        this.bindAutocomplete(focusCytokinesInput, [
            'IL-6', 'IL-1β', 'TNF-α', 'IL-8', 'MMP-3', 'MMP-13', 'COX-2', 'PTGS2', 'IL-10', 'IL-17', 'TGF-β'
        ]);
        this.bindAutocomplete(topicInput, [
            'Mechanosensitive Ion Channels in Rheumatic Conditions',
            'PIEZO1 in Osteoarthritis',
            'TRPV4 in Rheumatoid Arthritis',
            'Mechanotransduction in Synovial Fibroblasts',
            'Ion Channels in Joint Inflammation'
        ]);

        // Paper checkboxes (delegated)
        document.getElementById('synthesis-paper-list').addEventListener('change', (e) => {
            if (e.target.type === 'checkbox' && e.target.dataset.paperId) {
                const id = e.target.dataset.paperId;
                if (e.target.checked) {
                    if (!state.synthesis.selectedPapers.includes(id)) {
                        state.synthesis.selectedPapers.push(id);
                    }
                } else {
                    state.synthesis.selectedPapers = state.synthesis.selectedPapers.filter(p => p !== id);
                }
                this.updateGenerateButton();
            }
        });

        this.updateUIForMode();
    },

    async loadPapers() {
        const container = document.getElementById('synthesis-paper-list');
        try {
            const response = await api.getPapers({ limit: 200 });
            const papers = response || [];

            if (!papers.length) {
                container.innerHTML = '<div class="empty-state fluent-py-80 center fluent-py-80"><p class="fluent-text-neutral-l3">No papers in database. Run the pipeline first.</p></div>';
                return;
            }

            container.innerHTML = papers.map(p => `
                <label class="fluent-flex fluent-items-center fluent-gap-30 p-3 fluent-bg-input/50 fluent-border fluent-border fluent-rounded-lg fluent-cursor-pointer fluent-hover:border-accent-default fluent-hover:bg-input fluent-transition-colors">
                    <input type="checkbox" data-paper-id="${p.id}" class="fluent-w-4 fluent-h-4  fluent-rounded-md fluent-border fluent-bg-input" ${state.synthesis.selectedPapers.includes(p.id) ? 'checked' : ''}>
                    <div class="fluent-flex-1 fluent-min-w-0">
                        <fluent-text-h4 class="fluent-font-medium fluent-text-neutral-l1 fluent-overflow-hidden">${this.escapeHtml(p.fluent-text-title}</fluent-text-h4>
                        <div class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-10 fluent-mt-10 fluent-text-caption fluent-text-neutral-l3">
                            ${p.year ? `<span class="fluent-px-20 fluent-py-5 fluent-bg-input fluent-border fluent-border fluent-rounded-md">${p.year}</span>` : ''}
                            ${p.pmid ? `<span class="fluent-px-20 fluent-py-5 fluent-bg-input fluent-border fluent-border fluent-rounded-md">PMID: ${p.pmid}</span>` : ''}
                            <span class="fluent-px-20 fluent-py-5 fluent-bg-accent-light fluent-border fluent-border/20 fluent-rounded-md structure">${p.chain_count} chains</span>
                            ${p.cell_types?.slice(0, 3).map(c => `<span class="fluent-px-20 fluent-py-5 fluent-bg-input fluent-border fluent-border fluent-rounded-md">${this.escapeHtml(c)}</span>`).join('') || ''}
                        </div>
                    </div>
                </label>
            `).join('');
        } catch (err) {
            console.error('[Synthesis] Failed to load papers:', err);
            container.innerHTML = '<div class="empty-state fluent-py-80 center fluent-py-80"><p class="error-dark">Failed to load papers: ' + this.escapeHtml(err.message) + '</p></div>';
        }
    },

    updateUIForMode() {
        const mode = state.synthesis.mode;
        const focusSelectors = document.getElementById('synthesis-focus-selectors');
        const reviewTopic = document.getElementById('synthesis-review-topic');
        const generateLabel = document.getElementById('synthesis-generate-label');

        if (mode === 'comparison') {
            focusSelectors.classList.remove('fluent-hidden');
            reviewTopic.classList.add('fluent-hidden');
            generateLabel.textContent = 'Generate Table';
        } else if (mode === 'contradictions') {
            focusSelectors.classList.remove('fluent-hidden');
            reviewTopic.classList.add('fluent-hidden');
            generateLabel.textContent = 'Detect Contradictions';
        } else {
            focusSelectors.classList.add('fluent-hidden');
            reviewTopic.classList.remove('fluent-hidden');
            generateLabel.textContent = 'Generate Review';
        }
    },

    updateGenerateButton() {
        const btn = document.getElementById('synthesis-generate');
        const countEl = document.getElementById('synthesis-selected-count');
        const count = state.synthesis.selectedPapers.length;

        countEl.textContent = count;
        btn.disabled = count === 0;
    },

    async generate() {
        const mode = state.synthesis.mode;
        const paperIds = state.synthesis.selectedPapers.length > 0 ? state.synthesis.selectedPapers : null;
        const focusChannels = state.synthesis.focusChannels?.length ? state.synthesis.focusChannels : null;
        const focusCytokines = state.synthesis.focusCytokines?.length ? state.synthesis.focusCytokines : null;
        const topic = state.synthesis.topic;

        const statusEl = document.getElementById('synthesis-status');
        const outputEl = document.getElementById('synthesis-output');
        const wordCountEl = document.getElementById('synthesis-word-count');
        const copyBtn = document.getElementById('synthesis-copy');
        const downloadBtn = document.getElementById('synthesis-download');

        statusEl.textContent = 'Generating...';
        statusEl.className = 'fluent-px-20 fluent-py-5 fluent-bg-warning/20 output fluent-rounded-md fluent-text-caption';
        outputEl.innerHTML = '<div class="fluent-flex fluent-items-center fluent-justify-center fluent-h-full"><svg class="fluent-w-8 fluent-h-8 animate-spin accent-default" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg></div>';

        try {
            let result;
            if (mode === 'comparison') {
                result = await api.getComparisonTable(paperIds, focusChannels, focusCytokines);
                state.synthesis.output = result.table_markdown || '';
                state.synthesis.rawOutput = result.table_markdown || '';
            } else if (mode === 'contradictions') {
                result = await api.getContradictions(paperIds, focusChannels, focusCytokines);
                const md = this.formatContradictions(result.contradictions || []);
                state.synthesis.output = md;
                state.synthesis.rawOutput = md;
            } else {
                result = await api.getLiteratureReview(paperIds, topic, null);
                const md = this.formatReview(result.sections || [], topic);
                state.synthesis.output = md;
                state.synthesis.rawOutput = md;
            }

            this.renderOutput();
            wordCountEl.textContent = `${state.synthesis.output.split(/\s+/).filter(Boolean).length} words`;
            statusEl.textContent = 'Done';
            statusEl.className = 'fluent-px-20 fluent-py-5 fluent-bg-success-light text-status-done fluent-rounded-md fluent-text-caption';
            copyBtn.disabled = false;
            downloadBtn.disabled = false;
        } catch (err) {
            console.error('[Synthesis] Generation error:', err);
            outputEl.innerHTML = `<div class="empty-state fluent-py-80 center fluent-py-80"><p class="error-dark">Generation failed: ${this.escapeHtml(err.message)}</p></div>`;
            statusEl.textContent = 'Error';
            statusEl.className = 'fluent-px-20 fluent-py-5 fluent-bg-error error-dark fluent-rounded-md fluent-text-caption';
            copyBtn.disabled = true;
            downloadBtn.disabled = true;
        }
    },

    formatContradictions(contradictions) {
        if (!contradictions.length) {
            return '# Contradiction Analysis\n\nNo contradictions detected across selected papers.';
        }

        let md = '# Contradiction Analysis\n\n';
        contradictions.forEach((c, i) => {
            md += `## ${i + 1}. ${c.description}\n\n`;
            md += `**Channel:** ${c.channel || 'N/A'}  \n`;
            md += `**Cytokine:** ${c.cytokine || 'N/A'}  \n`;
            md += `**Condition:** ${c.condition || 'N/A'}  \n`;
            md += `**Severity:** ${c.severity || 'N/A'}  \n\n`;
            md += `**Details:** ${c.details || 'No details provided'}  \n\n`;
            md += `**Papers Involved:** ${(c.papers_involved || []).join(', ')}  \n\n`;
            md += '---\n\n';
        });
        return md;
    },

    formatReview(sections, topic) {
        if (!sections.length) {
            return `# Literature Review: ${topic}\n\nNo sections generated.`;
        }

        let md = `# Literature Review: ${topic}\n\n`;
        md += `*Generated on ${new Date().toLocaleDateString()}*\n\n`;
        sections.forEach(s => {
            md += `## ${s.title || 'Untitled Section'}\n\n${s.content}\n\n`;
            if (s.citations?.length) {
                md += `**Citations:** ${s.citations.join('; ')}\n\n`;
            }
        });
        return md;
    },

    renderOutput() {
        const outputEl = document.getElementById('synthesis-output');
        if (state.synthesis.showRaw) {
            outputEl.innerHTML = `<pre class="fluent-bg-neutral-d1 fluent-border fluent-border fluent-rounded-lg fluent-p-40 fluent-font-mono fluent-text-caption fluent-overflow-x-auto fluent-whitespace-pre-wrap fluent-flex-wrap">${this.escapeHtml(state.synthesis.rawOutput)}</pre>`;
        } else {
            outputEl.innerHTML = ui.renderMarkdown(state.synthesis.output);
        }
    },

    toggleView() {
        state.synthesis.showRaw = !state.synthesis.showRaw;
        const label = document.getElementById('synthesis-view-label');
        label.textContent = state.synthesis.showRaw ? 'Rendered' : 'Raw';
        this.renderOutput();
    },

    copyOutput() {
        ui.copyToClipboard(state.synthesis.rawOutput, 'Markdown copied to clipboard');
    },

    downloadOutput() {
        const mode = state.synthesis.mode;
        const filename = `synthesis-${mode}-${new Date().toISOString().split('T')[0]}.md`;
        ui.downloadFile(state.synthesis.rawOutput, filename, 'text/markdown');
    },

    toggleSelectAll(select) {
        const checkboxes = document.querySelectorAll('#synthesis-paper-list input[type="checkbox"]');
        checkboxes.forEach(cb => {
            cb.checked = select;
            const id = cb.dataset.paperId;
            if (select) {
                if (!state.synthesis.selectedPapers.includes(id)) {
                    state.synthesis.selectedPapers.push(id);
                }
            } else {
                state.synthesis.selectedPapers = state.synthesis.selectedPapers.filter(p => p !== id);
            }
        });
        this.updateGenerateButton();
    },

    /**
     * Bind autocomplete suggestions to an input field
     */
    bindAutocomplete(input, suggestions) {
        if (!input) return;

        // Create or get existing datalist
        let datalist = document.getElementById(`${input.id}-datalist`);
        if (!datalist) {
            datalist = document.createElement('datalist');
            datalist.id = `${input.id}-datalist`;
            input.parentElement.appendChild(datalist);
        }
        // Safe DOM method instead of innerHTML
        datalist.innerHTML = '';
        suggestions.forEach(s => {
            const option = document.createElement('option');
            option.value = s;
            datalist.appendChild(option);
        });
        input.setAttribute('list', datalist.id);
    },

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },
};

