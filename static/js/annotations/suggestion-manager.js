/* Sámi Editor suggestion manager */

import { formatMorphologyTags } from '../analysis/morphology-formatter.js';

const $ = id => document.getElementById(id);
const TYPE_KEYS = {
    spelling: 'annotationSpelling',
    grammar: 'annotationGrammar'
};

export class SuggestionManager {
    constructor(editor, annotations, translate = key => key, inspectSuggestion = null) {
        this.editor = editor;
        this.annotations = annotations;
        this.translate = translate;
        this.inspectSuggestion = inspectSuggestion;
        this.popup = $('editorSuggestion');
        this.type = $('editorSuggestionType');
        this.original = $('editorSuggestionOriginal');
        this.message = $('editorSuggestionMessage');
        this.choices = $('editorSuggestionChoices');
        this.ignoreButton = $('editorSuggestionIgnore');
        this.closeButton = $('editorSuggestionClose');
        this.source = $('editorSuggestionSource');
        this.provider = $('editorSuggestionProvider');
        this.current = null;

        this.editor.element?.addEventListener('click', event => this.handleEditorClick(event));
        this.ignoreButton?.addEventListener('click', () => this.ignore());
        this.closeButton?.addEventListener('click', () => this.close());

        window.addEventListener('samieditor:selectionchange', () => this.handleSelectionChange());

        this.resizeObserver = new ResizeObserver(() => this.reposition());
        if (this.editor.element) this.resizeObserver.observe(this.editor.element);
        if (this.popup) this.resizeObserver.observe(this.popup);

        document.addEventListener('keydown', event => {
            if (event.key === 'Escape') this.close();
        });

        window.addEventListener('samieditor:update', () => this.close());
        window.addEventListener('samiailab:languagechange', () => this.refresh());
    }

    handleEditorClick(event) {
        const target = event.target.closest?.('.editor-annotation');
        if (!target) {
            this.close();
            return;
        }

        const annotation = this.annotations.get(target.dataset.annotationId);
        if (annotation) this.open(annotation, target.getBoundingClientRect());
        else this.close();
    }

    handleSelectionChange() {
        const selection = this.editor.editor?.state.selection;
        if (!selection) return;

        const { from, to } = selection;
        const target = [...this.editor.element.querySelectorAll('.editor-annotation')].find(element => {
            const annotation = this.annotations.get(element.dataset.annotationId);
            return annotation && from >= annotation.from &&
                (from === to ? from < annotation.to : to <= annotation.to);
        });

        if (!target) {
            this.close();
            return;
        }

        const annotation = this.annotations.get(target.dataset.annotationId);
        if (annotation.id === this.current?.id) this.reposition();
        else this.open(annotation, target.getBoundingClientRect());
    }

    open(annotation, rect) {
        if (!this.popup) return;

        this.current = annotation;
        this.renderType(annotation.type);
        this.original.textContent = annotation.original || '';
        this.message.textContent = annotation.message || '';
        this.renderChoices(annotation.suggestions);
        this.renderSource(annotation.provider);
        this.popup.classList.remove('hidden');
        this.position(rect);
    }

    renderChoices(suggestions = []) {
        this.choices.replaceChildren();

        suggestions.forEach(suggestion => {
            const row = document.createElement('div');
            const button = document.createElement('button');
            const info = document.createElement('button');
            const label = this.translate('suggestionWordInfo');

            row.className = 'editor-suggestion-row';

            button.type = info.type = 'button';
            button.className = 'editor-suggestion-choice';
            button.textContent = suggestion;
            button.addEventListener('click', () => this.replace(suggestion));

            info.className = 'editor-suggestion-info';
            info.textContent = 'ⓘ';
            info.title = label;
            info.setAttribute('aria-label', label);
            info.addEventListener('click', event => {
                event.stopPropagation();
                this.inspect(suggestion, row);
            });

            row.append(button, info);
            this.choices.append(row);
        });
    }

    async inspect(word, row) {
        this.choices.querySelector('.editor-suggestion-preview')?.remove();

        const preview = document.createElement('div');
        preview.className = 'editor-suggestion-preview';
        preview.textContent = this.translate('wordInfoLoading');
        row.after(preview);

        const result = await this.inspectSuggestion?.(word);
        if (!preview.isConnected) return;

        if (!result) {
            preview.textContent = this.translate('wordInfoError');
            return;
        }

        const all = result.analysis?.analyses || [];
        const matching = all.filter(analysis => analysis.lemma === result.lemma);
        const analyses = matching.length ? matching : all;

        preview.replaceChildren();

        if (!analyses.length) {
            preview.textContent = this.translate('wordInfoEmpty');
            return;
        }

        const lemma = document.createElement('div');
        lemma.className = 'word-info-lemma';
        lemma.textContent = result.lemma || word;
        preview.append(lemma);

        analyses.slice(0, 3).forEach(analysis => {
            const tags = document.createElement('div');
            tags.className = 'word-info-tags';
            tags.textContent = formatMorphologyTags(analysis.tags, this.translate).join(' · ');
            preview.append(tags);
        });

        const provider = this.providerLabel(result.analysis?.provider);
        if (provider) {
            const source = document.createElement('div');
            source.className = 'word-info-source';
            source.textContent = `${this.translate('sources')}: ${provider}`;
            preview.append(source);
        }
    }

    providerLabel(provider) {
        if (typeof provider !== 'string' || !provider) return '';

        const key = `provider${provider[0].toUpperCase()}${provider.slice(1)}`;
        const label = this.translate(key);
        return label && label !== key ? label : provider;
    }

    renderSource(provider) {
        const label = this.providerLabel(provider);
        if (this.provider) this.provider.textContent = label;
        this.source?.classList.toggle('hidden', !label);
    }

    renderType(type) {
        const key = TYPE_KEYS[type];
        if (!key) {
            this.type.textContent = type || '';
            return;
        }

        const value = this.translate(key);
        this.type.textContent = value && value !== key ? value : type;
    }

    refresh() {
        if (!this.current || this.popup.classList.contains('hidden')) return;
        this.renderType(this.current.type);
        this.renderSource(this.current.provider);
        this.renderChoices(this.current.suggestions);
    }

    reposition() {
        if (!this.current || !this.popup || this.popup.classList.contains('hidden')) return;

        const target = [...this.editor.element.querySelectorAll('.editor-annotation')]
            .find(element => element.dataset.annotationId === this.current.id);

        if (target) this.position(target.getBoundingClientRect());
        else this.close();
    }

    position(rect) {
        const margin = 12;
        const gap = 8;
        const maxHeight = 420;
        const width = this.popup.offsetWidth;

        const below = Math.max(0, window.innerHeight - rect.bottom - gap - margin);
        const above = Math.max(0, rect.top - gap - margin);
        const placeBelow = below >= 120 || below >= above;

        this.popup.style.maxHeight = `${Math.min(maxHeight, placeBelow ? below : above)}px`;

        const height = this.popup.offsetHeight;
        const left = Math.min(rect.left, window.innerWidth - width - margin);
        const top = placeBelow ? rect.bottom + gap : rect.top - height - gap;

        this.popup.style.left = `${window.scrollX + Math.max(margin, left)}px`;
        this.popup.style.top = `${window.scrollY + Math.max(margin, top)}px`;
    }

    replace(text) {
        if (!this.current) return;

        const { id, from, to } = this.current;
        this.annotations.remove(id);
        const changed = this.editor.replaceRange(from, to, text);
        this.close();

        if (changed) window.dispatchEvent(new CustomEvent('samieditor:recheck'));
    }

    ignore() {
        if (!this.current) return;
        this.annotations.ignore(this.current.id);
        this.close();
    }

    close() {
        if (!this.popup) return;
        this.popup.classList.add('hidden');
        this.current = null;
    }
}