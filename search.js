// Search all catalogues from the landing page. Only index.html loads this file.
// It reads catalogs.json on the first keystroke. Each result links to its catalogue page, filtered to the query.
(() => {
  const PAGES = { evals: 'evals.html', guardrails: 'guardrails.html', interp: 'interp.html', incidents: 'datasets.html' };
  const LIMIT = 30;
  const input = document.getElementById('search-all');
  const out = document.getElementById('search-results');
  let data = null;
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  // The same fields as the filter box on each catalogue page.
  const haystack = e => [e.name, e.id, e.base_model, e.kind, ...e.tags, e.behavior].join(' ').toLowerCase();

  async function load() {
    if (!data) data = await (await fetch('catalogs.json')).json();
    return data;
  }

  async function render() {
    const query = input.value.trim();
    const params = new URLSearchParams(location.search);
    if (query) params.set('q', query); else params.delete('q');
    history.replaceState(null, '', params.size ? '?' + params : location.pathname);
    out.replaceChildren();
    if (!query) return;
    const { spec, entries } = await load();
    if (query !== input.value.trim()) return;
    const needle = query.toLowerCase();
    const hits = [];
    for (const [catalog, group] of Object.entries(entries)) {
      for (const entry of group) if (haystack(entry).includes(needle)) hits.push([catalog, entry]);
    }
    out.append(el('p', hits.length === 1 ? '1 entry' : hits.length.toLocaleString('en-AU') + ' entries', 'search-count'));
    const list = el('ul', null, 'search-list');
    for (const [catalog, entry] of hits.slice(0, LIMIT)) {
      const item = el('li');
      const link = el('a');
      link.href = PAGES[catalog] + '?q=' + encodeURIComponent(query) + '#' + entry.id;
      link.append(el('b', entry.name), el('span', spec[catalog].emoji + ' ' + spec[catalog].title, 'search-cat'), el('span', entry.behavior, 'search-text'));
      item.append(link);
      list.append(item);
    }
    out.append(list);
    if (hits.length > LIMIT) out.append(el('p', 'Showing the first ' + LIMIT + '. Add words to narrow the search.', 'search-count'));
  }

  input.addEventListener('input', render);
  input.form.addEventListener('submit', e => e.preventDefault());
  input.value = new URLSearchParams(location.search).get('q') || '';
  if (input.value) render();
})();
