// Run from the repo root: node tests/fuzzy_check.js. Checks fuzzy.js (GB 198).
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const window = {};
vm.runInNewContext(fs.readFileSync('fuzzy.js', 'utf8'), { window });
const { query, score, distance } = window.Fuzzy;
const s = (hay, q) => score(hay.toLowerCase(), query(q));

// The two examples in the issue
assert.ok(s('Jailbreak robustness benchmark', 'jailbrake') > 0);
assert.ok(s('Claude Sonnet 4.5 system card', 'sonet 4.5') > 0);
// Exact ranks above a typo match
assert.strictEqual(s('jailbreak', 'jailbreak'), 100);
assert.ok(s('jailbreak', 'jailbrake') < 100);
assert.ok(s('jailbreak', 'jailbrak') < 100 && s('jailbreak', 'jailbrak') > 0);   // distance 1
// Half-typed word with a typo
assert.ok(s('sonnet 4.5', 'sonet') > 0);   // 5 characters: distance 1 to the word start 'sonne' or to 'sonnet'
assert.ok(s('sonnet', 'sonne') === 100);
// No match
assert.strictEqual(s('jailbreak', 'zebra'), 0);
assert.strictEqual(s('jailbreak', 'cat'), 0);   // 3 characters: exact only
assert.strictEqual(s('dog', 'cat'), 0);
// Every token must match
assert.strictEqual(s('jailbreak robustness', 'jailbrake zebra'), 0);
assert.ok(s('jailbreak robustness', 'jailbrake robustnes') > 0);
// Empty input and zero count
assert.strictEqual(query('').length, 0);
assert.strictEqual(query('   ').length, 0);
assert.strictEqual(score('anything', []), 100);
assert.strictEqual(s('', 'jailbreak'), 0);
assert.strictEqual(s('', ''), 100);
// Malformed or unclosed input and special tokens in model text. Nothing throws, and the characters count as text.
for (const q of ['(', '[unclosed', '"quote', '\\', '.*', '<|im_start|>', '</s>', '{{x}}', 'a'.repeat(5000), '\u0000', 'ü ß 日本語']) {
  assert.doesNotThrow(() => s('<|im_start|> Claude [INST] </s> sonnet', q), q);
}
assert.ok(s('<|im_start|> system', '<|im_start|>') === 100);
assert.strictEqual(s('<|im_start|> system', '<|im_end|>'), 0);
assert.strictEqual(s('a b', '.*'), 0);   // not a regular expression
// Distance: swap of neighbours costs 1; bound returns max + 1
assert.strictEqual(distance('ab', 'ba', 2), 1);
assert.strictEqual(distance('abcdef', 'uvwxyz', 2), 3);
console.log('fuzzy ok');
