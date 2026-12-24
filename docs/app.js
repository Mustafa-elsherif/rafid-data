"use strict";
// Everything is drawn from data.json, built by `rafid build --page docs/data.json`.
{
  const $ = (id) => document.getElementById(id);
  const svgNS = "http://www.w3.org/2000/svg";
  const fmt = new Intl.NumberFormat("en");
  const short = (n) => n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + "M" : n >= 1e3 ? Math.round(n / 1e3) + "k" : String(n);
  const monthDay = (iso) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  let data = null, chosen = "Egypt";

  function node(tag, attrs, text) {
    const n = document.createElementNS(svgNS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text !== undefined) n.textContent = text;
    return n;
  }

  // The five layouts as streams that meet in one channel. Along the flow is u, across it is v.
  // On a wide screen the flow runs left to right; on a narrow one it runs down the page.
  function drawChannels() {
    const svg = $("channels"), r = data.report, streams = r.channels;
    const wide = (svg.clientWidth || svg.parentElement.clientWidth) >= 700;
    const g = wide
      ? { L: 1000, S: 380, u0: 190, v0: 34, dv: 72, U1: 470, vc: 178, k: 84 / r.files, gates: [540, 660, 810, 930], uq: 715, side: 1 }
      : { L: 760, S: 360, u0: 44, v0: 34, dv: 66, U1: 250, vc: 200, k: 52 / r.files, gates: [310, 420, 570, 690], uq: 470, side: -1 };
    const at = (u, v) => (wide ? [u, v] : [v, u]);
    const pt = (u, v) => at(u, v).map((x) => x.toFixed(1)).join(" ");
    const [w, h] = at(g.L, g.S);
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.replaceChildren();
    const T = streams.reduce((s, c) => s + c.files, 0) * g.k;
    let edge = g.vc - T / 2;
    const mid = (g.u0 + g.U1) / 2;
    streams.forEach((c, i) => {
      const t = Math.max(c.files * g.k, 1.5), v = g.v0 + i * g.dv, e = edge + t / 2;
      edge += c.files * g.k;
      const d = `M${pt(g.u0, v - t / 2)} C${pt(mid, v - t / 2)} ${pt(mid, e - t / 2)} ${pt(g.U1, e - t / 2)}` +
        ` L${pt(g.U1, e + t / 2)} C${pt(mid, e + t / 2)} ${pt(mid, v + t / 2)} ${pt(g.u0, v + t / 2)} Z`;
      svg.append(node("path", { class: "stream s" + i, d }));
      const span = c.first_day.slice(0, 7) + (c.first_day.slice(0, 7) === c.last_day.slice(0, 7) ? "" : " to " + c.last_day.slice(0, 7));
      if (wide) {
        const [x, y] = at(g.u0 - 12, v);
        svg.append(node("text", { x, y: y - 3, "text-anchor": "end", class: "num" }, fmt.format(c.files) + " days"));
        svg.append(node("text", { x, y: y + 14, "text-anchor": "end", class: "dim" }, span));
      } else {
        const [x, y] = at(g.u0 - 12, v);
        svg.append(node("text", { x, y, "text-anchor": "middle", class: "num" }, fmt.format(c.files)));
      }
    });
    if (!wide) {
      const [x, y] = at(g.u0 - 30, g.v0 + 2 * g.dv);
      svg.append(node("text", { x, y, "text-anchor": "middle", class: "dim" }, "days in each layout"));
    }
    const [tx, ty] = at(g.U1, g.vc - T / 2), [tw, th] = at(g.L - g.U1, T);
    svg.append(node("rect", { class: "trunk", x: tx, y: ty, width: tw, height: th }));
    // What the checks set aside leaves the channel for a pool of its own.
    const held = Object.entries(r.outcomes).filter(([k]) => k !== "kept");
    const heldRows = held.reduce((a, [, v]) => a + v, 0);
    const q = g.side, pool = [g.uq + (wide ? 70 : 60), g.vc + q * (T / 2 + (wide ? 92 : 78))];
    svg.append(node("path", { class: "lost", d: `M${pt(g.uq - 3, g.vc + q * T / 2)} C${pt(g.uq + 10, pool[1])} ${pt(pool[0] - 30, pool[1])} ${pt(pool[0], pool[1])} L${pt(pool[0], pool[1] - q * 3)} C${pt(pool[0] - 30, pool[1] - q * 3)} ${pt(g.uq + 13, g.vc + q * T / 2)} ${pt(g.uq + 3, g.vc + q * T / 2)} Z` }));
    const [px, py] = at(...pool);
    svg.append(node("circle", { class: "lost", cx: px, cy: py, r: 10 }));
    const reason = held.sort((a, b) => b[1] - a[1])[0];
    const why = fmt.format(reason[1]) + ": " + reason[0];
    // Beside the pool on a wide screen; under it, and wrapped, on a narrow one.
    const [lx, ly] = wide ? [px + 18, py - 2] : [4, py + 32];
    const lines = [[fmt.format(heldRows) + " rows set aside", "num"]];
    if (wide) lines.push([why, "dim"]);
    else {
      let line = "";
      for (const word of why.split(" ")) {
        if ((line + " " + word).trim().length > 20) { lines.push([line, "dim"]); line = word; } else line = (line + " " + word).trim();
      }
      lines.push([line, "dim"]);
    }
    lines.forEach(([text, kind], i) => svg.append(node("text", { x: lx, y: ly + 17 * i, class: kind }, text)));
    const gates = [
      ["Bronze", fmt.format(r.rows) + " rows", "in one shape"],
      ["Silver", "types checked,", "today's names"],
      ["Gold", fmt.format(r.country_days), "country-days"],
      ["Check", (r.validation.identical * 100).toFixed(1) + "% match", "the official series"],
    ];
    gates.forEach(([name, first, second], i) => {
      const u = g.gates[i];
      const [x1, y1] = at(u, g.vc - T / 2), [x2, y2] = at(u, g.vc + T / 2);
      svg.append(node("line", { class: "gate", x1, y1, x2, y2 }));
      if (wide) {
        svg.append(node("text", { x: u, y: g.vc - T / 2 - 28, "text-anchor": "middle", class: "big" }, name));
        svg.append(node("text", { x: u, y: g.vc - T / 2 - 11, "text-anchor": "middle", class: "num" }, first));
        svg.append(node("text", { x: u, y: g.vc + T / 2 + 20, "text-anchor": "middle", class: "dim" }, second));
      } else {
        const x = g.vc + T / 2 + 12;
        svg.append(node("text", { x, y: u - 6, class: "big" }, name));
        svg.append(node("text", { x, y: u + 11, class: "num" }, first));
        svg.append(node("text", { x, y: u + 27, class: "dim" }, second));
      }
    });
    svg.setAttribute("aria-label", `${streams.length} file layouts covering ${fmt.format(r.files)} days flow into one table of ${fmt.format(r.country_days)} country-days; ${fmt.format(heldRows)} rows are set aside.`);

    $("layouts").replaceChildren(...streams.map((c, i) => {
      const li = document.createElement("li");
      const head = document.createElement("b");
      head.textContent = "Layout " + (i + 1) + " · " + fmt.format(c.files) + " days";
      const when = document.createElement("span");
      when.textContent = monthDay(c.first_day) + " to " + monthDay(c.last_day) + ", " + fmt.format(c.rows) + " rows";
      const cols = document.createElement("code");
      cols.textContent = c.columns.length + " columns: " + c.columns.join(", ");
      li.append(head, when, document.createElement("br"), cols);
      return li;
    }));
  }

  function drawCases() {
    const svg = $("cases");
    if (!data) return;
    const entry = data.countries[chosen];
    const w = svg.clientWidth || 600, h = svg.clientHeight || 290;
    const pad = { l: 44, r: 6, t: 12, b: 26 };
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
    const step = (w - pad.l - pad.r) / n, bw = Math.max(step * 0.7, 1);
    cases.forEach((v, i) => {
      const bh = (h - pad.t - pad.b) * v / top;
      const x = pad.l + i * step + (step - bw) / 2;
      const quiet = entry.days_with_news[i] <= 2 && v > 0;
      const bar = node("rect", { class: "bar" + (i === peak ? " peak" : quiet ? " quiet" : ""), x, y: h - pad.b - bh, width: bw, height: Math.max(bh, 0), rx: Math.min(bw / 2, 2) });
      bar.append(node("title", {}, "Week of " + data.weeks[i] + ": " + fmt.format(v) + " cases, news on " + entry.days_with_news[i] + " days"));
      svg.append(bar);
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
    $("c-note").textContent = "Highest week " + data.weeks[peak] + ": " + fmt.format(top) + " cases.";
    svg.setAttribute("aria-label", "Weekly new cases in " + chosen + ", highest " + fmt.format(top));
  }

  function drawWeeks() {
    const recent = data.countries[chosen].days_with_news.slice(-12);
    const mean = recent.reduce((a, b) => a + b, 0) / recent.length;
    $("weeks").replaceChildren(...recent.map((days) => {
      const col = document.createElement("span");
      for (let d = 7; d >= 1; d--) {
        const cell = document.createElement("i");
        if (d <= days) cell.className = "on";
        col.append(cell);
      }
      return col;
    }));
    $("weeks").setAttribute("aria-label", "Days with new numbers in each of the last 12 weeks: " + recent.join(", "));
    $("g-note").textContent = (mean < 0.5
      ? chosen + " sent almost no new numbers in the last 12 weeks of the data."
      : mean <= 2 ? chosen + " reported about once or twice a week, so its daily numbers say little."
      : chosen + " still reported on most days.") + " Average " + mean.toFixed(1) + " days a week.";
  }

  function drawRhythm() {
    const rows = data.report.findings.reporting_rhythm;
    const most = Math.max(...rows.map((r) => r.share_one_or_two_days));
    $("rhythm-bars").replaceChildren(...rows.map((r) => {
      const d = document.createElement("div");
      const bar = document.createElement("i");
      bar.style.height = (r.share_one_or_two_days / most * 92 + 2) + "%";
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
    drawWeeks();
  }

  fetch("data.json").then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((payload) => {
    data = payload;
    const names = Object.keys(data.countries).sort();
    if (!names.includes(chosen)) chosen = names[0];
    const select = $("country-pick");
    select.replaceChildren(...names.map((n) => { const o = document.createElement("option"); o.textContent = n; o.value = n; return o; }));
    select.value = chosen;
    select.addEventListener("change", () => choose(select.value));
    figures();
    drawChannels();
    drawRhythm();
    drawWeekday();
    choose(chosen);
    let wasWide = null;
    new ResizeObserver(() => {
      drawCases();
      const wide = $("channels").clientWidth >= 700;
      if (wide !== wasWide) { wasWide = wide; drawChannels(); }
    }).observe($("cases"));
  }).catch(() => { $("c-note").textContent = "The data file could not be loaded."; });
}
