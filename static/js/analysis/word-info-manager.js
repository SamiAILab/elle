/* Sámi Editor word information manager */

import { formatMorphologyTags } from './morphology-formatter.js';

const $ = id => document.getElementById(id);

const UI_TO_LEXICAL_LANGUAGE = {
    sme: 'sme', fi: 'fin', no: 'nob', en: 'eng', ru: 'rus'
};

export class WordInfoManager {
    constructor(api, translate = key => key) {
        this.api = api;
        this.translate = translate;
        this.controller = null;
        this.currentKey = null;
        this.state = null;
        this.result = null;
        this.preferredLanguage = localStorage.getItem('wordInfoLanguage') || null;

        this.panel = $('wordInfoPanel');
        this.word = $('wordInfoWord');
        this.loading = $('wordInfoLoading');
        this.error = $('wordInfoError');
        this.empty = $('wordInfoEmpty');
        this.content = $('wordInfoContent');
        this.morphologySection = $('wordInfoMorphologySection');
        this.analyses = $('wordInfoAnalyses');
        this.languageRow = $('wordInfoLanguageRow');
        this.languageSelect = $('wordInfoLanguage');
        this.lexicalWarning = $('wordInfoLexicalWarning');
        this.lexicalEmpty = $('wordInfoLexicalEmpty');
        this.meaningsSection = $('wordInfoMeaningsSection');
        this.meanings = $('wordInfoMeanings');
        this.terminologySection = $('wordInfoTerminologySection');
        this.terminology = $('wordInfoTerminology');
        this.providers = $('wordInfoProviders');

        $('wordInfoClose')?.addEventListener('click', () => this.close());

        this.languageSelect?.addEventListener('change', () => {
            this.preferredLanguage = this.languageSelect.value;
            localStorage.setItem('wordInfoLanguage', this.preferredLanguage);
            this.renderLexical();
        });

        window.addEventListener('samiailab:languagechange', () => this.refresh());
    }

    async analyze(word, language = 'sme') {
        word = word.trim();
        if (!word) return this.close();

        const key = `${language}\0${word}`;

        if (
            key === this.currentKey &&
            this.state !== 'error' &&
            !this.panel.classList.contains('hidden')
        ) return this.result;

        this.controller?.abort();
        this.controller = new AbortController();
        this.currentKey = key;

        this.word.textContent = word;
        this.panel.classList.remove('hidden');
        this.setState('loading');

        try {
            const result = await this.api.get(word, language, this.controller.signal);
            this.render(result);
            return result;
        } catch (error) {
            if (error.name === 'AbortError') return null;
            console.error('Word information failed:', error);
            this.setState('error');
            return null;
        }
    }

    render(result) {
        this.result = result;
        this.word.textContent = result.word || '';

        this.renderMorphology();
        this.renderLanguageSelector();
        this.renderLexical();
        this.renderSources();

        const hasMorphology = (result.analysis?.analyses || []).length > 0;
        const hasDictionary = (result.dictionary?.entries || []).length > 0;
        const hasTerminology = (result.terminology?.concepts || []).length > 0;

        this.lexicalWarning.classList.toggle('hidden', !result.errors?.lexical);
        this.setState(
            hasMorphology || hasDictionary || hasTerminology
                ? 'content'
                : 'empty'
        );
    }

    renderMorphology() {
        const analyses = this.result?.analysis?.analyses || [];
        this.analyses.replaceChildren();

        analyses.forEach(analysis => {
            const item = document.createElement('div');
            const lemma = document.createElement('div');
            const tags = document.createElement('div');

            item.className = 'word-info-analysis';
            lemma.className = 'word-info-lemma';
            tags.className = 'word-info-tags';

            lemma.textContent = analysis.lemma;
            tags.textContent = formatMorphologyTags(
                analysis.tags,
                this.translate
            ).join(' · ');

            item.append(lemma, tags);
            this.analyses.append(item);
        });

        this.morphologySection.classList.toggle('hidden', !analyses.length);
    }

    renderLanguageSelector() {
        const languages = this.result?.available_languages || [];
        this.languageSelect.replaceChildren();

        if (!languages.length) {
            this.languageRow.classList.add('hidden');
            return;
        }

        const selected = this.selectLanguage(languages);

        languages.forEach(language => {
            const option = document.createElement('option');
            option.value = language;
            option.textContent = this.getLanguageName(language);
            option.selected = language === selected;
            this.languageSelect.append(option);
        });

        this.languageRow.classList.remove('hidden');
    }

    selectLanguage(languages) {
        if (
            this.preferredLanguage &&
            languages.includes(this.preferredLanguage)
        ) return this.preferredLanguage;

        const uiLanguage = document.documentElement.lang || 'en';
        const matching = UI_TO_LEXICAL_LANGUAGE[uiLanguage];

        if (matching && languages.includes(matching)) return matching;

        return ['fin', 'nob', 'eng'].find(language => languages.includes(language)) || languages[0];
    }

    getLanguageName(language) {
        const languages = this.translate('languages');
        return languages && typeof languages === 'object'
            ? languages[language] || language
            : language;
    }

    renderLexical() {
        if (!this.result) return;

        const language = this.languageSelect.value;

        if (!language) {
            this.meaningsSection.classList.add('hidden');
            this.terminologySection.classList.add('hidden');
            this.lexicalEmpty.classList.add('hidden');
            return;
        }

        const hasMeanings = this.renderMeanings(language);
        const hasTerminology = this.renderTerminology(language);
        this.lexicalEmpty.classList.toggle('hidden', hasMeanings || hasTerminology);
    }

    renderMeanings(language) {
        const meanings = [];
        const seen = new Set();

        (this.result?.dictionary?.entries || [])
            .filter(entry => entry.target_language === language)
            .forEach(entry => (entry.translations || []).forEach(translation => {
                const key = `${translation.text}\0${translation.restriction || ''}`;
                if (!translation.text || seen.has(key)) return;
                seen.add(key);
                meanings.push(translation);
            }));

        this.meanings.replaceChildren();

        meanings.forEach(meaning => {
            const item = document.createElement('div');
            const text = document.createElement('div');

            item.className = 'word-info-entry';
            text.className = 'word-info-entry-text';
            text.textContent = meaning.text;
            item.append(text);

            if (meaning.restriction) {
                const note = document.createElement('div');
                note.className = 'word-info-entry-note';
                note.textContent = meaning.restriction;
                item.append(note);
            }

            this.meanings.append(item);
        });

        this.meaningsSection.classList.toggle('hidden', !meanings.length);
        return !!meanings.length;
    }

    renderTerminology(language) {
        this.terminology.replaceChildren();
        let hasContent = false;

        (this.result?.terminology?.concepts || []).forEach(concept => {
            const terms = new Map();

            (concept.terms || [])
                .filter(term => term.language === language)
                .forEach(term => {
                    const current = terms.get(term.text);
                    if (!current || term.status === 'recommended') {
                        terms.set(term.text, term);
                    }
                });

            const definitions = (concept.definitions || [])
                .filter(definition => definition.language === language);

            if (!terms.size && !definitions.length) return;
            hasContent = true;

            const item = document.createElement('div');
            item.className = 'word-info-concept';

            terms.forEach(term => {
                const row = document.createElement('div');
                const text = document.createElement('span');

                row.className = 'word-info-term';
                text.className = 'word-info-entry-text';
                text.textContent = term.text;
                row.append(text);

                if (term.status === 'recommended') {
                    const badge = document.createElement('span');
                    badge.className = 'word-info-badge';
                    badge.textContent = this.translate('wordInfoRecommended');
                    row.append(badge);
                }

                item.append(row);
            });

            definitions.forEach(definition => {
                const row = document.createElement('div');
                const label = document.createElement('span');
                const text = document.createElement('span');

                row.className = 'word-info-definition';
                label.className = 'word-info-definition-label';
                label.textContent = `${this.translate('wordInfoDefinition')}: `;
                text.textContent = definition.text;

                row.append(label, text);
                item.append(row);
            });

            this.terminology.append(item);
        });

        this.terminologySection.classList.toggle('hidden', !hasContent);
        return hasContent;
    }

    renderSources() {
        const providers = [
            this.result?.analysis?.provider,
            this.result?.dictionary?.provider,
            this.result?.terminology?.provider
        ].filter((provider, index, all) =>
            provider && all.indexOf(provider) === index
        );

        this.providers.textContent = providers
            .map(provider => this.getProviderLabel(provider))
            .join(' · ');
    }

    getProviderLabel(provider) {
        const key = { nds: 'providerNds', satni: 'providerSatni' }[provider];
        if (!key) return provider || '';

        const value = this.translate(key);
        return value && value !== key ? value : provider;
    }

    refresh() {
        if (this.result && !this.panel.classList.contains('hidden')) {
            this.render(this.result);
        }
    }

    setState(state) {
        this.state = state;
        this.loading.classList.toggle('hidden', state !== 'loading');
        this.error.classList.toggle('hidden', state !== 'error');
        this.empty.classList.toggle('hidden', state !== 'empty');
        this.content.classList.toggle('hidden', state !== 'content');
    }

    close() {
        this.controller?.abort();
        this.controller = null;
        this.currentKey = null;
        this.state = null;
        this.result = null;
        this.panel.classList.add('hidden');
    }
}