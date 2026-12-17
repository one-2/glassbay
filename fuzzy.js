// Typo-tolerant text match for every search box (home, catalogue, results column filters). No library, no server.
// Fuzzy.query(text) splits a query into tokens. Fuzzy.score(haystack, query) returns 0 for no match.
// A match needs every token. Score 100: every token is a substring of the haystack. Lower score (1 to 99): at least one token matches a word within edit distance.
// Edit distance counts insert, delete, replace and swap of two neighbours. Allowed distance: 0 for 1 to 3 characters, 1 for 4 to 6, 2 for 7 or more.
// A token also matches the start of a word, so a half-typed word with a typo still matches.
(() => {
  const SPLIT = /[^a-z0-9.+]+/;
  const words = new Map();
  // A 32-bit set of the characters of a word. A token with more than max characters missing from a word cannot be within max edits of it, so most words skip the edit distance.
  const mask = text => { let m = 0; for (let i = 0; i < text.length; i++) m |= 1 << (text.charCodeAt(i) & 31); return m; };
  const bits = n => { n -= (n >>> 1) & 0x55555555; n = (n & 0x33333333) + ((n >>> 2) & 0x33333333); return (((n + (n >>> 4)) & 0x0f0f0f0f) * 0x01010101) >>> 24; };
  const wordsOf = hay => {
    let list = words.get(hay);
    if (!list) {
      if (words.size > 20000) words.clear();
      list = [...new Set(hay.split(SPLIT).filter(Boolean))].map(w => ({ w, m: mask(w) }));
      words.set(hay, list);
    }
    return list;
  };
  const limit = n => n >= 7 ? 2 : n >= 4 ? 1 : 0;
  // Edit distance of a and b, or max + 1 when it is more than max.
  function distance(a, b, max) {
    const n = a.length, m = b.length;
    if (Math.abs(n - m) > max) return max + 1;
    let prev2 = null, prev = Array.from({ length: m + 1 }, (_, j) => j);
    for (let i = 1; i <= n; i++) {
      const row = [i];
      let best = i;
      for (let j = 1; j <= m; j++) {
        let d = Math.min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d = Math.min(d, prev2[j - 2] + 1);
        row.push(d);
        if (d < best) best = d;
      }
      if (best > max) return max + 1;
      prev2 = prev; prev = row;
    }
    return prev[m];
  }
  // Smallest distance from a token to any word of the haystack, or the word start. max + 1 when none is close.
  // Many entries share words (tags, kinds), so the distance of each word to the token is cached.
  let seen = new Map();
  const near = (token, w, max) => {
    let known = seen.get(token);
    if (!known) {
      if (seen.size > 16) seen = new Map();
      seen.set(token, known = new Map());
    }
    let d = known.get(w);
    if (d === undefined) {
      d = max + 1;
      if (w.length - token.length <= max) d = distance(token, w, max);
      if (d && w.length > token.length) d = Math.min(d, distance(token, w.slice(0, token.length), d - 1));
      known.set(w, d);
    }
    return d;
  };
  function nearest(list, token, max) {
    let best = max + 1;
    const tm = mask(token);
    for (const { w, m } of list) {
      if (w.length < token.length - max || bits(tm & ~m) > max) continue;
      best = Math.min(best, near(token, w, max));
      if (best === 0) break;
    }
    return best;
  }
  const query = text => String(text).toLowerCase().split(/\s+/).filter(Boolean);
  function score(hay, tokens) {
    if (!tokens.length) return 100;
    let missed = [];
    for (const t of tokens) if (!hay.includes(t)) missed.push(t);
    if (!missed.length) return 100;
    const list = wordsOf(hay);
    let total = 0;
    for (const t of missed) {
      const max = limit(t.length);
      if (!max) return 0;
      const d = nearest(list, t, max);
      if (d > max) return 0;
      total += d;
    }
    return 90 - 10 * total;
  }
  window.Fuzzy = { loaded: true, query, score, distance };
})();
