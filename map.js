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
  // Anchor ids: a risk category is #<kind>, for example #scheming. A group is #group-<MIT number>, for example #group-7-1.
  const slug = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const title = key => catalogues[key].title;
  const entryLink = (key, id, name) => {
    const a = el('a', name);
    a.href = 'entry.html?c=' + encodeURIComponent(key) + '&id=' + encodeURIComponent(id);
    return a;
  };
  // One collapsible list for each catalogue that has links. The gap list at the top names the catalogues with none.
  // kind: the risk category. The count of its Evaluations links to the Evaluations list filtered by that kind.
  const lists = (links, counts = {}, kind = '') => {
    const box = el('div');
    for (const key of keys) {
      const list = links[key] || [];
      const kinds = counts[key] || [];
      if (!list.length && !kinds.length) continue;
      if (kinds.length) {
        // Counts by entry kind, each linked to the filtered catalogue page. All inferred.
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
      if (kind && key === 'evals') {
        const count = el('a', String(list.length));
        count.href = catalogues[key].page + '?kind=' + encodeURIComponent(kind);
        count.title = 'Open the ' + title(key) + ' list filtered to ' + kind;
        summary.append(count);
      } else summary.append(String(list.length));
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

  // Share of entries that the map reaches, for each catalogue.
  const total = keys.reduce((n, k) => n + catalogues[k].total, 0);
  const reached = keys.reduce((n, k) => n + catalogues[k].reached, 0);
  const pct = (a, b) => b ? Math.round(100 * a / b) + '%' : 'none';
  status.textContent = reached + ' of ' + total + ' entries (' + pct(reached, total) + ') are on the map, in ' + groups.reduce((n, g) => n + g.risks.length, 0) + ' risk categories.';
  // One gap list: for each catalogue, the risk categories that no entry reaches. A group link covers all its categories.
  const has = (o, key) => ((o.links || {})[key] || []).length || ((o.counts || {})[key] || []).length;
  const gapBox = el('details', null, 'map-gaps entry full');
  const gapList = el('ul');
  let gapN = 0;
  for (const key of keys) {
    const names = groups.flatMap(g => g.risks.filter(r => !has(r, key) && !has(g, key)).map(r => r.kind));
    if (!names.length) continue;
    gapN += names.length;
    gapList.append(el('li', title(key) + ' · ' + names.length + ' of ' + groups.reduce((n, g) => n + g.risks.length, 0) + ': ' + names.join(', ')));
  }
  if (gapN) {
    gapBox.append(el('summary', 'Gaps: ' + gapN + ' category and catalogue pairs with no entry'), gapList);
    root.append(gapBox);
  }
  // View toggle (GB 236, STYLE.md): list is the default, grid is the old card layout.
  const toggle = el('div', null, 'view-toggle');
  toggle.setAttribute('role', 'group');
  toggle.setAttribute('aria-label', 'Layout');
  const views = ['List', 'Grid'].map(name => {
    const b = el('button', name);
    b.type = 'button';
    b.setAttribute('aria-pressed', String(name === 'List'));
    b.onclick = () => {
      root.classList.toggle('as-list', name === 'List');
      views.forEach(v => v.setAttribute('aria-pressed', String(v === b)));
    };
    return b;
  });
  toggle.append(...views);
  root.classList.add('as-list');
  root.append(toggle);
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
      risk.append(el('h3', r.kind), el('p', r.about, 'behavior'), lists(r.links, r.counts, r.kind));
      cards.append(risk);
    }
    section.append(cards);
    root.append(section);
  }

  // Entries that no rule reaches. They stay visible, so the gaps show.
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
})();
