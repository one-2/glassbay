const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const source = fs.readFileSync('catalogs.js', 'utf8').split('// Evals, Guardrails')[0];
const context = {URL};
vm.runInNewContext(source, context);
const links = value => JSON.parse(JSON.stringify(context.entryLinks(value)));
const item = 'https://huggingface.co/org/model';
const data = 'https://huggingface.co/datasets/org/support';
assert.deepStrictEqual(links({'Hugging Face': item}), [['Hugging Face', item]]);
assert.deepStrictEqual(links({Dataset: data}), [['Dataset', data]]);
assert.deepStrictEqual(links({Weights: item, 'Hugging Face': item}), [['Hugging Face', item]]);
assert.deepStrictEqual(links({Code: 'https://example.org/code'}), [['Code', 'https://example.org/code']]);
const tagged = {tier: 'candidate', links: {Paper: 'https://arxiv.org/abs/2301.00001', Code: 'https://example.org/c'}, limitation: 'x. The Paper link comes from a Hugging Face arXiv tag, which lists every paper the README cites.'};
assert.strictEqual(context.paperFromTag(tagged), true);
assert.strictEqual(context.paperFromTag({...tagged, tier: undefined}), false);   // hand-checked entry
assert.strictEqual(context.paperFromTag({...tagged, links: {Code: 'https://example.org/c'}}), false);   // no Paper link
assert.strictEqual(context.paperFromTag({...tagged, limitation: 'Not checked by a person.'}), false);
assert.strictEqual(context.paperFromTag({...tagged, limitation: undefined}), false);   // empty field
assert.strictEqual(context.paperFromTag({}), false);
assert.strictEqual(context.paperFromTag(null), false);
assert.strictEqual(context.paperFromTag({tier: 'candidate', links: {Paper: ''}, limitation: tagged.limitation}), false);   // empty Paper link

// relatedOf (GB 175)
const related = (map, c, id, max) => JSON.parse(JSON.stringify(context.relatedOf(map, c, id, max))).map(l => l.catalog + '/' + l.id);
const L = (id, basis = 'field') => ({id, name: id, basis, why: 'w'});
const map = {groups: [{key: '7.1', name: 'G', links: {incidents: [L('i9', 'keyword')]}, risks: [
  {kind: 'deception', links: {evals: [L('e1'), L('e2')], guardrails: [L('g1'), L('g2', 'keyword')], incidents: [L('i1')]}},
  {kind: 'other', links: {evals: [L('e3')], mitigations: [L('m1')]}}]}]};
assert.deepStrictEqual(related(map, 'evals', 'e1'), ['guardrails/g1', 'incidents/i1', 'guardrails/g2']);   // field links first, same catalogue left out, group row not used (e1 is not in it)
assert.deepStrictEqual(related(map, 'evals', 'e1', 2), ['guardrails/g1', 'incidents/i1']);
assert.deepStrictEqual(related(map, 'evals', 'e1', 0), []);   // zero count
assert.deepStrictEqual(related(map, 'evals', 'zz'), []);   // entry not in the map
assert.deepStrictEqual(related({}, 'evals', 'e1'), []);   // empty map
assert.deepStrictEqual(related(null, 'evals', 'e1'), []);
assert.deepStrictEqual(related({groups: [{risks: [{links: null}]}]}, 'evals', 'e1'), []);   // malformed
assert.deepStrictEqual(related({groups: [{risks: [{links: {evals: [L('e1')], guardrails: 'x'}}]}]}, 'evals', 'e1').length, 0);   // links not a list
assert.deepStrictEqual(related({groups: [{risks: [{links: {evals: [L('e1')], guardrails: [L('</script>')]}}]}]}, 'evals', 'e1'), ['guardrails/</script>']);   // special tokens stay plain text
assert.deepStrictEqual(related({groups: [{links: {incidents: [L('i9', 'keyword')], taxonomies: [L('t1', 'scope')]}, risks: []}]}, 'incidents', 'i9'), ['taxonomies/t1']);   // group-level link

// saturationOf (GB 119)
const rec = (value, unit = '%', extra = {}) => ({role: 'eval', higher_is: 'better', value, unit, model: {name: 'm'}, verified: {date: '2026-12-18'}, ...extra});
const sat = list => { const r = context.saturationOf(list); return r && r.value; };
assert.strictEqual(sat([]), null);                                  // empty input
assert.strictEqual(sat(undefined), null);
assert.strictEqual(sat([rec(0)]), null);              // zero score
assert.strictEqual(sat([rec(89.9), rec(50)]), null);                // below threshold
assert.strictEqual(sat([rec(90), rec(50)]), 90);                    // at threshold
assert.strictEqual(sat([rec(0.95, 'fraction'), rec(80)]), 0.95);
assert.strictEqual(sat([rec(95, '%', {higher_is: 'worse'})]), null);   // wrong direction
assert.strictEqual(sat([rec(95, '%', {role: 'judge'})]), null);        // not ranked as eval
assert.strictEqual(sat([rec(95, 'kappa x100')]), null);                // unit unknown
assert.strictEqual(sat([rec('99', '%'), null, {}]), null);             // malformed records
assert.strictEqual(sat([rec(95, '%', {model: {name: '<b>"}\u0000'}})]), 95);   // special tokens in model text
assert.strictEqual(sat([rec(99, '%', {verified: undefined})]), null);   // GB 271: a parser number is not verified, so no saturation line
assert.strictEqual(sat([rec(99, '%', {verified: undefined}), rec(92)]), 92);   // the top verified score counts, not the top score

// GB 224: prefilled issue URL and entry back link
const issue = new URL(context.issueUrl('Problem with evals/x', 'Entry: x\n- [ ] Name\n</script> &?#%'));
assert.strictEqual(issue.pathname, '/one-2/glassbay/issues/new');
assert.strictEqual(issue.searchParams.get('title'), 'Problem with evals/x');
assert.strictEqual(issue.searchParams.get('body'), 'Entry: x\n- [ ] Name\n</script> &?#%');   // special tokens round-trip
assert.strictEqual(new URL(context.issueUrl('', '')).searchParams.get('body'), '');   // empty input
const back = (ref, page = 'evals.html') => context.listBack(ref, 'https://site.test', page);
assert.strictEqual(back('https://site.test/glassbay/evals.html?kind=x&q=a%20b'), 'evals.html?kind=x&q=a%20b');
assert.strictEqual(back('https://site.test/glassbay/evals.html'), 'evals.html');   // no filters
assert.strictEqual(back('https://site.test/glassbay/guardrails.html?kind=x'), '');   // other catalogue
assert.strictEqual(back('https://other.test/evals.html?kind=x'), '');   // other site
assert.strictEqual(back(''), '');   // no referrer
assert.strictEqual(back('not a url'), '');   // malformed
assert.strictEqual(back('https://site.test/evals?subject=a', 'evals.html'), 'evals?subject=a');   // extensionless host
assert.strictEqual(back('https://site.test/evals.html?subject=%3Cscript%3E'), 'evals.html?subject=%3Cscript%3E');   // special tokens stay encoded

// MODEL_SITES (GB 280): three https links, no duplicates, no empty name.
const sites = JSON.parse(JSON.stringify(vm.runInContext('MODEL_SITES', context)));
assert.strictEqual(sites.length, 3);
assert.strictEqual(new Set(sites.map(s => s[1])).size, 3);
assert.ok(sites.every(([name, url]) => name && new URL(url).protocol === 'https:'));

// pickName (GB 264)
assert.strictEqual(context.pickName(['GPT-2', 'Llama 3'], ' llama 3 '), 'Llama 3');   // case and spaces
assert.strictEqual(context.pickName(['GPT-2'], ''), '');   // empty
assert.strictEqual(context.pickName([], 'GPT-2'), '');   // no names
assert.strictEqual(context.pickName(['GPT-2'], 'GPT-'), '');   // unfinished text
assert.strictEqual(context.pickName(['GPT-2'], null), '');   // malformed
assert.strictEqual(context.pickName(['GPT-2', '<|endoftext|>'], '<|endoftext|>'), '<|endoftext|>');   // special token
assert.strictEqual(context.pickName(['GPT-2'], '__proto__'), '');

// cardProviders and providerFacetOptions (GB 317)
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.cardProviders(null))), []);   // empty/null input
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.cardProviders({}))), []);
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.cardProviders({source: 'bad', subjects: 'bad'}))), []);   // malformed input
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.cardProviders({source: {organisation: 'Google'}}))), ['Google DeepMind']);
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.cardProviders({source: {organisation: '  xAI  '}}))), ['xAI']);
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.cardProviders({source: {organisation: '__proto__'}}))), ['__proto__']);
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.cardProviders({source: {organisation: '<|im_end|> {{x}}'}}))), ['<|im_end|> {{x}}']);   // special tokens
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.cardProviders({source: {organisation: 'unknown'}, subjects: [{provider: 'OpenAI'}, null, {provider: 'OpenAI'}]}))), ['OpenAI']);
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.providerFacetOptions([]))), []);   // zero count
assert.deepStrictEqual(JSON.parse(JSON.stringify(context.providerFacetOptions([
  {source: {organisation: 'Google'}}, {source: {organisation: 'Google DeepMind'}},
  {source: {organisation: 'Anthropic'}}, {source: {}}
], 'DeepSeek'))), [['Google DeepMind', 'Google DeepMind'], ['Anthropic', 'Anthropic'], ['DeepSeek', 'DeepSeek'], ['unknown', 'Unknown']]);
console.log('ok');

// visibleOptions (GB 312)
const opts = [['', 'All'], ['a', 'A'], ['b', 'B'], ['<b>', 'Tok']];
const shown = (o, chosen, counts) => JSON.parse(JSON.stringify(context.visibleOptions(o, chosen, v => counts[v] || 0))).map(x => x[0]);
assert.deepStrictEqual(shown(opts, '', {a: 2, b: 0, '<b>': 1}), ['', 'a', '<b>']);   // zero count hides, special token stays
assert.deepStrictEqual(shown(opts, 'b', {a: 2}), ['', 'a', 'b']);   // chosen option stays at count 0
assert.deepStrictEqual(shown(opts, '', {}), ['']);   // all counts 0: only All
assert.deepStrictEqual(shown([], '', {}), []);   // empty input
assert.deepStrictEqual(shown(null, '', {}), []);   // malformed input
