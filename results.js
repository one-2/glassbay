// Cross-model results page. It reads `results` from catalogs.json and shows one metric and unit at a time, in the results viewer (results-viewer.js).
(async () => {
  const status = document.getElementById('status');
  let data;
  try {
    const r = await fetch('catalogs.json');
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
  const { entries, results = {} } = data;
  const names = {};
  for (const [catalog, list] of Object.entries(entries)) for (const e of list) names[catalog + '/' + e.id] = e.name;
  // One record for each result, with the entry it belongs to.
  const records = Object.entries(results).flatMap(([key, list]) => list.map(r => ({ ...r, entry: { key, name: names[key] || key } })));
  if (!records.length) { status.textContent = 'No results yet.'; return; }

  // Only records with the same metric and unit share a table.
  const groupKey = r => r.metric + '\u0000' + (r.unit || '');
  const groups = new Map();
  for (const r of records) groups.set(groupKey(r), [...(groups.get(groupKey(r)) || []), r]);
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
    ...V.COLUMNS.filter(c => ['model', 'role', 'value', 'n', 'spread', 'setting', 'judge', 'source'].includes(c.id)),
  ];

  // The export menu. "All" is every record of every metric. "Shown" is the rows of the table now, after the column filters.
  let viewerApi = null;
  const exporter = Export.mount(document.getElementById('export'), { all: () => records, shown: () => viewerApi ? viewerApi.shown() : [], name: 'glassbay-results' });
  const select = document.getElementById('metric');
  const viewer = document.getElementById('viewer');
  ordered.forEach(([key, list], i) => { const o = document.createElement('option'); o.value = key; o.textContent = label(list) + (directionOf(list) ? ' · ' + directionOf(list) : ''); select.append(o); });
  const draw = () => {
    viewer.replaceChildren();
    const list = groups.get(select.value);
    const papers = new Set(list.map(r => r.source.url)).size;
    status.textContent = list.length + (list.length === 1 ? ' result' : ' results') + ' from ' + papers + (papers === 1 ? ' paper' : ' papers') + ' for ' + label(list).split(' · ')[0] + (directionOf(list) ? ' (' + directionOf(list) + ')' : '') + '. ' + groups.size + ' metric and unit pairs in all.';
    viewerApi = V.mount(viewer, list, { columns, onChange: exporter.update });
    exporter.update();
  };
  // The selected metric lives in the URL hash (#metric=...&unit=...), so a view can be shared and Back works.
  const keyOf = list => list[0].metric + '\u0000' + (list[0].unit || '');
  const fromHash = () => {
    const params = new URLSearchParams(location.hash.slice(1));
    const key = (params.get('metric') || '') + '\u0000' + (params.get('unit') || '');
    return groups.has(key) ? key : null;
  };
  const toHash = () => {
    const [metric, unit] = select.value.split('\u0000');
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
