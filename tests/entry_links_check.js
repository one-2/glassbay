const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const source = fs.readFileSync('catalogs.js', 'utf8').split('// Evals, Guardrails')[0];
const context = {};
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
