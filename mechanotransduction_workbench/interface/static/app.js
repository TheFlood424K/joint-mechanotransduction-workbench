console.log("[App] Module loaded");
/**
 * Mechanotransduction Workbench - Main Application
 * Vanilla ES Module, no build step required
 * Accessibility: Voice input, keyboard shortcuts, focus mode, autosave, ARIA
 */

import { state } from './state.js';
import { api } from './api.js';
import { ui } from './ui.js';
import { pipeline } from './panels/pipeline.js';
import { search } from './panels/search.js';
import { tracer } from './panels/tracer.js';
import { synthesis } from './panels/synthesis.js';
import { overview } from './panels/overview.js';
import { shortcuts } from './shortcuts.js';
import { storage } from './storage.js';

console.log("[App] Overview module imported:", overview);

// Global app state
const App = {
    currentView: 'overview',
    focusMode: false,
    commandPaletteOpen: false,
    initialized: false,

    async init() {
        console.log("[App] init called at", new Date().toISOString());
        if (this.initialized) return;
        this.initialized = true;

        // Load saved state
        await storage.load();

        // Initialize modules
        await api.init();
        ui.init();
        shortcuts.init(this);
        pipeline.init(this);
        search.init(this);
        tracer.init(this);
        synthesis.init(this);
        overview.init(this);

        // Set up view switching
        this.setupNavigation();

        // Set up command palette
        this.setupCommandPalette();

        // Set up focus mode toggle
        this.setupFocusMode();

        // Check API health
        this.checkHealth();

        // Start auto-save
        this.startAutoSave();

        // Load initial view (handles URL hash if present)
        console.log('[App] window.location.hash:', window.location.hash);
        const initialView = window.location.hash.slice(1) || 'overview';
        console.log("[App] Calling showView with:", initialView);
        this.showView(initialView);

        // Ensure overview renders immediately (fix for ES module timing)
        if (initialView === 'overview') {
            console.log('[App] Scheduling overview.onShow()');
            setTimeout(() => {
                console.log('[App] Timeout fired, calling overview.onShow()');
                overview.onShow();
            }, 50);

            // Force immediate render as well
            console.log('[App] Forcing immediate overview.render()');
            try {
                await overview.render();
                console.log('[App] overview.render() succeeded');
            } catch (err) {
                console.error('[App] overview.render() failed:', err);
            }

            // Also try again after a delay to catch any timing issues
            setTimeout(async () => {
                console.log('[App] Second overview.render() attempt');
                try {
                    await overview.render();
                    console.log('[App] Second overview.render() succeeded');
                } catch (err) {
                    console.error('[App] Second overview.render() failed:', err);
                }
            }, 200);

            // Force render after DOM is definitely ready
            if (document.readyState === 'loading') {
                document.addEventListener('DOMContentLoaded', () => {
                    console.log('[App] DOMContentLoaded in init, calling overview.render()');
                    setTimeout(() => overview.render(), 50);
                });
            } else {
                console.log('[App] DOM already ready, scheduling extra render');
                setTimeout(() => overview.render(), 100);
            }
        }

        // Ensure all views render properly on DOM ready
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => {
                console.log('[App] DOMContentLoaded after init, calling onViewChange for:', this.currentView);
                this.onViewChange(this.currentView);
            });
        } else {
            console.log('[App] DOM already ready, calling onViewChange for:', this.currentView);
            this.onViewChange(this.currentView);
        }

        console.log('[App] Initialized at', new Date().toISOString());
    },

    setupNavigation() {
        document.querySelectorAll('.nav-btn').forEach(btn => {
            btn.addEventListener('click', () => this.showView(btn.dataset.view));
        });
    },

    showView(viewName) {
        console.log("[App] showView called for:", viewName);
        this.currentView = viewName;
        console.log("[App] showView called for:", viewName, "target exists:", !!document.querySelector(`[data-view-content="${viewName}"]`));

        // Update nav buttons
        document.querySelectorAll('.nav-btn').forEach(btn => {
            const active = btn.dataset.view === viewName;
            btn.classList.toggle('fluent-text-neutral-l1', active);
            btn.classList.toggle('fluent-text-neutral-l4', !active);
            btn.setAttribute('aria-current', active ? 'page' : 'false');
        });

        // Hide all views
        document.querySelectorAll('[data-view-content]').forEach(el => {
            el.classList.add('view-hidden');
            el.classList.remove('view-visible');
        });

        // Show target view
        const target = document.querySelector(`[data-view-content="${viewName}"]`);
        if (target) {
            target.classList.remove('view-hidden');
            target.classList.add('view-visible');
        }

        // Call the view's onShow to refresh data/state
        console.log("[App] Calling onViewChange for:", viewName); this.onViewChange(viewName);

        // Update URL hash
        window.location.hash = viewName;

        // Save view preference
        storage.set('currentView', viewName);
    },

    onViewChange(viewName) {
        console.log("[App] onViewChange called for:", viewName);
        switch (viewName) {
            case 'pipeline':
                pipeline.onShow();
                break;
            case 'search':
                search.onShow();
                break;
            case 'tracer':
                tracer.onShow();
                break;
            case 'synthesis':
                synthesis.onShow();
                break;
            case 'overview':
                console.log("[App] Calling overview.onShow");
                console.log("[App] overview object:", overview, "type:", typeof overview, "has onShow:", typeof overview?.onShow === "function");
                overview.onShow();
                break;
            case 'settings':
                this.showSettings();
                break;
            default:
                this.showOverview();
        }
    },

    showOverview() {
        // Update stats in sidebar
        api.getStats().then(stats => {
            ui.updateStats(stats);
        }).catch(err => console.error('[App] Failed to load stats:', err));
    },

    showSettings() {
        ui.renderSettings();
    },

    setupCommandPalette() {
        const palette = document.getElementById('command-palette');
        const input = document.getElementById('command-palette-input');
        const list = document.getElementById('command-palette-list');

        // Get commands from shortcuts module
        const commands = shortcuts.getCommands(this);

        function renderList(filter = '') {
            const filtered = commands.filter(c =>
                c.label.toLowerCase().includes(filter.toLowerCase()) ||
                c.key.toLowerCase().includes(filter.toLowerCase())
            );
            list.innerHTML = filtered.map(c => `
                <button class="w-full text-left px-3 py-2 hover:fluent-bg-input/50 flex items-center gap-3 fluent-text-sm fluent-border fluent-border-transparent rounded-sm" data-action="${c.label}">
                    <kbd class="px-2 py-0.5 fluent-bg-input/50 rounded text-[10px] font-mono fluent-text-neutral-l4">${c.key}</kbd>
                    <span class="fluent-text-neutral-l1">${c.label}</span>
                </button>
            `).join('');
            list.querySelectorAll('button').forEach((btn, i) => {
                btn.addEventListener('click', () => {
                    filtered[i].action();
                    this.closeCommandPalette();
                });
            });
        }

        document.addEventListener('keydown', (e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
                e.preventDefault();
                this.openCommandPalette();
            }
            if (e.key === 'Escape' && this.commandPaletteOpen) {
                this.closeCommandPalette();
            }
        });

        input.addEventListener('input', (e) => renderList(e.target.value));

        this.openCommandPalette = () => {
            palette.classList.remove('view-hidden');
            input.value = '';
            renderList();
            input.focus();
            this.commandPaletteOpen = true;
        };

        this.closeCommandPalette = () => {
            palette.classList.add('view-hidden');
            this.commandPaletteOpen = false;
        };
    },

    setupFocusMode() {
        const toggle = document.getElementById('focus-mode-toggle');
        toggle.addEventListener('click', () => this.toggleFocusMode());
    },

    toggleFocusMode() {
        this.focusMode = !this.focusMode;
        document.body.classList.toggle('focus-mode', this.focusMode);
        const toggle = document.getElementById('focus-mode-toggle');
        toggle.textContent = this.focusMode ? 'Exit Focus Mode' : 'Enter Focus Mode';
        toggle.setAttribute('aria-pressed', this.focusMode);
        // Make the toggle button visible when focus mode is active
        toggle.classList.toggle('view-hidden', this.focusMode);
        storage.set('focusMode', this.focusMode);
    },

    checkHealth() {
        const statusEl = document.getElementById('header-api-status');
        let attempts = 0;
        const maxAttempts = 3;
        const check = () => {
            api.health().then(data => {
                ui.setEndpointStatus('connected');
                if (statusEl) statusEl.textContent = 'API: Connected';
            }).catch(() => {
                attempts++;
                if (attempts < maxAttempts) {
                    setTimeout(check, 1000 * attempts);
                } else {
                    ui.setEndpointStatus('disconnected');
                    if (statusEl) statusEl.textContent = 'API: Disconnected';
                }
            });
        };
        check();
    },

    startAutoSave() {
        setInterval(() => storage.save(), 30000);
        window.addEventListener('beforeunload', () => storage.save());
    }
};

// Initialize on DOM ready - handle ES module async loading
function initializeApp() {
    console.log('[App] Initializing app at', new Date().toISOString());
    App.init();
}

// For ES modules, the script is deferred by default, so DOMContentLoaded fires AFTER modules are loaded
// But we need to wait for both DOM ready AND modules loaded
function waitForReady() {
    return new Promise((resolve) => {
        if (document.readyState === 'complete') {
            resolve();
        } else if (document.readyState === 'interactive') {
            document.addEventListener('DOMContentLoaded', resolve, { once: true });
        } else {
            document.addEventListener('DOMContentLoaded', resolve, { once: true });
        }
    });
}

async function startApp() {
    await waitForReady();
    console.log('[App] DOM ready, initializing at', new Date().toISOString());
    await App.init();
}

startApp().catch(err => console.error('[App] Failed to start:', err));

// Export for debugging
window.App = App;