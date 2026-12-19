// Results table viewer. It wraps the vendored Grid.js (vendor/gridjs/) and adds column filters and a row-detail panel.
// Used by the entry page (catalogs.js) and the cross-model results page (results.js).
// ResultsViewer.mount(container, records, { columns, pageSize }) draws the viewer. Each record has the shape in docs/catalogs.md.
(() => {
  const SPREAD = { ci95: '95% CI', sd: 'SD', se: 'SE', range: 'Range' };
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const valueText = r => String(r.value) + (r.unit ? (r.unit === '%' ? '' : ' ') + r.unit : '');
  const nText = r => r.n == null ? '?' : r.n + (r.n_unit ? ' ' + r.n_unit : '');
  const spreadText = r => r.spread ? (SPREAD[r.spread.type] || r.spread.type) + ' ' + r.spread.low + ' to ' + r.spread.high : r.spread_note || '';
  // Unknown values sort last in ascending order.
  // Grid.js truncates the result of a compare function to an integer, so this returns -1, 0 or 1.
  const byNumber = (a, b) => a == null ? (b == null ? 0 : 1) : b == null ? -1 : Math.sign(a - b);

  // A column has: id, name, text(r) for filter and display, sort(r) for a number sort key (optional), num (right-aligned), link(r) (optional URL).
  const COLUMNS = [
    { id: 'model', name: 'Model', text: r => r.model.canonical || r.model.name },
    { id: 'role', name: 'Role', text: r => r.role },
    { id: 'metric', name: 'Metric', text: r => r.metric },
    { id: 'value', name: 'Value', text: valueText, sort: r => r.value, num: true },
    { id: 'n', name: 'n', text: nText, sort: r => r.n, num: true },
    { id: 'spread', name: 'Spread', text: r => spreadText(r) || 'Not stated', num: true },
    { id: 'setting', name: 'Setting', text: r => r.setting || '' },
    { id: 'judge', name: 'Judge', text: r => r.judge || '' },
    { id: 'verified', name: 'Verified', text: r => r.verified ? r.verified.date : '' },
    { id: 'source', name: 'Source', text: r => (r.source.name || 'Source') + ' · ' + r.locator, link: r => r.source.url },
  ];

  // GB 297: meta-analysis lines for the rows of one metric. A line with no data is left out.
  const meta = (list, fold = String) => {
    let u;
    const num = x => +x.toFixed(2), pct = f => Math.round(100 * list.filter(f).length / (list.length || 1)) + '%';
    const v = list.map(r => r.value).filter(Number.isFinite), n = v.length, mean = v.reduce((a, b) => a + b, 0) / n;
    const sd = Math.sqrt(v.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1));
    const by = {}; list.forEach(r => (by[r.metric + '|' + fold(r.model.name)] ||= []).push(r));
    const reps = Object.values(by).map(g => g.filter(r => Number.isFinite(r.value))).filter(g => new Set(g.map(r => r.source.url)).size > 1);
    const gap = Math.max(0, ...reps.map(g => Math.max(...g.map(r => r.value)) - Math.min(...g.map(r => r.value))));
    const k = new Set(list.map(r => r.setting).filter(Boolean)).size, dates = list.map(r => r.date).filter(Boolean).sort();
    return [
      n && 'Values: ' + n + ' from ' + (u = new Set(list.map(r => r.source.url)).size) + (u > 1 ? ' sources' : ' source') + ', pooled over this entry\'s metrics and models. Mean ' + num(mean) + (n > 1 ? ', SD ' + num(sd) : '') + ', range ' + num(Math.min(...v)) + ' to ' + num(Math.max(...v)),
      'Reported: ' + pct(r => r.setting) + ' give setting' + (k ? ' (' + k + (k > 1 ? ' kinds)' : ' kind)') : '') + ', ' + pct(r => r.n != null) + ' give n, ' + pct(r => r.spread || r.spread_note) + ' give spread',
      reps.length && 'Replication: ' + reps.length + ' metric-model pair' + (reps.length > 1 ? 's' : '') + ' with 2+ sources; largest gap ' + num(gap),
      dates.length && 'Dates: ' + dates[0] + ' to ' + dates[dates.length - 1],
    ].filter(Boolean);
  };

  // Links come from data. Only http and https URLs become hrefs.
  const safeUrl = url => { try { return /^https?:$/.test(new URL(url, location.href).protocol) ? url : null; } catch { return null; } };

  const describe = r => (r.entry ? r.entry.name + ', ' : '') + r.model.name + ', ' + r.metric + ' ' + valueText(r);

  function detailPanel(r, columns) {
    const dl = el('dl', null, 'result-detail-list');
    const add = (name, value, url) => {
      if (value == null || value === '') return;
      const dd = el('dd');
      if (safeUrl(url)) { const a = el('a', value); a.href = safeUrl(url); dd.append(a); } else dd.textContent = value;
      dl.append(el('dt', name), dd);
    };
    for (const c of columns) add(c.name, c.text(r), c.link && c.link(r));
    add('Dataset', r.dataset && (r.dataset.task_id + (r.dataset.revision ? ' (' + r.dataset.revision + ')' : '')));
    add('Provider', r.model.provider);
    add('Weights on Hugging Face', r.model.hf_id, r.model.hf_id && 'https://huggingface.co/' + r.model.hf_id);
    add('Higher is', r.higher_is);
    add('Spread note', r.spread_note);
    add('Date', r.date);
    add('As printed', r.raw && [r.raw.value, r.raw.unit].filter(v => v != null && v !== '').join(' ') + (r.raw.metric ? ' (' + r.raw.metric + ')' : ''));
    add('Flag', r.flag);
    add('Locator', r.locator);
    add('Notes', r.notes);
    return dl;
  }

  function mount(container, records, options = {}) {
    const columns = options.columns || COLUMNS;
    const pageSize = options.pageSize || 10;
    const root = el('div', null, 'results-viewer');
    const filters = el('div', null, 'rv-filters');
    const count = el('p', null, 'rv-count');
    count.setAttribute('aria-live', 'polite');
    const host = el('div', null, 'rv-grid');
    const detail = el('section', null, 'rv-detail');
    detail.hidden = true;
    detail.tabIndex = -1;
    detail.setAttribute('aria-label', 'Result detail');
    let opener = null;
    root.append(filters, count, host, detail);
    container.append(root);

    const state = {};
    let fuzzy;   // fuzzy.js loads on the first keystroke
    let current = records;
    const matches = r => columns.every(c => !state[c.id]?.length || Fuzzy.score(c.text(r).toLowerCase(), state[c.id]) > 0);
    // A cell holds an object: text to show, key to sort by (a number or null) and url for a link. The last cell holds the record index for the Detail button.
    const rowsOf = list => list.map(r => [
      ...columns.map(c => ({ text: c.text(r), key: c.sort ? c.sort(r) : c.text(r), url: c.link ? c.link(r) : null, flag: c.id === 'value' && r.flag })),
      records.indexOf(r),
    ]);
    const gridColumns = columns.map(c => ({
      id: c.id,
      name: c.name,
      sort: { compare: c.sort ? (a, b) => byNumber(a.key, b.key) : (a, b) => String(a.key).localeCompare(String(b.key)) },
      attributes: c.num ? { class: 'gridjs-td num' } : undefined,
      formatter: cell => safeUrl(cell.url) ? gridjs.h('a', { href: cell.url }, cell.text) : cell.flag ? gridjs.h('span', { title: cell.flag }, cell.text + ' ?') : cell.text,
    }));
    gridColumns.push({
      id: 'detail', name: 'Detail', sort: false,
      formatter: index => gridjs.h('button', { type: 'button', class: 'rv-open', 'aria-label': 'Detail: ' + describe(records[index]), 'data-record': index, onClick: () => show(records[index]) }, 'Detail'),
    });

    const grid = new gridjs.Grid({
      columns: gridColumns,
      data: rowsOf(records),
      sort: true,
      pagination: { limit: pageSize, summary: true },
      language: { pagination: { previous: 'Previous', next: 'Next', showing: 'Showing', of: 'of', to: 'to', results: () => 'results' }, noRecordsFound: 'No result matches these filters.' },
    });
    grid.render(host);

    function show(r) {
      opener = document.activeElement && document.activeElement.classList.contains('rv-open') ? document.activeElement : null;
      detail.replaceChildren();
      const close = el('button', 'Close', 'rv-close');
      close.type = 'button';
      close.onclick = () => {
        detail.hidden = true;
        // Return focus to the row's Detail button. If the grid redrew the row, fall back to the table.
        const back = opener && opener.isConnected ? opener : host.querySelector('[data-record="' + records.indexOf(r) + '"]') || host.querySelector('button, a');
        if (back) back.focus();
      };
      const head = el('div', null, 'rv-detail-head');
      head.append(el('h3', r.model.name + ' · ' + r.metric), close);
      detail.append(head, detailPanel(r, columns));
      detail.hidden = false;
      detail.focus();
    }

    function refresh() {
      const shown = current = records.filter(matches);
      grid.updateConfig({ data: rowsOf(shown) }).forceRender();
      count.textContent = shown.length === records.length ? records.length + ' results' : shown.length + ' of ' + records.length + ' results';
      if (options.onChange) options.onChange(shown);
    }

    // One filter box for each column. A box keeps rows whose cell text contains the box text, ignoring case, or nearly (fuzzy.js).
    for (const c of columns) {
      const label = el('label', null, 'rv-filter');
      const input = el('input');
      input.type = 'search';
      input.placeholder = 'Filter';
      input.setAttribute('aria-label', 'Filter ' + c.name);
      const apply = () => { state[c.id] = Fuzzy.query(input.value); refresh(); };
      input.addEventListener('input', () => window.Fuzzy ? apply() : (fuzzy ||= new Promise(r => document.head.append(Object.assign(document.createElement('script'), { src: 'fuzzy.js', onload: r })))).then(apply));
      label.append(el('span', c.name), input);
      filters.append(label);
    }
    count.textContent = records.length + ' results';
    return { grid, refresh, show, shown: () => current };
  }

  window.ResultsViewer = { mount, COLUMNS, meta, valueText, nText, spreadText };
})();
