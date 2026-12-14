// Run once per settled viewport. Every index is local to this frame, starting at 1.
() => {
  const nodes = [], paths = new Map(), indexes = new Map();
  let roots = 0;
  function visit(root, prefix) {
    let n = 0;
    for (const e of root.children) {
      const path = prefix + CSS.escape(e.localName) + ":nth-child(" + (++n) + ")";
      paths.set(e, path);
      indexes.set(e, nodes.push(e));
      visit(e, path + " > ");
      if (e.shadowRoot) {
        ++roots;
        visit(e.shadowRoot, path + " >>> ");
      }
    }
  }
  visit(document, "");
  const parent = e => e.assignedSlot || e.parentElement || e.getRootNode().host;
  const round = values => values.map(v => Math.round(v * 100) / 100);
  const box = r => round([r.left, r.top, r.width, r.height]);
  const inside = (a, e) => {
    for (; e; e = parent(e)) if (a === e) return true;
    return false;
  };
  function receiver(x, y) {
    let top = document.elementFromPoint(x, y);
    while (top?.shadowRoot) {
      const next = top.shadowRoot.elementFromPoint(x, y);
      if (!next || next === top || !inside(top, next)) break;
      top = next;
    }
    return top;
  }
  function geometry(e, r, cs) {
    if (cs.visibility !== "visible") return {reason: "hidden"};
    if (!r.width || !r.height) return {reason: "no-box"};
    if (!e.checkVisibility({opacityProperty: true, contentVisibilityAuto: true}))
      return {reason: "transparent-or-skipped"};
    let x = Math.max(0, r.left), y = Math.max(0, r.top);
    let right = Math.min(innerWidth, r.right), bottom = Math.min(innerHeight, r.bottom);
    const outside = right <= x || bottom <= y, clips = [];
    for (let a = parent(e); a; a = parent(a)) {
      if (a === document.scrollingElement) break;
      const s = getComputedStyle(a);
      if (["contents", "inline"].includes(s.display)) continue;
      const b = a.getBoundingClientRect(), l = b.left + a.clientLeft, t = b.top + a.clientTop;
      if (s.overflowX !== "visible" && (r.left < l || r.right > l + a.clientWidth)) {
        x = Math.max(x, l);
        right = Math.min(right, l + a.clientWidth);
        clips.push([indexes.get(a), "x", s.overflowX]);
      }
      if (s.overflowY !== "visible" && (r.top < t || r.bottom > t + a.clientHeight)) {
        y = Math.max(y, t);
        bottom = Math.min(bottom, t + a.clientHeight);
        clips.push([indexes.get(a), "y", s.overflowY]);
      }
    }
    if (right <= x || bottom <= y) return {reason: outside ? "outside" : "clipped", clips};
    const samples = [];
    for (const u of [.5, .12, .88]) for (const v of [.5, .12, .88]) {
      const target = receiver(x + u * (right - x), y + v * (bottom - y));
      samples.push([indexes.get(target) || null, inside(e, target)]);
    }
    const partial = x > r.left || y > r.top || right < r.right || bottom < r.bottom;
    return {reason: partial ? "partial" : "viewport", clips, clip: round([x, y, right-x, bottom-y]),
            receivers: samples.map(s => s[0]), hits: samples.filter(s => s[1]).length};
  }
  function textContent(e) {
    if (e.matches("style,script,noscript,template")) return {};
    const parts = [], rects = [];
    for (const node of e.childNodes) {
      if (node.nodeType !== 3 || !node.textContent.trim()) continue;
      parts.push(node.textContent.trim());
      const range = document.createRange();
      range.selectNodeContents(node);
      rects.push(...range.getClientRects());
    }
    if (!parts.length) return {};
    const text = parts.join(" ").replace(/\s+/g, " ");
    const result = {text: text.slice(0, 160), length: [...text].length};
    if (!rects.length) return result;
    let ref = e;
    while (ref && !ref.getClientRects().length) ref = parent(ref);
    // For a slotted text node the inner face is generally a better reference than the host.
    const slot = [...e.childNodes].find(n => n.assignedSlot && n.nodeType === 3)?.assignedSlot;
    if (slot) {
      let face = slot.parentElement;
      while (face && !face.getClientRects().length) face = parent(face);
      if (face) ref = face;
    }
    if (!ref) return result;
    const b = ref.getBoundingClientRect();
    const l = Math.min(...rects.map(r => r.left)), t = Math.min(...rects.map(r => r.top));
    const r = Math.max(...rects.map(r => r.right)), d = Math.max(...rects.map(r => r.bottom));
    return {...result, fragments: rects.map(box), reference: indexes.get(ref),
            insets: round([l-b.left, t-b.top, b.right-r, b.bottom-d]),
            offset: round([(l+r-b.left-b.right)/2, (t+d-b.top-b.bottom)/2])};
  }
  const rows = nodes.map(e => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    const action = e.matches("a[href],button,input,select,textarea,summary,[tabindex],[role=button]," +
      "[role=tab],[role=switch],[role=menuitem],[data-act],[data-clk],[data-go],[data-action]," +
      "[onclick],sl-button,sl-icon-button,sl-switch,sl-checkbox,sl-tab") || !!e.onclick ||
      (s.cursor === "pointer" && parent(e) && getComputedStyle(parent(e)).cursor !== "pointer");
    const attrs = {};
    for (const name of ["id","class","role","part","aria-label","title","placeholder","data-act","data-clk","data-ctl-state"])
      if (e.hasAttribute(name)) attrs[name] = e.getAttribute(name);
    const pseudo = ["::before","::after"].filter(p => !["none","normal"].includes(getComputedStyle(e,p).content));
    return {index: indexes.get(e), locator: paths.get(e), tag: e.localName, attrs,
      parent: indexes.get(parent(e)) || null, shadow: !!e.getRootNode().host,
      action: !!action, disabled: !!(e.disabled || e.matches(":disabled,[disabled],[aria-disabled=true],[inert]")),
      box: box(r), ...geometry(e, r, s), ...textContent(e), pseudo,
      display: s.display, position: s.position, align: [s.textAlign, s.justifyContent, s.alignItems],
      overflow: [s.overflowX,s.overflowY,s.textOverflow,s.whiteSpace],
      client: [e.clientWidth,e.clientHeight], scroll: [e.scrollWidth,e.scrollHeight],
      cursor: s.cursor, pointer: s.pointerEvents, radius: s.borderRadius, background: s.backgroundColor};
  });
  return {rows, roots, viewport: [innerWidth,innerHeight], dpr: devicePixelRatio};
}
