import { plot } from "./chart.js";
const $ = (id) => document.getElementById(id);
const num = (v, n = 2) =>
  v == null
    ? "—"
    : v.toLocaleString("tr-TR", {
        minimumFractionDigits: n,
        maximumFractionDigits: n,
      });
const pct = (v) => (v == null ? "—" : num(v * 100, 2) + "%");
const date = (t) => new Date(t).toISOString().slice(0, 16).replace("T", " ");
const stat = (name, v) => `<div><small>${name}</small><b>${v}</b></div>`;
const stats = (items) =>
  `<div class="stats">${items.map((a) => stat(...a)).join("")}</div>`;
const table = (heads, rows) =>
  `<div class="scroll"><table><thead><tr>${heads.map((h) => "<th>" + h + "</th>").join("")}</tr></thead><tbody>${rows.map((r) => "<tr>" + r.map((c) => "<td>" + c + "</td>").join("") + "</tr>").join("")}</tbody></table></div>`;
const action = (p) => ["Kısa", "Bekle", "Uzun"][p + 1];
const direction = (p) => ["Düşüş", "Yatay", "Yükseliş"][p + 1];
const reason = {
  Anomaly: "Olağandışı hacim veya fiyat hareketi",
  Range: "Yatay sınıf önde",
  "Low confidence": "En yüksek olasılık %46 altında",
  Disagreement: "Dörtten az model aynı yönde",
  Consensus: "En az dört model aynı yönde ve eşik aşıldı",
};
const regime = {
  "Higher trend": "Görece güçlü trend",
  "Lower trend": "Görece zayıf trend",
  Volatile: "Yüksek oynaklık",
};
const H = 3600000;
function render({ market: m, report: r, error }, live) {
  const current = live && m.forming && Date.now() - m.sampled < 90000;
  const bars = current ? [...m.candles, m.forming] : m.candles,
    c = bars.at(-1)[4],
    delta = c / bars.at(-25)[4] - 1;
  $("status").textContent =
    (live ? "● Binance" : "◷ Arşiv") +
    (current
      ? " · Açık mum · " + date(m.sampled)
      : " · Son kapanış " + date(m.time + H)) +
    (error ? " · Yenileme hatası" : "");
  $("ticker").innerHTML =
    `<div class="price"><b class="coin">₿</b><h2>BTC / USDT</h2><h3>${num(c)}</h3><span class="${delta >= 0 ? "up" : "down"}">${pct(delta)} · 24s</span></div>`;
  plot(bars);
  const fresh = (k) => Math.abs(Date.now() - m[k + "Time"]) < 150000;
  $("micro").innerHTML =
    stat(
      "Hacim · BTC / 24s",
      num(
        bars.slice(-24).reduce((a, b) => a + b[5], 0),
        0,
      ),
    ) +
    stat("Funding · son", r ? num(r.features.rate * 100, 4) + "%" : "—") +
    stat(
      "Açık pozisyon " + (fresh("oi") ? date(m.oiTime).slice(-5) : ""),
      fresh("oi") ? num(m.oi, 0) : "—",
    ) +
    stat(
      "Defter Δ " + (fresh("book") ? date(m.bookTime).slice(-5) : ""),
      fresh("book") ? pct(m.book) : "—",
    );
  $("results").hidden = !r;
  if (!r) {
    $("forecast").textContent = error
      ? "Analiz kullanılamıyor"
      : "Modeller eğitiliyor…";
    return;
  }
  const s = r.latest,
    x = r.features;
  $("forecast").innerHTML = `<h2>Yön tahmini <small> / 1 saat</small></h2>
 <div class="line"><h3 class="accent">${action(s.position)}</h3><span class="tag">${regime[s.regime]}</span></div>
 <small>Hedef açılış · ${date(s.time + 2 * H)}</small>
 ${[2, 1, 0].map((i) => `<div class="line"><span>${direction(i - 1)}</span><b>${pct(s.prob[i])}</b></div><div class="track"><div class="${["down", "", "up"][i]}" style="width:${100 * s.prob[i]}%"></div></div>`).join("")}
 <p>${reason[s.reason]}. Yatay bant ±%0,15.</p>
 ${stats([
   ["Güven", pct(s.confidence)],
   ["Belirsizlik", pct(s.entropy)],
   ["Uyum", pct(s.agreement)],
   ["ATR / fiyat", pct(x.atr)],
   ["Anomali", s.anomaly ? "Var" : "Yok"],
 ])}
 <p>Olasılıklar kalibre edilmedi. Güven, en yüksek sınıf olasılığıdır.</p>`;
  $("technical").innerHTML = Object.entries(x)
    .map(([k, v]) =>
      stat(
        k,
        /^(ema|fib|upper|lower|vwap)/.test(k)
          ? num((1 + v) * m.candles.at(-1)[4])
          : ["macd", "signal", "atr"].includes(k)
            ? num(v * m.candles.at(-1)[4])
            : ["vol", "return", "rate", "trend"].includes(k)
              ? pct(v)
              : num(v),
      ),
    )
    .join("");
  $("models").innerHTML =
    "<h2>Model karşılaştırması</h2><p>Test doğruluğu ve Brier (düşük daha iyi) · Son iki sütun güncel tahmin</p>" +
    table(
      ["Model", "Doğru", "Brier", "Akran uyumu", "Ağırlık", "Yön"],
      Object.entries(r.scores).map(([n, v], i) => {
        const p = s.votes[i] || s.prob;
        return [
          n,
          pct(v.accuracy),
          num(v.brier, 4),
          pct(v.peerAgreement),
          pct(s.weights[i]),
          direction(p.indexOf(Math.max(...p)) - 1),
        ];
      }),
    );
  const a = r.paper;
  $("paper").innerHTML =
    "<h2>Sanal portföy</h2>" +
    (a
      ? `<h3>${num(a.balance)} USDT</h3><p>Başlangıç 10.000 · ${a.trades} kapanmış işlem</p>` +
        table(
          ["Hedef", "Karar", "Net"],
          a.log.map((v) => [date(v.entry), action(v.position), pct(v.net)]),
        )
      : "<p>Arşiv modu sanal bakiyeyi değiştirmez. İleriye dönük hesap canlı modda sunulur.</p>");
  const e = [1, ...r.equity],
    hi = Math.max(...e),
    lo = Math.min(...e);
  const points = e
    .map(
      (v, i) =>
        (i * 1000) / (e.length - 1) +
        "," +
        (5 + (90 * (hi - v)) / (hi - lo || 1)),
    )
    .join(" ");
  $("test").innerHTML =
    `<h2>Walk-forward · ${r.history.length} saat</h2><p>${date(r.history[0].time + 2 * H)} — ${date(r.history.at(-1).time + 3 * H)} · ${r.folds.length} test bloğu · JESS birikimli net getiri (${pct(lo - 1)} … ${pct(hi - 1)})</p>
 <svg class="curve" viewBox="0 0 1000 100" preserveAspectRatio="none"><polyline points="${points}" fill="none" stroke="#b4f85b" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>` +
    table(
      ["Strateji", "Net", "Maks. düşüş", "Sharpe", "İşlem", "Kazanç oranı"],
      Object.entries(r.strategies).map(([n, v]) => [
        n,
        pct(v.net),
        pct(v.drawdown),
        num(v.sharpe),
        v.trades,
        pct(v.win),
      ]),
    ) +
    "<p>Her yönde %0,05 komisyon, %0,01 yarı spread, %0,02 kayma ve gerçekleşen funding. Sharpe yıllıklandırılmıştır.</p>";
  $("history").innerHTML =
    "<h2>Test sinyalleri</h2>" +
    table(
      ["Hedef", "Karar", "Güven", "Gerçek", "Net", "Kayıp"],
      r.history
        .slice()
        .reverse()
        .map((v) => [
          date(v.time + 2 * H),
          action(v.position),
          pct(v.confidence),
          direction(v.actual),
          pct(v.net),
          v.loss || "—",
        ]),
    );
  $("errors").innerHTML =
    "<h2>Hatalı yön tahminleri</h2><p>İşlem açılmayan saatler dahil. Gruplar gözlemseldir, nedensellik göstermez.</p>" +
    table(["Rejim / durum", "Adet"], Object.entries(r.failures));
}
let token = 0;
async function refresh() {
  const id = ++token,
    mode = $("mode").value;
  try {
    const res = await fetch("/api/" + mode);
    if (!res.ok) throw Error();
    const data = await res.json();
    if (id === token) render(data, mode === "live");
  } catch {
    if (id === token) {
      $("status").textContent = "Güncel veri alınamadı · Yeniden deneniyor";
      $("forecast").textContent = "Tahmin kapalı";
      $("results").hidden = true;
      $("micro").innerHTML = $("ticker").innerHTML = $("ohlc").textContent = "";
      plot([]);
    }
  } finally {
    if (id === token && (mode === "live" || $("results").hidden))
      setTimeout(() => {
        if (id === token) refresh();
      }, 5000);
  }
}
$("mode").onchange = () => {
  $("results").hidden = true;
  plot([]);
  $("micro").innerHTML = $("ticker").innerHTML = $("ohlc").textContent = "";
  $("status").textContent = "Veri ve modeller hazırlanıyor…";
  $("forecast").textContent = "Analiz bekleniyor…";
  refresh();
};
refresh();
