/* Sámi Editor check scheduler */

import { TextSegmenter } from './text-segmenter.js';
import { LRUCache } from '../utils/lru-cache.js';

export class CheckScheduler {
    constructor(editor, annotations, api, options = {}) {
        this.editor = editor;
        this.annotations = annotations;
        this.api = api;
        this.segmenter = new TextSegmenter();
        this.language = options.language || 'sme';
        this.delay = options.delay ?? 600;
        this.timer = null;
        this.controller = null;
        this.version = 0;
        this.cache = new LRUCache(options.cacheSize ?? 200);
        this.previousParagraphs = new Map();
        this.paragraphAnnotations = new Map();
    }

    schedule() {
        clearTimeout(this.timer);
        this.controller?.abort();

        const version = ++this.version;
        this.setStatus('');
        this.timer = setTimeout(() => this.check(version), this.delay);
    }

    async check(version) {
        const paragraphs = this.segmenter.getParagraphs(this.editor.getDocument());
        const changed = this.segmenter.getChangedParagraphs(paragraphs, this.previousParagraphs);

        this.controller = new AbortController();
        this.setStatus('checking');

        try {
            const signal = this.controller.signal;
            const updates = await Promise.all(
                changed.map(async paragraph => ({
                    index: paragraph.index,
                    items: await this.checkParagraph(paragraph, signal)
                }))
            );

            if (version !== this.version) return;

            updates.forEach(({ index, items }) => this.paragraphAnnotations.set(index, items));

            const current = new Set(paragraphs.map(({ index }) => index));
            [...this.paragraphAnnotations.keys()].forEach(index => {
                if (!current.has(index)) this.paragraphAnnotations.delete(index);
            });

            this.previousParagraphs = this.segmenter.snapshot(paragraphs);
            this.annotations.set(this.buildAnnotations(paragraphs));
            this.setStatus('checked');
        } catch (error) {
            if (error.name === 'AbortError' || version !== this.version) return;
            console.error('Grammar check failed:', error);
            this.setStatus('error');
        }
    }

    async checkParagraph(paragraph, signal) {
        if (!paragraph.text.trim()) return [];

        const key = `${this.language}\0${paragraph.text}`;
        const cached = this.cache.get(key);
        if (cached !== undefined) return cached;

        const result = await this.api.check(paragraph.text, this.language, signal);

        const items = result.annotations || [];
        this.cache.set(key, items);
        return items;
    }

    buildAnnotations(paragraphs) {
        return paragraphs.flatMap(paragraph =>
            (this.paragraphAnnotations.get(paragraph.index) || []).map(item => ({
                ...item,
                id: `${paragraph.index}:${item.id || item.code || item.type}:${item.from}:${item.to}:${item.original}`,
                from: paragraph.from + item.from,
                to: paragraph.from + item.to
            }))
        );
    }

    setStatus(status) {
        window.dispatchEvent(new CustomEvent('samieditor:checkstatus', {
            detail: { status }
        }));
    }
}