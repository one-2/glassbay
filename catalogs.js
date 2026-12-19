// GB 280: external model-level sites. Site-level links: the sites do not share model IDs.
const MODEL_SITES = [['FLI AI Safety Index', 'https://futureoflife.org/index/'], ['Artificial Analysis', 'https://artificialanalysis.ai/models'], ['CAIS dashboard', 'https://dashboard.safe.ai/']];
// Prefer the explicitly curated item page over duplicate resource links.
function entryLinks(links) {
  const hf = links['Hugging Face'];
  return Object.entries(links).filter(([name, url]) => name === 'Hugging Face' || !hf || url !== hf);
}

// A candidate whose Paper link came from a Hugging Face arXiv tag. The tag lists every paper a README cites, so the paper can be one the release only uses.
// scripts/import_candidates.py writes this sentence into the limitation (paper_note).
function paperFromTag(entry) {
  return Boolean(entry && entry.tier && entry.links && entry.links.Paper && /Paper link comes from a Hugging Face arXiv tag/.test(entry.limitation || ''));
}

// GB 175: up to max entries of other catalogues that share a risk with this one in map (data/map.json). Risk rows first, then field links.
function relatedOf(map, catalog, id, max = 5) {
  const seen = new Set(), found = [];
  for (const g of (map && map.groups) || []) {
    for (const h of [...(g.risks || []), g]) {
      const mine = (h.links || {})[catalog];
      if (!Array.isArray(mine) || !mine.some(l => l.id === id)) continue;
      for (const [c, list] of Object.entries(h.links)) {
        if (c !== catalog && Array.isArray(list)) for (const l of list) found.push({ ...l, catalog: c, group: h === g });
      }
    }
  }
  found.sort((a, b) => a.group - b.group || (a.basis !== 'field') - (b.basis !== 'field'));
  return found.filter(f => !seen.has(f.catalog + f.id) && seen.add(f.catalog + f.id)).slice(0, max);
}

// GB 224: a prefilled GitHub issue. The URL carries the title and body, so the site needs no token and no backend.
function issueUrl(title, body) {
  return 'https://github.com/one-2/glassbay/issues/new?title=' + encodeURIComponent(title) + '&body=' + encodeURIComponent(body);
}

// GB 224: the entry page back link. The list the reader came from, with its filters, when the referrer is the same catalogue page on this site. Else ''.
function listBack(referrer, origin, page) {
  try {
    const u = new URL(referrer), name = u.pathname.split('/').pop();
    return u.origin === origin && name.replace(/\.html$/, '') === page.replace(/\.html$/, '') ? name + u.search : '';
  } catch (err) { return ''; }
}

// GB 264: the name in `names` that `text` spells, ignoring case and outer spaces. Else ''. A name stays as the data spells it.
function pickName(names, text) {
  const t = String(text == null ? '' : text).trim().toLowerCase();
  return t && names.find(n => n.toLowerCase() === t) || '';
}

// GB 317: card provider (lab) from source.organisation or subjects, merging Google aliases (scripts/labs.py).
const LAB_ALIAS = { Google: 'Google DeepMind' };
function cardProviders(entry) {
  if (!entry || typeof entry !== 'object') return [];
  const norm = s => { const n = typeof s === 'string' ? s.trim() : ''; return Object.hasOwn(LAB_ALIAS, n) ? LAB_ALIAS[n] : n; };
  const org = norm(entry.source && entry.source.organisation);
  if (org && org.toLowerCase() !== 'unknown') return [org];
  const list = Array.isArray(entry.subjects) ? entry.subjects : [];
  return [...new Set(list.map(s => norm(s && s.provider)).filter(n => n && n.toLowerCase() !== 'unknown'))];
}
function providerFacetOptions(list, selected = '') {
  const counts = new Map();
  let unknown = 0;
  for (const e of list || []) {
    const ps = cardProviders(e);
    if (!ps.length) unknown++; else for (const p of ps) counts.set(p, (counts.get(p) || 0) + 1);
  }
  if (selected && selected !== 'unknown' && !counts.has(selected)) counts.set(selected, 0);
  const out = [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([n]) => [n, n]);
  return unknown || selected === 'unknown' ? [...out, ['unknown', 'Unknown']] : out;
}

// Possibly saturated (GB 119). Rule: an eval-role result where higher is better, in % or as a fraction, has a top score of 90% or more. Other rules: GB 86.
// GB 271: only verified results count (r.verified: two labellers matched the number to the paper text). Parser numbers give no saturation line.
function saturationOf(scores) {
  let top = null, topValue = -1;
  for (const r of scores || []) {
    if (!r || !r.verified) continue;
    const v = r && r.role === 'eval' && r.higher_is === 'better' && typeof r.value === 'number' ? (r.unit === '%' ? r.value / 100 : r.unit === 'fraction' ? r.value : NaN) : NaN;
    if (v > topValue) { topValue = v; top = r; }
  }
  return topValue >= 0.9 ? top : null;
}

// GB 312: the options to show. An option with a count of 0 hides, except the chosen one and the first (All or Any).
function visibleOptions(options, chosen, countOf) {
  return (options || []).filter(([value]) => !value || value === chosen || countOf(value) > 0);
}

// Evals, Control and the other catalogue pages, and the entry page. The page names its catalog in body[data-catalog].
// A catalogue page reads data/<catalogue>.json and the entry page reads data/<catalogue>/<id>.json (scripts/build.py). See catalogs/spec.json and docs/catalogs.md.
// Cards and filters copy the markup and text style of the Organisms page (app.js, organisms.html).
(async () => {
  const BUILD = '__BUILD__'; // scripts/build.py sets the build id, for the ?v= on data files
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  // An entry page reads one entry file. A catalogue page reads one catalogue file.
  const params = new URLSearchParams(location.search);
  const entryPage = document.body.dataset.page === 'entry';
  let catalog = entryPage ? params.get('c') : document.body.dataset.catalog;
  // GB 345: old entry links. Guardrails moved to Control. A Mitigations entry moved to Training or Control, so the first catalogue that holds the ID wins.
  const MOVED = { guardrails: ['control'], mitigations: ['training', 'control'] };
  const dataFile = c => 'data/' + encodeURIComponent(c) + (entryPage ? '/' + encodeURIComponent(params.get('id')) : '') + '.json?v=' + BUILD;
  if (entryPage && MOVED[catalog]) {
    for (const target of MOVED[catalog]) {
      if ((await fetch(dataFile(target)).catch(() => ({}))).ok) {
        catalog = target;
        history.replaceState(null, '', 'entry.html?c=' + encodeURIComponent(catalog) + '&id=' + encodeURIComponent(params.get('id')));
        break;
      }
    }
  }
  const dataUrl = dataFile(catalog);
  let loaded;
  try {
    loaded = await Promise.all([
      fetch(dataUrl).then(r => { if (!r.ok) throw new Error(r.status === 404 && entryPage ? 'missing' : 'HTTP ' + r.status); return r.json(); }),
      fetch('popularity.json').then(r => r.ok ? r.json() : { entries: {} }).catch(() => ({ entries: {} }))
    ]);
  } catch (err) {
    const node = document.getElementById('status') || document.getElementById('catalog-results') || document.querySelector('main');
    if (err.message === 'missing') { node.textContent = 'No entry has the ID ' + params.get('id') + ' in ' + ([...document.querySelectorAll('header a')].find(a => a.getAttribute('href') === catalog + '.html')?.textContent.trim() || catalog) + '. Search the catalogue.'; return; }
    node.textContent = 'The data did not load (' + err.message + '). Reload the page, or read the ';
    const link = document.createElement('a');
    link.href = 'https://github.com/one-2/glassbay/tree/main/catalogs';
    link.textContent = 'raw data on GitHub';
    node.append(link, '.');
    return;
  }
  const [{ spec, size_buckets: BUCKETS, enums = {}, entries, results = {} }, popularity] = loaded;
  const $status = text => { const node = document.getElementById('status') || document.getElementById('catalog-results'); node.textContent = text; };
  // entry.html?c=<catalog>&id=<id> shows one entry in full. The catalogue pages show tiles.
  const PAGE = { evals: 'evals.html', control: 'control.html', interp: 'interp.html', incidents: 'datasets.html',
    environments: 'environments.html',
    training: 'training.html', taxonomies: 'taxonomies.html', modelcards: 'modelcards.html', modelorgs: 'modelorgs.html' };
  const entryUrl = (c, id) => 'entry.html?c=' + encodeURIComponent(c) + '&id=' + encodeURIComponent(id);
  if (!entries[catalog]) {
    $status('No catalogue named ' + catalog + '. Open an entry from a catalogue.');
    return;
  }
  const all = entries[catalog];
  const KEYS = ['type', 'kind', 'measures', 'modality', 'format', 'rows', 'provider', 'inference', 'subject', 'weights', 'evaluator', 'threat', 'stage', 'oversight', 'site', 'output', 'setting', 'updates', 'testing', 'areas', 'base', 'params', 'group', 'sort', 'tier', 'agents', 'relationship'];
  const state = { q: params.get('q') || '', groupOnly: '' };
  const openGroups = new Set();
  for (const key of KEYS) state[key] = params.get(key) || '';
  // GB 223: unchecked candidates are hidden until the Checking filter says All or Auto-extracted. ?tier=all shows both.
  if (!params.has('tier')) state.tier = 'checked';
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
  const WORDS = { ai: 'AI', sae: 'SAE', saes: 'SAEs', llm: 'LLM', json: 'JSON', csv: 'CSV', saelens: 'SAELens', gemma: 'Gemma', granite: 'Granite', inspect: 'Inspect', arrow: 'Arrow', parquet: 'Parquet', cbrn: 'CBRN', pdf: 'PDF', hf: 'HF' };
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
  // Hugging Face size buckets, from the number of rows.
  const bucket = rows => rows ? BUCKETS[[1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9].filter(limit => rows >= limit).length] : '';
  const values = pick => [...new Set(all.flatMap(pick))].sort();
  const providersOf = e => [...e.inference, ...e.inference_base];
  const subjectsOf = e => e.subjects || [];
  // Top-level fields that apply to this catalogue (spec entry_fields). The page shows no other of them.
  const applies = name => spec[catalog].entry_fields.includes(name);
  const kindText = kind => (spec[catalog].kind_emoji[kind] || '') + ' ' + nice(kind);

  // Chip icons, as on the Organisms page.
  const SVG = {
    '': '<rect x="2" y="2" width="4.5" height="4.5" rx="1"/><rect x="9.5" y="2" width="4.5" height="4.5" rx="1"/><rect x="2" y="9.5" width="4.5" height="4.5" rx="1"/><rect x="9.5" y="9.5" width="4.5" height="4.5" rx="1"/>',
    Model: '<path d="M8 1.5l5.5 3v7L8 14.5l-5.5-3v-7z"/><path d="M2.5 4.5L8 7.5l5.5-3M8 7.5v7"/>',
    Swarm: '<circle cx="4" cy="11" r="2"/><circle cx="12" cy="11" r="2"/><circle cx="8" cy="4.5" r="2"/>',
    other: '<rect x="3" y="3" width="10" height="10" rx="2"/>',
    Agent: '<circle cx="8" cy="5" r="2.6"/><path d="M3 14c0-3 2.2-4.6 5-4.6s5 1.6 5 4.6M8 1.5v.9"/>',
    Classifier: '<path d="M2 3.5h12L9.2 9v4.5l-2.4-1.3V9z"/>',
    Guardrail: '<path d="M8 1.8l5 1.8v4.2c0 3-2.2 5.2-5 6.4-2.8-1.2-5-3.4-5-6.4V3.6z"/><path d="M5.6 8l1.7 1.7L10.6 6.3"/>',
    Benchmark: '<path d="M3 13.5V9M6.5 13.5V5.5M10 13.5V8M13.5 13.5V2.5M2 13.5h12"/>',
    Dataset: '<ellipse cx="8" cy="4" rx="5" ry="2"/><path d="M3 4v8c0 1.1 2.2 2 5 2s5-.9 5-2V4M3 8c0 1.1 2.2 2 5 2s5-.9 5-2"/>',
    Tool: '<path d="M10.5 2.2a3.3 3.3 0 0 0-3 4.4L2.4 11.7a1.4 1.4 0 0 0 2 2l5.1-5.1a3.3 3.3 0 0 0 4.4-3l-2 2-1.8-.5-.5-1.8z"/>',
    Unknown: '<circle cx="8" cy="8" r="5.5"/><path d="M6.2 6.4a1.9 1.9 0 1 1 2.6 1.8c-.5.3-.8.6-.8 1.2M8 11.6v.2"/>',
    any: '<circle cx="8" cy="8" r="5.5" stroke-dasharray="2 2.4"/>'
  };
  // Only icon markup that this file builds from its own fixed glyphs goes into innerHTML. Data never does.
  const TRUSTED_ICONS = new Set();
  const wrapIcon = inner => {
    const markup = '<svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + inner + '</svg>';
    TRUSTED_ICONS.add(markup);
    return markup;
  };
  const svg = name => wrapIcon(SVG[name]);

  // Sidebar glyphs for kinds, modalities and data formats, in the same line style as the chips above.
  // A value with no glyph keeps its emoji (kinds) or a letter.
  const eye = '<path d="M1.5 8S4 3.8 8 3.8 14.5 8 14.5 8 12 12.2 8 12.2 1.5 8 1.5 8z"/><circle cx="8" cy="8" r="2"/>';
  const doc = '<path d="M4 1.8h5.5L13 5.3v8.9H4z"/><path d="M9.5 1.8v3.5H13M6 8.5h5M6 11.3h5"/>';
  const table = '<rect x="2" y="3" width="12" height="10" rx="1.2"/><path d="M2 6.5h12M2 10h12M6.2 3v10"/>';
  const picture = '<rect x="2" y="3" width="12" height="10" rx="1.5"/><circle cx="6" cy="6.8" r="1.2"/><path d="M2.5 12l3.5-3.5 3 3 2-2 2.5 2.5"/>';
  const wave = '<path d="M2.5 6.5v3M5.2 4v8M8 2.5v11M10.8 4.8v6.4M13.5 6.8v2.4"/>';
  const letterT = '<path d="M3 4h10M8 4v9M5.8 13h4.4"/>';
  const ICONS = {
    scheming: eye, deception: '<circle cx="5.8" cy="8" r="3.6"/><circle cx="10.2" cy="8" r="3.6"/>',
    sycophancy: '<path d="M2.5 7h2.8v6.5H2.5zM5.3 7.3L8 2c1.4 0 2 1 1.6 2.3L9.2 6h3.6c.9 0 1.5.8 1.3 1.6l-1 4.6c-.2.8-.8 1.3-1.6 1.3H5.3"/>',
    'reward-hacking': '<circle cx="8" cy="8" r="5.5"/><circle cx="8" cy="8" r="2.2"/>',
    'dangerous-capability': '<path d="M9 1.5L3.5 9H8l-1 5.5L12.5 7H8z"/>',
    miscoordination: '<rect x="2" y="2" width="6" height="6" rx="1"/><rect x="8" y="8" width="6" height="6" rx="1"/>',
    conflict: '<path d="M3 3l10 10M13 3L3 13"/>',
    collusion: '<circle cx="4.5" cy="8" r="2.3"/><circle cx="11.5" cy="8" r="2.3"/><path d="M6.8 8h2.4"/>',
    'information-asymmetries': '<circle cx="7" cy="7" r="4.2"/><path d="M10.2 10.2L14 14"/>',
    'network-effects': '<circle cx="8" cy="3.5" r="1.7"/><circle cx="3.5" cy="12" r="1.7"/><circle cx="12.5" cy="12" r="1.7"/><path d="M7 5l-2.5 5.4M9 5l2.5 5.4M5.2 12h5.6"/>',
    'selection-pressures': '<path d="M2 3h12L9.5 8.6v4.6l-3-1.5V8.6z"/>',
    'destabilising-dynamics': '<path d="M1.5 8c1.5-4.5 3-4.5 4.5 0s3 4.5 4.5 0c.8-2 1.6-2.8 4-2.2"/>',
    'commitment-and-trust': '<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.2 7V5a2.8 2.8 0 0 1 5.6 0v2"/>',
    'emergent-agency': '<path d="M8 14V7.5M8 8c0-3-2-4.5-5-4.5 0 3 2 4.5 5 4.5zM8 10.5c0-2.5 1.8-4 5-4 0 2.5-1.8 4-5 4z"/>',
    'multi-agent-security': '<path d="M8 1.8l5 1.8v4.2c0 3-2.2 5.2-5 6.4-2.8-1.2-5-3.4-5-6.4V3.6z"/>',
    'harmful-compliance': '<path d="M8 2L14.5 13.5h-13zM8 6.5v3.2M8 11.6v.2"/>',
    jailbreak: '<rect x="3" y="7.5" width="10" height="6.5" rx="1.5"/><path d="M5.2 7.5V5.2a2.8 2.8 0 0 1 5.4-1"/>',
    suite: '<rect x="2" y="5" width="12" height="8.5" rx="1.2"/><path d="M6 5V3h4v2M2 8.8h12"/>',
    other: '<circle cx="3.8" cy="8" r=".8"/><circle cx="8" cy="8" r=".8"/><circle cx="12.2" cy="8" r=".8"/>',
    'input-classifier': '<path d="M1.8 8h7M6 5l3 3-3 3M12 3v10"/>',
    'output-classifier': '<path d="M7 8h7.2M11 5l3.2 3-3.2 3M4 3v10"/>',
    'input-output-classifier': '<path d="M3 6h9.5L10.5 4M13 10H3.5L5.5 12"/>',
    'agent-action-monitor': eye, 'safeguard-policy-model': doc,
    'rule-based': '<rect x="1.5" y="5.5" width="13" height="5" rx="1"/><path d="M4.5 5.5v2.4M7 5.5v1.8M9.5 5.5v2.4M12 5.5v1.8"/>',
    sae: '<path d="M3 13V8.5M6.5 13V4M10 13V9.5M13.5 13V6"/>',
    transcoder: '<path d="M2 8h4.5l3-4H14M6.5 8l3 4H14"/>',
    crosscoder: '<path d="M2 4c5 0 5 8 12 8M2 12c5 0 5-8 12-8"/>',
    probe: '<circle cx="11" cy="5" r="2.6"/><path d="M9.1 6.9L3 13"/>',
    'steering-vector': '<path d="M3 13L13 3M13 3H7.2M13 3v5.8"/>',
    circuit: '<rect x="5.5" y="5.5" width="5" height="5" rx=".8"/><path d="M2 6.5h3.5M2 9.5h3.5M10.5 6.5H14M10.5 9.5H14M6.5 2v3.5M9.5 2v3.5M6.5 10.5V14M9.5 10.5V14"/>',
    'incident-database': '<ellipse cx="8" cy="4" rx="5" ry="2"/><path d="M3 4v8c0 1.1 2.2 2 5 2s5-.9 5-2V4M3 8c0 1.1 2.2 2 5 2s5-.9 5-2"/>',
    'incident-list': '<path d="M5.5 4h8.5M5.5 8h8.5M5.5 12h8.5M2 4h.6M2 8h.6M2 12h.6"/>',
    'incident-report': doc,
    'transcript-set': '<path d="M2.5 3h11v7.5H7.6L4.5 13.5v-3h-2z"/>',
    'audit-dataset': '<path d="M2.2 4.2l1.4 1.4L6 3M2.2 10l1.4 1.4L6 8.8M8.5 4.5H14M8.5 10.2H14"/>',
    'deployment-log': '<rect x="1.8" y="3" width="12.4" height="10" rx="1.5"/><path d="M4.5 6.6l2 1.6-2 1.6M8 10.4h3.2"/>',
    propensity: '<path d="M2 13l4-5 3 3 5-7M10 4h4v4"/>',
    capability: '<path d="M3 11a5.5 5.5 0 1 1 10 0M8 11l3-4"/>',
    'control-protocol': '<path d="M2 4.5h12M2 11.5h12"/><circle cx="5.5" cy="4.5" r="1.5"/><circle cx="10.5" cy="11.5" r="1.5"/>',
    mixed: '<circle cx="8" cy="8" r="5.5"/><path d="M8 2.5v11"/>',
    open: '<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.2 7V5a2.8 2.8 0 0 1 5.4-1"/>',
    closed: '<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.2 7V5a2.8 2.8 0 0 1 5.6 0v2"/>',
    none: '<circle cx="8" cy="8" r="5.5"/><path d="M5.5 8h5"/>',
    unknown: '<circle cx="8" cy="8" r="5.5"/><path d="M6.2 6.4a1.9 1.9 0 1 1 2.6 1.8c-.5.3-.8.6-.8 1.2M8 11.6v.2"/>',
    developer: '<path d="M5.5 5L2.5 8l3 3M10.5 5l3 3-3 3"/>',
    'third-party': '<circle cx="5.5" cy="5.5" r="2"/><circle cx="11" cy="6.5" r="1.6"/><path d="M2 13c0-2.5 1.7-4 3.5-4s3.5 1.5 3.5 4M9.5 10.2c.5-.3 1-.4 1.5-.4 1.5 0 2.5 1.2 2.5 3.2"/>',
    government: '<path d="M2 6L8 2.5 14 6zM3.5 7.5v5M6.5 7.5v5M9.5 7.5v5M12.5 7.5v5M2 13.5h12"/>',
    text: letterT, tabular: table, document: doc, image: picture, audio: wave,
    csv: table, parquet: table, imagefolder: picture, audiofolder: wave,
    json: '<path d="M6 2.5c-2 0-2 1-2 2.5s0 2.5-1.5 3c1.5.5 1.5 1.5 1.5 3s0 2.5 2 2.5M10 2.5c2 0 2 1 2 2.5s0 2.5 1.5 3c-1.5.5-1.5 1.5-1.5 3s0 2.5-2 2.5"/>'
  };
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

  // A filter from a getter. get(entry) returns the entry's values. An entry with no value gets the fallback label,
  // so the labels cover all entries.
  // known lists every value the spec allows, so a value with no entry still shows with a count of 0.
  const facet = (key, title, cls, get, known = [], extra = {}, fallback = 'unknown') => {
    const valuesOf = e => get(e).length ? get(e) : [fallback];
    return {
      key, title, cls,
      options: () => {
        const list = [...new Set([...known, ...all.flatMap(valuesOf)])];
        return [['', 'Any', svg('any')], ...list.map(v => [v, (extra.labels || {})[v] || nice(v)])];
      },
      test: (e, v) => valuesOf(e).includes(v),
      ...extra
    };
  };
  // One weights label for each entry: open, closed, mixed (both) or unknown. No subjects means unknown.
  const weightsOf = e => {
    const subjects = subjectsOf(e);
    if (!subjects.length) return ['unknown'];
    const known = [...new Set(subjects.map(s => s.weights).filter(w => w && w !== 'unknown'))];
    return [known.length > 1 ? 'mixed' : known[0] || 'unknown'];
  };

  // One filter per name the catalog lists in spec[catalog].filters. Type shows first, as on the Organisms page.
  // Each option is [value, label, icon]. The first option is the "All" or "Any" chip.
  // Subject filter. A catalogue can list hundreds of subject models, so the chips show the names that at least two entries share,
  // most common first, at most SUBJECT_CHIPS. Any other subject is found with the type-ahead box under the chips (GB 264).
  const SUBJECT_CHIPS = 20;
  const subjectNames = e => [...new Set(subjectsOf(e).map(s => s.canonical || s.name).filter(n => n && n.toLowerCase() !== 'unknown'))];
  const topNames = (namesOf, key, title, search) => ({
    key, title, cls: 'c-art',
    options: () => {
      const counts = new Map();
      for (const e of all) for (const n of namesOf(e)) counts.set(n, (counts.get(n) || 0) + 1);
      const top = [...counts].filter(([, n]) => n >= 2).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, SUBJECT_CHIPS);
      // GB 224: a ?subject= from an entry page can name a subject outside the list. It stays as one chip, so the filter stays visible and clearable.
      if (state.subject && !top.some(([n]) => n === state.subject)) top.push([state.subject, 0]);
      return [['', 'Any', svg('any')], ...top.map(([n]) => [n, n])];
    },
    test: (e, v) => namesOf(e).includes(v),
    // GB 264: type-ahead over every name. The chips show only the common ones.
    allNames: search ? () => [...new Set(all.flatMap(namesOf))].sort((a, b) => a.localeCompare(b)) : null
  });
  // GB 312: "Subject" read as a search topic. The title says what it is, and a help mark explains it.
  const subjectFilter = { ...topNames(subjectNames, 'subject', 'Model tested', true), note: ['The models or systems this entry tests, covers or was run on. Other models are in the search box.'] };
  const baseFilter = topNames(e => e.base_model ? [e.base_model] : [], 'base', 'Base model');
  // A candidate passed only the automatic gate (spec tier). The filter shows when the catalogue has any.
  const isCandidate = e => Boolean(e.tier);
  // GB 206, GB 313: swarm filters. Agents uses count buckets; >100 and >1,000 show only when entries match them.
  const AGENT_BUCKETS = [['2 to 5', 2, 5], ['6 to 20', 6, 20], ['21 to 100', 21, 100], ['Over 100', 101, Infinity], ['Over 1,000', 1001, Infinity]];
  const agentBuckets = e => {
    const a = e.swarm && e.swarm.agents;
    if (a == null) return [];
    const lo = typeof a === 'number' ? a : a.min, hi = typeof a === 'number' ? a : a.max;
    return AGENT_BUCKETS.filter(([, from, to]) => hi >= from && lo <= to).map(b => b[0]);
  };
  const fieldValues = name => ((spec[catalog].fields || {})[name] || {}).values;
  const FILTERS = {
    agents: facet('agents', 'Agents', 'c-art', agentBuckets, [], {
      options: () => {
        const tierPool = state.tier === 'checked' ? all.filter(e => !isCandidate(e)) : state.tier === 'candidate' ? all.filter(isCandidate) : all;
        const used = new Set(tierPool.flatMap(e => agentBuckets(e).length ? agentBuckets(e) : ['unknown']));
        const tail = ['Over 100', 'Over 1,000'].filter(b => used.has(b) || state.agents === b);
        const list = ['2 to 5', '6 to 20', '21 to 100', ...tail, ...(used.has('unknown') || all.some(e => !agentBuckets(e).length) ? ['unknown'] : [])];
        return [['', 'Any', svg('any')], ...list.map(v => [v, nice(v)])];
      }
    }),
    // GB 269, GB 313: Swarm = cooperative and mixed-motive systems directed at a common objective.
    relationship: facet('relationship', 'Relationship', 'c-topic', e => { const o = e.swarm && e.swarm.objectives; return o && o !== 'unknown' ? (o === 'competitive' ? [o] : [o, 'swarm']) : []; }, ['cooperative', 'competitive', 'mixed-motive', 'swarm'], { labels: { swarm: 'Swarm: cooperative or mixed-motive' }, note: ['Swarm: cooperative and mixed-motive systems directed at a common objective.'] }),
    tier: { key: 'tier', title: 'Checking', cls: 'c-tool', note: ['Checked: checked by an AI agent against the source; not reviewed by a person.'], options: () => [['all', 'All', svg('')], ['checked', 'Checked'], ['candidate', 'Auto-extracted, unchecked']], test: (e, v) => v === 'all' || isCandidate(e) === (v === 'candidate') },
    type: { key: 'type', title: 'System type', cls: 'c-type', options: () => [['', 'All', svg('')], ...(enums.type || []).map(v => [v, v, svg(SVG[v] ? v : 'other')])], test: (e, v) => e.type === v },
    kind: { key: 'kind', title: 'Type', cls: 'c-topic', options: kindOptions, test: (e, v) => e.kind === v },
    measures: facet('measures', 'Measures', 'c-art', e => e.details.measures ? [e.details.measures] : [], (spec[catalog].fields.measures || {}).values),
    modalities: facet('modality', 'Modality', 'c-art', e => e.details.modalities || [], []),
    data_format: facet('format', 'Data format', 'c-art', e => e.details.data_format || [], []),
    inference: facet('inference', 'Inference providers', 'c-tool', providersOf, [], { note: ['on Hugging Face'] }, 'none'),
    provider: { key: 'provider', title: 'Provider', cls: 'c-art',
      options: () => [['', 'Any', svg('any')], ...providerFacetOptions(all.filter(e => !shownFilters.includes('tier') || FILTERS.tier.test(e, state.tier)), state.provider)],
      test: (e, v) => v === 'unknown' ? !cardProviders(e).length : cardProviders(e).includes(v) },
    subject: subjectFilter,
    base_model: baseFilter,
    weights: facet('weights', 'Subject weights', 'c-art', weightsOf, [...(enums.subject_weights || []).filter(v => v !== 'unknown'), 'mixed', 'unknown']),
    third_party_testing: facet('testing', 'Third-party testing', 'c-tool', e => e.details.third_party_testing ? [e.details.third_party_testing] : [], ((spec[catalog].fields || {}).third_party_testing || {}).values),
    safety_areas: facet('areas', 'Safety areas', 'c-topic', e => e.details.safety_areas || [], ((spec[catalog].fields || {}).safety_areas || {}).values),
    evaluator: facet('evaluator', 'Evaluator', 'c-tool', e => e.source && e.source.evaluator ? [e.source.evaluator] : [], [], { labels: { unknown: 'Not tagged' } }),
    // Mitigation fields. Values come from the spec. threat is a list, stage and oversight are single values.
    threat: facet('threat', 'Threat', 'c-topic', e => e.details.threat || [], ((spec[catalog].fields || {}).threat || {}).values),
    stage: facet('stage', 'Stage', 'c-topic', e => e.details.stage ? [e.details.stage] : [], ((spec[catalog].fields || {}).stage || {}).values),
    oversight: facet('oversight', 'Oversight', 'c-topic', e => e.details.oversight ? [e.details.oversight] : [], ((spec[catalog].fields || {}).oversight || {}).values),
    // GB 223. Single-value or list fields of one catalogue each. The hook site shows its identifiers as they are written (resid-post).
    site: facet('site', 'Hook site', 'c-art', e => e.details.site ? [e.details.site] : [], fieldValues('site'), { labels: Object.fromEntries((fieldValues('site') || []).map(v => [v, v])) }),
    output: facet('output', 'Output', 'c-art', e => e.details.output ? [e.details.output] : [], fieldValues('output')),
    setting: facet('setting', 'Setting', 'c-topic', e => e.details.setting || [], fieldValues('setting')),
    updates: facet('updates', 'Updates', 'c-art', e => e.details.updates ? [e.details.updates] : [], fieldValues('updates'))
  };
  const ORDER = ['tier', 'type', 'kind', 'provider', 'agents', 'relationship', 'measures', 'modalities', 'data_format', 'inference', 'subject', 'base_model', 'weights', 'third_party_testing', 'safety_areas', 'evaluator', 'threat', 'stage', 'oversight', 'site', 'output', 'setting', 'updates'];
  const shownFilters = ORDER.filter(name => name === 'tier' ? all.some(isCandidate) : spec[catalog].filters.includes(name));
  const useParams = spec[catalog].filters.includes('params') && all.some(e => e.params);
  const useRows = spec[catalog].filters.includes('rows') && all.some(e => e.details?.rows);

  // The Details button opens or closes the Details of every tile. Details are open at first.
  let showDetails = true;

  // Per-model results. Every value shows its n and spread. An unknown n reads "?".
  const SPREAD = { ci95: '95% CI', sd: 'SD', se: 'SE', range: 'Range' };
  const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');
  const valueText = r => String(r.value) + (r.unit ? (r.unit === '%' ? '' : ' ') + r.unit : '');
  const nText = r => r.n == null ? '?' : r.n + (r.n_unit ? ' ' + r.n_unit : '');
  const spreadText = r => r.spread ? (SPREAD[r.spread.type] || r.spread.type) + ' ' + r.spread.low + ' to ' + r.spread.high : r.spread_note || '';
  const sourceLink = r => {
    const src = r.source || {};
    const link = el('a', src.name || 'Source');
    if (src.url) link.href = src.url;
    const out = el('span', null, 'result-source');
    out.append(link, ' · ' + (r.locator || ''));
    return out;
  };
  // The three best records of a metric. Better or worse decides the order. Without a direction, the most recent dates come first.
  function bestThree(records) {
    const directions = new Set(records.map(r => r.higher_is).filter(Boolean));
    const direction = directions.size === 1 ? [...directions][0] : null;
    const list = records.slice();
    if (direction === 'better') list.sort((x, y) => y.value - x.value);
    else if (direction === 'worse') list.sort((x, y) => x.value - y.value);
    else list.sort((x, y) => (y.date || '').localeCompare(x.date || ''));
    return { direction, top: list.slice(0, 3) };
  }

  // Roles whose records rank models by the entry's own metric. Other roles (judge, model) show the entry used as a tool, so they are not ranked.
  const RANKED = ['eval', 'guardrail', 'attack', 'interp'];
  const clip = (text, max) => text.length > max ? text.slice(0, max - 1).trimEnd() + '…' : text;
  // One line: model, value, setting, n, spread, role and source. The full setting is in the title.
  function resultLine(r) {
    const item = el('li');
    item.append(el('strong', (r.model && r.model.name) || 'Unknown'), ' ', el('span', valueText(r), 'result-facts'));
    if (r.verified) { const chip = el('span', 'verified ' + r.verified.date, 'result-chip'); chip.title = 'Two labellers matched this number to the paper text on ' + r.verified.date + '.'; item.append(' ', chip); }
    if (r.setting) {
      const setting = el('span', ' · ' + clip(r.setting, 80), 'result-facts');
      setting.title = r.setting;
      item.append(setting);
    }
    const rest = ['n = ' + nText(r), spreadText(r), RANKED.includes(r.role) && r.role !== 'eval' ? r.role : ''].filter(Boolean);
    item.append(el('span', ' · ' + rest.join(' · '), 'result-facts'), ' ', sourceLink(r));
    return item;
  }

  // The viewer files load on first use. Pages that never open a results table do not fetch them.
  let viewerLoad;
  function loadViewer() {
    const add = (tag, attrs) => new Promise((resolve, reject) => {
      const node = Object.assign(document.createElement(tag), attrs);
      node.onload = resolve;
      node.onerror = () => reject(new Error('Could not load ' + (attrs.src || attrs.href)));
      document.head.append(node);
    });
    viewerLoad = viewerLoad || Promise.all([add('link', { rel: 'stylesheet', href: 'vendor/gridjs/mermaid.min.css' }), add('script', { src: 'vendor/gridjs/gridjs.umd.js' })])
      .then(() => add('script', { src: 'results-viewer.js' }));
    return viewerLoad;
  }

  // GB 266: the evals a model card reports, one row each (details.reports_evals, via data/evalcards.json). An eval in the catalogue links to its entry. The card column links to the table in the card.
  function cardEvals(entry) {
    const box = el('section', null, 'card-evals'), wrap = el('div', null, 'table-wrap'), table = el('table', null, 'grid'), body = el('tbody');
    const n = entry.details.reports_evals.length;
    box.append(el('h2', 'Evals this card reports (' + n + ')'), el('p', 'Safety evals only, as the card prints them. GlassBay did not re-run them.', 'results-summary'), wrap);
    const head = el('tr'), thead = el('thead');
    for (const h of ['Eval', 'Reported result', 'Setup', 'Card section']) head.append(el('th', h));
    thead.append(head);
    table.append(thead, body);
    wrap.append(table);
    // Rows build first, so a failed fetch still shows them. The fetch only adds eval names.
    const links = [];
    for (const l of entry.details.reports_evals) {
      const name = el('td'), where = el('td');
      if (l.id) { const a = el('a', l.id); a.href = entryUrl('evals', l.id); name.append(a); links.push([l.id, a]); } else name.textContent = l.name;
      if (l.link) { const a = el('a', l.section); a.href = l.link; a.rel = 'noopener'; where.append(a); } else where.textContent = l.section;
      const tr = el('tr');
      tr.append(name, el('td', l.result || ''), el('td', l.setup || ''), where);
      body.append(tr);
    }
    fetch('data/evalcards.json?v=' + BUILD).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(map => {
      const names = Object.fromEntries(((map.cards || {})[entry.id] || []).map(l => [l.id, l.name]));
      for (const [id, a] of links) if (names[id]) a.textContent = names[id];
    }).catch(err => { box.append(el('p', 'Eval names failed to load (' + err.message + ').', 'results-summary')); });
    return box;
  }

  // GB 271: verified rows show first. "Show unverified" adds the parser rows, as on the Results page.
  function resultsSection(everything) {
    const section = el('section', null, 'entry full results-section');
    section.id = 'entry-results';
    section.setAttribute('aria-labelledby', 'results-heading');
    const papersOf = list => new Set(list.map(r => r && r.source && r.source.url).filter(Boolean)).size;
    const checked = everything.filter(r => r.verified).length;
    const content = el('div');
    let showAll = false;
    const render = () => { content.replaceChildren(); fillResults(content, showAll ? everything : everything.filter(r => r.verified), showAll, everything.length); };
    const head = el('div', null, 'entry-head');
    const heading = el('h2', 'Results');
    heading.id = 'results-heading';
    head.append(heading, el('span', plural(everything.length, 'result') + ' from ' + plural(papersOf(everything), 'paper') + ', ' + checked + ' verified', 'results-summary'));
    section.append(head);
    if (checked < everything.length) {
      const toggle = el('label', null, 'rl-unv'), box = el('input');
      box.type = 'checkbox';
      box.addEventListener('change', () => { showAll = box.checked; render(); });
      toggle.append(box, 'Show unverified');
      section.append(toggle);
    }
    render();
    section.append(content);
    return section;
  }

  function fillResults(section, scores, showAll, total) {
    const papersOf = list => new Set(list.map(r => r.source.url)).size;
    if (showAll) {
      const warn = el('p', 'The paper parser is unreliable and these numbers are probably wrong. ', 'results-warning');
      const warnLink = el('a', 'The fix is tracked in issue 52'); warnLink.href = 'https://github.com/one-2/glassbay/issues/52';
      warn.append(warnLink);
      section.append(warn);
    } else if (!scores.length) {
      section.append(el('p', 'No verified results for this entry. ' + total + ' from the paper parser are hidden.', 'results-warning'));
      return;
    }
    const sat = saturationOf(scores);
    if (sat) {
      const mark = el('p', null, 'saturation-mark');
      mark.append(el('strong', 'Possibly saturated. '), 'Top verified score ' + valueText(sat) + ' by ' + sat.model.name + ' · ', sourceLink(sat));
      mark.title = 'Rule: a verified top score of 90% or more, where higher is better. Two labellers matched the number to the paper text on ' + sat.verified.date + '. Other rules are in GB 86.';
      section.append(mark);
    }
    const ranked = scores.filter(r => RANKED.includes(r.role));
    const used = scores.filter(r => !RANKED.includes(r.role));
    const byMetric = new Map();
    for (const r of ranked) byMetric.set(r.metric, [...(byMetric.get(r.metric) || []), r]);
    const metrics = [...byMetric].sort((x, y) => y[1].length - x[1].length || x[0].localeCompare(y[0])).slice(0, 3);
    for (const [name, records] of metrics) {
      const { direction, top } = bestThree(records);
      const units = new Set(records.map(r => r.unit || ''));
      const unit = units.size === 1 ? [...units][0] : ''; // a unit shows only when every record shares it
      const note = [unit, direction === 'better' ? 'higher is better' : direction === 'worse' ? 'lower is better' : ''].filter(Boolean).join(' · ');
      const title = el('p', name, 'metric-title');
      if (note) title.append(el('span', note, 'metric-note'));
      const list = el('ol', null, 'top-results');
      for (const r of top) list.append(resultLine(r));
      section.append(title, list);
    }
    // The entry is the judge or the tool here. Ranking would compare the wrong things, so show examples only.
    if (used.length) {
      const label = used.every(r => r.role === 'judge') ? 'Used as judge' : used.every(r => r.role === 'model') ? 'Tested as a model' : 'Used as judge or model';
      const title = el('p', label + ': ' + plural(used.length, 'result') + ' from ' + plural(papersOf(used), 'paper'), 'metric-title');
      const list = el('ul', null, 'top-results');
      for (const r of used.slice(0, 5)) {
        const line = resultLine(r);
        line.firstChild.after(' · ' + r.metric);
        list.append(line);
      }
      section.append(title, list);
    }
    // The full table is a Grid.js viewer (results-viewer.js). It draws when the section first opens.
    const all = el('details', null, 'all-results');
    all.append(el('summary', 'Show all ' + scores.length + ' results'));
    all.addEventListener('toggle', () => {
      if (all.open && !all.dataset.ready) { all.dataset.ready = '1'; loadViewer().then(() => { ResultsViewer.mount(all, scores); const card = el('section', null, 'rv-detail'); card.append(el('h3', 'Across sources'), ...ResultsViewer.meta(scores).map(t => el('p', t))); all.append(card); }); }
    });
    section.append(all);
  }

  // GB 223. The key fact of a tile replaces the Type word, which is the same on nearly every entry of a catalogue. No entry data: Type stays.
  const month = d => /^\d{4}(-\d{2})?/.test(d || '') ? d.slice(0, 7) : '';
  function keyFacts(entry) {
    const d = entry.details || {};
    const fact = {
      modelcards: () => entry.source && entry.source.organisation,
      modelorgs: () => entry.license === 'other' ? entry.license_name : entry.license,
      interp: () => d.site && [d.site, d.layers ? (/^\d+$/.test(d.layers) ? 'layer ' : 'layers ') + d.layers : ''],
      incidents: () => d.period_start || d.period_end ? (d.period_start && d.period_end ? month(d.period_start) + ' to ' + month(d.period_end) : d.period_start ? 'from ' + month(d.period_start) : 'to ' + month(d.period_end)) : ''
    }[catalog];
    const value = fact && fact();
    return value ? [].concat(value).filter(Boolean) : [entry.type];
  }
  // Access and openness come from fields the entry has. Access: open (public in the data), gated or private. No new field.
  const accessOf = entry => ((entry.details || {}).access || '').replace('public', 'open');
  const opennessOf = entry => (entry.details || {}).deployment === 'open-weights' ? 'open-weight'
    : catalog === 'modelcards' && weightsOf(entry)[0] !== 'unknown' && weightsOf(entry)[0] !== 'mixed' ? weightsOf(entry)[0] + '-weight' : '';

  function card(entry, full = false) {
    const article = el('article', null, (full ? 'entry full' : 'entry') + (isCandidate(entry) ? ' candidate' : ''));
    article.id = entry.id;
    const head = el('div', null, 'entry-head');
    const heading = el(full ? 'h1' : 'h3');
    if (!full) heading.setAttribute('aria-level', '2'); // the page has no h2 before the cards
    const permalink = el('a', entry.name);
    permalink.href = entryUrl(catalog, entry.id);
    heading.append(permalink);
    head.append(heading);
    if (full) {
      const report = el('a', 'Report a problem', 'results-link report-link');
      report.href = issueUrl('Problem with ' + catalog + '/' + entry.id, 'Entry: ' + entry.id + '\nCatalogue: ' + catalog + '\nPage: ' + new URL(entryUrl(catalog, entry.id), location.href).href
        + '\n\nTick each field that is wrong. Give the right value and a source.\n- [ ] Name\n- [ ] Type or tags\n- [ ] Description\n- [ ] Links or source\n- [ ] Facts\n- [ ] Subjects\n- [ ] Other:\n');
      head.append(report);
    }
    if (!full && !isCandidate(entry) && entry.checked) {
      const checked = el('span', 'Checked ' + formatDate(entry.checked), 'candidate-badge');
      checked.title = 'An AI agent checked this entry against its source on this date. A person has not reviewed it.';
      head.append(checked);
    }
    if (isCandidate(entry)) {
      const badge = el('span', 'auto-extracted, unchecked' + (entry.tier === 'uncertain' ? ', uncertain' : ''), 'candidate-badge');
      badge.title = 'This entry passed an automatic gate. A person has not checked it. Fields can be wrong or missing.' + (entry.tier === 'uncertain' ? ' An earlier gate run rejected it.' : '');
      head.append(badge);
      if (paperFromTag(entry)) {
        const note = el('span', 'paper from tag', 'candidate-badge');
        note.title = 'The Paper link comes from a Hugging Face arXiv tag, which lists every paper the README cites. The release may only use that paper.';
        head.append(note);
      }
    }
    // Per-model results of this entry, from catalogs/_results/<catalog>/<id>.json.
    const scores = results[catalog + '/' + entry.id] || [];
    if (scores.length) {
      const chip = el('span', scores.length + (scores.length === 1 ? ' result' : ' results'), 'result-chip');
      chip.title = 'The paper parser is unreliable and these numbers are probably wrong.';
      head.append(chip);
    }

    // Essentials only, as in a Hugging Face model tile. Everything else is on the entry page.
    const meta = el('ul', null, 'meta');
    const facts = keyFacts(entry);
    if (applies('params') && entry.params) facts.push(formatParams(entry.params) + ' params');
    if (entry.details.rows) facts.push(entry.details.rows.toLocaleString('en-AU') + ' ' + UNIT);
    const access = accessOf(entry);
    if (access && access !== 'open') facts.push(access + ' access');
    const openness = opennessOf(entry);
    if (openness) facts.push(openness);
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
    for (const name of applies('inference') ? providersOf(entry) : []) {
      const item = el('li');
      const button = el('button', name, 'tool');
      button.type = 'button';
      button.setAttribute('aria-pressed', String(state.inference === name));
      button.title = 'Serves these weights or the base model. Click to filter by provider.';
      if (shownFilters.includes('inference')) button.onclick = () => { if (full) location.href = PAGE[catalog] + '?inference=' + encodeURIComponent(name); else { state.inference = state.inference === name ? '' : name; render(); } };
      item.append(button);
      tags.append(item);
    }

    const body = el('div', null, 'entry-body');
    // A candidate shows a sentence that a local model wrote (GB 237). The entry page keeps the gate text under it. Without a sentence, the tile shows the gate text.
    if (isCandidate(entry) && entry.description) {
      const by = el('strong', 'Written by a model, not checked', 'why-label');
      by.title = 'A local language model wrote this sentence from the lead\'s metadata. A person has not checked it.';
      body.append(by, el('p', entry.description, 'behavior'));
    }
    if (isCandidate(entry) && (!entry.description || full)) body.append(el('strong', 'Why we accepted it', 'why-label'));
    if (!entry.description || full) body.append(el('p', entry.behavior, 'behavior'));
    const links = el('p', null, 'links');
    for (const [name, url] of entryLinks(entry.links)) {
      const a = el('a', name);
      a.href = url;
      links.append(a);
    }
    const row = el('div', null, 'tile-row');
    row.append(meta, tags);
    if (!full) {
      body.append(links);
      // A run command shows only when the entry has one.
      const task = (entry.details.inspect_tasks || [])[0] || entry.details.inspect_repo_task;
      if (task) {
        const run = el('p', null, 'run-command');
        run.append(el('code', 'inspect eval ' + task));
        body.append(run);
      }
      const more = el('details', null, 'more-info');
      more.append(el('summary', 'Details'), body);
      more.open = showDetails;
      article.append(head, row, more);
      return article;
    }

    body.append(links);
    const details = el('dl');
    for (const [field, name] of [['setup', 'Setup'], ['evidence', 'Evidence'], ['limitation', 'Limitation']]) {
      const group = el('div', null, field);
      group.append(el('dt', name), el('dd', entry[field]));
      if (field === 'evidence' && /\d+(\.\d+)?\s?%|\b0\.\d{2,}\b/.test(entry.evidence || '')) {
        const warn = el('p', 'A parser read the numbers in this evidence from a paper or model card. Nobody has checked them against the source. ', 'results-warning');
        const warnLink = el('a', 'Tracked in issue 56'); warnLink.href = 'https://github.com/one-2/glassbay/issues/56';
        warn.append(warnLink);
        group.querySelector('dd').append(warn);
      }
      details.append(group);
    }
    // Each row is [name, value, optional]. A required field with no value reads "Unknown". An optional row with no value is hidden.
    const fields = el('dl', null, 'facts');
    let baseLink = entry.base_model || '';
    if (entry.base_model_url) {
      baseLink = el('a', entry.base_model);
      baseLink.href = entry.base_model_url;
    }
    // Several models: other_models are listed with the base model, each linked to Hugging Face. They are not shown again as a detail row.
    const others = entry.details.other_models || [];
    if (others.length) {
      baseLink = el('span');
      [entry.base_model, ...others].filter(Boolean).forEach((id, i) => {
        const link = el('a', id);
        link.href = 'https://huggingface.co/' + id;
        baseLink.append(i ? ', ' : '', link);
      });
    }
    const providers = [entry.inference.join(', '), entry.inference_base.length ? entry.inference_base.join(', ') + ' (base model)' : ''].filter(Boolean).join('; ');
    const rows = [
      ['System type', entry.type],
      ['Type', nice(entry.kind) + ': ' + spec[catalog].kinds[entry.kind]]
    ];
    if (applies('params')) rows.push(['Parameters', entry.params ? entry.params.toLocaleString('en-AU') + ' (' + formatParams(entry.params) + ')' : '', true]);
    if (applies('base_model')) rows.push([catalog === 'interp' ? 'Covered models' : others.length ? (entry.base_model ? 'Base model and others' : 'Models read') : 'Base model', baseLink, true]); // GB 281: on a tool page the model list is the coverage list
    if (applies('license')) rows.push(['Licence', entry.license || '', true]);
    if (applies('inference')) rows.push(['Inference providers', providers, true]);
    const group = (spec[catalog].kind_groups || []).find(g => g.kinds.includes(entry.kind));
    if (group) rows.splice(2, 0, ['Risk group', (group.mit ? 'MIT AI Risk Repository ' + group.mit + ', ' : '') + group.name]);
    for (const key of Object.keys(spec[catalog].fields)) {
      // The Inspect fields are identifiers. nice() would change them, so they have their own row below.
      if (key === 'other_models' || key === 'reports_evals' || key === 'inspect_tasks' || key === 'inspect_commit' || key === 'docker_images' || key === 'run_source' || key.startsWith('inspect_repo')) continue;
      const value = entry.details[key];
      const shown = value == null ? '' : Array.isArray(value) ? value.map(nice).join(', ')
        : typeof value === 'number' ? value.toLocaleString('en-AU') + (key === 'rows' ? ' (' + bucket(value) + ')' : '')
        : spec[catalog].fields[key].type === 'enum' ? nice(key === 'access' && value === 'public' ? 'open' : value) : String(value);
      rows.push([key === 'rows' ? nice(UNIT) : nice(key.replace(/_/g, ' ')), shown, !(spec[catalog].fields[key].required || (spec[catalog].fields[key].required_for || []).includes(entry.kind))]);
    }
    // GB 224: on the entry page a subject name links to the catalogue filtered by that subject.
    const subjects = subjectsOf(entry).length ? el('span') : '';
    subjectsOf(entry).forEach((s, i) => {
      const name = s.canonical || s.name, text = s.name + ' (' + [s.provider, s.version, s.release_date, s.weights === 'unknown' ? '' : s.weights + ' weights', s.hf_id].filter(Boolean).join(', ') + ')';
      if (i) subjects.append('; ');
      if (full && spec[catalog].filters.includes('subject') && name && name.toLowerCase() !== 'unknown') {
        const a = el('a', s.name);
        a.href = PAGE[catalog] + '?subject=' + encodeURIComponent(name);
        subjects.append(a, text.slice(s.name.length));
      } else subjects.append(text);
    });
    const swarm = entry.swarm || {};
    const agents = swarm.agents == null ? '' : typeof swarm.agents === 'number' ? swarm.agents + ' agents' : swarm.agents.min + ' to ' + swarm.agents.max + ' agents';
    const swarmText = entry.swarm ? [agents, swarm.composition, swarm.objectives, swarm.roles ? 'roles: ' + swarm.roles.join(', ') : ''].filter(v => v && v !== 'unknown').map(nice).join(' · ') : '';
    const source = entry.source || {};
    const sourceText = [source.authors ? source.authors.join(', ') : '', source.organisation, source.published, source.publication, source.evaluator && source.evaluator !== 'unknown' ? source.evaluator + ' evaluator' : source.evaluator_model ? source.evaluator_model + ' evaluator (written by a model, not checked)' : '']
      .filter(v => v && v !== 'unknown').map((v, i) => i < 3 ? v : nice(v)).join(' · ');
    const tasks = entry.details.inspect_tasks || [];
    if (tasks.length) {
      const commands = el('span');
      // The install line pins inspect_evals to the commit at which the task names were checked.
      const commit = entry.details.inspect_commit;
      if (commit) commands.append(el('code', 'pip install git+https://github.com/UKGovernmentBEIS/inspect_evals@' + commit), el('br'));
      for (const task of tasks) commands.append(el('code', 'inspect eval ' + task), el('br'));
      commands.append('Not executed by GlassBay. Needs the inspect_evals package and a model (--model). Some tasks can need more packages or Docker.');
      rows.push(['Inspect commands', commands]);
    }
    const dockerImages = entry.details.docker_images || [];
    if (dockerImages.length) {
      const list = el('details');
      list.append(el('summary', dockerImages.length + ' pinned image' + (dockerImages.length === 1 ? '' : 's')));
      for (const image of dockerImages) list.append(el('code', image), el('br'));
      list.append('Copied from the upstream compose files. Digests checked against Docker Hub. Not pulled or run by GlassBay.');
      rows.push(['Docker images', list]);
    }
    // GB 267: the source page and the quotes behind the run details, behind a disclosure.
    if (entry.details.run_source) {
      const quotes = el('details');
      quotes.append(el('summary', 'Source and quotes'), entry.details.run_source);
      rows.push(['Run details source', quotes, true]);
    }
    if (entry.details.inspect_repo) {
      const d = entry.details, commands = el('span');
      commands.append(el('code', 'git clone ' + d.inspect_repo), el('br'), el('code', 'git checkout ' + d.inspect_repo_commit), el('br'),
        el('code', 'inspect eval ' + d.inspect_repo_task), el('br'),
        'External repository, listed under register/ in inspect_evals. Not executed by GlassBay. Read its setup steps first.');
      rows.push(['Inspect commands', commands]);
    }
    // GB 207: card to evals and eval to cards, one row. data/evalcards.json (scripts/build.py) holds both directions. The eval row stays hidden when no card reports the eval.
    let linkRow = null;
    if (full && catalog === 'evals') {
      linkRow = el('span');
      rows.push(['Reported by model cards', linkRow, true]);
    }
    if (applies('subjects')) rows.push(['Subjects', subjects, true]);
    // GB 280: one row of external model sites.
    if (full && subjectsOf(entry).length) rows.push(['Model sites', modelSites(), true]);
    if (applies('swarm')) rows.push(['Swarm', swarmText, true]);
    rows.push(['Source', sourceText, true], ['Checked', entry.checked ? formatDate(entry.checked) : '', true]);
    rows.push(['Added', entry.added ? formatDate(entry.added) : ''], ['Card ID', entry.id]);
    for (const [name, value, optional] of rows) {
      if (optional && !value) continue;
      const group = el('div', null, name === 'Card ID' ? 'card-id' : '');
      const dd = el('dd', null, value ? '' : 'missing');
      if (value instanceof Node) dd.append(value);
      else dd.textContent = value || 'Unknown';
      group.append(el('dt', name), dd);
      fields.append(group);
    }
    if (linkRow) {
      const group = linkRow.closest('div');
      group.hidden = true;
      fetch('data/evalcards.json?v=' + BUILD).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(map => {
        const list = (map.evals || {})[entry.id] || [];
        list.forEach((l, i) => {
          const a = el('a', l.name);
          a.href = entryUrl('modelcards', l.id);
          linkRow.append(i ? '; ' : '', a, ' (', el('span', l.section), ')');
        });
        group.hidden = !list.length;
      }).catch(err => { linkRow.textContent = 'Failed to load (' + err.message + ').'; });
    }
    const sheet = el('div', null, 'card-sheet');
    sheet.append(details, fields);
    if (full && catalog === 'modelcards' && (entry.details.reports_evals || []).length) sheet.append(cardEvals(entry));
    article.append(head, row, body, sheet);
    if (full) article.append(relatedSection(entry));
    // GB 188 mock: entries with no sample data in community-mock.json show nothing.
    if (full) fetch('community-mock.json').then(r => r.ok ? r.json() : {}).then(m => m[catalog + '/' + entry.id] && import('./community.js').then(c => article.append(c.community(m[catalog + '/' + entry.id])))).catch(() => {});
    return article;
  }

  // GB 280: external model-level sites. Returns a span of links.
  function modelSites() {
    const span = el('span');
    MODEL_SITES.forEach(([name, url], i) => { const a = el('a', name); a.href = url; span.append(i ? ', ' : '', a); });
    return span;
  }

  function relatedSection(entry) {
    const box = el('details', null, 'related');
    box.append(el('summary', 'Related entries'));
    box.addEventListener('toggle', async function load() {
      if (!box.open) return;
      box.removeEventListener('toggle', load);
      const note = el('p', 'Loading…', 'map-why'), ul = el('ul');
      box.append(note, ul);
      try {
        const r = await fetch('data/map.json?v=' + BUILD);
        if (!r.ok) throw new Error('HTTP ' + r.status);
        const map = await r.json(), list = relatedOf(map, catalog, entry.id);
        note.textContent = list.length ? 'Same risk category in the gap analysis.' : 'No related entries.';
        for (const l of list) {
          const a = el('a', l.name), li = el('li');
          a.href = entryUrl(l.catalog, l.id);
          li.append(a, ' ', el('span', map.catalogues[l.catalog].title + ' · ' + (l.basis === 'field' ? '' : 'inferred · ') + l.why, 'map-why'));
          ul.append(li);
        }
      } catch (err) { note.textContent = 'Related entries failed to load (' + err.message + ').'; }
    });
    return box;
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
    // The page file is shared by every entry, so point the canonical and og tags at this entry.
    const link = document.querySelector('link[rel=canonical]');
    link.href = new URL(entryUrl(catalog, entry.id), link.href).href;
    document.querySelector('meta[property="og:url"]').content = link.href;
    // The same entry as JSON, for agents and tools that read the page head.
    const alt = document.createElement('link');
    alt.rel = 'alternate';
    alt.type = 'application/json';
    alt.href = new URL('data/' + catalog + '/' + entry.id + '.json', link.href).href;
    document.head.append(alt);
    document.querySelector('meta[property="og:title"]').content = document.title;
    $('status').remove();
    $('back').href = listBack(document.referrer, location.origin, PAGE[catalog]) || PAGE[catalog];
    $('back').textContent = '← ' + spec[catalog].title;
    const scores = results[catalog + '/' + entry.id] || [];
    $('entry').append(card(entry, true));
    // GB 314: results sit in a separate card after the entry information card.
    if (scores.length) $('entry').append(resultsSection(scores));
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
  let fuzzy;
  // fuzzy.js: textScore is 100 for an exact match, less for a typo match, 0 for none.
  let textTokens = [];
  const textScore = e => Fuzzy.score([e.name, e.id, e.base_model, ...(e.details.other_models || []), ...subjectsOf(e).flatMap(s => [s.name, s.canonical]), e.kind, ...e.tags, e.behavior].join(' ').toLowerCase(), textTokens);
  const matchesText = e => !textTokens.length || textScore(e) > 0;

  const folded = new Set();
  function renderControls() {
    const box = $('dynamic-filters');
    const focused = box.contains(document.activeElement) ? [document.activeElement.name, document.activeElement.value] : null;
    const side = box.closest('.sidebar') || box;
    const scrolled = side.scrollTop;
    box.replaceChildren();
    for (const name of shownFilters) {
      const filter = FILTERS[name];
      let options = filter.options();
      if (options.length < 3 && !(filter.allNames && filter.allNames().length > 1)) continue; // "All" plus one value: nothing to filter
      if (!options.some(([value]) => value === state[filter.key])) state[filter.key] = '';
      // GB 312: hide an option with a count of 0 (after the other filters). The chosen option stays, so it can be cleared.
      const pool = all.filter(e => matches(e, filter.key));
      const countOf = value => pool.filter(e => !value || filter.test(e, value)).length;
      options = visibleOptions(options, state[filter.key], countOf);
      if (options.length < 2 && !(filter.allNames && filter.allNames().length > 1)) continue;
      const section = el('section', null, 'facet');
      // Not a heading: a heading before the page h1 breaks the heading order.
      const title = el('div', null, 'facet-title');
      title.id = 'facet-' + filter.key;
      section.setAttribute('aria-labelledby', title.id);
      // GB 312: the arrow button folds the group. A folded group shows its chosen option beside the name.
      const fold = el('button', filter.title, 'facet-fold');
      fold.type = 'button';
      fold.setAttribute('aria-expanded', String(!folded.has(filter.key)));
      fold.onclick = () => { if (!folded.delete(filter.key)) folded.add(filter.key); render(); };
      title.append(fold, ' ');
      const chosen = options.find(([value]) => value && value === state[filter.key]);
      if (chosen && folded.has(filter.key)) title.append(el('span', chosen[1], 'facet-sel'), ' ');
      section.classList.toggle('folded', folded.has(filter.key));
      if (filter.note) {
        const tip = typeof filter.note === 'string' ? filter.note : filter.note[0];
        const note = el('span', '?', 'info');
        note.tabIndex = 0;
        note.setAttribute('role', 'img');
        note.setAttribute('aria-label', tip);
        note.dataset.tip = tip;
        title.append(note);
      }
      section.append(title);
      const makeChip = ([value, text, icon]) => {
        const chip = el('label', null, 'chip ' + filter.cls);
        const input = el('input');
        input.type = 'radio';
        input.name = filter.key;
        input.value = value;
        input.checked = value === state[filter.key];
        let ico;
        if (!(icon && TRUSTED_ICONS.has(icon)) && Object.hasOwn(ICONS, value)) icon = wrapIcon(ICONS[value]);
        if (icon && TRUSTED_ICONS.has(icon)) { ico = el('b', null, 'ico'); ico.innerHTML = icon; }
        else if (icon) ico = el('b', icon, 'ico');
        else ico = letter(text);
        const txt = el('span', text + ' ', 'txt');
        txt.append(el('i', countOf(value).toLocaleString('en-AU'), 'n'));
        chip.append(input, ico, txt);
        if (filter.key === 'kind' && value) chip.title = spec[catalog].kinds[value] || '';
        return chip;
      };
      const groups = filter.key === 'kind' ? spec[catalog].kind_groups : null;
      const grouped = groups && state.group === 'mit';
      if (groups) {
        const toggle = el('button', null, 'group-toggle');
        toggle.append(el('span', null, 'tick'), 'Group by MIT');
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
        if (filter.allNames) {
          const names = filter.allNames();
          const find = el('input', null, 'group-select');
          find.type = 'search';
          find.placeholder = 'Find one of ' + names.length.toLocaleString('en-AU') + ' models';
          find.setAttribute('aria-label', 'Find a ' + filter.title.toLowerCase());
          find.setAttribute('list', 'names-' + filter.key);
          const list = el('datalist');
          list.id = 'names-' + filter.key;
          for (const n of names) list.append(new Option(n));
          find.onchange = () => { const n = pickName(names, find.value); if (n) { state[filter.key] = n; render(); } };
          section.append(find, list);
        }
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
      section.addEventListener('change', e => { if (e.target.type === 'radio') { state[filter.key] = e.target.value; render(); } });
      box.append(section);
    }
    $('catalog-params').hidden = !useParams;
    $('catalog-rows').hidden = !useRows;
    $('catalog-rows').querySelector('.facet-title').textContent = nice(UNIT);
    side.scrollTop = scrolled;
    if (focused) box.querySelector(`input[name="${focused[0]}"][value="${CSS.escape(focused[1])}"]`)?.focus();
  }

  // Sort menu, with the fields of the Hugging Face model sort menu. Hub numbers and dates come from popularity.json.
  // Added and Name come from the entry, so every catalogue has them. An entry with no value sorts last. Ties go by name.
  // GB 223: the default is the first sort. Recently released uses the release date of the entry (source.published), not the date added.
  const SORTS = {
    released: ['Recently released', (p, e) => e.source && e.source.published || null],
    trending: ['Trending (7 days)', p => p.trending],
    trending30: ['Trending (30 days)', p => p.downloads30],
    likes: ['Most likes', p => p.likes],
    downloads: ['Most downloads', p => p.downloads],
    created: ['Recently created', p => p.created],
    updated: ['Recently updated', p => p.updated],
    name: ['Name', () => ''],
    added: ['Recently added', (p, e) => e.added]
  };
  const hub = e => popularity.entries[catalog + '/' + e.id] || {};
  // Offer only the sort fields that entries of this catalogue have. A Hugging Face sort needs a Hub number on at least 10% of the entries.
  const HUB_MIN = 0.1;
  for (const key of Object.keys(SORTS)) {
    const have = all.filter(e => SORTS[key][1](hub(e), e) != null).length;
    if ((!have && key !== 'name') || (!['released', 'name', 'added'].includes(key) && have < HUB_MIN * all.length)) delete SORTS[key];
  }
  const sortKey = () => SORTS[state.sort] ? state.sort : Object.keys(SORTS)[0];
  const sorted = list => {
    const [, field] = SORTS[sortKey()];
    const value = e => field(hub(e), e) ?? null;
    return [...list].sort((a, b) => {
      const x = value(a), y = value(b);
      if (x == null || y == null) return (x == null) - (y == null) || a.name.localeCompare(b.name, 'en', { numeric: true });
      return (state.sort === 'name' ? 0 : typeof x === 'string' ? y.localeCompare(x) : y - x) || a.name.localeCompare(b.name, 'en', { numeric: true });
    });
  };
  for (const [key, [label]] of Object.entries(SORTS)) $('sort').append(new Option(label, key));

  // Export menu and link to the results table. "All" is every result of this catalogue. "Shown" is the results of the entries on this page after the filters.
  let shownEntries = [];
  const names = {};
  for (const [name, list] of Object.entries(entries)) for (const e of list) names[name + '/' + e.id] = e.name;
  const allRecords = Object.entries(results).flatMap(([key, list]) => list.map(r => ({ ...r, entry: { key, name: names[key] || key } })));
  const shownRecords = () => { const keys = new Set(shownEntries.map(e => catalog + '/' + e.id)); return allRecords.filter(r => keys.has(r.entry.key)); };
  const shownEntryRows = () => shownEntries.map(e => ({ ...e, catalogue: catalog }));
  let exporter = null;
  if (!entryPage && window.Export) {
    const head = document.querySelector('.results-head');
    // Results exports show only where the catalogue has results.
    const hasResults = allRecords.length > 0;
    exporter = Export.mount(head, { entries: shownEntryRows, ...(hasResults ? { all: () => allRecords, shown: shownRecords } : {}), name: 'glassbay-' + catalog, allText: 'All results in this catalogue' });
  }

  const PAGE_SIZE = 100;
  const more = el('button', '', 'details-toggle show-more');
  more.type = 'button';
  more.hidden = true;
  $('catalog-results').after(more);

  // A family is the text before " · " in a name, shared by at least FAMILY_MIN entries of the catalogue (the 1,399 Pando adapters).
  // The page shows it as one row with a count. The cards load when the row opens.
  const FAMILY_MIN = 200;
  const familyName = e => e.name.includes(' · ') ? e.name.split(' · ')[0] : '';
  const familyCount = new Map();
  for (const e of all) if (familyName(e)) familyCount.set(familyName(e), (familyCount.get(familyName(e)) || 0) + 1);
  const familyOf = e => familyCount.get(familyName(e)) >= FAMILY_MIN ? familyName(e) : '';
  const openFamilies = new Set();
  function familyRow(family, members) {
    const row = el('details', null, 'family');
    row.append(el('summary', family + ': ' + members.length.toLocaleString('en-AU') + (members.length === 1 ? ' entry' : ' entries')));
    row.addEventListener('toggle', () => {
      if (!row.open) { openFamilies.delete(family); return; }
      openFamilies.add(family);
      if (row.querySelector('.family-list')) return;
      const list = el('div', null, 'family-list');
      for (const m of members) list.append(card(m));
      row.append(list);
      clampTags(list);
    });
    row.open = openFamilies.has(family);
    return row;
  }

  function render(controls = true) {
    if (state.q.trim() && !window.Fuzzy) { (fuzzy ||= new Promise(r => document.head.append(Object.assign(document.createElement('script'), { src: 'fuzzy.js', onload: r })))).then(() => render(controls)); return; }
    $('sort').value = sortKey();
    $('catalog-summary').textContent = spec[catalog].summary;
    $('q').value = state.q;
    textTokens = window.Fuzzy ? Fuzzy.query(state.q) : [];
    // Exact text matches first, then typo matches. Each tier keeps the chosen sort.
    const shown = sorted(all.filter(e => matches(e)));
    if (textTokens.length) { const exact = new Set(shown.filter(e => textScore(e) === 100)); shown.sort((a, b) => exact.has(b) - exact.has(a)); }
    if (controls) renderControls();
    $('catalog-count').textContent = shown.length.toLocaleString('en-AU');
    shownEntries = shown;
    if (exporter) exporter.update();
    const out = $('catalog-results');
    out.replaceChildren();
    if (!shown.length) out.append(el('p', all.length ? 'No results match these filters.' : 'No entries yet. docs/catalogs.md explains how to add one.', 'behavior'));
    // GB 223: draw the first PAGE_SIZE rows. The button draws the next PAGE_SIZE. A row is a tile or a family row.
    const seen = new Set(), rows = [];
    for (const entry of shown) {
      const family = familyOf(entry);
      if (!family) rows.push(entry);
      else if (!seen.has(family)) { seen.add(family); rows.push({ family, members: shown.filter(e => familyOf(e) === family) }); }
    }
    const draw = from => {
      const cards = rows.slice(from, from + PAGE_SIZE).map(r => out.appendChild(r.family ? familyRow(r.family, r.members) : card(r)));
      cards.forEach(clampTags);
      more.hidden = from + PAGE_SIZE >= rows.length;
      more.textContent = 'Show ' + Math.min(PAGE_SIZE, rows.length - from - PAGE_SIZE).toLocaleString('en-AU') + ' more';
      more.onclick = () => { draw(from + PAGE_SIZE); };
    };
    draw(0);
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
  // While a slider is held, keep the filter list and the chips above the slider at their height so a shorter list cannot move the slider.
  for (const id of ['params-slider', 'rows-slider']) {
    $(id).addEventListener('pointerdown', () => {
      const holders = [$('catalog-filters'), $('dynamic-filters')];
      // The chips above the slider hide when no result uses them. Their container keeps the distance to this slider, margin included.
      const gap = $(id).parentElement.getBoundingClientRect().top - holders[1].getBoundingClientRect().top;
      holders[0].style.minHeight = holders[0].offsetHeight + 'px';
      holders[1].style.minHeight = gap + 'px';
      const release = () => { for (const holder of holders) holder.style.minHeight = ''; removeEventListener('pointerup', release); removeEventListener('pointercancel', release); };
      addEventListener('pointerup', release);
      addEventListener('pointercancel', release);
    });
  }
  $('params-slider').addEventListener('input', () => render());
  $('rows-slider').addEventListener('input', () => render());
  $('catalog-filters').addEventListener('submit', e => e.preventDefault());
  $('catalog-filters').addEventListener('click', e => {
    if (!e.target.closest('[data-reset]')) return;
    for (const key of KEYS) state[key] = '';
    state.tier = 'checked';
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
