(function () {
  "use strict";
  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => [...root.querySelectorAll(s)];
  const root = document.documentElement;

  // Theme
  function labelTheme() {
    $$("[data-theme-label]").forEach(el => {
      el.textContent = root.dataset.theme === "light" ? "Dark mode" : "Light mode";
    });
  }
  $$("[data-theme-toggle]").forEach(button => button.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
    try { localStorage.setItem("lostudyla-theme", root.dataset.theme); } catch (e) {}
    labelTheme();
    document.dispatchEvent(new Event("themechange"));
  }));
  labelTheme();

  // Mobile sidebar
  const opener = $("[data-nav-open]"), scrim = $(".scrim");
  function setNav(open) {
    document.body.classList.toggle("nav-open", open);
    if (scrim) scrim.hidden = !open;
    if (opener) opener.setAttribute("aria-expanded", String(open));
    if (open) $(".sidebar-close").focus();
  }
  if (opener) opener.addEventListener("click", () => setNav(true));
  $$("[data-nav-close]").forEach(el => el.addEventListener("click", () => { setNav(false); opener.focus(); }));

  // Dialogs
  function openDialog(id) {
    const dialog = document.getElementById(id);
    if (!dialog || dialog.open) return;
    dialog.showModal();
    const field = $("input:not([type=hidden]), textarea", dialog);
    if (field) field.focus();
  }
  $$("[data-open]").forEach(b => b.addEventListener("click", () => openDialog(b.dataset.open)));
  $$("dialog").forEach(dialog => dialog.addEventListener("click", event => {
    if (event.target === dialog || event.target.closest("[data-close]")) dialog.close();
  }));

  // Jump-to palette
  const paletteInput = $("#palette-input");
  if (paletteInput) {
    const entries = $$("#palette li");
    const filter = () => entries.forEach(li => {
      li.hidden = !li.textContent.toLowerCase().includes(paletteInput.value.trim().toLowerCase());
    });
    paletteInput.addEventListener("input", filter);
    paletteInput.addEventListener("keydown", event => {
      const first = entries.find(li => !li.hidden);
      if (event.key === "Enter" && first) { event.preventDefault(); $("a", first).click(); }
    });
  }

  document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k" && paletteInput) {
      event.preventDefault();
      openDialog("palette");
    }
    if (event.key === "Escape" && document.body.classList.contains("nav-open")) setNav(false);
  });

  // Confirm destructive actions, and stop double submits
  document.addEventListener("submit", event => {
    const form = event.target;
    if (form.id === "durations") return;
    if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) { event.preventDefault(); return; }
    if (form.dataset.sent) { event.preventDefault(); return; }
    form.dataset.sent = "1";
  });
  window.addEventListener("pageshow", () => $$("form[data-sent]").forEach(f => delete f.dataset.sent));

  // Filter chips and search
  $$("[data-filterable]").forEach(area => {
    const items = $$("[data-item]", area), search = $("[data-search]", area);
    const none = $("[data-no-results]", area), chips = $$("[data-filter]", area);
    let tag = "all";
    function apply() {
      const text = search ? search.value.trim().toLowerCase() : "";
      let shown = 0;
      items.forEach(item => {
        const match = item.dataset.tags.split(" ").includes(tag) && item.dataset.text.includes(text);
        item.hidden = !match;
        if (match) shown++;
      });
      if (none) none.hidden = shown !== 0 || items.length === 0;
    }
    chips.forEach(chip => chip.addEventListener("click", () => {
      tag = chip.dataset.filter;
      chips.forEach(c => c.setAttribute("aria-pressed", String(c === chip)));
      apply();
    }));
    if (search) search.addEventListener("input", apply);
  });

  // Show or hide password
  $$("[data-reveal]").forEach(button => button.addEventListener("click", () => {
    const input = document.getElementById(button.dataset.reveal);
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.textContent = show ? "Hide" : "Show";
  }));
})();
