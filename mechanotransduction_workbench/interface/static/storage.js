/**
 * Storage Module
 * Handles localStorage persistence for all app state
 */

import { state, STORAGE_KEYS } from './state.js';

export const storage = {
    async load() {
        try {
            // Load settings
            const settings = localStorage.getItem(STORAGE_KEYS.SETTINGS);
            if (settings) {
                const parsed = JSON.parse(settings);
                Object.assign(state.settings, parsed);
                // Apply theme
                document.documentElement.setAttribute('data-theme', state.settings.theme);
                // Apply text size
                document.documentElement.style.fontSize = `${state.settings.textSize}px`;
                // Apply reduced motion
                if (state.settings.reducedMotion) {
                    document.documentElement.classList.add('reduce-motion');
                }
            }

            // Load tracer presets
            const presets = localStorage.getItem(STORAGE_KEYS.TRACER_PRESETS);
            if (presets) {
                state.tracer.presets = JSON.parse(presets);
            }

            // Load search history
            const history = localStorage.getItem(STORAGE_KEYS.SEARCH_HISTORY);
            if (history) {
                state.search.history = JSON.parse(history);
            }

            // Load synthesis presets
            const synthPresets = localStorage.getItem(STORAGE_KEYS.SYNTHESIS_PRESETS);
            if (synthPresets) {
                state.synthesis.presets = JSON.parse(synthPresets);
            }

            // Load UI state
            const uiState = localStorage.getItem(STORAGE_KEYS.UI_STATE);
            if (uiState) {
                const parsed = JSON.parse(uiState);
                state.ui.textSize = parsed.textSize || 16;
                state.ui.reducedMotion = parsed.reducedMotion || false;
                state.settings.focusMode = parsed.focusMode || false;
                state.currentView = parsed.currentView || 'overview';
            }

            // Apply focus mode if saved
            if (state.settings.focusMode) {
                document.body.classList.add('focus-mode');
            }

            console.log('[Storage] State loaded');
        } catch (err) {
            console.error('[Storage] Failed to load:', err);
        }
    },

    save() {
        try {
            // Save settings
            localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(state.settings));

            // Save tracer presets
            localStorage.setItem(STORAGE_KEYS.TRACER_PRESETS, JSON.stringify(state.tracer.presets));

            // Save search history (keep last 50)
            const history = (state.search.history || []).slice(-50);
            localStorage.setItem(STORAGE_KEYS.SEARCH_HISTORY, JSON.stringify(history));

            // Save synthesis presets
            localStorage.setItem(STORAGE_KEYS.SYNTHESIS_PRESETS, JSON.stringify(state.synthesis.presets || []));

            // Save UI state
            localStorage.setItem(STORAGE_KEYS.UI_STATE, JSON.stringify({
                textSize: state.ui.textSize,
                reducedMotion: state.ui.reducedMotion,
                focusMode: state.settings.focusMode,
                currentView: state.currentView,
            }));

            console.log('[Storage] State saved');
        } catch (err) {
            console.error('[Storage] Failed to save:', err);
        }
    },

    get(key) {
        try {
            const item = localStorage.getItem(key);
            return item ? JSON.parse(item) : null;
        } catch {
            return null;
        }
    },

    set(key, value) {
        try {
            localStorage.setItem(key, JSON.stringify(value));
        } catch (err) {
            console.error('[Storage] Failed to set:', err);
        }
    },

    remove(key) {
        localStorage.removeItem(key);
    },

    clear() {
        Object.values(STORAGE_KEYS).forEach(key => localStorage.removeItem(key));
    },

    // Export all data as JSON
    exportAll() {
        const data = {};
        Object.entries(STORAGE_KEYS).forEach(([name, key]) => {
            data[name] = this.get(key);
        });
        return data;
    },

    // Import data from JSON
    importAll(data) {
        Object.entries(data).forEach(([name, value]) => {
            const key = STORAGE_KEYS[name];
            if (key && value !== undefined) {
                this.set(key, value);
            }
        });
        this.load();
    },
};