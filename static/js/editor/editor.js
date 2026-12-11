/* Sámi Editor core */

import { Editor } from 'https://esm.sh/@tiptap/core@3';
import StarterKit from 'https://esm.sh/@tiptap/starter-kit@3';
import Placeholder from 'https://esm.sh/@tiptap/extension-placeholder@3';
import { AnnotationExtension } from '../annotations/annotation-extension.js';
import { AnnotationManager } from '../annotations/annotation-manager.js';
import { SuggestionManager } from '../annotations/suggestion-manager.js';
import { GrammarApi } from '../api/grammar-api.js';
import { WordInfoApi } from '../api/word-info-api.js';
import { WordInfoManager } from '../analysis/word-info-manager.js';
import { CheckScheduler } from '../checking/check-scheduler.js';
import { ContextPreviewManager } from '../context/context-preview-manager.js';
import { ContextApi } from '../api/context-api.js';

const $ = id => document.getElementById(id);
const t = key => window.SamiAILabUI?.t?.(key) || key;
const isWordChar = char => !!char && /[\p{L}\p{M}\p{N}'’\-]/u.test(char);

const CHECK_STATUS = {
    checking: ['editorChecking', 'is-checking'],
    checked: ['editorChecked'],
    error: ['editorCheckUnavailable', 'is-error']
};

let currentCheckStatus = null;

class SamiEditor {
    constructor(element) {
        this.element = document.querySelector(element);
        if (!this.element) return;

        this.editor = new Editor({
            element: this.element,
            extensions: [
                StarterKit,
                Placeholder.configure({
                    placeholder: () => t('editorPlaceholder')
                }),
                AnnotationExtension
            ],
            editorProps: {
                attributes: { spellcheck: 'false' }
            },
            content: '',
            onCreate: () => this.updateUI(),
            onUpdate: () => {
                this.updateUI();
                this.dispatchUpdate();
            },
            onSelectionUpdate: ({ transaction }) => {
                this.updateToolbar();
                if (!transaction.docChanged) this.dispatchSelection();
            },
            onTransaction: () => this.updateToolbar()
        });

        this.initToolbar();
        this.updateUI();
    }

    // Toolbar

    initToolbar() {
        this.undoButton = $('editorUndo');
        this.redoButton = $('editorRedo');
        this.boldButton = $('editorBold');
        this.italicButton = $('editorItalic');
        this.clearButton = $('editorClear');
        this.wordCount = $('editorWordCount');

        this.undoButton?.addEventListener('click', () => this.editor.chain().focus().undo().run());
        this.redoButton?.addEventListener('click', () => this.editor.chain().focus().redo().run());
        this.boldButton?.addEventListener('click', () => this.editor.chain().focus().toggleBold().run());
        this.italicButton?.addEventListener('click', () => this.editor.chain().focus().toggleItalic().run());
        this.clearButton?.addEventListener('click', () => this.clear());
    }

    updateUI() {
        this.updateToolbar();
        this.updateWordCount();
    }

    updateToolbar() {
        if (!this.editor) return;

        this.boldButton?.classList.toggle('is-active', this.editor.isActive('bold'));
        this.italicButton?.classList.toggle('is-active', this.editor.isActive('italic'));

        if (this.undoButton) this.undoButton.disabled = !this.editor.can().undo();
        if (this.redoButton) this.redoButton.disabled = !this.editor.can().redo();
    }

    updateWordCount() {
        if (!this.wordCount) return;

        const text = this.getText().trim();
        const count = text ? text.split(/\s+/u).length : 0;
        this.wordCount.textContent = `${count} ${t(count === 1 ? 'editorWord' : 'editorWords')}`;
    }

    refreshTranslations() {
        this.updateWordCount();

        // Refresh placeholder decoration after UI-language changes.
        if (this.editor) this.editor.view.dispatch(this.editor.state.tr);
    }

    // Document

    getText() {
        return this.editor?.getText() || '';
    }

    getHTML() {
        return this.editor?.getHTML() || '';
    }

    getJSON() {
        return this.editor?.getJSON() || {};
    }

    getDocument() {
        return this.editor?.state.doc || null;
    }

    setContent(content) {
        this.editor?.commands.setContent(content);
    }

    clear() {
        window.SamiAnnotations?.clear();
        this.editor?.commands.clearContent(true);
        window.SamiSuggestionManager?.close();
        window.SamiWordInfo?.close();
        window.SamiContextPreview?.close();
        this.editor?.commands.focus();
    }

    focus() {
        this.editor?.commands.focus();
    }

    // Selection

    getSelection() {
        if (!this.editor) return null;

        const { from, to } = this.editor.state.selection;
        return {
            from,
            to,
            text: this.editor.state.doc.textBetween(from, to, ' ')
        };
    }

    getWordAtSelection() {
        const selection = this.editor?.state.selection;
        if (!selection) return '';

        const { from, to, $from } = selection;

        if (from !== to) {
            const text = this.editor.state.doc.textBetween(from, to, ' ').trim();
            return text && [...text].every(isWordChar) ? text : '';
        }

        if (!$from.parent.isTextblock) return '';

        const text = $from.parent.textContent;
        let start = $from.parentOffset;
        let end = start;

        while (start > 0 && isWordChar(text[start - 1])) start--;
        while (end < text.length && isWordChar(text[end])) end++;

        return text.slice(start, end);
    }

    replaceRange(from, to, text) {
        return this.editor?.chain()
            .focus()
            .insertContentAt({ from, to }, text)
            .run() || false;
    }

    replaceRanges(replacements) {
        if (!this.editor || !replacements.length) return false;

        const { state, view } = this.editor;
        const ordered = [...replacements].sort((a, b) => b.from - a.from);
        let limit = state.doc.content.size + 1;

        // Validate all ranges before modifying the document.
        for (const { from, to, text } of ordered) {
            if (!Number.isInteger(from) || !Number.isInteger(to) ||
                from < 0 || from >= to || to > state.doc.content.size ||
                to > limit || typeof text !== 'string') return false;

            limit = from;
        }

        const tr = state.tr.setMeta('closeHistory', true);

        // Right-to-left replacements preserve the original positions.
        for (const { from, to, text } of ordered) tr.insertText(text, from, to);

        view.dispatch(tr);
        view.dispatch(view.state.tr.setMeta('closeHistory', true));
        return true;
    }

    // Annotations and events

    renderAnnotations(annotations) {
        this.editor?.commands.setAnnotations(annotations);
    }

    dispatchUpdate() {
        window.dispatchEvent(new CustomEvent('samieditor:update', {
            detail: {
                text: this.getText(),
                json: this.getJSON()
            }
        }));
    }

    dispatchSelection() {
        window.dispatchEvent(new CustomEvent('samieditor:selectionchange', {
            detail: this.getSelection()
        }));
    }
}

function renderCheckStatus(status) {
    const element = $('editorCheckStatus');
    if (!element) return;

    const [key, className] = CHECK_STATUS[status] || [];
    element.classList.remove('is-checking', 'is-error');
    element.textContent = key ? t(key) : '';
    if (className) element.classList.add(className);
}

function updateCheckStatus(event) {
    currentCheckStatus = event.detail.status;
    renderCheckStatus(currentCheckStatus);
}

// Sidebar collapsing

function initSidebarCollapse() {
    const panels = [
        [$('editorContextPanel'), $('editorContextCollapse')],
        [$('wordInfoPanel'), $('wordInfoCollapse')]
    ];

    const refresh = () => panels.forEach(([panel, button]) => {
        if (!panel || !button) return;

        const collapsed = panel.classList.contains('is-collapsed');
        const label = t(collapsed ? 'sidebarExpand' : 'sidebarCollapse');

        button.textContent = collapsed ? '+' : '−';
        button.title = label;
        button.setAttribute('aria-label', label);
        button.setAttribute('aria-expanded', String(!collapsed));
    });

    const observer = new MutationObserver(refresh);

    panels.forEach(([panel, button]) => {
        if (!panel || !button) return;

        button.addEventListener('click', () => panel.classList.toggle('is-collapsed'));
        observer.observe(panel, { attributes: true, attributeFilter: ['class'] });
    });

    window.addEventListener('samiailab:languagechange', refresh);
    refresh();
}

function initEditor() {
    if (!$('editor')) return;

    const editor = window.SamiEditor = new SamiEditor('#editor');
    const annotations = window.SamiAnnotations = new AnnotationManager(editor);

    const wordInfo = window.SamiWordInfo = new WordInfoManager(new WordInfoApi(), t);

    const inspectWord = word => {
        $('wordInfoPanel')?.classList.remove('is-collapsed');
        return wordInfo.analyze(word);
    };

    window.SamiSuggestionManager = new SuggestionManager(editor, annotations, t, inspectWord);

    const scheduler = window.SamiCheckScheduler = new CheckScheduler(
        editor, annotations, new GrammarApi(), { language: 'sme', delay: 600 }
    );

    window.SamiContextPreview = new ContextPreviewManager(editor, t, inspectWord, new ContextApi());

    initSidebarCollapse();

    // Update Word Information after pointer selection is complete.
    const updateWordInfo = () => {
        const word = editor.getWordAtSelection();
        word ? wordInfo.analyze(word) : wordInfo.close();
    };

    let pointerSelecting = false;

    editor.element.addEventListener('pointerdown', () => {
        pointerSelecting = true;
    });

    document.addEventListener('pointerup', () => {
        if (!pointerSelecting) return;

        requestAnimationFrame(() => {
            pointerSelecting = false;
            updateWordInfo();
        });
    });

    document.addEventListener('pointercancel', () => {
        pointerSelecting = false;
    });

    window.addEventListener('samieditor:selectionchange', () => {
        if (!pointerSelecting) updateWordInfo();
    });

    window.addEventListener('samieditor:update', () => scheduler.schedule());
    window.addEventListener('samieditor:recheck', () => scheduler.schedule());
    window.addEventListener('samieditor:checkstatus', updateCheckStatus);

    window.addEventListener('samiailab:languagechange', () => {
        editor.refreshTranslations();
        renderCheckStatus(currentCheckStatus);
    });
}

document.readyState === 'loading'
    ? document.addEventListener('DOMContentLoaded', initEditor)
    : initEditor();