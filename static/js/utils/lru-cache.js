/* Sámi Editor LRU cache */

export class LRUCache {
    constructor(limit = 200) {
        this.limit = limit;
        this.cache = new Map();
    }

    get(key) {
        if (!this.cache.has(key)) return undefined;

        const value = this.cache.get(key);
        this.cache.delete(key);
        this.cache.set(key, value);

        return value;
    }

    set(key, value) {
        if (this.cache.has(key)) this.cache.delete(key);
        this.cache.set(key, value);

        if (this.cache.size > this.limit) {
            const oldest = this.cache.keys().next().value;
            this.cache.delete(oldest);
        }
    }

    clear() {
        this.cache.clear();
    }

    get size() {
        return this.cache.size;
    }
}