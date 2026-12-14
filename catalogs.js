// Evals, Guardrails, Interpretability and Datasets pages. The page names its catalog in body[data-catalog].
// catalogs.json holds the spec and every entry. See catalogs/spec.json and docs/catalogs.md.
// Cards and filters copy the markup and text style of the Organisms page (app.js, organisms.html).
(async () => {
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const { spec, size_buckets: BUCKETS, entries, results = {} } = await (await fetch('catalogs.json')).json();
  const params = new URLSearchParams(location.search);
  const catalog = document.body.dataset.catalog;
  const all = entries[catalog];
  const KEYS = ['type', 'kind', 'measures', 'modality', 'format', 'size', 'provider', 'subject', 'weights', 'evaluator', 'params'];
  const state = { q: params.get('q') || '' };
  for (const key of KEYS) state[key] = params.get(key) || '';
  const $ = id => document.getElementById(id);
  const slider = ParamsSlider.mount($('params-slider'));
  slider.set(state.params);

  // Text style, as on the Organisms page: sentence case, known acronyms and names in their usual case.
  const WORDS = { ai: 'AI', sae: 'SAE', saes: 'SAEs', llm: 'LLM', json: 'JSON', csv: 'CSV', saelens: 'SAELens', gemma: 'Gemma', granite: 'Granite', inspect: 'Inspect', arrow: 'Arrow', parquet: 'Parquet' };
  const KEEP_HYPHEN = new Set(['input-output', 'model-graded', 'rule-based', 'held-out', 'multi-turn', 'open-ended', 'time-series', 'model-written']);
  function nice(value) {
    const text = String(value).replace(/[a-z]+(?:-[a-z]+)*/gi, run => run.split('-').reduce((out, word, i, list) => {
      if (!i) return word;
      return out + (KEEP_HYPHEN.has(list[i - 1].toLowerCase() + '-' + word.toLowerCase()) ? '-' : ' ') + word;
    }, '')).replace(/[A-Za-z]+/g, word => WORDS[word.toLowerCase()] || word);
    return text[0].toUpperCase() + text.slice(1);
  }
  const formatDate = iso => new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const formatParams = n => n >= 1e9 ? (n / 1e9 < 10 ? Number((n / 1e9).toFixed(1)) : Math.round(n / 1e9)) + 'B' : Math.round(n / 1e6) + 'M';
  const typeLabel = type => type === 'LLM' ? 'Model' : type;
  // Hugging Face size buckets, from the number of rows.
  const bucket = rows => rows ? BUCKETS[[1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9].filter(limit => rows >= limit).length] : '';
  const values = pick => [...new Set(all.flatMap(pick))].sort();
  const providersOf = e => [...e.inference, ...e.inference_base];
  const subjectsOf = e => e.subjects || [];
  const kindText = kind => (spec[catalog].kind_emoji[kind] || '') + ' ' + nice(kind);

  // Chip icons, as on the Organisms page.
  const SVG = {
    '': '<rect x="2" y="2" width="4.5" height="4.5" rx="1"/><rect x="9.5" y="2" width="4.5" height="4.5" rx="1"/><rect x="2" y="9.5" width="4.5" height="4.5" rx="1"/><rect x="9.5" y="9.5" width="4.5" height="4.5" rx="1"/>',
    LLM: '<path d="M8 1.5l5.5 3v7L8 14.5l-5.5-3v-7z"/><path d="M2.5 4.5L8 7.5l5.5-3M8 7.5v7"/>',
    Swarm: '<circle cx="4" cy="11" r="2"/><circle cx="12" cy="11" r="2"/><circle cx="8" cy="4.5" r="2"/>',
    any: '<circle cx="8" cy="8" r="5.5" stroke-dasharray="2 2.4"/>'
  };
  const svg = name => '<svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + SVG[name] + '</svg>';
  const letter = value => {
    const icon = el('b', value[0].toUpperCase(), 'ico');
    icon.style.setProperty('--c', 'hsl(' + ([...value].reduce((h, ch) => h * 31 + ch.charCodeAt(0), 7) % 360) + ' 55% 48%)');
    return icon;
  };

  // Kind chips, under a heading for each group in spec[catalog].kind_groups that has entries. A heading is an option with value null.
  function kindOptions() {
    const used = k => all.some(e => e.kind === k);
    const chip = k => [k, nice(k), spec[catalog].kind_emoji[k]];
    const groups = spec[catalog].kind_groups;
    if (!groups) return [['', 'All', svg('')], ...Object.keys(spec[catalog].kinds).filter(used).map(chip)];
    return [['', 'All', svg('')], ...groups.filter(g => g.kinds.some(used)).flatMap(g => [[null, (g.mit ? g.mit + ' ' : '') + g.name], ...g.kinds.filter(used).map(chip)])];
  }

  // One filter per name the catalog lists in spec[catalog].filters. Type shows first, as on the Organisms page.
  // Each option is [value, label, icon]. The first option is the "All" or "Any" chip.
  const FILTERS = {
    type: { key: 'type', title: 'Type', cls: 'c-type', options: () => [['', 'All', svg('')], ['LLM', 'Model', svg('LLM')], ['Swarm', 'Swarm', svg('Swarm')]], test: (e, v) => e.type === v },
    kind: { key: 'kind', title: 'Kind', cls: 'c-topic', options: kindOptions, test: (e, v) => e.kind === v },
    measures: { key: 'measures', title: 'Measures', cls: 'c-art', options: () => [['', 'Any', svg('any')], ...values(e => e.details.measures ? [e.details.measures] : []).map(v => [v, nice(v)])], test: (e, v) => e.details.measures === v },
    modalities: { key: 'modality', title: 'Modality', cls: 'c-art', options: () => [['', 'Any', svg('any')], ...values(e => e.details.modalities || []).map(v => [v, nice(v)])], test: (e, v) => (e.details.modalities || []).includes(v) },
    data_format: { key: 'format', title: 'Data format', cls: 'c-art', options: () => [['', 'Any', svg('any')], ...values(e => e.details.data_format || []).map(v => [v, nice(v)])], test: (e, v) => (e.details.data_format || []).includes(v) },
    rows: { key: 'size', title: 'Rows', cls: 'c-base', options: () => [['', 'Any', svg('any')], ...BUCKETS.filter(b => all.some(e => bucket(e.details.rows) === b)).map(b => [b, b])], test: (e, v) => bucket(e.details.rows) === v },
    inference: { key: 'provider', title: 'Inference providers', note: ['from Hugging Face', 'Providers that serve the weights repository or its base model on Hugging Face. From inference.json.'], cls: 'c-tool', options: () => [['', 'Any', svg('any')], ...values(providersOf).map(v => [v, v])], test: (e, v) => providersOf(e).includes(v) },
    subject: { key: 'subject', title: 'Subject model', cls: 'c-base', options: () => [['', 'Any', svg('any')], ...values(e => subjectsOf(e).map(s => s.name)).map(v => [v, v])], test: (e, v) => subjectsOf(e).some(s => s.name === v) },
    weights: { key: 'weights', title: 'Weights', cls: 'c-art', options: () => [['', 'Any', svg('any')], ...values(e => subjectsOf(e).map(s => s.weights)).map(v => [v, nice(v)])], test: (e, v) => subjectsOf(e).some(s => s.weights === v) },
    evaluator: { key: 'evaluator', title: 'Evaluator', cls: 'c-tool', options: () => [['', 'Any', svg('any')], ...values(e => e.source && e.source.evaluator ? [e.source.evaluator] : []).map(v => [v, nice(v)])], test: (e, v) => (e.source || {}).evaluator === v }
  };
  const ORDER = ['type', 'kind', 'measures', 'modalities', 'data_format', 'rows', 'inference', 'subject', 'weights', 'evaluator'];
  const shownFilters = ORDER.filter(name => spec[catalog].filters.includes(name));
  const useParams = spec[catalog].filters.includes('params');

  function card(entry) {
    const article = el('article', null, 'entry');
    article.id = entry.id;
    const head = el('div', null, 'entry-head');
    const heading = el('h3');
    const permalink = el('a', entry.name);
    permalink.href = '#' + entry.id;
    heading.append(permalink);
    head.append(el('p', typeLabel(entry.type), 'kind kind-' + entry.type.toLowerCase()), heading);

    // One line of facts. Only recorded values appear here.
    const meta = el('ul', null, 'meta');
    const facts = [];
    if (entry.params) facts.push(formatParams(entry.params) + ' params');
    if (entry.details.rows) facts.push(entry.details.rows.toLocaleString('en-AU') + ' rows');
    if (entry.added) facts.push('Added ' + formatDate(entry.added));
    for (const fact of facts) meta.append(el('li', fact));

    // Kind first, like a topic on an organism card. Click to filter. Then tags and providers.
    const tags = el('ul', null, 'tags');
    const kindItem = el('li');
    const kindButton = el('button', kindText(entry.kind));
    kindButton.type = 'button';
    kindButton.title = spec[catalog].kinds[entry.kind] || '';
    kindButton.setAttribute('aria-pressed', String(state.kind === entry.kind));
    kindButton.onclick = () => { state.kind = state.kind === entry.kind ? '' : entry.kind; render(); };
    kindItem.append(kindButton);
    tags.append(kindItem);
    for (const tag of entry.tags) {
      const item = el('li');
      const button = el('button', nice(tag));
      button.type = 'button';
      button.title = 'Search for this tag';
      button.onclick = () => { state.q = tag; render(false); };
      item.append(button);
      tags.append(item);
    }
    for (const name of providersOf(entry)) {
      const item = el('li');
      const button = el('button', name, 'tool');
      button.type = 'button';
      button.setAttribute('aria-pressed', String(state.provider === name));
      button.title = 'Serves these weights or the base model. Click to filter by provider.';
      if (shownFilters.includes('inference')) button.onclick = () => { state.provider = state.provider === name ? '' : name; render(); };
      item.append(button);
      tags.append(item);
    }

    const body = el('div', null, 'entry-body');
    body.append(el('p', entry.behavior, 'behavior'));
    const links = el('p', null, 'links');
    for (const [name, url] of Object.entries(entry.links)) {
      const a = el('a', name);
      a.href = url;
      links.append(a);
    }
    const details = el('dl');
    for (const [field, name] of [['setup', 'Setup'], ['evidence', 'Evidence'], ['limitation', 'Limitation']]) {
      const group = el('div', null, field);
      group.append(el('dt', name), el('dd', entry[field]));
      details.append(group);
    }
    // Every entry shows the same fields. A missing value reads "Not recorded".
    const fields = el('dl', null, 'facts');
    let baseLink = entry.base_model || '';
    if (entry.base_model_url) {
      baseLink = el('a', entry.base_model);
      baseLink.href = entry.base_model_url;
    }
    const providers = [entry.inference.join(', '), entry.inference_base.length ? entry.inference_base.join(', ') + ' (base model)' : ''].filter(Boolean).join('; ');
    const rows = [
      ['Type', typeLabel(entry.type)],
      ['Kind', nice(entry.kind) + ': ' + spec[catalog].kinds[entry.kind]],
      ['Parameters', entry.params ? entry.params.toLocaleString('en-AU') + ' (' + formatParams(entry.params) + ')' : ''],
      ['Base model', baseLink],
      ['Licence', entry.license || ''],
      ['Inference providers', providers]
    ];
    const group = (spec[catalog].kind_groups || []).find(g => g.kinds.includes(entry.kind));
    if (group) rows.splice(2, 0, ['Risk group', (group.mit ? 'MIT AI Risk Repository ' + group.mit + ', ' : '') + group.name]);
    for (const key of Object.keys(spec[catalog].fields)) {
      const value = entry.details[key];
      const shown = value == null ? '' : Array.isArray(value) ? value.map(nice).join(', ')
        : typeof value === 'number' ? value.toLocaleString('en-AU') + (key === 'rows' ? ' (' + bucket(value) + ')' : '')
        : spec[catalog].fields[key].type === 'enum' ? nice(value) : String(value);
      rows.push([nice(key.replace(/_/g, ' ')), shown]);
    }
    // Optional fields. A missing value reads "Not recorded".
    const subjects = subjectsOf(entry).map(s => s.name + ' (' + [s.provider, s.version, s.release_date, s.weights === 'unknown' ? '' : s.weights + ' weights', s.hf_id].filter(Boolean).join(', ') + ')').join('; ');
    const swarm = entry.swarm || {};
    const agents = swarm.agents == null ? '' : typeof swarm.agents === 'number' ? swarm.agents + ' agents' : swarm.agents.min + ' to ' + swarm.agents.max + ' agents';
    const swarmText = entry.swarm ? [agents, swarm.composition, swarm.objectives, swarm.roles ? 'roles: ' + swarm.roles.join(', ') : ''].filter(v => v && v !== 'unknown').map(nice).join(' · ') : '';
    const source = entry.source || {};
    const sourceText = [source.authors ? source.authors.join(', ') : '', source.organisation, source.published, source.publication, source.evaluator ? source.evaluator + ' evaluator' : '']
      .filter(v => v && v !== 'unknown').map((v, i) => i < 3 ? v : nice(v)).join(' · ');
    rows.push(['Subjects', subjects], ['Swarm', swarmText], ['Source', sourceText], ['Checked', entry.checked ? formatDate(entry.checked) : '']);
    rows.push(['Added', entry.added ? formatDate(entry.added) : ''], ['Card ID', entry.id]);
    for (const [name, value] of rows) {
      const group = el('div', null, name === 'Card ID' ? 'card-id' : '');
      const dd = el('dd', null, value ? '' : 'missing');
      if (value instanceof Node) dd.append(value);
      else dd.textContent = value || 'Not recorded';
      group.append(el('dt', name), dd);
      fields.append(group);
    }
    const disclosure = el('details');
    disclosure.append(el('summary', 'Details'), details, fields);
    // Per-model results, from catalogs/_results/<id>.json. Every value shows its n and spread.
    const scores = results[entry.id] || [];
    if (scores.length) {
      const table = el('table', null, 'score-table');
      const headRow = el('tr');
      for (const name of ['Model', 'Task', 'Metric', 'Value', 'n', 'Spread', 'Source']) headRow.append(el('th', name));
      table.append(headRow);
      for (const r of scores) {
        const tr = el('tr');
        const spread = r.spread ? r.spread.type + ' ' + r.spread.low + ' to ' + r.spread.high : 'Not recorded';
        const link = el('a', r.source.name || 'Source');
        link.href = r.source.url;
        const cells = [r.model.name, r.dataset.task_id, r.metric + (r.higher_is ? ' (' + r.higher_is + ' when higher)' : ''), String(r.value) + (r.unit ? ' ' + r.unit : ''), r.n + ' ' + r.n_unit, spread];
        cells.forEach((text, i) => tr.append(el('td', text, i >= 3 ? 'num' : null)));
        const td = el('td');
        td.append(link, ' · ' + r.locator);
        tr.append(td);
        table.append(tr);
      }
      const wrap = el('div', null, 'table-wrap');
      wrap.append(table);
      disclosure.append(el('h4', 'Results'), wrap);
    }
    const hf = el('a', 'Hugging Face card');
    hf.href = 'cards/' + catalog + '/' + entry.id + '/README.md';
    hf.title = 'This entry as a Hugging Face README.md with YAML front matter';
    const hfLine = el('p', null, 'links');
    hfLine.append(hf);
    disclosure.append(hfLine);
    body.append(links, disclosure);
    article.append(head, meta, tags, body);
    return article;
  }

  function sync() {
    const next = new URLSearchParams();
    if (state.q) next.set('q', state.q);
    for (const key of KEYS) if (state[key]) next.set(key, state[key]);
    history.replaceState(null, '', next.size ? '?' + next : location.pathname);
  }

  // Counts on each chip use the other active filters, as on the Organisms page.
  const matches = (e, skip) => shownFilters.every(name => {
    const f = FILTERS[name];
    return f.key === skip || !state[f.key] || f.test(e, state[f.key]);
  }) && (!useParams || slider.matches(e.params || 0)) && matchesText(e);
  const matchesText = e => {
    const needle = state.q.trim().toLowerCase();
    return !needle || [e.name, e.id, e.base_model, e.kind, ...e.tags, e.behavior].join(' ').toLowerCase().includes(needle);
  };

  function renderControls() {
    const box = $('dynamic-filters');
    const focused = box.contains(document.activeElement) ? [document.activeElement.name, document.activeElement.value] : null;
    box.replaceChildren();
    for (const name of shownFilters) {
      const filter = FILTERS[name];
      const options = filter.options();
      if (options.length < 2) continue;
      if (!options.some(([value]) => value === state[filter.key])) state[filter.key] = '';
      const section = el('section', null, 'facet');
      const title = el('h2', filter.title + ' ', 'facet-title');
      if (filter.note) {
        const note = el('span', filter.note[0], 'inferred');
        note.title = filter.note[1];
        title.append(note);
      }
      section.append(title);
      const chips = el('div', null, 'chips');
      const pool = all.filter(e => matches(e, filter.key));
      for (const [value, text, icon] of options) {
        if (value === null) { chips.append(el('p', text, 'chip-group')); continue; }
        const chip = el('label', null, 'chip ' + filter.cls);
        const input = el('input');
        input.type = 'radio';
        input.name = filter.key;
        input.value = value;
        input.checked = value === state[filter.key];
        let ico;
        if (icon && icon.startsWith('<svg')) { ico = el('b', null, 'ico'); ico.innerHTML = icon; }
        else if (icon) ico = el('b', icon, 'ico');
        else ico = letter(text);
        const txt = el('span', text + ' ', 'txt');
        txt.append(el('i', pool.filter(e => !value || filter.test(e, value)).length.toLocaleString('en-AU'), 'n'));
        chip.append(input, ico, txt);
        chips.append(chip);
      }
      chips.addEventListener('change', e => { state[filter.key] = e.target.value; render(); });
      section.append(chips);
      box.append(section);
    }
    $('catalog-params').hidden = !useParams;
    if (focused) box.querySelector(`input[name="${focused[0]}"][value="${CSS.escape(focused[1])}"]`)?.focus();
  }

  function render(controls = true) {
    $('catalog-summary').textContent = spec[catalog].summary;
    $('q').value = state.q;
    const shown = all.filter(e => matches(e));
    if (controls) renderControls();
    $('catalog-count').textContent = shown.length.toLocaleString('en-AU');
    const out = $('catalog-results');
    out.replaceChildren();
    if (!shown.length) out.append(el('p', all.length ? 'No results match these filters.' : 'No entries yet. See docs/catalogs.md to add one.', 'behavior'));
    for (const entry of shown) out.append(card(entry));
    state.params = useParams ? slider.get() : '';
    sync();
  }

  $('q').addEventListener('input', e => { state.q = e.target.value; render(); });
  $('params-slider').addEventListener('input', () => render());
  $('catalog-filters').addEventListener('submit', e => e.preventDefault());
  $('catalog-filters').addEventListener('click', e => {
    if (!e.target.closest('[data-reset]')) return;
    for (const key of KEYS) state[key] = '';
    state.q = '';
    slider.set('');
    render();
  });
  $('filters-toggle').addEventListener('click', () => {
    const open = $('catalog-filters').classList.toggle('open');
    $('filters-toggle').setAttribute('aria-expanded', open);
  });
  render();
})();
