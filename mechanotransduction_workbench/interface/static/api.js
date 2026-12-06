/**
 * API Client Module
 * Handles all backend communication with error handling and retries
 * Supports configurable base URL from user settings (OpenAI-compatible endpoint)
 */

import { state } from './state.js';

const DEFAULT_API_BASE = '/api';

function getApiBase() {
    // Use user-configured endpoint from settings, fall back to localhost
    const endpoint = state.settings.apiEndpoint || 'http://127.0.0.1:8000';
    // Ensure every request carries the /api path prefix
    return endpoint.replace(/\/+$/, '') + (endpoint.endsWith('/api') ? '' : '/api');
}

export const api = {
    async init() {
        // Load settings from localStorage
        const saved = localStorage.getItem('mechano_settings');
        if (saved) {
            try {
                const settings = JSON.parse(saved);
                if (settings.apiEndpoint) {
                    state.settings.apiEndpoint = settings.apiEndpoint;
                }
            } catch (e) {
                console.warn('[API] Failed to parse settings:', e);
            }
        }
    },

    async request(endpoint, options = {}) {
        const base = getApiBase();
        const url = `${base}${endpoint}`;
        const config = {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers,
            },
            ...options,
        };

        if (config.body && typeof config.body === 'object') {
            config.body = JSON.stringify(config.body);
        }

        try {
            const response = await fetch(url, config);

            if (!response.ok) {
                const error = await response.json().catch(() => ({ detail: response.statusText }));
                throw new Error(error.detail || `HTTP ${response.status}`);
            }

            const contentType = response.headers.get('content-type');
            if (contentType?.includes('application/json')) {
                return await response.json();
            }
            return await response.text();
        } catch (err) {
            console.error(`[API] ${options.method || 'GET'} ${endpoint} failed:`, err);
            throw err;
        }
    },

    // Settings
    getSettings() {
        return this.request('/settings');
    },

    updateSettings(settings) {
        return this.request('/settings', {
            method: 'POST',
            body: settings,
        });
    },

    // AI model configuration — the server-side provider settings exposed by
    // /api/model/config. This is the source of truth for the AI provider
    // (including MCC detection status and manual entry), distinct from the
    // file-backed /settings store above.
    getModelConfig() {
        return this.request('/model/config');
    },

    updateModelConfig(update) {
        return this.request('/model/config', {
            method: 'POST',
            body: update,
        });
    },

    // Health check
    health() {
        // The server's health route lives at the root, not under /api
        const endpoint = (state.settings.apiEndpoint || 'http://127.0.0.1:8000').replace(/\/+$/, '').replace(/\/api$/, '');
        return fetch(`${endpoint}/health`).then(r => {
            if (!r.ok) throw new Error(r.statusText || `HTTP ${r.status}`);
            return r.json();
        });
    },

    // Papers
    getPapers(params = {}) {
        const query = new URLSearchParams(params).toString();
        return this.request(`/papers?${query}`);
    },

    getPaper(id) {
        return this.request(`/papers/${id}`);
    },

    searchPapers(query, maxResults = 20, source = 'both') {
        return this.request('/papers/search', {
            method: 'POST',
            body: { query, max_results: maxResults, source },
        });
    },

    searchExternal(query, maxResults = 20, source = 'pubmed', dateFrom = null, dateTo = null) {
        return this.request('/papers/search/external', {
            method: 'POST',
            body: { query, max_results: maxResults, source, date_from: dateFrom, date_to: dateTo },
        });
    },

    getStats() {
        return this.request('/papers/stats/summary');
    },

    // Causal Chains
    getChains(params = {}) {
        const query = new URLSearchParams(params).toString();
        return this.request(`/chains?${query}`);
    },

    getChain(id) {
        return this.request(`/chains/${id}`);
    },

    getPaperChains(paperId) {
        return this.request(`/papers/${paperId}/chains`);
    },

    // Vector Search
    searchPapersVector(query, k = 10) {
        return this.request(`/search/papers?query=${encodeURIComponent(query)}&k=${k}`);
    },

    searchChainsVector(query, k = 10) {
        return this.request(`/search/chains?query=${encodeURIComponent(query)}&k=${k}`);
    },

    // Pipeline
    runPipeline(queries = [], maxResults = 50, pdfDir = null) {
        return this.request('/pipeline/run', {
            method: 'POST',
            body: { queries, max_results: maxResults, pdf_dir: pdfDir },
        });
    },

    runPipelineSync(queries = [], maxResults = 50, pdfDir = null) {
        return this.request('/pipeline/run-sync', {
            method: 'POST',
            body: { queries, max_results: maxResults, pdf_dir: pdfDir },
        });
    },

    getPipelineStatus() {
        return this.request('/pipeline/status');
    },

    cancelPipeline() {
        return this.request('/pipeline/cancel', {
            method: 'POST',
        });
    },

    // Stored PRISMA search strings (honors seed data), for one-click loading
    getSearchStrings() {
        return this.request('/pipeline/search-strings');
    },

    // PRISMA 2020 flow counts
    getPrismaFlow() {
        return this.request('/prisma/flow');
    },

    seedPrisma() {
        return this.request('/prisma/seed', { method: 'POST' });
    },

    runPrismaDedup(mainOnly = true) {
        return this.request(`/prisma/dedup?main_only=${mainOnly}`, { method: 'POST' });
    },

    getPrismaFlowDiagram() {
        return this.request('/prisma/flowdiagram');
    },

    exportPrismaFlowDiagram() {
        return this.request('/prisma/flowdiagram/export');
    },

    // Source library
    getSourcesStats() {
        return this.request('/sources/stats');
    },

    exportSources(format = 'apa') {
        return this.request(`/sources/export?format=${format}`);
    },

    getRavenFlaggedSources() {
        return this.request('/sources/raven-flagged');
    },

    // Extraction
    runExtraction(paperIds = [], maxConcurrent = 3, useIntegrityCheck = true) {
        return this.request('/extraction/run', {
            method: 'POST',
            body: { paper_ids: paperIds, max_concurrent: maxConcurrent, use_integrity_check: useIntegrityCheck },
        });
    },

    getExtractionStatus(taskId) {
        return this.request(`/extraction/status/${taskId}`);
    },

    extractSingle(paperId) {
        return this.request('/extraction/single', {
            method: 'POST',
            body: { paper_id: paperId },
        });
    },

    getExtractionTasks() {
        return this.request('/extraction/pipeline/status');
    },

    cancelExtraction(taskId) {
        return this.request(`/extraction/pipeline/${taskId}`, { method: 'DELETE' });
    },

    // Analysis
    getChannelProfiles(filters = {}) {
        return this.request('/analysis/channel-profile', {
            method: 'POST',
            body: filters,
        });
    },

    getPathwayTraces(filters = {}) {
        const query = new URLSearchParams(filters).toString();
        return this.request(`/analysis/pathway-traces?${query}`);
    },

    getNetwork(filters = {}) {
        const query = new URLSearchParams(filters).toString();
        return this.request(`/analysis/network?${query}`);
    },

    getDifferentialExpression(channel, conditionA, conditionB, cellType = null) {
        return this.request('/analysis/differential-expression', {
            method: 'POST',
            body: { channel, condition_a: conditionA, condition_b: conditionB, cell_type: cellType },
        });
    },

    getStimulusResponse(channel, stimulusType = null) {
        const query = new URLSearchParams({ channel, ...(stimulusType && { stimulus_type: stimulusType }) }).toString();
        return this.request(`/analysis/stimulus-response?${query}`);
    },

    getAnalysisStats() {
        return this.request('/analysis/statistics/summary');
    },

    // Visualization
    getChannelExpressionBar(diseaseContext = null, cellType = null) {
        const query = new URLSearchParams({ ...(diseaseContext && { disease_context: diseaseContext }), ...(cellType && { cell_type: cellType }) }).toString();
        return this.request(`/visualization/channel-expression-bar?${query}`);
    },

    getCytokineHeatmap(channel = null, cellType = null) {
        const query = new URLSearchParams({ ...(channel && { channel }), ...(cellType && { cell_type: cellType }) }).toString();
        return this.request(`/visualization/cytokine-heatmap?${query}`);
    },

    getStimulusResponseScatter(channel, cytokine = null) {
        const query = new URLSearchParams({ channel, ...(cytokine && { cytokine }) }).toString();
        return this.request(`/visualization/stimulus-response-scatter?${query}`);
    },

    getPathwaySankey(filters = {}) {
        const query = new URLSearchParams(filters).toString();
        return this.request(`/visualization/pathway-sankey?${query}`);
    },

    getTimeCourse(cytokine, channel = null, cellType = null) {
        const query = new URLSearchParams({ cytokine, ...(channel && { channel }), ...(cellType && { cell_type: cellType }) }).toString();
        return this.request(`/visualization/time-course?${query}`);
    },

    getDifferentialBar(channel, conditionA = 'healthy', conditionB = 'osteoarthritis', cellType = null) {
        const query = new URLSearchParams({ channel, condition_a: conditionA, condition_b: conditionB, ...(cellType && { cell_type: cellType }) }).toString();
        return this.request(`/visualization/differential-bar?${query}`);
    },

    getNetworkCytoscape(filters = {}) {
        const query = new URLSearchParams(filters).toString();
        return this.request(`/visualization/network-cytoscape?${query}`);
    },

    getSummaryCards() {
        return this.request('/visualization/summary-cards');
    },

    // Synthesis
    getComparisonTable(paperIds = null, focusChannels = null, focusCytokines = null) {
        return this.request('/synthesis/comparison-table', {
            method: 'POST',
            body: { paper_ids: paperIds, focus_channels: focusChannels, focus_cytokines: focusCytokines },
        });
    },

    getContradictions(paperIds = null, focusChannels = null, focusCytokines = null) {
        return this.request('/synthesis/contradictions', {
            method: 'POST',
            body: { paper_ids: paperIds, focus_channels: focusChannels, focus_cytokines: focusCytokines },
        });
    },

    getLiteratureReview(paperIds = null, topic = 'Mechanosensitive Ion Channels in Rheumatic Conditions', sections = null) {
        return this.request('/synthesis/literature-review', {
            method: 'POST',
            body: { paper_ids: paperIds, topic, sections },
        });
    },

    exportMarkdown(title, authors, abstract, sections) {
        return this.request('/synthesis/export-markdown', {
            method: 'POST',
            body: { title, authors, abstract, sections },
        });
    },

    // Paper Collection
    collectLiterature(queries = null, maxPerQuery = 15, pdfDirectory = null) {
        return this.request('/papers/collect', {
            method: 'POST',
            body: { queries, max_per_query: maxPerQuery, pdf_directory: pdfDirectory },
        });
    },

    getDefaultQueries() {
        return this.request('/papers/collect/queries');
    },

    deletePaper(paperId) {
        return this.request(`/papers/${paperId}`, { method: 'DELETE' });
    },
};