/* Sámi Editor contextual review */

const $ = id => document.getElementById(id);
const WORD_PATTERN = /^[\p{L}\p{M}\p{N}'’\-]+$/u;
const WORD_CHAR = /[\p{L}\p{M}\p{N}'’\-]/u;

const CATEGORY_KEYS = {
    spelling: 'contextPreviewSpelling',
    grammar: 'contextPreviewGrammar',
    word_choice: 'contextReviewWordChoice',
    other: 'contextReviewOther'
};

function createElement(tag, className, text) {
    const element = document.createElement(tag);
    element.className = className;
    element.textContent = text;
    return element;
}

export class ContextPreviewManager {
    constructor(editor, t, inspectWord = null, api = null) {
        this.editor = editor;
        this.t = t;
        this.inspectWord = inspectWord;
        this.api = api;
        this.button = $('editorContextPreview');
        this.panel = $('editorContextPanel');
        this.closeButton = $('editorContextClose');
        this.runButton = $('editorContextRun');
        this.scopeElement = $('editorContextScope');
        this.textElement = $('editorContextText');
        this.statusElement = $('editorContextStatus');
        this.issuesElement = $('editorContextIssues');
        this.source = $('editorContextSource');
        this.provider = $('editorContextProvider');
        this.warning = $('editorContextWarning');
        this.text = '';
        this.isSelection = false;
        this.reviewSource = null;
        this.response = null;
        this.statusKey = '';
        this.loading = false;
        this.controller = null;
        this.version = 0;
        this.applying = false;
        this.undoReview = null;

        this.button?.addEventListener('click', () => this.show());
        this.closeButton?.addEventListener('click', () => this.close());
        this.runButton?.addEventListener('click', () => this.runReview());
        window.addEventListener('samieditor:update', () => {
            if (!this.applying && !this.restoreUndoneReview()) this.close();
        });
        window.addEventListener('samiailab:languagechange', () => this.refreshTranslations());
    }

    cancelReview() {
        this.controller?.abort();
        this.controller = null;
        this.version++;
        this.loading = false;
    }

    show() {
        if (!this.panel || !this.editor?.editor) return;

        this.cancelReview();
        this.undoReview = null;

        const { state } = this.editor.editor;
        const { from, to, $from, $to } = state.selection;
        const selected = this.editor.getSelection()?.text || '';
        const paragraph = $from.parent.textContent || '';

        this.isSelection = !!selected.trim();
        const source = this.isSelection ? selected : paragraph;
        this.text = source.trim();
        this.reviewSource = null;
        this.response = null;
        this.statusKey = '';

        // Map the reviewed text to one text block in the original document.
        if (this.text && $from.parent.isTextblock &&
            (!this.isSelection || $from.sameParent($to))) {
            const start = this.isSelection ? from : $from.start();
            const rangeFrom = start + source.length - source.trimStart().length;
            const rangeTo = rangeFrom + this.text.length;

            if (state.doc.textBetween(rangeFrom, rangeTo, ' ') === this.text) {
                this.reviewSource = { doc: state.doc, from: rangeFrom, to: rangeTo };
            }
        }

        this.panel.classList.remove('hidden', 'is-collapsed');
        this.button?.setAttribute('aria-expanded', 'true');
        this.render();
    }

    close() {
        this.cancelReview();
        this.panel?.classList.add('hidden');
        this.button?.setAttribute('aria-expanded', 'false');
        this.response = null;
        this.statusKey = '';
        this.text = '';
        this.reviewSource = null;
        this.undoReview = null;
    }

    refreshTranslations() {
        if (!this.panel || this.panel.classList.contains('hidden')) return;

        if (this.loading || this.response) {
            this.cancelReview();
            this.response = null;
            this.undoReview = null;
            this.statusKey = 'contextReviewLanguageChanged';
        }

        this.render();
    }

    async runReview() {
        if (!this.api || !this.text || this.text.length > 1000 || this.loading) return;

        this.cancelReview();
        this.undoReview = null;

        const version = this.version;
        const controller = this.controller = new AbortController();
        const language = window.SamiAILabUI?.getLanguage?.() || 'no';
        const explanationLanguage = language === 'ru' ? 'en' : language;

        this.loading = true;
        this.response = null;
        this.statusKey = '';
        this.render();

        try {
            const result = await this.api.review(this.text, {
                explanationLanguage,
                mode: 'combined',
                signal: controller.signal
            });

            if (version !== this.version) return;

            this.response = result;
            this.statusKey = result.review.issues.length ? '' : 'contextReviewNoIssues';
        } catch (error) {
            if (version !== this.version) return;

            this.statusKey = error.status === 403 ? 'contextReviewLocked'
                : error.status === 429 ? 'contextReviewLimit'
                : 'contextReviewUnavailable';
        } finally {
            if (version === this.version) {
                this.controller = null;
                this.loading = false;
                this.render();
            }
        }
    }

    findCorrectionRange(original) {
        const source = this.reviewSource;
        if (!source || source.doc !== this.editor.getDocument()) return null;
        if (typeof original !== 'string' || !original) return null;

        const index = this.text.indexOf(original);
        if (index < 0 || this.text.indexOf(original, index + 1) !== -1) return null;

        const before = this.text[index - 1] || '';
        const after = this.text[index + original.length] || '';

        if ((WORD_CHAR.test(original[0]) && WORD_CHAR.test(before)) ||
            (WORD_CHAR.test(original.at(-1)) && WORD_CHAR.test(after))) return null;

        const from = source.from + index;
        const to = from + original.length;

        return to <= source.to && source.doc.textBetween(from, to, ' ') === original
            ? { from, to }
            : null;
    }

    applyCorrection(issue) {
        const range = this.findCorrectionRange(issue.original);
        const suggestion = issue.suggestion;

        if (!range || typeof suggestion !== 'string' || !suggestion ||
            suggestion === issue.original || /[\r\n]/u.test(suggestion)) return;

        const source = this.reviewSource;
        const offset = range.from - source.from;
        const updated = this.text.slice(0, offset) + suggestion +
            this.text.slice(offset + issue.original.length);

        this.applying = true;
        let changed = false;

        try {
            changed = this.editor.replaceRange(range.from, range.to, suggestion);
        } finally {
            this.applying = false;
        }

        const doc = this.editor.getDocument();
        const to = source.from + updated.length;

        if (!changed || to > doc.content.size ||
            doc.textBetween(source.from, to, ' ') !== updated) {
            this.close();
            return;
        }

        this.text = updated;
        this.reviewSource = { doc, from: source.from, to };
        this.response.review.issues = this.response.review.issues.filter(item => item !== issue);
        this.statusKey = this.response.review.issues.length ? '' : 'contextReviewAllApplied';
        this.render();
    }

    getApplicableCorrections() {
        const candidates = [];

        for (const issue of this.response?.review?.issues || []) {
            const { original, suggestion } = issue;
            const range = this.findCorrectionRange(original);

            if (!range || typeof suggestion !== 'string' || !suggestion ||
                suggestion === original || /[\r\n]/u.test(suggestion)) continue;

            candidates.push({ issue, ...range, text: suggestion });
        }

        // Exclude all corrections that conflict with another candidate.
        return candidates.filter(item => !candidates.some(other =>
            other !== item && item.from < other.to && other.from < item.to
        ));
    }

    applyAllCorrections() {
        const corrections = this.getApplicableCorrections();
        if (!corrections.length) return;

        const source = this.reviewSource;
        const before = {
            doc: source.doc,
            from: source.from,
            to: source.to,
            text: this.text,
            issues: [...this.response.review.issues],
            statusKey: this.statusKey
        };

        const updated = [...corrections]
            .sort((a, b) => b.from - a.from)
            .reduce((text, { from, to, text: replacement }) => {
                const start = from - source.from;
                const end = to - source.from;
                return text.slice(0, start) + replacement + text.slice(end);
            }, this.text);

        this.applying = true;
        let changed = false;

        try {
            changed = this.editor.replaceRanges(corrections);
        } finally {
            this.applying = false;
            this.undoReview = null;
        }

        const doc = this.editor.getDocument();
        const to = source.from + updated.length;

        if (!changed || !doc || to > doc.content.size ||
            doc.textBetween(source.from, to, ' ') !== updated) {
            this.close();
            return;
        }

        this.undoReview = before;
        this.text = updated;
        this.reviewSource = { doc, from: source.from, to };

        const applied = new Set(corrections.map(({ issue }) => issue));
        this.response.review.issues = this.response.review.issues.filter(issue => !applied.has(issue));
        this.statusKey = this.response.review.issues.length ? '' : 'contextReviewAllApplied';
        this.render();
    }

    restoreUndoneReview() {
        const saved = this.undoReview;
        const doc = this.editor.getDocument();

        if (!saved || !this.response?.review || !doc?.eq(saved.doc) ||
            doc.textBetween(saved.from, saved.to, ' ') !== saved.text) return false;

        this.text = saved.text;
        this.reviewSource = { doc, from: saved.from, to: saved.to };
        this.response.review.issues = saved.issues;
        this.statusKey = saved.statusKey;
        this.undoReview = null;
        this.render();
        return true;
    }

    render() {
        if (!this.panel) return;

        const language = window.SamiAILabUI?.getLanguage?.() || 'no';
        const valid = !!this.text && this.text.length <= 1000;

        this.scopeElement.textContent = this.t(
            this.isSelection ? 'contextPreviewSelected' : 'contextPreviewParagraph'
        );

        this.textElement.textContent = this.text;
        this.issuesElement.replaceChildren();
        this.source?.classList.add('hidden');
        this.warning?.classList.add('hidden');

        if (this.provider) this.provider.textContent = '';
        if (this.runButton) this.runButton.disabled = !valid || this.loading || !this.api;

        const messages = [];

        if (!this.text) messages.push(this.t('contextPreviewNoText'));
        else if (!valid) messages.push(this.t('contextPreviewTooLong'));
        else if (this.loading) messages.push(this.t('contextReviewLoading'));
        else if (this.statusKey) messages.push(this.t(this.statusKey));

        if (valid && language === 'ru') {
            messages.push(this.t('contextPreviewRussianNotice'));
        }

        this.statusElement.textContent = messages.join(' ');

        if (!this.response) return;

        // Provider attribution comes from the actual review response.
        const provider = this.response.review.provider;

        if (typeof provider === 'string' && provider) {
            const key = `provider${provider[0].toUpperCase()}${provider.slice(1)}`;
            const label = this.t(key);

            if (this.provider) this.provider.textContent = label && label !== key ? label : provider;
            this.source?.classList.remove('hidden');
        }

        this.warning?.classList.remove('hidden');

        for (const issue of this.response.review.issues) {
            const card = createElement('div', 'word-info-analysis', '');
            const correction = createElement('div', 'editor-context-correction', '');

            // Inspect either word through the existing Word Information service.
            [issue.original, issue.suggestion].forEach((word, index) => {
                if (index) correction.append(createElement('span', '', '→'));

                const group = createElement('span', 'editor-context-word', '');
                group.append(createElement('span', 'word-info-lemma', word));

                if (this.inspectWord && typeof word === 'string' && WORD_PATTERN.test(word)) {
                    const info = createElement('button', 'editor-suggestion-info', 'ⓘ');
                    const label = `${this.t('suggestionWordInfo')}: ${word}`;

                    info.type = 'button';
                    info.title = label;
                    info.setAttribute('aria-label', label);
                    info.addEventListener('click', () => this.inspectWord(word));
                    group.append(info);
                }

                correction.append(group);
            });

            const key = CATEGORY_KEYS[issue.category];

            card.append(
                createElement('div', 'word-info-label', key ? this.t(key) : issue.category || ''),
                correction,
                createElement('p', 'word-info-tags', issue.explanation || '')
            );

            const apply = createElement('button', 'editor-suggestion-choice editor-context-apply', this.t('contextReviewApply'));

            apply.type = 'button';
            apply.disabled = !this.findCorrectionRange(issue.original) ||
                typeof issue.suggestion !== 'string' || !issue.suggestion ||
                issue.suggestion === issue.original || /[\r\n]/u.test(issue.suggestion);

            apply.addEventListener('click', () => this.applyCorrection(issue));
            card.append(apply);

            if (apply.disabled) {
                card.append(createElement('p', 'word-info-tags', this.t('contextReviewCannotApply')));
            }

            this.issuesElement.append(card);
        }

        if (this.response.review.issues.length > 1) {
            const count = this.getApplicableCorrections().length;

            if (count) {
                const label = this.t('contextReviewApplyAll').replace('{count}', count);
                const applyAll = createElement('button', 'editor-suggestion-choice editor-context-apply-all', label);

                applyAll.type = 'button';
                applyAll.addEventListener('click', () => this.applyAllCorrections());
                this.issuesElement.append(applyAll);
            }
        }
    }
}