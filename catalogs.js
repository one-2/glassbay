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
  const [{ spec, size_buckets: BUCKETS, enums = {}, entries, results = {} }, popularity] = await Promise.all([
    fetch('catalogs.json').then(r => r.json()),
    fetch('popularity.json').then(r => r.ok ? r.json() : { entries: {} }).catch(() => ({ entries: {} }))
  ]);
  const params = new URLSearchParams(location.search);
  const $status = text => { const node = document.getElementById('status') || document.getElementById('catalog-results'); node.textContent = text; };
  // entry.html?c=<catalog>&id=<id> shows one entry in full. The catalogue pages show tiles.
  const entryPage = document.body.dataset.page === 'entry';
  const catalog = entryPage ? params.get('c') : document.body.dataset.catalog;
  const PAGE = { evals: 'evals.html', guardrails: 'guardrails.html', interp: 'interp.html', incidents: 'datasets.html' };
  const entryUrl = (c, id) => 'entry.html?c=' + encodeURIComponent(c) + '&id=' + encodeURIComponent(id);
  if (!entries[catalog]) {
    $status('No catalogue named ' + catalog + '. Open an entry from a catalogue.');
    return;
  }
  const all = entries[catalog];
  const KEYS = ['type', 'kind', 'measures', 'modality', 'format', 'rows', 'provider', 'weights', 'evaluator', 'params', 'group', 'sort'];
  const state = { q: params.get('q') || '', groupOnly: '' };
  const openGroups = new Set();
  for (const key of KEYS) state[key] = params.get(key) || '';
  const $ = id => document.getElementById(id);
  // What one row is. An eval has prompts. A dataset has rows.
  const UNIT = { evals: 'prompts', incidents: 'records' }[catalog] || 'rows';
  let slider, rowsSlider;
  if (!entryPage) {
    slider = ParamsSlider.mount($('params-slider'));
    slider.set(state.params);
    // Row counts, on the Hugging Face size scale.
    rowsSlider = ParamsSlider.mount($('rows-slider'), {
      stops: [0, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9], names: ['<1K', '1K', '10K', '100K', '1M', '10M', '100M', '>1B'],
      name: 'r', noun: UNIT, label: UNIT, any: 'number of ' + UNIT
    });
    rowsSlider.set(state.rows);
  }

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

  // Kind chips, in the order of spec[catalog].kind_groups. Every entry has one kind, so the counts add up to All.
  function kindOptions() {
    const used = k => all.some(e => e.kind === k);
    const chip = k => [k, nice(k), spec[catalog].kind_emoji[k]];
    const groups = spec[catalog].kind_groups;
    if (!groups) return [['', 'All', svg('')], ...Object.keys(spec[catalog].kinds).filter(used).map(chip)];
    return [['', 'All', svg('')], ...groups.filter(g => g.kinds.some(used)).flatMap(g => g.kinds.filter(used).map(chip))];
  }

  // A filter from a getter. get(entry) returns the entry's values, or [] when none is recorded.
  // "Not recorded" holds every entry with no value, so the labels cover all entries.
  // known lists every value the spec allows, so a value with no entry still shows with a count of 0.
  const NONE = '__none__';
  const facet = (key, title, cls, get, known = [], extra = {}) => ({
    key, title, cls,
    options: () => {
      const list = [...new Set([...known, ...all.flatMap(get)])];
      const out = [['', 'Any', svg('any')], ...list.map(v => [v, nice(v)])];
      if (all.some(e => !get(e).length)) out.push([NONE, 'Not recorded']);
      return out;
    },
    test: (e, v) => v === NONE ? !get(e).length : get(e).includes(v),
    ...extra
  });
  // One weights label for each entry: open, closed, mixed (both) or unknown. No subjects means not recorded.
  const weightsOf = e => {
    const subjects = subjectsOf(e);
    if (!subjects.length) return [];
    const known = [...new Set(subjects.map(s => s.weights).filter(w => w && w !== 'unknown'))];
    return [known.length > 1 ? 'mixed' : known[0] || 'unknown'];
  };

  // One filter per name the catalog lists in spec[catalog].filters. Type shows first, as on the Organisms page.
  // Each option is [value, label, icon]. The first option is the "All" or "Any" chip.
  const FILTERS = {
    type: { key: 'type', title: 'Type', cls: 'c-type', options: () => [['', 'All', svg('')], ['LLM', 'Model', svg('LLM')], ['Swarm', 'Swarm', svg('Swarm')]], test: (e, v) => e.type === v },
    kind: { key: 'kind', title: 'Kind', cls: 'c-topic', options: kindOptions, test: (e, v) => e.kind === v },
    measures: facet('measures', 'Measures', 'c-art', e => e.details.measures ? [e.details.measures] : [], (spec[catalog].fields.measures || {}).values),
    modalities: facet('modality', 'Modality', 'c-art', e => e.details.modalities || [], []),
    data_format: facet('format', 'Data format', 'c-art', e => e.details.data_format || [], []),
    inference: facet('provider', 'Inference providers', 'c-tool', providersOf, [], { note: ['from Hugging Face', 'Providers that serve the weights repository or its base model on Hugging Face. From inference.json.'] }),
    weights: facet('weights', 'Subject weights', 'c-art', weightsOf, [...(enums.subject_weights || []).filter(v => v !== 'unknown'), 'mixed', 'unknown']),
    evaluator: facet('evaluator', 'Evaluator', 'c-tool', e => e.source && e.source.evaluator ? [e.source.evaluator] : [], enums.evaluator)
  };
  const ORDER = ['type', 'kind', 'measures', 'modalities', 'data_format', 'inference', 'weights', 'evaluator'];
  const shownFilters = ORDER.filter(name => spec[catalog].filters.includes(name));
  const useParams = spec[catalog].filters.includes('params');
  const useRows = spec[catalog].filters.includes('rows');

  // The Details button opens or closes the Details of every tile. Details are open at first.
  let showDetails = true;

  function card(entry, full = false) {
    const article = el('article', null, full ? 'entry full' : 'entry');
    article.id = entry.id;
    const head = el('div', null, 'entry-head');
    const heading = el(full ? 'h1' : 'h3');
    const permalink = el('a', entry.name);
    permalink.href = entryUrl(catalog, entry.id);
    heading.append(permalink);
    head.append(heading);

    // Essentials only, as in a Hugging Face model tile. Everything else is on the entry page.
    const meta = el('ul', null, 'meta');
    const facts = [typeLabel(entry.type)];
    if (entry.params) facts.push(formatParams(entry.params));
    if (entry.details.rows) facts.push(entry.details.rows.toLocaleString('en-AU') + ' ' + UNIT);
    const published = entry.source && /^\d{4}-\d{2}/.test(entry.source.published || '') ? entry.source.published.slice(5, 7) + '/' + entry.source.published.slice(0, 4) : '';
    if (published) facts.push(published);
    for (const fact of facts) meta.append(el('li', fact));

    // Kind first, like a topic on an organism card. Click to filter. Then tags and providers.
    const tags = el('ul', null, 'tags topics');
    const kindItem = el('li');
    const kindButton = el('button', kindText(entry.kind));
    kindButton.type = 'button';
    kindButton.title = spec[catalog].kinds[entry.kind] || '';
    kindButton.setAttribute('aria-pressed', String(state.kind === entry.kind));
    kindButton.onclick = () => { if (full) location.href = PAGE[catalog] + '?kind=' + encodeURIComponent(entry.kind); else { state.kind = state.kind === entry.kind ? '' : entry.kind; render(); } };
    kindItem.append(kindButton);
    tags.append(kindItem);
    for (const tag of entry.tags) {
      const item = el('li');
      const button = el('button', nice(tag));
      button.type = 'button';
      button.title = 'Search for this tag';
      button.onclick = () => { if (full) location.href = PAGE[catalog] + '?q=' + encodeURIComponent(tag); else { state.q = tag; render(false); } };
      item.append(button);
      tags.append(item);
    }
    for (const name of providersOf(entry)) {
      const item = el('li');
      const button = el('button', name, 'tool');
      button.type = 'button';
      button.setAttribute('aria-pressed', String(state.provider === name));
      button.title = 'Serves these weights or the base model. Click to filter by provider.';
      if (shownFilters.includes('inference')) button.onclick = () => { if (full) location.href = PAGE[catalog] + '?provider=' + encodeURIComponent(name); else { state.provider = state.provider === name ? '' : name; render(); } };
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
    const row = el('div', null, 'tile-row');
    row.append(meta, tags);
    if (!full) {
      body.append(links);
      const more = el('details', null, 'more-info');
      more.append(el('summary', 'Details'), body);
      more.open = showDetails;
      article.append(head, row, more);
      return article;
    }

    // The entry page, like a Hugging Face model card. The Hugging Face card link joins the other links.
    const hf = el('a', 'Hugging Face card');
    hf.href = 'cards/' + catalog + '/' + entry.id + '/README.md';
    hf.title = 'This entry as a Hugging Face README.md with YAML front matter';
    links.append(hf);
    body.append(links);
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
      rows.push([key === 'rows' ? nice(UNIT) : nice(key.replace(/_/g, ' ')), shown]);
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
    const sheet = el('div', null, 'card-sheet');
    sheet.append(details, fields);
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
      sheet.append(el('h2', 'Results'), wrap);
    }
    article.append(head, row, body, sheet);
    return article;
  }

  // Show at most two rows of tags. A "+N" button reveals the rest.
  function clampTags(root) {
    for (const list of root.querySelectorAll('ul.topics')) {
      const items = [...list.children];
      const rowTops = [...new Set(items.map(li => li.offsetTop))];
      if (rowTops.length <= 2) continue;
      const limit = rowTops[1];
      const hidden = items.filter(li => li.offsetTop > limit);
      const toggle = el('li');
      const button = el('button', '', 'tag-more');
      button.type = 'button';
      toggle.append(button);
      list.append(toggle);
      hidden.forEach(li => { li.hidden = true; });
      while (toggle.offsetTop > limit && hidden.length < items.length) {
        const last = items.filter(li => !hidden.includes(li)).pop();
        last.hidden = true;
        hidden.push(last);
      }
      const all = [...hidden];
      let open = false;
      button.textContent = '+' + all.length;
      button.title = 'Show all tags';
      button.setAttribute('aria-expanded', 'false');
      button.addEventListener('click', () => {
        open = !open;
        all.forEach(li => { li.hidden = !open; });
        button.textContent = open ? 'Show less' : '+' + all.length;
        button.setAttribute('aria-expanded', open);
      });
    }
  }

  if (entryPage) {
    const entry = all.find(e => e.id === params.get('id'));
    if (!entry) {
      $status('No entry has the ID ' + params.get('id') + ' in ' + spec[catalog].title + '. Search the catalogue.');
      return;
    }
    document.title = entry.name + ' · GlassBay';
    $('status').remove();
    $('back').href = PAGE[catalog];
    $('back').textContent = '← ' + spec[catalog].title;
    $('entry').append(card(entry, true));
    return;
  }
  // Older links to <catalogue>.html#<id> open the entry page.
  const legacy = all.find(e => '#' + e.id === location.hash);
  if (legacy) {
    location.replace(entryUrl(catalog, legacy.id));
    return;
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
  }) && (!useParams || slider.matches(e.params || 0)) && (!useRows || rowsSlider.matches(e.details.rows || 0)) && matchesText(e);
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
      const pool = all.filter(e => matches(e, filter.key));
      const makeChip = ([value, text, icon]) => {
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
        return chip;
      };
      const groups = filter.key === 'kind' ? spec[catalog].kind_groups : null;
      const grouped = groups && state.group === 'mit';
      if (groups) {
        const toggle = el('button', 'Group by MIT', 'group-toggle');
        toggle.type = 'button';
        toggle.setAttribute('aria-pressed', String(grouped));
        toggle.title = 'Group the kinds by MIT AI Risk Repository subdomain';
        toggle.onclick = () => { state.group = grouped ? '' : 'mit'; state.groupOnly = ''; render(); };
        title.append(toggle);
      }
      const chips = el('div', null, 'chips');
      if (!grouped) {
        for (const option of options) chips.append(makeChip(option));
        section.append(chips);
      } else {
        chips.append(makeChip(options[0]));
        const byKind = new Map(options.slice(1).map(option => [option[0], option]));
        const used = groups.filter(g => g.kinds.some(k => byKind.has(k)));
        const label = g => (g.mit ? g.mit + ' ' : '') + g.name;
        const select = el('select', null, 'group-select');
        select.setAttribute('aria-label', 'Show one group');
        select.append(new Option('All groups', ''));
        for (const g of used) select.append(new Option(label(g), g.name));
        if (!used.some(g => g.name === state.groupOnly)) state.groupOnly = '';
        select.value = state.groupOnly;
        select.onchange = () => { state.groupOnly = select.value; render(); };
        section.append(chips, select);
        const list = el('div', null, 'kind-groups');
        for (const g of used) {
          if (state.groupOnly && g.name !== state.groupOnly) continue;
          const kinds = g.kinds.filter(k => byKind.has(k));
          const count = pool.filter(e => kinds.includes(e.kind)).length;
          const open = Boolean(state.groupOnly) || openGroups.has(g.name) || kinds.includes(state.kind);
          const head = el('button', null, 'kind-group-head');
          head.type = 'button';
          head.setAttribute('aria-expanded', String(open));
          head.append(el('span', label(g)), el('i', count.toLocaleString('en-AU'), 'n'));
          const body = el('div', null, 'chips');
          body.hidden = !open;
          for (const k of kinds) body.append(makeChip(byKind.get(k)));
          head.onclick = () => {
            const now = body.hidden;
            body.hidden = !now;
            head.setAttribute('aria-expanded', String(now));
            if (now) openGroups.add(g.name); else openGroups.delete(g.name);
          };
          list.append(head, body);
        }
        section.append(list);
      }
      section.addEventListener('change', e => { state[filter.key] = e.target.value; render(); });
      box.append(section);
    }
    $('catalog-params').hidden = !useParams;
    $('catalog-rows').hidden = !useRows;
    $('catalog-rows').querySelector('h2').textContent = nice(UNIT);
    if (focused) box.querySelector(`input[name="${focused[0]}"][value="${CSS.escape(focused[1])}"]`)?.focus();
  }

  // Sort menu, with the fields of the Hugging Face model sort menu. Hub numbers and dates come from popularity.json.
  // An entry with no Hub record sorts last. Ties go by name.
  const SORTS = {
    trending: ['Trending (7 days)', p => p.trending],
    trending30: ['Trending (30 days)', p => p.downloads30],
    likes: ['Most likes', p => p.likes],
    downloads: ['Most downloads', p => p.downloads],
    created: ['Recently created', p => p.created],
    updated: ['Recently updated', p => p.updated]
  };
  const sortKey = () => SORTS[state.sort] ? state.sort : 'trending';
  const hub = e => popularity.entries[catalog + '/' + e.id] || {};
  const sorted = list => {
    const [, field] = SORTS[sortKey()];
    const value = e => { const v = field(hub(e)); return v == null ? null : v; };
    return [...list].sort((a, b) => {
      const x = value(a), y = value(b);
      if (x == null || y == null) return (x == null) - (y == null) || a.name.localeCompare(b.name, 'en', { numeric: true });
      return (typeof x === 'string' ? y.localeCompare(x) : y - x) || a.name.localeCompare(b.name, 'en', { numeric: true });
    });
  };
  for (const [key, [label]] of Object.entries(SORTS)) $('sort').append(new Option(label, key));

  function render(controls = true) {
    $('sort').value = sortKey();
    $('catalog-summary').textContent = spec[catalog].summary;
    $('q').value = state.q;
    const shown = sorted(all.filter(e => matches(e)));
    if (controls) renderControls();
    $('catalog-count').textContent = shown.length.toLocaleString('en-AU');
    const out = $('catalog-results');
    out.replaceChildren();
    if (!shown.length) out.append(el('p', all.length ? 'No results match these filters.' : 'No entries yet. See docs/catalogs.md to add one.', 'behavior'));
    for (const entry of shown) out.append(card(entry));
    clampTags(out);
    state.params = useParams ? slider.get() : '';
    state.rows = useRows ? rowsSlider.get() : '';
    sync();
  }

  if (!entryPage) {
    const toggle = el('button', 'Details: on', 'details-toggle');
    toggle.type = 'button';
    toggle.setAttribute('aria-pressed', 'true');
    toggle.addEventListener('click', () => {
      showDetails = !showDetails;
      toggle.textContent = 'Details: ' + (showDetails ? 'on' : 'off');
      toggle.setAttribute('aria-pressed', String(showDetails));
      for (const d of document.querySelectorAll('#catalog-results details.more-info')) d.open = showDetails;
    });
    document.querySelector('.sortby').after(toggle);
  }
  $('sort').addEventListener('change', e => { state.sort = e.target.value; render(false); });
  $('q').addEventListener('input', e => { state.q = e.target.value; render(); });
  $('params-slider').addEventListener('input', () => render());
  $('rows-slider').addEventListener('input', () => render());
  $('catalog-filters').addEventListener('submit', e => e.preventDefault());
  $('catalog-filters').addEventListener('click', e => {
    if (!e.target.closest('[data-reset]')) return;
    for (const key of KEYS) state[key] = '';
    state.q = '';
    slider.set('');
    rowsSlider.set('');
    render();
  });
  $('filters-toggle').addEventListener('click', () => {
    const open = $('catalog-filters').classList.toggle('open');
    $('filters-toggle').setAttribute('aria-expanded', open);
  });
  render();
})();
