// GB 188: mock of community contributions on an entry page. Sample data only: community-mock.json. No storage, no login.
// Agents: see llms.txt, "Testimony search". Agents read public sources only. They post nothing and contact nobody.
export function community(data) {
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
  const box = el('section', null, 'community');
  box.setAttribute('aria-label', 'Community contributions (mock)');
  box.append(el('p', 'Mock / sample data. This is a design demo. The text below is invented. Nobody wrote it.', 'community-label'));
  for (const [title, list] of [['Comments', data.comments], ['Testimony', data.testimony]]) {
    if (!(list || []).length) continue;
    box.append(el('h2', title + ' (' + list.length + ')'));
    for (const item of list) {
      const q = el('blockquote', item.text), cite = el('footer', item.who + ' · ');
      if (item.source) { const a = el('a', 'source'); a.href = item.source; a.rel = 'noopener nofollow'; cite.append(a); } else cite.append('no source');
      q.append(cite);
      box.append(q);
    }
  }
  return box;
}
