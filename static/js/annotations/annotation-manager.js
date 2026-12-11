/* Sámi Editor annotation manager */

export class AnnotationManager {
    constructor(editor) {
        this.editor = editor;
        this.items = [];
        this.ignored = new Set();
    }

    set(items) {
        this.items = items.filter(item => !this.ignored.has(item.id));
        this.render();
    }

    clear() {
        this.items = [];
        this.render();
    }

    get(id) {
        return this.items.find(item => item.id === id);
    }

    remove(id) {
        this.items = this.items.filter(item => item.id !== id);
        this.render();
    }

    ignore(id) {
        this.ignored.add(id);
        this.remove(id);
    }

    resetIgnored() {
        this.ignored.clear();
    }

    render() {
        this.editor.renderAnnotations(this.items);
    }
}