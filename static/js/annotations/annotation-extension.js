/* Sámi Editor annotations */

import { Decoration, Extension } from 'https://esm.sh/@tiptap/core@3';

export const AnnotationExtension = Extension.create({
    name: 'annotations',

    addStorage() {
        return { items: [] };
    },

    addCommands() {
        return {
            setAnnotations: annotations => ({ editor, commands }) => {
                editor.storage.annotations.items = annotations;
                commands.updateDecorations('annotations');
                return true;
            }
        };
    },

    addDecorations() {
        return {
            update: 'manual',

            create: ({ editor }) =>
                editor.storage.annotations.items.map(item =>
                    Decoration.Inline(item.from, item.to, {
                        class: `editor-annotation editor-annotation-${item.type}`,
                        'data-annotation-id': item.id
                    })
                )
        };
    }
});