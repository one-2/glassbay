// Cross-model results page. It reads data/results.json and shows one metric and unit, or one model, at a time, in the results viewer (results-viewer.js).
(async () => {
  const BUILD = '__BUILD__';
  const status = document.getElementById('status');
  let data;
  try {
    const r = await fetch('data/results.json?v=' + BUILD);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    data = await r.json();
  } catch (err) {
    status.textContent = 'The data did not load (' + err.message + '). Reload the page, or read the ';
    const link = document.createElement('a');
    link.href = 'https://github.com/one-2/glassbay/tree/main/catalogs/_results';
    link.textContent = 'raw data on GitHub';
    status.append(link, '.');
    return;
  }
  const { names, results = {} } = data;
  // One record for each result, with the entry it belongs to.
  const records = Object.entries(results).flatMap(([key, list]) => list.map(r => ({ ...r, entry: { key, name: names[key] || key } })));
  if (!records.length) { status.textContent = 'No results yet.'; return; }

  // Only records with the same metric and unit share a table.
  const groupKey = r => r.metric + '\u0000' + (r.unit || '');
  const groups = new Map();
  for (const r of records) groups.set(groupKey(r), [...(groups.get(groupKey(r)) || []), r]);
  // Model spellings that differ only in case or punctuation share one key.
  const fold = n => String(n).toLowerCase().replace(/[^a-z0-9]/g, '') || String(n);
  const models = new Map();
  for (const r of records) models.set(fold(r.model.name), [...(models.get(fold(r.model.name)) || []), r]);
  // A model is labelled by its most common spelling.
  const modelLabel = list => { const c = {}; list.forEach(r => c[r.model.name] = (c[r.model.name] || 0) + 1); return Object.keys(c).sort((a, b) => c[b] - c[a])[0]; };
  const label = list => list[0].metric + (list[0].unit ? ' (' + list[0].unit + ')' : '') + ' · ' + list.length;
  // "higher is better" or "lower is better" when every record of the group says the same. Else empty.
  const directionOf = list => {
    const set = new Set(list.map(r => r.higher_is).filter(Boolean));
    return set.size === 1 && list.every(r => r.higher_is) ? ({ better: 'higher is better', worse: 'lower is better' })[[...set][0]] || '' : '';
  };
  const ordered = [...groups].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]));

  const entryUrl = key => { const [c, id] = key.split('/'); return 'entry.html?c=' + encodeURIComponent(c) + '&id=' + encodeURIComponent(id); };
  const V = ResultsViewer;
  const columns = [
    { id: 'entry', name: 'Entry', text: r => r.entry.name, link: r => entryUrl(r.entry.key) },
    ...V.COLUMNS.filter(c => ['model', 'role', 'metric', 'value', 'n', 'spread', 'setting', 'judge', 'source'].includes(c.id)).map(c => c.id === 'model' ? { ...c, link: r => '#model=' + encodeURIComponent(fold(r.model.name)) } : c),
  ];

  // The export menu. "All" is every record of every metric. "Shown" is the rows of the table now, after the column filters.
  let viewerApi = null;
  const exporter = Export.mount(document.getElementById('export'), { all: () => records, shown: () => viewerApi ? viewerApi.shown() : [], name: 'glassbay-results' });
  const select = document.getElementById('metric');
  const viewer = document.getElementById('viewer');
  // One control, two views. A value starts with "m" (a metric and unit) or "o" (a model).
  const group = (title, items) => { const g = document.createElement('optgroup'); g.label = title; select.append(g); items.forEach(([v, text]) => { const o = document.createElement('option'); o.value = v; o.textContent = text; g.append(o); }); };
  group('By metric', ordered.map(([key, list]) => ['m' + key, label(list) + (directionOf(list) ? ' · ' + directionOf(list) : '')]));
  group('By model', [...models].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0])).map(([key, list]) => ['o' + key, modelLabel(list) + ' · ' + list.length]));
  const draw = () => {
    viewer.replaceChildren();
    const byModel = select.value[0] === 'o';
    const list = (byModel ? models : groups).get(select.value.slice(1));
    const papers = new Set(list.map(r => r.source.url)).size;
    const what = byModel ? modelLabel(list) : label(list).split(' · ')[0] + (directionOf(list) ? ' (' + directionOf(list) + ')' : '');
    status.textContent = list.length + (list.length === 1 ? ' result' : ' results') + ' from ' + papers + (papers === 1 ? ' paper' : ' papers') + ' for ' + what + '. ' + groups.size + ' metric and unit pairs and ' + models.size + ' models in all.';
    viewerApi = V.mount(viewer, list, { columns: columns.filter(c => c.id !== (byModel ? '' : 'metric')), onChange: exporter.update });
    exporter.update();
  };
  // The selected metric lives in the URL hash (#metric=...&unit=...), so a view can be shared and Back works.
  // A model view uses #model=<key>. An unknown or unclosed hash falls back to the default.
  const fromHash = () => {
    const params = new URLSearchParams(location.hash.slice(1));
    const m = params.get('model');
    const key = (params.get('metric') || '') + '\u0000' + (params.get('unit') || '');
    return m && models.has(m) ? 'o' + m : groups.has(key) ? 'm' + key : null;
  };
  const toHash = () => {
    const key = select.value.slice(1);
    if (select.value[0] === 'o') return '#' + new URLSearchParams({ model: key });
    const [metric, unit] = key.split('\u0000');
    const params = new URLSearchParams({ metric });
    if (unit) params.set('unit', unit);
    return '#' + params;
  };
  select.addEventListener('change', () => { draw(); if (location.hash !== toHash()) location.hash = toHash(); });
  const defaultKey = select.value;
  window.addEventListener('hashchange', () => { const key = fromHash() || defaultKey; if (key !== select.value) { select.value = key; draw(); } });
  document.getElementById('metric-pick').hidden = false;
  select.value = fromHash() || select.value;
  draw();
})();
