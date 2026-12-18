// Cross-model results page. It reads data/results.json and shows one metric and unit, or one model, at a time, as a compact list or in the results viewer table (results-viewer.js).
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
  // Model spellings that differ only in case or punctuation share one key.
  const fold = n => String(n).toLowerCase().replace(/[^a-z0-9]/g, '') || String(n);
  // GB 271: a result is verified when two labellers matched it to the paper text (data/results.json, row.verified). The page shows verified rows unless "Show unverified" is on.
  const verifiedCount = records.filter(r => r.verified).length;
  let showAll = false, pool = [], groups, models, ordered;
  const index = () => {
    pool = showAll ? records : records.filter(r => r.verified);
    groups = new Map();
    for (const r of pool) groups.set(groupKey(r), [...(groups.get(groupKey(r)) || []), r]);
    models = new Map();
    for (const r of pool) models.set(fold(r.model.name), [...(models.get(fold(r.model.name)) || []), r]);
    ordered = [...groups].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]));
  };
  index();
  // A model is labelled by its most common spelling.
  const modelLabel = list => { const c = {}; list.forEach(r => c[r.model.name] = (c[r.model.name] || 0) + 1); return Object.keys(c).sort((a, b) => c[b] - c[a])[0]; };
  const label = list => list[0].metric + (list[0].unit ? ' (' + list[0].unit + ')' : '') + ' · ' + list.length;
  // "higher is better" or "lower is better" when every record of the group says the same. Else empty.
  const directionOf = list => {
    const set = new Set(list.map(r => r.higher_is).filter(Boolean));
    return set.size === 1 && list.every(r => r.higher_is) ? ({ better: 'higher is better', worse: 'lower is better' })[[...set][0]] || '' : '';
  };

  const entryUrl = key => { const [c, id] = key.split('/'); return 'entry.html?c=' + encodeURIComponent(c) + '&id=' + encodeURIComponent(id); };
  const V = ResultsViewer;
  const columns = [
    { id: 'entry', name: 'Entry', text: r => r.entry.name, link: r => entryUrl(r.entry.key) },
    ...V.COLUMNS.filter(c => ['model', 'role', 'metric', 'value', 'n', 'spread', 'setting', 'judge', 'verified', 'source'].includes(c.id)).map(c => c.id === 'model' ? { ...c, link: r => '#model=' + encodeURIComponent(fold(r.model.name)) } : c),
  ];

  // Layout: "list" (default, compact rows) or "table" (the Grid.js viewer with column filters). One text box filters the list.
  let layout = 'list', viewerApi = null, listShown = [];
  const exporter = Export.mount(document.getElementById('export'), { all: () => pool, shown: () => layout === 'table' ? (viewerApi ? viewerApi.shown() : []) : listShown, name: 'glassbay-results' });
  const select = document.getElementById('metric');
  const viewer = document.getElementById('viewer');
  const query = document.getElementById('rl-q');
  const toggles = [...document.querySelectorAll('.rl-layout button')];
  // One control, two views. A value starts with "m" (a metric and unit) or "o" (a model).
  const group = (title, items) => { const g = document.createElement('optgroup'); g.label = title; select.append(g); items.forEach(([v, text]) => { const o = document.createElement('option'); o.value = v; o.textContent = text; g.append(o); }); };
  const options = () => {
    select.replaceChildren();
    group('By metric', ordered.map(([key, list]) => ['m' + key, label(list) + (directionOf(list) ? ' · ' + directionOf(list) : '')]));
    group('By model', [...models].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0])).map(([key, list]) => ['o' + key, modelLabel(list) + ' · ' + list.length]));
  };
  options();

  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
  const link = (text, href) => { const a = el('a', text); a.href = href; return a; };
  const safe = url => /^https:\/\//.test(url || '') ? url : null;
  // Best first: higher-is-better values descending, lower-is-better ascending. Model view: by metric, then best first.
  const best = (a, b) => (a.higher_is === 'worse' ? a.value - b.value : b.value - a.value) || 0;
  const sorted = (list, byModel) => [...list].sort((a, b) => (byModel ? a.metric.localeCompare(b.metric) : 0) || best(a, b));
  const haystack = r => [r.model.name, r.entry.name, r.metric, r.setting, r.judge, r.source.name, r.locator].join(' ').toLowerCase();
  const PAGE = 50;
  function row(r, byModel) {
    const li = el('li', null, 'rl-row');
    const main = el('div', null, 'rl-main');
    const name = el('div', null, 'rl-name');
    name.append(byModel ? el('span', r.metric) : link(r.model.name, '#model=' + encodeURIComponent(fold(r.model.name))), el('span', ' on ', 'rl-on'), link(r.entry.name, entryUrl(r.entry.key)));
    const meta = el('div', null, 'rl-meta');
    const bits = [r.setting, r.n != null && 'n ' + V.nText(r), V.spreadText(r), r.judge && 'judge ' + r.judge, r.raw && (r.raw.value !== r.value || r.raw.unit !== r.unit) && 'printed ' + r.raw.value + (r.raw.unit ? ' ' + r.raw.unit : '')].filter(Boolean);
    if (bits.length) meta.append(bits.join(' · ') + ' · ');
    const src = (r.source.name || 'Source') + (r.locator ? ', ' + r.locator : '');
    meta.append(safe(r.source.url) ? link(src, r.source.url) : src);
    main.append(name, meta);
    const value = el('div', V.valueText(r), 'rl-value');
    value.title = r.verified ? 'Two labellers matched this number to the paper text on ' + r.verified.date + '.' : 'From the paper parser. Unchecked.';
    meta.append(' ', r.verified ? el('span', 'verified ' + r.verified.date, 'result-chip') : el('span', 'unchecked', 'candidate-badge'));
    if (r.flag) { const f = el('span', '?', 'rl-flag'); f.title = r.flag; value.append(f); }
    li.append(main, value);
    return li;
  }
  function drawList(list, byModel) {
    const q = query.value.trim().toLowerCase();
    listShown = sorted(list, byModel).filter(r => !q || haystack(r).includes(q));
    const ul = el('ul', null, 'rl-list');
    const more = el('button', null, 'linkish rl-more');
    more.type = 'button';
    let n = 0;
    const page = () => { listShown.slice(n, n + PAGE).forEach(r => ul.append(row(r, byModel))); n = Math.min(n + PAGE, listShown.length); more.hidden = n >= listShown.length; more.textContent = 'Show more (' + (listShown.length - n) + ' left)'; };
    more.addEventListener('click', page);
    page();
    viewer.append(listShown.length ? ul : el('p', 'No result matches this filter.', 'rl-none'), more);
  }
  const warn = document.getElementById('rl-warn'), unverified = document.getElementById('rl-unv');
  const warnHtml = warn.cloneNode(true).childNodes; // the parser warning in the page, kept for the unverified view
  const draw = () => {
    viewer.replaceChildren();
    unverified.checked = showAll;
    // Verified view: say what is hidden. Unverified view: the parser warning.
    if (showAll) warn.replaceChildren(...[...warnHtml].map(n => n.cloneNode(true)));
    else warn.textContent = 'Showing the ' + verifiedCount + ' of ' + records.length + ' results that two labellers matched to the paper text. A paper parser read the rest, and it is unreliable. Turn on "Show unverified" to see them.';
    const byModel = select.value[0] === 'o';
    const list = select.value ? (byModel ? models : groups).get(select.value.slice(1)) : null;
    toggles.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.view === layout)));
    if (!list) { status.textContent = 'No verified results yet.'; viewerApi = null; listShown = []; exporter.update(); return; }
    const papers = new Set(list.map(r => r.source.url)).size;
    status.textContent = list.length + (list.length === 1 ? ' result' : ' results') + ' from ' + papers + (papers === 1 ? ' paper' : ' papers');
    query.closest('label').hidden = layout === 'table';
    if (layout === 'table') viewerApi = V.mount(viewer, list, { columns: columns.filter(c => c.id !== (byModel ? '' : 'metric')), onChange: exporter.update });
    else drawList(list, byModel);
    exporter.update();
  };
  query.addEventListener('input', draw);
  // The view lives in the URL hash (#metric=...&unit=..., or #model=<key>, plus &layout=table and &unverified=1), so a view can be shared and Back works.
  // An unknown or unclosed hash falls back to the default.
  const fromHash = () => {
    const params = new URLSearchParams(location.hash.slice(1));
    const m = params.get('model');
    const key = (params.get('metric') || '') + '\u0000' + (params.get('unit') || '');
    const all = params.get('unverified') === '1';
    if (all !== showAll) { showAll = all; index(); options(); }
    return { key: m && models.has(m) ? 'o' + m : groups.has(key) ? 'm' + key : null, layout: params.get('layout') === 'table' ? 'table' : 'list' };
  };
  const toHash = () => {
    const key = select.value.slice(1);
    const [metric, unit] = key.split('\u0000');
    const params = new URLSearchParams(select.value[0] === 'o' ? { model: key } : { metric });
    if (select.value[0] === 'm' && unit) params.set('unit', unit);
    if (layout === 'table') params.set('layout', 'table');
    if (showAll) params.set('unverified', '1');
    return '#' + params;
  };
  const go = () => { draw(); if (location.hash !== toHash()) location.hash = toHash(); };
  select.addEventListener('change', () => { query.value = ''; go(); });
  toggles.forEach(b => b.addEventListener('click', () => { layout = b.dataset.view; go(); }));
  unverified.addEventListener('change', () => { showAll = unverified.checked; index(); options(); query.value = ''; go(); });
  const apply = () => { const h = fromHash(); const key = h.key || select.options[0]?.value || ''; if (key !== select.value || h.layout !== layout || unverified.checked !== showAll) { select.value = key; layout = h.layout; draw(); } };
  window.addEventListener('hashchange', apply);
  document.getElementById('metric-pick').hidden = false;
  const h = fromHash();
  if (h.key) select.value = h.key;
  layout = h.layout;
  draw();
})();
