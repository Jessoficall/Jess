const canvas = document.querySelector("#chart");
const ctx = canvas.getContext("2d");
let series = [],
  size = 72;
const fmt = (n) => n.toFixed(1);
const date = (t) => new Date(t).toISOString().slice(5, 16).replace("T", " ");
function draw(mouse) {
  const { width: w, height: h } = canvas.getBoundingClientRect();
  const scale = window.devicePixelRatio;
  canvas.width = w * scale;
  canvas.height = h * scale;
  ctx.scale(scale, scale);
  const rows = series.slice(-size);
  if (!rows.length) return;
  const dx = (w - 64) / rows.length,
    bottom = h - 82;
  const high = Math.max(...rows.map((r) => r[2])),
    low = Math.min(...rows.map((r) => r[3]));
  const volume = Math.max(...rows.map((r) => r[5]));
  const y = (p) => 10 + ((high - p) / (high - low || 1)) * (bottom - 10);
  ctx.font = "11px monospace";
  function line(x1, y1, x2, y2, color) {
    ctx.strokeStyle = color;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
  }
  for (let i = 0; i <= 4; i++) {
    const p = low + ((high - low) * i) / 4;
    line(0, y(p), w - 64, y(p), "#242b34");
    ctx.fillStyle = "#96a3b3";
    ctx.fillText(fmt(p), w - 59, y(p) + 4);
  }
  rows.forEach(([t, o, hi, lo, c, v], i) => {
    const x = dx * (i + 0.5),
      color = c >= o ? "#47deb1" : "#ff778b";
    line(x, y(hi), x, y(lo), color);
    ctx.fillStyle = color;
    ctx.fillRect(
      x - dx * 0.33,
      Math.min(y(o), y(c)),
      dx * 0.66,
      Math.max(1, Math.abs(y(c) - y(o))),
    );
    ctx.fillStyle = color + "66";
    ctx.fillRect(x - dx * 0.33, h - 29, dx * 0.66, (-v / volume) * 39);
    if (i % Math.ceil(92 / dx) === 0) {
      ctx.fillStyle = "#96a3b3";
      ctx.fillText(date(t), x, h - 9);
    }
  });
  const index = Math.max(
    0,
    Math.min(rows.length - 1, Math.floor((mouse ?? w) / dx)),
  );
  const [t, o, hi, lo, c] = rows[index];
  if (mouse != null)
    line(dx * (index + 0.5), 0, dx * (index + 0.5), h - 26, "#ffffff66");
  document.querySelector("#ohlc").textContent =
    date(t) +
    " · O " +
    fmt(o) +
    " H " +
    fmt(hi) +
    " L " +
    fmt(lo) +
    " C " +
    fmt(c);
}
canvas.onpointermove = (e) => draw(e.offsetX);
canvas.onpointerleave = () => draw();
new ResizeObserver(() => draw()).observe(canvas);
document.querySelectorAll("[data-n]").forEach(
  (el) =>
    (el.onclick = () => {
      document.querySelector(".active").classList.remove("active");
      el.classList.add("active");
      size = Number(el.dataset.n);
      draw();
    }),
);
export function plot(candles) {
  series = candles;
  draw();
}
