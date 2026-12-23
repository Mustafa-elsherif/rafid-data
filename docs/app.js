"use strict";
// Everything is drawn from data.json, built by `rafid build --page docs/data.json`.
{
  const $ = (id) => document.getElementById(id);
  const svgNS = "http://www.w3.org/2000/svg";
  const fmt = new Intl.NumberFormat("en");
  const short = (n) => n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + "M" : n >= 1e3 ? Math.round(n / 1e3) + "k" : String(n);
  let data = null, chosen = "Egypt";

  function node(tag, attrs, text) {
    const n = document.createElementNS(svgNS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text !== undefined) n.textContent = text;
    return n;
  }

  function drawCases() {
    const svg = $("cases");
    if (!data) return;
    const entry = data.countries[chosen];
    const w = svg.clientWidth || 600, h = svg.clientHeight || 290;
    const pad = { l: 48, r: 8, t: 12, b: 26 };
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.replaceChildren();
    const cases = entry.cases, n = cases.length;
    const top = Math.max(...cases, 1);
    const peak = cases.indexOf(top);
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + (h - pad.t - pad.b) * (1 - i / 4);
      svg.append(node("line", { class: "grid", x1: pad.l, x2: w - pad.r, y1: y, y2: y }));
      svg.append(node("text", { x: pad.l - 8, y: y + 4, "text-anchor": "end" }, short(Math.round(top * i / 4))));
    }
    const step = (w - pad.l - pad.r) / n, bw = Math.max(step * 0.62, 1);
    cases.forEach((v, i) => {
      const bh = (h - pad.t - pad.b) * v / top;
      const x = pad.l + i * step + (step - bw) / 2;
      const quiet = entry.days_with_news[i] <= 2 && v > 0;
      svg.append(node("rect", { class: "bar" + (i === peak ? " peak" : quiet ? " quiet" : ""), x, y: h - pad.b - bh, width: bw, height: Math.max(bh, 0), rx: Math.min(bw / 2, 4) }));
    });
    let lastYear = "";
    data.weeks.forEach((week, i) => {
      const year = week.slice(0, 4);
      if (year !== lastYear) {
        lastYear = year;
        svg.append(node("text", { x: pad.l + i * step, y: h - 6 }, year));
      }
    });
    $("c-title").textContent = "Weekly new cases, " + chosen;
    $("c-note").textContent = "Highest week " + data.weeks[peak] + ": " + fmt.format(top) + ". Green weeks had news on two days or fewer.";
    svg.setAttribute("aria-label", "Weekly new cases in " + chosen + ", highest " + fmt.format(top));
  }

  function drawGauge() {
    const recent = data.countries[chosen].days_with_news.slice(-12);
    const mean = recent.reduce((a, b) => a + b, 0) / recent.length;
    $("g-value").textContent = mean.toFixed(1);
    $("g-arc").setAttribute("stroke-dasharray", `${367 * mean / 7} 490`);
    $("g-note").textContent = mean < 0.5
      ? chosen + " sent almost no new numbers in the last 12 weeks of the data."
      : mean <= 2 ? chosen + " reports about once or twice a week, so daily numbers say little."
      : chosen + " still reports on most days.";
  }

  function drawRhythm() {
    const rows = data.report.findings.reporting_rhythm;
    const most = Math.max(...rows.map((r) => r.share_one_or_two_days));
    $("rhythm-bars").replaceChildren(...rows.map((r) => {
      const d = document.createElement("div");
      const bar = document.createElement("i");
      bar.style.height = (r.share_one_or_two_days / most * 82 + 4) + "%";
      if (r.quarter >= "2022-Q2") bar.className = "hi";
      bar.title = r.quarter + ": " + Math.round(r.share_one_or_two_days * 100) + "%";
      const label = document.createElement("span");
      label.textContent = r.quarter.endsWith("Q1") ? r.quarter.slice(0, 4) : "";
      d.append(bar, label);
      return d;
    }));
  }

  function drawWeekday() {
    const rows = data.report.findings.weekday;
    $("weekday").replaceChildren(...rows.map((r) => {
      const d = document.createElement("div");
      const name = document.createElement("span");
      name.textContent = r.name.slice(0, 3);
      const bar = document.createElement("b");
      bar.style.width = (r.relative_to_even / 1.25 * 100) + "%";
      if (r.relative_to_even < 1) bar.className = "low";
      const value = document.createElement("em");
      value.textContent = r.relative_to_even.toFixed(2);
      d.append(name, bar, value);
      return d;
    }));
  }

  function figures() {
    const r = data.report;
    $("f-rows").textContent = (r.rows / 1e6).toFixed(2) + "M";
    $("f-files").textContent = "from " + fmt.format(r.files) + " files in " + r.layouts + " layouts";
    $("f-same").textContent = (r.validation.identical * 100).toFixed(1) + "%";
    const held = Object.entries(r.outcomes).filter(([k]) => k !== "kept").reduce((a, [, v]) => a + v, 0);
    $("f-out").textContent = fmt.format(held);
  }

  function choose(name) {
    chosen = name;
    drawCases();
    drawGauge();
  }

  fetch("data.json").then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((payload) => {
    data = payload;
    const names = Object.keys(data.countries).sort();
    if (!names.includes(chosen)) chosen = names[0];
    const select = $("country");
    select.replaceChildren(...names.map((n) => { const o = document.createElement("option"); o.textContent = n; o.value = n; return o; }));
    select.value = chosen;
    select.addEventListener("change", () => choose(select.value));
    figures();
    drawRhythm();
    drawWeekday();
    choose(chosen);
    const watcher = new ResizeObserver(drawCases);
    watcher.observe($("cases"));
  }).catch(() => { $("c-note").textContent = "The data file could not be loaded."; });
}
