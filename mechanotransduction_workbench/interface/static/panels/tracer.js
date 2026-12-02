/**
 * Causal Chain Tracer Panel
 * Build pathways using dropdowns/autocomplete chips, validate against evidence
 */

import { state } from '../state.js';
import { api } from '../api.js';
import { ui } from '../ui.js';
import { voice } from '../voice.js';

export const tracer = {
    stepCounter: 0,

    init(app) {
        this.app = app;
    },

    onShow() {
        this.render();
        this.bindEvents();
        this.loadPresets();
        if (state.tracer.steps.length === 0) {
            this.addStep('stimulus');
        }
    },

    render() {
        const container = document.getElementById('tracer-content');
        if (!container) return;
        const s = state.tracer;

        container.innerHTML = `
            <div class="fluent-space-y-60" style="position: fluent-relative;">
                <!-- Header -->
                <div class="fluent-flex fluent-flex fluent-flex-col fluent-md:flex-row fluent-md:items-end fluent-md:justify-between fluent-gap-40">
                    <div>
                        <fluent-text-h2 class="fluent-text-title fluent-font-bold fluent-text-neutral-l1">Causal Chain Tracer</fluent-text-h2>
                        <p class="fluent-text-neutral-l3 fluent-mt-10">Build and validate mechanistic pathways step by step</p>
                    </div>
                    <div class="fluent-flex fluent-items-center fluent-gap-20">
                        <button id="tracer-add-step" class="fluent-px-40 fluent-py-20 fluent-bg-input fluent-hover:bg-input fluent-text-neutral-l1 fluent-border fluent-border fluent-rounded-lg fluent-transition-colors fluent-flex fluent-items-center fluent-gap-20">
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
                            <span>Add Step</span>
                        </button>
                        <button id="tracer-save-preset" class="fluent-px-40 fluent-py-20 fluent-bg-accent-light fluent-hover:bg-accent-default/30 accent-default fluent-border fluent-border-accent-default/30 fluent-rounded-lg fluent-transition-colors fluent-flex fluent-items-center fluent-gap-20">
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z"/></svg>
                            <span>Save Preset</span>
                        </button>
                    </div>
                </div>

                <!-- Pathway Builder -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <div id="tracer-steps" class="fluent-space-y-40">
                        ${s.steps.map((step, i) => this.renderStep(step, i)).join('')}
                    </div>

                    <!-- Validation Summary -->
                    <div id="tracer-validation" class="fluent-mt-20 fluent-hidden">
                        <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1 fluent-mb-20">Validation Summary</fluent-text-h3>
                        <div id="tracer-validation-content" class="fluent-space-y-20"></div>
                    </div>
                </div>

                <!-- Presets -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <div class="fluent-flex fluent-items-center fluent-justify-between fluent-mb-40">
                        <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1">Saved Presets</fluent-text-h3>
                    </div>
                    <div id="tracer-presets" class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-20">
                        ${s.presets.length === 0 ? '<span class="fluent-text-neutral-l3 fluent-text-caption">No saved presets. Build a chain and click "Save Preset".</span>' : ''}
                    </div>
                </div>

                <!-- Quick Start Templates -->
                <div class="fluent-bg-card fluent-border fluent-border fluent-rounded-xl p-6">
                    <fluent-text-h3 class="fluent-text-body fluent-font-semibold fluent-text-neutral-l1 fluent-mb-40">Quick Start Templates</fluent-text-h3>
                    <div class="grid grid-cols-1 fluent-md:grid-cols-3 fluent-gap-30">
                        <button class="template-btn p-4 fluent-bg-input/50 fluent-border fluent-border fluent-rounded-lg left fluent-hover:border-accent-default fluent-hover:bg-input fluent-transition-colors" data-template="piezo1-shear">
                            <fluent-text-h4 class="fluent-font-medium accent-default">PIEZO1 Fluid Shear</fluent-text-h4>
                            <p class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Fluid Shear → PIEZO1 → Ca²⁺ → NF-κB → IL-6</p>
                        </button>
                        <button class="template-btn p-4 fluent-bg-input/50 fluent-border fluent-border fluent-rounded-lg left fluent-hover:border-accent-default fluent-hover:bg-input fluent-transition-colors" data-template="trpv4-strain">
                            <fluent-text-h4 class="fluent-font-medium accent-default">TRPV4 Cyclic Strain</fluent-text-h4>
                            <p class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Cyclic Strain → TRPV4 → Ca²⁺ → MAPK/ERK → MMP-13</p>
                        </button>
                        <button class="template-btn p-4 fluent-bg-input/50 fluent-border fluent-border fluent-rounded-lg left fluent-hover:border-accent-default fluent-hover:bg-input fluent-transition-colors" data-template="piezo2-compression">
                            <fluent-text-h4 class="fluent-font-medium accent-default">PIEZO2 Compression</fluent-text-h4>
                            <p class="fluent-text-caption fluent-text-neutral-l3 fluent-mt-10">Static Compression → PIEZO2 → YAP/TAZ → COX-2 → PGE2</p>
                        </button>
                    </div>
                </div>
            </div>
        `;
    },

    renderStep(step, index) {
        const s = state.tracer;
        const stepTypes = [
            { key: 'stimulus', label: 'Stimulus', options: s.availableStimuli, icon: 'M13 10V3L4 14h7v7l9-11h-7z' },
            { key: 'channel', label: 'Channel', options: s.availableChannels, icon: 'M12 4v16m8-8H4' },
            { key: 'signal', label: 'Signal', options: s.availableSignals, icon: 'M13 2L3 14h9l-1 8 10-12h-9l1-8z' },
            { key: 'tf', label: 'Transcription Factor', options: s.availableTFs, icon: 'M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z' },
            { key: 'cytokine', label: 'Cytokine', options: s.availableCytokines, icon: 'M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z' },
        ];

        const typeDef = stepTypes.find(t => t.key === step.type) || stepTypes[0];
        const isFirst = index === 0;
        const isLast = index === s.steps.length - 1;

        const valueHtml = step.value ? `
            <div class="fluent-flex fluent-items-center fluent-gap-20">
                <span class="fluent-px-30 fluent-py-10 fluent-bg-accent-light fluent-border fluent-border-accent-default/30 accent-default fluent-rounded-full fluent-text-caption fluent-font-medium">${this.escapeHtml(step.value)}</span>
                ${step.validated === true ? `
                    <span class="fluent-px-20 fluent-py-5 fluent-bg-success-light fluent-border fluent-border-status-done/30 text-status-done fluent-rounded-full fluent-text-caption">✓ Supported</span>
                ` : step.validated === false ? `
                    <span class="fluent-px-20 fluent-py-5 fluent-bg-error fluent-border fluent-border-status-error/30 error-dark fluent-rounded-full fluent-text-caption">⚠ Missing Evidence</span>
                ` : ''}
                <button class="step-validate min-w-[44px] fluent-min-h-[44px] p-2 fluent-text-neutral-l3 fluent-hover:bg-accent-default fluent-transition-colors" data-index="${index}" aria-label="Validate this step against evidence">
                    <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                </button>
            </div>
` : `
            <div class="fluent-relative">
                <select class="step-select fluent-w-full md:fluent-w-64 fluent-px-30 py-3 fluent-pr-40 fluent-bg-input fluent-border fluent-border fluent-rounded-lg fluent-text-neutral-l1 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus-ring-1 fluent-focus:ring-1 fluent-min-h-[44px]" data-index="${index}" aria-label="Select ${typeDef.label.toLowerCase()}">
                    <option value="">Select ${typeDef.label}...</option>
                    ${typeDef.options.map(opt => `<option value="${this.escapeHtml(opt)}" ${step.value === opt ? 'selected' : ''}>${this.escapeHtml(opt)}</option>`).join('')}
                </select>
                <button class="step-voice min-w-[44px] fluent-min-h-[44px] fluent-absolute right-1 top-1/2 -translate-y-1/2 p-2 fluent-text-neutral-l3 fluent-hover:bg-accent-default fluent-transition-colors" data-index="${index}" aria-label="Voice input for ${typeDef.label.toLowerCase()}">
                    <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"/></svg>
                </button>
            </div>
`;

        return `
            <div class="tracer-step fluent-bg-input/50 fluent-border fluent-border fluent-rounded-lg p-4 fluent-relative" data-index="${index}">
                ${!isFirst ? `
                    <div class="fluent-absolute -top-6 left-6 fluent-w-4 fluent-h-5 fluent-bg-input"></div>
                    <div class="fluent-absolute -top-6 left-4 fluent-w-5 fluent-h-5 fluent-flex fluent-items-center fluent-justify-center">
                        <svg class="fluent-w-4 fluent-h-4 fluent-text-neutral-l3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 10l7-7m0 0l7 7m-7-7v18"/></svg>
                    </div>
                ` : ''}

                <div class="fluent-flex fluent-flex fluent-flex-col fluent-md:flex-row fluent-md:items-center fluent-gap-40">
                    <div class="fluent-flex fluent-shrink-0 fluent-w-12 fluent-h-12 fluent-rounded-lg fluent-bg-accent-light fluent-border fluent-border-accent-default/20 fluent-flex fluent-items-center fluent-justify-center">
                        <svg class="w-6 fluent-h-5 accent-default" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="${typeDef.icon}"/></svg>
                    </div>

                    <div class="fluent-flex-1">
                        <label class="fluent-block fluent-text-caption fluent-font-medium fluent-text-neutral-l1 fluent-mb-10">${typeDef.label}</label>
                        ${valueHtml}
                    </div>

                    ${!isLast ? `
                        <button class="step-remove fluent-px-30 fluent-py-20 fluent-text-neutral-l3 fluent-hover:text-error-dark fluent-transition-colors" data-index="${index}" aria-label="Remove step">
                            <svg class="fluent-w-5 fluent-h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
                        </button>
                    ` : ''}
                </div>

                ${step.evidence ? `
                    <div class="fluent-mt-30 fluent-py-30 fluent-border-t fluent-border">
                        <div class="fluent-flex fluent-items-center fluent-gap-20 fluent-text-caption fluent-text-neutral-l3 fluent-mb-10">
                            <svg class="fluent-w-4 fluent-h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
                            <span>Supporting evidence (${step.evidence.length} papers)</span>
                        </div>
                        <div class="fluent-flex fluent-flex fluent-flex-wrap fluent-gap-10">
                            ${step.evidence.slice(0, 5).map(p => `
                                <span class="fluent-px-20 fluent-py-5 fluent-bg-input fluent-border fluent-border fluent-rounded-md fluent-text-caption fluent-text-neutral-l1">${this.escapeHtml(p.title?.substring(0, 50) || 'Paper')}</span>
                            `).join('')}
                            ${step.evidence.length > 5 ? `<span class="fluent-px-20 fluent-py-5 fluent-bg-input fluent-border fluent-border fluent-rounded-md fluent-text-caption fluent-text-neutral-l3">+${step.evidence.length - 5} more</span>` : ''}
                        </div>
                    </div>
                ` : ''}
            </div>
        `;
    },

    bindEvents() {
        const container = document.getElementById('tracer-steps');
        const addBtn = document.getElementById('tracer-add-step');
        const saveBtn = document.getElementById('tracer-save-preset');

        // Add step
        addBtn.addEventListener('click', () => this.addStep());

        // Save preset
        saveBtn.addEventListener('click', () => this.savePreset());

        // Template buttons
        document.querySelectorAll('.template-btn').forEach(btn => {
            btn.addEventListener('click', () => this.loadTemplate(btn.dataset.template));
        });

        // Step selects
        container.querySelectorAll('.step-select').forEach(select => {
            select.addEventListener('change', (e) => {
                const idx = parseInt(e.target.dataset.index);
                state.tracer.steps[idx].value = e.target.value;
                state.tracer.steps[idx].validated = null;
                this.validateStep(idx);
                this.render();
                this.bindEvents();
            });
        });

        // Validate buttons
        container.querySelectorAll('.step-validate').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const idx = parseInt(btn.dataset.index);
                this.validateStep(idx);
            });
        });

        // Remove buttons
        container.querySelectorAll('.step-remove').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const idx = parseInt(btn.dataset.index);
                this.removeStep(idx);
            });
        });

        // Voice input for step selects
        container.querySelectorAll('.step-voice').forEach(btn => {
            const idx = parseInt(btn.dataset.index);
            const select = container.querySelector(`.step-select[data-index="${idx}"]`);
            if (select) {
                voice.bindExisting(select, '.step-voice', {
                    onResult: (transcript) => {
                        const options = Array.from(select.options);
                        const match = options.find(o => o.value.toLowerCase().includes(transcript.toLowerCase()));
                        if (match) {
                            select.value = match.value;
                            select.dispatchEvent(new Event('change'));
                        } else {
                            ui.showToast(`No matching "${state.tracer.steps[idx].type}" found for "${transcript}"`, 'warning');
                        }
                    }
                });
            }
        });

        // Preset buttons (rendered after presets loaded)
        this.bindPresetEvents();
    },

    addStep(type = null) {
        const types = ['stimulus', 'channel', 'signal', 'tf', 'cytokine'];
        const currentTypes = state.tracer.steps.map(s => s.type);

        // Determine next logical type
        let nextType = type;
        if (!nextType) {
            const lastType = currentTypes[currentTypes.length - 1];
            const lastIdx = types.indexOf(lastType);
            nextType = types[Math.min(lastIdx + 1, types.length - 1)];
        }

        // Don't add duplicate types in sequence
        if (currentTypes.includes(nextType) && state.tracer.steps.length > 1) {
            // Find first missing type
            for (const t of types) {
                if (!currentTypes.includes(t)) {
                    nextType = t;
                    break;
                }
            }
        }

        state.tracer.steps.push({
            type: nextType,
            value: '',
            validated: null,
            evidence: []
        });

        this.render();
        this.bindEvents();
    },

    removeStep(index) {
        if (state.tracer.steps.length <= 1) {
            ui.showToast('At least one step is required', 'warning');
            return;
        }
        state.tracer.steps.splice(index, 1);
        this.render();
        this.bindEvents();
    },

    async validateStep(index) {
        const step = state.tracer.steps[index];
        if (!step.value) return;

        const btn = document.querySelector(`.step-validate[data-index="${index}"]`);
        if (btn) {
            btn.innerHTML = '<svg class="fluent-w-4 fluent-h-4 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>';
            btn.disabled = true;
        }

        try {
            // Search for evidence supporting this step in context of previous steps
            const context = state.tracer.steps
                .slice(0, index + 1)
                .map(s => s.value)
                .filter(Boolean)
                .join(' → ');

            const results = await api.searchChainsVector(context, 10);
            const evidence = results.results || [];

            step.evidence = evidence;
            step.validated = evidence.length > 0;

            // Check if any evidence matches this specific step
            const hasDirectEvidence = evidence.some(r =>
                r.channels?.includes(step.value) ||
                r.cytokines?.includes(step.value) ||
                r.stimulus?.toLowerCase().includes(step.value.toLowerCase())
            );

            step.validated = hasDirectEvidence || evidence.length > 0;
        } catch (err) {
            console.error('[Tracer] Validation error:', err);
            step.validated = null;
        } finally {
            this.render();
            this.bindEvents();
        }
    },

    validateAll() {
        state.tracer.steps.forEach((_, i) => this.validateStep(i));
    },

    savePreset() {
        ui.showModal('Save Preset', `
            <div class="fluent-space-y-30">
                <label class="fluent-block fluent-text-caption fluent-font-medium fluent-text-neutral-l1">Preset Name</label>
                <input type="text" id="preset-name-input" class="fluent-w-full fluent-px-40 fluent-py-30 fluent-pr-40 fluent-bg-input fluent-border fluent-border fluent-rounded-lg fluent-text-neutral-l1 fluent-focus:fluent-border-accent-default fluent-focus:fluent-outline-none fluent-focus-ring-1 fluent-focus:ring-1" placeholder="e.g. PIEZO1 Shear Pathway" autocomplete="off">
                <div class="fluent-text-caption fluent-text-neutral-l3">Saves current pathway steps as a reusable template</div>
            </div>
        `, [
            { label: 'Cancel', action: () => {} },
            { label: 'Save', primary: true, action: () => {
                const nameInput = document.getElementById('preset-name-input');
                const name = nameInput?.value.trim();
                if (!name) {
                    ui.showToast('Preset name is required', 'warning');
                    return;
                }

                const preset = {
                    name,
                    steps: state.tracer.steps.map(s => ({ type: s.type, value: s.value })),
                    created: new Date().toISOString(),
                };

                state.tracer.presets.push(preset);
                storage.set('mechano_tracer_presets', state.tracer.presets);
                this.renderPresets();
                ui.showToast(`Preset "${name}" saved`, 'success');
            }},
        ]);
    },

    loadPreset(preset) {
        state.tracer.steps = preset.steps.map(s => ({ ...s, validated: null, evidence: [] }));
        this.render();
        ui.showToast(`Loaded preset: ${preset.name}`, 'success');
    },

    loadTemplate(template) {
        const templates = {
            'piezo1-shear': [
                { type: 'stimulus', value: 'Fluid Shear' },
                { type: 'channel', value: 'PIEZO1' },
                { type: 'signal', value: 'Ca2+ Influx' },
                { type: 'tf', value: 'NF-κB' },
                { type: 'cytokine', value: 'IL-6' },
            ],
            'trpv4-strain': [
                { type: 'stimulus', value: 'Cyclic Strain' },
                { type: 'channel', value: 'TRPV4' },
                { type: 'signal', value: 'Ca2+ Influx' },
                { type: 'signal', value: 'MAPK/ERK' },
                { type: 'tf', value: 'AP-1' },
                { type: 'cytokine', value: 'MMP-13' },
            ],
            'piezo2-compression': [
                { type: 'stimulus', value: 'Static Compression' },
                { type: 'channel', value: 'PIEZO2' },
                { type: 'signal', value: 'YAP/TAZ' },
                { type: 'tf', value: 'YAP' },
                { type: 'cytokine', value: 'COX-2' },
            ],
        };

        const steps = templates[template];
        if (!steps) return;

        state.tracer.steps = steps.map(s => ({ ...s, validated: null, evidence: [] }));
        this.render();
        ui.showToast(`Loaded template: ${template.replace('-', ' ')}`, 'success');
    },

    loadPresets() {
        const saved = localStorage.getItem('mechano_tracer_presets');
        if (saved) {
            try {
                state.tracer.presets = JSON.parse(saved);
            } catch (e) {
                state.tracer.presets = [];
            }
        }
        this.renderPresets();
    },

    renderPresets() {
        const container = document.getElementById('tracer-presets');
        if (!container) return;

        if (state.tracer.presets.length === 0) {
            container.innerHTML = '<span class="fluent-text-neutral-l3 fluent-text-caption">No saved presets</span>';
            return;
        }

        container.innerHTML = state.tracer.presets.map((preset, i) => `
            <button class="preset-btn fluent-px-30 fluent-py-20 fluent-bg-input fluent-border fluent-border fluent-rounded-full fluent-text-caption fluent-text-neutral-l1 fluent-hover:bg-input fluent-hover:border-accent-default fluent-hover:bg-accent-default fluent-transition-colors fluent-flex fluent-items-center fluent-gap-10 fluent-min-h-[44px]" data-index="${i}">
                <span>${this.escapeHtml(preset.name)}</span>
                <button class="preset-delete fluent-ml-10 min-w-[44px] fluent-min-h-[44px] p-1 fluent-text-neutral-l3 fluent-hover:text-error-dark" data-index="${i}" aria-label="Delete preset ${this.escapeHtml(preset.name)}">
                    <svg class="fluent-w-4 fluent-h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
                </button>
            </button>
        `).join('');

        this.bindPresetEvents();
    },

    bindPresetEvents() {
        document.querySelectorAll('.preset-btn').forEach(btn => {
            // Prevent delete button from triggering load
            btn.addEventListener('click', (e) => {
                if (e.target.closest('.preset-delete')) return;
                const idx = parseInt(btn.dataset.index);
                this.loadPreset(state.tracer.presets[idx]);
            });
        });

        document.querySelectorAll('.preset-delete').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const idx = parseInt(btn.dataset.index);
                const name = state.tracer.presets[idx].name;
                if (confirm(`Delete preset "${name}"?`)) {
                    state.tracer.presets.splice(idx, 1);
                    storage.set('mechano_tracer_presets', state.tracer.presets);
                    this.renderPresets();
                    ui.showToast('Preset deleted', 'info');
                }
            });
        });
    },

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },
};

// Import storage here to avoid circular dependency
import { storage } from '../storage.js';
