/* Sámi Editor word information API */

export class WordInfoApi {
    async get(word, language = 'sme', signal = null) {
        const response = await fetch('/api/word-info', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ word, language }),
            signal
        });

        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(data.error || `Word information failed (${response.status})`);
        }

        return data;
    }
}