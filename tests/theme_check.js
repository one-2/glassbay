// Run from the repo root: node tests/theme_check.js. Checks the header theme toggle script (GB 310).
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const header = fs.readFileSync('header.html', 'utf8');
const match = header.match(/<script>([\s\S]*?)<\/script>/);
assert.ok(match, 'header.html has an inline script');
const script = match[1];

function run({ prefersDark = false, stored = null, hasButton = true, throwStorage = false } = {}) {
  const store = stored === null ? {} : { theme: stored };
  const btn = hasButton ? { ariaPressed: 'false', title: '', onclick: null } : null;
  const root = { dataset: {} };
  const mq = { matches: prefersDark, onchange: null };
  const localStorage = {
    getItem(k) { if (throwStorage) throw new Error('blocked'); return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
    setItem(k, v) { if (throwStorage) throw new Error('blocked'); store[k] = String(v); },
  };
  const ctx = {
    document: {
      documentElement: root,
      querySelectorAll: () => [],
      getElementById: id => (id === 'theme-toggle' ? btn : null),
    },
    addEventListener: () => {},
    matchMedia: () => mq,
    localStorage,
  };
  vm.runInNewContext(script, ctx);
  return { root, btn, mq, store };
}

// 1. Default follows prefers-color-scheme (light and dark).
let s = run({ prefersDark: false });
assert.strictEqual(s.root.dataset.theme, undefined);
assert.strictEqual(s.btn.ariaPressed, false);
assert.strictEqual(s.btn.title, 'Switch to dark mode');

s = run({ prefersDark: true });
assert.strictEqual(s.root.dataset.theme, undefined);
assert.strictEqual(s.btn.ariaPressed, true);
assert.strictEqual(s.btn.title, 'Switch to light mode');

// 2. OS preference change updates default state until the user toggles.
s.mq.matches = false;
s.mq.onchange();
assert.strictEqual(s.btn.ariaPressed, false);

// 3. Clicking toggles and persists across reloads, overriding prefers-color-scheme.
s.btn.onclick();
assert.strictEqual(s.root.dataset.theme, 'dark');
assert.strictEqual(s.store.theme, 'dark');
assert.strictEqual(s.btn.ariaPressed, true);

const reloaded = run({ prefersDark: false, stored: s.store.theme });
assert.strictEqual(reloaded.root.dataset.theme, 'dark');
assert.strictEqual(reloaded.btn.ariaPressed, true);
reloaded.mq.matches = true;
reloaded.mq.onchange();
assert.strictEqual(reloaded.root.dataset.theme, 'dark');
reloaded.btn.onclick();
assert.strictEqual(reloaded.root.dataset.theme, 'light');
assert.strictEqual(reloaded.store.theme, 'light');
assert.strictEqual(reloaded.btn.ariaPressed, false);

// 4. Edge cases: empty input, zero count (no button), malformed/unclosed input, special tokens, blocked storage.
for (const bad of ['', '   ', '{"unclosed', '<div', 'DARK', '<|im_start|>dark<|im_end|>', '</s>']) {
  const edge = run({ prefersDark: false, stored: bad });
  assert.strictEqual(edge.root.dataset.theme, undefined, bad);
  assert.strictEqual(edge.btn.ariaPressed, false, bad);
}
assert.doesNotThrow(() => run({ hasButton: false }));
const blocked = run({ prefersDark: false, throwStorage: true });
assert.doesNotThrow(() => blocked.btn.onclick());
assert.strictEqual(blocked.root.dataset.theme, 'dark');
assert.strictEqual(blocked.btn.ariaPressed, true);

console.log('theme ok');
