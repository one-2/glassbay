// Safety map page. It reads data/map.json, which scripts/safety_map.py writes. The page only draws it.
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
  const miss = {};
  const lists = (links, counts = {}, kind, g) => {
    const box = el('div');
    for (const key of keys) {
      const list = links[key] || [];
      const kinds = counts[key] || [];
      if (!list.length && !kinds.length) { if (kind && !(g.links[key] || g.counts[key])) (miss[key] ||= []).push(kind); continue; }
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

  // Share of entries on the map.
  const total = keys.reduce((n, k) => n + catalogues[k].total, 0);
  const reached = keys.reduce((n, k) => n + catalogues[k].reached, 0);
  const pct = (a, b) => b ? Math.round(100 * a / b) + '%' : 'none';
  status.textContent = reached + ' of ' + total + ' entries (' + pct(reached, total) + ') are on the map, in ' + groups.reduce((n, g) => n + g.risks.length, 0) + ' risk categories.';
  const table = el('table', null, 'grid');
  table.append(el('caption', 'Entries on the map, by catalogue', 'sr'));
  const head = el('tr');
  for (const h of ['Catalogue', 'Entries (n)', 'By field', 'By field or inferred', 'Share']) head.append(el('th', h));
  const thead = el('thead');
  thead.append(head);
  table.append(thead);
  const body = el('tbody');
  for (const key of keys) {
    const c = catalogues[key], row = el('tr');
    [c.title, c.total, c.field, c.reached, pct(c.reached, c.total)].forEach((v, i) => row.append(el('td', v, i ? 'num' : null)));
    body.append(row);
  }
  table.append(body);
  const wrap = el('div', null, 'table-wrap');
  wrap.append(table);
  root.append(wrap);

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
      risk.append(el('h3', r.kind), el('p', r.about, 'behavior'), lists(r.links, r.counts, r.kind, g));
      cards.append(risk);
    }
    section.append(cards);
    root.append(section);
  }

  // A gap is a risk with no checked entry in a catalogue. It is "not catalogued yet" when unchecked candidates link to it, else a real gap.
  const pending = {};
  groups.forEach(g => g.risks.forEach(r => { pending[r.kind] = r.pending || {}; }));
  const gapBox = el('details', null, 'map-gaps entry full');
  gapBox.append(el('summary', 'Gaps'), ...Object.entries(miss).map(([k, v]) => {
    const yet = v.filter(kind => pending[kind][k]);
    const real = v.filter(kind => !pending[kind][k]);
    return el('p', title(k) + (real.length ? ' · real gap: ' + real.join(', ') : '') + (yet.length ? ' · not catalogued yet (candidates): ' + yet.map(kind => kind + ' ' + pending[kind][k]).join(', ') : ''), 'map-none');
  }));
  // GB 284: the 5 risk categories with the fewest checked evaluations, from the links above. "other" and "suite" are not risks.
  const fewest = groups.flatMap(g => g.risks).filter(r => r.kind !== 'other' && r.kind !== 'suite')
    .map(r => ({ kind: r.kind, n: (r.links.evals || []).length })).sort((a, b) => a.n - b.n).slice(0, 5);
  const lead = el('p', 'Fewest checked evaluations: ');
  fewest.forEach((r, i) => { const a = el('a', r.kind); a.href = '#' + slug(r.kind); lead.append(i ? ', ' : '', a, ' (' + r.n + ')'); });
  lead.append('. Candidates are not counted. See Gaps for each catalogue.');
  status.after(lead, gapBox);

  // Export: one row per risk and catalogue.
  const rows = [];
  for (const g of groups) for (const r of g.risks) for (const key of keys) {
    const n = h => (h.links[key] || []).length + (h.counts[key] || []).reduce((a, c) => a + c.n, 0);
    const checked = n(r), viaGroup = n(g), candidates = (r.pending || {})[key] || 0;
    rows.push({ group: g.name, mit: g.mit, risk: r.kind, catalogue: key, status: checked || viaGroup ? 'covered' : candidates ? 'not catalogued yet' : 'real gap', checked, via_group: viaGroup, candidates });
  }
  const bar = el('div', null, 'export-bar');
  gapBox.after(bar);
  Export.mount(bar, { all: () => rows, columns: ['group', 'mit', 'risk', 'catalogue', 'status', 'checked', 'via_group', 'candidates'].map(c => [c, r => r[c]]), name: 'glassbay-safety-map', allText: 'Risks by catalogue' });

  const gaps = keys.filter(k => catalogues[k].unmapped_n);
  const unmapped = el('section', null, 'map-group');
  unmapped.append(el('h2', 'Not on the map'));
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
  if (!gaps.length) unmapped.append(el('p', 'Every entry is on the map.'));
  root.append(unmapped);
  if (location.hash) document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView({ behavior: 'instant' });
})();
