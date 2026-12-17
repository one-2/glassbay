// Landing page script. Only index.html loads this file.
// It loads data/search.json when the page opens. The file fills the entry counts and the most-popular lists, and it serves the search box.
// A catalogue that search.json lists under `lazy` has its search entries in data/search-<catalogue>.json. The first query loads them.
// The search box matches the query against the fields in `haystack`, across all catalogues. Each hit links to entry.html for that entry.
// The `q` URL parameter holds the query. popularity.json feeds the most-popular lists.
(() => {
  const BUILD = '__BUILD__';
  const PAGES = { evals: 'evals.html', guardrails: 'guardrails.html', interp: 'interp.html', incidents: 'datasets.html',
    environments: 'environments.html',
    mitigations: 'mitigations.html', taxonomies: 'taxonomies.html', modelcards: 'modelcards.html', modelorgs: 'modelorgs.html' };
  const LIMIT = 30;
  let data = null;
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  let fuzzy;
  const input = document.getElementById('search-all');
  const out = document.getElementById('search-results');
  // One hidden live region announces the count. The result list itself is not live.
  const status = el('p', null, 'visually-hidden');
  status.setAttribute('aria-live', 'polite');
  out.before(status);
  // The same fields as the filter box on each catalogue page.
  const haystack = e => [e.name, e.id, e.base_model, ...(e.details.other_models || []), e.kind, ...e.tags, e.behavior].join(' ').toLowerCase();

  async function load() {
    if (!data) {
      const r = await fetch('data/search.json?v=' + BUILD);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      data = await r.json();
    }
    return data;
  }

  // Search entries of the catalogues in `lazy`, loaded on the first query.
  const lazyEntries = {};
  async function loadLazy() {
    for (const catalog of Object.keys((await load()).lazy || {})) {
      if (lazyEntries[catalog]) continue;
      const r = await fetch('data/search-' + catalog + '.json?v=' + BUILD);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      lazyEntries[catalog] = (await r.json()).entries;
    }
    return lazyEntries;
  }

  // Unchecked candidates (auto-extracted), loaded when the toggle first turns on.
  const toggle = document.getElementById('search-cand');
  let candidates = null;
  async function loadCandidates() {
    if (!candidates) {
      const r = await fetch('data/search-candidates.json?v=' + BUILD);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      candidates = (await r.json()).entries || {};
    }
    return candidates;
  }

  async function render() {
    const query = input.value.trim();
    const params = new URLSearchParams(location.search);
    if (query) params.set('q', query); else params.delete('q');
    if (toggle.checked) params.set('cand', '1'); else params.delete('cand');
    history.replaceState(null, '', params.size ? '?' + params : location.pathname);
    out.replaceChildren();
    status.textContent = '';
    if (!query) return;
    let loaded;
    try { loaded = { ...(await load()), more: await loadLazy(), cand: toggle.checked ? await loadCandidates() : {} }; } catch (err) {
      const note = el('p', 'The data did not load (' + err.message + '). Try again, or read the ');
      const link = el('a', 'raw data on GitHub');
      link.href = 'https://github.com/one-2/glassbay/tree/main/catalogs';
      note.append(link, '.');
      out.replaceChildren(note);
      return;
    }
    const { spec, entries, more, cand } = loaded;
    await (fuzzy ||= new Promise(r => document.head.append(Object.assign(document.createElement('script'), { src: 'fuzzy.js', onload: r }))));
    if (query !== input.value.trim()) return;
    const needle = Fuzzy.query(query);
    const hits = [];
    const scan = (groups, unchecked) => {
      for (const [catalog, group] of Object.entries(groups)) {
        for (const entry of group) {
          const score = Fuzzy.score(haystack(entry), needle);
          if (score) hits.push([catalog, entry, unchecked, score]);
        }
      }
    };
    scan({ ...entries, ...more }, false);
    scan(cand, true); // after every hand-checked hit
    hits.sort((a, b) => a[2] - b[2] || b[3] - a[3]);
    const countText = hits.length === 1 ? '1 entry' : hits.length.toLocaleString('en-AU') + ' entries';
    status.textContent = hits.length ? countText : 'No matches';
    if (!hits.length) { out.append(el('p', 'No matches for "' + query + '". Try fewer or different words.', 'search-count')); return; }
    out.append(el('p', countText, 'search-count'));
    const list = el('ul', null, 'search-list');
    for (const [catalog, entry, unchecked] of hits.slice(0, LIMIT)) {
      const item = el('li');
      const link = el('a');
      link.href = 'entry.html?c=' + catalog + '&id=' + encodeURIComponent(entry.id);
      link.append(el('b', entry.name), el('span', spec[catalog].emoji + ' ' + spec[catalog].title, 'search-cat'), el('span', entry.behavior, 'search-text'));
      if (unchecked) link.append(el('span', 'auto-extracted, unchecked', 'candidate-badge'));
      item.append(link);
      list.append(item);
    }
    out.append(list);
    if (hits.length > LIMIT) out.append(el('p', 'Showing the first ' + LIMIT + '. Add words to narrow the search.', 'search-count'));
  }

  // Entry counts on the stats band and in the catalogue list.
  load().then(({ entries, lazy = {} }) => {
    let total = 0;
    const counts = { ...Object.fromEntries(Object.entries(entries).map(([catalog, group]) => [catalog, group.length])), ...lazy };
    for (const [catalog, count] of Object.entries(counts)) {
      total += count;
      for (const node of document.querySelectorAll('[data-count="' + catalog + '"]')) node.textContent = count.toLocaleString('en-AU');
    }
    document.getElementById('catalogues-note').textContent = total.toLocaleString('en-AU') + ' entries in ' + Object.values(counts).filter(Boolean).length + ' catalogues';
  }).catch(() => {});

  // Most popular: downloads and citations from popularity.json (leads/popularity.py in glassriver).
  const fmt = n => n.toLocaleString('en-AU');
  const ranked = rows => rows.map(([link, meta], index) => {
    const item = el('li');
    const text = el('div');
    text.append(link, el('p', meta, 'metrics'));
    item.append(el('span', index + 1, 'rank'), text);
    return item;
  });
  Promise.all([load(), fetch('popularity.json').then(r => r.ok ? r.json() : null)]).then(([{ entries }, popularity]) => {
    if (!popularity) return;
    const byKey = new Map(Object.entries(entries).flatMap(([catalog, group]) => group.map(e => [catalog + '/' + e.id, [catalog, e]])));
    const link = (text, href) => { const a = el('a', text); a.href = href; return a; };
    const NAMES = { evals: 'Evaluations', guardrails: 'Guardrails', interp: 'Interpretability', incidents: 'Datasets',
      environments: 'Environments', mitigations: 'Mitigations', taxonomies: 'Taxonomies', modelcards: 'Model cards' };
    const GENERAL = /herd of models|pretraining approach|model card|technical report/i;
    const all = [...byKey.entries()].map(([key, [catalog, e]]) => [catalog, e]);
    const draw = which => {
      const downloaded = Object.entries(popularity.entries).filter(([key]) => byKey.has(key) && (!which || key.startsWith(which + '/')))
        .sort(([, a], [, b]) => b.downloads - a.downloads)
        .filter(([key], i, rows) => which || rows.findIndex(([other]) => other.split('/')[0] === key.split('/')[0]) === i).slice(0, 4)
        .map(([key, { downloads }]) => {
          const [catalog, entry] = byKey.get(key);
          return [link(entry.name, 'entry.html?c=' + catalog + '&id=' + encodeURIComponent(entry.id)), fmt(downloads) + ' downloads · ' + PAGES[catalog].replace('.html', '')];
        });
      // A general model report or card says nothing about safety alone, so the list skips it.
      const cited = Object.entries(popularity.papers)
        .map(([url, paper]) => [url, paper, all.filter(([catalog, e]) => e.links.Paper === url && (!which || catalog === which)).length])
        .filter(([, paper, count]) => count > 0 && !GENERAL.test(paper.title)).sort(([, a], [, b]) => b.citations - a.citations).slice(0, 4)
        .map(([url, paper, count]) => [link(paper.title, url), fmt(paper.citations) + ' citations · ' + count + (count === 1 ? ' entry' : ' entries') + ' here']);
      document.getElementById('popular-list').replaceChildren(...ranked(downloaded));
      document.getElementById('papers-list').replaceChildren(...ranked(cited));
      for (const button of document.querySelectorAll('#popular-filter button')) button.setAttribute('aria-pressed', String(button.dataset.catalog === which));
    };
    const filter = document.getElementById('popular-filter');
    for (const [catalog, name] of [['', 'All'], ...Object.entries(NAMES)]) {
      const button = el('button', name);
      button.type = 'button';
      button.dataset.catalog = catalog;
      button.onclick = () => draw(catalog);
      filter.append(button);
    }
    draw('');
    document.getElementById('popular-note').textContent = 'Last scrape ' + new Date(popularity.updated).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
    document.getElementById('popular').hidden = false;
  }).catch(() => {});

  // Debounce typing. Arrow keys move between the search box and the result links.
  let timer = null;
  input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(render, 150); });
  const links = () => [...out.querySelectorAll('.search-list a')];
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' && links().length) { e.preventDefault(); links()[0].focus(); }
  });
  out.addEventListener('keydown', e => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const all = links(), i = all.indexOf(document.activeElement);
    if (i < 0) return;
    e.preventDefault();
    if (e.key === 'ArrowDown') all[Math.min(i + 1, all.length - 1)].focus();
    else if (i === 0) input.focus(); else all[i - 1].focus();
  });
  toggle.checked = new URLSearchParams(location.search).get('cand') === '1';
  toggle.addEventListener('change', render);
  input.form.addEventListener('submit', e => e.preventDefault());
  input.value = new URLSearchParams(location.search).get('q') || '';
  if (input.value) render();
})();
