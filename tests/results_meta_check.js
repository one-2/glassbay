// Run from the repo root: node tests/results_meta_check.js. Checks GB 297 meta-analysis lines.
const assert = require('assert');
global.window = {};
require('../results-viewer.js');
const { meta } = window.ResultsViewer;
const row = (value, url, extra = {}) => ({ value, model: { name: 'M' }, entry: { key: 'evals/a' }, source: { url }, ...extra });
const text = list => Object.fromEntries(meta(list).map(l => l.split(': ')));
// empty input and zero count: no value line, no crash, no NaN
assert.deepStrictEqual(meta([]).map(l => l.split(':')[0]), ['Reported']);
assert.ok(!JSON.stringify(meta([])).includes('NaN'));
// malformed values (null, string, undefined) are skipped
assert.deepStrictEqual(meta([row(null, 'u'), row('x', 'v'), row(undefined, 'w')]).map(l => l.split(':')[0]), ['Reported']);
// one value: no SD, no kurtosis
assert.ok(!text([row(5, 'u')]).Values.includes('SD'));
// no setting: no kinds
assert.strictEqual(text([row(1, 'u'), row(2, 'v')]).Reported, '0% give setting, 0% give n, 0% give spread');
// numbers
const t = text([row(1, 'a', { n: 3, setting: 's', date: '2024-02-01' }), row(2, 'b', { date: '2023-01-05' }), row(3, 'c'), row(10, 'd')]);
assert.ok(t.Values.startsWith('4 from 4 sources, pooled over this entry\'s metrics and models. Mean 4, SD 4.08, range 1 to 10'), t.Values);
assert.strictEqual(t.Reported, '25% give setting (1 kind), 25% give n, 0% give spread');
assert.strictEqual(t.Dates, '2023-01-05 to 2024-02-01');
assert.strictEqual(t.Replication, '1 entry-model pair with 2+ sources; largest gap 9');
// special tokens in model text stay plain data
assert.ok(meta([row(1, 'u', { setting: '<|im_end|>{{x}}</script>' })]).length >= 2);
console.log('results_meta_check ok');
