// Range slider with two thumbs on a stepped scale, like the Hugging Face model filter.
// Both thumbs at the ends mean no filter. While a limit is set, items without a value are hidden.
// Default scale: parameter counts. Pass { stops, names, name, noun, label } for any other number.
window.ParamsSlider = (() => {
  const PARAMS = {
    stops: [0, 1e8, 5e8, 1e9, 3e9, 7e9, 13e9, 34e9, 70e9, 200e9, 1e12],
    names: ['<100M', '100M', '500M', '1B', '3B', '7B', '13B', '34B', '70B', '200B', '>1T'],
    name: 'p', noun: 'parameters', label: 'parameters', any: 'size'
  };

  function mount(root, options) {
    const { stops: STOPS, names: NAMES, name: prefix, noun, label: what, any } = { ...PARAMS, ...(options || {}) };
    const LAST = STOPS.length - 1;
    const make = (name, value, label) => {
      const input = document.createElement('input');
      Object.assign(input, { type: 'range', name, min: 0, max: LAST, step: 1 });
      input.setAttribute('value', value);
      input.value = value;
      input.setAttribute('aria-label', label);
      return input;
    };
    const low = make(prefix + 'min', 0, 'Minimum ' + what);
    const high = make(prefix + 'max', LAST, 'Maximum ' + what);
    const track = document.createElement('div');
    track.className = 'dual';
    const span = document.createElement('div');
    span.className = 'span';
    span.hidden = true;
    track.append(span, low, high);
    const readout = document.createElement('p');
    readout.className = 'hint';
    readout.setAttribute('role', 'status');
    const ends = document.createElement('p');
    ends.className = 'hint ends';
    for (const text of [NAMES[0], NAMES[LAST]]) {
      const end = document.createElement('span');
      end.textContent = text;
      ends.append(end);
    }
    root.replaceChildren(track, ends, readout);

    const bounds = () => [Math.min(+low.value, +high.value), Math.max(+low.value, +high.value)];
    const active = () => { const [a, b] = bounds(); return a > 0 || b < LAST; };
    const refresh = () => {
      const [a, b] = bounds();
      const range = a === 0 ? 'Up to ' + NAMES[b] : b === LAST ? NAMES[a] + ' and up' : NAMES[a] + ' to ' + NAMES[b];
      span.hidden = !active();
      span.style.setProperty('--a', a / LAST);
      span.style.setProperty('--b', b / LAST);
      readout.textContent = active() ? range + ' ' + noun + '. Items without a value are hidden.' : 'Any ' + any;
    };
    for (const input of [low, high]) input.addEventListener('input', refresh);
    // Drag the selected span by its middle to move both limits. The width in stops stays the same.
    span.addEventListener('pointerdown', down => {
      const [a, b] = bounds();
      const room = track.clientWidth - 14;
      if (room <= 0 || down.button) return;
      down.preventDefault();
      try { span.setPointerCapture(down.pointerId); } catch (e) {}
      const move = event => {
        const shift = Math.max(-a, Math.min(LAST - b, Math.round((event.clientX - down.clientX) / room * LAST)));
        if (+low.value === a + shift && +high.value === b + shift) return;
        low.value = a + shift;
        high.value = b + shift;
        low.dispatchEvent(new Event('input', { bubbles: true }));
      };
      const up = () => { span.removeEventListener('pointermove', move); span.removeEventListener('pointerup', up); span.removeEventListener('pointercancel', up); };
      span.addEventListener('pointermove', move);
      span.addEventListener('pointerup', up);
      span.addEventListener('pointercancel', up);
    });
    refresh();
    return {
      active,
      // Stop 0 is the '<100M' bucket, so an upper bound at stop 0 means up to the first named stop.
      matches: value => {
        if (!active()) return true;
        const [a, b] = bounds();
        return value > 0 && (a === 0 || value >= STOPS[a]) && (b === LAST || value <= STOPS[b || 1]);
      },
      get: () => (active() ? bounds().join('-') : ''),
      set: text => {
        const m = /^(\d+)-(\d+)$/.exec(text || '');
        low.value = m ? Math.min(+m[1], LAST) : 0;
        high.value = m ? Math.min(+m[2], LAST) : LAST;
        refresh();
      },
      refresh
    };
  }
  return { mount };
})();
