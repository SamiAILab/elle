/* Sámi Editor contextual review API */

export class ContextApi {
    constructor(request = (url, options) => fetch(url, options)) {
        this.request = request;
    }

    async review(text, { explanationLanguage = 'en', mode = 'gemini', signal } = {}) {
        const response = await this.request('/api/context', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify({ text, language: 'sme', explanation_language: explanationLanguage, mode }),
            signal
        });

        if (!response.ok) {
            const error = new Error('Context review unavailable');
            error.status = response.status;
            throw error;
        }

        const result = await response.json();
        if (!Array.isArray(result?.review?.issues)) throw new Error('Invalid contextual review response');
        return result;
    }
}