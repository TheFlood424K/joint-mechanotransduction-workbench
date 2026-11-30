/**
 * Vector Search & Discovery Panel
 * Semantic search for papers and causal chains with filter chips and voice input
 */

import { state } from '../state.js';
import { api } from '../api.js';
import { ui } from '../ui.js';
import { voice } from '../voice.js';

export const search = {
    debounceTimer: null,
    voiceRecognition: null,

    init(app) {
        this.app = app;
    },

    onShow() {
        this.render();
        this.bindEvents();
        this.loadFilters();
    },

    render() {
        const container = document.getElementById('search-content');
        if (!container) return;
        const s = state.search;

        container.innerHTML = `
            <div class="fluent-space-y-60" style="position: fluent-relative; margin-top: 0; padding-top: 0; margin-left: fluent-flex-1; margin-right: fluent-flex-1; max-width: 100%;">
                <!-- Header -->
                <div class="fluent-flex fluent-flex fluent-flex-col fluent-md:flex-row fluent-md:items-end fluent-md:justify-between fluent-gap-40">
                    <div>
                        <fluent-text-h2 class="fluent-text-title fluent-font-bold fluent-text-neutral-l1">Vector Search & Discovery</fluent-text-h2>
                        <p class="fluent-text-neutral-l3 fluent-mt-10">Semantic search across papers and causal chains using sentence-transformers embeddings</p>
                    </div>
                    <div class="fluent-flex fluent-items-center fluent-gap-20">
                        <span id="search-type-badge" class="fluent-inline-flex fluent-items-center fluent-px-30 fluent-py-10 fluent-rounded-full fluent-text-caption fluent-font-medium fluent-bg-input fluent-text-neutral-l1 fluent-border fluent-border">
                            ${s.searchType === 'papers' ? 'Papers' : 'Causal Chains'}
                        </span>
                    </div>
                </div>

                <!-- Search Input -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <div class="fluent-flex fluent-flex fluent-flex-col fluent-md:flex-row fluent-gap-40 fluent-mb-40">
                        <div class="fluent-flex-1">
                            <label class="fluent-block fluent-text-caption fluent-font-medium fluent-text-neutral-l1 fluent-mb-20">Search Query</label>
                            <div class="fluent-relative">
                                <div class="fluent-relative">
                                    <input
                                        type="text"
                                        id="search-input"
                                        placeholder="Type or speak: e.g. PIEZO1 fluid shear stress IL-6 synovial fibroblasts..."
                                        class="fluent-w-full fluent-px-40 fluent-py-30 fluent-pr-140 fluent-bg-input fluent-border fluent-border fluent-rounded-lg fluent-text-neutral-l1 placeholder-slate-500 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus-ring-1 fluent-focus:ring-1"
                                        value="${this.escapeHtml(s.query)}"
                                        aria-label="Search query"
                                        list="search-suggestions-datalist"
                                    />
                                    <datalist id="search-suggestions-datalist">
                                        <option value="PIEZO1 fluid shear stress IL-6 synovial fibroblasts">
                                        <option value="TRPV4 cyclic strain MMP-13 chondrocytes">
                                        <option value="PIEZO2 static compression YAP/TAZ COX-2">
                                        <option value="NF-κB pathway IL-1β TNF-α macrophages">
                                        <option value="mechanosensitive ion channels osteoarthritis">
                                        <option value="rheumatoid arthritis synovial fibroblasts PIEZO1">
                                        <option value="Ca2+ influx MAPK/ERK pathway chondrocytes">
                                        <option value="substrate stiffness YAP/TAZ osteoblasts">
                                        <option value="osmotic stress TRPV4 IL-6 inflammation">
                                    </datalist>
                                    <button
                                        id="search-voice-btn"
                                        class="voice-input-btn fluent-absolute right-3 top-1/2 -translate-y-1/2 p-2 fluent-text-neutral-l3 fluent-hover:bg-accent-default fluent-transition-colors"
                                        aria-label="Voice input"
                                        ${!state.settings.voiceEnabled ? 'disabled' : ''}
                                        fluent-text-title="${!state.settings.voiceEnabled ? 'Voice input not supported in this browser' : 'Voice input'}"
                                    >
                                        <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"/></svg>
                                    </button>
                                </div>
                            </div>
                            <div id="search-suggestions" class="fluent-mt-20 fluent-flex fluent-flex fluent-flex-wrap fluent-gap-20"></div>
                        </div>
                        <div class="fluent-flex fluent-items-end fluent-gap-20">
                            <select id="search-type" class="fluent-px-40 fluent-py-30 fluent-bg-input fluent-border fluent-border fluent-rounded-lg fluent-text-neutral-l1 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus-ring-1 fluent-focus:ring-1">
                                <option value="papers" ${s.searchType === 'papers' ? 'selected' : ''}>Papers</option>
                                <option value="chains" ${s.searchType === 'chains' ? 'selected' : ''}>Causal Chains</option>
                            </select>
                            <button id="search-btn" class="fluent-px-60 fluent-py-30 fluent-bg-accent-default fluent-hover:bg-accent-default fluent-text-neutral-l1 fluent-font-semibold fluent-rounded-lg fluent-transition-colors fluent-flex fluent-items-center fluent-gap-20" disabled>
                                <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
                                <span>Search</span>
                            </button>
                            <p id="search-helper-text" class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10 center">Type a query to enable search</p>
                        </div>
                    </div>

                    <!-- Filter Chips -->
                    <div class="fluent-border-t fluent-border fluent-pt-40">
                        <label class="fluent-block fluent-text-caption fluent-font-medium fluent-text-neutral-l1 fluent-mb-20">Filters</label>
                        <div id="search-filters" class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-20"></div>
                    </div>
                </div>

                <!-- Results -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1">Results</fluent-text-h3>
                        <div class="fluent-flex fluent-items-center fluent-gap-30 fluent-text-caption fluent-text-neutral-l3">
                            <span id="search-result-count">0 results</span>
                            <span id="search-loading" class="fluent-hidden animate-spin accent-default">Searching...</span>
                        </div>
                    </div>

                    <div id="search-results" class="fluent-space-y-30 fluent-min-h-[300px]">
                        <div class="empty-state fluent-py-80 center" id="search-empty-state fluent-py-80 center">
                            <svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
                            <fluent-text-h3>No results yet</fluent-text-h3>
                            <p class="fluent-text-caption">Enter a query above to search papers or causal chains</p>
                        </div>
                    </div>
                </div>

                <!-- Search Presets -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1">Search Presets</fluent-text-h3>
                    </div>
                    <div id="search-presets" class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-20"></div>
                </div>

                <!-- Saved Searches -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1">Recent Searches</fluent-text-h3>
                        <button id="search-clear-history" class="fluent-px-30 fluent-py-10 fluent-text-caption fluent-bg-input fluent-hover:bg-input fluent-text-neutral-l1 fluent-rounded-md fluent-transition-colors">Clear History</button>
                    </div>
                    <div id="search-history" class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-20"></div>
                </div>
            </div>
        `;

        // Re-bind events after innerHTML replacement
        this.bindEvents();
    },

    bindEvents() {
        const input = document.getElementById('search-input');
        const searchBtn = document.getElementById('search-btn');
        const typeSelect = document.getElementById('search-type');
        const clearHistory = document.getElementById('search-clear-history');

        // Initialize voice input
        voice.bindExisting(input, '#search-voice-btn', {
            onResult: (transcript) => {
                state.search.query = transcript;
                this.doSearch();
            }
        });

        // Add autocomplete datalist for search input
        this.bindAutocomplete(input, [
            'PIEZO1', 'PIEZO2', 'TRPV4', 'TRPA1', 'TRPM7', 'TRPC1', 'TRPM3', 'TRPP2',
            'Fluid Shear', 'Cyclic Strain', 'Static Compression', 'Substrate Stiffness', 'Cell Stretch', 'Osmotic Stress',
            'Ca2+ Influx', 'MAPK/ERK', 'PI3K/Akt', 'NF-κB Pathway', 'YAP/TAZ', 'HIF-1α',
            'NF-κB', 'AP-1', 'STAT3', 'HIF-1α', 'YAP', 'TAZ', 'RUNX2', 'SOX9',
            'IL-6', 'IL-1β', 'TNF-α', 'IL-8', 'MMP-3', 'MMP-13', 'COX-2', 'PTGS2', 'IL-10', 'IL-17', 'TGF-β',
            'Synovial Fibroblast', 'Chondrocyte', 'Osteoblast', 'Macrophage', 'T Cell', 'Endothelial'
        ]);

        // Debounced search on input
        input.addEventListener('input', (e) => {
            state.search.query = e.target.value;
            searchBtn.disabled = !e.target.value.trim();
            const helper = document.getElementById('search-helper-text');
            if (helper) helper.textContent = searchBtn.disabled ? 'Type a query to enable search' : 'Press Enter or click Search';
            this.updateSuggestions(e.target.value);
        });

        input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.doSearch();
            }
        });

        searchBtn.addEventListener('click', () => this.doSearch());

        typeSelect.addEventListener('change', (e) => {
            state.search.searchType = e.target.value;
            document.getElementById('search-type-badge').textContent = e.target.value === 'papers' ? 'Papers' : 'Causal Chains';
            this.doSearch();
        });

        clearHistory.addEventListener('click', () => this.clearHistory());

        // Render filter chips
        this.renderFilters();

        // Render search presets
        this.renderPresets();
    },

    renderPresets() {
        const container = document.getElementById('search-presets');
        if (!container) return;

        const presets = [
            { label: 'PIEZO1 + Fluid Shear', query: 'PIEZO1 fluid shear stress IL-6 synovial fibroblasts' },
            { label: 'TRPV4 + Cyclic Strain', query: 'TRPV4 cyclic strain MMP-13 chondrocytes' },
            { label: 'PIEZO2 + Compression', query: 'PIEZO2 static compression YAP/TAZ COX-2' },
            { label: 'NF-κB Pathway', query: 'NF-κB pathway IL-1β TNF-α macrophages' },
            { label: 'Mechanosensitive Channels OA', query: 'mechanosensitive ion channels osteoarthritis' },
            { label: 'RA + Synovial Fibroblasts', query: 'rheumatoid arthritis synovial fibroblasts PIEZO1' },
            { label: 'Ca2+ + MAPK/ERK', query: 'Ca2+ influx MAPK/ERK pathway chondrocytes' },
            { label: 'Substrate Stiffness + YAP', query: 'substrate stiffness YAP/TAZ osteoblasts' },
            { label: 'Osmotic Stress + TRPV4', query: 'osmotic stress TRPV4 IL-6 inflammation' },
        ];

        container.innerHTML = presets.map(p => `
            <button class="preset-chip fluent-px-30 fluent-py-15 fluent-bg-input fluent-border fluent-border fluent-rounded-full fluent-text-caption fluent-text-neutral-l1 fluent-hover:bg-input fluent-hover:border-accent-default fluent-hover:bg-accent-default fluent-transition-colors" data-query="${this.escapeHtml(p.query)}">${this.escapeHtml(p.label)}</button>
        `).join('');

        container.querySelectorAll('.preset-chip').forEach(btn => {
            btn.addEventListener('click', () => {
                document.getElementById('search-input').value = btn.dataset.query;
                state.search.query = btn.dataset.query;
                this.doSearch();
            });
        });
    },

    /**
     * Bind autocomplete suggestions to an input field using datalist
     */
    bindAutocomplete(input, suggestions) {
        if (!input) return;

        let datalist = document.getElementById(`${input.id}-datalist`);
        if (!datalist) {
            datalist = document.createElement('datalist');
            datalist.id = `${input.id}-datalist`;
            input.parentElement.appendChild(datalist);
        }
        datalist.innerHTML = '';
        suggestions.forEach(s => {
            const option = document.createElement('option');
            option.value = s;
            datalist.appendChild(option);
        });
        input.setAttribute('list', datalist.id);
    },

    updateSuggestions(query) {
        const container = document.getElementById('search-suggestions');
        if (!query.trim() || query.length < 2) {
            container.innerHTML = '';
            return;
        }

        // Biomedical term suggestions
        const suggestions = [
            'PIEZO1', 'PIEZO2', 'TRPV4', 'TRPA1', 'TRPM7', 'TRPC1',
            'Fluid Shear', 'Cyclic Strain', 'Static Compression', 'Substrate Stiffness',
            'Ca2+ Influx', 'MAPK/ERK', 'PI3K/Akt', 'NF-κB Pathway', 'YAP/TAZ', 'HIF-1α',
            'NF-κB', 'AP-1', 'STAT3', 'HIF-1α', 'YAP', 'TAZ', 'RUNX2', 'SOX9',
            'IL-6', 'IL-1β', 'TNF-α', 'IL-8', 'MMP-3', 'MMP-13', 'COX-2', 'PTGS2',
            'Synovial Fibroblast', 'Chondrocyte', 'Osteoblast', 'Macrophage'
        ];

        const matches = suggestions.filter(s =>
            s.toLowerCase().includes(query.toLowerCase())
        ).slice(0, 8);

        if (matches.length > 0) {
            container.innerHTML = matches.map(s => `
                <button class="suggestion-chip fluent-px-30 fluent-py-10 fluent-bg-input fluent-border fluent-border fluent-rounded-full fluent-text-caption fluent-text-neutral-l1 fluent-hover:bg-input fluent-hover:border-accent-default fluent-hover:bg-accent-default fluent-transition-colors" data-suggestion="${this.escapeHtml(s)}">${this.escapeHtml(s)}</button>
            `).join('');

            container.querySelectorAll('.suggestion-chip').forEach(btn => {
                btn.addEventListener('click', () => {
                    input.value = btn.dataset.suggestion;
                    state.search.query = btn.dataset.suggestion;
                    this.doSearch();
                });
            });
        } else {
            container.innerHTML = '';
        }
    },

    async doSearch() {
        const query = state.search.query.trim();
        if (!query) return;

        const loadingEl = document.getElementById('search-loading');
        const resultsEl = document.getElementById('search-results');
        const countEl = document.getElementById('search-result-count');
        const emptyState = document.getElementById('search-empty-state fluent-py-80 center');

        loadingEl.classList.remove('fluent-hidden');
        resultsEl.innerHTML = '';
        emptyState.classList.add('fluent-hidden');

        try {
            let results;
            if (state.search.searchType === 'papers') {
                results = await api.searchPapersVector(query, 20);
            } else {
                results = await api.searchChainsVector(query, 20);
            }

            this.renderResults(results.results || []);
            countEl.textContent = `${results.results?.length || 0} results`;

            // Save to history
            this.saveToHistory(query);
        } catch (err) {
            console.error('[Search] Error:', err);
            ui.showToast('Search failed: ' + err.message, 'error');
            countEl.textContent = 'Error';
        } finally {
            loadingEl.classList.add('fluent-hidden');
        }
    },

    renderResults(results) {
        const container = document.getElementById('search-results');
        const emptyState = document.getElementById('search-empty-state fluent-py-80 center');

        if (!results.length) {
            emptyState.classList.remove('fluent-hidden');
            return;
        }

        emptyState.classList.add('fluent-hidden');

        container.innerHTML = results.map((r, i) => {
            const isPaper = state.search.searchType === 'papers';
            const badge1 = isPaper ? (r.year || 'Unknown year') : (r.stimulus || 'Unknown stimulus');
            const badge2 = isPaper ? (r.pmid ? `PMID: ${r.pmid}` : 'No PMID') : (r.channels?.join(', ') || 'No channels');
            const badge3 = isPaper ? '' : (r.cytokines?.join(', ') || 'No cytokines');

            return `
                <div class="search-result card-hover fluent-bg-input/50 fluent-border fluent-border fluent-rounded-lg p-4 fluent-cursor-pointer fluent-transition-colors" data-index="${i}" tabindex="0" role="button" aria-label="${isPaper ? 'Paper' : 'Chain'} result ${i + 1}">
                    <div class="fluent-flex fluent-items-start fluent-gap-40">
                        <div class="fluent-flex fluent-shrink-0 fluent-w-10 fluent-h-10 fluent-rounded-lg fluent-bg-accent-light fluent-border fluent-border-accent-default/20 fluent-flex fluent-items-center fluent-justify-center">
                            <svg class="fluent-w-5 fluent-h-5 accent-default" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="${isPaper ? 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' : 'M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z'}"/></svg>
                        </div>
                        <div class="fluent-flex-1 fluent-min-w-0">
                            <fluent-text-h4 class="fluent-font-medium fluent-text-neutral-l1 fluent-overflow-hidden">${this.escapeHtml(isPaper ? r.fluent-text-title : r.stimulus)}</fluent-text-h4>
                            <div class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-20 fluent-mt-20">
                                <span class="fluent-px-20 fluent-py-5 fluent-bg-input fluent-border fluent-border fluent-rounded-md fluent-text-caption fluent-text-neutral-l1">${this.escapeHtml(badge1)}</span>
                                <span class="fluent-px-20 fluent-py-5 fluent-bg-input fluent-border fluent-border fluent-rounded-md fluent-text-caption fluent-text-neutral-l1">${this.escapeHtml(badge2)}</span>
                                ${badge3 ? `<span class="fluent-px-20 fluent-py-5 fluent-bg-accent-light fluent-border fluent-border/20 fluent-rounded-md fluent-text-caption structure">${this.escapeHtml(badge3)}</span>` : ''}
                                ${r.similarity ? `<span class="fluent-px-20 fluent-py-5 fluent-bg-accent-light fluent-border fluent-border-accent-default/20 fluent-rounded-md fluent-text-caption accent-default">${(r.similarity * 100).toFixed(0)}% match</span>` : ''}
                            </div>
                        </div>
                        <button class="search-result-view fluent-px-30 fluent-py-10 fluent-text-caption fluent-bg-input fluent-hover:bg-input fluent-text-neutral-l1 fluent-rounded-md fluent-transition-colors" data-id="${r.id}">View</button>
                    </div>
                </div>
            `;
        }).join('');

        // Bind result clicks
        container.querySelectorAll('.search-result').forEach(el => {
            const idx = parseInt(el.dataset.index);
            const result = results[idx];
            const handleClick = () => this.viewResult(result);

            el.addEventListener('click', handleClick);
            el.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    handleClick();
                }
            });
        });

        container.querySelectorAll('.search-result-view').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const id = btn.dataset.id;
                const result = results.find(r => r.id === id);
                if (result) this.viewResult(result);
            });
        });
    },

    viewResult(result) {
        const isPaper = state.search.searchType === 'papers';
        if (isPaper) {
            // Navigate to paper detail - could open modal or navigate
            ui.showToast(`Opening paper: ${result.fluent-text-title}`, 'info');
        } else {
            ui.showToast(`Opening chain: ${result.stimulus}`, 'info');
        }
    },

    saveToHistory(query) {
        const history = state.search.history || [];
        // Remove duplicates
        const filtered = history.filter(h => h !== query);
        filtered.unshift(query);
        state.search.history = filtered.slice(0, 20);
        this.renderHistory();
        // Persist to localStorage
        storage.set('mechano_search_history', state.search.history);
    },

    renderHistory() {
        const container = document.getElementById('search-history');
        const history = state.search.history || [];

        if (!history.length) {
            container.innerHTML = '<span class="fluent-text-neutral-l3 fluent-text-caption">No recent searches</span>';
            return;
        }

        container.innerHTML = history.slice(0, 10).map(q => `
            <button class="history-chip fluent-px-30 fluent-py-15 fluent-bg-input fluent-border fluent-border fluent-rounded-full fluent-text-caption fluent-text-neutral-l1 fluent-hover:bg-input fluent-hover:border-accent-default fluent-hover:bg-accent-default fluent-transition-colors" data-query="${this.escapeHtml(q)}">${this.escapeHtml(q)}</button>
        `).join('');

        container.querySelectorAll('.history-chip').forEach(btn => {
            btn.addEventListener('click', () => {
                document.getElementById('search-input').value = btn.dataset.query;
                state.search.query = btn.dataset.query;
                this.doSearch();
            });
        });
    },

    clearHistory() {
        state.search.history = [];
        this.renderHistory();
        storage.set('mechano_search_history', []);
        ui.showToast('Search history cleared', 'info');
    },

    loadFilters() {
        // Could load available filters from API
        this.renderFilters();
    },

    renderFilters() {
        const container = document.getElementById('search-filters');
        const filters = state.search.filters;

        const filterGroups = [
            { key: 'cellTypes', label: 'Cell Type', options: ['Synovial Fibroblast', 'Chondrocyte', 'Osteoblast', 'Macrophage', 'T Cell', 'Endothelial'] },
            { key: 'diseaseContexts', label: 'Disease', options: ['Osteoarthritis', 'Rheumatoid Arthritis', 'Healthy', 'Post-Traumatic OA', 'Inflammatory'] },
            { key: 'channels', label: 'Channel', options: ['PIEZO1', 'PIEZO2', 'TRPV4', 'TRPA1', 'TRPM7', 'TRPC1'] },
        ];

        container.innerHTML = filterGroups.map(group => `
            <div class="filter-group">
                <span class="fluent-text-caption fluent-text-neutral-l3 fluent-mr-20">${group.label}:</span>
                <div class="fluent-inline-flex fluent-flex fluent-flex-wrap fluent-gap-10">
                    ${group.options.map(opt => {
                        const active = filters[group.key]?.includes(opt);
                        return `<button class="filter-chip fluent-px-30 fluent-py-10 fluent-rounded-full fluent-text-caption fluent-transition-colors ${active ? 'fluent-bg-accent-light fluent-border-accent-default accent-default' : 'fluent-bg-input fluent-border fluent-text-neutral-l1 fluent-hover:bg-input'} fluent-border" data-filter="${group.key}" data-value="${this.escapeHtml(opt)}">${this.escapeHtml(opt)}</button>`;
                    }).join('')}
                </div>
            </div>
        `).join('');

        container.querySelectorAll('.filter-chip').forEach(btn => {
            btn.addEventListener('click', () => {
                const key = btn.dataset.filter;
                const value = btn.dataset.value;
                const filters = state.search.filters;
                if (!filters[key]) filters[key] = [];
                const idx = filters[key].indexOf(value);
                if (idx >= 0) {
                    filters[key].splice(idx, 1);
                } else {
                    filters[key].push(value);
                }
                this.renderFilters();
                // Re-search with filters
                if (state.search.query) this.doSearch();
            });
        });
    },

    focus() {
        document.getElementById('search-input')?.focus();
    },

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },
};

