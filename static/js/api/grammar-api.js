/* Sámi Editor grammar API */

export class GrammarApi {
    async check(text, language = 'sme', signal = null) {
        const response = await fetch('/api/check', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text, language }),
            signal
        });

        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(data.error || `Grammar check failed (${response.status})`);
        }

        return data;
    }
}