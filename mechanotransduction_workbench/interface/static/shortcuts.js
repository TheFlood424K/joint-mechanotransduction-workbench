/**
 * Keyboard Shortcuts Module
 * Global keyboard shortcuts and command palette
 */

import { state } from './state.js';

export const shortcuts = {
    init(app) {
        this.app = app;
        this.bindGlobalShortcuts();
    },

    bindGlobalShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Don't trigger shortcuts when typing in inputs
            const target = e.target;
            const isInput = target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT' || target.isContentEditable;
            if (isInput && !(e.metaKey || e.ctrlKey)) return;

            // Command palette: Ctrl/Cmd + K
            if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
                e.preventDefault();
                this.app.openCommandPalette?.();
                return;
            }

            // Escape closes modals/palette
            if (e.key === 'Escape') {
                this.app.closeCommandPalette?.();
                // Close modal via dynamic import
                import('./ui.js').then(m => m.ui?.closeModal?.());
                return;
            }

            // Number keys 1-5 for panel switching (when not in input)
            if (!isInput && e.key >= '1' && e.key <= '5') {
                const views = ['overview', 'pipeline', 'search', 'tracer', 'synthesis'];
                const idx = parseInt(e.key) - 1;
                if (views[idx]) {
                    this.app.showView(views[idx]);
                }
                return;
            }

            // Single-key shortcuts (when not in input)
            if (!isInput) {
                switch (e.key.toLowerCase()) {
                    case 's':
                        this.app.showView('settings');
                        break;
                    case '/':
                        // Focus search input in search panel
                        if (this.app.currentView === 'search') {
                            const searchInput = document.getElementById('search-input');
                            searchInput?.focus();
                        }
                        break;
                    case 'r':
                        // Run pipeline
                        if (this.app.currentView === 'pipeline') {
                            import('./panels/pipeline.js').then(m => m.pipeline?.run?.());
                        }
                        break;
                    case 'c':
                        import('./ui.js').then(m => m.ui?.copyOutput?.());
                        break;
                    case 'f':
                        this.app.toggleFocusMode?.();
                        break;
                    case 't':
                        // Toggle theme (dark/light)
                        const currentTheme = state.ui.theme;
                        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
                        state.set('ui.theme', newTheme);
                        // Update DOM immediately
                        document.documentElement.setAttribute('data-theme', newTheme);
                        break;
                    case 'v':
                        // Focus first voice input in current view
                        this.focusFirstVoiceInput();
                        break;
                    case 'n':
                        // Add new step in tracer
                        if (this.app.currentView === 'tracer') {
                            import('./panels/tracer.js').then(m => m.tracer?.addStep?.());
                        }
                        break;
                    case 'g':
                        // Generate in synthesis
                        if (this.app.currentView === 'synthesis') {
                            import('./panels/synthesis.js').then(m => m.synthesis?.generate?.());
                        }
                        break;
                    case 'x':
                        // Clear/reset current panel
                        this.clearCurrentPanel();
                        break;
                    case 'c':
                        // Clear search input when Shift+C is pressed in search panel
                        if (!e.shiftKey) {
                            import('./ui.js').then(m => m.ui?.copyOutput?.());
                        } else if (this.app.currentView === 'search') {
                            const searchInput = document.getElementById('search-input');
                            if (searchInput) {
                                searchInput.value = '';
                                searchInput.dispatchEvent(new Event('input'));
                                state.search.query = '';
                                ui.showToast('Search cleared', 'info');
                            }
                        }
                        break;
                }
            }
        });
    },

    focusFirstVoiceInput() {
        const voiceBtn = document.querySelector('.voice-input-btn:not([aria-disabled="true"])');
        if (voiceBtn) {
            voiceBtn.click();
        }
    },

    clearCurrentPanel() {
        const { currentView } = this.app;
        switch (currentView) {
            case 'pipeline':
                import('./panels/pipeline.js').then(m => m.pipeline?.reset?.());
                break;
            case 'search':
                const searchInput = document.getElementById('search-input');
                if (searchInput) {
                    searchInput.value = '';
                    searchInput.dispatchEvent(new Event('input'));
                }
                break;
            case 'tracer':
                import('./panels/tracer.js').then(m => {
                    if (m.tracer) {
                        state.tracer.steps = [];
                        m.tracer.render();
                    }
                });
                break;
            case 'synthesis':
                import('./panels/synthesis.js').then(m => {
                    if (m.synthesis) {
                        state.synthesis.selectedPapers = [];
                        m.synthesis.updateGenerateButton();
                    }
                });
                break;
        }
    },

    // Get all commands for command palette
    getCommands(app) {
        return [
            // Navigation
            { key: '1', label: 'Timeline & Progress', action: () => app.showView('overview') },
            { key: '2', label: 'Pipeline Controller', action: () => app.showView('pipeline') },
            { key: '3', label: 'Vector Search & Discovery', action: () => app.showView('search') },
            { key: '4', label: 'Causal Chain Tracer', action: () => app.showView('tracer') },
            { key: '5', label: 'Synthesis Workbench', action: () => app.showView('synthesis') },
            { key: 'S', label: 'Open Settings', action: () => app.showView('settings') },

            // Search & Input
            { key: '/', label: 'Focus Search', action: () => {
                const input = document.getElementById('search-input');
                input?.focus();
            }},
            { key: 'V', label: 'Start Voice Input', action: () => this.focusFirstVoiceInput() },
            { key: 'T', label: 'Toggle Theme', action: () => {
                const currentTheme = state.ui.theme;
                const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
                state.set('ui.theme', newTheme);
                document.documentElement.setAttribute('data-theme', newTheme);
            }},

            // Pipeline
            { key: 'R', label: 'Run Pipeline', action: () => {
                import('./panels/pipeline.js').then(m => m.pipeline?.run?.());
            }},

            // Tracer
            { key: 'N', label: 'Add Tracer Step', action: () => {
                import('./panels/tracer.js').then(m => m.tracer?.addStep?.());
            }},
            { key: 'Shift+N', label: 'Validate All Steps', action: () => {
                import('./panels/tracer.js').then(m => m.tracer?.validateAll?.());
            }},
            { key: 'Shift+C', label: 'Clear Search', action: () => {
                if (this.app.currentView === 'search') {
                    const searchInput = document.getElementById('search-input');
                    if (searchInput) {
                        searchInput.value = '';
                        searchInput.dispatchEvent(new Event('input'));
                        state.search.query = '';
                    }
                }
            }},

            // Synthesis
            { key: 'G', label: 'Generate Output', action: () => {
                import('./panels/synthesis.js').then(m => m.synthesis?.generate?.());
            }},

            // General
            { key: 'C', label: 'Copy Current Output', action: () => {
                import('./ui.js').then(m => m.ui?.copyOutput?.());
            }},
            { key: 'F', label: 'Toggle Focus Mode', action: () => app.toggleFocusMode?.() },
            { key: 'Escape', label: 'Close Palette/Modals', action: () => {
                app.closeCommandPalette?.();
                import('./ui.js').then(m => m.ui?.closeModal?.());
            }},
        ];
    },
};