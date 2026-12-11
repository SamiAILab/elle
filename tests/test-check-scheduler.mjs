
/* Sámi Editor check scheduler regression test */

import assert from 'node:assert/strict';
import { CheckScheduler } from '../static/js/checking/check-scheduler.js';

const statuses = [];
globalThis.window = {
    dispatchEvent: event => statuses.push(event.detail.status)
};

const requests = [];
const api = {
    check: () => new Promise((resolve, reject) => requests.push({ resolve, reject }))
};
const annotations = { set: () => {} };
const editor = { getDocument: () => ({}) };
const scheduler = new CheckScheduler(editor, annotations, api);

scheduler.segmenter.getParagraphs = () => [{ index: 0, text: 'Mun hálat.', from: 1 }];
scheduler.segmenter.getChangedParagraphs = paragraphs => paragraphs;

// An old failed request must not override a newer successful check.
const oldCheck = scheduler.check(++scheduler.version);
const newCheck = scheduler.check(++scheduler.version);

assert.equal(requests.length, 2);

requests[1].resolve({ annotations: [] });
await newCheck;
assert.equal(statuses.at(-1), 'checked');

requests[0].reject(new Error('Old request failed after a newer success'));
await oldCheck;
assert.equal(statuses.at(-1), 'checked');

console.log('CheckScheduler stale status regression passed.');
