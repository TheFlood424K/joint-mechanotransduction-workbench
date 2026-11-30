/**
 * Voice Input Module
 * Reusable Web Speech API wrapper with fallback handling
 * Works with any text input element
 */

let SpeechRecognition = null;
let isSupported = false;

// Initialize on module load
if (typeof window !== 'undefined') {
    SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    isSupported = !!SpeechRecognition;
}

// Lazy-load state to avoid circular dependency
let _state = null;
function getState() {
    if (!_state) {
        // Dynamic import to break circular dependency
        import('./state.js').then(m => { _state = m.state; });
    }
    return _state;
}

export const voice = {
    recognition: null,
    isListening: false,
    targetInput: null,
    onResultCallback: null,
    onEndCallback: null,
    onErrorCallback: null,

    /**
     * Check if voice recognition is supported
     */
    checkSupport() {
        return isSupported;
    },

    /**
     * Initialize voice recognition for a specific input
     * @param {HTMLInputElement|HTMLTextAreaElement} input - Target input element
     * @param {Object} options - Configuration options
     * @param {Function} options.onResult - Callback when speech is recognized
     * @param {Function} options.onEnd - Callback when recognition ends
     * @param {Function} options.onError - Callback on error
     * @param {string} options.lang - Language code (default from settings)
     */
    init(input, options = {}) {
        if (!isSupported) {
            this.setButtonState(input, 'unsupported');
            return false;
        }

        this.targetInput = input;
        this.onResultCallback = options.onResult || null;
        this.onEndCallback = options.onEnd || null;
        this.onErrorCallback = options.onError || null;

        // Create recognition instance
        this.recognition = new SpeechRecognition();
        this.recognition.continuous = false;
        this.recognition.interimResults = true;

        // Get language from state (lazy-loaded)
        const s = getState();
        this.recognition.lang = options.lang || (s?.settings?.voiceLanguage || 'en-US');

        this.recognition.onresult = (event) => {
            const transcript = Array.from(event.results)
                .map(r => r[0].transcript)
                .join('');

            if (this.targetInput) {
                this.targetInput.value = transcript;
            }

            if (this.onResultCallback) {
                this.onResultCallback(transcript, event);
            }
        };

        this.recognition.onend = () => {
            this.isListening = false;
            this.setButtonState(this.targetInput, 'idle');
            if (this.onEndCallback) {
                this.onEndCallback();
            }
        };

        this.recognition.onerror = (err) => {
            console.warn('[Voice] Recognition error:', err.error);
            this.isListening = false;
            this.setButtonState(this.targetInput, 'idle');
            if (this.onErrorCallback) {
                this.onErrorCallback(err.error);
            }
        };

        this.setButtonState(input, 'idle');
        return true;
    },

    /**
     * Start voice recognition
     */
    start(input) {
        if (!this.recognition || this.isListening) return;

        this.targetInput = input;
        this.isListening = true;
        this.setButtonState(input, 'listening');

        try {
            this.recognition.start();
        } catch (err) {
            console.warn('[Voice] Start failed:', err);
            this.isListening = false;
            this.setButtonState(input, 'idle');
        }
    },

    /**
     * Stop voice recognition
     */
    stop() {
        if (!this.recognition || !this.isListening) return;

        this.recognition.stop();
        this.isListening = false;
        if (this.targetInput) {
            this.setButtonState(this.targetInput, 'idle');
        }
    },

    /**
     * Toggle voice recognition
     */
    toggle(input) {
        if (this.isListening) {
            this.stop();
        } else {
            this.start(input);
        }
    },

    /**
     * Set button visual state
     */
    setButtonState(input, state) {
        const btn = this.getVoiceButton(input);
        if (!btn) return;

        btn.classList.remove('fluent-text-accent-default', 'sim-active', 'fluent-text-error-dark', 'fluent-text-neutral-l4', 'cursor-not-allowed', 'opacity-50');
        btn.removeAttribute('title');
        btn.removeAttribute('aria-disabled');

        switch (state) {
            case 'listening':
                btn.classList.add('fluent-text-accent-default', 'sim-active');
                btn.setAttribute('aria-label', 'Stop voice input');
                btn.setAttribute('aria-pressed', 'true');
                break;
            case 'idle':
                btn.classList.add('fluent-text-neutral-l4', 'hover:fluent-text-accent-default');
                btn.setAttribute('aria-label', 'Start voice input');
                btn.setAttribute('aria-pressed', 'false');
                break;
            case 'unsupported':
                btn.disabled = true;
                btn.classList.add('fluent-text-neutral-l4', 'cursor-not-allowed', 'opacity-50');
                btn.setAttribute('aria-label', 'Voice input not supported in this browser');
                btn.setAttribute('aria-disabled', 'true');
                break;
            case 'error':
                btn.classList.add('fluent-text-error-dark');
                btn.setAttribute('aria-label', 'Voice input error - click to retry');
                break;
        }
    },

    /**
     * Get voice button for an input
     */
    getVoiceButton(input) {
        if (!input) return null;
        return input.parentElement?.querySelector('.voice-input-btn');
    },

    /**
     * Create a voice input button element
     * @param {HTMLInputElement|HTMLTextAreaElement} input - Target input
     * @param {Object} options - Voice init options
     * @returns {HTMLButtonElement} The button element
     */
    createButton(input, options = {}) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'voice-input-btn absolute right-3 top-1/2 -translate-y-1/2 p-2 fluent-transition-colors fluent-rounded-md fluent-bg-input hover:fluent-bg-input/70 fluent-border fluent-border-transparent';
        btn.innerHTML = `
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"/>
            </svg>
        `;
        btn.setAttribute('aria-label', 'Voice input');

        // Initialize and bind click
        this.init(input, options);
        btn.addEventListener('click', () => this.toggle(input));

        // Insert after input
        if (input.parentElement) {
            input.style.paddingRight = '44px'; // Make room for button
            input.parentElement.appendChild(btn);
        }

        return btn;
    },

    /**
     * Bind voice button to existing input (button must exist in DOM)
     */
    bindExisting(input, buttonSelector = '.voice-input-btn', options = {}) {
        const btn = input.parentElement?.querySelector(buttonSelector);
        if (!btn) {
            console.warn('[Voice] Button not found for input');
            return false;
        }
        this.init(input, options);
        btn.addEventListener('click', () => this.toggle(input));
        return true;
    },
};

// State is lazy-loaded via getState() to avoid circular dependency
// Import removed to prevent circular dependency