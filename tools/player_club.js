"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const host = window.chrome?.webview,
    main = $("main"),
    modal = $("modal"),
    dialog = $("dialog");
  const money = (n) => Number(n || 0).toLocaleString("en-US"),
    when = (t) => new Date(t * 1000).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
  const themes = ["sakura", "ocean", "sunset", "mint", "night", "lemon"],
    colors = {
      cream: "#fff1ad",
      lilac: "#e9ceff",
      pink: "#ffcfe7",
      blue: "#c7edff",
      mint: "#bdf5e0",
      peach: "#ffd7bd",
    };
  const sections = {
    wall: "Pinboard",
    gallery: "Photos",
    characters: "Characters",
    cards: "Cards",
    inventory: "Items",
    equipment: "Wardrobe",
    progress: "Progress",
    friends: "Friends",
    groups: "Groups",
  };
  // Lucide icons from the approved artwork. License bundled in player_club.css.
  const glyphs = {
    "profile": "<circle cx=\"12\" cy=\"8\" r=\"5\"/><path d=\"M20 21a8 8 0 0 0-16 0\"/>",
    "gallery": "<path d=\"m22 11-1.296-1.296a2.4 2.4 0 0 0-3.408 0L11 16\"/><path d=\"M4 8a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2\"/><circle cx=\"13\" cy=\"7\" r=\"1\" fill=\"currentColor\"/><rect x=\"8\" y=\"2\" width=\"14\" height=\"14\" rx=\"2\"/>",
    "inventory": "<path d=\"M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z\"/><path d=\"M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12\"/><path d=\"M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17\"/>",
    "activity": "<path d=\"M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8\"/><path d=\"M3 3v5h5\"/><path d=\"M12 7v5l4 2\"/>",
    "feed": "<rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\"/><path d=\"M3 9h18\"/><path d=\"M9 21V9\"/>",
    "friends": "<path d=\"M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2\"/><path d=\"M16 3.128a4 4 0 0 1 0 7.744\"/><path d=\"M22 21v-2a4 4 0 0 0-3-3.87\"/><circle cx=\"9\" cy=\"7\" r=\"4\"/>",
    "chat": "<path d=\"M16 10a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 14.286V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z\"/><path d=\"M20 9a2 2 0 0 1 2 2v10.286a.71.71 0 0 1-1.212.502l-2.202-2.202A2 2 0 0 0 17.172 19H10a2 2 0 0 1-2-2v-1\"/>",
    "people": "<path d=\"m21 21-4.34-4.34\"/><circle cx=\"11\" cy=\"11\" r=\"8\"/>",
    "groups": "<path d=\"M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8\"/><path d=\"M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z\"/>",
    "ranking": "<path d=\"M10 14.66v1.626a2 2 0 0 1-.976 1.696A5 5 0 0 0 7 21.978\"/><path d=\"M14 14.66v1.626a2 2 0 0 0 .976 1.696A5 5 0 0 1 17 21.978\"/><path d=\"M18 9h1.5a1 1 0 0 0 0-5H18\"/><path d=\"M4 22h16\"/><path d=\"M6 9a6 6 0 0 0 12 0V3a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1z\"/><path d=\"M6 9H4.5a1 1 0 0 1 0-5H6\"/>",
    "shop": "<path d=\"M15 21v-5a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v5\"/><path d=\"M17.774 10.31a1.12 1.12 0 0 0-1.549 0 2.5 2.5 0 0 1-3.451 0 1.12 1.12 0 0 0-1.548 0 2.5 2.5 0 0 1-3.452 0 1.12 1.12 0 0 0-1.549 0 2.5 2.5 0 0 1-3.77-3.248l2.889-4.184A2 2 0 0 1 7 2h10a2 2 0 0 1 1.653.873l2.895 4.192a2.5 2.5 0 0 1-3.774 3.244\"/><path d=\"M4 10.95V19a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8.05\"/>",
    "market": "<path d=\"m15 11-1 9\"/><path d=\"m19 11-4-7\"/><path d=\"M2 11h20\"/><path d=\"m3.5 11 1.6 7.4a2 2 0 0 0 2 1.6h9.8a2 2 0 0 0 2-1.6l1.7-7.4\"/><path d=\"M4.5 15.5h15\"/><path d=\"m5 11 4-7\"/><path d=\"m9 11 1 9\"/>",
    "trade": "<path d=\"m2 9 3-3 3 3\"/><path d=\"M13 18H7a2 2 0 0 1-2-2V6\"/><path d=\"m22 15-3 3-3-3\"/><path d=\"M11 6h6a2 2 0 0 1 2 2v10\"/>",
    "gacha": "<rect width=\"12\" height=\"12\" x=\"2\" y=\"10\" rx=\"2\" ry=\"2\"/><path d=\"m17.92 14 3.5-3.5a2.24 2.24 0 0 0 0-3l-5-4.92a2.24 2.24 0 0 0-3 0L10 6\"/><path d=\"M6 18h.01\"/><path d=\"M10 14h.01\"/><path d=\"M15 6h.01\"/><path d=\"M18 9h.01\"/>",
    "privacy": "<circle cx=\"12\" cy=\"16\" r=\"1\"/><rect x=\"3\" y=\"10\" width=\"18\" height=\"12\" rx=\"2\"/><path d=\"M7 10V7a5 5 0 0 1 10 0v3\"/>",
    "settings": "<path d=\"M12 22a1 1 0 0 1 0-20 10 9 0 0 1 10 9 5 5 0 0 1-5 5h-2.25a1.75 1.75 0 0 0-1.4 2.8l.3.4a1.75 1.75 0 0 1-1.4 2.8z\"/><circle cx=\"13.5\" cy=\"6.5\" r=\".5\" fill=\"currentColor\"/><circle cx=\"17.5\" cy=\"10.5\" r=\".5\" fill=\"currentColor\"/><circle cx=\"6.5\" cy=\"12.5\" r=\".5\" fill=\"currentColor\"/><circle cx=\"8.5\" cy=\"7.5\" r=\".5\" fill=\"currentColor\"/>",
    "link": "<path d=\"M9 17H7A5 5 0 0 1 7 7h2\"/><path d=\"M15 7h2a5 5 0 1 1 0 10h-2\"/><line x1=\"8\" x2=\"16\" y1=\"12\" y2=\"12\"/>",
    "coins": "<path d=\"M13.744 17.736a6 6 0 1 1-7.48-7.48\"/><path d=\"M15 6h1v4\"/><path d=\"m6.134 14.768.866-.5 2 3.464\"/><circle cx=\"16\" cy=\"8\" r=\"6\"/>",
    "gems": "<path d=\"M10.5 3 8 9l4 13 4-13-2.5-6\"/><path d=\"M17 3a2 2 0 0 1 1.6.8l3 4a2 2 0 0 1 .013 2.382l-7.99 10.986a2 2 0 0 1-3.247 0l-7.99-10.986A2 2 0 0 1 2.4 7.8l2.998-3.997A2 2 0 0 1 7 3z\"/><path d=\"M2 9h20\"/>",
    "points": "<path d=\"M2 9.5a5.5 5.5 0 0 1 9.591-3.676.56.56 0 0 0 .818 0A5.49 5.49 0 0 1 22 9.5c0 2.29-1.5 4-3 5.5l-5.492 5.313a2 2 0 0 1-3 .019L5 15c-1.5-1.5-3-3.2-3-5.5\"/>",
    "plus": "<path d=\"M5 12h14\"/><path d=\"M12 5v14\"/>",
    "search": "<path d=\"m21 21-4.34-4.34\"/><circle cx=\"11\" cy=\"11\" r=\"8\"/>",
    "arrow": "<path d=\"M5 12h14\"/><path d=\"m12 5 7 7-7 7\"/>",
    "edit": "<path d=\"M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7\"/><path d=\"M18.375 2.625a1 1 0 0 1 3 3l-9.013 9.014a2 2 0 0 1-.853.505l-2.873.84a.5.5 0 0 1-.62-.62l.84-2.873a2 2 0 0 1 .506-.852z\"/>",
    "send": "<path d=\"M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z\"/><path d=\"m21.854 2.147-10.94 10.939\"/>",
    "shirt": "<path d=\"M20.38 3.46 16 2a4 4 0 0 1-8 0L3.62 3.46a2 2 0 0 0-1.34 2.23l.58 3.47a1 1 0 0 0 .99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 0 0 2-2V10h2.15a1 1 0 0 0 .99-.84l.58-3.47a2 2 0 0 0-1.34-2.23z\"/>",
    "camera": "<path d=\"M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z\"/><circle cx=\"12\" cy=\"13\" r=\"3\"/>",
    "image": "<rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\" ry=\"2\"/><circle cx=\"9\" cy=\"9\" r=\"2\"/><path d=\"m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21\"/>",
    "gift": "<path d=\"M12 7v14\"/><path d=\"M20 11v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8\"/><path d=\"M7.5 7a1 1 0 0 1 0-5A4.8 8 0 0 1 12 7a4.8 8 0 0 1 4.5-5 1 1 0 0 1 0 5\"/><rect x=\"3\" y=\"7\" width=\"18\" height=\"4\" rx=\"1\"/>",
    "grid": "<rect width=\"7\" height=\"7\" x=\"3\" y=\"3\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"14\" y=\"3\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"14\" y=\"14\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"3\" y=\"14\" rx=\"1\"/>",
    "list": "<path d=\"M3 5h.01\"/><path d=\"M3 12h.01\"/><path d=\"M3 19h.01\"/><path d=\"M8 5h13\"/><path d=\"M8 12h13\"/><path d=\"M8 19h13\"/>",
    "clock": "<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M12 6v6h4\"/>",
    "trash": "<path d=\"M10 11v6\"/><path d=\"M14 11v6\"/><path d=\"M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6\"/><path d=\"M3 6h18\"/><path d=\"M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2\"/>",
    "close": "<path d=\"M18 6 6 18\"/><path d=\"m6 6 12 12\"/>"
};
  const paths = {
    contests: "M4 5h16v16H4zm4-3v5m8-5v5M4 10h16m-8 2 1.1 2.2 2.4.4-1.8 1.7.5 2.4-2.2-1.1-2.2 1.1.5-2.4-1.8-1.7 2.4-.4z",
    calendar: "M4 5h16v16H4zm4-3v5m8-5v5M4 10h16M8 14h2m4 0h2m-8 3h2",
    undo: "M9 5 3 11l6 6M3 11h11a6 6 0 0 1 6 6v2",
    redo: "m15 5 6 6-6 6m6-6H10a6 6 0 0 0-6 6v2",
    info: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 11v5m0-9v.4",
    layers: "m12 3 10 5-10 5L2 8l10-5ZM2 12l10 5 10-5M2 16l10 5 10-5",
    pin: "m14 3 7 7-3 1-4 4-1 5-9-9 5-1 4-4z M8 16l-6 6",
    options: "M5 12h.2M12 12h.2M19 12h.2",
    back: "M20 12H4m7-7-7 7 7 7",
    expand: "M9 4H4v5m11-5h5v5M9 20H4v-5m11 5h5v-5",
    receipt: "M5 3l2 1.5L9.5 3 12 4.5 14.5 3 17 4.5 19 3v18l-2-1.5-2.5 1.5-2.5-1.5L9.5 21 7 19.5 5 21zM9 9h6m-6 4h6",
    world: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2c-5.3 5.2-5.3 14.8 0 20 5.3-5.2 5.3-14.8 0-20Z",
    check: "m5 12 4 4L19 6",
    note: "M4 3h16v12l-6 6H4ZM14 21v-6h6M8 8h8m-8 4h5",
    spark: "m10 3 2.5 6.5L19 12l-6.5 2.5L10 21l-2.5-6.5L1 12l6.5-2.5ZM19 2v5m-2.5-2.5h5M20 17v4m-2-2h4",
    star: "m12 2 3 6.7 7 .9-5.2 5 1.3 7-6.1-3.5-6.1 3.5 1.3-7L2 9.6l7-.9Z",
    refresh: "M20 5v5h-5M4 19v-5h5M4.6 9a8 8 0 0 1 15-1l.4 2M4 14l.4 2a8 8 0 0 0 15-1",
  };
  const E = (tag, cls = "", ...kids) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    n.append(...kids.filter((k) => k !== null && k !== undefined && k !== false));
    return n;
  };
  const D = (cls, ...kids) => E("div", cls, ...kids),
    h = (s, n = 2) => E("h" + n, "", s),
    hint = (s) => E("small", "", s);
  const row = (...kids) => D("row", ...kids),
    stack = (...kids) => D("stack", ...kids),
    tag = (s, cls = "") => E("span", "pill " + cls, s);
  const title = (s, ...tail) => D("mainhead", h(s, 1), row(...tail));
  function icon(name) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    el.setAttribute("class", "icon");
    el.setAttribute("viewBox", "0 0 24 24");
    el.setAttribute("aria-hidden", "true");
    // Only the static, bundled SVG paths are markup. User data is always text.
    if (Object.hasOwn(glyphs, name)) {
      el.innerHTML = glyphs[name];
      return el;
    }
    const p = document.createElementNS(el.namespaceURI, "path");
    p.setAttribute("d", paths[name]);
    el.append(p);
    return el;
  }
  function B(text, fn, cls = "btn", glyph) {
    const b = E("button", cls, glyph ? icon(glyph) : null, text);
    b.type = "button";
    b.onclick = async (ev) => {
      if (b.dataset.busy) return;
      b.dataset.busy = "1";
      try {
        await fn(ev, b);
      } catch (e) {
        fail(e);
      } finally {
        delete b.dataset.busy;
      }
    };
    return b;
  }
  function iconButton(label, glyph, action, cls = "icon-button") {
    const button = B("", action, cls, glyph);
    button.title = label;
    button.setAttribute("aria-label", label);
    return button;
  }
  // The same attached menu works in an embedded WebView and in a browser.
  let dismissActions = null;
  function actionMenu(label, makeActions) {
    const button = iconButton(label, "options", async () => {
      const wasOpen = button.getAttribute("aria-expanded") === "true";
      dismissActions?.();
      if (wasOpen) return;
      const menu = D("action-list");
      button.setAttribute("aria-expanded", true);
      const close = () => {
        menu.remove();
        button.setAttribute("aria-expanded", false);
        document.removeEventListener("pointerdown", outside, true);
        document.removeEventListener("focusin", outside);
        document.removeEventListener("keydown", keys, true);
        window.removeEventListener("resize", close);
        window.removeEventListener("scroll", close);
        if (dismissActions === close) dismissActions = null;
      };
      const outside = e => { if (!menu.contains(e.target) && !button.contains(e.target)) close(); };
      const keys = e => {
        if (e.key === "Escape") {
          e.preventDefault(); e.stopPropagation(); close(); button.focus();
        }
        if (["ArrowDown","ArrowUp"].includes(e.key)) {
          e.preventDefault();
          const buttons = [...menu.children];
          buttons[(buttons.indexOf(document.activeElement)+(e.key==="ArrowDown"?1:-1)+buttons.length)%buttons.length]?.focus();
        }
      };
      dismissActions = close;
      document.addEventListener("pointerdown", outside, true);
      document.addEventListener("focusin", outside);
      document.addEventListener("keydown", keys, true);
      window.addEventListener("resize", close);
      window.addEventListener("scroll", close);
      try {
        const actions = await makeActions();
        if (!button.isConnected || dismissActions !== close) return close();
        for (const [name, glyph, act, style] of actions.filter(Boolean)) {
          menu.append(B(name, () => { close(); return act(); }, style || "", glyph));
        }
        document.body.append(menu);
        const box = button.getBoundingClientRect();
        menu.style.left = Math.max(10, Math.min(innerWidth-menu.offsetWidth-12, box.right-menu.offsetWidth))+"px";
        const top = box.bottom + 6 + menu.offsetHeight <= innerHeight ? box.bottom+6 : box.top-menu.offsetHeight-6;
        menu.style.top = Math.max(10, Math.min(innerHeight-menu.offsetHeight-10,top))+"px";
        menu.firstElementChild?.focus({preventScroll:true});
      } catch (e) { close(); throw e; }
    }, "icon-button overflow-actions");
    button.setAttribute("aria-expanded","false");
    return button;
  }
  function field(name, type = "text", max = 50) {
    const el = E("input");
    el.type = type;
    el.placeholder = name;
    el.setAttribute("aria-label", name);
    el.maxLength = max;
    return el;
  }
  function pick(name, values, value) {
    const s = E("select");
    s.setAttribute("aria-label", name);
    for (const [v, t] of Object.entries(values)) {
      const o = E("option", "", t);
      o.value = v;
      s.append(o);
    }
    if (value !== undefined) s.value = value;
    return s;
  }
  let timer,
    refreshTimer,
    sequence = 0,
    place = 0,
    club = {},
    me = null,
    offline = false,
    suit = false,
    draft = false,
    screen = "",
    peer = 0,
    lastArgs = [],
    linkCode = "",
    expires = 0;
  function toast(message) {
    clearTimeout(timer);
    $("toast").textContent = message;
    $("toast").hidden = false;
    timer = setTimeout(() => ($("toast").hidden = true), 4100);
  }
  function loading(text) {
    const loader = D("loading club-loader",D("loader-badge",icon("spark")),
      E("span","",text),D("loader-track",E("i")));
    loader.setAttribute("role", "status");
    return loader;
  }
  function fail(e) {
    const text = e.message || String(e);
    if (dialog.open) {
      modal.querySelector(".error")?.remove();
      const err = D("error", text);
      modal.append(err);
      err.scrollIntoView({ block: "nearest" });
    } else toast(text);
  }
  function show(name, ...body) {
    $("toast").hidden = true;
    dialog.classList.toggle("wide", name === "Your draw");
    dialog.classList.remove("cinema", "checkout", "rates");
    const x = B("×", () => dialog.close(), "close");
    x.setAttribute("aria-label", "Close dialog");
    const heading = h(name);
    heading.id = "modalHeading";
    modal.replaceChildren(D("mainhead", heading, x), ...body.filter(Boolean));
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    watch(modal);
  }
  function confirm(name, description, ok, action, style = "primary") {
    show(
      name,
      D("wrap", description),
      D(
        "row apart",
        B("Cancel", () => dialog.close()),
        B(
          ok,
          async (e, b) => {
            b.disabled = true;
            try {
              await action();
            } finally {
              b.disabled = false;
            }
          },
          "btn " + style,
        ),
      ),
    );
  }
  const pending = new Map();
  if (host)
    host.addEventListener("message", (e) => {
      if (typeof e.data.studio === "boolean") return theme(e.data.studio);
      if (e.data.openScene && club.surface==="studio")
        return go("studio",e.data.openScene.actor,e.data.openScene.card);
      if (e.data.scenePanel && club.surface==="editor") return drawEditor(e.data.scenePanel);
      if (e.data.sceneEdit && club.surface==="studio") return studioView?.edit(e.data.sceneEdit);
      if (typeof e.data.sceneEditorOpen==="boolean" && club.surface==="studio") {
        editorOpen=e.data.sceneEditorOpen;
        return studioView?.button();
      }
      if (e.data.confirmClose && club.surface==="advanced") {
        return confirm("Discard changes?", "Close Advanced without saving your changes?", "Discard", () => {
          host.postMessage({op:"advancedDraft",params:{dirty:false}});
          host.postMessage({op:"close"});
        },"danger");
      }
      if (e.data.advancedTab && club.surface==="advanced") {
        document.querySelectorAll(".manager-nav button")[e.data.advancedTab-1]?.click();
        return;
      }
      if (e.data.offlineSaveChanged && offline) {
        offlinePhotos.clear();
        libraryRequest = null;
        if (!dialog.open && !draft && ["profile","gallery","inventory","activity","localDraws","localEvents","localContests","localGifts","localShop"].includes(screen))
          go(screen,...lastArgs);
        return;
      }
      if (e.data.openSection && me) return go(e.data.openSection);
      if (e.data.openGallery && me && !offline) return go("gallery");
      if (Number.isInteger(e.data.openChat) && me && !offline) {
        go("chat", e.data.openChat);
        return;
      }
      const r = pending.get(e.data.id);
      if (r) {
        pending.delete(e.data.id);
        r(e.data.data);
      }
    });
  async function api(op, params = {}) {
    let result;
    if (host) {
      result = await new Promise((resolve, reject) => {
        const id = ++sequence,
          timeout = setTimeout(
            () => {
              pending.delete(id);
              reject(Error("The server is taking too long. Refresh before retrying."));
            },
            ["profile","welcome","library","pickPortrait","offlineWallet","offlineInventory","storyEpisode","unlockStory","offlineActivities"].includes(op) ? 180000 : 35000,
          );
        pending.set(id, (data) => {
          clearTimeout(timeout);
          resolve(data);
        });
        host.postMessage({ id, op, params });
      });
    } else {
      const res = await fetch("/club/api", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Club": "1" },
        body: JSON.stringify({ op, params }),
        credentials: "same-origin",
        cache: "no-store",
      });
      if (!res.ok && res.status !== 503) throw Error("Could not load the player page (" + res.status + ").");
      result = await res.json();
    }
    if (!result || result.error) {
      if (result?.signedOut) {
        drafts.clear();
        me = null;
        navigation();
      }
      throw Error(result?.error || "No response from this server.");
    }
    if (op === "profile" && result.inventory)
      result.inventory = result.inventory.filter((item) => ![1, 2, 5].includes(item.id));
    if (offline && result.inventoryVersion && ["profile", "offlineInventory", "offlineWallet","offlineActivities"].includes(op)) {
      club.inventoryVersion = result.inventoryVersion;
      if (op === "profile") club.live = !!result.live;
    }
    if (result.wallet && me && op !== "welcome" && (op !== "profile" || result.mine)) setWallet(result.wallet);
    if (["shop", "buy", "gems", "claim"].includes(op) && Number.isFinite(result.balance)) {
      const coins = ["shop", "buy"].includes(op);
      const balance = $("funds").querySelector(coins ? ".coins" : ".gems");
      if (balance) {
        walletRevision++;
        balance.querySelector("b").textContent = money(result.balance);
        balance.setAttribute("aria-label", (coins ? "Coins " : "Gems ") + money(result.balance) + " · " + balance.title);
      }
    }
    return result;
  }
  function receipt() {
    return Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join("");
  }
  const cache = new Map(),
    queue = new Set();
  let fetching = false;
  function art(k, id, size = "") {
    const a = D("art " + size, { "-1": "♥", 0: "★", 1: "♢", 3: "♪", 5: "▧", 6: "✿" }[k] || "✦");
    if (id > 0) a.dataset.icon = k + ":" + id;
    return a;
  }
  function image(el, url) {
    const img = E("img");
    img.alt = "";
    img.src = url;
    el.replaceChildren(img);
  }
  function watch(root = main) {
    root.querySelectorAll("[data-icon],[data-photo]").forEach((el) => observer.observe(el));
  }
  // Limit requests to leave room for interactive actions on the launcher bridge.
  // Only the immutable offline snapshot can be cached across page changes.
  const photoQueue = new Set(),
    offlinePhotos = new Map(),
    readingPhotos = new Map();
  let busyPhotos = 0;
  function loadPhoto(params) {
    const key = JSON.stringify(offline ? { id: params.id } : params);
    if (offlinePhotos.has(key)) return Promise.resolve(offlinePhotos.get(key));
    if (!readingPhotos.has(key)) {
      const read = api("media", params)
        .then((res) => {
          const uri = "data:image/jpeg;base64," + res.data;
          if (offline) {
            if (offlinePhotos.size >= 24) offlinePhotos.delete(offlinePhotos.keys().next().value);
            offlinePhotos.set(key, uri);
          }
          return uri;
        })
        .finally(() => readingPhotos.delete(key));
      readingPhotos.set(key, read);
    }
    return readingPhotos.get(key);
  }
  function drainPhotoQueue() {
    // Load the photos in posts before repeated profile pictures and sidebar thumbnails.
    const priority = el => el.matches(".feed-photo, .piece.photo, .photo-open .photo") ? 0 : 1;
    for (const el of [...photoQueue].sort((a,b)=>priority(a)-priority(b))) {
      if (busyPhotos >= (host ? 2 : 4)) return;
      photoQueue.delete(el);
      if (!el.isConnected) continue;
      busyPhotos++;
      loadPhoto(JSON.parse(el.dataset.photo))
        .then((uri) => {
          if (el.isConnected) image(el, uri);
        })
        .catch(() => {
          if (el.isConnected) el.textContent = "Photo unavailable";
        })
        .finally(() => {
          busyPhotos--;
          drainPhotoQueue();
        });
    }
  }
  const observer = new IntersectionObserver(
    (entries) => {
      for (const item of entries) {
        if (!item.isIntersecting) continue;
        const el = item.target;
        observer.unobserve(el);
        if (el.dataset.icon) {
          queue.add(el);
          continue;
        }
        if (el.dataset.photo) photoQueue.add(el);
      }
      icons();
      drainPhotoQueue();
    },
    { rootMargin: "80px" },
  );
  async function icons() {
    if (fetching) return;
    fetching = true;
    try {
      while (queue.size) {
        const keys = new Set();
        for (const el of queue) {
          if (!el.isConnected) {
            queue.delete(el);
            continue;
          }
          const k = el.dataset.icon;
          if (cache.has(k)) {
            if (cache.get(k)) image(el, cache.get(k));
            queue.delete(el);
          } else if (keys.size < 18) keys.add(k);
        }
        if (!keys.size) break;
        let src = {};
        try {
          src = (await api("icons", { keys: [...keys] })).icons || {};
        } catch {}
        for (const k of keys) cache.set(k, src[k] ? "data:image/png;base64," + src[k] : null);
      }
    } finally {
      fetching = false;
    }
  }
  function followTab(bar) {
    const active = bar.querySelector(".on");
    if (active && bar.clientWidth < bar.scrollWidth) {
      const room = bar.clientWidth - active.offsetWidth;
      bar.scrollLeft = Math.max(0, active.offsetLeft - bar.offsetLeft - room / 2);
    }
  }
  const narrowMenu = matchMedia("(max-width:860px)");
  function menu(open) {
    $("navtoggle").setAttribute("aria-expanded", String(open));
    $("shade").hidden = !open;
    main.inert = open;
    if (open) ($("nav").querySelector(".on") || $("nav").querySelector("button"))?.focus();
    else if ($("nav").contains(document.activeElement) && narrowMenu.matches) $("navtoggle").focus();
  }
  $("navtoggle").onclick = () => menu($("shade").hidden);
  $("shade").onclick = () => menu(false);
  narrowMenu.addEventListener("change", () => menu(false));
  function navigation() {
    const nav = $("nav");
    nav.replaceChildren();
    const add = (id, text, glyph = id) => {
      const active = ({group:"groups",sell:"market",coins:"shop",photo:"gallery"}[screen] || screen) === id;
      const btn = B(text, () => go(id), active ? "on" : "", glyph);
      btn.dataset.tab = id;
      if (active) btn.setAttribute("aria-current", "page");
      nav.append(btn);
    };
    const group = (name) => nav.append(E("small", "groupname", name));
    if (me) {
      group("Library");
      add("profile", "Profile");
      add("gallery", "Gallery");
      add("inventory", "Collection");
      add("activity", "Game log");
      if (offline) {
        group("Offline");
        add("story", "Read story", "note");
        add("studio", "3D photo mode", "camera");
        add("localDraws","Gacha","gacha");
        add("localEvents","Events","calendar");
        add("localContests","Contests","ranking");
        add("localShop","Shop","shop");
        add("localGifts","Inbox","gift");
      }
      if (!offline) {
        group("Community");
        add("feed", "Feed");
        add("friends", "Friends");
        add("chat", "Messages");
      }
    }
    if (!offline) {
      if (!me) add("feed", "Feed");
      add("people", "Players");
      add("groups", "Groups");
      if (me) add("contests", "Contests");
      add("ranking", "Rankings");
      if (me) {
        group("Market");
        add("shop", "Shop");
        add("market", "Marketplace");
        add("trade", "Trades");
        add("gacha", "Gacha");
      }
    }
    group(me ? "Settings" : "Account");
    if (me && !offline) add("privacy", "Privacy");
    if (offline) add("advanced","Advanced","layers");
    add("settings", "Appearance");
    if (!offline) add("link", host ? "Link browser" : me ? "Account" : "Sign in");
    onlineCount();
    if (!me) $("funds").replaceChildren();
    $("counts").classList.toggle("local", offline);
    $("account").replaceChildren(
      ...(me ? [avatar(me)] : []),
      E("span", "", me ? me.name : "Sign in"),
      me ? E("b", "", "Lv. " + me.level) : "",
    );
    // go() resets the shared observer before the header icons may have loaded.
    watch($("funds"));
    watch($("account"));
    $("account").onclick = () => go(me ? "profile" : "link");
    followTab(nav);
  }
  function onlineCount() {
    $("counts").textContent = offline ? "Offline save" :
      money(club.online) + (club.online === 1 ? " player online" : " players online");
  }
  // An incoming trade, a sale or a camera capture can arrive while a different
  // page is open. Refresh the header without dropping a draft or an open dialog.
  let checking = false, checkedAt = 0, walletRevision = 0;
  async function refreshHeader() {
    if (checking || offline || club.surface || !me || document.hidden || Date.now()-checkedAt<5000) return;
    checking = true;
    const user = me, version = walletRevision;
    try {
      const current = await api("welcome");
      if (user !== me) return;
      if (current.me?.code !== me.code) {
        drafts.clear();
        draft = false;
        await start();
        return;
      }
      club.online = current.online;
      onlineCount();
      if (version === walletRevision && current.wallet) setWallet(current.wallet);
      const changed = current.me.latestPhoto !== me.latestPhoto || current.me.latestCard !== me.latestCard;
      if (changed && screen === "gallery" && (dialog.open || draft)) return;
      Object.assign(me, current.me);
      if (changed && screen === "gallery") await go("gallery", main.querySelector(".gallery-view .on")?.dataset.tab);
      const time = main.querySelector("[data-played]");
      if (time && me.playSeconds != null) time.textContent = playTime(me.playSeconds);
    } catch {
      // A transient connection failure leaves the last confirmed state visible.
    } finally {
      checking = false;
      checkedAt = Date.now();
    }
  }
  async function welcome() {
    const w = await api("welcome");
    club = w;
    checkedAt = Date.now();
    me = w.me;
    offline = !!w.offline;
    document.body.classList.toggle("offline", offline);
    suit = !!w.baseSuit;
    if (host) theme(!!w.studio);
    if (w.wallet) setWallet(w.wallet);
    if (!w.surface) navigation();
  }
  function route() {
    if (club.surface==="editor") return drawEditor(club.panel);
    if (club.surface==="studio") return go("studio",club.actor,club.card);
    if (club.surface==="story") return go("story");
    if (club.surface==="advanced") return go("advanced");
    if (offline && club.openSection) return go(club.openSection);
    if (!host && location.hash) {
      const m = location.hash.match(/^#(profile|group|photo)\/([0-9]{1,10})$/);
      if (m) return go(m[1], Number(m[2]));
    }
    if (club.openGallery && me) return go("gallery");
    if (club.openMessages && me) return go("chat", club.peer);
    return go(club.openShop && me ? "shop" : me ? "profile" : "people");
  }
  async function start() {
    main.replaceChildren(loading(({story:"Opening Read story…",advanced:"Opening advanced settings…",studio:"Opening 3D photo mode…"})[document.body.dataset.surface] || "Opening Player Club…"));
    try {
      await welcome();
      await route();
      if (offline && club.delivery && !dialog.open) localActivities().welcome(club.delivery);
    } catch (e) {
      main.replaceChildren(D("panel stack", h("Player Club"), D("wrap", e.message), B("Retry", start)));
    }
  }
  async function chooseActor() {
    menu(false);
    const profile = await api("profile");
    const actors = profile.characters || [];
    if (!actors.length) throw Error("No characters found. Reload your offline save.");
    const grid = D("actor-picker");
    for (const actor of actors) {
      const portrait = art(-1,actor.id,"lg");
      const button = B(D("actor-option",portrait,E("b","",actor.name)), async () => {
        await api("openLibrary",{page:"studio",actor:actor.id,card:0});
        dialog.close();
      },"actor-choice");
      button.dataset.actor=actor.id;
      grid.append(button);
    }
    show("3D photo mode", hint("Choose a character to open a new scene."),grid);
  }
  async function go(where, ...args) {
    if (offline && host && !club.surface && (where === "pickCharacter" || (where === "studio" && !args[0] && !args[1]))) {
      if (!screen) await go("profile");
      return chooseActor().catch(fail);
    }
    if (host && !club.surface && (where==="studio" || (offline && (where==="story" || where==="advanced")))) {
      menu(false);
      if(where==="advanced") return api("openLibrary",{page:where,section:args[0] || 0});
      return api("openLibrary",{page:where,actor:args[0] || 0,card:args[1] || 0});
    }
    if (draft && !window.confirm("Discard your unsaved changes?")) return;
    studioView?.dispose();
    studioView=null;
    dismissActions?.();
    menu(false);
    draft = false;
    dialog.close();
    modal.replaceChildren();
    clearInterval(refreshTimer);
    const ticket = ++place;
    screen = where;
    main.dataset.page = where;
    document.body.dataset.page = where;
    peer = 0;
    lastArgs = args;
    observer.disconnect();
    queue.clear();
    photoQueue.clear();
    if (!club.surface) navigation();
    window.scrollTo(0, 0);
    if (!host) {
      const hash = (where === "profile" || where === "group" || where === "photo") && args[0] ? "#" + where + "/" + args[0] : "";
      history.replaceState(where === "photo" ? history.state : null, "", location.pathname + hash);
    }
    main.replaceChildren(loading(where === "story" ? "Loading story…" : where === "studio" ? "Preparing scene…" : "Loading…"));
    try {
      const view = await {
        profile,
        story: readStory,
        studio: photoStudio,
        localDraws: () => localActivities().page("draws"),
        localEvents: () => localActivities().page("events"),
        localContests: () => localActivities().page("contests"),
        localGifts: () => localActivities().page("inbox"),
        localShop: () => localActivities().page("shop"),
        advanced: () => localActivities().editor(club.section),
        photo: photoPage,
        gallery,
        inventory,
        activity,
        people: () => people(false),
        ranking, feed, contests,
        trade, market, sell, coins,
        groups,
        group,
        friends,
        chat,
        privacy,
        shop,
        gacha,
        link,
        settings,
      }[where](...args);
      if (ticket !== place) return;
      main.replaceChildren(...view.filter(Boolean));
      main.querySelectorAll(".chips").forEach(followTab);
      watch();
    } catch (e) {
      if (ticket === place)
        main.replaceChildren(
          D(
            "panel stack",
            h("Unable to open this page"),
            D("wrap", e.message),
            row(
              B("Retry", () => go(where, ...args)),
              !me ? B("Link account", () => go("link")) : null,
            ),
          ),
        );
    }
  }
  const friendly = (p) => p.code !== me?.code;
  function avatar(p, big = false) {
    const a = D(big ? "avatar big" : "avatar", Array.from(p.name || "♥")[0].toUpperCase());
    a.dataset.theme = themes[(p.code || 0) % themes.length];
    if (offline && p.localPicture) image(a, "data:image/jpeg;base64," + p.localPicture);
    else if (p.avatarId) {
      a.dataset.photo = JSON.stringify({ code: p.code, id: p.avatarId, thumbnail: true });
      applyCrop(a, p.avatarCrop);
    } else if (p.leaderIcon) a.dataset.icon = p.leaderIcon;
    return a;
  }
  function profileLink(p) {
    return B(p.name, () => go("profile", p.code), "name");
  }
  function person(p, tail = null) {
    const rank = p.rank ? tag("#" + p.rank, p.rank <= 3 ? "coins" : "") : null;
    return D(
      "lineitem",
      rank,
      avatar(p),
      D(
        "grow",
        row(profileLink(p), D(p.online ? "dot live" : "dot")),
        hint("#" + p.code + (p.rank ? "  ·  " + money(p.xp) + " XP" : "")),
      ),
      p.level ? E("b", "rank", "Lv. " + p.level) : null,
      tail,
    );
  }
  function friendship(p, after) {
    if (!me || !friendly(p) || offline) return null;
    const buttons = row();
    const action = async (command) => {
      await api("friend", { command, code: p.code });
      dialog.close();
      toast("Friend list updated.");
      await after();
    };
    if (p.relation === "friend") {
      buttons.append(
        B("Message", () => go("chat", p.code), "btn primary", "chat"),
        B("Trade", () => go("trade", p.code), "btn", "trade"),
        B(
          "Remove",
          () =>
            confirm(
              "Remove friend?",
              "This also removes " + p.name + " from your in-game friends.",
              "Remove",
              () => action("remove"),
              "remove",
            ),
          "btn mini",
        ),
      );
    } else if (p.relation === "incoming")
      buttons.append(
        B("Accept", () => action("accept"), "btn primary"),
        B("Decline", () => action("decline")),
      );
    else if (p.relation === "sent") buttons.append(B("Cancel request", () => action("withdraw")));
    else buttons.append(B("Add friend", () => action("add"), "btn primary", "friends"));
    return buttons;
  }
  function stat(label, value, max, color = "") {
    const bar = E("i");
    bar.style.width = Math.max(0, Math.min(100, max ? (100 * value) / max : 0)) + "%";
    return D(
      "stat",
      label,
      E("b", "", money(value) + (max ? " / " + money(max) : "")),
      D("meter " + color, bar),
    );
  }
  function theme(studio) {
    document.body.classList.toggle("studio", studio);
    document.querySelectorAll("[data-studio]").forEach((el) => {
      const current = el.dataset.studio === String(studio);
      el.classList.toggle("on", current);
      el.setAttribute("aria-pressed", current);
    });
  }
  async function changeTheme(studio) {
    if (host) studio = (await api("theme", { studio })).studio;
    else {
      try { localStorage.setItem("tlr-theme", studio ? "studio" : "sakura"); } catch {}
    }
    theme(studio);
  }
  function playTime(seconds) {
    const mins = Math.floor(seconds / 60);
    return (mins >= 60 ? Math.floor(mins / 60) + " h " : "") + mins % 60 + " min played";
  }
  function profileHero(p, editor = null) {
    const a = {...p.person, avatarId:p.page.avatarId, avatarCrop:p.page.avatarCrop};
    const q = p.progress, own = p.mine && !offline;
    const portrait = avatar(a, true);
    if (!p.page.avatarId && !a.localPicture && p.characters?.length) {
      const leader = p.cards?.find((c) => c.leader)?.characterId || p.characters[0].id;
      portrait.dataset.icon = "-1:" + leader;
      if (!editor && p.mine && !$("account").querySelector("[data-photo]")) {
        const small = $("account").querySelector(".avatar");
        if (small) { small.dataset.icon = portrait.dataset.icon; watch($("account")); }
        me.leaderIcon = portrait.dataset.icon;
      }
    }
    const choose = key => choosePhoto(p,key,editor?.onCrop);
    const change = B("", () => offline ? editLocal(p) : choose("avatar"), "edit-picture", "camera");
    change.title = "Change profile picture";
    change.setAttribute("aria-label", change.title);
    const played = E("span","",playTime(q?.playSeconds || 0));
    if (p.mine && !offline) played.dataset.played = "";
    const banner = D("banner profile-banner",
      D("portrait-wrap", portrait, p.mine ? change : null),
      D("grow",
        row(h(a.name, 1), q ? E("span", "rank", "Lv. " + q.level) : null),
        D("bio",p.page.bio),
        D("identity", D(a.online ? "dot live" : "dot"), offline ? "Offline save" : a.online ? "Online" : "Offline",
          q?.playSeconds != null ? row(icon("clock"), played) : null,
          !offline ? B("ID " + a.code, () => copyText(String(a.code)), "code", "link") : null,
          own && !editor ? photoCardsButton() : null)),
      offline ? B("Edit profile", () => editLocal(p), "btn", "edit") :
      own ? B("Change cover", () => choose("wallpaper"), "btn", "image")
          : friendship(a, () => go("profile", a.code)));
    banner.dataset.theme = p.page.theme || "sakura";
    if (editor || p.page.stickers?.length)
      banner.prepend(board(p.page, a, editor?.select, editor?.checkpoint));
    if (p.page.wallpaperId) {
      const cover = D("profile-cover");
      cover.dataset.photo = JSON.stringify({ code: a.code, id: p.page.wallpaperId, thumbnail: false });
      applyCrop(cover, p.page.wallpaperCrop);
      banner.prepend(cover);
    }
    const hero = D("hero", banner);
    if (q && !editor) {
      if (offline) {
        const shortcut = (page, glyph, name, info) => B(D("local-shortcut", icon(glyph),
          D("", E("b","",name), hint(info)), icon("arrow")), () => go(page), "local-link");
        hero.append(D("local-links",
          shortcut("story", "note", "Read story", money(q.cleared) + " stages cleared"),
          shortcut("studio", "camera", "3D photo mode", money(p.characters?.length) + " characters"),
          shortcut("gallery", "gallery", "My photo cards", money(albumRows(p).length) + " saved")));
      } else hero.append(D("stats",
        stat("Energy", q.energy, q.maxEnergy, "green"), stat("EXP", q.xp, q.nextXp, "blue"),
        stat("Stages", q.cleared, q.totalStages)));
    }
    return hero;
  }
  function setWallet(value) {
    walletRevision++;
    const focused = $("funds").contains(document.activeElement) ? document.activeElement?.title : null;
    $("funds").replaceChildren(wallet(value, true));
    if (focused) [...$("funds").children[0].children].find(b => b.title === focused)?.focus({ preventScroll:true });
    watch($("funds"));
  }
  function wallet(w, interactive = false) {
    const balance = (kind, name, id, action) => {
      const canBuy = interactive && !offline && me;
      const canAdd = interactive && offline && host && !club.surface;
      const a = E(canBuy || canAdd ? "button" : "div", "balance " + kind,
        art(0, id, "currency"), E("b", "", money(w[kind])), kind === "points" ? "FP" : null,
        canAdd || (canBuy && kind !== "points") ? icon("plus") : null);
      a.title = canAdd ? "Add " + (kind === "points" ? name : kind) :
        canBuy ? { coins: "Get coins", gems: "Gem Shop", points: "Friend Points" }[kind] : name;
      a.setAttribute("aria-label", name + " " + money(w[kind]) + (canBuy || canAdd ? " · " + a.title : ""));
      if (canAdd) {
        a.setAttribute("aria-haspopup", "dialog");
        a.onclick = () => addOfflineCurrency(w, kind, id, a.title);
      } else if (canBuy) a.onclick = action;
      return a;
    };
    return D("wallet", balance("coins", "Coins", 1, () => go("coins")),
      balance("gems", "Gems", 5, () => go("shop", "gems")), balance("points", "Friend Points", 2, () => go("gacha")));
  }

  function addOfflineCurrency(wallet, currency, id, title) {
    const balance = wallet[currency], version = club.inventoryVersion;
    const max = 999999999 - balance, unit = currency === "points" ? "FP" : currency;
    const summary = D("piece-title", art(0, id, "lg"), D("grow",
      hint("Offline balance"), h(money(balance) + " " + unit, 3)));
    const close = B("Close", () => dialog.close());
    const blocked = currency === "gems" && wallet.infiniteGems
      ? "Infinite gems are active. Turn them off in the offline Gem Shop to add gems manually."
      : max <= 0 ? "You already have the maximum balance of " + money(balance) + " " + unit + "."
      : !version ? "Reload the offline save to update this balance." : null;
    if (blocked) {
      show(title, D("piece-editor wallet-edit", summary, D("wrap", blocked),
        D("piece-actions", refreshLocal(club), D("grow"), close)));
      return;
    }
    const amount = exchangeAmount("Amount to add", max, 1, true);
    const input = amount.node.querySelector("input");
    const result = E("b", "wallet-result");
    result.setAttribute("aria-live", "polite");
    const cancel = B("Cancel", () => dialog.close());
    const apply = B("Add " + unit, async () => {
      const count = amount.quantity();
      if (!count) return;
      const preventClose = e => e.preventDefault();
      dialog.addEventListener("cancel", preventClose);
      const controls = modal.querySelectorAll("button,input");
      controls.forEach(b => b.disabled = true);
      apply.textContent = "Saving…";
      try {
        const saved = await api("offlineWallet", {currency, amount: count, balance, version});
        dialog.close();
        toast("Offline balance · " + money(saved.wallet[currency]) + " " + unit);
      } catch (error) {
        show(title, D("piece-editor wallet-edit", summary, D("wrap", error.message),
          D("piece-actions", refreshLocal(club), D("grow"), close)));
      } finally {
        dialog.removeEventListener("cancel", preventClose);
      }
    }, "btn primary angle", "plus");
    amount.listen(() => {
      const n = amount.quantity();
      apply.disabled = !n;
      result.textContent = n ? money(balance + n) + " " + unit : "—";
    });
    input.oninput();
    input.onkeydown = e => { if (e.key === "Enter") apply.click(); };
    show(title, D("piece-editor wallet-edit", summary,
      D("piece-quantity", D("row apart", E("b", "", "Amount to add"), hint("Max " + money(max))), amount.node),
      D("row apart", "Balance after", result),
      hint(club.live ? "Open a shop in the offline game once before adding funds." : "Available in the game on your next offline launch."),
      D("piece-actions", D("grow"), cancel, apply)));
    input.focus();
    input.select();
  }

  function applyCrop(el, crop = {}) {
    el.classList.add("cropped");
    el.style.setProperty("--x", (crop.x ?? 500) / 10 + "%");
    el.style.setProperty("--y", (crop.y ?? 500) / 10 + "%");
    el.style.setProperty("--zoom", (crop.zoom ?? 100) / 100);
  }
  function choosePhoto(p, key, onCrop) {
    const grid = D("gallery");
    for (const pic of p.photos || []) {
      const b = B("", () => cropPhoto(p, key, pic.id, null, onCrop), "photo");
      b.setAttribute("aria-label",pic.caption || "Game photo " + pic.id);
      b.append(photoBox(p.person, pic.id), E("b", "", pic.caption || "Game photo"));
      grid.append(b);
    }
    if (!p.photos?.length) grid.append(D("empty", "New photos from the online game appear here automatically."));
    const actions = row(onCrop ? null : B("View gallery", () => go("gallery")));
    if (p.page[key+"Id"]) actions.append(B("Restore default", () => onCrop ? onCrop(key) : saveCrop(p, key), "btn remove"));
    show(key === "avatar" ? "Profile picture" : "Profile cover", grid, actions);
  }
  async function saveCrop(p, key, id, area) {
    const page = structuredClone(p.page);
    if (id) {
      page[key + "Id"] = id;
      page[key + "Crop"] = area;
    } else {
      delete page[key + "Id"];
      delete page[key + "Crop"];
    }
    await api("edit", page);
    await welcome();
    await go("profile");
    toast("Profile saved.");
  }
  async function cropPhoto(p, key, id, group = null, onCrop = null) {
    const uri = await loadPhoto({ code: p.person.code, id, source: "game" });
    const portrait = key === "avatar" || key === "portrait";
    const initial = group ? group.crop : id === p.page[key+"Id"] && p.page[key+"Crop"];
    const area = { x: 500, y: 500, zoom: 100, ...initial };
    const frame = D("crop-frame " + (portrait ? group ? "square" : "round" : "wide"));
    const banner = !group && !portrait && main.querySelector(".profile-banner");
    if (banner?.clientHeight) frame.style.aspectRatio = banner.clientWidth / banner.clientHeight;
    image(frame, uri);
    const img = frame.firstElementChild;
    img.draggable = false;
    const sliders = {}, controls = stack();
    function paint() {
      applyCrop(frame, area);
      for (const k in sliders) sliders[k].value = area[k];
    }
    for (const [k, text] of [["zoom","Zoom"], ["x","Horizontal"], ["y","Vertical"]]) {
      const slider = sliders[k] = field(text, "range");
      slider.min = k === "zoom" ? 100 : 0;
      slider.max = k === "zoom" ? 350 : 1000;
      slider.oninput = () => { area[k] = Number(slider.value); paint(); };
      controls.append(E("label", "crop-setting", text, slider));
    }
    frame.onpointerdown = (e) => {
      if (!img.naturalWidth) return;
      frame.setPointerCapture(e.pointerId);
      const left = area.x, top = area.y, w = frame.clientWidth, h = frame.clientHeight;
      const scale = Math.max(w / img.naturalWidth, h / img.naturalHeight) * area.zoom / 100;
      const move = (a, delta, overflow) => overflow < 1 ? a :
        Math.min(1000, Math.max(0, Math.round(a - delta * 1000 / overflow)));
      frame.onpointermove = (ev) => {
        if (!frame.hasPointerCapture(ev.pointerId)) return;
        area.x = move(left, ev.clientX - e.clientX, img.naturalWidth * scale - w);
        area.y = move(top, ev.clientY - e.clientY, img.naturalHeight * scale - h);
        paint();
      };
    };
    paint();
    const heading = group ? (portrait ? "Crop group picture" : "Crop group cover")
                          : (portrait ? "Crop profile picture" : "Crop wallpaper");
    show(heading, frame, hint("Drag to reposition or use the controls below."), controls,
      D("row apart", row(group ? B("Back", group.back) : null,
        B("Reset", () => { Object.assign(area, { x:500,y:500,zoom:100 }); paint(); }, "btn link")),
        B(onCrop ? "Apply crop" : "Save crop", () => group ? group.save(area) :
          onCrop ? onCrop(key,id,area) : saveCrop(p, key, id, area), "btn primary")));
  }

  function tabCount(p, k) {
    if (k !== "gallery") return p[k].length;
    if (offline) return p.gallery.filter(a => a.id > 0).length;
    return p.gallery.filter(a => !a.hasPhoto || (p.mine && !a.photoId)).length + (p.photos?.length || 0);
  }
  function tabs(p, first, includeFeed = false) {
    if (p.photos && !p.gallery) p.gallery = [];
    const root = stack(),
      bar = D("chips"),
      body = stack();
    const names = {feed:"Feed", ...sections};
    const scopes = Object.keys(names).filter(k => k === "feed" ? includeFeed : k !== "wall" && p[k] !== undefined);
    const sectionMenu = pick(
      "Profile section",
      Object.fromEntries(
        scopes.map((k) => [
          k,
          names[k] +
            (Array.isArray(p[k])
              ? "  (" + money(tabCount(p, k)) + ")"
              : ""),
        ]),
      ),
    );
    sectionMenu.className = "section-menu";
    sectionMenu.onchange = () => select(sectionMenu.value);
    function select(scope) {
      sectionMenu.value = scope;
      for (const b of bar.children) {
        b.classList.toggle("on", b.dataset.tab === scope);
        b.setAttribute("aria-pressed", b.dataset.tab === scope);
      }
      body.replaceChildren();
      body.dataset.scope = scope;
      followTab(bar);
      const data = p[scope];
      if (scope === "feed") body.append(profileFeed(p));
      else if (scope === "gallery") body.append(photos(p));
      else if (scope === "friends")
        body.append(...(data.length ? data.map((a) => person(a)) : [D("empty", "No friends yet.")]));
      else if (scope === "groups") body.append(groupList(data));
      else if (scope === "progress") {
        const names = {
          level: "Rank",
          xp: "Experience",
          nextXp: "Next level",
          energy: "Energy",
          maxEnergy: "Max energy",
          cleared: "Stages cleared",
          totalStages: "Total stages",
          wins: "Victories",
          maxCards: "Card slots",
          maxOutfits: "Outfit slots",
          maxFriends: "Friend slots",
        };
        const grid = D("grid");
        for (const [key, name] of Object.entries(names))
          if (data[key] != null) grid.append(D("panel", hint(name), h(money(data[key]))));
        body.append(grid);
      } else body.append(collection(scope, data, p));
      watch(body);
    }
    for (const k of scopes) {
      const b = B(names[k], () => select(k), "");
      b.dataset.tab = k;
      if (Array.isArray(p[k]))
        b.replaceChildren(
          names[k],
          E("span", "tab-count", money(tabCount(p, k))),
        );
      bar.append(b);
    }
    if (scopes.length) root.append(bar, sectionMenu);
    root.append(body);
    if (scopes.length) select(scopes.includes(first) ? first : scopes[0]);
    else body.append(D("empty", "This player keeps their collection private."));
    return root;
  }
  function refreshLocal(p) {
    return B(p.live ? "Refresh game" : "Reload save", async () => {
      const current = place;
      await api("reloadLocal");
      offlinePhotos.clear();
      libraryRequest = null;
      await welcome();
      if (current === place) await go(screen, ...lastArgs);
    }, "btn", "refresh");
  }
  function localActivities() {
    if (!host || !offline || (club.surface && club.surface!=="advanced") || !window.ClubActivities) throw Error("Open your offline Club.");
    return window.ClubActivities({api,D,E,B,h,hint,icon,art,row,tag,pick,field,watch,loading,go,show,
      toast,fail,money,dialog,modal,albumRows,label,itemBadge,when,iconButton,viewCard,confirm,dirty:value=>{
        if (draft!==value) host.postMessage({op:"advancedDraft",params:{dirty:value}});
        draft=value;
      }});
  }
  function editLocal(p) {
    const name=field("Display name","text",24), bio=E("textarea");
    name.value=p.person.name;
    bio.maxLength=180;
    bio.rows=2;
    bio.value=p.page.bio || "";
    bio.placeholder="A little about you";
    bio.setAttribute("aria-label","Bio");
    const preview=D("portrait-wrap",avatar(p.person,true));
    const sample=D("local-sample", preview, D("grow",h(name.value),hint("Offline profile")));
    const nameCount=hint(""), bioCount=hint("");
    let picture="keep", theme=p.page.theme || "ocean";
    const choices=D("local-colors");
    function paintTheme(value) {
      sample.dataset.theme=theme=value;
      for (const b of choices.children) b.setAttribute("aria-pressed",b.dataset.theme===theme);
    }
    for (const t of themes) {
      const b=iconButton(t[0].toUpperCase()+t.slice(1),"check",()=>paintTheme(t),"local-color");
      b.dataset.theme=t;
      choices.append(b);
    }
    paintTheme(theme);
    const choose=B("Choose from PC",async () => {
      const result=await api("pickPortrait");
      if (result.picture && preview.isConnected) {
        picture="picked";
        preview.replaceChildren(avatar({...p.person,localPicture:result.picture},true));
      }
    },"btn","image");
    const remove=B("Use team leader",()=>{
      picture="remove";
      preview.replaceChildren(avatar({...p.person,localPicture:null},true));
      watch(preview);
    },"btn","undo");
    const save=B("Save profile",async () => {
      if (!name.value.trim()) { name.focus(); throw Error("Enter a display name."); }
      await api("saveLocalProfile",{name:name.value, bio:bio.value, theme, picture});
      await welcome();
      await go("profile");
      toast("Profile saved · Your name applies on the next offline launch.");
    },"btn primary angle","check");
    name.oninput=()=>{
      const text=name.value.trim(), bytes=new TextEncoder().encode(text).length;
      sample.querySelector("h2").textContent=text || "Offline";
      nameCount.textContent=bytes>40 ? "Use up to 40 UTF-8 bytes" : name.value.length+" / 24";
      name.setAttribute("aria-invalid",bytes>40);
      save.disabled=!text || bytes>40;
    };
    bio.oninput=()=>bioCount.textContent=bio.value.length+" / 180";
    name.oninput(); bio.oninput();
    const profilePanel=D("local-panel",sample,row(choose,remove),
      E("label","local-field",D("row apart","Display name",nameCount),name),
      E("label","local-field",D("row apart","Bio",bioCount),bio),
      D("row apart",E("b","","Profile color"),choices),
      hint("Your name updates in the game on the next offline launch. Your photo and bio stay in Player Club."),
      D("piece-actions",B("Advanced",()=>go("advanced"),"btn","layers"),D("grow"),B("Cancel",()=>dialog.close()),save));
    show("Edit offline profile",D("local-editor",profilePanel));
  }

  // Keep the illustrated library in this WebView only. Navigation must never
  // invoke the game's progress/skip commands or publish an image.
  let libraryRequest, storyCategory = 1, storySearch = "";
  const storyLines = new Map();
  function localLibrary() {
    if (!offline || !host) throw Error("Open your offline profile in the launcher.");
    if (!libraryRequest) libraryRequest = api("library").catch(error => {
      libraryRequest = null;
      throw error;
    });
    return libraryRequest;
  }
  async function portraitStage(lib) {
    const cast = D("story-cast"), view = D("local-stage",cast);
    cast.setAttribute("aria-hidden", "true");
    const figures = new Map(), images = new Map();
    let scene;
    // Decode once per episode. A line change must never briefly show the
    // pose's default expression while waiting for the scripted one.
    await Promise.all(Object.entries(lib.portraits || {}).map(async ([name,entry]) => {
      const data = Array.isArray(entry) ? entry[0] : entry;
      if (!data) return;
      const img = E("img");
      img.src = "data:image/png;base64," + data;
      await img.decode();
      images.set(name,img);
    }));
    function figure(code, slot) {
      // Reuse a single canvas per occupied position, even for long episodes.
      const actor = figures.get(slot) || E("canvas","story-figure");
      if (actor.dataset.code === String(code)) return actor;
      const model = lib.figures?.[code];
      const base = images.get(model?.base ?? String(code));
      if (!base) return null;
      actor.dataset.code = code;
      actor.dataset.slot = slot;
      actor.width = base.naturalWidth;
      actor.height = base.naturalHeight;
      const ctx = actor.getContext("2d");
      ctx.drawImage(base,0,0);
      // Compose at the PNG's native resolution. Independently scaling
      // the face strips in CSS rounds their edges at different pixels.
      for (const part of [model?.eye,model?.mouth]) {
        const img = images.get(part?.src);
        if (!img) continue;
        ctx.drawImage(img, 0, part.offset, img.naturalWidth, part.crop,
          Math.round(part.left * actor.width), Math.round(part.top * actor.height),
          Math.round(part.width * actor.width), Math.round(part.height * actor.height));
      }
      figures.set(slot,actor);
      return actor;
    }
    function render(line) {
      const actors = line.actors ?? (line.character ? [{code:line.character,slot:1}] : []);
      const children = [];
      for (const {code,slot} of actors) {
        const actor = figure(code,slot);
        if (!actor) continue;
        children.push(actor);
      }
      if (children.length !== cast.childElementCount || children.some((n,i)=>n !== cast.children[i]))
        cast.replaceChildren(...children);
      const background = lib.backgrounds[line.background];
      if (background && scene !== background) {
        view.style.backgroundImage = "url(data:image/jpeg;base64," + background + ")";
        scene = background;
      }
    }
    return {view, render};
  }
  const storyGroups = {1:"Main story", 2:"Side stories", 5:"Events"};
  function storySelector(lib) {
    const episodes = [...lib.scenes,...(lib.lockedScenes || [])].sort((a,b)=>a.id-b.id);
    const grid = D("story-shelf"), tabs = D("story-groups");
    const search = field("Find an episode", "search", 80);
    const update = B("Refresh", () => go("story"), "btn", "refresh");
    const heading = title("Read story", update, club.surface ? null : B("Profile",()=>go("profile"),"btn","back"));
    if (!episodes.length) return [heading, D("empty", "Play offline to unlock your first episode.")];
    if (!episodes.some(s => s.category === storyCategory)) storyCategory = episodes[0].category;
    search.value = storySearch;
    function paint() {
      for (const button of tabs.children)
        button.setAttribute("aria-pressed", Number(button.dataset.category) === storyCategory);
      grid.replaceChildren();
      const term = storySearch.trim().toLowerCase();
      for (const episode of episodes) {
        if (episode.category !== storyCategory || !episode.title.toLowerCase().includes(term)) continue;
        const index = storyLines.get(episode.id) || 0;
        const scene = D("story-cover");
        // The introduction opens on a short transition before the first location.
        const cover = episode.cover ?? episode.lines?.find(l => l.background < 77)?.background ?? episode.lines?.[0]?.background;
        const background = lib.backgrounds[cover];
        if (background) {
          const image = E("img");
          image.alt = "";
          image.loading = "lazy";
          image.src = "data:image/jpeg;base64," + background;
          scene.append(image);
        }
        scene.append(E("span", "", episode.locked ? "Locked" : index ? "Continue" : episode.completed ? "Cleared" : "Available"));
        const length = episode.lineCount ?? episode.lines?.length;
        const detail = episode.locked ? "Unlock for reading" :
          index ? "Line " + (index + 1) + " of " + length : length + (length === 1 ? " line" : " lines");
        const open = () => episode.locked ? confirm("Unlock episode?",
          "Unlock “" + episode.title + "” in this reader. Your quest progress and rewards will stay the same.",
          "Unlock", () => go("story", episode.id, true)) : go("story", episode.id);
        const button = B("", open, "story-episode");
        button.dataset.episode = episode.id;
        if (episode.locked) {
          button.classList.add("locked");
          button.setAttribute("aria-haspopup","dialog");
          button.oncontextmenu = e => { e.preventDefault(); open(); };
          button.onkeydown = e => {
            if (e.key==="ContextMenu" || (e.shiftKey && e.key==="F10")) { e.preventDefault(); open(); }
          };
        }
        button.append(scene, D("story-caption", D("grow", E("b","",episode.title), hint(detail)), icon(episode.locked ? "privacy" : "arrow")));
        grid.append(button);
      }
      if (!grid.childElementCount) grid.append(D("empty", "No episodes match your search."));
    }
    for (const [id, name] of Object.entries(storyGroups)) {
      const count = episodes.filter(s => s.category === Number(id)).length;
      if (!count) continue;
      const button = B(name, () => {
        storyCategory = Number(id);
        search.value = storySearch = "";
        paint();
      });
      button.dataset.category = id;
      button.append(E("span","tab-count",money(count)));
      tabs.append(button);
    }
    search.oninput = () => { storySearch = search.value; paint(); };
    paint();
    const total = lib.totalScenes || episodes.length;
    const summary = D("story-summary", h("Choose an episode"),
      E("span", "", lib.scenes.length + " of " + total + " unlocked"));
    return [heading, D("story-library", summary,
      hint(lib.scenes.length === total ? "Reading here keeps your quest progress unchanged." :
        "Complete quests or right-click a locked episode to unlock it here. Reader unlocks leave quest progress unchanged."),
      episodes.length > 1 ? D("row apart", tabs, D("searchfield", icon("search"), search)) : null, grid)];
  }
  async function readStory(id, unlock=false) {
    // Re-entering from the launcher or navigation refreshes live progress.
    // Inside the reader, reuse the same filtered response when going back.
    if (id == null) libraryRequest = null;
    if (Number.isInteger(id)) main.replaceChildren(loading("Opening episode…"));
    const library = await localLibrary();
    const metadata = (unlock ? library.lockedScenes : library.scenes)?.find(s => s.id === id);
    if (!metadata) return storySelector(library);
    const lib = !unlock && metadata.lines ? library : await api(unlock ? "unlockStory" : "storyEpisode", {id});
    const episode = lib.scenes?.find(s => s.id === id);
    if (!episode?.lines?.length) throw Error("The selected episode is unavailable.");
    if (unlock) {
      library.lockedScenes = library.lockedScenes.filter(s => s.id !== id);
      library.scenes.push({...metadata,locked:false,lineCount:episode.lines.length});
    }
    const lines = episode.lines;
    let line = Math.min(storyLines.get(id) || 0, lines.length - 1);
    const {view,render} = await portraitStage(lib);
    const speaker = E("b"), text = E("p"), step = E("span");
    const box = D("novel-text",speaker,text);
    box.setAttribute("aria-live","polite");
    const prev = B("Back",()=>move(-1),"btn","back");
    const next = B("",()=>move(1),"btn primary");
    const progress = E("progress");
    const restart = iconButton("Restart episode","undo",()=>{ line=0; paint(); });
    function paint() {
      const current = lines[line], last = line === lines.length-1;
      storyLines.set(id, line);
      step.textContent = (line+1) + " / " + lines.length;
      progress.max = lines.length;
      progress.value = line+1;
      progress.setAttribute("aria-label","Dialogue " + step.textContent);
      prev.disabled = line === 0;
      next.replaceChildren(last ? "Finish" : "Next", icon("arrow"));
      speaker.textContent = current.speaker || episode.title;
      text.textContent = current.text;
      box.scrollTop = 0;
      render(current);
    }
    function move(delta) {
      if (line + delta < 0) return;
      if (line + delta >= lines.length) {
        storyLines.delete(id);
        return go("story","episodes");
      }
      line += delta;
      paint();
    }
    view.classList.add("novel-stage");
    view.append(box);
    view.onclick = () => move(1);
    view.tabIndex = 0;
    view.setAttribute("aria-label","Next line. Use left and right arrows to read.");
    view.onkeydown = e => {
      if (["Enter"," "].includes(e.key)) { e.preventDefault(); move(1); }
    };
    paint();
    return [club.surface ? null : title("Read story", B("Profile",()=>go("profile"),"btn","back")),
      D("novel",D("novel-chooser", B("Episodes",()=>go("story","episodes"),"btn","back"),
        E("b","story-reading-title",episode.title),restart),view,progress,
        D("novel-controls",prev,step,next))];
  }
  document.addEventListener("keydown", e => {
    if (!offline || screen !== "story" || dialog.open || e.altKey || e.ctrlKey ||
        !$("shade").hidden || e.target.closest("select, input, textarea")) return;
    const direction = {ArrowLeft:"first",ArrowRight:"last"}[e.key];
    if (direction) {
      e.preventDefault();
      main.querySelector(".novel-controls button:" + direction + "-child")?.click();
    }
  });
  let studioView, editorOpen=false;
  const sceneFields = {
    actor:["Character",-1,"profile"],outfit:["Outfit",1,"shirt"],pose:["Pose",3,"camera"],
    face:["Expression",null,"profile"],background:["Backdrop",5,"image"],prop:["Accessory",6,"gift"]
  };
  function itemBadge(rank) {
    return rank ? tag(rarityLabel(rank),"rarity rank-"+rank) : null;
  }
  // The preview owns the selection. The dock has no copy of the game save,
  // only the choices valid for the current character and card.
  function drawEditor(panel) {
    if (!panel) return;
    main.dataset.page="editor";
    document.body.dataset.page="editor";
    const change=(field,choice=0)=>api("changeScene",{field,choice});
    const {fields,values}=panel;
    const previous=club.panel;
    club.panel=panel;
    const current=main.querySelector(".scene-frame input");
    if (current && previous && panel.card===previous.card &&
        Object.keys(sceneFields).every(k=>values[k]===previous.values[k])) {
      current.max=panel.end;
      if (!current.matches(":active")) current.value=values.frame;
      current.oninput();
      return;
    }
    if (dialog.open) dialog.close();
    const header=D("scene-editor-heading",h("Scene editor",2),hint(panel.card ? "Previewing card #"+panel.card : "Preview only"));
    const form=D("scene-form");
    for (const [key,[title,kind,glyph]] of Object.entries(sceneFields)) {
      const list=fields[key], selected=list.find(item=>item.id===values[key]);
      function option(item) {
        return D("scene-choice",kind!=null && item.id ? art(kind,item.id,"sm") : icon(glyph),
          E("span","grow",item.name),itemBadge(item.rank));
      }
      function picker() {
        const choices=D("scene-list"), search=field("Search "+title.toLowerCase(),"search",80);
        function filter() {
          const term=search.value.toLowerCase().trim();
          choices.replaceChildren();
          for (const item of list) {
            if (term && ![item.name,item.id,item.rank ? rarityLabel(item.rank) : ""]
              .some(s=>String(s).toLowerCase().includes(term))) continue;
            const button=B(option(item),async()=>{
              await change(key,item.id);
              dialog.close();
            },"scene-option");
            button.dataset.choice=item.id;
            button.title=item.name;
            button.setAttribute("aria-pressed",selected===item);
            if (selected===item) button.append(icon("check"));
            choices.append(button);
          }
          if (!choices.childElementCount) choices.append(hint("Nothing matches this search."));
          watch(choices);
        }
        search.oninput=filter;
        show(title,list.length>8 ? D("searchfield",icon("search"),search) : null,choices);
        filter();
        if (list.length>8) {
          search.focus();
          choices.querySelector('[aria-pressed="true"]')?.scrollIntoView({block:"nearest"});
        }
      }
      const button=B(option(selected),picker,"scene-pick");
      button.append(icon("arrow"));
      button.dataset.field=key;
      button.title=selected.name;
      button.setAttribute("aria-label",title+" · "+selected.name);
      form.append(D("scene-field",E("b","",title),button));
      if (key==="pose") {
        const frame=field("Pose frame","range"), counter=E("span","frame-index");
        frame.min=0; frame.step=1; frame.max=panel.end; frame.value=values.frame;
        frame.oninput=()=>counter.textContent=frame.value+" / "+frame.max;
        frame.oninput();
        frame.onchange=()=>change("frame",Number(frame.value)).catch(fail);
        form.append(E("label","scene-frame",D("row apart","Pose frame",counter),frame));
      }
    }
    const reset=B(panel.card?"Restore card":"Reset scene",()=>change("restore"),"btn primary angle","undo");
    main.replaceChildren(header,form,reset);
    watch();
  }
  async function photoStudio(id, cardId) {
    if ((!offline && !club.personalCard) || !window.ClubScene)
      throw Error("Open 3D photo mode in the launcher.");
    const p=await api("profile");
    const card=cardId && p.cards?.find(c=>c.id===cardId), saved=card?.scene;
    if (cardId && !card) throw Error("This photo card is no longer available. Reload the collection.");
    const canvas=E("canvas","scene-canvas");
    canvas.tabIndex=0;
    canvas.setAttribute("aria-label","3D character. Drag to rotate, right-drag to pan, scroll to zoom.");
    const status=D("scene-status","Loading 3D scene…");
    const stage=D("scene-preview",canvas,status);
    if (card && Number.isFinite(saved?.camera_pos_x)) {
      stage.classList.add("card-frame");
      const crop=B("Full view",()=>{
        const framed=stage.classList.toggle("card-frame");
        crop.textContent=framed?"Full view":"Card frame";
      },"btn");
      stage.append(D("scene-crop",crop));
    }
    const none={id:0,name:"None"};
    const variants=(kind,selected)=>(p.equipment || []).filter(item=>
      item.kind===kind && (item.count>0 || item.id===selected));
    const actors=p.characters;
    const outfits=variants(1,card?.outfit), poses=variants(3,card?.pose);
    let fields, values, render, center, placement, end=0, serial=0;
    function selected(key) { return fields[key].find(a=>a.id===values[key]); }
    function wardrobe(actor,restore) {
      const old=selected("outfit"), lastPose=selected("pose");
      const pieces=outfits.filter(a=>a.characterId===actor);
      const options=poses.filter(a=>a.id<1000 || Math.floor(a.id/1000)===actor);
      const current=actors.find(a=>a.id===actor);
      const defaultPiece=pieces.find(a=>current?.outfit && (a.id===current.outfit || a.instance===current.outfit))
        || pieces.find(a=>a.starter) || pieces[0] || none;
      values.actor=actor;
      fields.outfit=[{...none,name:"None · Gym uniform",model:3,color:0},...pieces];
      fields.pose=[{...none,name:"None · Idle"},...options];
      if (restore) {
        values.outfit=card?.outfit || pieces.find(a=>a.starter)?.id || defaultPiece.id;
        values.pose=card?.pose || 0;
      } else {
        // IDs include the wearer. Preserve the same model and colour, then
        // the same motion (including another character's equivalent pose).
        const garment=old?.model && (pieces.find(a=>a.model===old.model && a.color===old.color) ||
          pieces.find(a=>a.model===old.model));
        values.outfit=old?.id ? (garment || defaultPiece).id : 0;
        const matching=lastPose?.id && (options.find(a=>a.id===lastPose.id) ||
          (lastPose.motion!=null && options.find(a=>a.motion===lastPose.motion)));
        values.pose=matching?.id || 0;
        if (!matching && lastPose?.id) values.frame=0;
      }
    }
    function defaults() {
      fields={actor:actors,outfit:[],pose:[],
        face:[{...none,name:"None · Neutral"},...Array.from({length:5},(_,i)=>({id:i+1,name:"Expression "+(i+1)}))],
        background:[none,...variants(5,card?.background)],prop:[none,...variants(6,card?.accessory)]};
      values={background:card ? card.background : 2,prop:card?.accessory || 0,
        face:saved ? 1+(saved.expression_motion || 0) : 0,frame:saved?.pose_play_time || 0};
      wardrobe(card?.characterId || actors.find(a=>a.id===Number(id))?.id || actors[0].id,true);
      for (const key of Object.keys(fields)) if (!selected(key)) values[key]=fields[key][0].id;
      placement=saved;
    }
    function state() {
      const options={};
      for (const [key,list] of Object.entries(fields))
        options[key]=list.map(a=>({id:a.id,name:label(a),rank:a.rarity||0}));
      return {card:card?.id||0,fields:options,values:{...values},end};
    }
    function animation(motion) {
      if (!motion) return "wait00";
      const code=["gs","gscp","gsup","os"][Math.floor(motion/1000)];
      return code + String(motion%1000).padStart(2,"0");
    }
    const caption=D("scene-caption");
    const toggle=B("",async()=>{
      editorOpen=(await api("editScene",state())).opened;
      button();
    },"btn primary angle");
    function button() {
      toggle.setAttribute("aria-expanded",editorOpen);
      toggle.replaceChildren(icon("edit"),editorOpen?"Hide editor":"Edit scene");
    }
    const reset=iconButton("Restore original scene","undo",()=>edit({field:"restore"}),"btn");
    function sync() {
      caption.replaceChildren(h(selected("actor").name,2));
      if (selected("outfit").rarity) caption.append(itemBadge(selected("outfit").rarity));
      if (card) caption.append(E("span","pill","Card #"+card.id));
      if (editorOpen) api("syncScene",state()).catch(fail);
    }
    async function paint(refit=false) {
      const request=++serial;
      status.textContent="Loading 3D scene…";
      status.hidden=false;
      try {
        if (!render) render=window.ClubScene.create(canvas,asset=>api("sceneAsset",{asset}));
        const access=selected("prop");
        const result=await render.load({actor:values.actor,outfit:selected("outfit"),
          pose:animation(selected("pose").motion),background:selected("background").model || 0,
          expression:values.face || 1,prop:access.model,
          frame:values.frame,scene:placement},refit);
        if (request!==serial || !result) return;
        end=Math.floor(result.end);
        values.frame=Math.min(values.frame,end);
        center=result.center;
        status.hidden=true;
      } catch(error) {
        if (request!==serial) return;
        status.replaceChildren(hint(error.message), B("Retry",()=>paint(true),"btn","refresh"));
      }
      sync();
    }
    function edit({field,choice}) {
      if (field==="restore") defaults();
      else if (field==="frame") values.frame=Math.min(end,choice);
      else {
        if(!fields[field]?.some(a=>a.id===choice)) return;
        if(field==="actor") wardrobe(choice,false);
        else {
          values[field]=choice;
          if(field==="pose") {values.frame=0;placement=null;}
        }
      }
      sync();
      paint(field==="restore" || field==="pose");
    }
    const zoomOut=B("−",()=>render?.zoom(.14),"btn"),zoomIn=B("+",()=>render?.zoom(-.14),"btn");
    zoomOut.setAttribute("aria-label","Zoom out");
    zoomIn.setAttribute("aria-label","Zoom in");
    stage.append(D("scene-camera",zoomOut,B("Center",()=>center?.(),"btn","camera"),zoomIn));
    defaults();
    button();
    const toolbar=D("scene-toolbar",caption,row(reset,offline ? toggle : null));
    const help=hint("Drag to rotate. Right-drag to pan. Scroll to zoom.");
    const footer=D("scene-help",help,card && !Number.isFinite(saved?.camera_pos_x) ?
      hint("Older card · Camera centered") : null);
    requestAnimationFrame(()=>{
      if (!canvas.isConnected) return;
      studioView={edit,button,dispose:()=>{serial++;render?.dispose();}};
      sync();
      paint(true);
    });
    return [toolbar,stage,footer];
  }

  async function profile(code, first) {
    const p = await api("profile", code ? { code } : {});
    return [
      offline ? title("Offline profile", refreshLocal(p)) : title("Profile", ...(p.mine ? [
        B("Edit profile", () => edit(p), "btn primary", "edit"),
        B("Privacy", () => go("privacy"), "btn", "privacy")] : [])),
      profileHero(p),
      tabs(p, first || (offline ? "characters" : "feed"), !offline),
    ];
  }
  function profileFeed(p) {
    const code = p.person.code, stream = D("stream"), status = D("profile-feed-status"), ticket = place;
    const panel = D("profile-feed",stream,status);
    let before;
    async function more() {
      status.replaceChildren(hint("Loading posts…"));
      try {
        const page = await api("feed", before ? {code,before} : {code});
        if (place !== ticket) return;
        // A launcher can connect to an older host that ignores the author filter.
        const own = page.events.filter(e => e.author.code === code);
        stream.append(...own.map(feedCard));
        if (panel.isConnected) watch(stream);
        before = page.events.at(-1)?.id;
        status.replaceChildren();
        if (page.more && before) status.append(B("Show more", more, "btn", "plus"));
        else if (!stream.childElementCount) status.append(D("profile-blank", icon("camera"),
          h(p.mine ? "Your first post" : "No shared posts yet",3),
          hint(p.mine ? "Share a photo from Card Details in the game. Rare pulls appear here too." :
            "Photos and rare pulls shared with you will appear here.")));
      } catch (error) {
        status.replaceChildren(hint(error.message), B("Retry",more,"btn","refresh"));
      }
    }
    more();
    return panel;
  }
  function photoCardsButton() {
    return B("My photo cards", () => go("gallery", "album"), "btn", "camera");
  }
  async function gallery(first) {
    const p = await api("profile");
    return [title("My gallery", offline ? refreshLocal(p) : null), photos(p, first)];
  }
  async function inventory() {
    const p = await api("profile");
    delete p.photos;
    for (const k of ["progress", "groups", "friends", "gallery"]) delete p[k];
    return [
      title("Collection", photoCardsButton(), ...(!offline ? [
        B("Trade", () => go("trade"), "btn", "trade"),
        B("Sell an item", () => go("sell"), "btn", "market")] : [])),
      tabs(p, "inventory"),
    ];
  }
  const types = { 1: "Outfits", 3: "Poses", 5: "Backdrops", 6: "Accessories" };
  function baseOutfit(id) {
    return suit && /^40[1-8]03301$/.test(id);
  }
  function label(a) {
    return a.kind === 1 && baseOutfit(a.id) ? "Base suit" : a.name || a.character || "#" + a.id;
  }
  function scene(a) {
    const line = D("artstrip");
    for (const [key, k] of [
      ["outfit", 1],
      ["pose", 3],
      ["background", 5],
      ["accessory", 6],
    ])
      if (a[key]) line.append(art(k, a[key], "sm"));
    return line;
  }
  function inspect(a, k, p) {
    const name = label(a);
    const info = D(
      "stack",
      D("artstrip", art(k, k === -1 ? a.characterId || a.id : a.id, "lg")),
      a.character ? row(tag(a.character)) : null,
      a.outfit ? scene(a) : null,
      a.description ? D("wrap", a.description) : null,
    );
    const fields = {
      level: "Level",
      xp: "EXP",
      skillLevel: "Skill",
      evolution: "Evolution",
      count: "Owned",
      affinity: "Affinity",
      rarity: "Rarity",
      outfit: "Outfit",
      pose: "Pose",
      accessory: "Accessory",
      background: "Backdrop",
      createdAt: "Created",
      id: "ID",
    };
    for (const [key, caption] of Object.entries(fields)) {
      let v = key === "outfit" && baseOutfit(a.outfit) ? "Base suit" : a[key + "Name"] || a[key];
      if (v == null || v === "" || (key === "createdAt" && !v)) continue;
      if (key === "createdAt") v = when(v);
      info.append(D("row apart", hint(caption), E("b", "", String(v))));
    }
    if (p?.mine && !offline && k >= 0 && a.kind === k && (a.count ?? 1) > 0) {
      info.append(B("Sell on Marketplace", () => go("sell", a.id, k), "btn primary", "market"));
    }
    if (host && p?.mine && k===-1 && a.id>0 && a.outfit && (offline ? a.scene : a.characterId))
      info.append(B("View in 3D",()=>go("studio",a.characterId,a.id),"btn primary","camera"));
    if (p && a.hasPhoto) {
      // The image and parameters are one saved shot. Never open a gallery picker here.
      info.firstElementChild.remove();
      const shot = B("", () => screen === "photo" ? fullPhoto(main.querySelector(".photo-stage img").src,name) :
        preview(p,a.id,name,"card"), "scene-shot");
      shot.setAttribute("aria-label", "View full photo");
      shot.dataset.photo = JSON.stringify({code:p.person.code, id:a.id, source:"card", thumbnail:false});
      shot.append(hint("Loading photo…"));
      show(name, D("scene-inspector", shot, info));
      return;
    }
    if (!a.scene && a.characterId && a.pose !== undefined && p?.mine)
      info.firstElementChild.after(hint("Only the scene settings are available for this card."));
    show(name, info);
  }
  function rarityLabel(rank) {
    return ["Unrated", "N", "R", "SR", "SSR"][rank] || "Rank " + rank;
  }
  function localPiece(tile, item, profile, repaint) {
    const name = label(item), outfit = item.kind === 1, common = item.kind === 0;
    async function save(count) {
      const current = modal.firstElementChild;
      const saved = await api("offlineInventory", {
        version: club.inventoryVersion, kind:item.kind, id:item.id, count,
      });
      item.count = saved.count;
      if (current === modal.firstElementChild) dialog.close();
      repaint();
      toast(name + (count ? " × " + money(count) : " removed") + " · Saved for next offline launch.");
    }
    if (profile.live) return tile;
    function open() {
      const slots = outfit ? 1000 - profile.equipment.reduce((n,a) => a.kind === 1 ? n + a.count : n, 0) : 0;
      const max = outfit ? Math.min(99, slots + item.count) : 999999999;
      const quantity = (common || outfit) && max > 0 ? exchangeAmount("quantity",max,item.count || 1,true) : null;
      const details = iconButton("View details","info",()=>inspect(item,item.kind,profile),"btn mini");
      const summary = D("piece-title",art(item.kind,item.id,"lg"),D("grow",
        row(h(name,3),itemBadge(item.rarity)),
        hint([item.character || types[item.kind],"#"+item.id].filter(Boolean).join(" · "))),details);
      const status = D("row apart",E("b","",item.count ? "Owned × "+money(item.count) : "Locked"),
        outfit ? hint(money(slots)+" free outfit slots") : null);
      const remove = item.count && !item.starter ? B("Remove",() => confirm(
        "Remove " + name + "?", "Remove all " + money(item.count) + " from your offline save? " +
        "Existing cards stay intact. Use Show locked to restore it.",
        "Remove", () => save(0), "remove"),"btn remove","trash") : null;
      const apply = !item.count || quantity ? B(item.count ? "Save quantity" : common ? "Add" : "Unlock",
        async (event,button) => {
          const count=quantity ? quantity.quantity() : 1;
          if (!count) return;
          button.disabled=true;
          try { await save(count); } finally { button.disabled=false; }
        },"btn primary angle",item.count ? "check" : "plus") : null;
      if (quantity) {
        const input = quantity.node.querySelector("input");
        quantity.listen(() => { apply.disabled = !quantity.quantity() || quantity.quantity()===item.count; });
        input.oninput();
        input.onkeydown = e => { if (e.key === "Enter") apply.click(); };
      } else if (apply && max < 1) apply.disabled = true;
      const note = max < 1 ? "All outfit slots are full. Remove another copy first." :
        item.starter ? "Keep at least one starter piece for the tutorial and first photo." :
        "Changes take effect on your next offline launch.";
      show("Edit collection",D("piece-editor",summary,status,
        quantity ? D("piece-quantity",D("row apart",E("b","","Quantity"),hint("Max "+money(max))),quantity.node) : null,
        hint(note),D("piece-actions",remove,D("grow"),B("Cancel",()=>dialog.close()),apply)));
    }
    const piece = D("collection-piece", tile);
    tile.onclick=open;
    tile.setAttribute("aria-haspopup","dialog");
    piece.oncontextmenu = e => { e.preventDefault(); open(); };
    tile.onkeydown = e => {
      if (e.key==="ContextMenu" || (e.shiftKey && e.key==="F10")) { e.preventDefault(); open(); }
    };
    return piece;
  }
  function collection(scope, data, profile) {
    const el = stack(),
      search = field("Find by name or ID", "search", 60),
      categories = D("categories");
    let category = 0;
    const ranks = new Set(data.map(a => a.rarity ?? 0));
    const rarity = pick("Rarity", { all: "All rarities" }, "all");
    for (const rank of [...ranks].sort((a,b) => b-a)) {
      const o = E("option", "", rarityLabel(rank));
      o.value = String(rank);
      rarity.append(o);
    }
    rarity.hidden = !ranks.size || (ranks.size === 1 && ranks.has(0));
    if (scope === "equipment") {
      for (const [k, text, glyph] of [[0,"All","grid"],[1,"Outfits","shirt"],[3,"Poses","camera"],
        [5,"Backgrounds","image"],[6,"Accessories","gift"]]) {
        const button = B(text, () => {
          category = k;
          for (const b of categories.children) {
            b.classList.toggle("on", b === button);
            b.setAttribute("aria-pressed", b === button);
          }
          paint();
        }, k ? "btn" : "btn on", glyph);
        button.setAttribute("aria-pressed", !k);
        categories.append(button);
      }
    }
    const order = pick("Sort by", {
      game: "Game order",
      name: "Name",
      value: scope === "inventory" || offline && scope === "equipment" ? "Quantity" : "Highest level",
    });
    const editable = offline && profile?.mine && profile.inventoryVersion &&
      (scope === "equipment" || scope === "inventory");
    const ownership = editable ? pick("Ownership", {
      owned: "Owned only", all: "Show locked", missing: "Locked only",
    }, "owned") : null;
    const grid = D("grid"),
      result = hint(""),
      more = B("Show more", () => paint(false));
    const paint = (reset = true) => {
      if (reset) grid.replaceChildren();
      const term = search.value.toLowerCase().trim();
      const rows = data.filter(
        (a) =>
          (!ownership || ownership.value === "all" || (ownership.value === "owned") === (a.count > 0)) &&
          (!category || a.kind === category) &&
          (rarity.value === "all" || String(a.rarity ?? 0) === rarity.value) &&
          [a.name, label(a), a.id, a.character, a.description].some((v) =>
            String(v || "")
              .toLowerCase()
              .includes(term),
          ),
      );
      if (order.value === "name") rows.sort((a, b) => label(a).localeCompare(label(b)));
      else if (order.value === "value")
        rows.sort((a, b) => (b.count ?? b.level ?? 0) - (a.count ?? a.level ?? 0));
      const n = grid.childElementCount;
      const refreshPieces = () => {
        const shown = grid.childElementCount;
        paint();
        while (grid.childElementCount < shown && !more.hidden) paint(false);
      };
      for (const a of rows.slice(n, n + 48)) {
        const k = scope === "cards" || scope === "characters" || scope === "gallery" ? -1 : a.kind;
        const btn = B("", () => offline && scope === "characters" ? go("studio", a.id) : inspect(a, k, profile), "tile");
        const visual =
          a.hasPhoto && profile
            ? photoBox(profile.person, a.id, "card")
            : art(k, k === -1 ? a.characterId || a.id : a.id);
        if (scope === "characters") {
          btn.dataset.theme = themes[(a.id + 1) % themes.length];
          btn.append(
            visual,
            D("character", E("b", "", a.name), hint("Lv. " + money(a.level))),
            icon("arrow"),
          );
          btn.title = "Affinity " + money(a.affinity);
          grid.append(btn);
          continue;
        }
        btn.append(visual, E("b", "", label(a)), hint(a.character || types[k] || "#" + a.id));
        if (a.rarity) btn.append(tag(rarityLabel(a.rarity), "rarity rank-" + a.rarity));
        if (editable && a.count === 0) {
          btn.classList.add("locked");
          btn.append(tag("Locked"));
        } else if (a.count != null) btn.append(tag("× " + money(a.count)));
        else if (a.level != null)
          btn.append(
            tag((a.leader ? "Leader  ·  " : "") + "Lv. " + a.level),
          );
        else if (a.outfitName && a.outfitName !== label(a)) btn.append(tag(a.outfitName));
        grid.append(editable ? localPiece(btn, a, profile, refreshPieces) : btn);
      }
      more.hidden = grid.childElementCount >= rows.length;
      result.textContent = rows.length ? money(rows.length) + " results" :
        ownership?.value === "missing" ? "No locked items match." : "No matches.";
      watch(grid);
    };
    search.className = "grow";
    search.oninput = () => paint();
    order.onchange = () => paint();
    rarity.onchange = () => paint();
    el.append(D(ownership ? "filters wardrobe-filters" : "filters",
      D("searchfield", icon("search"), search), result, rarity, order, ownership));
    if (ownership) {
      ownership.onchange = () => paint();
      el.append(D("row apart", hint(profile.live
        ? "Close offline play before saving changes."
        : "Click or right-click a piece to edit it. Changes apply on your next offline launch.")));
    }
    if (categories.childElementCount) el.append(categories);
    el.append(grid, more);
    paint();
    return el;
  }
  function photoBox(person, id, source = "game") {
    const box = D("photo", "…");
    box.dataset.photo = JSON.stringify({ code: person.code, id, source, thumbnail: true });
    return box;
  }
  function dateLabel(seconds) {
    return seconds ? new Date(seconds * 1000).toLocaleDateString("en-GB",{month:"short",day:"numeric",year:"numeric"}) : "";
  }
  function relativeTime(seconds) {
    const age = Math.max(0, Date.now()/1000-seconds);
    const time = E("time","",age < 60 ? "Just now" : age < 3600 ? Math.floor(age/60)+"m ago" :
      age < 86400 ? Math.floor(age/3600)+"h ago" : age < 604800 ? Math.floor(age/86400)+"d ago" : dateLabel(seconds));
    time.dateTime = new Date(seconds * 1000).toISOString();
    time.title = when(seconds);
    return time;
  }
  function fullPhoto(uri, name) {
    const img = E("img");
    img.src = uri;
    img.alt = name;
    show(name, img);
    dialog.classList.add("cinema");
  }
  let photoReturn = null;
  async function preview(p, id, caption, source = "game") {
    if (source === "card" && p.mine) {
      const cards = albumRows(p);
      const index = cards.findIndex(c => c.id === id);
      if (index >= 0) return viewCard(p, cards, index);
    }
    if (offline) return fullPhoto(await loadPhoto({code:p.person.code,id,source}), caption || "Photo");
    if (source === "card") {
      const match = p.photos?.find(pic => pic.card === id);
      if (!match) return fullPhoto(await loadPhoto({code:p.person.code,id,source}), caption);
      id = match.id;
    }
    await openPhoto(id);
  }
  async function openPhoto(id, focusComment = false) {
    if (draft && !window.confirm("Discard your unsaved changes?")) return;
    draft = false;
    if (screen !== "photo") {
      photoReturn = {screen,args:lastArgs,y:window.scrollY};
      if (!host) {
        history.replaceState({clubReturn:photoReturn}, "", location.href);
        history.pushState({fromClub:true}, "", location.pathname+"#photo/"+id);
      }
    }
    await go("photo",id);
    if (focusComment) main.querySelector(".write input")?.focus();
  }
  function photoMenu(pic, profile, entry) {
    const id = pic.id;
    return actionMenu("Photo options", async () => {
      const mine = profile?.mine ?? entry?.mine;
      const p = profile || (mine ? await api("profile") : null);
      const card = entry?.card || p?.cards?.find(c => c.photoId === id || c.id === pic.card);
      const items = [];
      if (card) items.push(["Card details","gallery",()=>inspect(card,-1,p || {person:entry.author})]);
      if (!host) items.push(["Copy photo link","link", async () => {
        await copyText(location.origin+location.pathname+"#photo/"+id);
        toast("Photo link copied. Gallery privacy still applies.");
      }]);
      items.push(["View full size","expand",async () => {
        const uri = await loadPhoto({code:(p?.person || entry.author).code,id});
        fullPhoto(uri, card?.name || pic.caption || "Photo");
      }]);
      if (mine) {
        for (const [key,name,glyph] of [["avatar","profile picture","profile"],["wallpaper","cover","image"]]) {
          const used = p.page[key+"Id"] === id;
          items.push([(used ? "Crop " : "Set as ")+name,glyph,()=>cropPhoto(p,key,id)]);
          if (used) items.push(["Remove "+name,"close",()=>saveCrop(p,key)]);
        }
        items.push(["Pin to page","pin",()=>edit(p,id)]);
        if (entry?.listed) items.push(["Remove from feed","feed",()=>hideEvent(entry,()=>go("photo",id))]);
        items.push(["Delete photo","trash",()=>confirm("Delete this photo?",
          "This removes the photo from your gallery, pinboard and feed, including its likes and comments. Your in-game card will stay in your collection.",
          "Delete",async () => {await api("deletePhoto",{id}); await welcome(); await go("gallery");}, "remove"),"remove"]);
      }
      return items;
    });
  }
  async function photoPage(id) {
    const entry = await api("photo",{id});
    const who = entry.author, card = entry.card;
    const caption = card?.name || (entry.caption !== "Photo card" ? entry.caption : null) || "Photo #"+id;
    const back = B("Back",async () => {
      if (!host && history.state?.fromClub) return history.back();
      if (photoReturn) {
        const saved = photoReturn;
        await go(saved.screen,...saved.args);
        window.scrollTo(0,saved.y);
      } else if (entry.mine) await go("gallery");
      else await go("profile",who.code,"gallery");
    },"btn link","back");
    const uri = await loadPhoto({code:who.code,id});
    const imageView = B("",()=>fullPhoto(uri,caption),"photo-stage");
    imageView.setAttribute("aria-label","View full photo");
    image(imageView,uri);
    imageView.firstChild.alt = caption;
    imageView.style.setProperty("--shot","url("+uri+")");
    imageView.append(D("expand-shot",icon("expand")));
    const header = D("shot-header", avatar(who),
      D("grow",profileLink(who),D("shot-time",relativeTime(entry.time))),
      photoMenu({id,caption},null,entry));
    const meta = D("shot-title",h(caption,1));
    if (card) {
      const line = B("",()=>inspect(card,-1,{person:who,mine:entry.mine}),"shot-card");
      line.append(art(-1,card.characterId,"sm"),D("grow",E("b","",card.character||"Card details"),
        hint([card.outfitName,card.level ? "Lv. "+card.level : ""].filter(Boolean).join(" · "))),icon("arrow"));
      meta.append(line);
    }
    if (entry.mine && !entry.listed) meta.append(hint("Hidden from Feed. People who can see your gallery can still view this photo."));
    return [D("shot-nav",back,B("View profile",()=>go("profile",who.code,"gallery"),"btn link","profile")),
      D("photo-page",imageView,D("photo-info",header,meta,conversation(entry,true)))];
  }
  // An authenticated album uses the current card UID and scene signature.
  // Neither Share exports nor unassigned negative offline cache slots identify a card.
  function albumRows(p) {
    if (!p.mine) return [];
    const ids = p.photoCards && new Set(p.photoCards);
    return (p.cards?.length ? p.cards : p.gallery || [])
      .filter(c => c.id > 0 && c.hasPhoto && (!ids || ids.has(c.id)));
  }
  // Older compatible servers expose verified images only through source=card.
  const albumSource = p => p.photoCards ? "album" : "card";

  function viewCard(p, cards, index) {
    const stage = D("album-stage"), details = D("album-caption"), count = E("b");
    const prev = iconButton("Previous card", "back", () => move(-1));
    const next = iconButton("Next card", "arrow", () => move(1));
    prev.disabled = next.disabled = cards.length === 1;
    count.setAttribute("aria-live", "polite");
    const nav = D("album-nav", prev, count, next);
    if (host && p.mine) nav.prepend(B("View in 3D",()=>{
      const card=cards[index];
      return go("studio",card.characterId,card.id);
    },"btn primary","camera"));
    show("My photo cards", stage, D("album-footer", details, nav));
    let loading = false;
    function move(step) {
      index = (index + step + cards.length) % cards.length;
      const card = cards[index];
      count.textContent = (index + 1) + " / " + cards.length;
      details.replaceChildren(E("b", "", card.name || "Card #" + card.id),
        hint([card.character, card.poseName, dateLabel(card.createdAt)].filter(Boolean).join(" · ")));
      stage.replaceChildren(hint("Loading photo…"));
      if (!loading) read();
    }
    // Holding down an arrow only queues the last requested card behind the active read.
    async function read() {
      loading = true;
      const card = cards[index];
      try {
        const uri = await loadPhoto({code:p.person.code, id:card.id, source:albumSource(p)});
        if (cards[index] !== card || !stage.isConnected || !dialog.open) return;
        const zoom = B("", () => {
          const expanded = zoom.classList.toggle("zoomed");
          zoom.setAttribute("aria-pressed", expanded);
          stage.scrollTo((stage.scrollWidth - stage.clientWidth)/2, (stage.scrollHeight - stage.clientHeight)/2);
        }, "album-zoom");
        zoom.setAttribute("aria-label", "Zoom photo");
        zoom.setAttribute("aria-pressed", "false");
        image(zoom, uri);
        zoom.firstChild.alt = card.name || "Card #" + card.id;
        stage.replaceChildren(zoom);
        stage.scrollTo(0,0);
      } catch (e) {
        if (cards[index] === card && stage.isConnected)
          stage.replaceChildren(D("stack", hint(e.message), B("Retry", () => move(0), "btn", "refresh")));
      } finally {
        loading = false;
        if (cards[index] !== card && stage.isConnected && dialog.open) read();
      }
    }
    move(0);
  }

  function cardAlbum(p, cards) {
    const grid = D("photo-grid album-grid");
    const order = pick("Card order", {new:"Newest first",old:"Oldest first",name:"Name"});
    const names = Object.fromEntries(cards.filter(c => c.character).map(c => [c.characterId, c.character]));
    const character = pick("Character", {all:"All characters", ...names}, "all");
    function paint() {
      const selected = cards.filter(c => character.value === "all" || String(c.characterId) === character.value);
      if (order.value === "old") selected.reverse();
      if (order.value === "name") selected.sort((a,b) => label(a).localeCompare(label(b)));
      grid.replaceChildren();
      selected.forEach((card, index) => {
        const caption = card.name || "Card #" + card.id;
        const open = B("", () => viewCard(p, selected, index), "photo photo-open");
        open.setAttribute("aria-label", "View card · " + caption);
        open.append(photoBox(p.person, card.id, albumSource(p)));
        grid.append(E("article", "photo-tile", open,
          D("photo-meta", D("grow", E("strong", "", caption),
            hint([card.character, dateLabel(card.createdAt)].filter(Boolean).join(" · "))),
            host && p.mine && (!offline || card.scene) ? B("3D",()=>go("studio",card.characterId,card.id),"btn","camera") : null)));
      });
      if (grid.isConnected) watch(grid);
    }
    order.onchange = character.onchange = paint;
    paint();
    const filters = row(Object.keys(names).length > 1 ? character : null, cards.length > 1 ? order : null,
      offline ? null : iconButton("Refresh cards", "refresh", () => go("gallery", "album")));
    const summary = D("gallery-summary", E("b", "", money(cards.length) + (cards.length === 1 ? " card" : " cards")),
      hint(offline ? "From this offline save" : "From your collection"));
    return D("gallery-body", D("row apart", summary, filters), cards.length ? grid :
      D("gallery-empty", icon("camera"), h("No photo cards yet"),
        hint(offline ? "Photos saved with your offline cards appear here." :
          "Photos appear here when the game saves a card with a matching image.")));
  }

  function photos(p, first) {
    const view = D("gallery-view");
    const cards = albumRows(p);
    const images = p.photos || [];
    const scenes = (p.gallery || []).filter(a=>!a.hasPhoto);
    const tabs = D("chips"), body = D("gallery-body");
    const galleryGrid = D("photo-grid");
    const visibility = p.mine && !offline ? B(access[p.page.privacy.gallery],()=>go("privacy"),"btn link",
      p.page.privacy.gallery==="public"?"world":"privacy") : null;
    const order = pick("Photo order",{new:"Newest first",old:"Oldest first",likes:"Most liked"});
    const sort = () => {
      const items = [...images];
      if (order.value==="old") items.reverse();
      if (order.value==="likes") items.sort((a,b)=>(b.likes||0)-(a.likes||0));
      galleryGrid.replaceChildren();
      for (const pic of items) {
        const card = p.cards?.find(c => c.id===pic.card || c.photoId===pic.id);
        const title = card?.name || pic.name || (pic.caption!=="Photo card" && pic.caption) || "Photo #"+pic.id;
        const open = B("",()=>preview(p,pic.id,title),"photo photo-open");
        open.setAttribute("aria-label","Open "+title);
        open.append(photoBox(p.person,pic.id));
        const meta = D("photo-meta",D("grow",E("strong","",title),hint(dateLabel(pic.created||pic.createdAt) || card?.character || "")),
          photoMenu(pic,p));
        const social = pic.event ? D("photo-actions",reactionButton(pic,"react",{event:pic.event}),
          B(money(pic.count),()=>openPhoto(pic.id,true),"like","chat")) : null;
        if (social) social.lastElementChild.setAttribute("aria-label","Comments · "+pic.count);
        galleryGrid.append(E("article","photo-tile",open,meta,social));
      }
      watch(galleryGrid);
    };
    order.onchange=sort;
    function select(key) {
      for (const btn of tabs.children) {
        btn.classList.toggle("on",btn.dataset.tab===key);
        btn.setAttribute("aria-pressed",btn.dataset.tab===key);
      }
      if (key==="album") {
        body.replaceChildren(cardAlbum(p, cards));
      } else if (key==="photos") {
        sort();
        const actions = D("row", visibility, images.length>1&&!offline ? order : null,
          p.mine&&!offline ? iconButton("Refresh gallery","refresh",()=>go("gallery","photos")) : null);
        const summary = p.mine && !offline ? D("gallery-summary",
          E("b","",images.length+" / 60 saved"),hint("In-game photos save automatically.")) :
          hint(money(images.length)+(images.length===1?" photo":" photos"));
        body.replaceChildren(D("row apart",summary,actions),images.length?galleryGrid:
          D("gallery-empty",icon("camera"),h("No photos yet"),hint(p.mine && !offline ?
            "Open Card Details in the game and use Share to add a photo to your gallery." : "Saved photos will appear here.")));
      } else {
        body.replaceChildren(hint("These scenes have camera settings and equipment saved, but no image yet."),
          collection("gallery",scenes,p));
      }
      watch(body);
    }
    const options = [];
    if (p.mine) options.push(["album","My photo cards",cards.length,"camera"]);
    if (!offline) options.push(["photos",p.mine?"Gallery photos":"Photos",images.length,"gallery"]);
    if (scenes.length) options.push(["scenes","Saved scenes",scenes.length,"layers"]);
    for (const [key,name,count,glyph] of options) {
      const b=B(name,()=>select(key),"",glyph);
      b.dataset.tab=key;
      b.append(E("span","tab-count",money(count)));
      tabs.append(b);
    }
    view.append(tabs,body);
    select(options.some(o=>o[0]===first) ? first : p.mine && (cards.length || offline) ? "album" : "photos");
    return view;
  }
  // Preserve the saved 1.62:1 board's height and free-space coordinates
  // when moving a pin to a 3:1 canvas above the identity strip.
  const pinWidth = size => size * 1.62 / 3;
  function layout(box, item) {
    const width = pinWidth(item.size), height = 3 * width / (item.kind === "photo" ? 1 : 1.18);
    box.style.width = width + "%";
    box.style.left = ((100 - width) * item.x) / 1000 + "%";
    box.style.top = ((100 - height) * item.y) / 1000 + "%";
    box.style.transform = "rotate(" + item.tilt + "deg)";
    box.style.setProperty("--paper", colors[item.color] || colors.lilac);
    if (item.kind === "stamp") box.style.fontSize = width * .52 + "cqw";
    if (item.kind === "note") {
      const length = Array.from(item.text).reduce((n,c) => n + (c.charCodeAt(0)>255 ? 1.65 : 1),0);
      box.style.fontSize = width / Math.max(9, Math.sqrt(length * 1.95)) + "cqw";
      box.style.padding = width * .09 + "cqw";
    }
  }
  function arrangeBoard(pieces) {
    const count = pieces.length, cols = Math.min(count, Math.ceil(Math.sqrt(count * 3)));
    if (!cols) return;
    const rows = Math.ceil(count / cols), cell = Math.min(94 / cols, 31 / rows);
    pieces.forEach((s, i) => {
      const size = Math.min(s.kind === "stamp" ? 24 : 44, Math.max(12, Math.floor(cell * .92 * 3 / 1.62)));
      const width = pinWidth(size), height = width * 3 / (s.kind === "photo" ? 1 : 1.18);
      const r = Math.floor(i / cols), c = i % cols;
      const centerX = 50 + (c - (Math.min(cols, count - r * cols) - 1) / 2) * cell;
      const centerY = 50 + (r - (rows - 1) / 2) * cell * 3;
      Object.assign(s, {size, tilt:0,
        x:Math.round((centerX-width/2)*1000/(100-width)), y:Math.round((centerY-height/2)*1000/(100-height))});
    });
  }
  function board(page, p, select, checkpoint) {
    const area = D(select ? "pinboard" : "pinboard published");
    page.stickers.forEach((s, i) => {
      const symbol = s.kind === "stamp" && s.text.startsWith("@") ? s.text.slice(1) : "";
      const n = s.kind === "photo" ? photoBox(p, s.id) :
        D(s.kind, symbol && (Object.hasOwn(paths,symbol) || Object.hasOwn(glyphs,symbol))
          ? icon(symbol) : E("span","",s.text));
      if (!select && s.kind === "note") {
        n.tabIndex = 0;
        n.role = "button";
        n.onclick = () => show("Note by " + p.name, D("wrap",s.text));
        n.onkeydown = e => { if (["Enter"," "].includes(e.key)) { e.preventDefault(); n.click(); } };
      }
      n.classList.add("piece");
      layout(n, s);
      area.append(n);
      if (select) {
        n.tabIndex = 0;
        n.setAttribute("role", "button");
        n.setAttribute("aria-label", "Move " + s.kind + " " + (i + 1));
        n.onpointerdown = (e) => {
          e.preventDefault();
          select(i, n);
          n.setPointerCapture(e.pointerId);
          let moving = false;
          const x = e.clientX,
            y = e.clientY,
            startX = s.x,
            startY = s.y;
          n.onpointermove = (move) => {
            if (!n.hasPointerCapture(e.pointerId)) return;
            if (!moving) checkpoint();
            moving = true;
            s.x = Math.max(
              0,
              Math.min(
                1000,
                Math.round(
                  startX + ((move.clientX - x) * 1000) / Math.max(1, area.clientWidth - n.offsetWidth),
                ),
              ),
            );
            s.y = Math.max(
              0,
              Math.min(
                1000,
                Math.round(
                  startY + ((move.clientY - y) * 1000) / Math.max(1, area.clientHeight - n.offsetHeight),
                ),
              ),
            );
            layout(n, s);
          };
        };
        n.onfocus = () => select(i, n);
        n.onkeydown = (e) => {
          const d = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowDown: [0, 10], ArrowUp: [0, -10] }[
            e.key
          ];
          if (!d) return;
          e.preventDefault();
          if (!e.repeat) checkpoint();
          s.x = Math.max(0, Math.min(1000, s.x + d[0]));
          s.y = Math.max(0, Math.min(1000, s.y + d[1]));
          layout(n, s);
        };
      } else if (s.kind === "photo") {
        n.tabIndex = 0;
        n.role = "button";
        n.style.cursor = "pointer";
        n.onclick = () => openPhoto(s.id).catch(fail);
        n.setAttribute("aria-label","Open pinned photo");
        n.onkeydown = (e) => {
          if (["Enter"," "].includes(e.key)) { e.preventDefault(); n.click(); }
        };
      }
    });
    return area;
  }
  function palette(chosen, select) {
    const bar = row();
    for (const theme of themes) {
      const b = B(
        theme.charAt(0).toUpperCase() + theme.slice(1),
        () => {
          bar.querySelector(".on")?.classList.remove("on");
          b.classList.add("on");
          select(theme);
        },
        "swatch" + (chosen === theme ? " on" : ""),
      );
      b.dataset.theme = theme;
      bar.append(b);
    }
    return bar;
  }
  function edit(p, photoId) {
    const page = structuredClone(p.page), bio = E("textarea"), length = E("small");
    const stage = D("board-stage"), tools = D("pin-inspector"), buttons = D("pin-toolbar");
    const layers = D("pin-layers"), count = E("small"), undoStack = [], redoStack = [];
    const undo = iconButton("Undo pinboard change","undo",() => restore(undoStack,redoStack));
    const redo = iconButton("Redo pinboard change","redo",() => restore(redoStack,undoStack));
    const arrange = B("Arrange", () => { checkpoint(); arrangeBoard(page.stickers); repaint(); }, "btn", "grid");
    const palette = D("cover-palette");
    let active;
    function snapshot() {
      const {stickers,theme,avatarId,avatarCrop,wallpaperId,wallpaperCrop} = page;
      return structuredClone({stickers,theme,avatarId,avatarCrop,wallpaperId,wallpaperCrop});
    }
    function sync() {
      undo.disabled = !undoStack.length;
      redo.disabled = !redoStack.length;
      arrange.disabled = !page.stickers.length;
      count.textContent = page.stickers.length + " / 24";
      for (const swatch of palette.children)
        swatch.setAttribute("aria-pressed",swatch.dataset.theme === page.theme);
    }
    function checkpoint() {
      const state = snapshot();
      if (JSON.stringify(undoStack.at(-1)) === JSON.stringify(state)) return;
      undoStack.push(state);
      if (undoStack.length > 50) undoStack.shift();
      redoStack.length = 0;
      sync();
    }
    function restore(from,to) {
      if (!from.length) return;
      to.push(snapshot());
      Object.assign(page,from.pop());
      repaint();
    }
    function onCrop(key,id,area) {
      checkpoint();
      page[key+"Id"] = id;
      page[key+"Crop"] = area;
      dialog.close();
      repaint(active);
    }
    function repaint(index) {
      const hero = profileHero({...p,page}, {select, checkpoint, onCrop});
      stage.replaceChildren(hero);
      const pieces = hero.querySelectorAll(".piece");
      if (!pieces.length) hero.querySelector(".pinboard").append(
        B("Add your first pin", pickPin, "first-pin", "plus"));
      active = undefined;
      tools.replaceChildren();
      layers.replaceChildren();
      page.stickers.forEach((s,i) => {
        const b = B("", () => pieces[i].focus({preventScroll:true}), "pin-layer");
        const label = s.kind === "note" ? s.text : s.kind === "photo" ? "Photo" : "Sticker";
        b.title = label;
        b.setAttribute("aria-label","Select " + s.kind + " " + (i+1));
        b.append(s.kind === "photo" ? photoBox(p.person,s.id) : s.kind === "note" ?
          E("span","",s.text) : s.text.startsWith("@") ? icon(s.text.slice(1)) : s.text);
        b.style.setProperty("--paper", colors[s.color]);
        layers.append(b);
      });
      if (index != null && page.stickers[index]) select(index,pieces[index]);
      sync();
      watch(stage);
      watch(layers);
    }
    function select(i,el) {
      active = i;
      const s = page.stickers[i];
      stage.querySelector(".selected")?.classList.remove("selected");
      el.classList.add("selected");
      [...layers.children].forEach((b,j) => b.setAttribute("aria-pressed",j===i));
      function slider(key,name,min,max,unit) {
        const input = field(name,"range"), output = E("output","",""+s[key]+unit);
        Object.assign(input,{min,max,value:s[key]});
        let moving = false;
        input.oninput = () => {
          if (!moving) checkpoint();
          moving = true;
          s[key] = Number(input.value);
          output.value = s[key]+unit;
          layout(el,s);
        };
        input.onchange = () => { moving = false; };
        return E("label","pin-slider",name,output,input);
      }
      const actions = row();
      if (s.kind === "note") {
        actions.append(B("Edit", () => note(s,i),"btn mini","edit"),
          B("Color", () => {
            checkpoint();
            const keys = Object.keys(colors);
            s.color = keys[(keys.indexOf(s.color)+1)%keys.length];
            layout(el,s);
            layers.children[i].style.setProperty("--paper",colors[s.color]);
          },"btn mini"));
      }
      const front = iconButton("Bring to front","layers",() => {
        checkpoint();
        page.stickers.splice(i,1);
        page.stickers.push(s);
        repaint(page.stickers.length-1);
      });
      front.disabled = i === page.stickers.length-1;
      actions.append(front,iconButton("Remove pin","trash",() => {
        checkpoint();
        page.stickers.splice(i,1);
        repaint();
      },"icon-button remove"));
      tools.replaceChildren(slider("size","Size",12,48,"%"),slider("tilt","Rotation",-15,15,"°"),actions);
    }
    function add(item) {
      if (page.stickers.length >= 24) throw Error("Your pinboard already has 24 pins.");
      checkpoint();
      const n = page.stickers.length;
      page.stickers.push({x:[500,130,870,320,680][n%5],y:[460,160,770][n%3],
        size:item.kind === "stamp" ? 22 : 36,tilt:0,color:"cream",...item});
      dialog.close();
      repaint(n);
    }
    function note(s,i) {
      const text = E("textarea");
      text.maxLength = 160;
      text.value = s?.text || "";
      text.placeholder = "Type a message";
      text.setAttribute("aria-label","Note text");
      show("Pinboard note",text,B("Pin note",() => {
        if (!text.value.trim()) throw Error("Write a message first.");
        if (!s) return add({kind:"note",text:text.value.trim()});
        checkpoint();
        s.text = text.value.trim();
        dialog.close();
        repaint(i);
      },"btn primary","pin"));
      text.focus();
    }
    function pickPin() {
      if (!p.photos?.length) return show("Add a pin",hint("Share a photo from Card Details to add it here."),
        row(B("Add note",()=>note(),"btn","note"),B("Sticker",stickers,"btn","spark")));
      const grid = D("gallery");
      for (const a of p.photos) {
        const b = B("",() => add({kind:"photo",id:a.id}),"photo");
        b.setAttribute("aria-label",a.caption || "Game photo " + a.id);
        b.append(photoBox(p.person,a.id));
        grid.append(b);
      }
      show("Choose a photo",grid);
    }
    function stickers() {
      show("Stickers",D("stamp-picker",
        ...["star","spark","camera","gems","image","gift","gacha","pin","shirt","chat"].map(name =>
          iconButton(name,name,()=>add({kind:"stamp",text:"@"+name}))),
        ...["♥","★","🎀","🌸","🎵","💎","👑","💌","⭐","🐾","🍓","🌙","✨","🎮"].map(t =>
          B(t,()=>add({kind:"stamp",text:t}),"icon-button"))));
    }
    buttons.append(B("Pin photo",pickPin,"btn","pin"),B("Add note",()=>note(),"btn","note"),
      B("Sticker",stickers,"btn","spark"),arrange,D("pin-history",undo,redo));
    const save = B("Save page",async () => {
      save.disabled = true;
      try {
        await api("edit",page);
        draft = false;
        await welcome();
        await go("profile");
        toast("Profile saved.");
      } finally { save.disabled = false; }
    },"btn primary","check");
    for (const theme of themes) {
      const b = B(theme[0].toUpperCase()+theme.slice(1),() => {
        if (page.theme === theme) return;
        checkpoint();
        page.theme = theme;
        stage.querySelector(".banner").dataset.theme = theme;
        sync();
      },"cover-choice");
      b.dataset.theme = theme;
      b.prepend(E("span","cover-sample",icon("check")));
      palette.append(b);
    }
    bio.value = page.bio;
    bio.maxLength = 200;
    bio.placeholder = "Write a short public introduction…";
    bio.setAttribute("aria-label","Public introduction");
    bio.oninput = () => {
      page.bio = bio.value;
      length.textContent = bio.value.length + " / 200";
      stage.querySelector(".bio").textContent = bio.value;
    };
    draft = true;
    const visibility = D("pin-access",icon("privacy"),
      E("span","","Pinboard · " + access[page.privacy.wall]), E("span","","Photos · " + access[page.privacy.gallery]));
    main.replaceChildren(
      title("Edit profile",B("Cancel",() => { draft=false; return go("profile"); }),save),
      D("cover-editor",
        D("cover-workspace",buttons,stage,
          D("pin-shelf",D("pin-caption",icon("layers"),"Pins",count),layers,
            hint("Drag pins or move with the arrow keys.")),tools),
        E("aside","cover-details",
          D("row apart",h("Introduction",3),length),bio,
          h("Cover theme",3),palette,visibility)));
    repaint();
    bio.oninput();
    if (photoId) add({kind:"photo",id:photoId});
    window.scrollTo(0,0);
  }
  const access = { private: "Only me", friends: "Friends", public: "Everyone" };
  async function privacy() {
    const p = await api("profile"),
      page = p.page,
      list = stack();
    const all = pick("All sections", { "": "Choose visibility", ...access }, "");
    const visibilities = new Set(Object.values(page.privacy));
    if (visibilities.size === 1) all.value = [...visibilities][0];
    all.onchange = () => {
      if (!all.value) return;
      for (const input of list.querySelectorAll("select")) {
        input.value = page.privacy[input.dataset.scope] = all.value;
      }
      draft = true;
    };
    for (const [k, v] of Object.entries(sections)) {
      const s = pick(v + " visibility", access, page.privacy[k]);
      s.dataset.scope = k;
      s.onchange = () => {
        page.privacy[k] = s.value;
        all.value = Object.values(page.privacy).every(value => value === s.value) ? s.value : "";
        draft = true;
      };
      list.append(
        D(
          "lineitem",
          D(
            "grow",
            h(v, 3),
            hint(
              {
                progress: "Rank, EXP, energy, play time and ranking visibility",
                equipment: "Wardrobe and rare rewards in the feed",
                wall: "Cover, notes, stickers and pinned photos",
                gallery: "Photos in your profile, feed and rankings, including your portrait",
                groups: "Memberships shown on your profile",
                inventory: "Item names and quantities",
              }[k] || "Visibility on your profile",
            ),
          ),
          s,
        ),
      );
    }
    return [
      title(
        "Privacy",
        B(
          "Save changes",
          async () => {
            await api("edit", page);
            draft = false;
            await go("privacy");
            toast("Sharing settings saved.");
          },
          "btn primary",
        ),
      ),
      D(
        "panel",
        "Everyone includes visitors without an account. New profiles start with all sections visible. Your wallet, game log, purchase history and private messages stay private. A pinned photo also requires access to your gallery.",
      ),
      D("lineitem bulk", D("grow", h("All sections", 3), hint("Set every section at once, then save.")), all),
      list,
    ];
  }
  async function people(ranking) {
    const search = field("Name or friend code", "search"),
      list = ranking || me ? stack() : D("player-directory"),
      stats = hint(""),
      pager = row();
    search.className = "grow";
    let generation = 0,
      debounce;
    async function render(start = 0) {
      const id = ++generation,
        rows = await api(ranking ? "ranking" : "people", { start, search: search.value });
      if (id !== generation) return;
      stats.textContent = money(rows.total) + (rows.total === 1 ? " player" : " players");
      list.replaceChildren();
      pager.replaceChildren();
      for (const a of rows.people)
        list.append(person(a, ranking ? null : friendship(a, () => render(start))));
      if (!rows.people.length)
        list.append(D("empty", ranking ? "No visible ranks yet." : "No players found."));
      watch(list);
      if (start > 0) pager.append(B("Previous", () => render(start - 60)));
      if (start + 60 < rows.total) pager.append(B("Next", () => render(start + 60)));
    }
    search.oninput = () => {
      clearTimeout(debounce);
      debounce = setTimeout(() => render().catch(fail), 280);
    };
    await render();
    return [
      !me && !ranking
        ? D(
            "banner invitation",
            D(
              "stack",
              E("small", "", "TO LOVE RU   /   GRAVURE CHANCE"),
              h("Player Club", 1),
              D("club-intro","Explore player galleries, follow rare draws and find friends to play with."),
              row(
                B("Sign in", () => go("link"), "btn primary", "link"),
                B("Feed", () => go("feed"), "btn", "feed"),
                B("Rankings", () => go("ranking"), "btn", "ranking"),
              ),
            ),
          )
        : null,
      title(ranking ? "Rankings" : "Players", stats),
      ranking
        ? hint("Ranked by level and EXP. Only players who share their progress with you appear here.")
        : null,
      D("searchfield", icon("search"), search),
      list,
      pager,
    ];
  }
  async function friends() {
    const data = await api("friends");
    const el = stack();
    for (const [r, t] of [
      ["incoming", "Invitations"],
      ["friend", "Friends"],
      ["sent", "Sent requests"],
    ]) {
      const rows = data.friends
        .filter((a) => a.relation === r)
        .sort((a, b) => Number(b.online) - Number(a.online));
      if (!rows.length) continue;
      el.append(
        h(t + " · " + rows.length),
        ...rows.map((a) =>
          person(
            a,
            friendship(a, () => go("friends")),
          ),
        ),
      );
    }
    if (!el.children.length)
      el.append(D("empty", "Find a player by name or friend code to send your first request."));
    return [
      title(
        "Friends",
        B("Find players", () => go("people"), "btn primary", "people"),
      ),
      el,
    ];
  }
  const drafts = new Map();
  async function copyText(value) {
    dialog.close();
    try {
      await navigator.clipboard.writeText(value);
    } catch {
      const field = E("textarea");
      field.style.cssText = "position:fixed;left:-10000px;top:0";
      field.value = value;
      document.body.append(field);
      field.select();
      try {
        if (!document.execCommand("copy")) throw Error("Copy failed. Select the text to copy it.");
      } finally {
        field.remove();
      }
    }
    toast("Copied.");
  }
  async function chat(code) {
    const current = place,
      first = await api("friends");
    if (current !== place) return [];
    const key = "club.pins." + me.code;
    let pinned = club.pins || [];
    if (!host)
      try {
        const local = JSON.parse(localStorage.getItem(key));
        if (Array.isArray(local)) pinned = local;
      } catch {}
    const recent = new Map();
    for (const m of first.messages) recent.set(m.from === me.code ? m.to : m.from, m);
    const friends = first.friends
      .filter((f) => f.relation === "friend")
      .sort(
        (a, b) =>
          Number(pinned.includes(b.code)) - Number(pinned.includes(a.code)) ||
          (recent.get(b.code)?.id || 0) - (recent.get(a.code)?.id || 0) ||
          Number(b.online) - Number(a.online),
      );
    const p = friends.find((a) => a.code === code) || friends[0];
    if (!p)
      return [
        title(
          "Messages",
          B("Friends", () => go("friends"), "btn", "friends"),
        ),
        D("empty", "Chat is available between friends."),
        row(B("Find friends", () => go("people"))),
      ];
    const people = D("panel stack chatlist"),
      history = D("messages"),
      message = E("textarea", "grow composer");
    peer = p.code;
    message.rows = 1;
    message.maxLength = 500;
    message.placeholder = "Message " + p.name;
    message.setAttribute("aria-label", message.placeholder);
    const draftId = me.code + "-" + p.code;
    message.value = drafts.get(draftId) || "";
    message.oninput = () => {
      if (message.value) drafts.set(draftId, message.value);
      else drafts.delete(draftId);
      message.style.height = "auto";
      message.style.height = Math.min(123, message.scrollHeight + 2) + "px";
    };
    history.role = "log";
    const indicator = D("dot"), status = hint(""), chars = hint(message.value.length + " / 500");
    message.addEventListener("input", () => { chars.textContent = message.value.length + " / 500"; });
    function contact(a) {
      const on = pinned.includes(a.code);
      show(
        a.name,
        D(
          "actions",
          B("View profile", () => go("profile", a.code), "btn", "profile"),
          B("Trade", () => go("trade", a.code), "btn", "trade"),
          B(
            on ? "Unpin chat" : "Pin chat",
            async () => {
              if (host) club.pins = (await api("pinChat", { code: a.code, pinned: !on })).pins;
              else
                localStorage.setItem(
                  key,
                  JSON.stringify(on ? pinned.filter((k) => k !== a.code) : [...pinned, a.code]),
                );
              await go("chat", p.code);
            },
            "btn",
            "pin",
          ),
          B("Copy friend code", () => copyText(String(a.code))),
          B("Copy name", () => copyText(a.name)),
          B(
            "Remove friend",
            () =>
              confirm(
                "Remove " + a.name + "?",
                "This also removes your friendship in the game.",
                "Remove",
                async () => {
                  await api("friend", { command: "remove", code: a.code });
                  await go("chat");
                },
                "remove",
              ),
            "btn remove",
          ),
        ),
      );
    }
    function bubble(a) {
      const box = D("message" + (a.from === me.code ? " mine" : ""));
      const quote = /^“(.*)”\r?\n([\s\S]*)$/.exec(a.text);
      if (quote) box.append(E("blockquote", "", quote[1]), quote[2]);
      else box.append(a.text);
      const more = B(
        "",
        () =>
          show(
            "Message",
            D("wrap", a.text),
            row(
              B("Copy text", () => copyText(a.text)),
              B(
                "Quote",
                () => {
                  const excerpt = Array.from(a.text.replace(/\s+/g, " ").trim()).slice(0, 90).join("");
                  const answer =
                    "“" +
                    excerpt +
                    (excerpt.length < a.text.trim().length ? "…" : "") +
                    "”\n" +
                    message.value;
                  if (answer.length > message.maxLength)
                    throw Error("Shorten the message before adding a quote.");
                  dialog.close();
                  message.value = answer;
                  message.dispatchEvent(new Event("input"));
                  message.focus();
                  message.selectionStart = message.selectionEnd = answer.length;
                },
                "btn primary",
              ),
            ),
          ),
        "more",
        "options",
      );
      more.setAttribute("aria-label", "Message options");
      box.oncontextmenu = (e) => {
        e.preventDefault();
        more.click();
      };
      const time = hint(new Date(a.time * 1000).toLocaleTimeString([], { hour:"2-digit", minute:"2-digit" }));
      time.title = when(a.time);
      box.append(D("sent", time, more));
      return box;
    }
    const contacts = new Map();
    function paint(data) {
      if (current !== place) return;
      const latest = new Map();
      for (const m of data.messages) latest.set(m.from === me.code ? m.to : m.from, m.text);
      for (const a of data.friends) {
        const contact = contacts.get(a.code);
        if (!contact) continue;
        contact.querySelector(".dot").classList.toggle("live", a.online);
        contact.querySelector("small").textContent = latest.get(a.code) || (a.online ? "Online" : "Offline");
      }
      const online = data.friends.find((a) => a.code === p.code && a.relation === "friend");
      if (!online) {
        clearInterval(refreshTimer);
        history.replaceChildren(hint("This conversation is no longer available."));
        message.disabled = true;
        return;
      }
      indicator.classList.toggle("live", online.online);
      status.textContent = (online.online ? "Online" : "Offline") + (online.level ? " · Lv. " + online.level : "");
      const items = data.messages.filter((a) => a.from === p.code || a.to === p.code);
      if (host && current === place && document.hasFocus())
        host.postMessage({ op: "readChat", params: { code: p.code } });
      const last = String(items.at(-1)?.id || "none");
      if (history.dataset.last === last) return;
      history.dataset.last = last;
      const down = history.scrollTop + history.clientHeight >= history.scrollHeight - 60;
      history.replaceChildren();
      let previousDay;
      for (const item of items) {
        const day = new Date(item.time * 1000).toLocaleDateString("en-GB", {dateStyle:"medium"});
        if (previousDay !== day) history.append(E("small","day", day));
        history.append(bubble(item));
        previousDay = day;
      }
      if (!items.length) history.append(hint("Say hello to " + p.name + "."));
      if (down) requestAnimationFrame(() => (history.scrollTop = history.scrollHeight));
    }
    const search = field("Search friends", "search");
    const noMatches = hint("No matching friends.");
    noMatches.hidden = true;
    people.append(D("searchfield",icon("search"),search),noMatches);
    search.oninput = () => {
      const term = search.value.toLowerCase().trim();
      for (const a of friends)
        contacts.get(a.code).hidden = !(a.name+" "+a.code).toLowerCase().includes(term);
      noMatches.hidden = friends.some(a=>!contacts.get(a.code).hidden);
      for (const group of people.querySelectorAll(".groupname"))
        group.hidden = !!term;
    };
    let section;
    for (const a of friends) {
      const heading = pinned.includes(a.code) ? "Pinned" : "Recent";
      if (section !== heading) people.append(E("small","groupname",heading));
      section = heading;
      const b = B("", () => go("chat", a.code), a.code === p.code ? "on" : "");
      b.append(
        avatar(a),
        D(
          "chatname",
          E("b", "", a.name),
          hint(recent.get(a.code)?.text || (a.online ? "Online" : "Offline")),
        ),
        ...(pinned.includes(a.code) ? [icon("pin")] : []),
        D(a.online ? "dot live" : "dot"),
      );
      b.oncontextmenu = (e) => {
        e.preventDefault();
        contact(a);
      };
      contacts.set(a.code, b);
      people.append(b);
    }
    const send = B(
      "Send",
      async () => {
        const text = message.value.trim();
        if (!text) return;
        send.disabled = true;
        try {
          const result = await api("send", { code: p.code, text });
          if (message.value.trim() === text) {
            message.value = "";
            message.dispatchEvent(new Event("input"));
          }
          paint(result);
          history.scrollTop = history.scrollHeight;
          message.focus();
        } finally {
          send.disabled = false;
        }
      },
      "btn primary",
    );
    message.onkeydown = (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        send.click();
      }
    };
    const actions = B("", () => contact(p), "more contact-options", "options");
    actions.setAttribute("aria-label", "Conversation options");
    send.prepend(icon("send"));
    const offers = D("trade-inbox");
    const updateOffers = async () => {
      const notice = await tradeInbox(p.code);
      if (current !== place) return;
      offers.replaceChildren(...notice ? [notice] : []);
      watch(offers);
    };
    updateOffers().catch(fail);
    let polls = 0;
    paint(first);
    let polling = false;
    refreshTimer = setInterval(async () => {
      if (polling || document.hidden || current !== place) return;
      polling = true;
      try {
        const rows = await api("friends");
        if (current === place) paint(rows);
        if (++polls % 3 === 0) await updateOffers();
      } catch (e) {
        fail(e);
      } finally {
        polling = false;
      }
    }, 5000);
    return [
      title(
        "Messages",
        B("Friends", () => go("friends"), "btn", "friends"),
      ),
      D(
        "chat",
        people,
        D("panel thread", D("chat-head", avatar(p), D("grow",profileLink(p),row(indicator,status)),
          B("Trade", () => go("trade",p.code), "btn link","trade"),actions),
          offers,history,D("compose",message,send),D("row apart chat-hints",hint("Enter to send · Shift + Enter for a new line"),chars)),
      ),
    ];
  }
  function reactionButton(record, op, ids) {
    const b = B("", async () => {
      if (!me) return go("link");
      Object.assign(record, await api(op, { ...ids, liked: !record.liked }));
      update();
    }, "like");
    function update() {
      b.replaceChildren(icon("points"), money(record.likes));
      b.classList.toggle("liked", !!record.liked);
      b.setAttribute("aria-label", (record.liked ? "Unlike" : "Like") + " · " + money(record.likes));
      b.setAttribute("aria-pressed", !!record.liked);
    }
    update();
    return b;
  }
  function gameImage(params, cls = "feed-photo") {
    const picture = D(cls);
    picture.dataset.photo = JSON.stringify({ ...params, thumbnail: true });
    const button = B("", async () => {
      // Group attachments are authorized by membership independently of a gallery.
      if (params.group) return fullPhoto(await loadPhoto(params),"Group photo");
      return openPhoto(params.id);
    }, "open-photo");
    button.setAttribute("aria-label", "View photo");
    button.append(picture);
    return button;
  }
  function sharedItem(a) {
    const tile = B("", () => inspect(a, a.kind), "shared-item");
    tile.append(art(a.kind, a.id, "lg"), D("grow", hint(types[a.kind] || "Item"), h(label(a))));
    if (a.rarity) tile.append(tag(rarityLabel(a.rarity), "rank-" + a.rarity));
    return tile;
  }
  function hideEvent(entry, after) {
    confirm("Remove from feed?",entry.photo ?
      "This photo and its comments will stay in the gallery. The photo will leave Feed and Top photos." :
      "This removes the post and discussion. You keep the reward in your collection.",
      "Remove", async () => { await api("removeEvent",{event:entry.id}); dialog.close(); await after(); }, "remove");
  }
  function conversation(entry, detail = false) {
    const event=entry.id, discussion=D("responses");
    let comment;
    const count=B("",()=> {
      if (!detail && entry.photo) return openPhoto(entry.photo,true);
      if (!me) return go("link");
      comment.focus();
    },"like");
    const more=B("Earlier comments",async () => {
      const res = await api("comments",{event,before:entry.comments[0]?.id});
      drawComments({count:res.count,comments:[...res.comments,...entry.comments]});
      if (!res.comments.length) more.hidden=true;
    },"btn link");
    const reactions=D("reactbar",reactionButton(entry,"react",{event}),count);
    if (!detail && entry.photo) reactions.append(B("View photo",()=>openPhoto(entry.photo),"btn link"));
    function drawComments(result) {
      Object.assign(entry,result);
      count.replaceChildren(icon("chat"),money(entry.count)+(entry.count===1?" comment":" comments"));
      more.hidden=entry.count<=entry.comments.length;
      discussion.replaceChildren();
      if (detail && !entry.comments.length) discussion.append(D("no-comments",icon("chat"),
        E("b","","No comments yet"),hint("Start the conversation.")));
      for(const c of entry.comments) {
        const remove=c.canDelete?iconButton("Remove comment","trash",()=>
          confirm("Remove comment?",c.text,"Remove",async () => {
            drawComments(await api("removeComment",{event,comment:c.id}));dialog.close();
          },"remove"),"like delete-comment"):null;
        const line=D("comment",avatar(c.author),D("grow",D("response-line",profileLink(c.author),relativeTime(c.time)),
          D("response-text",c.text)),reactionButton(c,"react",{event,comment:c.id}),remove);
        discussion.append(line);
      }
      watch(discussion);
    }
    const panel=D("discussion",reactions,more,discussion);
    if(me) {
      comment=field("Add a comment…","text",500);
      comment.className="grow";
      const send=iconButton("Send comment","send",async () => {
        const text=comment.value.trim();
        if (!text) return;
        drawComments(await api("comment",{event,text}));
        if (comment.value.trim()===text) comment.value="";
        send.disabled=!comment.value.trim();
        discussion.scrollTop=discussion.scrollHeight;
        if(!detail)send.scrollIntoView({block:"nearest"});
      },"btn link");
      send.disabled=true;
      comment.oninput=()=>{send.disabled=!comment.value.trim()};
      comment.onkeydown=e=>{if(!e.isComposing && e.key==="Enter")send.click();};
      panel.append(D("comment write",avatar(me),comment,send));
    } else panel.append(B("Sign in to like or comment",()=>go("link"),"btn link","link"));
    drawComments(entry);
    return panel;
  }
  function feedCard(entry) {
    const who=entry.author;
    const card=E("article","feedcard"+(entry.photo?" has-shot":" has-reward"));
    const action=entry.photo?"shared a photo":"unlocked a rare item";
    const header=D("shot-header", avatar(who),D("grow",D("feed-title",profileLink(who),E("span","",action)),relativeTime(entry.time)),
      entry.photo?photoMenu({id:entry.photo},null,entry):entry.mine ?
        actionMenu("Post options",()=>[["Remove from feed","trash",()=>hideEvent(entry,()=>card.remove()),"remove"]]):null);
    if (entry.photo) {
      const shot=gameImage({code:who.code,id:entry.photo});
      shot.append(D("expand-shot",icon("expand")));
      card.append(shot,D("post-content", header,conversation(entry)));
    } else card.append(header,sharedItem(entry.item),conversation(entry));
    return card;
  }
  function photoRank(a, i) {
    return D("ranked", tag("#"+(i+1)), gameImage({code:a.author.code,id:a.photo},"small-photo"),
      D("grow",profileLink(a.author),hint(when(a.time))),row(icon("points"),money(a.weekly)));
  }
  async function feed(filter = "all") {
    const [page, top, peers] = await Promise.all([
      api("feed", {filter}), api("topPhotos"), me ? api("friends") : null,
    ]);
    const bar = D("chips feed-tabs"), events = D("stream"), side = E("aside","feed-side");
    for (const [k,name,glyph] of [["all","All activity","feed"],["rare","Rare pulls","gacha"],["photos","Photos","camera"]])
      bar.append(B(name, () => go("feed", k), filter === k ? "on" : "", glyph));
    let before;
    const more = B("Show more", async () => add(await api("feed",{filter,before})));
    function add(res) {
      events.append(...res.events.map(feedCard));
      before = res.events.at(-1)?.id;
      more.hidden = !res.more;
      watch(events);
    }
    add(page);
    if (!page.events.length) events.append(D("gallery-empty",icon(filter==="rare"?"gacha":"camera"),
      h(filter==="rare"?"No rare pulls yet":filter==="photos"?"No shared photos yet":"No shared activity yet"),
      hint("Photos and rare rewards appear here when players share them."),
      me ? B("Open gallery",()=>go("gallery"),"btn","gallery") : B("Explore players",()=>go("people"),"btn","people")));
    const stats = D("panel stack",D("row apart",h("Top photos"),B("See all",()=>go("ranking","photos"),"btn link")),
      hint("Most liked this week"), ...top.events.slice(0,4).map(photoRank));
    if (!top.events.length) stats.append(hint("No photos ranked this week."));
    side.append(stats);
    if (peers) {
      const online = peers.friends.filter(a=>a.online && a.relation === "friend");
      const box = D("panel stack",h("Friends online"));
      for (const a of online.slice(0,8)) box.append(row(avatar(a),D("grow",profileLink(a)),
        B("Message",()=>go("chat",a.code),"btn link","chat")));
      if (!online.length) box.append(hint("No friends online."));
      side.append(box);
    }
    if (!me) side.append(D("panel stack",h("Join the conversation"),hint("Link your game account to share photos, like posts and comment."),B("Sign in",()=>go("link"),"btn primary","link")));
    return [title("Feed", ...(me ? [B("Privacy",()=>go("privacy"),"btn link","privacy"),
      B("Gallery",()=>go("gallery"),"btn","gallery")] : [])),D("feed-columns",D("feed-main",bar,events,more),side)];
  }
  async function ranking(mode = "players") {
    const tabs = D("chips");
    for (const [id,name] of [["players","Players"],["photos","Top photos"],["items","Top items"]])
      tabs.append(B(name,()=>go("ranking",id),mode===id?"on":""));
    if (mode === "players") {
      const page = await people(true);
      page.splice(2,0,tabs);
      return page;
    }
    if (mode === "items") return [title("Rankings"),tabs,...await tradeTopItems()];
    const {events} = await api("topPhotos");
    return [title("Rankings"),tabs,h("Most liked photos"),hint("Likes in the last seven days"),
      events.length ? D("rank-grid", ...events.map(photoRank)) : D("empty","No shared photos this week.")];
  }

  function groupArt(g) {
    const pic = D("group-icon", icon("groups"));
    if (g.portrait) pic.dataset.photo = JSON.stringify({id:g.portrait,group:g.id,slot:"portrait"});
    const holder = D("group-art",pic);
    if (g.cover) {
      const cover = D("profile-cover");
      cover.dataset.photo = JSON.stringify({id:g.cover,group:g.id,slot:"cover"});
      holder.prepend(cover);
    }
    return holder;
  }
  async function editGroup(g) {
    const p = await api("profile");
    const name = field("Group name", "text", 36), about = field("About", "text", 200);
    name.value = g.name;
    about.value = g.about;
    const values = { portrait:g.portrait || null, cover:g.cover || null,
                     portraitCrop:g.portraitCrop, coverCrop:g.coverCrop };
    const art = D("group-edit");
    function render() {
      art.replaceChildren();
      for (const k of ["portrait","cover"]) {
        const label = k === "portrait" ? "Group picture" : "Cover";
        const key = k + "Crop";
        const adjust = id => cropPhoto(p, k, id, {
          crop: values[k] === id ? values[key] : null, back:form,
          save:area => { values[k] = id; values[key] = area; form(); },
        });
        const pickImage = () => {
          const grid = D("gallery");
          for (const a of p.photos) {
            const choose = B("", () => adjust(a.id), "photo");
            choose.append(photoBox(p.person,a.id),E("b","",a.caption || "Game photo"));
            grid.append(choose);
          }
          if (!p.photos.length) grid.append(hint("New in-game photos appear here automatically."));
          show(label, grid, D("row apart", B("Back", form), values[k] ?
            B("Restore default",()=>{values[k]=null;delete values[key];form();},"btn remove") : null));
        };
        const preview = D("art-preview "+k, icon(k === "cover" ? "image" : "groups"));
        if (values[k]) {
          preview.dataset.photo = JSON.stringify({code:p.person.code, id:values[k], thumbnail:false});
          applyCrop(preview, values[key]);
        }
        const change = B(label, pickImage, "btn link", "edit");
        art.append(D("group-slot", preview, D("row apart", change,
          values[k] ? B("Crop", () => adjust(values[k]), "btn link") : null)));
      }
    }
    function form() {
      render();
      show("Edit group", art,E("label","input-label","Group name",name),E("label","input-label","Description",about),
        hint("Only the cropped images are public. Posts are visible to members."),
        B("Save changes", async () => {
          await api("editGroup",{id:g.id,name:name.value,about:about.value,...values});
          go("group",g.id);
        },"btn primary"));
    }
    form();
  }
  async function groupPicker(type, select) {
    const p = await api("profile"), grid = D("grid"), search = field("Find by name or ID","search");
    const options = type === "photo" ? p.photos : type === "pose" ?
      p.equipment.filter((a)=>a.kind===3) : p.inventory.filter((a)=>a.count>0);
    function paint() {
      grid.replaceChildren();
      const term = search.value.toLowerCase().trim();
      for (const a of options) {
        const text = a.caption || a.name || "Game photo";
        if (!String(text+" "+a.id).toLowerCase().includes(term)) continue;
        const b = B("", () => {
          select({type,id:a.id},type === "photo" ? photoBox(p.person,a.id) : art(a.kind,a.id,"sm"),text);
          dialog.close();
        },"tile");
        b.append(type === "photo" ? photoBox(p.person,a.id) : art(a.kind,a.id), E("b","",text));
        grid.append(b);
      }
      if (!grid.children.length) grid.append(D("empty","No matches in your collection."));
      watch(grid);
    }
    search.oninput = paint;
    paint();
    show("Share with members",search,grid);
  }

  function groupList(data) {
    if (!data.length) return D("empty", "No groups here yet.");
    const list = D("groups");
    for (const a of data) {
      const b = B("", () => go("group", a.id), "groupcover");
      b.dataset.theme = a.theme;
      b.append(
        groupArt(a),
        h(a.name),
        E("p", "", a.about),
        row(
          tag(a.count + (a.count === 1 ? " member" : " members")),
          a.owner ? tag("Owner", "green") : a.joined ? tag("Joined", "green") : null,
        ),
      );
      list.append(b);
    }
    return list;
  }
  async function groups() {
    const result = await api("groups"),
      mine = result.groups.filter((a) => a.joined);
    function create() {
      const name = field("Group name", "text", 36),
        about = E("textarea");
      about.placeholder = "What brings you together?";
      about.maxLength = 200;
      let theme = themes[0];
      show(
        "New group",
        name,
        about,
        palette(theme, (v) => (theme = v)),
        B(
          "Create group",
          async () => {
            const r = await api("createGroup", { name: name.value, about: about.value, theme });
            go("group", r.id);
          },
          "btn primary",
        ),
      );
    }
    return [
      title("Groups", me ? B("Create group", create, "btn primary") : null),
      mine.length ? h("My groups") : null,
      mine.length ? groupList(mine) : null,
      h("All groups"),
      groupList(result.groups),
    ];
  }
  async function group(id) {
    const g = await api("group", { id });
    const run = async (op) => {
      await api(op, { id });
      go(op === "deleteGroup" ? "groups" : "group", id);
    };
    const cover = D(
      "groupcover",
      groupArt(g),
      h(g.name, 1),
      E("p", "", g.about),
      row(
        tag(g.count + (g.count === 1 ? " member" : " members")),
        me
          ? g.owner
            ? B(
                "Delete group",
                () =>
                  confirm(
                    "Delete group?",
                    "All posts will also be deleted.",
                    "Delete",
                    () => run("deleteGroup"),
                    "remove",
                  ),
                "btn mini remove",
              )
            : g.joined
              ? B("Leave group", () =>
                  confirm("Leave group?", "You can join again later.", "Leave", () => run("leave")),
                )
              : B("Join group", () => run("join"), "btn primary")
          : B("Link account", () => go("link")),
      ),
    );
    cover.classList.add("group-header");
    if (g.owner) cover.lastElementChild.prepend(B("Edit group", () => editGroup(g), "btn", "edit"));
    cover.dataset.theme = g.theme;
    if (!g.joined) return [cover, D("empty", "Join this group to read and share posts.")];
    const text = E("textarea"), posts = stack(), counter = hint("0 / 500");
    const attachment = D("group-attachment");
    const send = B("Post", async () => {
      if (send.disabled) return;
      sending = true;
      state();
      try {
        await api("post", { id, text: text.value.trim(), media });
        draft = false;
        await go("group", id);
      } finally {
        sending = false;
        state();
      }
    }, "btn primary", "send");
    let media, sending = false;
    function state() {
      if (place !== generation) return;
      draft = !!(text.value.trim() || media);
      counter.textContent = text.value.length + " / 500";
      send.disabled = !draft || sending;
      text.readOnly = sending;
      text.style.height = "auto";
      text.style.height = Math.min(205, Math.max(54, text.scrollHeight + 2)) + "px";
    }
    function selected(value, pic, label) {
      media = value;
      const remove = B("", () => {
        media = undefined;
        attachment.replaceChildren();
        state();
        text.focus();
      }, "clear-attachment", "close");
      remove.setAttribute("aria-label", "Remove attachment");
      attachment.replaceChildren(pic, D("grow", hint({photo:"Game photo", pose:"Pose", item:"Item"}[value.type]),
        E("b", "", label)), remove);
      watch(attachment);
      state();
    }
    const generation = place;
    text.maxLength = 500;
    text.rows = 2;
    text.placeholder = "Share something with the group…";
    text.setAttribute("aria-label", "Group message");
    text.oninput = state;
    text.onkeydown = e => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && !e.isComposing) {
        e.preventDefault();
        send.click();
      }
    };
    send.title = "Post (Ctrl + Enter)";
    state();
    const composer = D("panel group-composer",
      D("author-line", avatar(me), E("b","",me.name), D("audience",icon("privacy"),"Members only")),
      text, attachment,
      D("composer-actions", row(
        B("Photo", () => groupPicker("photo", selected),"attach","image"),
        B("Pose", () => groupPicker("pose", selected),"attach","camera"),
        B("Item", () => groupPicker("item", selected),"attach","inventory")),
        D("post-actions", counter, send)));
    for (const a of g.posts) {
      posts.append(
        D(
          "panel stack group-post",
          D("author-line",
            avatar(a.author),D("grow", profileLink(a.author), hint(when(a.time))),
            g.owner || a.author.code === me.code
              ? B(
                  "Remove",
                  () =>
                    confirm(
                      "Remove post?",
                      a.text,
                      "Remove",
                      async () => {
                        await api("removePost", { id, post: a.id });
                        go("group", id);
                      },
                      "remove",
                    ),
                  "btn link",
                )
              : null,
          ),
          a.text ? D("wrap", a.text) : null,
          a.photo ? gameImage({id:a.photo,group:id,post:a.id}) : a.item ? sharedItem(a.item) : null,
          row(reactionButton(a, "likePost", { id,post:a.id })),
        ),
      );
    }
    const refresh = B("Refresh", () => go("group",id), "btn link", "refresh");
    const thread = D("stack group-thread", composer, D("row apart", h("Latest posts"), refresh), posts);
    if (!g.posts.length) posts.append(D("empty","No posts yet. Share a photo, pose or item to start the discussion."));
    return [cover, D("feed-columns group-columns", thread,
      D("panel stack member-list",D("row apart",h("Members"),tag(money(g.count))),
        ...g.members.map(a=>D("author-line",avatar(a),profileLink(a),D(a.online ? "dot live" : "dot")))))];
  }
  // Contest screens
  // Both screens use the same pending matchup and one account's vote energy.
  async function contests(tab = "vote", start = 0) {
    const ticket = place, root = E("section", "ct-page");
    let state, busy = false;
    const jump = (next, offset = 0) => go("contests", next, offset);
    const refresh = () => jump(tab, start);
    const caption = a => [a.character, a.outfitName || a.name].filter(Boolean).join(" · ");
    const tabs = [["vote","Vote","star"],["entry","Entry","camera"],["ranking","Ranking","ranking"],["history","History","activity"]];
    const number = n => "#" + n;
    const kicker = text => E("span","ct-kicker",text);
    const empty = (heading, text, ...tail) => D("ct-empty",icon("camera"),h(heading,3),D("",text),...tail);
    const countdown = seconds => {
      const t = Math.max(0, Math.floor(seconds)), min = Math.floor(t/60);
      const two = n => String(n).padStart(2,"0");
      if (t >= 86400) return Math.floor(t/86400)+"d "+Math.floor(t/3600)%24+"h";
      if (t >= 3600) return Math.floor(t/3600)+"h "+two(min%60)+"m";
      return two(min)+":"+two(t%60);
    };
    async function change(op, payload, message) {
      if (busy || ticket !== place) return;
      busy = true;
      root.setAttribute("aria-busy","true");
      try {
        const updated = await api(op, { season: state.season, ...payload });
        if (ticket !== place) return;
        dialog.close();
        paint(updated);
        toast(updated.onlyPair ? "There are no other matchups yet." :
          updated.accepted === false ? "Your vote was already recorded." : message);
      } finally {
        busy = false;
        root.removeAttribute("aria-busy");
      }
    }
    function details() {
      show("Contest details", D("ct-detail", h(state.title,3),
        state.description ? D("wrap",state.description) : null,
        state.end ? hint("Ends "+when(state.end)+" in your local time.") : null,
        h("Voting",3), D("", "Choose one card from each pair. A vote costs one energy. Skipping is free. You won't face your own cards or see a pair you've already voted on."),
        D("", "You recover one energy every "+Math.round(state.recovery/60)+" minutes, up to "+state.maxEnergy+". The game and Player Club share this balance."),
        h("Entries & ranking",3), D("", "Enter up to five different cards. Each win counts toward that entry's rank. The board shows the top ten and your other ranked entries."),
        D("", "A contest entry shares its scene anonymously. The Club shows the matching game photo only to viewers allowed to see both your cards and photos. Otherwise they see an outfit preview.")));
    }
    function artwork(a, own = false) {
      const params = own ? { source:"card", id:a.id } : { contest:state.season, id:a.id };
      const box = D("ct-image");
      if (a.hasPhoto) box.dataset.photo = JSON.stringify({ ...params, thumbnail:true });
      else box.append(art(1,a.outfit,"ct-outfit"));
      return box;
    }
    function inspectEntry(a, own = false) {
      const box = artwork(a, own);
      const list = D("ct-scene");
      for (const [key, kind, name] of [["outfit",1,"Outfit"],["pose",3,"Pose"],["background",5,"Backdrop"],["accessory",6,"Accessory"]])
        if (a[key]) list.append(D("ct-line",art(kind,a[key],"sm"),D("",hint(name),D("",a[key+"Name"]))));
      const view = a.hasPhoto ? B("View full photo", async () => {
        const params = own ? { source:"card", id:a.id } : { contest:state.season, id:a.id };
        const src = await loadPhoto(params);
        if (dialog.open && box.isConnected) fullPhoto(src, caption(a));
      }, "btn", "expand") : hint("Outfit preview. No matching photo is visible to you.");
      show(own ? "Your card" : "Entry "+number(a.number), D("ct-detail",
        D("ct-detail-image",box), h(a.character || a.name,3), list, view));
    }
    function picture(a, own = false) {
      const b = B("", () => inspectEntry(a,own), "ct-picture");
      b.setAttribute("aria-label", "View "+(own ? caption(a) : "entry "+number(a.number)));
      b.append(artwork(a,own),D("ct-expand",icon("expand")));
      if (!a.hasPhoto) b.append(E("span","ct-preview","Outfit preview"));
      return b;
    }
    function match() {
      const [a,b] = state.pair;
      if (!a) {
        const voted = !!state.energy && state.count - state.entered >= 2;
        return empty(!state.energy ? "Out of vote energy" : voted ? "No new matchups" : "Waiting for entries",
          !state.energy ? "Come back when your next vote is ready." :
          "A matchup needs two other players with cards you haven't compared yet.",
          B("Check again",refresh,"btn","refresh"));
      }
      const side = (card, other, letter) => {
        const vote = B("Vote for "+letter, () => change("contestVote",{winner:card.id,loser:other.id},"Vote recorded."),
          "btn primary ct-vote","star");
        const meta = D("ct-name",E("b","",card.character),hint(card.outfitName || card.name));
        return D("ct-side", D("ct-id",E("b","",letter),"Entry "+number(card.number)),
          picture(card),meta,vote);
      };
      return D("ct-match",side(a,b,"A"),
        D("ct-vs",E("b","","VS"), B("Skip",()=>change("contestSkip",{first:a.id,second:b.id},"Matchup skipped."),"btn","refresh"),
          hint("Free")),side(b,a,"B"));
    }
    function selectSlot(frame, previous) {
      const search = field("Find a card","search",60), list = D("ct-choices");
      search.placeholder = "Search character, outfit or pose";
      const available = state.choices.filter(a => !a.frame);
      function filter() {
        const term = search.value.toLowerCase().trim();
        list.replaceChildren();
        for (const a of available.filter(a => [caption(a),a.poseName,a.backgroundName].join(" ").toLowerCase().includes(term))) {
          const btn = B("", () => {
            const publish = B(previous ? "Replace entry" : "Enter card",
              () => change("contestEntry",{frame,previous,card:a.id},"Entry saved."),"btn primary","check");
            show("Enter slot "+frame, D("ct-detail", D("ct-detail-image",artwork(a,true)),
              h(caption(a),3),scene(a),
              D("", "This shares your card scene anonymously in the game and Club. Only players who can see your cards and photos may see the matching game photo."),
              !a.hasPhoto ? hint("No linked photo. The Club will show an outfit preview.") : null,
              previous ? hint("Replacing this entry removes it from the standings. Its wins won't carry over.") : null,
              row(B("Back",()=>selectSlot(frame,previous)),publish)));
          }, "ct-choice");
          btn.append(artwork(a,true),D("",E("b","",caption(a)),hint([a.poseName,"Lv. "+a.level,a.hasPhoto?"Photo":"Outfit preview"].filter(Boolean).join(" · "))),icon("plus"));
          list.append(btn);
        }
        if (!list.childElementCount) list.append(hint(available.length ? "No matching cards." : "All your cards are entered. Create another card in the game or withdraw an entry first."));
        watch(list);
      }
      search.oninput=filter;
      show("Choose a card for slot "+frame,D("ct-detail",search,list));
      filter();
    }
    function entry() {
      const grid = D("ct-slots");
      for (let frame=1; frame<=5; frame++) {
        const previous = state.slots[frame] || 0, submitted = state.submitted[frame];
        const slot = D("ct-slot",kicker("Slot "+frame));
        if (submitted) slot.append(picture(submitted), E("b","",submitted.character),
          hint(money(submitted.wins)+(submitted.wins===1?" win":" wins")+" · "+
            money(submitted.matches)+(submitted.matches===1?" match":" matches")));
        else if (previous) slot.append(D("ct-vacancy",hint("This card is no longer available.")));
        else {
          const add = B("",()=>selectSlot(frame,previous),"ct-vacancy");
          add.disabled = !state.choices.some(card => !card.frame);
          add.setAttribute("aria-label","Enter card in slot "+frame);
          add.append(icon("plus"),E("b","","Enter card"));
          slot.append(add);
        }
        if (previous) slot.append(D("ct-slot-actions",
          B("Replace",()=>selectSlot(frame,previous),"btn mini"),
          B("Withdraw",()=>confirm("Withdraw entry?","Slot "+frame+" will leave the contest and its standings. You keep the card.",
            "Withdraw",()=>change("contestEntry",{frame,previous,card:0},"Entry withdrawn."),"remove"),"btn mini remove")));
        grid.append(slot);
      }
      return D("ct-body",D("ct-subhead",h("Your entries"),hint(state.entered+" / 5 slots")),
        hint("Choose an owned card for each slot. Entered scenes are shared anonymously."),
        !state.choices.some(card => !card.frame) && state.entered < 5 ?
          D("ct-note",state.choices.length ? "Create another card in the game to fill an empty slot." :
            "Create a card in the game to enter this round.") : null,
        grid);
    }
    function rankingBoard() {
      const board = D("ct-results",D("ct-rank ct-columns",kicker("Rank"),kicker("Entry"),kicker("Wins"),kicker("Matches")));
      for (const a of state.ranking) {
        const b = B("",()=>inspectEntry(a),"ct-rank");
        b.classList.toggle("ct-mine",a.mine);
        b.append(E("b","ct-rank-no",number(a.rank)), D("ct-ranked",artwork(a),
          D("", E("b","",a.character),hint("Entry "+number(a.number)+(a.mine?" · Yours":"")))),
          E("b","",money(a.wins)),E("span","",money(a.matches)));
        board.append(b);
      }
      return D("ct-body",h("Standings"),hint("Top ten by wins, plus your other ranked entries."),
        state.ranking.length ? board : empty("No results yet","Entries appear after their first matchup."));
    }
    function historyList() {
      const body = D("ct-body",h("Your vote history"),hint("Private to you. Includes votes from the game and Player Club."));
      if (!state.history?.length) {
        body.append(empty("No votes on this page","Your choices are recorded after you vote."));
        if (start) body.append(B("First page",()=>jump("history")));
        return body;
      }
      const rows = D("ct-results");
      for (const vote of state.history) {
        const label = vote.season === state.season ? "Current round" : vote.season === 9900 ? "Photo practice" : "Past round";
        rows.append(D("ct-vote-log", icon("star"),D("",E("b","","Entry "+number(vote.winner)),
          hint("over entry "+number(vote.other))), D("",label,hint(vote.time?when(vote.time):"Earlier vote"))));
      }
      const prev = B("Previous",()=>jump(tab,Math.max(0,start-state.size)));
      const next = B("Next",()=>jump(tab,start+state.size));
      prev.disabled = !start;
      next.disabled = start+state.history.length >= state.total;
      body.append(rows,D("ct-subhead",hint((start+1)+"–"+(start+state.history.length)+" of "+money(state.total)),row(prev,next)));
      return body;
    }
    function paint(data) {
      state = data;
      clearInterval(refreshTimer);
      const clock = performance.now(), remaining = E("time"), refill = E("time");
      function tick() {
        const now = data.now + Math.floor((performance.now()-clock)/1000);
        const deadline = state.end || state.upcoming;
        if (deadline) remaining.textContent = (state.end ? "Ends in " : "Starts in ")+countdown(deadline-now);
        if (state.nextEnergy) refill.textContent = "Next in "+countdown(state.nextEnergy-now);
        if (!busy && !dialog.open && ticket===place &&
            ((deadline && deadline<=now) || (state.nextEnergy && state.nextEnergy<=now))) refresh();
      }
      tick();
      if (state.end || state.upcoming || state.nextEnergy) refreshTimer = setInterval(tick,1000);
      const nav = D("ct-tabs");
      for (const [id,label,glyph] of tabs) {
        const button = B(label,()=>jump(id),"ct-tab",glyph);
        button.setAttribute("aria-pressed", String(tab===id));
        if (!state.active && !["vote","history"].includes(id)) button.disabled=true;
        nav.append(button);
      }
      const mast = D("ct-mast", D("",kicker(state.end ? "Live round" : "Photo contest"),h(state.title)),
        state.end ? D("ct-end",icon("clock"),remaining) : null,
        state.active ? B("Details",details,"btn mini") : null);
      root.replaceChildren(mast,nav);
      if (!state.active) {
        if (tab==="history") root.append(historyList());
        else root.append(empty(state.locked ? "Finish the game tutorial" : state.upcoming ? state.upcomingTitle : "No active round",
          state.locked ? "Complete the tutorial in the game to enter contests and vote." :
            state.upcoming ? when(state.upcoming) : "Check back when the next photo contest opens.",
          state.upcoming && !state.locked ? remaining : null));
      } else if (tab==="vote") {
        const meter = D("ct-meter");
        for (let i=0;i<state.maxEnergy;i++) meter.append(E("span",i<state.energy?"filled":""));
        const rail = D("ct-rail", D("ct-energy",D("ct-subhead",E("b","","Vote energy"),E("strong","",state.energy+" / "+state.maxEnergy)),
          meter,D("ct-recovery",icon("clock"), state.nextEnergy ? refill : "Fully charged")),
          D("ct-stats",D("",kicker("Entries"),E("b","",money(state.count))),D("",kicker("Your wins"),E("b","",money(state.wins)))),
          D("ct-tip",kicker("Your cards"),h(state.entered+" of 5 entered",3),
            hint("A vote costs one energy. Each card earns a win when a player picks it."),
            B(state.entered?"Manage entries":"Enter a card",()=>jump("entry"),"btn","camera")));
        root.append(D("ct-play",D("ct-arena",state.pair.length ? h("Pick your favorite",3):null,match()),rail));
      } else root.append(tab==="entry"?entry():tab==="ranking"?rankingBoard():historyList());
      watch(root);
    }
    const data = await api("contests",{tab,start});
    if (ticket === place) paint(data);
    return [title("Contests",B("Refresh",refresh,"btn","refresh")),root];
  }

  // Private ledger shared by the game log and the shop. The API accepts only a cursor.
  async function logTimeline(host, purchases = false) {
    if (offline) {
      host.replaceChildren(hint("Purchase history is available when you play online."));
      return;
    }
    const route = purchases ? "purchaseHistory" : "gameLog", ticket = place, size = 100;
    const categories = {
      shop: "Shop", gacha: "Gacha", trade: "Trades and market", quest: "Quests and missions",
      inventory: "Inventory", social: "Social", account: "Account", other: "Other",
    };
    const symbols = { shop:"shop", gacha:"gacha", trade:"trade", quest:"ranking", inventory:"inventory",
      social:"friends", account:"profile", other:"activity" };
    const choices = purchases ? {shop:"Shop", gacha:"Gacha", trade:"Marketplace"} : categories;
    const search = field(purchases ? "Search purchases" : "Search activity", "search", 120),
      type = pick("Category", {all:"All categories", ...choices}, "all"),
      from = field("From date","date"), to = field("To date","date"),
      clear = B("Reset", reset, "btn link mini"),
      output = D("log-entries"), summary = E("small","log-count"), footer = D("log-footer"),
      dates = D("log-dates", E("label","","From",from), E("label","","To",to)),
      datesButton = B("Dates",() => {
        dates.hidden = !dates.hidden;
        datesButton.setAttribute("aria-expanded",String(!dates.hidden));
        if (!dates.hidden) from.focus();
      },"btn","calendar");
    dates.hidden = true;
    datesButton.setAttribute("aria-expanded","false");
    summary.setAttribute("role","status");
    const panel = E("section","log-timeline",
      purchases ? h("Purchase history") : null,
      D("journal-filters",D("searchfield",icon("search"),search),type,datesButton,clear,summary),
      dates,output,footer);
    host.replaceChildren(panel);

    const loaded = [];
    let page = 0, pending, more = true, generation = 0, debounce;
    const clock = new Intl.DateTimeFormat("en-GB",{timeStyle:"short"});
    const day = new Intl.DateTimeFormat("en-GB",{weekday:"short", month:"short",day:"numeric",year:"numeric"});
    function entry(a, stamp) {
      const time = E("time","",clock.format(stamp));
      time.dateTime = stamp.toISOString();
      time.title = when(a.time);
      const kind = Object.hasOwn(categories,a.category) ? a.category : "other";
      const structured = a.itemId && a.quantity > 0 && Number.isFinite(a.cost);
      const marker = structured ? art(0,a.itemId,"sm") : D("log-symbol",icon(symbols[kind]));
      const label = structured ? (a.name || "Item #" + a.itemId) + " × " + money(a.quantity) : a.action;
      const body = D("log-body",E("strong","",label));
      if (structured) {
        const unit = a.quantity > 1 && a.cost % a.quantity === 0 ? " · " + money(a.cost/a.quantity) + " coins each" : "";
        body.append(hint(a.action + " · #" + a.itemId + unit));
      } else if (a.detail) body.append(hint(a.detail));
      const total = structured ? D("log-total",
        E("strong","",icon("coins"), money(a.cost) + " coins"),
        Number.isFinite(a.balance) ? hint("Balance after · " + money(a.balance)) : null) : null;
      const row = E("li","log-entry",time,marker,E("span","log-kind",categories[kind]),body,total);
      row.dataset.category = kind;
      return row;
    }
    function reset() {
      search.value = from.value = to.value = "";
      type.value = "all";
      search.focus();
      return render(0);
    }
    function fetchMore() {
      // Share an in-flight cursor when the player edits filters while a page is loading.
      if (!pending) {
        const before = loaded.at(-1)?.id;
        pending = api(route, before ? {before} : {}).then(({rows,hasMore}) => {
          if (!Array.isArray(rows) || (hasMore && !rows.length) || rows.some((r,i) =>
            !Number.isSafeInteger(r.id) || r.id <= 0 || r.id >= (i ? rows[i-1].id : before ?? Infinity)))
            throw Error("The server returned an invalid history page.");
          loaded.push(...rows);
          more = !!hasMore;
        }).finally(() => { pending = null; });
      }
      return pending;
    }
    function pager(hasNext) {
      const turn = async next => {
        await render(next);
        if (panel.isConnected) panel.scrollIntoView({block:"start"});
      };
      const prev = B("Newer",() => turn(page-1),"btn mini","back"),
        next = B("Older",() => turn(page+1),"btn mini","arrow");
      prev.disabled = page === 0;
      next.disabled = !hasNext;
      return D("log-pagination",prev,hint("Page " + (page+1)),next);
    }
    async function render(index) {
      clearTimeout(debounce);
      const request = ++generation, active = () => request === generation && place === ticket && panel.parentNode === host;
      const text = search.value.toLowerCase().trim(), category = type.value;
      const filtered = !!(text || category !== "all" || from.value || to.value);
      clear.hidden = !filtered;
      datesButton.classList.toggle("on",!!(from.value || to.value));
      datesButton.lastChild.textContent = from.value || to.value ?
        (from.value || "…") + " – " + (to.value || "…") : "Dates";
      from.max = to.value;
      to.min = from.value;
      footer.replaceChildren();
      output.replaceChildren();
      if (from.value && to.value && from.value > to.value) {
        summary.textContent = "Check your dates";
        output.append(D("log-empty","Choose an end date on or after the start date."));
        return;
      }
      const start = from.value ? +new Date(from.value+"T00:00:00") : -Infinity;
      const end = to.value ? +new Date(to.value+"T23:59:59.999") : Infinity;
      const matches = a => a.time*1000 >= start && a.time*1000 <= end &&
        (category === "all" || category === a.category) && (!text ||
          [a.action,a.detail,a.name,a.itemId,a.quantity,a.cost,a.balance].join(" ").toLowerCase().includes(text));
      const stop = (index+1)*size;
      const selected = filtered ? loaded.filter(matches) : loaded;
      try {
        // A sparse category or old date may have no matches in the first 100 rows.
        // Look one match ahead for filtered pages without imposing a limit on history depth.
        while (more && selected.length < stop + Number(filtered)) {
          summary.textContent = filtered ? "Searching " + money(loaded.length) + " entries…" : "Loading…";
          const offset = loaded.length;
          await fetchMore();
          if (!active()) return;
          if (filtered) selected.push(...loaded.slice(offset).filter(matches));
        }
      } catch (error) {
        if (!active()) return;
        summary.textContent = "History unavailable";
        output.append(D("log-empty",hint(error.message), B("Retry",() => render(index),"btn mini","refresh")));
        if (index > 0) footer.append(B("Newer",() => render(index-1),"btn mini","back"));
        return;
      }
      if (!active()) return;
      page = index;
      const shown = selected.slice(page*size,stop), next = selected.length > stop || more;
      if (!shown.length) {
        summary.textContent = "";
        output.append(D("log-empty",icon(purchases?"receipt":"activity"),
          h(filtered ? "No matching entries" : purchases ? "No purchases yet" : "No activity yet",3),
          filtered ? B("Clear filters", reset,"btn mini") :
            hint(purchases ? "Your purchases and draws will appear here." : "Play online to see your game activity here.")));
        return;
      }
      const count = money(page*size+1) + "–" + money(page*size+shown.length);
      const noun = purchases ? "purchases" : "entries";
      summary.textContent = !next && !page ? (shown.length === 1 ? (purchases ? "1 purchase" : "1 entry") :
        money(shown.length) + " " + noun) : count + (more ? "" : " of " + money(selected.length)) + " " + noun;
      if (page || next) output.append(pager(next));
      let lastDay, group;
      for (const a of shown) {
        const stamp = new Date(a.time * 1000), date = day.format(stamp);
        if (lastDay !== date) {
          lastDay = date;
          group = E("ul","log-day");
          const label = E("h3","log-date",
            E("b","",String(stamp.getDate()).padStart(2,"0")),
            E("span","",stamp.toLocaleDateString("en-GB",{month:"short",year:"numeric"})),
            E("small","",stamp.toLocaleDateString("en-GB",{weekday:"long"})));
          const block = E("section","journal-day",label,group);
          block.setAttribute("aria-label",date);
          output.append(block);
        }
        group.append(entry(a,stamp));
      }
      if ((page || next) && shown.length > 8) footer.append(pager(next));
      if (panel.isConnected) watch(output);
    }
    search.oninput = () => {
      clearTimeout(debounce);
      generation++;
      debounce = setTimeout(() => render(0),200);
    };
    search.onsearch = type.onchange = from.onchange = to.onchange = () => render(0);
    await render(0);
  }

  async function orderHistory(host) {
    await logTimeline(host,true);
  }

  async function activity() {
    const timeline = D("log-stream"), bar = D("chips log-tabs"), results = D("log-results");
    const [p] = await Promise.all([api("profile"), offline ? null : logTimeline(timeline)]);
    const kinds = {teams:"Recent teams", gifts:"Gifts", missions:"Missions", history:"Quest history"};
    const keys = Object.keys(kinds).filter(k => Array.isArray(p[k]));
    const q = p.progress, byline = row(avatar(p.person),p.person.name,
      q?.playSeconds != null ? E("span","",playTime(q.playSeconds)) : null);
    const header = D("journal-cover",D("grow",h("Game log",1),byline),
      offline ? refreshLocal(p) : B("Refresh",() => go("activity"),"btn","refresh"));

    const cardById = new Map((p.cards || []).map(card => [card.id,card]));
    function record(key,a) {
      const label = a.name || "Stage " + a.stage;
      if (key === "history")
        return D("log-record",offline ? D("log-emblem",icon(a.kind==="battle" ? "ranking" : "note")) : null,
          D("grow",h(label,3),hint([a.area,a.kind].filter(Boolean).join(" · "))),
          tag(a.status,a.status === "cleared" ? "green" : ""));
      if (key === "gifts")
        return D("log-record",art(a.kind,a.id,"sm"),D("grow",h(a.subject || label,3),
          a.subject ? hint(label) : null),tag("× " + money(a.quantity)));
      if (key === "missions") {
        const r = a.reward;
        return D("log-record log-mission",D("grow stack smallgap",
          D("row apart",h(a.title,3),a.claimed ? tag("Claimed","green") : null),
          a.description ? hint(a.description) : null,stat("Progress",a.progress,a.target,"green"),
          r ? D("row",art(r.kind,r.id,"sm"),hint(r.name + " × " + money(r.quantity))) : null));
      }
      const team = D("log-team");
      for (const uid of a.cards || []) {
        const card = cardById.get(uid);
        if (!card) continue;
        const b = B("",() => inspect(card,-1,p),"log-member");
        b.append(art(-1,card.characterId,"sm"),E("span","",card.name));
        b.title = card.name;
        team.append(b);
      }
      return D("log-record",D("grow",h(label,3),a.area ? hint(a.area) : null,team));
    }
    if (offline) {
      const photos=albumRows(p).length;
      const stats = D("log-stats",stat("Stages cleared",q?.cleared,q?.totalStages),
        D("log-metric",icon("ranking"),D("",hint("Battle wins"),h(money(q?.wins)))),
        B(D("log-metric",icon("camera"),D("grow",hint("Photo cards"),h(money(photos))),icon("arrow")),
          ()=>go("gallery"),"log-album"));
      const search=field("Search quests","search",60), list=D("log-records");
      const status=pick("Result",{all:"All results",cleared:"Cleared",active:"Active",failed:"Failed",aborted:"Aborted"},"all");
      const controls=D("journal-filters",D("searchfield",icon("search"),search),status);
      let tab="history";
      function paint() {
        const data=p[tab] || [], term=search.value.trim().toLowerCase();
        const matches=data.filter(a=>
          (tab==="teams" || status.value==="all" || a.status===status.value) &&
          [a.name,a.stage,a.area,a.kind,...(a.cards || []).map(id=>cardById.get(id)?.name)]
            .some(v=>String(v || "").toLowerCase().includes(term)));
        status.hidden=tab==="teams";
        search.placeholder=tab==="teams" ? "Search teams or quests" : "Search quests";
        search.setAttribute("aria-label",search.placeholder);
        controls.hidden=!data.length;
        for (const button of bar.children) {
          const selected=button.dataset.tab===tab;
          button.classList.toggle("on",selected);
          button.setAttribute("aria-pressed",selected);
        }
        list.replaceChildren(...matches.map(entry=>record(tab,entry)));
        if (!matches.length) list.append(D("log-blank",icon(tab==="teams"?"friends":"activity"),
          h(data.length?"No matching results":tab==="teams"?"No teams recorded":"No quests recorded",3),
          hint(data.length?"Try a different search or filter.":tab==="teams"?
            "Complete a battle to see the cards in your team here.":"Play a quest offline to see your results here.")));
        if (list.isConnected) watch(list);
      }
      for (const key of ["history","teams"]) {
        const b=B(kinds[key],()=>{tab=key;search.value="";status.value="all";paint();},"",key==="teams"?"friends":"activity");
        b.dataset.tab=key;
        b.append(E("span","tab-count",money(p[key]?.length)));
        bar.append(b);
      }
      search.oninput=paint;
      status.onchange=paint;
      paint();
      return [D("log-summary",header,stats),D("local-log",bar,controls,list)];
    }
    function section(key) {
      const data = p[key], list = D("log-records");
      const block = E("section","log-section",h(kinds[key]),list);
      const empty = {teams:"Complete a quest to see the team you used.", gifts:"No gifts yet.",
        missions:"No missions recorded.", history:"No quests recorded."};
      if (!data.length) list.append(hint(empty[key]));
      let limit = 0;
      function append() {
        const end = Math.min(data.length,limit+36);
        for (;limit<end;limit++) list.append(record(key,data[limit]));
        if (limit === data.length) more.remove();
        if (list.isConnected) watch(list);
      }
      const more = B("Show more",append,"btn link mini log-more","plus");
      block.append(more);
      append();
      return block;
    }
    function select(key) {
      for (const b of bar.children) {
        const selected = b.dataset.tab === key;
        b.classList.toggle("on",selected);
        b.setAttribute("aria-pressed",String(selected));
      }
      if (key === "all") {
        results.replaceChildren(timeline);
      } else results.replaceChildren(section(key));
      if (results.isConnected) {
        followTab(bar);
        watch(results);
      }
    }
    for (const key of ["all",...keys]) {
      const glyph = {all:"activity",teams:"groups",gifts:"gift",missions:"star",history:"ranking"}[key];
      const b = B(key === "all" ? "All" : kinds[key],() => select(key),"",glyph);
      b.dataset.tab = key;
      if (key !== "all") b.append(E("span","tab-count",money(p[key].length)));
      bar.append(b);
    }
    select("all");
    return [header,keys.length ? bar : null,results];
  }
  // Cut stones are drawn at their display size so WebView and the public Club
  // can show any pack in the server's catalogue without a sprite per price.
  function gemCluster(tier) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("class","gem-cluster");
    svg.setAttribute("viewBox","0 0 170 100");
    svg.setAttribute("aria-hidden","true");
    const shape = (parent,tag,attrs) => {
      const n = document.createElementNS(svg.namespaceURI,tag);
      for (const [k,v] of Object.entries(attrs)) n.setAttribute(k,v);
      parent.append(n);
      return n;
    };
    const stone = (x,y,scale,rotate) => {
      const group = shape(svg,"g",{transform:"translate("+x+" "+y+") rotate("+rotate+") scale("+scale+")"});
      const facet = (d,fill) => shape(group,"path",{d,fill});
      shape(group,"path",{d:"M-42 -9 -24 -30H24L42 -9 0 33Z",fill:"#7295f8",stroke:"#fff","stroke-width":4});
      facet("M-42 -9 -24 -30H24L42 -9Z","#d6fcff");
      facet("M-42 -9 -24 -30 -17 -9Z","#71ddf1");
      facet("M-24 -30H0L-17 -9Z","#b6fff9");
      facet("M24 -30 42 -9H17Z","#a393fc");
      facet("M0 -30 24 -30 17 -9Z","#89c9ff");
      facet("M-17 -9 0 -30 17 -9Z","#fff");
      facet("M-42 -9H-17L0 33Z","#6370e6");
      facet("M-17 -9H17L0 33Z","#74e1f7");
      facet("M-17 -9 6 9 0 33Z","#80a0ff");
      facet("M17 -9H42L0 33Z","#995cd4");
      facet("M0 33 17 -9 23 0Z","#e2a8ff");
      facet("M-42 -9H42L-17 -6Z","#fff");
      facet("M-20 -23 -17 -12 -7 -9 -17 -6 -20 5 -23 -6 -34 -9 -23 -12Z","#fff");
    };
    if (tier >= 3) { stone(45,34,.5,-25); stone(124,29,.46,23); }
    if (tier >= 4) { stone(21,62,.32,-29); stone(146,58,.38,32); }
    stone(85,51,tier === 0 ? .9 : 1.07,0);
    if (tier >= 1) stone(48,69,.55,-17);
    if (tier >= 2) stone(119,68,.65,19);
    for (const [x,y,r] of [[22,29,6],[133,13,5],[149,78,4],[67,10,3]]) {
      shape(svg,"path",{d:"M0 -1 .22 -.22 1 0 .22 .22 0 1 -.22 .22 -1 0 -.22 -.22Z",
        transform:"translate("+x+" "+y+") scale("+r+")",fill:"white"});
    }
    return svg;
  }
  function gemPack(pack, currency, tier) {
    const price = new Intl.NumberFormat(undefined,{style:"currency",currency}).format(pack.cents / 100);
    const label = money(pack.gems) + (pack.gems === 1 ? " gem" : " gems");
    const button = B("",() => {
      show("Gem packs",D("pack-notice",gemCluster(tier),h(label + " · " + price,3),
        E("strong","","This server does not accept payments and never will."),
        E("p","","These packs are here to recreate the original game’s shop. The prices are for display only."),
        B("Got it",()=>dialog.close(),"btn primary")));
    },"gem-pack");
    button.setAttribute("aria-label",label+" · "+price+" · Display only");
    button.setAttribute("aria-haspopup","dialog");
    button.dataset.tier = tier;
    button.append(D("gem-art",gemCluster(tier)),D("gem-quantity",E("b","",money(pack.gems)),pack.gems===1?"gem":"gems"),
      D("gem-price",price,icon("info")));
    return button;
  }
  async function shop(mode = "coins") {
    const heading = D("shop-heading", h("Shop", 1), hint(mode === "history" ?
      "Review purchases made with your account." : mode === "coins" ?
      "Find upgrade materials, energy and film." : "Claim free gems and preview the original packs."));
    const switches = D(
      "chips",
      B("Coin Shop", () => go("shop"), mode === "coins" ? "on" : "", "coins"),
      B("Gem Shop", () => go("shop", "gems"), mode === "gems" ? "on" : "", "gems"),
      B("Purchase history", () => go("shop","history"), mode === "history" ? "on" : "", "receipt"),
    );
    switches.classList.add("shop-tabs");
    if (mode === "history") {
      const orders = D("");
      await orderHistory(orders);
      return [heading, switches, orders];
    }
    if (mode === "gems") {
      const result = await api("gems"), packs = D("gem-shelf");
      for (const [i,pack] of (result.gem_packs || []).entries()) {
        const tier = Math.round(i * 4 / Math.max(1,result.gem_packs.length - 1));
        packs.append(gemPack(pack,result.pack_currency,tier));
      }
      const claim = B(
        "Claim gems",
        () =>
          amount("Claim free gems", result.remaining, 1, "gems", 0, async (n, receipt) => {
            await api("claim", { amount: n, receipt });
            await go("shop", "gems");
            toast(money(n) + " gems added.");
          }),
        "btn primary",
      );
      claim.disabled = !result.enabled || result.remaining < 1;
      const allowance = result.enabled ?
        money(result.remaining) + " of " + money(result.limit) + " left this " + result.period : "Claims are disabled";
      return [heading,switches,
        D("gem-pass",D("pass-icon",icon("gift")),D("grow",h("Free gems"),E("b","",allowance),
          result.enabled ? hint("Resets " + when(result.reset)) : null),claim),
        packs.childElementCount ? D("gem-display",D("row apart",h("Gem packs"),row(icon("info"),
          hint("Display only · No payments"))),packs) : null,
      ];
    }
    const stock = await api("shop"),
      filter = pick("Show items", {all:"All items",owned:"Owned",new:"Not owned",afford:"Affordable"}),
      categories = [...new Set(stock.offers.map(a=>a.category).filter(Boolean))].sort(),
      category = pick("Item type", {all:"All types", ...Object.fromEntries(categories.map(t=>[t,t]))}),
      layout = D("view-mode"),
      list = D("grid stock"),
      count = hint(""),
      search = field("Item name or number", "search"),
      order = pick("Sort by", { game: "Shop order", low: "Lowest price", name: "Name", own: "Fewest owned" });
    search.className = "grow";
    search.placeholder = "Find an item or effect";
    count.setAttribute("aria-live","polite");
    for (const kind of ["grid","list"]) {
      const btn = B("", () => {
        list.dataset.layout = kind;
        for (const b of layout.children) b.setAttribute("aria-pressed", b === btn);
      }, kind,kind);
      btn.setAttribute("aria-label",kind === "grid" ? "Grid view" : "List view");
      layout.append(btn);
    }
    list.dataset.layout = "grid";
    for (const b of layout.children) b.setAttribute("aria-pressed",b.classList.contains("grid"));
    function paint() {
      list.replaceChildren();
      const matches = stock.offers.filter((a) =>
        (filter.value === "all" || (filter.value === "owned" && a.count > 0) ||
         (filter.value === "new" && !a.count) || (filter.value === "afford" && (a.maxQuantity ?? (stock.balance >= a.price)) > 0)) &&
        (category.value === "all" || category.value === a.category) &&
        [a.name,a.id,a.description,a.category].join(" ").toLowerCase().includes(search.value.trim().toLowerCase()),
      );
      if (order.value === "low") matches.sort((a, b) => a.price - b.price);
      if (order.value === "own") matches.sort((a, b) => a.count - b.count);
      if (order.value === "name") matches.sort((a, b) => a.name.localeCompare(b.name));
      count.textContent = matches.length + " of " + stock.offers.length + " items";
      for (const a of matches) {
        const b = B(
          "",
          () =>
            amount(
              a.name,
              a.maxQuantity ?? Math.min(999999999 - a.count, Math.floor(stock.balance / a.price)),
              a.price,
              "coins",
              a.id,
              async (n, receipt) => {
                const result = await api("buy", { offer: a.offer, quantity: n, receipt });
                if (!list.isConnected) return;
                // The receipt includes the authoritative catalog and balance.
                // Keep the search, sort order and scroll position across purchases.
                Object.assign(stock, Array.isArray(result.offers) ? result : await api("shop"));

                const top = window.scrollY;
                dialog.close();
                paint();
                window.scrollTo(0, top);
                const owned = stock.offers.find((item) => item.id === a.id)?.count;
                toast(
                  a.name +
                    " × " +
                    money(n) +
                    " added" +
                    (owned != null ? " · " + money(owned) + " owned" : ""),
                );
              },
              a, stock.balance,
            ),
          "tile",
        );
        b.dataset.rarity = a.rarity || 1;
        b.append(
          D("item-art", art(0,a.id), a.rarity ? tag(rarityLabel(a.rarity),"rank-"+a.rarity) : null),
          D("product",a.category ? E("span","item-category",a.category) : null,E("b","",a.name),
            a.description ? hint(a.description) : null),
          D("item-bottom",hint(a.weeklyLimit ? "Weekly limit · "+a.weeklyLimit : money(a.count)+" owned"),
            D("cost",icon("coins"), money(a.price))),
        );
        b.setAttribute("aria-label",a.name+" · "+money(a.price)+" coins");
        list.append(b);
      }
      if (!matches.length)
        list.append(D("empty", !stock.enabled ? "The Coin Shop is closed." : "No items found."));
      watch(list);
    }
    search.oninput = paint;
    order.onchange = filter.onchange = category.onchange = paint;
    paint();
    return [
      heading, switches,
      D("catalog-tools",D("searchfield", icon("search"), search), category,filter,order,count,layout),
      list,
    ];
  }
  function amount(name, max, price, unit, id, order, item, balance) {
    const input = field("Quantity", "number"), summary = D("order-summary"), transaction = receipt();
    input.min = 1;
    input.max = Math.max(1,max);
    input.value = 1;
    input.disabled = max < 2;
    const change = n => { input.value = Math.max(1,Math.min(max,n)); paint(); };
    const less = B("−", () => change(Math.ceil(Number(input.value))-1)),
      more = B("+", () => change(Math.floor(Number(input.value))+1)),
      most = B("Max", () => change(max)),
      review = B(id ? "Review purchase" : "Review claim", () => render(true), "btn primary");
    less.setAttribute("aria-label","Decrease quantity");
    more.setAttribute("aria-label","Increase quantity");
    const detail = D("order-detail", art(0,id || 5, "lg"), D("stack",
      item ? row(tag(item.category || "Item"), item.rarity ? tag(rarityLabel(item.rarity),"rank-"+item.rarity) : null,
        hint(money(item.count)+" owned")) : null,
      D("wrap",item?.description || (id ? "Add this item to your inventory." : "Choose how many free gems to add to your balance.")),
      item?.weeklyLimit ? hint("Limit of "+item.weeklyLimit+" per week") : null));
    const line = (text,value,cls="") => D("row apart "+cls, E("span","",text), E("b","",value));
    function paint() {
      const n = Number(input.value), valid = Number.isInteger(n) && n >= 1 && n <= max;
      review.disabled = !valid;
      less.disabled = max < 2 || n <= 1;
      more.disabled = most.disabled = max < 2 || n >= max;
      if (!valid) {
        summary.replaceChildren(hint(max ? "Choose a whole number between 1 and "+money(max)+"." :
          balance < price ? "You need "+money(price-balance)+" more coins for this item." : "No space for more of this item."));
        return;
      }
      summary.replaceChildren(...(id ? [
        line("Price per item",money(price)+" coins"),
        line("Total for "+money(n),money(price*n)+" coins","sum"),
        line("Balance after purchase",money(balance)+" → "+money(balance-price*n)),
      ] : [line("You receive",money(n)+" gems","sum")]));
    }
    function render(checking) {
      if (checking && review.disabled) return;
      const n = Number(input.value);
      show(checking ? (id ? "Confirm purchase" : "Confirm claim") : name,
        ...(checking ? [h(name+" × "+money(n),3)] : []),
        detail,
        ...(checking ? [] : [D("quantity-line",
          D("", E("b","","Quantity"),hint("Up to "+money(max))),
          D("quantity-stepper",less,input,more,most))]),
        summary,
        checking ? D("row apart",B("Back",()=>render(false)), B(id?"Buy":"Claim",async (e,b)=>{
          b.disabled=true;
          try { await order(n,transaction); } finally { b.disabled=false; }
        },"btn primary")) : review);
      dialog.classList.add("checkout");
    }
    input.oninput = paint;
    input.onkeydown = e => { if (e.key==="Enter") review.click(); };
    paint();
    render(false);
  }
  async function gacha(selected) {
    const { gachas } = await api("gachas");
    const nav = D("draw-selector"), content = D("draw-content");
    const header = title("Gacha", B("Refresh", () => go("gacha",selected), "btn", "refresh"));
    if (!gachas.length) return [header, D("empty", "No draws are available right now.")];
    const name = a => a.name.replace(/ \(Local\)$/, "");
    for (const a of gachas) {
      const button = B("", () => select(a), "draw-choice");
      button.append(art(0,a.currencyId,"sm"), D("", E("b","",name(a)),
        hint(money(a.cost)+" "+a.currency+" per draw")));
      button.dataset.id = a.id;
      nav.append(button);
    }
    function select(a) {
      selected = a.id;
      for (const button of nav.children)
        button.setAttribute("aria-pressed",button.dataset.id === String(selected));
      const options = D("draw-actions");
      const max = Math.min(a.maxAffordable ?? a.max, a.remaining ?? a.max, a.cost ? Math.floor(a.balance/a.cost) : a.max);
      const sum = a.prizes.reduce((n, p) => n + p.weight, 0);
      const rate = p => {
        const chance = p.chance ?? 100*p.weight/sum;
        return chance>0 && chance<.0001 ? "<0.0001%" : chance.toLocaleString("en-US",{maximumFractionDigits:4})+"%";
      };
      const info = p => (p.description || "").split("\n").filter(t=>t!==label(p)).join(" ");
      const prize = p => D("prize-detail", art(p.kind,p.id),
        D("prize-copy", row(E("b","",label(p)),tag("×"+money(p.quantity)),p.rarity?tag(rarityLabel(p.rarity),"rank-"+p.rarity):null),
        info(p)?hint(info(p)):null, p.owned!=null?hint(money(p.owned)+" owned"):null),
        E("b","prize-rate",rate(p)));
      const odds = () => {
        const list = D("rate-table");
        const search = field("Find a prize","search");
        const paint = () => {
          const term = search.value.toLowerCase().trim();
          const found = a.prizes.filter(p=>(label(p)+" "+info(p)).toLowerCase().includes(term));
          list.replaceChildren(...found.map(prize));
          if (!found.length) list.append(D("empty","No matching prizes."));
          watch(list);
        };
        search.oninput=paint;
        paint();
        show("Drop rates",h(name(a),3),hint("Each percentage is the chance of receiving that reward in a single draw."),
          ...(a.prizes.length>6?[D("searchfield",icon("search"),search)]:[]),list);
        dialog.classList.add("rates");
      };
      function choose(n) {
        const id = receipt();
        confirm(
          "Confirm draw",
          D("stack",D("order-detail",art(0,a.currencyId,"lg"),
            D("stack",h(name(a)+" × "+money(n),3),hint(money(a.cost)+" "+a.currency+" per draw"))),
            D("order-summary",D("row apart sum", "Total",E("b","",money(a.cost*n)+" "+a.currency)),
            D("row apart",hint("Balance after draw"),E("b","",money(a.balance)+" → "+money(a.balance-a.cost*n))))),
          "Draw now",
          async () => {
            const result = await api("draw", { offer: a.id, quantity: n, receipt: id });
            const grid = D("draw-results");
            for (const [i, p] of result.rewards.entries()) {
              const tile = D(
                "tile pull",
                p.rarity ? tag(rarityLabel(p.rarity),"rank-"+p.rarity) : null,
                art(p.kind, p.id),
                E("b", "", label(p)),
                tag("× " + p.quantity),
                p.toBox ? hint("Sent to Gifts") : null,
              );
              tile.style.animationDelay = Math.min(9, i) * 0.065 + "s";
              grid.append(tile);
            }
            await go("gacha",a.id);
            show(
              "Your draw",
              wallet(result.wallet),
              grid,
              B("Done", () => dialog.close(), "btn primary"),
            );
          },
          "primary",
        );
      }
      for (const n of new Set([1,Math.max(1,a.max)])) {
        const b = B("Draw ×"+money(n),()=>choose(n),n===1 && a.max>1 ? "btn" : "btn primary");
        b.title = money(a.cost*n)+" "+a.currency;
        b.append(E("span","draw-cost",art(0,a.currencyId,"currency"), money(a.cost*n)));
        b.disabled = n > max;
        options.append(b);
      }
      if (a.max > 2) {
        const more = B("More…", () => {
          const count = field("Draw quantity", "number"), cost = h("", 3);
          count.min = "1";
          count.max = String(max);
          count.value = String(Math.min(2, max));
          const review = B("Review draw", () => {
            if (count.checkValidity() && !review.disabled) choose(Number(count.value));
          }, "btn primary");
          function total() {
            const n = Number(count.value);
            review.disabled = !Number.isInteger(n) || n < 1 || n > max;
            cost.textContent = review.disabled ? "Choose 1 to " + max :
              "Total · " + money(n*a.cost) + " " + a.currency;
          }
          count.oninput = total;
          count.onkeydown = (e) => { if (e.key === "Enter") review.click(); };
          total();
          show(a.name, hint("Number of draws · 1 to " + max),
            D("quantity-stepper",B("−", () => { count.stepDown(); total(); }), count,
              B("+", () => { count.stepUp(); total(); }),
              B("Max", () => { count.value = max; total(); })), D("row apart", cost, review));
          count.focus();
          count.select();
        });
        more.disabled = max < 1;
        options.append(more);
      }
      const sample = [...a.prizes].sort((x,y)=>(y.rarity||0)-(x.rarity||0));
      const featured = sample.length>2 ? [sample[1],sample[0],sample[2]] : sample.slice(0,1);
      const showcase = D("draw-art",...featured.map(p=>D("draw-token",art(p.kind,p.id),
        p.rarity ? tag(rarityLabel(p.rarity),"rank-"+p.rarity) : null)));
      showcase.setAttribute("aria-hidden","true");
      const card = D("draw-banner",
        D("draw-copy",D("draw-eyebrow",icon("spark"), a.type==="ticket"?"Ticket exchange":
          a.type==="ssr"?"Guaranteed SSR":a.type==="friend"?"Friend Points":"Prize draw"),
          h(name(a)),a.description?D("wrap",a.description):null),
        showcase,
        D("draw-wallet",art(0,a.currencyId,"sm"),D("",hint("Your balance"),E("b","",money(a.balance)+" "+a.currency)),
          a.remaining!=null ? tag(money(a.remaining)+(a.period==="day"?" remaining today":" remaining")):null),
        options);
      card.dataset.pool = a.type || "custom";
      const grid = D("prize-grid");
      let limit=0;
      const more = B("Show more prizes",render,"btn");
      function render() {
        more.remove();
        grid.append(...a.prizes.slice(limit,limit+12).map(prize));
        limit+=12;
        if (limit<a.prizes.length) grid.append(more);
        watch(grid);
      }
      content.replaceChildren(card,
        ...(max<1 ? [hint(a.remaining===0 ? "You have reached the draw limit." : "You need more "+a.currency+" to draw.")] : []),
        D("row apart",row(h("Rewards"),tag(money(a.prizes.length))),B("Drop rates",odds,"btn","list")),grid);
      render();
      watch(content);
    }
    select(gachas.find(a=>a.id===selected) || gachas[0]);
    return [header,nav,content];
  }
  async function link() {
    if (host) {
      const code = h(""),
        help = hint(""),
        panel = D(
          "panel stack",
          h("Connect a browser"),
          D("", "Open /club/ on your server’s website, choose Sign in and enter this one-time code."),
          code,
          help,
        );
      const generate = B(
        "Get link code",
        async () => {
          const result = await api("link");
          linkCode = result.pairing;
          expires = Date.now() + 300000;
          code.textContent = linkCode.match(/.{4}/g).join("-");
          help.textContent = "Expires in 5 minutes. Only enter this on your own server.";
          generate.textContent = "Replace code";
        },
        "btn primary",
        "link",
      );
      panel.append(row(generate));
      return [
        title("Browser access"),
        panel,
        D(
          "panel stack",
          h("Connected browsers"),
          hint("Signing out here leaves your game and launcher connected."),
          row(
            B(
              "Sign out all browsers",
              () =>
                confirm(
                  "Sign out all browsers?",
                  "Unused codes will expire as well.",
                  "Sign out",
                  async () => {
                    await api("revoke");
                    linkCode = "";
                    go("link");
                    toast("Browser sessions closed.");
                  },
                  "remove",
                ),
              "btn remove",
            ),
          ),
        ),
      ];
    }
    if (me)
      return [
        title("Account"),
        D(
          "panel stack",
          h(me.name),
          hint("Friend code · " + me.code),
          row(
            B(
              "Sign out",
              async () => {
                await api("logout");
                drafts.clear();
                await welcome();
                go("people");
              },
              "btn remove",
            ),
          ),
        ),
      ];
    const input = field("XXXX-XXXX-XXXX-XXXX", "text", 32);
    input.autocomplete = "one-time-code";
    const sign = B(
      "Connect",
      async () => {
        await api("login", { pairing: input.value });
        await welcome();
        await go("profile");
      },
      "btn primary",
    );
    input.onkeydown = (e) => {
      if (e.key === "Enter") sign.click();
    };
    return [
      title("Sign in"),
      D(
        "panel stack",
        h("Use your game account"),
        D(
          "",
          "In the Windows launcher, open your profile, choose Link browser, then Get link code. You only need to register in the game once.",
        ),
        E("label", "", "One-time code"),
        row(input, sign),
        hint("This browser stays connected for up to seven days, or until the game server restarts."),
      ),
    ];
  }
  async function settings() {
    const themeButtons = D("theme-choices");
    for (const [name, light] of [["Sakura · Dark", false], ["Studio · Light", true]]) {
      const current = document.body.classList.contains("studio") === light;
      const btn = B(name, () => changeTheme(light), "btn" + (current ? " on" : ""), "settings");
      btn.dataset.studio = light;
      btn.setAttribute("aria-pressed", current);
      themeButtons.append(btn);
    }
    const choices = D("chips");
    const select = async (enabled) => {
      const result = await api("suit", { enabled });
      suit = result.baseSuit;
      cache.clear();
      await go("settings");
      toast("Saved. Restart the game to change the outfit.");
    };
    choices.append(
      B("Base suit", () => select(true), suit ? "on" : ""),
      B("Original", () => select(false), suit ? "" : "on"),
    );
    return [
      title("Appearance"),
      D("panel stack", h("Theme"), themeButtons,
        hint(host ? "Shared with the launcher and server administration." : "Saved in this browser.")),
      host && D(
        "panel stack",
        h("Base suit"),
        D("", "Outfit 33 · Color 1"),
        D(
          "",
          "Use a solid navy sports suit on all eight characters. The matching collar also covers Color 0. Your inventory stays intact.",
        ),
        choices,
        hint("Applies to this PC the next time you launch the game."),
      ),
    ];
  }
  let initialStudio = !host || document.body.classList.contains("studio");
  if (!host) {
    try { initialStudio = localStorage.getItem("tlr-theme") !== "sakura"; } catch {}
    window.addEventListener("storage", (e) => { if (e.key === "tlr-theme") theme(e.newValue !== "sakura"); });
  }
  theme(initialStudio);
  $("brand").onclick = () => go(me ? "profile" : "people");
  // Club transactions share the native wallet. Each confirmation keeps one
  // receipt through retries, including a lost response after a successful debit.
  function exchangeReview(label, body, ok, op, terms, done, next, style = "primary") {
    const order = { ...terms, receipt: receipt() }, page = place;
    confirm(label, body, ok, async () => {
      const result = await api(op, order);
      if (page !== place) return;
      dialog.close();
      toast(done);
      return next(result);
    }, style);
  }

  function exchangeAmount(label, max, initial = 1, useMax = false) {
    const input = field(label, "number"), minus = B("−", () => step(-1)), plus = B("+", () => step(1));
    const total = useMax ? B("Max", () => set(max)) : null;
    const node = D("exchange-step", minus, input, plus, total);
    input.min = 1;
    input.max = max;
    input.step = 1;
    input.inputMode = "numeric";
    input.value = Math.max(1, Math.min(initial, max));
    minus.setAttribute("aria-label", "Decrease " + label);
    plus.setAttribute("aria-label", "Increase " + label);
    function set(value) {
      input.value = value;
      input.oninput();
    }
    function step(n) {
      set(Math.min(max, Math.max(1, (Math.floor(input.valueAsNumber) || 0) + n)));
    }
    function quantity() {
      return input.validity.valid && input.value ? input.valueAsNumber : 0;
    }
    function enable() {
      minus.disabled = quantity() <= 1;
      plus.disabled = quantity() >= max;
      if (total) total.disabled = quantity() === max;
    }
    let changed = () => {};
    input.oninput = () => { enable(); changed(); };
    enable();
    return { node, quantity, listen(fn) { changed = fn; } };
  }

  const tradePair = (a, b) => D("exchange-pair", ...[a, b].map((x) => typeof x === "string" ? E("span", "", x) : x));
  const tradeFooter = (text, ...controls) => D("exchange-footer", hint(text), row(...controls));
  const tradeClosed = () => D("exchange-empty", "Trading and purchases are currently disabled by this server.");
  const tradePrice = (amount) => D("exchange-price", art(0, 1, "exchange-currency"), money(amount));
  const goodsTypes = {0:"Items", 1:"Outfits", 3:"Poses", 5:"Backgrounds", 6:"Accessories"};
  const sameGood = (a,b) => !!a && !!b && a.id === b.id && (a.kind || 0) === (b.kind || 0);
  function goodsInfo(item) {
    const id = item.item ?? item.id;
    const type = item.kind ? goodsTypes[item.kind] :
      ({1:"Eggs", 4:"Energy", 6:"Photo items", 7:"Tickets", 8:"Film"}[Math.floor(id / 1000)] || "Items");
    return [type, "#" + id, item.rarity ? rarityLabel(item.rarity) : ""].filter(Boolean).join(" · ");
  }
  function tradeItem(item, subtitle) {
    return D("exchange-item", art(item.kind || 0, item.item ?? item.id, "sm"), D("exchange-caption",
      E("strong", "", item.name), hint(goodsInfo(item)), subtitle && hint(subtitle)));
  }

  function goodsFilters(label, initial = "all") {
    const category = pick(label + " category", {}, undefined);
    const rarity = pick(label + " rarity", {}, undefined);
    category.add(new Option("All categories", "all"));
    rarity.add(new Option("All rarities", "all"));
    for (const [k,v] of Object.entries(goodsTypes)) category.add(new Option(v, k));
    for (const n of [4,3,2,1,0]) rarity.add(new Option(rarityLabel(n), String(n)));
    category.value = String(initial);
    const filters = () => ({
      ...(category.value === "all" ? {} : {kind:Number(category.value)}),
      ...(rarity.value === "all" ? {} : {rarity:Number(rarity.value)}),
    });
    return {category, rarity, filters};
  }

  function exchangeGrid(items, selected, choose, heading = null) {
    const grid = D("exchange-grid"), search = field("Find an item", "search", 60);
    const {category, rarity, filters} = goodsFilters(heading || "Listing");
    const result = hint(""), count = 48;
    const prev = B("‹", () => paint(start - count), "btn mini");
    const next = B("›", () => paint(start + count), "btn mini");
    prev.setAttribute("aria-label", "Previous items");
    next.setAttribute("aria-label", "Next items");
    const pages = D("exchange-pages", prev, result, next);
    const empty = D("exchange-empty", "No matching items.");
    let start = 0;
    function paint(offset) {
      const term = search.value.trim().toLowerCase(), f = filters();
      const matches = items.filter((item) =>
        (f.kind == null || item.kind === f.kind) && (f.rarity == null || item.rarity === f.rarity) &&
        (!term || (item.name + " " + goodsInfo(item)).toLowerCase().includes(term)));
      // Limit decoded icons and focusable controls even with a full v014 wardrobe.
      start = Math.max(0, Math.min(offset, Math.floor((matches.length - 1) / count) * count));
      grid.replaceChildren();
      for (const item of matches.slice(start, start + count)) {
        const amount = item.count == null ? "#" + item.id : "× " + money(item.count);
        const cell = B(null, () => {
          selected = item;
          for (const c of grid.children) c.setAttribute("aria-pressed", String(c === cell));
          choose(item);
        }, "exchange-cell");
        cell.title = item.name + " · " + goodsInfo(item) + (item.count == null ? "" : " · " + amount);
        cell.setAttribute("aria-label", cell.title);
        cell.setAttribute("aria-pressed", String(sameGood(item, selected)));
        cell.append(art(item.kind || 0, item.id, "sm"), hint(amount));
        grid.append(cell);
      }
      empty.hidden = !!matches.length;
      pages.hidden = matches.length <= count;
      prev.disabled = !start;
      next.disabled = start + count >= matches.length;
      result.textContent = money(start + 1) + "–" + money(start + grid.childElementCount) + " / " + money(matches.length);
      grid.scrollTop = 0;
      if (grid.isConnected) watch(grid);
    }
    search.oninput = category.onchange = rarity.onchange = () => paint(0);
    paint(Math.floor(items.indexOf(selected) / count) * count);
    const active = grid.querySelector('[aria-pressed="true"]');
    if (active && active !== grid.firstElementChild) requestAnimationFrame(() => {
      if (grid.isConnected) grid.scrollTop = Math.max(0, active.offsetTop - grid.clientHeight / 3);
    });
    return D("exchange-chooser", D("exchange-caption-row", heading && h(heading, 3), pages),
      D("exchange-filters", category, rarity, search), grid, empty);
  }

  async function coins() {
    const { wallet, rates, enabled } = await api("coinRates");
    const packs = D("exchange-rates"), after = D("exchange-pair");
    const review = B("Review exchange", () => {
      const {gems, coins} = selected;
      exchangeReview("Review exchange", stack(
        tradePair("You spend", row(art(0, 5, "exchange-currency"), gems + (gems === 1 ? " gem" : " gems"))),
        tradePair("You receive", tradePrice(coins)), hint("Applies to your online balance.")),
        "Exchange", "coinExchange", {gems, coins}, money(coins) + " coins added.", () => go("coins"));
    }, "btn primary", "trade");
    let selected;
    function select(rate) {
      selected = rate;
      const affordable = wallet.gems >= rate.gems;
      for (const [i, child] of Array.from(packs.children).entries())
        child.setAttribute("aria-pressed", String(rates[i] === rate));
      review.disabled = !enabled || !affordable;
      after.replaceChildren(hint("After exchange"), affordable ?
        row(tradePrice(wallet.coins + rate.coins), E("b", "", "· " + money(wallet.gems - rate.gems) + " gems")) :
        E("span", "exchange-warning", "Not enough gems."));
      if (after.isConnected) watch(after);
    }
    for (const rate of rates) {
      const pack = B(null, () => select(rate), "exchange-rate");
      pack.append(art(0, 1), h(money(rate.coins) + " coins"), row(art(0, 5, "exchange-currency"),
        rate.gems + (rate.gems === 1 ? " gem" : " gems")));
      packs.append(pack);
    }
    select(rates[0]);
    return [title("Get coins", tradePrice(wallet.coins)), !enabled && tradeClosed(),
      D("exchange-box", h("Exchange gems"), hint("Choose an amount to preview the exchange."), packs, after),
      tradeFooter("Only in-game gems are used. Payments are disabled.", review)];
  }

  async function sell(itemId = 0, kind = 0) {
    const {enabled, inventory, maxPrice, maxUnits} = await api("market", {tab:"mine"});
    const head = title("Sell an item", B("Marketplace", () => go("market"), "btn", "market"));
    if (!enabled) return [head, tradeClosed()];
    if (!inventory.length) return [head, D("exchange-empty", "You have no items available for sale.")];
    let active = itemId ? inventory.find((it) => it.id === itemId && it.kind === kind) : inventory[0], amount;
    if (!active) return [head, D("exchange-box", h("Item unavailable"),
      hint("Equipped, reserved and personal items cannot be listed."), row(B("Choose another item", () => go("sell"))))];
    const grid = exchangeGrid(inventory, active, choose);
    const selected = D("exchange-pair"), line = D("exchange-pair"), subtotal = D("exchange-pair");
    const left = E("b"), price = field("Price per item", "number");
    price.min = 1;
    price.max = maxPrice;
    price.step = 1;
    price.inputMode = "numeric";
    price.placeholder = "1 – " + money(maxPrice);
    price.oninput = update;
    const review = B("Review listing", () => {
      const quantity = amount.quantity(), unit = price.valueAsNumber;
      exchangeReview("Review listing", stack(tradePair(tradeItem(active), "× " + quantity),
          tradePair("Price per item", tradePrice(unit)), tradePair("Listing total", tradePrice(quantity * unit)),
          hint("Items will leave your inventory as soon as the listing goes live.")),
        "List for sale", "marketList", {item:active.id, kind:active.kind, quantity, price:unit}, "Listing published.",
        () => go("market", "mine"));
    }, "btn primary", "shop");
    function update() {
      const count = amount.quantity(), valid = price.value && price.validity.valid && count > 0;
      left.textContent = count ? money(active.count - count) : "—";
      subtotal.replaceChildren(hint("Listing total"), valid ? tradePrice(price.valueAsNumber * count) : "—");
      review.disabled = !valid;
      if (subtotal.isConnected) watch(subtotal);
    }
    function choose(item) {
      if (!sameGood(active, item)) price.value = "";
      active = item;
      amount = exchangeAmount("quantity", Math.min(maxUnits, item.count), 1, true);
      amount.listen(update);
      selected.replaceChildren(tradeItem(item, money(item.count) + " available"));
      line.replaceChildren(E("b", "", "Quantity"), amount.node);
      if (selected.isConnected) watch(selected);
      update();
    }
    choose(active);
    return [head, D("exchange-split exchange-listing",
      D("exchange-box", h("From your collection"), grid),
      D("exchange-box", h("Listing details"), selected, line,
        tradePair("Price per item", D("exchange-unit", art(0, 1, "exchange-currency"), price)),
        D("exchange-rule"), subtotal, tradePair(hint("Items left"), left))),
      tradeFooter("Listed items are reserved until sold or withdrawn.", review)];
  }

  function marketBuy(entry, stock, refresh) {
    const {id:listing, name, item, price, player} = entry;
    const available = Math.min(entry.quantity, Math.floor(stock.wallet.coins / price));
    if (!stock.enabled || !available) {
      show("Listing details", tradePair(tradeItem(entry), "× " + entry.quantity),
        tradePair("Unit price", tradePrice(price)), tradePair("You have", tradePrice(stock.wallet.coins)),
        stock.enabled ? D("exchange-pair", hint("Not enough coins."), B("Get coins", () => go("coins"), "btn", "coins"))
          : tradeClosed());
      return;
    }
    const amount = exchangeAmount("quantity", available, 1, true);
    const total = D("exchange-pair"), remainder = D("exchange-pair");
    const review = B("Review purchase", () => {
      const quantity = amount.quantity();
      exchangeReview("Review purchase", stack(
          tradePair(tradeItem(entry), "× " + quantity), tradePair("Seller", player.name + " · #" + player.code),
          tradePair("Total", tradePrice(quantity * price)),
          tradePair("Coins left", tradePrice(stock.wallet.coins - quantity * price))),
        "Buy now", "marketBuy", {listing, quantity, price}, "Purchase complete.", refresh);
    }, "btn primary", "market");
    function update() {
      const count = amount.quantity();
      review.disabled = !count;
      total.replaceChildren("Total", count ? tradePrice(price * count) : "—");
      remainder.replaceChildren(hint("Coins left"), count ? tradePrice(stock.wallet.coins - price * count) : "—");
      if (total.isConnected) watch(modal);
    }
    amount.listen(update);
    update();
    show("Listing details", D("exchange-modal",
      tradePair(tradeItem(entry), "× " + money(entry.quantity)),
      tradePair("Seller", player.name + " · #" + player.code), tradePair("Unit price", tradePrice(price)),
      tradePair("Quantity", amount.node), D("exchange-rule"), total, remainder,
      tradePair(B("Cancel", () => dialog.close()), review)));
  }

  async function market(tab = "browse", initial = "", kind = "all") {
    const {category, rarity, filters} = goodsFilters("Marketplace", kind);
    const tabs = {browse:"Browse", mine:"My listings", history:"Sales history"};
    const query = field("Find an item or seller", "search", 60);
    const order = pick("Sort listings", {newest:"Newest first", low:"Lowest price", high:"Highest price"});
    const views = D("exchange-tabs"), list = D("exchange-list"), pager = D("exchange-page");
    const create = B("Sell an item", () => go("sell"), "btn primary", "plus");
    const warning = tradeClosed(), page = place;
    query.value = String(initial);
    let revision = 0, debounce;
    function later() {
      clearTimeout(debounce);
      revision++;
      debounce = setTimeout(() => refresh().catch(fail), 250);
    }
    query.oninput = later;
    order.onchange = category.onchange = rarity.onchange = () => refresh().catch(fail);
    for (const [id,label] of Object.entries(tabs)) {
      const button = B(label, () => go("market", id));
      button.setAttribute("aria-pressed", String(tab === id));
      views.append(button);
    }
    async function refresh(start = 0) {
      clearTimeout(debounce);
      const ticket = ++revision;
      const stock = await api("market", {tab, order:order.value, search:query.value.trim(), start,
        includeInventory:false, ...filters()});
      if (ticket !== revision || page !== place) return;
      const {rows, limit, total} = stock;
      if (!rows.length && start > 0) return refresh(Math.max(0, start - limit));
      const log = tab === "history", mine = tab === "mine";
      create.disabled = !stock.enabled;
      warning.hidden = stock.enabled;
      list.replaceChildren();
      pager.replaceChildren();
      if (!rows.length) {
        const empty = {browse:"No items for sale yet.", mine:"You have no active listings.", history:"No purchases or sales yet."};
        list.append(D("exchange-empty", query.value ? "No listings match your search." : empty[tab]));
        return;
      }
      list.append(D("exchange-row exchange-head", ...["Item", log ? "Player" : mine ? "Listed" : "Seller",
        log ? "Quantity" : "Available", log ? "Total" : "Unit price", log ? "Action" : ""].map((s) => E("span", "", s))));
      for (const entry of rows) {
        const {id, item, name, player, created, quantity, price, sold} = entry;
        const rerender = () => refresh(start);
        const seller = player ? D("exchange-person", avatar(player), profileLink(player)) : hint("Former player");
        const action = log ? E("b", sold ? "exchange-sold" : "", sold ? "Sold" : "Bought") : mine ?
          B("Withdraw", () => exchangeReview("Withdraw listing?", stack(
              tradePair(tradeItem(entry), "× " + money(quantity)),
              hint("All remaining items will return to your inventory.")),
            "Withdraw", "marketWithdraw", {listing:id}, "Items returned.", rerender, "remove")) :
          B("View", () => marketBuy(entry, stock, rerender));
        const subtitle = log ? when(created) : null;
        list.append(D("exchange-row", tradeItem(entry, subtitle), mine ? hint(when(created)) : seller,
          E("span", "exchange-count", "× " + money(quantity)), tradePrice(log ? price * quantity : price), action));
      }
      if (total > limit) {
        const move = async (delta) => {
          await refresh(start + delta);
          list.scrollIntoView({block:"start"});
        };
        pager.append(B("Previous", () => move(-limit)), hint((start + 1) + "–" + (start + rows.length) + " of " + total),
          B("Next", () => move(limit)));
        pager.firstElementChild.disabled = start === 0;
        pager.lastElementChild.disabled = start + limit >= total;
      }
      if (list.isConnected) watch(list);
    }
    await refresh();
    return [title("Marketplace", B("Trades", () => go("trade"), "btn", "trade"), create),
      D("exchange-bar", views, D("exchange-tools", D("exchange-search", icon("search"), query), category, rarity, order)), warning, list, pager];
  }

  async function tradeTopItems() {
    const data = await api("topTrades"), query = field("Item name", "search", 60);
    const table = D("exchange-list");
    const rows = data.items.map((item, index) => {
      const node = D("exchange-rank", E("b", "", "#" + (index + 1)), art(item.kind || 0, item.id, "sm"),
        D("exchange-caption", E("strong", "", item.name), hint(goodsInfo(item))), money(item.trades) + (item.trades === 1 ? " trade" : " trades"),
        me && !offline ? B("View listings", () => go("market", "browse", "#" + item.id, item.kind), "btn link", "arrow") : null);
      node.title = money(item.quantity) + " units exchanged";
      table.append(node);
      return { item, node };
    });
    const empty = D("exchange-empty", rows.length ? "No items match your search." : "No trades this week.");
    table.append(empty);
    empty.hidden = rows.length > 0;
    query.oninput = () => {
      const term = query.value.trim().toLowerCase();
      for (const {item, node} of rows) node.hidden = !(item.name + " #" + item.id).toLowerCase().includes(term);
      empty.hidden = rows.some(({node}) => !node.hidden);
    };
    return [D("exchange-bar", hint("Most traded items in the last " + data.days + " days."),
      D("exchange-search", icon("search"), query)), table];
  }

  function tradeLine(item) {
    return item.name + " × " + money(item.count) + " · " + goodsInfo(item);
  }
  async function tradeInbox(peerCode) {
    const {offers} = await api("trades", {inbox:true});
    const open = offers.find((offer) => offer.player.code === peerCode && offer.status === "open" && !offer.mine);
    if (!open) return null;
    return D("exchange-inbox", icon("trade"), D("exchange-caption", E("strong", "", "Trade offer"),
      hint("Send " + tradeLine(open.give) + " · Receive " + tradeLine(open.want))),
      B("Review", () => go("trade", peerCode, open.id), "btn mini"));
  }

  function tradeOffers(offers) {
    let selected = offers.some((o) => !o.mine && o.status === "open") ? "incoming" : "sent";
    if (!offers.some((o) => o.status === "open")) selected = "history";
    const tabs = D("exchange-tabs"), list = D("exchange-history");
    const groups = {incoming:"Incoming", sent:"Sent", history:"History"};
    function select(id) {
      selected = id;
      for (const button of tabs.children) button.setAttribute("aria-pressed", String(button.dataset.group === id));
      list.replaceChildren();
      for (const offer of offers) {
        const {player, give, want, status, mine} = offer, open = status === "open";
        if ((open ? mine ? "sent" : "incoming" : "history") !== selected) continue;
        const label = open ? B("Review", () => go("trade", player.code, offer.id), "btn mini") :
          E("b", status === "accepted" ? "exchange-sold" : "", status[0].toUpperCase() + status.slice(1));
        list.append(D("exchange-record", avatar(player), D("exchange-caption",
          E("strong", "", player.name + " · #" + player.code), hint(when(offer.created)),
          D("", "Send " + tradeLine(give)), D("", "Receive " + tradeLine(want))), label));
      }
      if (!list.childElementCount) list.append(D("exchange-empty", "No offers here."));
      if (list.isConnected) watch(list);
    }
    for (const [id,label] of Object.entries(groups)) {
      const button = B(label, () => select(id));
      button.dataset.group = id;
      tabs.append(button);
    }
    select(selected);
    show("Trade offers", tabs, list);
  }

  function reviewTrade(offer, data) {
    const {mine, player, give, want, id} = offer;
    const friends = player.relation === "friend";
    const next = () => go("trade", friends ? player.code : 0);
    const cancel = B(mine ? "Cancel offer" : "Decline", () =>
      exchangeReview(mine ? "Cancel this offer?" : "Decline this trade?", "No items will change hands.",
        mine ? "Cancel offer" : "Decline", mine ? "tradeCancel" : "tradeDecline", {offer:id},
        mine ? "Offer cancelled." : "Offer declined.", next, "remove"), "btn remove");
    const counter = B("Counteroffer", () => go("trade", player.code, id, true), "btn", "trade");
    const accept = B("Accept trade", () => exchangeReview("Confirm trade", stack(
      tradePair("Player", player.name + " · #" + player.code),
      tradePair("You send", tradeLine(give)), tradePair("You receive", tradeLine(want)),
      hint("This will exchange the items now.")),
      "Accept trade", "tradeAccept", {offer:id}, "Trade complete.", next), "btn primary");
    const enough = data.inventory.some((item) => sameGood(item, give) && item.count >= give.count);
    accept.disabled = !friends || !data.enabled || !enough;
    counter.disabled = !friends || !data.enabled;
    const side = (title, who, item) => D("exchange-box",
      tradePair(h(title), avatar(who)), D("exchange-selected", tradeItem(item), E("b", "", "× " + item.count)));
    return [title("Review trade", B("All trades", () => go("trade"), "btn", "trade")),
      row(avatar(player), profileLink(player), hint("#" + player.code),
        hint(mine ? "Waiting for a reply" : "Waiting for your confirmation")),
      !data.enabled && tradeClosed(),
      D("exchange-split", side("You offer", me, give), D("exchange-arrows", icon("trade")),
        side("You receive", player, want)),
      tradeFooter(!friends ? "Only confirmed friends can complete a trade." :
        !enough ? "You no longer have enough items for this offer." :
        "Changes require both players to confirm again.", cancel, !mine && counter, !mine && accept)];
  }

  async function trade(peerCode = 0, offerId = 0, counter = false) {
    const data = await api("trades", peerCode && (!offerId || counter) ? {code:peerCode} : {});
    const {friends, selected, offers, enabled} = data;
    const prior = offers.find((o) => o.id === offerId && o.status === "open");
    if (offerId && (!prior || (peerCode && prior.player.code !== peerCode) || (counter && prior.mine))) {
      return [title("Trades"), D("exchange-box", h("This offer is no longer available."),
        row(B("All trades", () => go("trade"))))];
    }
    if (prior && !counter) return reviewTrade(prior, data);
    const incoming = offers.filter((o) => !o.mine && o.status === "open").length;
    const inbox = B(incoming ? "Incoming offers · " + incoming : "My offers", () => tradeOffers(offers), "btn", "trade");
    const head = title(counter ? "Counteroffer" : "Trades", inbox, B("Marketplace", () => go("market"), "btn", "market"));
    if (!enabled) return [head, tradeClosed()];
    if (!friends.length) return [head, D("exchange-box", h("Trade with friends"),
      hint("Add a friend to exchange items."), row(B("Find players", () => go("people"), "btn", "people")))];
    const select = pick("Trade with", Object.fromEntries(friends.map((p) => [p.code, p.name + " · #" + p.code])), selected.code);
    select.disabled = counter;
    select.onchange = () => go("trade", Number(select.value));
    const top = D("exchange-bar", row(hint("Trade with"), avatar(selected), select),
      B("Message", () => go("chat", selected.code), "btn link", "chat"));
    if (!data.inventory.length || !data.requested.length)
      return [head, top, D("exchange-empty", !data.inventory.length ? "You have no items available for trade." :
        "This friend has no items available for trade.")];

    const ready = E("small");
    const submit = B(counter ? "Review counteroffer" : "Review offer", () => {
      const give = left.value(), want = right.value();
      const terms = {give:give.id, giveKind:give.kind, giveCount:give.count,
        want:want.id, wantKind:want.kind, wantCount:want.count};
      if (counter) terms.offer = offerId;
      else terms.code = selected.code;
      exchangeReview(counter ? "Review counteroffer" : "Review offer", stack(
        tradePair("Trade with", selected.name + " · #" + selected.code),
        tradePair("You send", tradeItem(give, "× " + give.count)),
        tradePair("You receive", tradeItem(want, "× " + want.count)),
        hint(counter ? "This replaces the previous offer and asks your friend to confirm again." :
          "Your friend has seven days to accept. Items stay in your inventory until then.")),
        counter ? "Send counteroffer" : "Send offer", counter ? "tradeCounter" : "tradeOffer", terms,
        counter ? "Counteroffer sent." : "Offer sent.", (result) => go("trade", selected.code, result.offer));
    }, "btn primary", "arrow");
    function validate() {
      const give = left.value(), want = right.value(), same = sameGood(give, want);
      submit.disabled = same || !give.count || !want.count;
      ready.textContent = same ? "Choose different items on each side." :
        "Both players review the exact items before trading.";
    }
    function side(label, who, caption, items, previous, avoid) {
      let active = items.find((it) => sameGood(it, previous)) || items.find((it) => !sameGood(it, avoid)) || items[0], amount;
      const preview = D("exchange-selected"), line = D("exchange-pair"), count = E("b");
      const grid = exchangeGrid(items, active, choose, caption);
      function choose(item, first = false) {
        active = item;
        amount = exchangeAmount(label + " quantity", Math.min(item.count ?? data.maxUnits, data.maxUnits),
          sameGood(item, previous) ? previous.count : 1);
        amount.listen(() => { count.textContent = "× " + (amount.quantity() || "—"); validate(); });
        count.textContent = "× " + amount.quantity();
        preview.replaceChildren(tradeItem(item), count);
        line.replaceChildren(hint("Quantity"), amount.node);
        if (!first) { watch(preview); validate(); }
      }
      choose(active, true);
      return {
        node: D("exchange-box", tradePair(h(label), avatar(who)), preview, line, D("exchange-rule"), grid),
        value: () => ({...active, count:amount.quantity()}),
      };
    }
    const left = side("You offer", me, "Your items", data.inventory, prior?.give);
    const right = side("You receive", selected, data.visible ? selected.name + "’s items" : "Request from catalog",
      data.requested, prior?.want, left.value());
    validate();
    return [head, top, D("exchange-split", left.node, D("exchange-arrows", icon("trade")), right.node),
      D("exchange-footer", D("exchange-caption", ready, !data.visible && hint("Private categories show catalog items without quantities.")), row(counter && B("Back to offer", () => go("trade", peerCode, offerId)), submit))];
  }

  function close() {
    if (!draft || window.confirm("Discard your unsaved changes?")) host?.postMessage({ op: "close" });
  }
  document.addEventListener("keydown", (ev) => {
    if (dialog.open && !ev.altKey && !ev.ctrlKey && !ev.metaKey && ["ArrowLeft","ArrowRight"].includes(ev.key)) {
      const nav = dialog.querySelector(".album-nav");
      if (nav) {
        ev.preventDefault();
        (ev.key === "ArrowLeft" ? nav.firstElementChild : nav.lastElementChild).click();
      }
    }
    if (ev.key === "Escape" && !dialog.open) {
      if (!$("shade").hidden) menu(false);
      else if (host) close();
    }
  });
  if (!host) window.addEventListener("popstate", () => {
    const back = history.state?.clubReturn;
    if (back && ["profile","gallery","feed","ranking","inventory","group","activity","people"].includes(back.screen))
      return go(back.screen,...back.args).then(() => window.scrollTo(0,back.y));
    return route();
  });
  document.addEventListener("visibilitychange", refreshHeader);
  window.addEventListener("focus", refreshHeader);
  setInterval(refreshHeader, 20000);
  start();
})();
