// Run from the repo root: node tests/entry_results_check.js. Checks GB 314 entry results separation.
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const source = fs.readFileSync('catalogs.js', 'utf8');

class Node {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.className = '';
    this.id = '';
    this.href = '';
    this.title = '';
    this.content = '';
    this.type = '';
    this.open = false;
    this.hidden = false;
    this.children = [];
    this.attrs = {};
    this.dataset = {};
    this.parentNode = null;
    this._text = '';
  }
  get textContent() {
    return this._text + this.children.map(c => c.textContent).join('');
  }
  set textContent(v) {
    this._text = v == null ? '' : String(v);
    this.children = [];
  }
  get firstChild() { return this.children[0] || null; }
  replaceChildren(...items) { this.children = []; this._text = ""; this.append(...items); }
  append(...items) {
    for (const item of items) {
      if (item == null) continue;
      const child = typeof item === 'object' ? item : Object.assign(new Node('#TEXT'), { _text: String(item) });
      child.parentNode = this;
      this.children.push(child);
    }
  }
  after(...items) {
    if (!this.parentNode) return;
    const idx = this.parentNode.children.indexOf(this);
    const nodes = items.filter(x => x != null).map(item => typeof item === 'object' ? item : Object.assign(new Node('#TEXT'), { _text: String(item) }));
    nodes.forEach(n => { n.parentNode = this.parentNode; });
    this.parentNode.children.splice(idx + 1, 0, ...nodes);
  }
  remove() {
    if (!this.parentNode) return;
    this.parentNode.children = this.parentNode.children.filter(c => c !== this);
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] ?? null; }
  addEventListener() {}
  closest() { return null; }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  querySelectorAll(sel) {
    const out = [];
    const cls = sel.startsWith('.') ? sel.slice(1) : null;
    const walk = n => {
      for (const c of n.children || []) {
        if (cls ? (c.className || '').split(/\s+/).includes(cls) : c.tagName === sel.toUpperCase()) out.push(c);
        walk(c);
      }
    };
    walk(this);
    return out;
  }
}
const makeNode = tag => new Node(tag);

async function renderEntry(entry, scores) {
  const entryBox = makeNode('div');
  entryBox.id = 'entry';
  const status = makeNode('p');
  status.id = 'status';
  const back = makeNode('a');
  back.id = 'back';
  const canonical = makeNode('link');
  canonical.href = 'https://example.test/entry.html';
  const ogUrl = makeNode('meta');
  const ogTitle = makeNode('meta');
  const head = makeNode('head');
  const main = makeNode('main');
  main.append(back, status, entryBox);
  const byId = { entry: entryBox, status, back };

  const spec = {
    guardrails: {
      title: 'Guardrails',
      entry_fields: ['params', 'base_model', 'license', 'inference', 'subjects'],
      filters: ['kind', 'subject'],
      kinds: { classifier: 'Classifies inputs and outputs.' },
      kind_emoji: { classifier: '' },
      fields: { access: { type: 'enum', required: true } },
    },
  };
  const payload = { spec, size_buckets: [], entries: { guardrails: [entry] }, results: scores == null ? {} : { ['guardrails/' + entry.id]: scores } };

  const document = {
    title: '',
    body: { dataset: { page: 'entry' } },
    head,
    createElement: makeNode,
    getElementById: id => byId[id] || null,
    querySelector: sel => {
      if (sel === 'link[rel=canonical]') return canonical;
      if (sel === 'meta[property="og:url"]') return ogUrl;
      if (sel === 'meta[property="og:title"]') return ogTitle;
      if (sel === 'main') return main;
      return null;
    },
    querySelectorAll: () => [],
  };

  const context = {
    Node,
    URL,
    URLSearchParams,
    document,
    location: { search: '?c=guardrails&id=' + encodeURIComponent(entry.id), href: 'https://example.test/entry.html', origin: 'https://example.test', hash: '' },
    fetch: url => Promise.resolve({
      ok: url.startsWith('data/'),
      status: url.startsWith('data/') ? 200 : 404,
      json: () => Promise.resolve(url.startsWith('data/') ? payload : {}),
    }),
  };

  vm.runInNewContext(source, context);
  await new Promise(r => setTimeout(r, 20));
  return entryBox;
}

const baseEntry = {
  id: 'demo-guard',
  name: 'Demo Guard',
  type: 'Classifier',
  kind: 'classifier',
  tags: ['safety'],
  behavior: 'Checks prompts.',
  setup: 'Run locally.',
  evidence: 'Paper table 1.',
  limitation: 'English only.',
  links: { Paper: 'https://example.org/paper' },
  details: { access: 'public' },
  inference: [],
  inference_base: [],
  subjects: [],
  source: { organisation: 'Org', published: '2026-01-01' },
  added: '2026-01-01',
};

(async () => {
  // 1. Entry with results: two separate top-level cards in #entry; .card-sheet has no results-section.
  const withScores = await renderEntry(baseEntry, [
    { role: 'guardrail', metric: 'F1', value: 0.85, unit: 'fraction', higher_is: 'better', n: 100, model: { name: 'Demo Guard' }, source: { name: 'Paper A', url: 'https://example.org/a' }, locator: 'Table 1', verified: { date: '2026-12-18' } },
  ]);
  assert.strictEqual(withScores.children.length, 2);
  const [infoCard, resultsCard] = withScores.children;
  assert.strictEqual(infoCard.tagName, 'ARTICLE');
  assert.ok(infoCard.className.includes('entry full'));
  assert.strictEqual(infoCard.querySelector('.card-sheet').querySelector('.results-section'), null);
  assert.strictEqual(resultsCard.tagName, 'SECTION');
  assert.strictEqual(resultsCard.id, 'entry-results');
  assert.ok(resultsCard.className.includes('entry full results-section'));
  assert.strictEqual(resultsCard.querySelector('.entry-head').querySelector('h2').textContent, 'Results');
  assert.strictEqual(resultsCard.querySelector('.entry-head').querySelector('.results-summary').textContent, '1 result from 1 paper, 1 verified');

  // 2. Empty input (no results): only the information card renders.
  const emptyScores = await renderEntry(baseEntry, []);
  assert.strictEqual(emptyScores.children.length, 1);
  assert.strictEqual(emptyScores.children[0].tagName, 'ARTICLE');
  assert.strictEqual(emptyScores.querySelector('.results-section'), null);

  // 3. Zero count (value: 0, n: 0): separate results card renders 0 and n = 0.
  const zeroScores = await renderEntry(baseEntry, [
    { role: 'guardrail', metric: 'alert rate', value: 0, unit: '%', n: 0, model: { name: 'Demo Guard' }, source: { name: 'Paper Z', url: 'https://example.org/z' }, locator: 'Table 2', verified: { date: '2026-12-18' } },
  ]);
  assert.strictEqual(zeroScores.children.length, 2);
  const zeroText = zeroScores.children[1].textContent;
  assert.ok(zeroText.includes('0%'));
  assert.ok(zeroText.includes('n = 0'));

  // 4. Malformed / unclosed input and 5. Special tokens in model text.
  const weirdScores = await renderEntry(baseEntry, [
    { role: 'guardrail', metric: '<div>unclosed', value: 12, unit: '', setting: '<script>alert(1)</script>', n: null, model: { name: '<|endoftext|> model' }, source: null, locator: null, verified: { date: '2026-12-18' } },
  ]);
  assert.strictEqual(weirdScores.children.length, 2);
  const weirdCard = weirdScores.children[1];
  assert.strictEqual(weirdCard.querySelectorAll('script').length, 0);
  assert.strictEqual(weirdCard.querySelectorAll('div').length, 2); // .entry-head and the results content box
  assert.ok(weirdCard.textContent.includes('<|endoftext|> model'));
  assert.ok(weirdCard.textContent.includes('<div>unclosed'));
  assert.ok(weirdCard.textContent.includes('<script>alert(1)</script>'));
  assert.ok(weirdCard.textContent.includes('Unknown') === false); // model name present; missing source falls back to 'Source'
  assert.ok(weirdCard.textContent.includes('Source'));
  assert.strictEqual(weirdCard.querySelector('.results-summary').textContent, '1 result from 0 papers, 1 verified');

  console.log('entry results ok');
})();
