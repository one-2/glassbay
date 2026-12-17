// Run by tests/test_catalogs.py with node. Loads export.js and results-viewer.js with a tiny fake DOM and a fake Grid.js.
// Prints one JSON line: row counts of the filtered view and of each export.
const path = require('path');
const root = path.resolve(__dirname, '..');
class Node {
  constructor(tag) { this.tag = tag; this.children = []; this.listeners = {}; this.dataset = {}; this.attrs = {}; this.hidden = false; this.value = ''; this.textContent = ''; }
  append(...kids) { this.children.push(...kids); }
  replaceChildren(...kids) { this.children = kids; }
  setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
  fire(type) { for (const fn of this.listeners[type] || []) fn({}); }
  click() { this.fire('click'); }
  remove() {}
  all(tag) { return [this, ...this.children.flatMap(c => c.all ? c.all(tag) : [])].filter(n => n.tag === tag); }
}
const downloads = [];
global.document = { createElement: tag => new Node(tag), body: new Node('body') };
global.URL = { createObjectURL: blob => { downloads.push(blob); return 'blob:x'; }, revokeObjectURL() {} };
global.Blob = class { constructor(parts, opts) { this.text = parts.join(''); this.type = opts.type; } };
global.gridjs = { h: () => null, Grid: class { constructor(c) { this.config = c; } render() {} updateConfig(c) { this.config = { ...this.config, ...c }; return this; } forceRender() {} } };
global.window = global;
const Exp = require(path.join(root, 'export.js'));
require(path.join(root, 'fuzzy.js'));
require(path.join(root, 'results-viewer.js'));

// Fake records. Some values hold commas, quotes and line breaks, which CSV must quote.
const records = Array.from({ length: 25 }, (_, i) => ({
  entry: { key: 'evals/e' + (i % 5), name: 'Eval, "' + (i % 5) + '"' }, model: { name: i % 3 ? 'Model A' : 'Model B\nline', hf_id: null, provider: null },
  role: 'subject', metric: 'accuracy', value: i, unit: '%', n: 100, spread: null, spread_note: 'a, b', setting: i % 2 ? 'zero-shot' : 'few-shot', judge: null,
  source: { name: 'Paper', url: 'https://example.org/' + i }, locator: 'Table 1', notes: 'x',
}));
const csvRows = text => {  // Minimal RFC 4180 reader, to count rows.
  let rows = 0, quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (ch === '"') { if (quoted && text[i + 1] === '"') i++; else quoted = !quoted; }
    else if (ch === '\n' && !quoted) rows++;
  }
  return rows - 1;  // minus the header
};

const container = new Node('div');
const viewer = ResultsViewer.mount(container, records, { columns: ResultsViewer.COLUMNS.filter(c => ['model', 'value', 'setting'].includes(c.id)), onChange: () => exporter.update() });
const exporter = Exp.mount(new Node('div'), { all: () => records, shown: () => viewer.shown(), name: 'test' });
const filterInputs = container.all('input');
const setFilter = (i, v) => { filterInputs[i].value = v; filterInputs[i].fire('input'); };
const out = { total: records.length };
setFilter(2, 'few');  // Setting column
out.viewShown = viewer.shown().length;
out.viewCountText = container.all('p').find(p => p.className === 'rv-count').textContent;
const button = (scope, format) => exporter.element.all('button').find(b => b.dataset.scope === scope && b.dataset.format === format);
for (const scope of ['all', 'shown']) for (const format of ['csv', 'json']) {
  button(scope, format).click();
  const text = downloads[downloads.length - 1].text;
  out[scope + '_' + format] = format === 'csv' ? csvRows(text) : JSON.parse(text).length;
}
out.label = button('shown', 'csv').textContent;

// Entry export (GB 197 item 1) and hiding at 0 rows (item 8).
let entryRows = [
  { id: 'a', catalogue: 'evals', name: 'Eval, "A"\nline', kind: 'qa', links: { Paper: 'https://x.org/p?a=1,2', Code: 'https://x.org/c' }, added: '2026-01-02' },
  { id: 'b', catalogue: 'evals', name: '</script> {{x}}', kind: 'qa', tier: 'candidate', links: null },  // malformed: no links, no added
];
const ex2 = Exp.mount(new Node('div'), { entries: () => entryRows, name: 'e' });
const eb = f => ex2.element.all('button').find(b => b.dataset.scope === 'entries' && b.dataset.format === f);
out.entryButtons = ex2.element.all('button').length;
eb('csv').click();
const ecsv = downloads[downloads.length - 1].text;
out.entryCsvRows = csvRows(ecsv);
out.entryCsvHeader = ecsv.split('\r\n')[0];
eb('json').click();
const ejson = JSON.parse(downloads[downloads.length - 1].text);
out.entryJson = [ejson.length, ejson[0].name, ejson[0].tier, ejson[1].tier, JSON.stringify(ejson[1].links), ejson[1].added];
out.entryLabel = eb('csv').textContent;
entryRows = [];  // zero rows: buttons and menu hide
ex2.update();
out.zeroHidden = [eb('csv').hidden, eb('json').hidden, ex2.element.hidden];
out.emptySerialise = [Exp.serialise([], 'csv', 'entries'), Exp.serialise([], 'json', 'entries')];
console.log(JSON.stringify(out));
