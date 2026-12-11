/* Sámi Editor text segmenter */

export class TextSegmenter {
    getParagraphs(doc) {
        if (!doc) return [];

        const paragraphs = [];

        doc.descendants((node, pos) => {
            if (node.type.name !== 'paragraph') return;

            paragraphs.push({
                index: paragraphs.length,
                text: node.textBetween(0, node.content.size, '\n', '\n'),
                from: pos + 1
            });
        });

        return paragraphs;
    }

    getChangedParagraphs(paragraphs, previous) {
        return paragraphs.filter(({ index, text }) => previous.get(index) !== text);
    }

    snapshot(paragraphs) {
        return new Map(paragraphs.map(({ index, text }) => [index, text]));
    }
}