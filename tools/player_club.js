"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const host = window.chrome?.webview,
    main = $("main"),
    modal = $("modal"),
    dialog = $("dialog");
  const money = (n) => Number(n || 0).toLocaleString("en-US"),
    when = (t) => new Date(t * 1000).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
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
    pin: "m14 3 7 7-3 1-4 4-1 5-9-9 5-1 4-4z M8 16l-6 6",
    options: "M5 12h.2M12 12h.2M19 12h.2",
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
    const x = B("×", () => dialog.close(), "close");
    x.setAttribute("aria-label", "Close dialog");
    const heading = h(name);
    heading.id = "modalHeading";
    modal.replaceChildren(D("mainhead", heading, x), ...body);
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
            op === "profile" || op === "welcome" ? 180000 : 35000,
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
    for (const el of photoQueue) {
      if (busyPhotos >= 2) return;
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
      const active = ({group:"groups",sell:"market",coins:"shop"}[screen] || screen) === id;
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
    watch($("account"));
    $("account").onclick = () => go(me ? "profile" : "link");
    $("exit").hidden = !host;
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
    if (checking || offline || !me || document.hidden || Date.now()-checkedAt<5000) return;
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
      const changed = current.me.latestPhoto !== me.latestPhoto;
      if (changed && screen === "gallery" && (dialog.open || draft)) return;
      Object.assign(me, current.me);
      if (changed && screen === "gallery") await go("gallery");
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
    suit = !!w.baseSuit;
    if (host) theme(!!w.studio);
    if (w.wallet) setWallet(w.wallet);
    navigation();
  }
  function route() {
    if (!host && location.hash) {
      const m = location.hash.match(/^#(profile|group)\/([0-9]{1,10})$/);
      if (m) return go(m[1], Number(m[2]));
    }
    if (club.openGallery && me) return go("gallery");
    if (club.openMessages && me) return go("chat", club.peer);
    return go(club.openShop && me ? "shop" : me ? "profile" : "people");
  }
  async function start() {
    try {
      await welcome();
      await route();
    } catch (e) {
      main.replaceChildren(D("panel stack", h("Player Club"), D("wrap", e.message), B("Retry", start)));
    }
  }
  async function go(where, ...args) {
    if (draft && !window.confirm("Discard your unsaved changes?")) return;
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
    navigation();
    window.scrollTo(0, 0);
    if (!host) {
      const hash = (where === "profile" || where === "group") && args[0] ? "#" + where + "/" + args[0] : "";
      history.replaceState(null, "", location.pathname + hash);
    }
    main.replaceChildren(D("loading", "Loading…"));
    try {
      const view = await {
        profile,
        gallery,
        inventory,
        activity,
        people: () => people(false),
        ranking, feed,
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
    if (p.avatarId) {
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
    $("appearance").title = studio ? "Switch to Sakura (dark)" : "Switch to Studio (light)";
    $("appearance").setAttribute("aria-label", $("appearance").title);
    if (main.querySelector(".stock:not([data-layout])"))
      main.querySelectorAll(".view-mode button").forEach(b=>b.setAttribute("aria-pressed",b.classList.contains(studio?"list":"grid")));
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
  function profileHero(p) {
    const a = p.person, q = p.progress, own = p.mine && !offline;
    const portrait = avatar(a, true);
    if (p.page.avatarId) {
      portrait.dataset.photo = JSON.stringify({ code: a.code, id: p.page.avatarId, thumbnail: true });
      applyCrop(portrait, p.page.avatarCrop);
    } else if (p.characters?.length) {
      const leader = p.cards?.find((c) => c.leader)?.characterId || p.characters[0].id;
      portrait.dataset.icon = "-1:" + leader;
      if (p.mine && !$("account").querySelector("[data-photo]")) {
        const small = $("account").querySelector(".avatar");
        if (small) { small.dataset.icon = portrait.dataset.icon; watch($("account")); }
        me.leaderIcon = portrait.dataset.icon;
      }
    }
    const change = B("", () => choosePhoto(p, "avatar"), "edit-picture", "camera");
    change.title = "Change profile picture";
    change.setAttribute("aria-label", change.title);
    const played = E("span","",playTime(q?.playSeconds || 0));
    if (p.mine && !offline) played.dataset.played = "";
    const banner = D("banner",
      D("portrait-wrap", portrait, own ? change : null),
      D("grow",
        row(h(a.name, 1), q ? E("span", "rank", "Lv. " + q.level) : null),
        p.page.bio ? D("bio", p.page.bio) : null,
        D("identity", D(a.online ? "dot live" : "dot"), offline ? "Offline save" : a.online ? "Online" : "Offline",
          q?.playSeconds != null ? row(icon("clock"), played) : null,
          !offline ? E("span", "code", "ID " + a.code) : null)),
      own ? B("Change cover", () => choosePhoto(p, "wallpaper"), "btn", "image")
          : friendship(a, () => go("profile", a.code)));
    if (p.page.wallpaperId) {
      const cover = D("profile-cover");
      cover.dataset.photo = JSON.stringify({ code: a.code, id: p.page.wallpaperId, thumbnail: false });
      applyCrop(cover, p.page.wallpaperCrop);
      banner.prepend(cover);
    }
    const hero = D("hero", banner);
    if (q) hero.append(D("stats",
      stat("Energy", q.energy, q.maxEnergy, "green"), stat("EXP", q.xp, q.nextXp, "blue"),
      stat("Stages", q.cleared, q.totalStages)));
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
      const a = E(canBuy ? "button" : "div", "balance " + kind,
        art(0, id, "currency"), E("b", "", money(w[kind])), kind === "points" ? "FP" : canBuy ? icon("plus") : null);
      a.title = canBuy ? { coins: "Get coins", gems: "Gem Shop", points: "Friend Points" }[kind] : name;
      a.setAttribute("aria-label", name + " " + money(w[kind]) + (canBuy ? " · " + a.title : ""));
      if (canBuy) a.onclick = action;
      return a;
    };
    return D("wallet", balance("coins", "Coins", 1, () => go("coins")),
      balance("gems", "Gems", 5, () => go("shop", "gems")), balance("points", "Friend Points", 2, () => go("gacha")));
  }

  function applyCrop(el, crop = {}) {
    el.classList.add("cropped");
    el.style.setProperty("--x", (crop.x ?? 500) / 10 + "%");
    el.style.setProperty("--y", (crop.y ?? 500) / 10 + "%");
    el.style.setProperty("--zoom", (crop.zoom ?? 100) / 100);
  }
  function choosePhoto(p, key) {
    const grid = D("gallery");
    for (const pic of p.photos) {
      const b = B("", () => cropPhoto(p, key, pic.id), "photo");
      b.append(photoBox(p.person, pic.id), E("b", "", pic.caption || "Game photo"));
      grid.append(b);
    }
    if (!p.photos.length) grid.append(D("empty", "New photos from the online game appear here automatically."));
    const actions = row(B("View gallery", () => go("gallery")));
    if (p.page[key+"Id"]) actions.append(B("Restore default", () => saveCrop(p, key), "btn remove"));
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
  async function cropPhoto(p, key, id, group = null) {
    const uri = await loadPhoto({ code: p.person.code, id, source: "game" });
    const portrait = key === "avatar" || key === "portrait";
    const initial = group ? group.crop : id === p.page[key+"Id"] && p.page[key+"Crop"];
    const area = { x: 500, y: 500, zoom: 100, ...initial };
    const frame = D("crop-frame " + (portrait ? group ? "square" : "round" : "wide"));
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
        B("Save crop", () => group ? group.save(area) : saveCrop(p, key, id, area), "btn primary")));
  }

  function tabCount(p, k) {
    return k === "gallery" && !offline
      ? p[k].filter(a => !a.hasPhoto).length + (p.photos?.length || 0) : p[k].length;
  }
  function tabs(p, first) {
    if (p.photos && !p.gallery) p.gallery = [];
    const root = stack(),
      bar = D("chips"),
      body = stack();
    const scopes = Object.keys(sections).filter((k) =>
      k === "wall" ? p.page.stickers !== undefined : p[k] !== undefined,
    );
    const sectionMenu = pick(
      "Profile section",
      Object.fromEntries(
        scopes.map((k) => [
          k,
          sections[k] +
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
      if (scope === "wall") body.append(board(p.page, p.person));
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
      const b = B(sections[k], () => select(k), "");
      b.dataset.tab = k;
      if (Array.isArray(p[k]))
        b.replaceChildren(
          sections[k],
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
  async function profile(code, first) {
    const p = await api("profile", code ? { code } : {});
    return [
      title("Profile", ...(p.mine && !offline ? [
        B("Edit profile", () => edit(p), "btn", "edit"),
        B("Privacy", () => go("privacy"), "btn", "privacy")] : [])),
      profileHero(p),
      tabs(p, first || (!p.page.stickers?.length && !p.page.wallpaperId && p.mine ? "characters" : "wall")),
    ];
  }
  async function gallery() {
    const p = await api("profile");
    return [title("My gallery"), photos(p)];
  }
  async function inventory() {
    const p = await api("profile");
    delete p.page.stickers;
    delete p.photos;
    for (const k of ["progress", "groups", "friends", "gallery"]) delete p[k];
    return [
      title("Collection", ...(!offline ? [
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
    if (p && a.hasPhoto) {
      // The image and parameters are one saved shot. Never open a gallery picker here.
      info.firstElementChild.remove();
      const shot = B("", () => preview(p, a.id, name, "card"), "scene-shot");
      shot.setAttribute("aria-label", "View full photo");
      shot.dataset.photo = JSON.stringify({code:p.person.code, id:a.id, source:"card", thumbnail:false});
      shot.append(hint("Loading photo…"));
      show(name, D("scene-inspector", shot, info));
      return;
    }
    if (a.characterId && a.pose !== undefined && p?.mine)
      info.firstElementChild.after(hint("Only the scene settings are available for this card."));
    show(name, info);
  }
  function rarityLabel(rank) {
    return ["Unrated", "N", "R", "SR", "SSR"][rank] || "Rank " + rank;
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
      value: scope === "inventory" ? "Quantity" : "Highest level",
    });
    const grid = D("grid"),
      result = hint(""),
      more = B("Show more", () => paint(false));
    const paint = (reset = true) => {
      if (reset) grid.replaceChildren();
      const term = search.value.toLowerCase().trim();
      const rows = data.filter(
        (a) =>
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
      for (const a of rows.slice(n, n + 48)) {
        const k = scope === "cards" || scope === "characters" || scope === "gallery" ? -1 : a.kind;
        const btn = B("", () => inspect(a, k, profile), "tile");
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
        if (a.count != null) btn.append(tag("× " + money(a.count)));
        else if (a.level != null)
          btn.append(
            tag((a.leader ? "Leader  ·  " : "") + "Lv. " + a.level),
          );
        else if (a.outfitName && a.outfitName !== label(a)) btn.append(tag(a.outfitName));
        grid.append(btn);
      }
      more.hidden = grid.childElementCount >= rows.length;
      result.textContent = rows.length ? money(rows.length) + " results" : "No matches.";
      watch(grid);
    };
    search.className = "grow";
    search.oninput = () => paint();
    order.onchange = () => paint();
    rarity.onchange = () => paint();
    el.append(D("filters", D("searchfield", icon("search"), search), result, rarity, order));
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
  async function preview(p, id, caption, source = "game") {
    const uri = await loadPhoto({ code: p.person.code, id, source });
    const img = E("img");
    img.src = uri;
    img.alt = caption;
    const actions = row();
    if (source === "game") {
      const card = p.cards?.find(c => c.photoId === id);
      if (card) actions.append(B("Card details", () => inspect(card,-1,p), "btn", "gallery"));
    }
    if (p.mine && source === "game") {
      for (const [key, name] of [["avatar", "profile picture"], ["wallpaper", "wallpaper"]]) {
        const used = p.page[key+"Id"] === id;
        actions.append(B((used ? "Crop " : "Set as ") + name, () => cropPhoto(p, key, id)));
        if (used) actions.append(B("Remove " + name, () => saveCrop(p, key)));
      }
      actions.append(
        B(
          "Pin to page",
          () => {
            dialog.close();
            edit(p, id);
          },
          "btn primary",
        ),
        B(
          "Delete photo",
          () =>
            confirm(
              "Delete this photo?",
              "It will also be unpinned from your page.",
              "Delete",
              async () => {
                await api("deletePhoto", { id });
                await welcome();
                go("gallery");
              },
              "remove",
            ),
          "btn remove",
        ),
      );
    }
    show(caption || "Photo", img, actions);
  }
  function photos(p) {
    const view = stack(),
      pictures = D("gallery");
    if (p.mine && !offline)
      view.append(
        D(
          "row apart",
          hint((p.photos?.length || 0) + " / 60 saved  ·  " + access[p.page.privacy.gallery]),
          hint("In-game photos save automatically."),
          B("Refresh gallery", () => go("gallery"), "btn", "gallery"),
        ),
      );
    const add = (a, kind) => {
      const text = a.caption || a.name || "Photo",
        btn = B("", () => preview(p, a.id, text, kind), "photo");
      btn.append(photoBox(p.person, a.id, kind), E("b", "", text));
      pictures.append(btn);
    };
    for (const a of p.photos || []) add(a, "game");
    if (offline) for (const a of p.gallery || []) if (a.hasPhoto) add(a, "card");
    if (pictures.childElementCount) view.append(pictures);
    else view.append(D("empty", offline ? "No photos saved on this device." : "No photos here yet."));
    const scenes = (p.gallery || []).filter((a) => !a.hasPhoto);
    if (scenes.length)
      view.append(
        h("Saved scenes"),
        hint("Only the settings were saved for these scenes."),
        collection("gallery", scenes, p),
      );
    return view;
  }
  function layout(box, item) {
    box.style.width = item.size + "%";
    box.style.left = ((100 - item.size) * item.x) / 1000 + "%";
    const ratio = item.kind === "photo" ? 1 : 1 / 1.18;
    box.style.top = ((100 - Math.min(95, item.size * 1.62 * ratio)) * item.y) / 1000 + "%";
    box.style.transform = "rotate(" + item.tilt + "deg)";
    box.style.backgroundColor = item.kind === "photo" ? "white" : colors[item.color];
    if (item.kind === "stamp") box.style.fontSize = item.size * 0.7 + "cqw";
    if (item.kind === "note")
      box.style.fontSize = item.size / Math.max(7, Math.sqrt(item.text.length * 1.45)) + "cqw";
  }
  function board(page, p, select) {
    const area = D("pinboard");
    area.dataset.theme = page.theme;
    if (page.wallpaperId) {
      const bg = D("wallpaper");
      bg.dataset.photo = JSON.stringify({ id: page.wallpaperId, code: p.code, thumbnail: false });
      applyCrop(bg, page.wallpaperCrop);
      area.append(bg);
    }
    if (!page.stickers.length && !page.wallpaperId)
      area.append(
        D("welcome", icon("edit"), h(select ? "Add your first decoration" : p.name + "'s page", 1)),
      );
    page.stickers.forEach((s, i) => {
      const n = s.kind === "photo" ? photoBox(p, s.id) : D(s.kind, s.text);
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
          const x = e.clientX,
            y = e.clientY,
            startX = s.x,
            startY = s.y;
          n.onpointermove = (move) => {
            if (!n.hasPointerCapture(e.pointerId)) return;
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
          s.x = Math.max(0, Math.min(1000, s.x + d[0]));
          s.y = Math.max(0, Math.min(1000, s.y + d[1]));
          layout(n, s);
        };
      } else if (s.kind === "photo") {
        n.tabIndex = 0;
        n.role = "button";
        n.style.cursor = "zoom-in";
        n.onclick = () => preview({ person: p }, s.id, "Photo").catch(fail);
        n.onkeydown = (e) => {
          if (e.key === "Enter") n.click();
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
    const page = structuredClone(p.page),
      bio = E("textarea"),
      stage = D(""),
      tools = row(),
      buttons = row();
    bio.value = page.bio;
    bio.maxLength = 200;
    bio.placeholder = "Write a short public introduction…";
    bio.setAttribute("aria-label", "Public introduction");
    function repaint(index) {
      const area = board(page, p.person, select);
      stage.replaceChildren(area);
      watch(stage);
      tools.replaceChildren(hint("Choose a decoration to resize or rotate it."));
      if (index != null && page.stickers[index]) select(index, area.querySelectorAll(".piece")[index]);
    }
    function select(i, el) {
      const s = page.stickers[i];
      stage.querySelector(".selected")?.classList.remove("selected");
      el.classList.add("selected");
      const size = field("Size", "range"),
        tilt = field("Rotation", "range");
      size.min = 12;
      size.max = 48;
      size.value = s.size;
      tilt.min = -15;
      tilt.max = 15;
      tilt.value = s.tilt;
      size.oninput = () => {
        s.size = Number(size.value);
        layout(el, s);
      };
      tilt.oninput = () => {
        s.tilt = Number(tilt.value);
        layout(el, s);
      };
      tools.replaceChildren(E("label", "", "Size ", size), E("label", "", "Tilt ", tilt));
      if (s.kind === "note") {
        tools.append(
          B(
            "Color",
            () => {
              const keys = Object.keys(colors);
              s.color = keys[(keys.indexOf(s.color) + 1) % keys.length];
              layout(el, s);
            },
            "btn mini",
          ),
          B("Edit", () => note(s, i), "btn mini"),
        );
      }
      tools.append(
        B(
          "Bring to front",
          () => {
            page.stickers.splice(i, 1);
            page.stickers.push(s);
            repaint(page.stickers.length - 1);
          },
          "btn mini",
        ),
        B(
          "Remove",
          () => {
            page.stickers.splice(i, 1);
            repaint();
          },
          "btn mini remove",
        ),
      );
    }
    function add(item) {
      if (page.stickers.length >= 24) throw Error("Your page already has 24 decorations.");
      const n = page.stickers.length;
      page.stickers.push({
        x: [70, 860, 490, 810, 120][n % 5],
        y: [100, 240, 610, 870, 880][n % 5],
        size: item.kind === "stamp" ? 16 : 29,
        tilt: n % 2 ? 4 : -4,
        color: "cream",
        ...item,
      });
      dialog.close();
      repaint(n);
    }
    function note(s, i) {
      const text = E("textarea");
      text.maxLength = 160;
      text.value = s?.text || "";
      text.placeholder = "Type a message";
      show(
        "Sticky note",
        text,
        B(
          "Pin note",
          () => {
            if (!text.value.trim()) throw Error("Write a message first.");
            if (s) {
              s.text = text.value.trim();
              dialog.close();
              repaint(i);
            } else add({ kind: "note", text: text.value.trim() });
          },
          "btn primary",
        ),
      );
    }
    buttons.append(
      B("Add note", () => note(), "btn primary"),
      B("Sticker", () =>
        show(
          "Stickers",
          row(
            ...["♥", "★", "🎀", "🌸", "🎵", "💎", "👑", "💌", "⭐", "🐾", "🍓", "🌙", "✨", "🎮"].map((t) =>
              B(t, () => add({ kind: "stamp", text: t })),
            ),
          ),
        ),
      ),
      B("Pin photo", () => {
        if (!p.photos.length) throw Error("Take a photo in the online game first.");
        const grid = D("gallery");
        for (const a of p.photos) {
          const b = B("", () => add({ kind: "photo", id: a.id }), "photo");
          b.append(photoBox(p.person, a.id));
          grid.append(b);
        }
        show("Choose a photo", grid);
      }),
    );
    const save = B(
      "Save page",
      async () => {
        page.bio = bio.value;
        save.disabled = true;
        try {
          await api("edit", page);
          draft = false;
          await go("profile", null, "wall");
          toast("Page saved.");
        } finally {
          save.disabled = false;
        }
      },
      "btn primary",
    );
    draft = true;
    main.replaceChildren(
      title(
        "Edit my page",
        B("Cancel", () => {
          draft = false;
          go("profile");
        }),
        save,
      ),
      D(
        "panel stack",
        E("label", "", "Public introduction"),
        bio,
        palette(page.theme, (v) => {
          page.theme = v;
          stage.firstChild.dataset.theme = v;
        }),
      ),
      D("row apart", buttons, hint("Drag to arrange · Arrow keys for small moves")),
      tools,
      stage,
      hint(
        "Pinboard · " +
          access[page.privacy.wall] +
          "   /   Photos · " +
          access[page.privacy.gallery] +
          ". Pinned photos respect both settings.",
      ),
    );
    repaint();
    if (photoId) add({ kind: "photo", id: photoId });
    window.scrollTo(0, 0);
  }
  const access = { private: "Only me", friends: "Friends", public: "Everyone" };
  async function privacy() {
    const p = await api("profile"),
      page = p.page,
      list = stack();
    const all = pick("All sections", { "": "Choose visibility", ...access }, "");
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
                wall: "Notes, stickers and pinned photos",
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
        "Your name, friend code, online status and introduction are public. Photos on your pinboard also require gallery access. Messages stay between friends. Group posts are visible to group members.",
      ),
      D("lineitem bulk", D("grow", h("All sections", 3), hint("Set every section at once, then save.")), all),
      list,
    ];
  }
  async function people(ranking) {
    const search = field("Name or friend code", "search"),
      list = stack(),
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
              row(
                B("Sign in", () => go("link"), "btn primary", "link"),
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
        const day = new Date(item.time * 1000).toLocaleDateString(undefined, {dateStyle:"medium"});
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
      const img = E("img");
      img.alt = "In-game photo";
      img.src = await loadPhoto(params);
      show("In-game photo", img);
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
  function feedCard(entry) {
    const event = entry.id, who = entry.author, discussion = stack(), card = D("panel stack feedcard");
    const count = B("", () => {
      if (!me) return go("link");
      comment.focus();
    }, "like");
    const more = B("Earlier comments", async () => {
      const res = await api("comments", { event, before: entry.comments[0]?.id });
      drawComments({ count: res.count, comments: [...res.comments, ...entry.comments] });
    }, "btn link");
    function drawComments(result) {
      Object.assign(entry, result);
      count.replaceChildren(icon("chat"), money(entry.count) + (entry.count === 1 ? " comment" : " comments"));
      more.hidden = entry.count <= entry.comments.length;
      discussion.replaceChildren();
      for (const c of entry.comments) {
        const remove = c.canDelete ? B("", () =>
          confirm("Remove comment?", c.text, "Remove", async () => {
            drawComments(await api("removeComment", {event, comment:c.id}));
            dialog.close();
          }, "remove"), "like", "trash") : null;
        if (remove) remove.setAttribute("aria-label", "Remove comment");
        const line = D("comment", avatar(c.author), D("grow wrap", profileLink(c.author), "  ", c.text),
          reactionButton(c,"react",{event,comment:c.id}), remove);
        line.title = when(c.time);
        discussion.append(line);
      }
      watch(discussion);
    }
    const comment = field("Add a comment…", "text", 500);
    comment.className = "grow";
    const send = B("", async () => {
      const text = comment.value.trim();
      if (!text) return;
      drawComments(await api("comment", {event,text}));
      if (comment.value.trim() === text) comment.value = "";
    }, "btn link", "send");
    send.setAttribute("aria-label", "Send comment");
    comment.onkeydown = (e) => { if (!e.isComposing && e.key === "Enter") send.click(); };
    const remove = entry.mine ? B("", () => confirm("Remove from feed?",
      "Your collection and photos will stay in your profile.", "Remove", async () => {
        await api("removeEvent",{event});
        dialog.close();
        card.remove();
      }, "remove"), "like", "trash") : null;
    if (remove) remove.setAttribute("aria-label", "Remove from feed");
    const action = entry.photo ? " shared a photo" : " unlocked " +
      rarityLabel(entry.item.rarity) + " " + ({1:"outfit",3:"pose",5:"background",6:"accessory"}[entry.item.kind] || "equipment");
    drawComments(entry);
    card.append(row(avatar(who),D("grow",D("",profileLink(who),action),hint(when(entry.time))), ...(remove?[remove]:[])),
      entry.photo ? gameImage({code:who.code,id:entry.photo}) : sharedItem(entry.item),
      D("reactbar",reactionButton(entry,"react",{event}),count),more,discussion);
    if (me) card.append(D("comment write",avatar(me),comment,send));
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
    const bar = D("chips"), events = stack(), side = stack();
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
    if (!page.events.length) events.append(D("empty","No shared activity yet."));
    const stats = D("panel stack",D("row apart",h("Top photos"),B("See all",()=>go("ranking","photos"),"btn link")),
      ...top.events.slice(0,3).map(photoRank));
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
    side.append(hint("Photo and wardrobe privacy also apply to your feed."));
    return [title("Feed", ...(me ? [B("Privacy",()=>go("privacy"),"btn link","privacy"),
      B("Gallery",()=>go("gallery"),"btn","gallery")] : [])),D("feed-columns",stack(bar,events,more),side)];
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
  async function activity() {
    const p = await api("profile"),
      bar = D("chips"),
      results = stack(),
      kinds = { teams: "Recent teams", gifts: "Gifts", missions: "Missions", history: "Quest history" };
    const keys = Object.keys(kinds).filter((k) => Array.isArray(p[k]));
    if (!keys.length) return [title("Game log"), D("empty", "No activity recorded yet.")];
    function select(key) {
      for (const b of bar.children) b.classList.toggle("on", b.dataset.tab === key);
      results.replaceChildren();
      const data = p[key];
      if (!data.length) results.append(D("empty", "No entries yet."));
      let limit = 0;
      const more = B("Show more", () => render());
      function render() {
        more.remove();
        for (const a of data.slice(limit, limit + 36)) {
          const label = a.name || "Stage " + a.stage;
          if (key === "history") {
            results.append(
              D(
                "lineitem",
                D("grow", h(label, 3), hint((a.area ? a.area + "  ·  " : "") + a.kind)),
                tag(a.status, a.status === "cleared" ? "green" : ""),
              ),
            );
          } else if (key === "gifts") {
            results.append(
              D(
                "lineitem",
                art(a.kind, a.id, "sm"),
                D("grow", h(a.subject || label, 3), hint(label)),
                tag("× " + a.quantity),
              ),
            );
          } else if (key === "missions") {
            const r = a.reward;
            results.append(
              D(
                "lineitem",
                D(
                  "grow stack smallgap",
                  h(a.title, 3),
                  hint(a.description || ""),
                  stat("Progress", a.progress, a.target, "green"),
                ),
                a.claimed ? tag("Claimed", "green") : null,
                r ? row(art(r.kind, r.id, "sm"), hint(r.name + " × " + r.quantity)) : null,
              ),
            );
          } else {
            const team = row();
            for (const uid of a.cards || []) {
              const card = p.cards.find((c) => c.id === uid);
              if (!card) continue;
              const b = B("", () => inspect(card, -1, p), "tile");
              b.append(art(-1, card.characterId, "sm"), card.name);
              team.append(b);
            }
            results.append(D("panel stack", h(label, 3), hint(a.area || ""), team));
          }
        }
        limit += 36;
        if (limit < data.length) results.append(more);
        watch(results);
      }
      render();
    }
    for (const key of keys) {
      const button = B(kinds[key] + " " + p[key].length, () => select(key), "");
      button.dataset.tab = key;
      bar.append(button);
    }
    select(keys.find((k) => p[k].length) || keys[0]);
    return [title("Game log"), bar, results];
  }
  async function shop(mode = "coins") {
    const heading = D("shop-heading", h("Shop", 1), hint(mode === "coins" ?
      "Find upgrade materials, energy and film." : "Check free gems and available packs."));
    const switches = D(
      "chips",
      B("Coin Shop", () => go("shop"), mode === "coins" ? "on" : "", "coins"),
      B("Gem Shop", () => go("shop", "gems"), mode === "gems" ? "on" : "", "gems"),
    );
    if (mode === "gems") {
      const result = await api("gems"),
        packs = D("grid");
      for (const a of result.gem_packs || []) {
        const price = new Intl.NumberFormat(undefined, {
          style: "currency",
          currency: result.pack_currency,
        }).format(a.cents / 100);
        packs.append(D("tile", art(0, 5), h(money(a.gems) + " gems", 3), tag(price, "gems")));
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
      return [
        heading,
        switches,
        D(
          "panel stack",
          h("Free gems"),
          D(
            "row apart",
            money(result.remaining) + " of " + money(result.limit) + " left this " + result.period,
            claim,
          ),
          hint("Resets " + when(result.reset)),
        ),
        packs.children.length ? h("Gem packs") : null,
        packs,
        packs.children.length ? hint("Prices are for display only. Payments are disabled.") : null,
      ];
    }
    const stock = await api("shop"),
      filter = pick("Show items", {all:"All items",owned:"Owned",new:"Not owned",afford:"Affordable"}),
      layout = D("view-mode"),
      list = D("grid stock"),
      search = field("Item name or number", "search"),
      order = pick("Sort by", { game: "Shop order", low: "Lowest price", name: "Name", own: "Fewest owned" });
    search.className = "grow";
    for (const kind of ["grid","list"]) {
      const btn = B("", () => {
        list.dataset.layout = kind;
        for (const b of layout.children) b.setAttribute("aria-pressed", b === btn);
      }, kind,kind);
      btn.setAttribute("aria-label",kind === "grid" ? "Grid view" : "List view");
      layout.append(btn);
    }
    const autoLayout = () => {
      if (!list.dataset.layout) for (const b of layout.children) {
        const name = document.body.classList.contains("studio") ? "list" : "grid";
        b.setAttribute("aria-pressed", b.classList.contains(name));
      }
    };
    autoLayout();
    function paint() {
      list.replaceChildren();
      const matches = stock.offers.filter((a) =>
        (filter.value === "all" || (filter.value === "owned" && a.count > 0) ||
         (filter.value === "new" && !a.count) || (filter.value === "afford" && stock.balance >= a.price)) &&
        (a.name + " " + a.id).toLowerCase().includes(search.value.trim().toLowerCase()),
      );
      if (order.value === "low") matches.sort((a, b) => a.price - b.price);
      if (order.value === "own") matches.sort((a, b) => a.count - b.count);
      if (order.value === "name") matches.sort((a, b) => a.name.localeCompare(b.name));
      for (const a of matches) {
        const b = B(
          "",
          () =>
            amount(
              a.name,
              Math.min(999999999 - a.count, Math.floor(stock.balance / a.price)),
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
            ),
          "tile",
        );
        b.append(
          art(0, a.id),
          D("product",E("b", "", a.name),hint(money(a.count) + " owned")),
          D("cost", icon("coins"), money(a.price)),
        );
        list.append(b);
      }
      if (!matches.length)
        list.append(D("empty", !stock.enabled ? "The Coin Shop is closed." : "No items found."));
      watch(list);
    }
    search.oninput = paint;
    order.onchange = filter.onchange = paint;
    paint();
    return [
      heading,
      D("shop-toolbar",switches,D("filters", D("searchfield", icon("search"), search), filter,order,layout)),
      list,
    ];
  }
  function amount(name, max, price, unit, id, order) {
    if (max < 1) throw Error("Check your balance and available space.");
    const input = field("Quantity", "number"),
      total = h(""),
      transaction = receipt();
    input.min = 1;
    input.max = max;
    input.value = 1;
    input.style.width = "115px";
    const buy = B(
      "Review",
      () => {
        const n = Number(input.value);
        if (!Number.isInteger(n) || n < 1 || n > max) return;
        confirm(
          id ? "Confirm purchase" : "Confirm claim",
          name + " × " + money(n) + "\n" + total.textContent,
          id ? "Buy" : "Claim",
          () => order(n, transaction),
          "primary",
        );
      },
      "btn primary",
    );
    function change(n) {
      input.value = n;
      paint();
    }
    function paint() {
      const n = Number(input.value);
      buy.disabled = !Number.isInteger(n) || n < 1 || n > max;
      total.textContent = buy.disabled
        ? "Up to " + money(max)
        : (id ? "Total · " : "Receive · ") + money(n * price) + " " + unit;
    }
    input.oninput = paint;
    paint();
    show(
      name,
      D("artstrip", art(0, id || 5, "lg")),
      row(
        B("−", () => change(Math.max(1, Number(input.value) - 1))),
        input,
        B("+", () => change(Math.min(max, Number(input.value) + 1))),
        B("Max", () => change(max)),
      ),
      D("row apart", total, buy),
    );
  }
  async function gacha() {
    const { gachas } = await api("gachas"),
      out = [
        title(
          "Gacha",
          B("Refresh", () => go("gacha")),
        ),
      ];
    if (!gachas.length) out.push(D("empty", "No draws are available right now."));
    for (const a of gachas) {
      const options = row(),
        box = D(
          "showcase",
          art(0, a.currencyId, "lg"),
          D(
            "grow stack",
            h(a.name),
            a.description ? D("wrap", a.description) : null,
            row(
              tag(money(a.balance) + " " + a.currency),
              a.remaining != null
                ? tag(money(a.remaining) + (a.period === "day" ? " remaining today" : " remaining"))
                : null,
            ),
            options,
          ),
        );
      box.dataset.theme = themes[out.length % themes.length];
      const odds = () => {
        const sum = a.prizes.reduce((n, p) => n + p.weight, 0),
          list = D("stack prizes");
        for (const p of a.prizes)
          list.append(
            D(
              "row",
              art(p.kind, p.id, "sm"),
              D("grow", label(p) + " × " + p.quantity),
              tag(((100 * p.weight) / sum).toLocaleString(undefined, { maximumFractionDigits: 4 }) + "%"),
            ),
          );
        show(a.name, h("Drop rates", 3), list);
      };
      function choose(n) {
        const id = receipt();
        confirm(
          "Draw ×" + n + "?",
          a.name +
            "\nSpend " +
            money(a.cost * n) +
            " " +
            a.currency +
            " · " +
            money(a.balance - a.cost * n) +
            " left",
          "Draw now",
          async () => {
            const result = await api("draw", { offer: a.id, quantity: n, receipt: id });
            const grid = D("grid");
            for (const [i, p] of result.rewards.entries()) {
              const tile = D(
                "tile pull",
                art(p.kind, p.id),
                E("b", "", label(p)),
                tag("× " + p.quantity),
                p.toBox ? hint("Sent to Gifts") : null,
              );
              tile.style.animationDelay = Math.min(9, i) * 0.065 + "s";
              grid.append(tile);
            }
            await go("gacha");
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
      const max = Math.min(a.max, a.remaining ?? a.max, a.cost ? Math.floor(a.balance / a.cost) : a.max);
      for (const n of new Set([1, Math.max(1, a.max)])) {
        const b = B(
          "Draw ×" + n + "  ·  " + money(a.cost * n),
          () => choose(n),
          n === 1 ? "btn" : "btn primary",
        );
        b.title = money(a.cost * n) + " " + a.currency;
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
            row(B("−", () => { count.stepDown(); total(); }), count,
              B("+", () => { count.stepUp(); total(); }),
              B("Max", () => { count.value = max; total(); })), D("row apart", cost, review));
          count.focus();
          count.select();
        });
        more.disabled = max < 1;
        options.append(more);
      }
      options.append(B("Drop rates", odds, "btn link"));
      out.push(box);
    }
    return out;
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
  $("appearance").append(icon("settings"));
  $("appearance").onclick = () => changeTheme(!document.body.classList.contains("studio")).catch(fail);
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
  $("exit").onclick = close;
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !dialog.open) {
      if (!$("shade").hidden) menu(false);
      else if (host) close();
    }
  });
  if (!host) window.addEventListener("hashchange", route);
  document.addEventListener("visibilitychange", refreshHeader);
  window.addEventListener("focus", refreshHeader);
  setInterval(refreshHeader, 20000);
  start();
})();
