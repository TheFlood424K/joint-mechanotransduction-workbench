/**
 * UI Utility Module
 * Common UI components: toasts, modals, markdown rendering, stats display
 */

import { state } from './state.js';
import { api } from './api.js';

export const ui = {
    init() {
        this.injectToastStyles();
        this.injectModalStyles();
    },

    // Toast notifications
    showToast(message, type = 'info', duration = 5000, action = null) {
        const container = document.getElementById('toast-container');
        if (!container) return;

        const toast = document.createElement('div');
        toast.className = `fluent-toast p-4 rounded-lg border flex items-start gap-3 min-w-[300px] max-w-[450px] pointer-events-auto animate-slide-in ${
            type === 'success' ? 'fluent-bg-success-light fluent-border-success-light fluent-text-success-dark' :
            type === 'error' ? 'fluent-bg-error-light fluent-border-error-light fluent-text-error-dark' :
            type === 'warning' ? 'fluent-bg-warning-light fluent-border-warning-light fluent-text-warning-dark' :
            'fluent-bg-info-light fluent-border-info-light fluent-text-info-dark'
        }`;

        const icons = {
            success: '<svg class="w-5 h-5 shrink-0 mt-0.5 fluent-text-success-dark" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>',
            error: '<svg class="w-5 h-5 shrink-0 mt-0.5 fluent-text-error-dark" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>',
            warning: '<svg class="w-5 h-5 shrink-0 mt-0.5 fluent-text-warning-dark" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>',
            info: '<svg class="w-5 h-5 shrink-0 mt-0.5 fluent-text-info-dark" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>',
        };

        const actionHtml = action ? `
            <button class="shrink-0 px-3 py-1.5 fluent-bg-input hover:fluent-bg-input/70 fluent-text-neutral-l1 rounded text-xs font-medium ml-2 fluent-transition-colors" data-toast-action>${action.label}</button>
        ` : '';

        toast.innerHTML = `
            <div class="flex-shrink-0">${icons[type] || icons.info}</div>
            <div class="flex-1 min-w-0">${this.escapeHtml(message)}</div>
            ${actionHtml}
            <button class="shrink-0 p-1 hover:fluent-bg-input/50 rounded fluent-text-sm leading-none fluent-text-neutral-l3" aria-label="Dismiss">&times;</button>
        `;

        toast.querySelector('button:last-child').addEventListener('click', () => this.removeToast(toast));

        if (action) {
            toast.querySelector('[data-toast-action]').addEventListener('click', () => {
                action.onAction?.();
                this.removeToast(toast);
            });
        }

        container.appendChild(toast);

        if (duration > 0) {
            setTimeout(() => this.removeToast(toast), duration);
        }

        return toast;
    },

    removeToast(toast) {
        toast.classList.add('exiting');
        setTimeout(() => toast.remove(), 200);
    },

    injectToastStyles() {
        if (document.getElementById('toast-styles')) return;
        const style = document.createElement('style');
        style.id = 'toast-styles';
        style.textContent = `
            .toast.exiting { animation: fade-in 0.2s ease-in reverse; }
            @keyframes slide-in { from { opacity: 0; transform: translateX(20px); } to { opacity: 1; transform: translateX(0); } }
        `;
        document.head.appendChild(style);
    },

    // Modal dialogs
    showModal(title, content, actions = []) {
        const existing = document.getElementById('app-modal');
        if (existing) existing.remove();

        const modal = document.createElement('div');
        modal.id = 'app-modal';
        modal.className = 'fixed inset-0 z-50 flex items-center justify-center p-4';
        modal.innerHTML = `
            <div class="absolute inset-0 fluent-bg-neutral-d2/60" data-modal-backdrop></div>
            <div class="relative fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60 max-w-lg w-full max-h-[80vh] fluent-overflow-y-auto animate-fade-in">
                <div class="fluent-flex fluent-items-start fluent-justify-between mb-40">
                    <h3 class="fluent-text-h3 fluent-text-neutral-l1">${this.escapeHtml(title)}</h3>
                    <button class="p-2 hover:fluent-bg-input/50 fluent-rounded-sm fluent-text-neutral-l3" data-modal-close aria-label="Close">&times;</button>
                </div>
                <div class="modal-content">${content}</div>
                ${actions.length > 0 ? `
                    <div class="fluent-mt-60 fluent-flex fluent-justify-end fluent-gap-20">
                        ${actions.map((a, i) => `
                            <button class="fluent-button fluent-text-sm ${a.primary ? 'fluent-button-primary' : 'fluent-button-secondary'}" data-modal-action="${i}">${this.escapeHtml(a.label)}</button>
                        `).join('')}
                    </div>
                ` : ''}
            </div>
        `;

        document.body.appendChild(modal);

        modal.querySelector('[data-modal-backdrop]').addEventListener('click', () => this.closeModal());
        modal.querySelector('[data-modal-close]').addEventListener('click', () => this.closeModal());
        modal.querySelectorAll('[data-modal-action]').forEach(btn => {
            btn.addEventListener('click', () => {
                const idx = parseInt(btn.dataset.modalAction);
                actions[idx]?.action?.();
                this.closeModal();
            });
        });

        // Trap focus
        const focusable = modal.querySelectorAll('button, input, select, textarea, [tabindex]:not([tabindex="-1"])');
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        modal.addEventListener('keydown', (e) => {
            if (e.key === 'Tab') {
                if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
                else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
            }
            if (e.key === 'Escape') this.closeModal();
        });

        first?.focus();
        state.ui.activeModal = modal;
        return modal;
    },

    closeModal() {
        const modal = document.getElementById('app-modal');
        if (modal) {
            modal.remove();
            state.ui.activeModal = null;
        }
    },

    injectModalStyles() {
        if (document.getElementById('modal-styles')) return;
        const style = document.createElement('style');
        style.id = 'modal-styles';
        style.textContent = `
            @keyframes fade-in { from { opacity: 0; transform: scale(0.95); } to { opacity: 1; transform: scale(1); } }
        `;
        document.head.appendChild(style);
    },

    // Markdown rendering (simple, no heavy deps)
    renderMarkdown(md) {
        if (!md) return '<div class="empty-state"><p>No content</p></div>';

        let html = this.escapeHtml(md)
            // Headers
            .replace(/^### (.*$)/gim, '<h3>$1</h3>')
            .replace(/^## (.*$)/gim, '<h2>$1</h2>')
            .replace(/^# (.*$)/gim, '<h1>$1</h1>')
            // Bold/italic
            .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.+?)\*/g, '<em>$1</em>')
            .replace(/`(.+?)`/g, '<code>$1</code>')
            // Links
            .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
            // Code blocks
            .replace(/```(\w+)?\n([\s\S]*?)```/g, '<pre><code class="language-$1">$2</code></pre>')
            // Lists
            .replace(/^\- (.*$)/gim, '<li>$1</li>')
            .replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>')
            // Paragraphs
            .replace(/\n\n/g, '</p><p>')
            .replace(/^(.+)$/gm, '<p>$1</p>')
            // Clean up
            .replace(/<p><\/p>/g, '')
            .replace(/<p>(<h[1-3]>)/g, '$1')
            .replace(/(<\/h[1-3]>)<\/p>/g, '$1')
            .replace(/<p>(<ul>)/g, '$1')
            .replace(/(<\/ul>)<\/p>/g, '$1')
            .replace(/<p>(<pre>)/g, '$1')
            .replace(/(<\/pre>)<\/p>/g, '$1');

        return `<div class="markdown-preview">${html}</div>`;
    },

    // Copy to clipboard
    async copyToClipboard(text, label = 'Copied') {
        try {
            await navigator.clipboard.writeText(text);
            this.showToast(label, 'success', 2000);
            return true;
        } catch (err) {
            this.showToast('Failed to copy: ' + err.message, 'error');
            return false;
        }
    },

    // Download as file
    downloadFile(content, filename, mimeType = 'text/plain') {
        const blob = new Blob([content], { type: mimeType });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        this.showToast(`Downloaded ${filename}`, 'success', 2000);
    },

    // Set endpoint connection status (alias for updateGlobalStatus, used by app.js health check)
    setEndpointStatus(status) {
        this.updateGlobalStatus(status);
    },

    // Update global status badge
    updateGlobalStatus(status) {
        const badge = document.getElementById('global-status-badge');
        if (badge) {
            const config = {
                    idle: { text: 'Idle', class: 'fluent-bg-input fluent-text-neutral-l4 fluent-border-neutral-d4' },
                    running: { text: 'Running', class: 'fluent-bg-accent-light fluent-text-accent-default fluent-border-accent-light' },
                    completed: { text: 'Completed', class: 'fluent-bg-success-light fluent-text-success-dark fluent-border-success-light' },
                    error: { text: 'Error', class: 'fluent-bg-error-light fluent-text-error-dark fluent-border-error-light' },
            };
            const cfg = config[status] || config.idle;
            badge.textContent = cfg.text;
                badge.className = `inline-flex fluent-items-center fluent-px-20 fluent-py-05 fluent-rounded-full fluent-text-[10px] font-medium border ${cfg.class}`;
        }
    },

    // Update sidebar stats
    updateStats(stats) {
        const elements = {
            'stat-studies-count': `${stats.papers || 0} / 30+ Studies`,
            'stat-chains-count': stats.chains || 0,
            'stat-endpoint-connected': stats.endpoint === 'connected' ? 'Connected' : 'Disconnected',
            'sidebar-progress-text': stats.progress ? `${stats.progress}%` : '0%',
        };
        Object.entries(elements).forEach(([id, text]) => {
            const el = document.getElementById(id);
            if (el) el.textContent = text;
        });
    },

    // Render settings panel
    renderSettings() {
        const container = document.getElementById('settings-content');
        container.innerHTML = `
            <div class="fluent-max-w-3xl fluent-mx-auto fluent-space-y-60">
                <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60">
                    <h2 class="fluent-text-h2 fluent-text-neutral-l1 mb-60">Settings</h2>

                    <div class="fluent-space-y-60">
                        <div>
                            <label class="block fluent-text-body fluent-font-semibold fluent-text-neutral-l3 mb-20">Theme</label>
                            <select id="setting-theme" class="fluent-input w-full fluent-w-48 fluent-px-30 fluent-py-20 fluent-rounded-md fluent-border fluent-text-neutral-l1 focus:fluent-border-accent-default focus:outline-none focus:ring-1 focus:ring-fluent-accent-default">
                                <option value="dark">Dark</option>
                                <option value="light">Light</option>
                            </select>
                        </div>

                        <div>
                            <label class="block fluent-text-body fluent-font-semibold fluent-text-neutral-l3 mb-20">Text Size (px)</label>
                            <input type="range" id="setting-text-size" min="14" max="18" value="${state.settings.textSize}" class="w-full fluent-w-64 h-2 fluent-bg-input fluent-rounded-full appearance-none ">
                            <div class="fluent-text-caption fluent-text-neutral-l3 mt-10 fluent-flex fluent-justify-between">
                                <span id="text-size-value">${state.settings.textSize}</span>px
                                <button id="setting-text-size-reset" class="fluent-text-caption fluent-text-accent-default hover:fluent-text-accent-hover underline underline-offset-4">Reset</button>
                            </div>
                            <p class="fluent-text-caption fluent-text-neutral-l3 mt-10">Range limited to 14–18px to preserve layout. Affects root font-size globally.</p>
                        </div>

                        <div class="fluent-flex fluent-items-center fluent-gap-30">
                            <input type="checkbox" id="setting-reduced-motion" ${state.settings.reducedMotion ? 'checked' : ''} class="fluent-checkbox w-5 h-5 fluent-rounded-md fluent-border fluent-bg-input">
                            <label for="setting-reduced-motion" class="fluent-text-body fluent-text-neutral-l3">Reduce motion (prefers-reduced-motion)</label>
                        </div>

                        <div class="fluent-flex fluent-items-center fluent-gap-30">
                            <input type="checkbox" id="setting-voice-enabled" ${state.settings.voiceEnabled ? 'checked' : ''} class="fluent-checkbox w-5 h-5 fluent-rounded-md fluent-border fluent-bg-input">
                            <label for="setting-voice-enabled" class="fluent-text-body fluent-text-neutral-l3">Voice input enabled</label>
                        </div>

                        <div class="fluent-flex fluent-items-center fluent-gap-30">
                            <input type="checkbox" id="setting-autosave" ${state.settings.autoSave ? 'checked' : ''} class="fluent-checkbox w-5 h-5 fluent-rounded-md fluent-border fluent-bg-input">
                            <label for="setting-autosave" class="fluent-text-body fluent-text-neutral-l3">Auto-save to localStorage</label>
                        </div>

                        <div class="fluent-pt-40 fluent-border-t fluent-border">
                            <h3 class="fluent-text-h3 fluent-text-neutral-l1 mb-40">AI Model Configuration</h3>
                            <p class="fluent-text-body fluent-text-neutral-l3 mb-40">Choose the AI provider used for extraction and analysis. These settings are read from the workbench server and take effect immediately when saved.</p>

                            <div class="fluent-space-y-40">
                                <div>
                                    <label for="setting-ai-provider" class="block fluent-text-body fluent-font-semibold fluent-text-neutral-l3 mb-20">AI Provider</label>
                                    <select id="setting-ai-provider" class="fluent-input w-full fluent-w-48 fluent-px-30 fluent-py-20 fluent-rounded-md fluent-border fluent-text-neutral-l1 focus:fluent-border-accent-default focus:outline-none focus:ring-1 focus:ring-fluent-accent-default">
                                        <option value="local">Local</option>
                                        <option value="mcc">MCC</option>
                                        <option value="ollama">Ollama</option>
                                        <option value="auto">Auto (MCC if detected, otherwise Local)</option>
                                    </select>
                                </div>

                                <div aria-live="polite">
                                    <p id="setting-ai-status" class="fluent-text-body fluent-text-neutral-l3">AI provider status: Loading…</p>
                                    <p id="setting-mcc-status" class="fluent-text-body fluent-font-semibold fluent-text-neutral-l3 mt-10" hidden></p>
                                    <p id="setting-ai-manual-note" class="fluent-text-body fluent-text-warning-dark mt-10" hidden>No MCC instance was detected. Enter the base URL and API key below, then select Save AI Settings.</p>
                                    <p id="setting-mcc-env-blocked" class="fluent-text-body fluent-text-warning-dark mt-10" hidden>MCC settings file found but not readable — restart with the admin launcher (scripts/start-workbench-admin.ps1) or set MCC_ENV_FILE.</p>
                                </div>

                                <div>
                                    <label for="setting-ai-base-url" class="block fluent-text-body fluent-font-semibold fluent-text-neutral-l3 mb-20">Base URL</label>
                                    <input type="text" id="setting-ai-base-url" placeholder="http://127.0.0.1:8082/v1" class="fluent-input w-full fluent-px-30 fluent-py-20 fluent-rounded-md fluent-border fluent-text-neutral-l1 focus:fluent-border-accent-default focus:outline-none focus:ring-1 focus:ring-fluent-accent-default">
                                </div>

                                <div>
                                    <label for="setting-ai-model" class="block fluent-text-body fluent-font-semibold fluent-text-neutral-l3 mb-20">Model ID</label>
                                    <input type="text" id="setting-ai-model" placeholder="Model reported by the provider" class="fluent-input w-full fluent-px-30 fluent-py-20 fluent-rounded-md fluent-border fluent-text-neutral-l1 focus:fluent-border-accent-default focus:outline-none focus:ring-1 focus:ring-fluent-accent-default">
                                </div>

                                <div>
                                    <label for="setting-ai-api-key" class="block fluent-text-body fluent-font-semibold fluent-text-neutral-l3 mb-20">API Key</label>
                                    <div class="fluent-flex fluent-gap-20">
                                        <input type="password" id="setting-ai-api-key" value="" placeholder="Enter API key" autocomplete="off" class="fluent-input fluent-flex-1 fluent-px-30 fluent-py-20 fluent-rounded-md fluent-border fluent-text-neutral-l1 focus:fluent-border-accent-default focus:outline-none focus:ring-1 focus:ring-fluent-accent-default">
                                        <button id="setting-ai-clear-key" class="fluent-button fluent-button-secondary fluent-text-sm fluent-whitespace-nowrap" type="button">Clear Key</button>
                                    </div>
                                    <p id="setting-ai-key-hint" class="fluent-text-caption fluent-text-neutral-l3 mt-10"></p>
                                </div>

                                <div class="fluent-flex fluent-items-center fluent-gap-30">
                                    <button id="setting-ai-save" class="fluent-button fluent-button-primary fluent-text-sm">Save AI Settings</button>
                                    <span id="setting-ai-save-status" class="fluent-text-body fluent-text-neutral-l3 h-5"></span>
                                </div>
                            </div>
                        </div>

                        <div class="fluent-pt-40 fluent-border-t fluent-border">
                            <h3 class="fluent-text-h3 fluent-text-neutral-l1 mb-40">Dashboard Connection</h3>
                            <p class="fluent-text-body fluent-text-neutral-l3 mb-40">Address of the workbench server this dashboard talks to. This is separate from the AI provider above.</p>

                            <div class="fluent-space-y-40">
                                <div>
                                    <label for="setting-api-endpoint" class="block fluent-text-body fluent-font-semibold fluent-text-neutral-l3 mb-20">Workbench Server URL</label>
                                    <input type="text" id="setting-api-endpoint" placeholder="http://127.0.0.1:8000" class="fluent-input w-full fluent-px-30 fluent-py-20 fluent-rounded-md fluent-border fluent-text-neutral-l1 focus:fluent-border-accent-default focus:outline-none focus:ring-1 focus:ring-fluent-accent-default">
                                </div>

                                <div class="fluent-flex fluent-items-center fluent-gap-30">
                                    <button id="setting-test-connection" class="fluent-button fluent-button-secondary fluent-text-sm">Test Connection</button>
                                    <span id="setting-connection-status" class="fluent-text-body fluent-text-neutral-l3 h-5"></span>
                                </div>
                            </div>
                        </div>

                        <div class="fluent-pt-40 fluent-border-t fluent-border">
                            <button id="setting-export" class="fluent-button fluent-button-secondary fluent-text-sm">Export All Data</button>
                            <button id="setting-import" class="fluent-button fluent-button-secondary fluent-text-sm fluent-ml-20">Import Data</button>
                            <button id="setting-clear" class="fluent-button fluent-button-secondary fluent-text-sm fluent-text-error-dark fluent-ml-20 fluent-border fluent-border-error-light fluent-bg-error-light/50">Clear All Data</button>
                        </div>
                    </div>
                </div>

                <div class="fluent-bg-card border fluent-border fluent-rounded-lg fluent-p-60">
                    <h3 class="fluent-text-h3 fluent-text-neutral-l1 mb-40">Keyboard Shortcuts</h3>
                    <div class="fluent-grid fluent-grid-cols-1 fluent-md:fluent-grid-cols-2 fluent-gap-30 fluent-text-caption">
                        ${this.getShortcutsHtml()}
                    </div>
                </div>
            </div>
        `;

        this.bindSettingsEvents();
    },

    getShortcutsHtml() {
        const shortcuts = [
            { key: '1', desc: 'Timeline & Progress' },
            { key: '2', desc: 'Pipeline Controller' },
            { key: '3', desc: 'Vector Search & Discovery' },
            { key: '4', desc: 'Causal Chain Tracer' },
            { key: '5', desc: 'Synthesis Workbench' },
            { key: 'S', desc: 'Settings' },
            { key: '/', desc: 'Focus Search' },
            { key: 'T', desc: 'Toggle Theme' },
            { key: 'R', desc: 'Run Pipeline' },
            { key: 'V', desc: 'Start Voice Input' },
            { key: 'N', desc: 'Add Tracer Step' },
            { key: 'Shift+N', desc: 'Validate All Steps' },
            { key: 'G', desc: 'Generate Output' },
            { key: 'C', desc: 'Copy Output' },
            { key: 'F', desc: 'Toggle Focus Mode' },
            { key: 'X', desc: 'Clear Current Panel' },
            { key: 'Esc', desc: 'Close Palette/Modals' },
        ];
        return shortcuts.map(s => `
            <div class="fluent-flex fluent-items-center fluent-gap-30 fluent-p-20 fluent-bg-input/50 fluent-rounded-md">
                <kbd class="fluent-px-20 fluent-py-05 fluent-bg-input fluent-rounded-sm text-[10px] font-mono fluent-text-neutral-l4 min-w-[36px] text-center">${s.key}</kbd>
                <span class="fluent-text-neutral-l3">${s.desc}</span>
            </div>
        `).join('');
    },

    // Load the server-side AI model configuration (/api/model/config) and
    // display it in the Settings panel. The server is the source of truth
    // for the AI provider; nothing about it is stored in localStorage.
    async loadModelConfig() {
        const status = document.getElementById('setting-ai-status');
        if (!status) return;
        status.textContent = 'AI provider status: Loading…';
        try {
            const config = await api.getModelConfig();
            this.renderModelConfig(config);
        } catch (err) {
            status.textContent = `AI provider status: Could not load from the server (${err.message})`;
        }
    },

    // Display one /api/model/config response in the Settings panel fields.
    renderModelConfig(config) {
        const providerSelect = document.getElementById('setting-ai-provider');
        if (providerSelect) providerSelect.value = config.provider;

        const baseUrlInput = document.getElementById('setting-ai-base-url');
        if (baseUrlInput) baseUrlInput.value = config.base_url || '';

        const modelInput = document.getElementById('setting-ai-model');
        if (modelInput) modelInput.value = config.model || '';

        // The API key itself is never returned by the server.
        // Show a masked value when a key is set, allowing the user to
        // see it's configured while still being able to update/clear it.
        const keyInput = document.getElementById('setting-ai-api-key');
        const keyHint = document.getElementById('setting-ai-key-hint');
        if (keyInput && keyHint) {
            if (config.api_key_set) {
                // Show masked value to indicate a key exists
                keyInput.value = '••••••••';
                keyInput.dataset.hasKey = 'true';
                keyHint.textContent = 'An API key is saved on the server. Leave masked to keep it, enter a new key to replace it, or clear to remove it.';
            } else {
                keyInput.value = '';
                keyInput.dataset.hasKey = 'false';
                keyHint.textContent = 'No API key is saved on the server.';
            }
        }

        const providerNames = { local: 'Local', mcc: 'MCC', ollama: 'Ollama', auto: 'Auto' };
        const providerName = providerNames[config.provider] || config.provider;
        const status = document.getElementById('setting-ai-status');
        if (status) {
            status.textContent = `AI provider status: ${providerName} provider active. Base URL: ${config.base_url}. Model: ${config.model}.`;
        }

        const mccStatus = document.getElementById('setting-mcc-status');
        if (mccStatus) {
            if (config.mcc_status === 'connected') {
                mccStatus.textContent = 'MCC: connected';
                mccStatus.hidden = false;
            } else if (config.mcc_status === 'needs_key') {
                mccStatus.textContent = 'MCC: found — needs an API key';
                mccStatus.hidden = false;
            } else if (config.mcc_status === 'not_found') {
                mccStatus.textContent = 'MCC: not found — enter details manually';
                mccStatus.hidden = false;
            } else {
                mccStatus.textContent = '';
                mccStatus.hidden = true;
            }
        }

        const manualNote = document.getElementById('setting-ai-manual-note');
        if (manualNote) {
            manualNote.textContent = config.mcc_status === 'needs_key'
                ? 'MCC was detected, but it needs an API key. Enter the API key below, then select Save AI Settings.'
                : 'No MCC instance was detected. Enter the base URL and API key below, then select Save AI Settings.';
            manualNote.hidden = !config.needs_manual_entry;
        }

        const envBlocked = document.getElementById('setting-mcc-env-blocked');
        if (envBlocked) envBlocked.hidden = !config.mcc_env_blocked;
    },

    bindSettingsEvents() {
        const themeSelect = document.getElementById('setting-theme');
        themeSelect.value = state.settings.theme;

        const apiEndpointInput = document.getElementById('setting-api-endpoint');
        if (apiEndpointInput) apiEndpointInput.value = state.settings.apiEndpoint;
        themeSelect.addEventListener('change', (e) => {
            state.settings.theme = e.target.value;
            document.documentElement.setAttribute('data-theme', e.target.value);
            storage.set('mechano_settings', state.settings);
        });

        const textSizeInput = document.getElementById('setting-text-size');
        const textSizeValue = document.getElementById('text-size-value');
        const DEFAULT_TEXT_SIZE = 16;
        textSizeInput.addEventListener('input', (e) => {
            const size = Math.min(Math.max(parseInt(e.target.value) || DEFAULT_TEXT_SIZE, 14), 18);
            textSizeInput.value = size;
            textSizeValue.textContent = size;
            document.documentElement.style.fontSize = `${size}px`;
            state.settings.textSize = size;
        });
        textSizeInput.addEventListener('change', () => storage.set('mechano_settings', state.settings));

        document.getElementById('setting-text-size-reset').addEventListener('click', () => {
            textSizeInput.value = DEFAULT_TEXT_SIZE;
            textSizeValue.textContent = DEFAULT_TEXT_SIZE;
            document.documentElement.style.fontSize = `${DEFAULT_TEXT_SIZE}px`;
            state.settings.textSize = DEFAULT_TEXT_SIZE;
            storage.set('mechano_settings', state.settings);
            this.showToast('Text size reset to default (16px)', 'info');
        });

        document.getElementById('setting-reduced-motion').addEventListener('change', (e) => {
            state.settings.reducedMotion = e.target.checked;
            document.documentElement.classList.toggle('reduce-motion', e.target.checked);
            storage.set('mechano_settings', state.settings);
        });

        document.getElementById('setting-voice-enabled').addEventListener('change', (e) => {
            state.settings.voiceEnabled = e.target.checked;
            storage.set('mechano_settings', state.settings);
        });

        document.getElementById('setting-autosave').addEventListener('change', (e) => {
            state.settings.autoSave = e.target.checked;
            storage.set('mechano_settings', state.settings);
        });

        // Dashboard connection: the workbench server URL is a browser-side
        // setting kept in localStorage (it decides where api.js sends every
        // request). It is separate from the AI provider settings below.
        document.getElementById('setting-api-endpoint').addEventListener('change', (e) => {
            state.settings.apiEndpoint = e.target.value.trim();
            storage.set('mechano_settings', state.settings);
            api.init();
        });

        // AI Model settings: /api/model/config on the server is the source
        // of truth. Changing the provider switches it on the server right
        // away, then the panel re-reads and displays the confirmed values
        // for that provider.
        document.getElementById('setting-ai-provider').addEventListener('change', async (e) => {
            const saveStatus = document.getElementById('setting-ai-save-status');
            try {
                await api.updateModelConfig({ provider: e.target.value });
                const config = await api.getModelConfig();
                this.renderModelConfig(config);
                if (saveStatus) saveStatus.textContent = 'Provider changed.';
            } catch (err) {
                if (saveStatus) saveStatus.textContent = `Could not change provider: ${err.message}`;
                this.showToast('Failed to change AI provider: ' + err.message, 'error');
                this.loadModelConfig();
            }
        });

        document.getElementById('setting-ai-save').addEventListener('click', async () => {
            const btn = document.getElementById('setting-ai-save');
            const saveStatus = document.getElementById('setting-ai-save-status');
            const keyInput = document.getElementById('setting-ai-api-key');
            const payload = {
                base_url: document.getElementById('setting-ai-base-url').value.trim(),
                model: document.getElementById('setting-ai-model').value.trim(),
            };
            // Handle API key: masked value means "keep existing", empty means "clear",
            // any other value means "update to this new key".
            const keyValue = keyInput.value;
            const hasKey = keyInput.dataset.hasKey === 'true';
            if (keyValue === '••••••••' && hasKey) {
                // User left the masked value - don't send api_key to keep existing
            } else if (keyValue === '') {
                // User cleared the field - send empty string to clear on server
                payload.api_key = '';
            } else {
                // User entered a new key
                payload.api_key = keyValue.trim();
            }

            btn.disabled = true;
            btn.textContent = 'Saving…';
            try {
                await api.updateModelConfig(payload);
                const config = await api.getModelConfig();
                this.renderModelConfig(config);
                if (saveStatus) saveStatus.textContent = 'Saved.';
                this.showToast('AI settings saved', 'success');
            } catch (err) {
                if (saveStatus) saveStatus.textContent = `Save failed: ${err.message}`;
                this.showToast('Failed to save AI settings: ' + err.message, 'error');
            } finally {
                btn.disabled = false;
                btn.textContent = 'Save AI Settings';
            }
        });

        // Clear Key button - clears the API key input and optionally saves
        document.getElementById('setting-ai-clear-key').addEventListener('click', () => {
            const keyInput = document.getElementById('setting-ai-api-key');
            const keyHint = document.getElementById('setting-ai-key-hint');
            keyInput.value = '';
            keyInput.dataset.hasKey = 'false';
            keyInput.type = 'password'; // Ensure it's password type for new entry
            if (keyHint) keyHint.textContent = 'No API key is saved on the server.';
            this.showToast('API key cleared. Click Save AI Settings to confirm.', 'info');
        });

        // Show the server's current AI configuration when the panel opens.
        this.loadModelConfig();

        // Test connection button
        document.getElementById('setting-test-connection').addEventListener('click', async () => {
            const btn = document.getElementById('setting-test-connection');
            const status = document.getElementById('setting-connection-status');
            const endpoint = state.settings.apiEndpoint;

            if (!endpoint) {
                status.textContent = 'Endpoint URL is required';
                status.className = 'fluent-text-caption fluent-text-error-dark h-5';
                return;
            }

            btn.textContent = 'Testing...';
            btn.disabled = true;

            try {
                const url = `${endpoint.replace(/\/$/, '')}/health`;
                const response = await fetch(url);
                if (response.ok) {
                    status.textContent = 'Connection successful';
                    status.className = 'fluent-text-caption fluent-text-success-dark h-5';
                    this.showToast('AI endpoint connection successful', 'success');
                } else {
                    status.textContent = `Connection failed (HTTP ${response.status})`;
                    status.className = 'fluent-text-caption fluent-text-error-dark h-5';
                }
            } catch (err) {
                status.textContent = `Connection failed: ${err.message}`;
                status.className = 'fluent-text-caption fluent-text-error-dark h-5';
            } finally {
                btn.textContent = 'Test Connection';
                btn.disabled = false;
            }
        });

        document.getElementById('setting-export').addEventListener('click', () => {
            const data = storage.exportAll();
            this.downloadFile(JSON.stringify(data, null, 2), 'mechano-backup.json', 'application/json');
        });

        document.getElementById('setting-import').addEventListener('click', () => {
            const input = document.createElement('input');
            input.type = 'file';
            input.accept = '.json';
            input.onchange = (e) => {
                const file = e.target.files[0];
                if (file) {
                    const reader = new FileReader();
                    reader.onload = (ev) => {
                        try {
                            const data = JSON.parse(ev.target.result);
                            storage.importAll(data);
                            this.showToast('Data imported successfully', 'success');
                            location.reload();
                        } catch (err) {
                            this.showToast('Invalid JSON file', 'error');
                        }
                    };
                    reader.readAsText(file);
                }
            };
            input.click();
        });

        let clearUndoTimer = null;
        let clearSnapshot = null;
        document.getElementById('setting-clear').addEventListener('click', () => {
            this.showModal('Clear All Data', 'This will delete all saved settings, presets, history, and cached data. You will have 10 seconds to undo after confirming.', [
                { label: 'Cancel', action: () => {} },
                { label: 'Clear Everything', primary: true, action: () => {
                    clearSnapshot = storage.exportAll();
                    storage.clear();
                    this.showToast('All data cleared', 'warning', 10000, {
                        label: 'Undo',
                        onAction: () => {
                            if (clearUndoTimer) clearTimeout(clearUndoTimer);
                            storage.importAll(clearSnapshot);
                            clearSnapshot = null;
                            this.showToast('Data restored', 'success');
                            location.reload();
                        }
                    });
                    clearUndoTimer = setTimeout(() => {
                        clearSnapshot = null;
                        location.reload();
                    }, 10000);
                } },
            ]);
        });
    },

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },

    copyOutput() {
        const activeView = document.querySelector('[data-view-content].view-visible');
        if (!activeView) return this.showToast('No output to copy', 'warning');

        const outputEl = activeView.querySelector('.output-content, .markdown-preview, pre, code, [data-copy-target]');
        if (outputEl) {
            const text = outputEl.textContent || outputEl.innerText;
            this.copyToClipboard(text, 'Output copied');
        } else {
            this.showToast('No copyable output found', 'warning');
        }
    },
};

// Make storage available globally for settings
import { storage } from './storage.js';
window.ui = ui;