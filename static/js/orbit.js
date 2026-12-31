// Deadline orbit: each pending assignment is a planet; nearer means sooner.
(function () {
  "use strict";
  const canvas = document.getElementById("orbit");
  if (!canvas) return;
  const data = JSON.parse(document.getElementById("orbit-data").textContent);
  const tip = document.getElementById("orbit-tip");
  const ctx = canvas.getContext("2d");
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const colours = { High: "#ff7aa8", Medium: "#a184ff", Low: "#3fd8f0" };
  const planets = data.map((item, i) => ({
    ...item,
    angle: i * 2.39996,
    // overdue and today sit on the inner ring, far dates on the outer one
    reach: 0.3 + 0.66 * Math.min(1, Math.sqrt(Math.max(0, item.days) / 30)),
    speed: 0.00022 - 0.00014 * Math.min(1, Math.max(0, item.days) / 30),
    x: 0, y: 0
  }));
  let w = 0, h = 0, last = 0, hover = null, visible = true, frame = 0;

  function resize() {
    const box = canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    w = box.width; h = box.height;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw(0);
  }

  function draw(delta) {
    const light = document.documentElement.dataset.theme === "light";
    const cx = w / 2, cy = h / 2, rx = w / 2 - 16, ry = h / 2 - 16;
    ctx.clearRect(0, 0, w, h);
    if (rx <= 0 || ry <= 0) return; // hidden or not laid out yet
    ctx.lineWidth = 1;
    [0.3, 0.55, 0.76, 0.96].forEach(r => {
      ctx.beginPath();
      ctx.ellipse(cx, cy, rx * r, ry * r, 0, 0, Math.PI * 2);
      ctx.strokeStyle = light ? "rgba(79,70,229,.2)" : "rgba(160,170,255,.17)";
      ctx.stroke();
    });
    const glow = ctx.createRadialGradient(cx - 8, cy - 8, 2, cx, cy, 34);
    glow.addColorStop(0, "#ffffff"); glow.addColorStop(0.35, "#a184ff"); glow.addColorStop(1, "#4f46e5");
    ctx.shadowColor = "#7c5cff"; ctx.shadowBlur = 40;
    ctx.fillStyle = glow;
    ctx.beginPath(); ctx.arc(cx, cy, 24, 0, Math.PI * 2); ctx.fill();
    planets.forEach(p => {
      if (p !== hover) p.angle += p.speed * delta;
      p.x = cx + Math.cos(p.angle) * rx * p.reach;
      p.y = cy + Math.sin(p.angle) * ry * p.reach;
      const size = p.priority === "High" ? 10 : p.priority === "Low" ? 6 : 8;
      ctx.shadowColor = ctx.fillStyle = colours[p.priority] || colours.Medium;
      ctx.shadowBlur = p === hover ? 26 : 12;
      ctx.beginPath(); ctx.arc(p.x, p.y, p === hover ? size + 3 : size, 0, Math.PI * 2); ctx.fill();
    });
    ctx.shadowBlur = 0;
    // name each planet when there is room to read it
    if (w >= 380 && planets.length <= 6) {
      ctx.font = "600 12px Figtree, system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.fillStyle = light ? "#3a4070" : "#c3c9ef";
      planets.forEach(p => {
        const label = p.title.length > 22 ? p.title.slice(0, 21) + "…" : p.title;
        ctx.fillText(label, Math.max(64, Math.min(w - 64, p.x)), p.y + 24);
      });
    }
  }

  function tick(time) {
    const delta = last ? Math.min(60, time - last) : 0;
    last = time;
    draw(delta);
    frame = visible && !still ? requestAnimationFrame(tick) : 0;
  }
  function run() { if (!frame && !still && visible) { last = 0; frame = requestAnimationFrame(tick); } }

  function find(event) {
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left, y = event.clientY - box.top;
    return planets.find(p => Math.hypot(p.x - x, p.y - y) < 18) || null;
  }
  canvas.addEventListener("pointermove", event => {
    hover = find(event);
    canvas.style.cursor = hover && hover.url ? "pointer" : "default";
    tip.hidden = !hover;
    if (hover) {
      tip.textContent = hover.title + " · " + hover.due;
      tip.style.left = hover.x + "px";
      tip.style.top = hover.y + "px";
    }
    if (still) draw(0);
  });
  canvas.addEventListener("pointerleave", () => { hover = null; tip.hidden = true; });
  canvas.addEventListener("click", event => {
    const planet = find(event);
    if (planet && planet.url) window.location.href = planet.url;
  });

  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; run(); }).observe(canvas);
  new ResizeObserver(resize).observe(canvas);
  document.addEventListener("themechange", () => draw(0));
  run();
})();
