// GB 266: the card eval table shows its rows when data/evalcards.json fails to load.
const fs = require('fs');
const assert = require('assert');
const src = fs.readFileSync('catalogs.js', 'utf8');
const start = src.indexOf('  function cardEvals(entry)');
const end = src.indexOf('  function resultsSection');
assert(start > 0 && end > start);
class Node {
  constructor(tag) { this.tag = tag; this.kids = []; this.textContent = ''; this.className = ''; }
  append(...k) { this.kids.push(...k); }
  all(tag, out = []) { if (this.tag === tag) out.push(this); this.kids.forEach(k => k instanceof Node && k.all(tag, out)); return out; }
}
const el = (tag, text, cls) => { const n = new Node(tag); if (text) n.textContent = text; if (cls) n.className = cls; return n; };
const run = fetchImpl => {
  const factory = new Function('el', 'entryUrl', 'fetch', 'BUILD', src.slice(start, end) + '; return cardEvals;');
  return factory(el, (c, id) => c + '/' + id, fetchImpl, 'x');
};
const entry = rows => ({id: 'm1', details: {reports_evals: rows}});
const rows = [{id: 'cybench', section: 'S1', result: '5%', setup: 'pass@1'}, {name: '<script>', section: 'S2', link: 'https://example.org/a.pdf#page=2'}];
const tick = () => new Promise(r => setTimeout(r, 0));
(async () => {
  for (const [label, f] of [['network error', () => Promise.reject(new Error('down'))], ['HTTP 404', () => Promise.resolve({ok: false, status: 404})],
      ['malformed json', () => Promise.resolve({ok: true, json: () => Promise.reject(new Error('bad json'))})]]) {
    const box = run(f)(entry(rows)); await tick(); await tick();
    assert.strictEqual(box.all('tr').length, 3, label);   // header + 2 rows
    assert.strictEqual(box.all('p').some(p => /failed to load/.test(p.textContent)), true, label);
  }
  const ok = run(() => Promise.resolve({ok: true, json: () => Promise.resolve({cards: {m1: [{id: 'cybench', name: 'Cybench'}]}})}))(entry(rows)); await tick(); await tick();
  assert.strictEqual(ok.all('a')[0].textContent, 'Cybench');   // name added after fetch
  const empty = run(() => Promise.resolve({ok: true, json: () => Promise.resolve({})}))(entry([])); await tick(); await tick();
  assert.strictEqual(empty.all('tr').length, 1);   // empty list: header only
  const odd = run(() => Promise.resolve({ok: true, json: () => Promise.resolve({cards: null})}))(entry(rows)); await tick(); await tick();
  assert.strictEqual(odd.all('a')[0].textContent, 'cybench');   // no names: id stays
  assert.strictEqual(odd.all('td')[4].textContent, '<script>');   // special tokens stay text
})().catch(e => { console.error(e); process.exit(1); });
