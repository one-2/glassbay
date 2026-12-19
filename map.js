// Gap analysis page. It reads data/map.json, which scripts/safety_map.py writes. The page only draws it.
(async () => {
  const BUILD = '__BUILD__';
  const status = document.getElementById('status');
  const root = document.getElementById('map');
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  let data;
  try {
    const r = await fetch('data/map.json?v=' + BUILD);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    data = await r.json();
  } catch (err) {
    status.textContent = 'The data did not load (' + err.message + '). Reload the page, or read the ';
    const link = el('a', 'raw data on GitHub');
    link.href = 'https://github.com/one-2/glassbay/tree/main/catalogs';
    status.append(link, '.');
    return;
  }
  const { groups, catalogues } = data;
  const keys = Object.keys(catalogues);
  // Anchor ids: #<kind> for a category, #group-<MIT number> for a group.
  const slug = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const title = key => catalogues[key].title;
  const entryLink = (key, id, name) => {
    const a = el('a', name);
    a.href = 'entry.html?c=' + encodeURIComponent(key) + '&id=' + encodeURIComponent(id);
    return a;
  };
  // One list per catalogue with links.
  const lists = (links, counts = {}, kind) => {
    const box = el('div');
    for (const key of keys) {
      const list = links[key] || [];
      const kinds = counts[key] || [];
      if (!list.length && !kinds.length) continue;
      if (kinds.length) {
        // Counts by kind, linked to the filtered page. Inferred.
        const details = el('details');
        details.append(el('summary', title(key) + ' · ' + kinds.reduce((n, k) => n + k.n, 0) + ' (inferred)'));
        const ul = el('ul');
        for (const k of kinds) {
          const li = el('li'), a = el('a', k.kind + ' · ' + k.n);
          a.href = catalogues[key].page + '?kind=' + encodeURIComponent(k.kind);
          li.append(a, ' ', el('span', 'inferred · kind: ' + k.kind, 'map-why'));
          ul.append(li);
        }
        details.append(ul);
        box.append(details);
        continue;
      }
      const details = el('details');
      const summary = el('summary', title(key) + ' · ');
      summary.append(kind && key === 'evals' ? Object.assign(el('a', list.length), { href: catalogues[key].page + '?kind=' + kind }) : list.length);
      details.append(summary);
      const ul = el('ul');
      for (const l of list) {
        const li = el('li');
        li.append(entryLink(key, l.id, l.name), ' ', el('span', (l.basis === 'field' ? '' : 'inferred · ') + l.why, 'map-why'));
        ul.append(li);
      }
      details.append(ul);
      box.append(details);
    }
    return box;
  };

  // Share of entries linked to a risk category.
  const total = keys.reduce((n, k) => n + catalogues[k].total, 0);
  const reached = keys.reduce((n, k) => n + catalogues[k].reached, 0);
  const pct = (a, b) => b ? Math.round(100 * a / b) + '%' : 'none';
  status.textContent = reached + ' of ' + total + ' entries (' + pct(reached, total) + ') link to a risk category, in ' + groups.reduce((n, g) => n + g.risks.length, 0) + ' risk categories.';
  // GB 319: the matrix. One row per risk category, one column per catalogue. A cell links to the entries in the list below.
  const table = el('table', null, 'grid map-matrix');
  table.append(el('caption', 'Linked entries by risk category and catalogue. Italic numbers are inferred.', 'sr'));
  const thead = el('thead'), head = el('tr');
  head.append(el('th', 'Risk category'));
  for (const key of keys) head.append(el('th', title(key), 'num'));
  thead.append(head);
  const body = el('tbody');
  const cell = (row, h, key, href) => {
    const n = (h.n || {})[key] || 0, td = el('td', null, 'num');
    if (n) {
      const a = el('a', n);
      a.href = href;
      td.append(a);
      td.style.setProperty('--n', Math.min(n, 10));
      if ((h.counts[key] || []).length || (h.links[key] || []).some(l => l.basis !== 'field')) td.classList.add('infer');
    } else td.textContent = '–';
    row.append(td);
  };
  for (const g of groups) {
    const row = el('tr', null, 'map-group-row'), th = el('th');
    const link = el('a', (g.mit ? g.mit + ' ' : '') + g.name);
    link.href = '#group-' + slug(g.mit || g.name);
    th.append(link);
    row.append(th);
    keys.forEach(key => cell(row, g, key, link.hash));
    body.append(row);
    for (const r of g.risks) {
      const rr = el('tr'), rt = el('th'), ra = el('a', r.kind);
      ra.href = '#' + slug(r.kind);
      rt.append(ra);
      rr.append(rt);
      keys.forEach(key => cell(rr, r, key, ra.hash));
      body.append(rr);
    }
  }
  const foot = el('tfoot'), sum = el('tr');
  sum.append(el('th', 'Linked'));
  for (const key of keys) sum.append(el('td', catalogues[key].reached + ' of ' + catalogues[key].total, 'num'));
  foot.append(sum);
  table.append(thead, body, foot);
  const wrap = el('div', null, 'table-wrap');
  wrap.append(table);
  root.append(wrap);

  // Export: one row per risk and catalogue.
  const rows = [];
  for (const g of groups) for (const r of g.risks) for (const key of keys) {
    const checked = (r.n || {})[key] || 0, viaGroup = (g.n || {})[key] || 0, candidates = (r.pending || {})[key] || 0;
    rows.push({ group: g.name, mit: g.mit, risk: r.kind, catalogue: key, status: checked || viaGroup ? 'covered' : candidates ? 'not catalogued yet' : 'real gap', checked, via_group: viaGroup, candidates });
  }
  const bar = el('div', null, 'export-bar');
  root.append(bar);
  Export.mount(bar, { all: () => rows, columns: ['group', 'mit', 'risk', 'catalogue', 'status', 'checked', 'via_group', 'candidates'].map(c => [c, r => r[c]]), name: 'glassbay-safety-map', allText: 'Risks by catalogue' });

  // GB 319: gaps are the clear cases only. The data file lists the risk categories with at most gap_max checked evaluations.
  const gapBox = el('section', null, 'map-gaps');
  gapBox.append(el('h2', 'Gaps'), el('p', 'A gap here is a risk category with ' + (data.gap_max ? 'at most ' + data.gap_max : 'no') + ' checked evaluation' + (data.gap_max === 1 ? '' : 's') + '. The count uses the links above. Unchecked candidates are not counted. A low count can mean that nobody has built an evaluation, or that the entry is not catalogued yet. Other catalogues are not assessed.', 'map-why'));
  const ul = el('ul');
  for (const gap of data.gaps || []) {
    const li = el('li'), a = el('a', gap.kind);
    a.href = '#' + slug(gap.kind);
    li.append(a, ' ', el('span', gap.n + ' checked' + (gap.pending ? ', ' + gap.pending + ' unchecked candidate' + (gap.pending === 1 ? '' : 's') : ''), 'map-why'));
    ul.append(li);
  }
  gapBox.append(ul.children.length ? ul : el('p', 'No risk category is at or below the limit.', 'map-none'));
  root.append(gapBox);

  root.append(el('h2', 'Entries by risk category'));
  for (const g of groups) {
    const section = el('section', null, 'map-group');
    section.id = 'group-' + slug(g.mit || g.name);
    section.append(el('h2', (g.mit ? g.mit + ' ' : '') + g.name));
    const cards = el('div', null, 'map-cards');
    if (Object.keys(g.links).length || Object.keys(g.counts).length) {
      const whole = el('article', null, 'entry full');
      whole.append(el('p', 'Linked to the whole group', 'label'), lists(g.links, g.counts));
      cards.append(whole);
    }
    for (const r of g.risks) {
      const risk = el('article', null, 'entry full');
      risk.id = slug(r.kind);
      risk.append(el('h3', r.kind), el('p', r.about, 'behavior'), lists(r.links, r.counts, r.kind));
      cards.append(risk);
    }
    section.append(cards);
    root.append(section);
  }

  const gaps = keys.filter(k => catalogues[k].unmapped_n);
  const unmapped = el('section', null, 'map-group');
  unmapped.append(el('h2', 'Not linked to a risk category'));
  const rest = el('div', null, 'map-cards');
  unmapped.append(rest);
  for (const key of gaps) {
    const details = el('details');
    details.append(el('summary', title(key) + ' · ' + catalogues[key].unmapped_n));
    const ul = el('ul');
    for (const u of catalogues[key].unmapped) { const li = el('li'); li.append(entryLink(key, u.id, u.name)); ul.append(li); }
    details.append(ul);
    const more = catalogues[key].unmapped_n - catalogues[key].unmapped.length;
    if (more) details.append(el('p', 'The first ' + catalogues[key].unmapped.length + ' of ' + catalogues[key].unmapped_n + '. The other ' + more + ' are in the catalogue.', 'map-none'));
    const card = el('article', null, 'entry full');
    card.append(details);
    rest.append(card);
  }
  if (!gaps.length) unmapped.append(el('p', 'Every entry links to a risk category.'));
  root.append(unmapped);
  if (location.hash) document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView({ behavior: 'instant' });
})();
