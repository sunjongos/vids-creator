#!/usr/bin/env python3
"""
Interactive HTML Storyboard & Google Vids Production Control Room Generator.

Reads `normalized_storyboard.json` from a production pack directory and builds
a self-contained `storyboard_preview.html` featuring:
- Architecture Mode badge & Per-Part Google Vids limit gauges (Duration, Video/Audio objects, Slides)
- Proportional timeline strip colored by visual asset type
- Part & Visual-Type filters + instant keyword search
- Per-scene copy-paste cards with 1-click "Copy Narration Script" and "Copy Veo/Omni Prompt"
"""

import argparse
import json
import sys
from pathlib import Path


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__ — Google Vids Production Control Room</title>
<style>
  :root {
    --bg: #0b1120;
    --surface: #111827;
    --surface-2: #1e293b;
    --border: #334155;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --ok: #34d399;
    --warn: #fbbf24;
    --danger: #f87171;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 24px;
    font-family: -apple-system, BlinkMacSystemFont, "Pretendard", "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.55;
  }
  .container { max-width: 1180px; margin: 0 auto; }
  header {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start;
    gap: 16px; padding-bottom: 20px; border-bottom: 1px solid var(--border);
  }
  h1 { margin: 0 0 6px; font-size: 1.55rem; }
  .meta-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; color: var(--muted); font-size: 0.88rem; }
  .badge {
    display: inline-flex; align-items: center; padding: 3px 10px; border-radius: 999px;
    font-size: 0.78rem; font-weight: 600; background: var(--surface-2); border: 1px solid var(--border);
  }
  .badge.mode-single { border-color: var(--ok); color: var(--ok); }
  .badge.mode-multi { border-color: var(--accent); color: var(--accent); }
  .grid-parts {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
    gap: 14px; margin: 20px 0;
  }
  .card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 16px;
  }
  .card h3 { margin: 0 0 10px; font-size: 1rem; display: flex; justify-content: space-between; }
  .gauge { margin-bottom: 9px; font-size: 0.82rem; }
  .gauge-head { display: flex; justify-content: space-between; color: var(--muted); margin-bottom: 3px; }
  .bar-bg { height: 7px; background: var(--surface-2); border-radius: 999px; overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 999px; transition: width 0.25s; }
  .timeline-wrap { margin: 20px 0; }
  .timeline-bar {
    display: flex; height: 26px; border-radius: 8px; overflow: hidden;
    border: 1px solid var(--border); background: var(--surface-2);
  }
  .tl-seg {
    height: 100%; border-right: 1px solid rgba(15,23,42,0.7); cursor: pointer;
    transition: opacity 0.15s;
  }
  .tl-seg:hover { opacity: 0.82; }
  .legend { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 8px; font-size: 0.8rem; color: var(--muted); }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: middle; }
  .controls {
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin: 20px 0 14px;
  }
  button.tab, select, input[type="search"] {
    background: var(--surface); color: var(--text); border: 1px solid var(--border);
    padding: 7px 13px; border-radius: 8px; font-size: 0.86rem;
  }
  button.tab { cursor: pointer; }
  button.tab.active { border-color: var(--accent); color: var(--accent); background: rgba(56,189,248,0.1); }
  input[type="search"] { flex: 1; min-width: 200px; }
  .scene-list { display: flex; flex-direction: column; gap: 12px; }
  .scene-card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 16px;
  }
  .scene-top {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px;
  }
  .scene-title { font-weight: 700; font-size: 1.02rem; }
  .script-box, .prompt-box {
    background: #090e1a; border: 1px solid var(--border); border-radius: 8px;
    padding: 11px 13px; margin-top: 10px; white-space: pre-wrap; font-size: 0.9rem;
  }
  .prompt-box { border-color: #4f46e5; background: rgba(79,70,229,0.08); font-size: 0.84rem; }
  .box-header {
    display: flex; justify-content: space-between; align-items: center;
    font-size: 0.76rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 6px;
  }
  .copy-btn {
    background: var(--surface-2); color: var(--text); border: 1px solid var(--border);
    padding: 3px 10px; border-radius: 6px; font-size: 0.76rem; cursor: pointer;
  }
  .copy-btn:hover { border-color: var(--accent); color: var(--accent); }
  .alert-list { margin: 10px 0 0; padding-left: 18px; font-size: 0.83rem; color: var(--warn); }
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1 id="proj-title"></h1>
      <div class="meta-row" id="proj-meta"></div>
    </div>
    <div id="mode-badge"></div>
  </header>

  <div class="grid-parts" id="parts-grid"></div>

  <div class="timeline-wrap card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <strong style="font-size:0.9rem;">Visual Pacing & Part Seam Timeline</strong>
      <span id="total-runtime" style="font-size:0.84rem;color:var(--muted);"></span>
    </div>
    <div class="timeline-bar" id="timeline-bar"></div>
    <div class="legend" id="timeline-legend"></div>
  </div>

  <div class="controls">
    <div id="part-tabs" style="display:flex;gap:6px;flex-wrap:wrap;"></div>
    <select id="vtype-filter"><option value="ALL">All Visual Types</option></select>
    <input type="search" id="search-box" placeholder="씬 제목, 챕터, 대본 키워드 검색..." />
  </div>

  <div class="scene-list" id="scene-list"></div>
</div>

<script>
const DATA = __JSON_PAYLOAD__;

const TYPE_COLORS = {
  ai_clip: "#818cf8",
  slide: "#38bdf8",
  screen_rec: "#34d399",
  avatar: "#f472b6",
  stock_video: "#fbbf24",
  image: "#94a3b8",
  diagram: "#2dd4bf",
  chart: "#60a5fa",
  text_card: "#cbd5e1",
  hybrid: "#c084fc"
};

function fmtTime(sec) {
  const s = Math.max(0, Math.round(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return h > 0
    ? `${h}:${String(m).padStart(2,"0")}:${String(r).padStart(2,"0")}`
    : `${String(m).padStart(2,"0")}:${String(r).padStart(2,"0")}`;
}

function barColor(pct) {
  if (pct >= 92) return "var(--danger)";
  if (pct >= 78) return "var(--warn)";
  return "var(--ok)";
}

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function gaugeHTML(label, valStr, pct) {
  const w = Math.min(100, Math.max(2, pct));
  return `<div class="gauge">
    <div class="gauge-head"><span>${esc(label)}</span><span>${esc(valStr)} (${pct}%)</span></div>
    <div class="bar-bg"><div class="bar-fill" style="width:${w}%;background:${barColor(pct)};"></div></div>
  </div>`;
}

let activePart = "ALL";

function init() {
  const meta = DATA.meta;
  document.getElementById("proj-title").textContent = meta.title;
  document.getElementById("proj-meta").innerHTML = [
    `<span class="badge">Style: ${esc(meta.style)}</span>`,
    `<span class="badge">Lang: ${esc(meta.language)}</span>`,
    `<span class="badge">Aspect: ${esc(meta.aspect_ratio)}</span>`,
    `<span class="badge">Voice: ${esc(meta.voiceover_preset)}</span>`,
    `<span class="badge">BGM/Part: ${meta.bgm_tracks_per_part}</span>`
  ].join("");

  const isSingle = DATA.mode === "SINGLE";
  document.getElementById("mode-badge").innerHTML = `<span class="badge ${isSingle ? 'mode-single' : 'mode-multi'}">
    ${isSingle ? 'Mode A — Single Vids Project' : `Mode B — Multi-Part (${DATA.parts.length} Parts)`}
  </span>`;

  // Render part gauges
  const partsGrid = document.getElementById("parts-grid");
  let totalSec = 0;
  const allScenes = [];
  const vtypes = new Set();

  partsGrid.innerHTML = DATA.parts.map(p => {
    const st = p.stats;
    totalSec += st.duration_sec;
    p.scenes.forEach(sc => {
      vtypes.add(sc.visual_type);
      allScenes.push({ ...sc, part_number: p.part_number });
    });
    const durPct = Math.round((st.duration_sec / 1800) * 100);
    const vidPct = Math.round((st.video_objects / 50) * 100);
    const audPct = Math.round((st.audio_objects / 50) * 100);
    const sldPct = Math.round((st.slide_count / 45) * 100);
    return `<div class="card">
      <h3><span>Part ${String(p.part_number).padStart(2,"0")}</span><code style="font-size:0.8rem;color:var(--accent);">${esc(p.filename)}</code></h3>
      ${gaugeHTML("Duration (Cap 30:00)", fmtTime(st.duration_sec), durPct)}
      ${gaugeHTML("Video Objects (Cap 50)", `${st.video_objects} / 50`, vidPct)}
      ${gaugeHTML("Audio Objects (Cap 50)", `${st.audio_objects} / 50`, audPct)}
      ${st.slide_count > 0 ? gaugeHTML("AI Slides (Cap 45)", `${st.slide_count} / 45`, sldPct) : ""}
    </div>`;
  }).join("");

  document.getElementById("total-runtime").textContent = `Total: ${fmtTime(totalSec)} (${allScenes.length} scenes)`;

  // Timeline strip
  const tlBar = document.getElementById("timeline-bar");
  tlBar.innerHTML = allScenes.map(sc => {
    const w = Math.max(0.4, (sc.duration_sec / Math.max(totalSec, 1)) * 100);
    const col = TYPE_COLORS[sc.visual_type] || "#64748b";
    return `<div class="tl-seg" style="width:${w}%;background:${col};"
      title="[Part ${sc.part_number} | ${esc(sc.id)}] ${esc(sc.title)} (${esc(sc.visual_type)}, ${fmtTime(sc.duration_sec)})"
      data-scroll-target="scene-${sc.part_number}-${esc(sc.id)}"></div>`;
  }).join("");
  tlBar.querySelectorAll(".tl-seg").forEach(seg => {
    seg.addEventListener("click", () => {
      document.getElementById(seg.getAttribute("data-scroll-target"))?.scrollIntoView({ behavior: "smooth" });
    });
  });

  document.getElementById("timeline-legend").innerHTML = Array.from(vtypes).map(vt =>
    `<span><span class="dot" style="background:${TYPE_COLORS[vt] || '#64748b'};"></span>${esc(vt)}</span>`
  ).join("");

  // Part tabs & visual filter
  const tabsEl = document.getElementById("part-tabs");
  const tabItems = [{ label: "All Parts", val: "ALL" }].concat(
    DATA.parts.map(p => ({ label: `Part ${String(p.part_number).padStart(2,"0")}`, val: String(p.part_number) }))
  );
  tabsEl.innerHTML = tabItems.map(t =>
    `<button class="tab ${t.val === 'ALL' ? 'active' : ''}" data-part="${t.val}">${esc(t.label)}</button>`
  ).join("");
  tabsEl.querySelectorAll("button.tab").forEach(btn => {
    btn.addEventListener("click", () => {
      activePart = btn.dataset.part;
      tabsEl.querySelectorAll("button.tab").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      renderScenes(allScenes);
    });
  });

  const sel = document.getElementById("vtype-filter");
  Array.from(vtypes).sort().forEach(vt => {
    const opt = document.createElement("option");
    opt.value = vt; opt.textContent = vt;
    sel.appendChild(opt);
  });
  sel.addEventListener("change", () => renderScenes(allScenes));
  document.getElementById("search-box").addEventListener("input", () => renderScenes(allScenes));

  renderScenes(allScenes);
}

function copyText(btn, text) {
  navigator.clipboard.writeText(text).then(() => {
    const orig = btn.textContent;
    btn.textContent = "Copied!";
    setTimeout(() => { btn.textContent = orig; }, 1200);
  });
}

function renderScenes(allScenes) {
  const vt = document.getElementById("vtype-filter").value;
  const q = document.getElementById("search-box").value.trim().toLowerCase();
  const filtered = allScenes.filter(sc => {
    if (activePart !== "ALL" && String(sc.part_number) !== activePart) return false;
    if (vt !== "ALL" && sc.visual_type !== vt) return false;
    if (q) {
      const hay = `${sc.id} ${sc.title} ${sc.chapter_title} ${sc.script_clean} ${sc.visual_notes}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const list = document.getElementById("scene-list");
  list.innerHTML = filtered.map((sc, idx) => {
    const col = TYPE_COLORS[sc.visual_type] || "#64748b";
    const alerts = [...(sc.warnings || []), ...(sc.tts_lint || [])];
    return `<div class="scene-card" id="scene-${sc.part_number}-${esc(sc.id)}">
      <div class="scene-top">
        <div>
          <span class="badge" style="border-color:${col};color:${col};margin-right:6px;">Part ${sc.part_number} · ${esc(sc.id)} · ${esc(sc.visual_type)}</span>
          <span class="scene-title">${esc(sc.title)}</span>
        </div>
        <span style="color:var(--muted);font-size:0.86rem;">${esc(sc.chapter_title)} · <strong>~${fmtTime(sc.duration_sec)}</strong></span>
      </div>
      ${sc.visual_notes ? `<div style="font-size:0.85rem;color:var(--muted);">🎬 ${esc(sc.visual_notes)}</div>` : ""}
      ${sc.teleprompter_notes ? `<div style="font-size:0.85rem;color:var(--ok);"> 🖥️ ${esc(sc.teleprompter_notes)}</div>` : ""}
      ${alerts.length ? `<ul class="alert-list">${alerts.map(a => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}
      ${sc.ai_prompt_resolved ? `<div class="prompt-box">
        <div class="box-header"><span>Veo 3.1 / Gemini Omni Clip Prompt</span>
          <button class="copy-btn" data-idx="${idx}" data-field="ai_prompt_resolved">Copy Prompt</button>
        </div>${esc(sc.ai_prompt_resolved)}</div>` : ""}
      ${sc.script_clean ? `<div class="script-box">
        <div class="box-header"><span>Narration Script (Vids Voiceover / Speaker Notes)</span>
          <button class="copy-btn" data-idx="${idx}" data-field="script_clean">Copy Script</button>
        </div>${esc(sc.script_clean)}</div>` : ""}
    </div>`;
  }).join("");

  list.querySelectorAll(".copy-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const sc = filtered[Number(btn.getAttribute("data-idx"))];
      const field = btn.getAttribute("data-field");
      if (sc && sc[field]) copyText(btn, sc[field]);
    });
  });
}

init();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render an interactive HTML storyboard & copy-paste dashboard from normalized_storyboard.json."
    )
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=Path("vids_production_pack"),
        help="Production pack directory containing normalized_storyboard.json.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Custom output HTML path (defaults to <pack-dir>/storyboard_preview.html).",
    )
    args = parser.parse_args()

    norm_path = args.pack_dir / "normalized_storyboard.json"
    if not norm_path.exists():
        print(f"Error: {norm_path} not found. Run scripts/plan_budget.py first.", file=sys.stderr)
        return 1

    data = json.loads(norm_path.read_text(encoding="utf-8"))
    title = data.get("meta", {}).get("title", "Google Vids Storyboard")
    # Prevent `</script>` injection inside inline JSON literal
    safe_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    html_out = (
        HTML_TEMPLATE.replace("__TITLE__", title.replace("<", "&lt;").replace(">", "&gt;"))
        .replace("__JSON_PAYLOAD__", safe_json)
    )
    out_path = args.output or (args.pack_dir / "storyboard_preview.html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_out, encoding="utf-8")
    print(f"Rendered interactive HTML storyboard to: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
