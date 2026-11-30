/**
 * Application State Management
 * Centralized reactive state with localStorage persistence
 */

export const state = {
    // Pipeline state
    pipeline: {
        running: false,
        progress: 0,
        total: 0,
        currentPaper: null,
        logs: [],
        stats: {
            papers_found: 0,
            papers_processed: 0,
            papers_failed: 0,
            chains_extracted: 0,
            chains_stored: 0,
        },
        error: null,
        abortController: null,
    },

    // Search state
    search: {
        query: '',
        results: [],
        loading: false,
        filters: {
            cellTypes: [],
            diseaseContexts: [],
            channels: [],
            yearFrom: null,
            yearTo: null,
        },
        selectedResult: null,
        searchType: 'papers', // 'papers' or 'chains'
    },

    // Tracer state
    tracer: {
        steps: [],
        availableChannels: ['PIEZO1', 'PIEZO2', 'TRPV4', 'TRPA1', 'TRPM7', 'TRPC1'],
        availableStimuli: ['Fluid Shear', 'Cyclic Strain', 'Static Compression', 'Substrate Stiffness', 'Cell Stretch', 'Osmotic Stress'],
        availableSignals: ['Ca2+ Influx', 'MAPK/ERK', 'PI3K/Akt', 'NF-κB Pathway', 'YAP/TAZ', 'HIF-1α'],
        availableTFs: ['NF-κB', 'AP-1', 'STAT3', 'HIF-1α', 'YAP', 'TAZ', 'RUNX2', 'SOX9'],
        availableCytokines: ['IL-6', 'IL-1β', 'TNF-α', 'IL-8', 'MMP-3', 'MMP-13', 'COX-2', 'PTGS2'],
        presets: [],
        validationCache: new Map(),
    },

    // Synthesis state
    synthesis: {
        mode: 'comparison', // 'comparison', 'contradictions', 'review'
        selectedPapers: [],
        output: '',
        rawOutput: '',
        showRaw: false,
        loading: false,
    },

    // UI state
    ui: {
        theme: 'dark', // 'dark' or 'light'
        textSize: 16,
        reducedMotion: false,
        toastQueue: [],
        activeModal: null,
    },

    // Settings
    settings: {
        apiEndpoint: 'http://127.0.0.1:8000',
        model: '',
        apiKey: '',
        voiceEnabled: true,
        voiceLanguage: 'en-US',
        autoSave: true,
        focusMode: false,
        currentView: 'overview',
    },

    // Subscribers for reactive updates
    subscribers: new Map(),

    // Subscribe to state changes
    subscribe(path, callback) {
        if (!this.subscribers.has(path)) {
            this.subscribers.set(path, new Set());
        }
        this.subscribers.get(path).add(callback);
        return () => this.subscribers.get(path).delete(callback);
    },

    // Notify subscribers
    notify(path) {
        const callbacks = this.subscribers.get(path);
        if (callbacks) {
            callbacks.forEach(cb => cb(this.get(path)));
        }
    },

    // Get nested value by path
    get(path) {
        return path.split('.').reduce((obj, key) => obj?.[key], this);
    },

    // Set nested value by path
    set(path, value) {
        const keys = path.split('.');
        const last = keys.pop();
        const target = keys.reduce((obj, key) => obj[key], this);
        if (target) {
            target[last] = value;
            this.notify(path);
        }
    },

    // Update multiple values
    update(path, partial) {
        const current = this.get(path);
        if (current && typeof current === 'object') {
            this.set(path, { ...current, ...partial });
        }
    },

    // Push to array
    push(path, value) {
        const arr = this.get(path);
        if (Array.isArray(arr)) {
            arr.push(value);
            this.notify(path);
        }
    },

    // Remove from array
    remove(path, predicate) {
        const arr = this.get(path);
        if (Array.isArray(arr)) {
            const idx = arr.findIndex(predicate);
            if (idx >= 0) {
                arr.splice(idx, 1);
                this.notify(path);
            }
        }
    },
};

// Persistence keys
export const STORAGE_KEYS = {
    SETTINGS: 'mechano_settings',
    TRACER_PRESETS: 'mechano_tracer_presets',
    SEARCH_HISTORY: 'mechano_search_history',
    SYNTHESIS_PRESETS: 'mechano_synthesis_presets',
    PIPELINE_LOGS: 'mechano_pipeline_logs',
    UI_STATE: 'mechano_ui_state',
};