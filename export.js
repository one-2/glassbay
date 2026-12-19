// Export of results as CSV or JSON, in the browser. No library. Used by the results page (results.js) and the catalogue pages (catalogs.js).
// A record has the shape in docs/catalogs.md, plus `entry` ({ key, name }) as results.js and catalogs.js add it.
// Export.mount(container, { all: () => records, shown: () => records, name }) adds a small Export menu.
// "All" exports every result. "Shown" exports exactly the records the page shows after the filters of the user.
(() => {
  const COLUMNS = [
    ['entry', r => r.entry && r.entry.key], ['entry_name', r => r.entry && r.entry.name],
    ['model', r => r.model && r.model.name], ['model_hf_id', r => r.model && r.model.hf_id], ['provider', r => r.model && r.model.provider],
    ['role', r => r.role], ['metric', r => r.metric], ['value', r => r.value], ['unit', r => r.unit], ['higher_is', r => r.higher_is],
    ['n', r => r.n], ['n_unit', r => r.n_unit],
    ['spread_type', r => r.spread && r.spread.type], ['spread_low', r => r.spread && r.spread.low], ['spread_high', r => r.spread && r.spread.high], ['spread_note', r => r.spread_note],
    ['setting', r => r.setting], ['judge', r => r.judge],
    ['dataset', r => r.dataset && r.dataset.task_id], ['dataset_revision', r => r.dataset && r.dataset.revision],
    ['source_name', r => r.source && r.source.name], ['source_url', r => r.source && r.source.url], ['locator', r => r.locator], ['verified', r => r.verified && r.verified.date], ['date', r => r.date], ['notes', r => r.notes],
  ];
  // Catalogue entries (not results): { id, catalogue, name, kind, tier, links: { label: url }, added }. CSV joins links as "label: url" with " | ".
  const ENTRY_COLUMNS = [
    ['id', e => e.id], ['catalogue', e => e.catalogue], ['name', e => e.name], ['kind', e => e.kind], ['tier', e => e.tier || 'checked'],
    ['links', e => Object.entries(e.links || {}).map(([k, u]) => k + ': ' + u).join(' | ')], ['added', e => e.added],
  ];
  const entryRow = e => ({ id: e.id, catalogue: e.catalogue, name: e.name, kind: e.kind, tier: e.tier || 'checked', links: e.links || {}, added: e.added || null });
  // RFC 4180: quote a cell that holds a comma, quote, CR or LF, and double its quotes. Lines end with CRLF.
  const cell = v => { const s = v == null ? '' : String(v); return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
  const toCSV = (records, columns = COLUMNS) => [columns.map(c => c[0]), ...records.map(r => columns.map(c => c[1](r)))].map(row => row.map(cell).join(',')).join('\r\n') + '\r\n';
  const toJSON = records => JSON.stringify(records, null, 2) + '\n';
  const FORMATS = { csv: [toCSV, 'text/csv;charset=utf-8'], json: [toJSON, 'application/json;charset=utf-8'] };
  // scope 'entries' writes catalogue entries; any other scope writes results.
  const serialise = (records, format, scope, columns) => columns ? (format === 'csv' ? toCSV(records, columns) : toJSON(records)) : scope === 'entries'
    ? (format === 'csv' ? toCSV(records, ENTRY_COLUMNS) : toJSON(records.map(entryRow)))
    : FORMATS[format][0](records);

  function download(filename, text, mime) {
    const url = URL.createObjectURL(new Blob([text], { type: mime }));
    const a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // Options: all, shown (results), entries (catalogue entries, optional). A scope with 0 rows hides its buttons. With no row in any scope the menu hides.
  function mount(container, { all, shown, entries, columns, name = 'glassbay-results', allText = 'All results', shownText = 'Shown results' }) {
    const box = document.createElement('details');
    box.className = 'export';
    const summary = document.createElement('summary');
    summary.textContent = 'Export';
    const menu = document.createElement('div');
    menu.className = 'export-menu';
    box.append(summary, menu);
    const buttons = [];
    const scopes = [['entries', entries, 'Shown entries'], ['all', all, allText], ['shown', shown, shownText]].filter(s => s[1]);
    for (const [scope, get, text] of scopes) {
      for (const format of ['csv', 'json']) {
        const b = document.createElement('button');
        b.type = 'button';
        b.dataset.scope = scope; b.dataset.format = format;
        b.addEventListener('click', () => download(name + '-' + scope + '.' + format, serialise(get(), format, scope, columns), FORMATS[format][1]));
        buttons.push([b, get, text, format]);
        menu.append(b);
      }
    }
    // Labels carry the row count, so the user sees what a click writes.
    const update = () => {
      let any = false;
      for (const [b, get, text, format] of buttons) {
        const n = get().length;
        b.textContent = text + ' (' + n + ') ' + format.toUpperCase();
        b.hidden = !n;
        any = any || n > 0;
      }
      box.hidden = !any;
    };
    update();
    container.append(box);
    return { update, element: box };
  }

  const api = { COLUMNS, ENTRY_COLUMNS, toCSV, toJSON, serialise, mount };
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.Export = api;
})();
