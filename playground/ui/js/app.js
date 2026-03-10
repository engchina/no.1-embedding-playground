const API = "/api/v1";
const SAMPLE_DOCUMENTS = [
  "世帯管理番号は、各世帯を一意に識別するために付与される番号です。住民基本台帳システムにおいて使用されます。",
  "世帯番号とは、住民票に記載される世帯単位の識別番号のことです。転入届や転出届の際に参照されます。",
  "管理番号は、システム内部で使用される一般的な識別子です。様々な業務システムで採番されます。",
  "標準準拠システムとは、地方公共団体情報システムの標準化に関する法律に基づくシステムです。ガバメントクラウド上での運用が想定されています。",
  "ガバメントクラウドは、政府共通のクラウドサービスの利用環境です。AWS、Azure、Google Cloud、OCIが選定されています。",
  "共同利用方式は、複数の地方公共団体が一つのシステムを共同で利用する方式です。コスト削減や運用効率化が期待されます。",
  "個別利用方式は、各地方公共団体が独自にシステムを構築・運用する方式です。カスタマイズの自由度が高いですが、コストがかかります。",
  "赤字決算とは、企業の収益が費用を下回り、損失が発生した状態を指します。",
  "重要な注意事項：本システムの利用にあたっては、個人情報の取り扱いに十分注意してください。",
  "住民基本台帳ネットワークシステムは、住民の利便性の向上と行政事務の効率化を目的としています。",
];
const DEFAULT_WEIGHTING_COMPARE_SCENARIOS = [
  {
    id: "balanced",
    name: "設定 A: 均等重み",
    keywords: [
      "標準準拠版",
      "地方公共団体システム",
      "ガバメントクラウド利用時のシステム構成",
      "共同利用方式",
    ],
    weights: [1, 1, 1, 1],
  },
  {
    id: "priority_joint_use",
    name: "設定 B: 「共同利用方式」を重視",
    keywords: [
      "標準準拠版",
      "地方公共団体システム",
      "ガバメントクラウド利用時のシステム構成",
      "共同利用方式",
    ],
    weights: [1, 1, 1, 5],
  },
];
let weightingCompareDefaults = DEFAULT_WEIGHTING_COMPARE_SCENARIOS.map((scenario) => ({
  ...scenario,
  keywords: [...scenario.keywords],
  weights: [...scenario.weights],
}));
let visualSlides = [];
let sampleDocumentsReady = false;
let sampleDocumentsPromise = null;

// ─── Tab Navigation ────────────────────────────────────────────────────────

function activatePanel(panelName) {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.panel === panelName);
  });
  document.querySelectorAll(".panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `panel-${panelName}`);
  });
}

function jumpToPanel(panelName) {
  activatePanel(panelName);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => activatePanel(tab.dataset.panel));
});

// ─── API ───────────────────────────────────────────────────────────────────

async function api(path, body = null) {
  const opts = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : { method: "GET" };
  const res = await fetch(API + path, opts);
  return parseApiResponse(res);
}

async function apiDelete(path) {
  const res = await fetch(API + path, { method: "DELETE" });
  return parseApiResponse(res);
}

async function parseApiResponse(res) {
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    const json = await res.json();
    if (!res.ok || (json.errorMessages && json.errorMessages.length > 0)) {
      const message = (json.errorMessages && json.errorMessages.length > 0)
        ? json.errorMessages.join(", ")
        : `HTTP ${res.status}`;
      throw new Error(message);
    }
    return json.data;
  }

  const text = await res.text();
  const body = text.trim();
  if (body.startsWith("<")) {
    throw new Error(`サーバーエラー (HTTP ${res.status})。HTML が返されました。バックエンドログを確認してください。`);
  }
  throw new Error(body || `HTTP ${res.status}`);
}

function esc(s) { const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }

function renderEmptyState(title, message, tone = "neutral") {
  const cls = tone === "error" ? "empty-state is-error" : "empty-state";
  return `<div class="${cls}">
    <span class="empty-state-label">案内</span>
    <strong>${esc(title)}</strong>
    <p>${esc(message)}</p>
  </div>`;
}

function prepareResultStage(el) {
  if (!el) return;
  el.innerHTML = "";
}

function setLoading(btn, on) {
  if (!btn) return;
  if (on) { btn._orig = btn.textContent; btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> 処理中...'; }
  else { btn.disabled = false; btn.textContent = btn._orig || "実行"; }
}

function getButtonFromEvent(evt) {
  return evt && evt.currentTarget ? evt.currentTarget : evt && evt.target ? evt.target : null;
}

function truncateLabel(label, maxLength = 28) {
  label = String(label ?? "");
  return label.length > maxLength ? `${label.slice(0, maxLength - 1)}…` : label;
}

function fillIfEmpty(id, value) {
  const el = document.getElementById(id);
  if (el && !el.value.trim()) el.value = value;
}

function ensurePresetDocuments() {
  fillIfEmpty("docTexts", SAMPLE_DOCUMENTS.join("\n\n"));
  fillIfEmpty("docSource", "preset");
}

async function ensureSampleDocumentsReady() {
  if (sampleDocumentsReady) return false;
  if (sampleDocumentsPromise) return sampleDocumentsPromise;

  sampleDocumentsPromise = (async () => {
    const docData = await api("/documents");
    if ((docData.total || 0) > 0) {
      sampleDocumentsReady = true;
      return false;
    }

    await api("/documents", { texts: SAMPLE_DOCUMENTS, source: "sample:auto" });
    sampleDocumentsReady = true;
    await checkHealth();

    const docListEl = document.getElementById("docList");
    if (docListEl) {
      await loadDocs();
    }
    return true;
  })().finally(() => {
    sampleDocumentsPromise = null;
  });

  return sampleDocumentsPromise;
}

function createSampleSlideDataUrl(spec) {
  const canvas = document.createElement("canvas");
  canvas.width = 960;
  canvas.height = 540;
  const ctx = canvas.getContext("2d");

  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  ctx.fillStyle = "#f8fafc";
  ctx.fillRect(48, 84, 864, 390);
  ctx.strokeStyle = "#d0d5dd";
  ctx.lineWidth = 2;
  ctx.strokeRect(48, 84, 864, 390);

  ctx.fillStyle = "#1d2939";
  ctx.font = "bold 34px 'Noto Sans JP'";
  ctx.fillText(spec.title, 72, 138);

  ctx.font = "26px 'Noto Sans JP'";
  spec.lines.forEach((line, index) => {
    ctx.fillStyle = line.color;
    ctx.fillText(line.text, 92, 220 + index * 58);
  });

  ctx.fillStyle = "#98a2b3";
  ctx.font = "18px 'Noto Sans JP'";
  ctx.fillText(spec.footer, 72, 494);
  return canvas.toDataURL("image/png");
}

function buildVisualSampleSlides() {
  return [
    {
      label: "サンプル 1: 赤字の注意書き",
      data_url: createSampleSlideDataUrl({
        title: "運用上の注意",
        lines: [
          { text: "通常の説明文をここに記載します。", color: "#1d2939" },
          { text: "赤い文字で強調された注意事項です。", color: "#d92d20" },
          { text: "作業前に必ず確認してください。", color: "#1d2939" },
        ],
        footer: "赤字テキストを含むスライド",
      }),
    },
    {
      label: "サンプル 2: 通常の本文",
      data_url: createSampleSlideDataUrl({
        title: "システム構成概要",
        lines: [
          { text: "地方公共団体システムの標準構成を説明します。", color: "#1d2939" },
          { text: "ガバメントクラウド利用時の前提条件です。", color: "#1d2939" },
          { text: "共同利用方式の記載はありません。", color: "#475467" },
        ],
        footer: "赤色強調なし",
      }),
    },
    {
      label: "サンプル 3: 赤色ラベル中心",
      data_url: createSampleSlideDataUrl({
        title: "警告ラベル例",
        lines: [
          { text: "警告", color: "#d92d20" },
          { text: "本文の一部だけが赤いラベルで強調されています。", color: "#1d2939" },
          { text: "重要な設定変更前に確認してください。", color: "#1d2939" },
        ],
        footer: "視覚的な赤色強調あり",
      }),
    },
  ];
}

function renderVisualSlidePreview() {
  const container = document.getElementById("visualImagePreview");
  if (!container) return;
  if (visualSlides.length === 0) {
    container.innerHTML = '<p class="visual-empty">画像がありません。サンプル画像を読み込むか、画像をアップロードしてください。</p>';
    return;
  }

  container.innerHTML = visualSlides.map((slide, index) => `
    <div class="visual-thumb-card">
      <img src="${slide.data_url}" alt="${esc(slide.label)}" class="visual-thumb">
      <div class="visual-thumb-meta">
        <strong>${esc(slide.label)}</strong>
        <button class="visual-thumb-remove" onclick="removeVisualSlide(${index})">削除</button>
      </div>
    </div>
  `).join("");
}

function loadVisualSampleSlides() {
  visualSlides = buildVisualSampleSlides();
  renderVisualSlidePreview();
}

function clearVisualSlides() {
  visualSlides = [];
  const input = document.getElementById("visualImageInput");
  if (input) input.value = "";
  renderVisualSlidePreview();
}

function removeVisualSlide(index) {
  visualSlides.splice(index, 1);
  renderVisualSlidePreview();
}

function registerVisualImageInput() {
  const input = document.getElementById("visualImageInput");
  if (!input) return;
  input.addEventListener("change", async () => {
    const files = Array.from(input.files || []);
    if (files.length === 0) return;
    const loaded = await Promise.all(files.map((file) => new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve({
        label: file.name,
        data_url: String(reader.result || ""),
      });
      reader.onerror = () => reject(new Error(`画像の読み込みに失敗しました: ${file.name}`));
      reader.readAsDataURL(file);
    })));
    visualSlides = loaded;
    renderVisualSlidePreview();
  });
}

function applyPreset(name) {
  ensurePresetDocuments();

  if (name === "household") {
    document.getElementById("heatmapTexts").value = "世帯管理番号\n世帯番号\n管理番号\n世帯管理\n番号管理";
    document.getElementById("tokenQuery").value = "世帯管理番号";
    document.getElementById("tokenCompare").value = "世帯番号\n管理番号\n世帯管理番号を教えてください";
    document.getElementById("exactQuery").value = "世帯管理番号";
    document.getElementById("exactPhrases").value = "世帯管理番号";
    document.getElementById("excludePhrases").value = "世帯番号";
    document.getElementById("exactBoost").value = "0.1";
    document.getElementById("excludeNonExact").checked = false;
    ensureSampleDocumentsReady().catch(() => {});
    jumpToPanel("tokenization");
    return;
  }

  if (name === "priority") {
    resetAllWeightScenarios();
    jumpToPanel("weighting");
    return;
  }

  if (name === "visual") {
    document.getElementById("visualQuery").value = "赤字";
    document.getElementById("visualRewrites").value = "赤字\n赤い文字で強調された注意書き\n赤色テキストの警告文\n[赤字]の注意事項";
    loadVisualSampleSlides();
    jumpToPanel("visual");
    return;
  }

  if (name === "delimiter") {
    document.getElementById("delimKeywords").value = "標準準拠版\n地方公共団体システム\nガバメントクラウド\n共同利用方式";
    ensureSampleDocumentsReady().catch(() => {});
    jumpToPanel("delimiters");
  }
}

// ─── Color Utilities ───────────────────────────────────────────────────────

const TYPE_COLORS = {
  full: "#1a73e8",
  character: "#e8710a",
  unit: "#12b76a",
  morpheme: "#12b76a",
  bigram: "#7c3aed",
  compare: "#f04438",
  text: "#1a73e8",
  image: "#e8710a",
  delimiter: "#7c3aed",
  default: "#667085",
};

function typeColor(type) { return TYPE_COLORS[type] || TYPE_COLORS.default; }

function simColor(v) {
  // Green (high) → Yellow (mid) → Red (low)
  const r = v < 0.5 ? 255 : Math.round(255 * (1 - v) * 2);
  const g = v > 0.5 ? 200 : Math.round(200 * v * 2);
  return `rgb(${r},${g},80)`;
}

function simColorAlpha(v, a) {
  const r = v < 0.5 ? 255 : Math.round(255 * (1 - v) * 2);
  const g = v > 0.5 ? 200 : Math.round(200 * v * 2);
  return `rgba(${r},${g},80,${a})`;
}

function scoreBadgeClass(v) { return v > 0.85 ? "high" : v > 0.65 ? "medium" : "low"; }

// ─── Visualization: Heatmap ────────────────────────────────────────────────

function renderHeatmapCard(labels, matrix, title = "コサイン類似度ヒートマップ") {
  const cellSize = Math.min(60, Math.max(36, 500 / labels.length));
  const labelWidth = Math.min(160, Math.max(80, ...labels.map(l => l.length * 8)));
  const w = labelWidth + labels.length * cellSize + 20;
  const h = 30 + labels.length * cellSize + 20;

  const canvas = document.createElement("canvas");
  canvas.width = w * 2; canvas.height = h * 2;
  canvas.style.width = w + "px"; canvas.style.height = h + "px";
  const ctx = canvas.getContext("2d");
  ctx.scale(2, 2);

  const ox = labelWidth, oy = 30;

  // Column headers
  ctx.save();
  ctx.font = "11px 'Noto Sans JP', sans-serif";
  ctx.fillStyle = "#667085";
  ctx.textAlign = "center";
  for (let j = 0; j < labels.length; j++) {
    const x = ox + j * cellSize + cellSize / 2;
    ctx.save();
    ctx.translate(x, oy - 6);
    ctx.rotate(-0.5);
    ctx.fillText(labels[j].substring(0, 14), 0, 0);
    ctx.restore();
  }
  ctx.restore();

  // Rows
  for (let i = 0; i < labels.length; i++) {
    const y = oy + i * cellSize;
    // Row label
    ctx.font = "11px 'Noto Sans JP', sans-serif";
    ctx.fillStyle = "#1d2939";
    ctx.textAlign = "right";
    ctx.fillText(labels[i].substring(0, 18), ox - 8, y + cellSize / 2 + 4);

    // Cells
    for (let j = 0; j < labels.length; j++) {
      const x = ox + j * cellSize;
      const v = matrix[i][j];
      ctx.fillStyle = simColor(v);
      ctx.fillRect(x + 1, y + 1, cellSize - 2, cellSize - 2);
      ctx.fillStyle = v > 0.7 ? "#fff" : "#1d2939";
      ctx.font = "bold 10px 'JetBrains Mono', monospace";
      ctx.textAlign = "center";
      ctx.fillText(v.toFixed(2), x + cellSize / 2, y + cellSize / 2 + 4);
    }
  }

  const container = document.createElement("div");
  container.className = "heatmap-container";
  container.appendChild(canvas);

  const card = document.createElement("div");
  card.className = "viz-card viz-heatmap";
  card.innerHTML = `<h4>${esc(title)}</h4>`;
  card.appendChild(container);
  return card;
}

// ─── Visualization: Bar Chart ──────────────────────────────────────────────

function renderBarChart(items, labelKey, valueKey, colorFn) {
  if (!items || items.length === 0) {
    return renderEmptyState("表示データがありません", "比較できる数値データが返っていません。");
  }
  let html = '<div class="bar-chart">';
  const maxVal = Math.max(...items.map(it => it[valueKey]), 0.01);
  for (const item of items) {
    const v = item[valueKey];
    const pct = Math.max(0, Math.min(100, (v / maxVal) * 100));
    const color = colorFn ? colorFn(v) : simColor(v);
    html += `<div class="bar-row">
      <div class="bar-label" title="${esc(item[labelKey])}">${esc(item[labelKey])}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${pct}%;background:${color}"></div></div>
      <div class="bar-value">${v.toFixed(4)}</div>
    </div>`;
  }
  html += "</div>";
  return html;
}

function renderTokenBreakdown(decomposition) {
  const rows = [
    { label: "全文", tokens: [decomposition.full] },
    { label: "文字", tokens: decomposition.characters || [] },
    { label: "擬似語彙", tokens: decomposition.morphemes || [] },
    { label: "bigram", tokens: decomposition.bigrams || [] },
  ];

  let html = '<div class="token-breakdown">';
  rows.forEach((row) => {
    html += `<div class="token-row">
      <div class="token-kind">${esc(row.label)}</div>
      <div class="token-chip-list">`;
    if (row.tokens.length === 0) {
      html += '<span class="token-empty">なし</span>';
    } else {
      row.tokens.forEach((token) => {
        html += `<span class="token-chip">${esc(token)}</span>`;
      });
    }
    html += "</div></div>";
  });
  html += "</div>";
  return html;
}

function renderScoreMatrix(rows, cols, matrix, options = {}) {
  if (!rows || !cols || !matrix || rows.length === 0 || cols.length === 0) {
    return renderEmptyState("行列データがありません", "行または列が空のため表示できません。");
  }

  const values = matrix.flat().filter((value) => Number.isFinite(value));
  if (values.length === 0) {
    return renderEmptyState("行列データがありません", "有効なスコアが含まれていません。");
  }

  const min = options.min ?? Math.min(...values);
  const max = options.max ?? Math.max(...values);
  const formatter = options.formatter || ((value) => value.toFixed(3));
  const rowLabelTitle = options.rowLabelTitle || "対象";
  const legend = options.legend !== false;

  let html = '<div class="score-matrix-wrap"><table class="score-matrix">';
  html += `<thead><tr><th>${esc(rowLabelTitle)}</th>`;
  cols.forEach((col) => {
    html += `<th title="${esc(col)}">${esc(truncateLabel(col, 18))}</th>`;
  });
  html += "</tr></thead><tbody>";

  rows.forEach((row, rowIndex) => {
    const rowValues = matrix[rowIndex] || [];
    const rowMax = rowValues.length > 0 ? Math.max(...rowValues) : null;
    html += `<tr><th title="${esc(row)}">${esc(truncateLabel(row, 24))}</th>`;
    cols.forEach((_, colIndex) => {
      const value = rowValues[colIndex];
      if (!Number.isFinite(value)) {
        html += '<td class="score-matrix-empty">-</td>';
        return;
      }
      const ratio = max === min ? 1 : (value - min) / (max - min);
      const isRowMax = rowMax !== null && value === rowMax && rowValues.length > 1;
      const background = simColorAlpha(ratio, 0.18 + ratio * 0.58);
      const border = isRowMax ? "2px solid rgba(18,183,106,0.55)" : "1px solid rgba(0,0,0,0.05)";
      html += `<td title="${formatter(value)}" style="background:${background};border:${border}">
        <span class="score-matrix-value">${formatter(value)}</span>
      </td>`;
    });
    html += "</tr>";
  });

  html += "</tbody></table></div>";
  if (legend) {
    html += '<div class="score-matrix-legend"><span>弱い</span><div class="score-matrix-scale"></div><span>強い</span></div>';
  }
  return html;
}

function renderRankShift(standardResults, adjustedResults, options = {}) {
  if ((!standardResults || standardResults.length === 0) && (!adjustedResults || adjustedResults.length === 0)) {
    return renderEmptyState("順位差はありません", "比較対象の結果セットがまだありません。");
  }

  const standardLabel = options.standardLabel || "通常";
  const adjustedLabel = options.adjustedLabel || "調整後";
  const byKey = new Map();

  (standardResults || []).forEach((result, index) => {
    const key = result.id || result.text || `standard-${index}`;
    byKey.set(key, {
      text: result.text || "",
      standardRank: index + 1,
      standardScore: result.similarity ?? result.base_similarity ?? result.weighted_similarity ?? null,
      adjustedRank: null,
      adjustedScore: null,
    });
  });

  (adjustedResults || []).forEach((result, index) => {
    const key = result.id || result.text || `adjusted-${index}`;
    const item = byKey.get(key) || {
      text: result.text || "",
      standardRank: null,
      standardScore: null,
      adjustedRank: null,
      adjustedScore: null,
    };
    item.adjustedRank = index + 1;
    item.adjustedScore = result.ranking_score ?? result.weighted_similarity ?? result.similarity ?? null;
    byKey.set(key, item);
  });

  const rows = Array.from(byKey.values()).sort((a, b) => {
    const aRank = a.adjustedRank ?? a.standardRank ?? 999;
    const bRank = b.adjustedRank ?? b.standardRank ?? 999;
    return aRank - bRank;
  });

  let html = '<div class="score-matrix-wrap"><table class="rank-shift-table">';
  html += `<thead><tr><th>候補</th><th>${esc(standardLabel)}</th><th>${esc(adjustedLabel)}</th><th>変化</th><th>スコア</th></tr></thead><tbody>`;
  rows.forEach((row) => {
    const delta = row.standardRank && row.adjustedRank ? row.standardRank - row.adjustedRank : null;
    let deltaLabel = "新規";
    let deltaClass = "rank-same";
    if (delta !== null) {
      if (delta > 0) {
        deltaLabel = `↑ ${delta}`;
        deltaClass = "rank-up";
      } else if (delta < 0) {
        deltaLabel = `↓ ${Math.abs(delta)}`;
        deltaClass = "rank-down";
      } else {
        deltaLabel = "→ 0";
      }
    }
    const scoreText = [
      row.standardScore !== null ? `${standardLabel}: ${row.standardScore.toFixed(4)}` : null,
      row.adjustedScore !== null ? `${adjustedLabel}: ${row.adjustedScore.toFixed(4)}` : null,
    ].filter(Boolean).join(" / ");
    html += `<tr>
      <td title="${esc(row.text)}">${esc(truncateLabel(row.text || "-", 52))}</td>
      <td>${row.standardRank ?? "-"}</td>
      <td>${row.adjustedRank ?? "-"}</td>
      <td><span class="${deltaClass}">${deltaLabel}</span></td>
      <td class="rank-score">${esc(scoreText || "-")}</td>
    </tr>`;
  });
  html += "</tbody></table></div>";
  return html;
}

function renderDelimiterSummary(delimiterAnalysis, searchComparison) {
  if (!delimiterAnalysis || delimiterAnalysis.length === 0) {
    return renderEmptyState("要約対象がありません", "区切り文字の比較結果がまだ返っていません。");
  }
  const alternatives = delimiterAnalysis.filter((item) => item.delimiter !== "half_space");
  const bestAlternative = alternatives.length > 0
    ? alternatives.reduce((best, item) => item.similarity_to_baseline > best.similarity_to_baseline ? item : best, alternatives[0])
    : delimiterAnalysis[0];
  const weakestAlternative = alternatives.length > 0
    ? alternatives.reduce((worst, item) => item.similarity_to_baseline < worst.similarity_to_baseline ? item : worst, alternatives[0])
    : delimiterAnalysis[delimiterAnalysis.length - 1];
  const bestSearch = (searchComparison || [])
    .filter((item) => item.top_results && item.top_results.length > 0)
    .sort((a, b) => (b.top_results[0]?.similarity || 0) - (a.top_results[0]?.similarity || 0))[0];
  const bestLabel = bestAlternative.delimiter_display || bestAlternative.delimiter;
  const weakLabel = weakestAlternative.delimiter_display || weakestAlternative.delimiter;
  const bestSearchLabel = bestSearch ? (bestSearch.delimiter_display || bestSearch.delimiter) : "";

  let html = '<div class="pair-list">';
  html += `<div class="pair-card"><div class="pair-texts">基準に最も近い区切り</div><div class="score-badge ${scoreBadgeClass(bestAlternative.similarity_to_baseline)}">${esc(bestLabel)}</div></div>`;
  html += `<div class="pair-card"><div class="pair-texts">変化が最も大きい区切り</div><div class="score-badge ${scoreBadgeClass(weakestAlternative.similarity_to_baseline)}">${esc(weakLabel)}</div></div>`;
  if (bestSearch) {
    html += `<div class="pair-card"><div class="pair-texts">検索で最も強かった区切り: ${esc(bestSearchLabel)}</div><div class="score-badge ${scoreBadgeClass(bestSearch.top_results[0].similarity)}">${bestSearch.top_results[0].similarity.toFixed(4)}</div></div>`;
  }
  html += "</div>";
  return html;
}

function renderDelimiterCatalog(rows) {
  if (!rows || rows.length === 0) {
    return renderEmptyState("区切り文字一覧がありません", "比較対象の区切り文字が生成されませんでした。");
  }

  let html = '<div class="score-matrix-wrap"><table class="rank-shift-table delimiter-catalog-table"><thead><tr><th>説明</th><th>記号</th><th>結合後 Query</th></tr></thead><tbody>';
  rows.forEach((row) => {
    html += `<tr>
      <td>${esc(row.delimiter || "-")}</td>
      <td><code>${esc(`"${row.delimiter_symbol || ""}"`)}</code></td>
      <td class="delimiter-query-cell" title="${esc(row.query || "-")}"><code>${esc(row.query || "-")}</code></td>
    </tr>`;
  });
  html += "</tbody></table></div>";
  return html;
}

function renderSearchComparisonTable(rows, labelKey, labelTitle) {
  if (!rows || rows.length === 0) {
    return renderEmptyState("検索比較結果がありません", "Top-1 の比較結果がまだありません。");
  }

  let html = `<div class="score-matrix-wrap"><table class="rank-shift-table delimiter-search-table"><thead><tr><th>${esc(labelTitle)}</th><th>Top-1 類似度</th><th>Top-1 テキスト</th></tr></thead><tbody>`;
  rows.forEach((row) => {
    const top = row.top_results && row.top_results.length > 0 ? row.top_results[0] : null;
    html += `<tr>
      <td>${esc(row[labelKey])}</td>
      <td>${top ? top.similarity.toFixed(4) : "-"}</td>
      <td class="delimiter-search-text-cell" title="${top ? esc(top.text) : "-"}">${top ? esc(top.text) : "-"}</td>
    </tr>`;
  });
  html += "</tbody></table></div>";
  return html;
}

function uniqueTerms(terms) {
  return [...new Set((terms || []).filter(Boolean))];
}

function collectEmphasisTerms(keywords, weights) {
  if (!keywords || !weights || keywords.length !== weights.length || keywords.length === 0) {
    return [];
  }
  const maxWeight = Math.max(...weights);
  const minWeight = Math.min(...weights);
  if (maxWeight <= minWeight) return [];
  return keywords.filter((keyword, index) => weights[index] === maxWeight && keyword);
}

function findHighlightMatches(text, terms) {
  const candidates = uniqueTerms(terms).sort((a, b) => b.length - a.length);
  const matches = [];
  candidates.forEach((term) => {
    let startIndex = 0;
    while (startIndex < text.length) {
      const idx = text.indexOf(term, startIndex);
      if (idx === -1) break;
      matches.push({ start: idx, end: idx + term.length, term });
      startIndex = idx + term.length;
    }
  });

  matches.sort((a, b) => {
    if (a.start !== b.start) return a.start - b.start;
    return (b.end - b.start) - (a.end - a.start);
  });

  const selected = [];
  let cursor = -1;
  matches.forEach((match) => {
    if (match.start >= cursor) {
      selected.push(match);
      cursor = match.end;
    }
  });
  return selected;
}

function highlightText(text, terms, emphasisTerms = []) {
  const raw = String(text || "");
  const matches = findHighlightMatches(raw, terms);
  if (matches.length === 0) return esc(raw);

  const emphasisSet = new Set(emphasisTerms || []);
  let html = "";
  let cursor = 0;
  matches.forEach((match) => {
    if (cursor < match.start) html += esc(raw.slice(cursor, match.start));
    const cls = emphasisSet.has(match.term) ? "term-highlight emphasis" : "term-highlight";
    html += `<mark class="${cls}">${esc(raw.slice(match.start, match.end))}</mark>`;
    cursor = match.end;
  });
  if (cursor < raw.length) html += esc(raw.slice(cursor));
  return html;
}

function cloneWeightingScenarios(scenarios) {
  return (scenarios || []).map((scenario) => ({
    ...scenario,
    keywords: [...(scenario.keywords || [])],
    weights: [...(scenario.weights || [])],
  }));
}

function weightScenarioRowHtml(keyword = "", weight = 1) {
  return `<div class="keyword-row">
    <input type="text" class="scenario-keyword" value="${esc(keyword)}" placeholder="キーワード">
    <input type="number" class="scenario-weight" value="${weight}" min="0.1" step="0.1">
    <button class="remove-kw" onclick="removeScenarioKeyword(this)">x</button>
  </div>`;
}

function renderWeightScenarioEditor(side, scenario) {
  const container = document.getElementById(`weightScenario${side}List`);
  if (!container) return;
  container.dataset.scenarioId = scenario.id || side;
  container.dataset.scenarioName = scenario.name || `設定 ${side}`;
  container.innerHTML = (scenario.keywords || []).map(
    (keyword, index) => weightScenarioRowHtml(keyword, scenario.weights?.[index] ?? 1)
  ).join("");
}

function addScenarioKeyword(side) {
  const container = document.getElementById(`weightScenario${side}List`);
  if (!container) return;
  container.insertAdjacentHTML("beforeend", weightScenarioRowHtml("", 1));
}

function removeScenarioKeyword(btn) {
  const container = btn.closest("[id^='weightScenario']");
  if (!container) return;
  if (container.querySelectorAll(".keyword-row").length > 1) {
    btn.parentElement.remove();
  }
}

function collectWeightScenario(side, index) {
  const container = document.getElementById(`weightScenario${side}List`);
  const rows = container ? container.querySelectorAll(".keyword-row") : [];
  const keywords = [];
  const weights = [];
  rows.forEach((row) => {
    const keyword = row.querySelector(".scenario-keyword")?.value.trim() || "";
    const weight = parseFloat(row.querySelector(".scenario-weight")?.value || "1");
    if (!keyword) return;
    keywords.push(keyword);
    weights.push(weight);
  });
  if (keywords.length === 0) {
    throw new Error(`設定 ${side} にキーワードを1つ以上入力してください`);
  }
  if (weights.some((weight) => !Number.isFinite(weight) || weight <= 0)) {
    throw new Error(`設定 ${side} の重みは 0 より大きい値にしてください`);
  }
  return {
    id: container?.dataset.scenarioId || `scenario_${side.toLowerCase()}`,
    name: container?.dataset.scenarioName || `設定 ${side}`,
    keywords,
    weights,
  };
}

function resetWeightScenario(side) {
  const index = side === "A" ? 0 : 1;
  const scenario = weightingCompareDefaults[index] || DEFAULT_WEIGHTING_COMPARE_SCENARIOS[index];
  if (!scenario) return;
  renderWeightScenarioEditor(side, scenario);
}

function resetAllWeightScenarios() {
  resetWeightScenario("A");
  resetWeightScenario("B");
  runWeightingCompare();
}

function renderCoverageTags(label, terms, emphasisTerms = []) {
  if (!terms || terms.length === 0) {
    return `<div class="coverage-line"><span class="coverage-label">${esc(label)}</span><span class="coverage-empty">なし</span></div>`;
  }
  const emphasisSet = new Set(emphasisTerms);
  const tags = terms.map((term) => `<span class="coverage-tag ${emphasisSet.has(term) ? "emphasis" : ""}">${esc(term)}</span>`).join("");
  return `<div class="coverage-line"><span class="coverage-label">${esc(label)}</span>${tags}</div>`;
}

function renderExampleCorpus(items, highlightTerms = [], emphasisTerms = []) {
  if (!items || items.length === 0) {
    return renderEmptyState("例示コーパスがありません", "比較用のサンプル文書が用意されていません。");
  }
  let html = '<div class="pair-list">';
  items.forEach((item) => {
    html += `<div class="pair-card wrap">
      <div class="pair-texts grow">
        <div class="result-title">${esc(item.title || "例示スライド")}</div>
        ${highlightText(item.text, highlightTerms, emphasisTerms)}
      </div>
    </div>`;
  });
  html += "</div>";
  return html;
}

function renderVisualImageResults(results, images) {
  if (!results || results.length === 0) {
    return renderEmptyState("画像結果がありません", "比較できる画像スコアがまだありません。");
  }
  const byIndex = new Map((images || []).map((image, index) => [index, image]));
  let html = '<div class="pair-list">';
  results.forEach((result) => {
    const slide = byIndex.get(result.image_index);
    html += `<div class="pair-card visual-result-card wrap">
      <div class="visual-result-media">
        ${slide ? `<img src="${slide.data_url}" alt="${esc(result.image_label)}" class="visual-result-thumb">` : ""}
      </div>
      <div class="pair-texts grow">
        <div class="result-title">${esc(result.image_label)}</div>
        <div class="result-inline-note">画像と Query の類似度</div>
      </div>
      <div class="score-badge ${scoreBadgeClass(result.similarity)}">${result.similarity.toFixed(4)}</div>
    </div>`;
  });
  html += "</div>";
  return html;
}

function renderExampleScenarioResults(scenario) {
  const results = scenario.results || [];
  if (results.length === 0) {
    return renderEmptyState("結果がありません", "この設定では比較できる候補がまだありません。");
  }
  const emphasisTerms = collectEmphasisTerms(scenario.keywords, scenario.weights);
  let html = '<div class="pair-list">';
  results.forEach((result, index) => {
    const coverage = renderCoverageTags("一致語", result.matched_keywords, emphasisTerms);
    const missing = renderCoverageTags("不足語", result.missing_keywords, emphasisTerms);
    html += `<div class="pair-card scenario-result wrap">
      <div class="result-rank">#${index + 1}</div>
      <div class="pair-texts grow">
        ${result.metadata && result.metadata.title ? `<div class="result-title">${esc(result.metadata.title)}</div>` : ""}
        ${highlightText(result.text || "", scenario.keywords, emphasisTerms)}
        <div class="result-meta">${coverage}${missing}</div>
      </div>
      <div class="score-badge ${scoreBadgeClass(result.weighted_similarity || 0)}">${(result.weighted_similarity || 0).toFixed(4)}</div>
    </div>`;
  });
  html += "</div>";
  return html;
}

function renderWeightingExampleCorpus(targetEl, data) {
  const scenarios = (data.scenarios || []).slice(0, 2);
  const allKeywords = uniqueTerms(scenarios.flatMap((scenario) => scenario.keywords || []));
  const allEmphasisTerms = uniqueTerms(
    scenarios.flatMap((scenario) => collectEmphasisTerms(scenario.keywords, scenario.weights))
  );
  targetEl.innerHTML = renderExampleCorpus(data.corpus, allKeywords, allEmphasisTerms);
}

function renderWeightingCompareResults(targetEl, data) {
  prepareResultStage(targetEl);
  const scenarios = (data.scenarios || []).slice(0, 2);
  const grid = document.createElement("div");
  grid.className = "viz-grid";

  scenarios.forEach((scenario) => {
    const card = document.createElement("div");
    card.className = "viz-card";
    const emphasisTerms = collectEmphasisTerms(scenario.keywords, scenario.weights);
    card.innerHTML = `<h4>${esc(scenario.name)} の結果</h4>
      <div class="scenario-setting">
        <div class="weight-chip-list">
          ${scenario.keywords.map((keyword, index) => {
            const cls = emphasisTerms.includes(keyword) ? "weight-chip emphasis" : "weight-chip";
            const normalized = scenario.normalized_weights?.[index] ?? 0;
            return `<span class="${cls}">${esc(keyword)} <strong>x${scenario.weights[index]}</strong> <em>${normalized.toFixed(2)}</em></span>`;
          }).join("")}
        </div>
      </div>
      ${renderExampleScenarioResults(scenario)}`;
    grid.appendChild(card);
  });

  if (scenarios.length === 2) {
    const shiftCard = document.createElement("div");
    shiftCard.className = "viz-card viz-full";
    shiftCard.innerHTML = "<h4>設定 A / B の順位差</h4>"
      + renderRankShift(scenarios[0].results, scenarios[1].results, {
        standardLabel: "A",
        adjustedLabel: "B",
      });
    grid.appendChild(shiftCard);
  }

  targetEl.appendChild(grid);
}

// ─── Visualization: UMAP Scatter ───────────────────────────────────────────

function renderUmapScatter(containerId, points) {
  if (!points || points.length === 0) return null;
  const width = 560, height = 400, padding = 50;

  const xs = points.map(p => p.x), ys = points.map(p => p.y);
  const xMin = Math.min(...xs), xMax = Math.max(...xs);
  const yMin = Math.min(...ys), yMax = Math.max(...ys);
  const xRange = xMax - xMin || 1, yRange = yMax - yMin || 1;

  const canvas = document.createElement("canvas");
  canvas.width = width * 2; canvas.height = height * 2;
  canvas.style.width = width + "px"; canvas.style.height = height + "px";
  const ctx = canvas.getContext("2d");
  ctx.scale(2, 2);

  // Background
  ctx.fillStyle = "#fafbfc";
  ctx.fillRect(0, 0, width, height);

  // Grid
  ctx.strokeStyle = "#eaecf0";
  ctx.lineWidth = 0.5;
  for (let i = 0; i <= 4; i++) {
    const x = padding + (i / 4) * (width - padding * 2);
    const y = padding + (i / 4) * (height - padding * 2);
    ctx.beginPath(); ctx.moveTo(x, padding); ctx.lineTo(x, height - padding); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(padding, y); ctx.lineTo(width - padding, y); ctx.stroke();
  }

  // Collect unique types for legend
  const types = [...new Set(points.map(p => p.type))];

  // Points
  for (const p of points) {
    const px = padding + ((p.x - xMin) / xRange) * (width - padding * 2);
    const py = padding + ((p.y - yMin) / yRange) * (height - padding * 2);
    const color = typeColor(p.type);

    // Shadow
    ctx.beginPath();
    ctx.arc(px, py, 8, 0, Math.PI * 2);
    ctx.fillStyle = color + "33";
    ctx.fill();

    // Dot
    ctx.beginPath();
    ctx.arc(px, py, 5, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    // Label
    ctx.font = "10px 'Noto Sans JP', sans-serif";
    ctx.fillStyle = "#1d2939";
    ctx.textAlign = "center";
    ctx.fillText(p.label.substring(0, 16), px, py - 12);
  }

  const wrapper = document.createElement("div");
  wrapper.className = "umap-container";
  wrapper.appendChild(canvas);

  // Legend
  if (types.length > 1) {
    const legend = document.createElement("div");
    legend.className = "umap-legend";
    for (const t of types) {
      legend.innerHTML += `<div class="umap-legend-item">
        <span class="umap-legend-dot" style="background:${typeColor(t)}"></span>${esc(t)}
      </div>`;
    }
    wrapper.appendChild(legend);
  }

  const card = document.createElement("div");
  card.className = "viz-card";
  card.innerHTML = "<h4>UMAP 2D 射影</h4>";
  card.appendChild(wrapper);
  return card;
}

// ─── Visualization: Pair List ──────────────────────────────────────────────

function renderPairList(pairs, labelA = "text_a", labelB = "text_b", simKey = "similarity") {
  let html = '<div class="pair-list">';
  for (const p of pairs) {
    const cls = scoreBadgeClass(p[simKey]);
    html += `<div class="pair-card">
      <div class="pair-texts">${esc(p[labelA])}<span class="arrow">&harr;</span>${esc(p[labelB])}</div>
      <div class="score-badge ${cls}">${p[simKey].toFixed(4)}</div>
    </div>`;
  }
  html += "</div>";
  return html;
}

function renderHeatmapSummary(summary) {
  if (!summary || !summary.strongest_pair || !summary.weakest_pair) return "";
  const strongest = summary.strongest_pair;
  const weakest = summary.weakest_pair;

  return `<div class="pair-list">
    <div class="pair-card">
      <div class="pair-texts">平均類似度</div>
      <div class="score-badge ${scoreBadgeClass(summary.average_similarity)}">${summary.average_similarity.toFixed(4)}</div>
    </div>
    <div class="pair-card">
      <div class="pair-texts">最も近いペア: ${esc(strongest.text_a)}<span class="arrow">&harr;</span>${esc(strongest.text_b)}</div>
      <div class="score-badge ${scoreBadgeClass(strongest.similarity)}">${strongest.similarity.toFixed(4)}</div>
    </div>
    <div class="pair-card">
      <div class="pair-texts">最も遠いペア: ${esc(weakest.text_a)}<span class="arrow">&harr;</span>${esc(weakest.text_b)}</div>
      <div class="score-badge ${scoreBadgeClass(weakest.similarity)}">${weakest.similarity.toFixed(4)}</div>
    </div>
  </div>`;
}

function renderRetrievalDiagnostics(items) {
  if (!items || items.length === 0) {
    return renderEmptyState("検索理由分析はありません", "検索コーパスがないため、寄与分析を表示できません。");
  }

  let html = '<div class="pair-list">';
  for (const item of items) {
    const unitInfo = item.matched_units && item.matched_units.length > 0
      ? `一致語彙: ${item.matched_units.map(esc).join(", ")}`
      : "一致語彙: なし";
    const missingInfo = item.missing_units && item.missing_units.length > 0
      ? `未一致: ${item.missing_units.map(esc).join(", ")}`
      : "未一致: なし";
    const compInfo = (item.top_component_scores || [])
      .map((score) => `${esc(score.unit)} ${score.similarity.toFixed(3)}`)
      .join(" / ");

    html += `<div class="pair-card wrap">
      <div class="pair-texts grow">${esc(item.text ? item.text.substring(0, 120) : "")}</div>
      <div class="score-badge ${scoreBadgeClass(item.query_similarity)}">${item.query_similarity.toFixed(4)}</div>
      <div class="result-supporting">
        <div>全文一致: ${item.contains_full_query ? "あり" : "なし"} / bigram被覆: ${item.bigram_coverage !== null && item.bigram_coverage !== undefined ? (item.bigram_coverage * 100).toFixed(1) + "%" : "-"}</div>
        <div>${unitInfo}</div>
        <div>${missingInfo}</div>
        <div>寄与が強そうな単位: ${compInfo || "-"}</div>
      </div>
    </div>`;
  }
  html += "</div>";
  return html;
}

// ─── JSON Toggle ───────────────────────────────────────────────────────────

function renderJsonToggle(data) {
  const id = "json_" + Math.random().toString(36).slice(2, 8);
  return `<button class="json-toggle" onclick="document.getElementById('${id}').classList.toggle('show')">JSON表示</button>
    <pre class="json-raw" id="${id}">${esc(JSON.stringify(data, null, 2))}</pre>`;
}

// ─── Explanation ───────────────────────────────────────────────────────────

function renderExplanation(data) {
  if (!data || !data.explanation || !data.explanation.ja) return "";
  return `<div class="explanation">${esc(data.explanation.ja).replace(/\n/g, "<br>")}</div>`;
}

function appendHtml(el, html) {
  if (!html) return;
  el.insertAdjacentHTML("beforeend", html);
}

// ─── Health ────────────────────────────────────────────────────────────────

async function checkHealth() {
  try {
    const d = await api("/health");
    document.getElementById("modelBadge").textContent = d.model;
    document.getElementById("dimBadge").textContent = d.dimension + "d";
    document.getElementById("statusDot").className = "status-dot ok";
    document.getElementById("statusText").textContent = "接続済み";
    document.getElementById("docCount").textContent = d.documents;
    if (d.cache && d.cache.hit_rate !== undefined)
      document.getElementById("cacheHitRate").textContent = (d.cache.hit_rate * 100).toFixed(1) + "%";
  } catch {
    document.getElementById("statusDot").className = "status-dot err";
    document.getElementById("statusText").textContent = "接続エラー";
  }
}
setInterval(checkHealth, 30000);
checkHealth();

// ─── Q2: Tokenization ─────────────────────────────────────────────────────

async function runHeatmap(evt) {
  const btn = getButtonFromEvent(evt);
  const texts = document.getElementById("heatmapTexts").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (texts.length < 2) return alert("2つ以上のテキストを入力してください");
  setLoading(btn, true);
  try {
    const data = await api("/experiments/heatmap", { texts });
    const el = document.getElementById("heatmapViz");
    prepareResultStage(el);

    const grid = document.createElement("div");
    grid.className = "viz-grid";

    const summaryCard = document.createElement("div");
    summaryCard.className = "viz-card";
    summaryCard.innerHTML = "<h4>比較サマリー</h4>" + renderHeatmapSummary(data.summary);
    grid.appendChild(summaryCard);

    grid.appendChild(renderHeatmapCard(data.texts, data.matrix));

    const pairCard = document.createElement("div");
    pairCard.className = "viz-card";
    pairCard.innerHTML = "<h4>ペア別類似度</h4>" + renderPairList(data.pairs);
    grid.appendChild(pairCard);

    el.appendChild(grid);
    appendHtml(el, renderJsonToggle(data));
  } catch (e) { alert(e.message); }
  finally { setLoading(btn, false); }
}

async function runTokenization(evt) {
  const btn = getButtonFromEvent(evt);
  const query = document.getElementById("tokenQuery").value.trim();
  const cmp = document.getElementById("tokenCompare").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (!query) return alert("クエリを入力してください");
  setLoading(btn, true);
  try {
    await ensureSampleDocumentsReady();
    const data = await api("/experiments/tokenization", { query, compare_with: cmp });
    const el = document.getElementById("tokenViz");
    prepareResultStage(el);

    const grid = document.createElement("div");
    grid.className = "viz-grid";

    const breakdownCard = document.createElement("div");
    breakdownCard.className = "viz-card";
    breakdownCard.innerHTML = "<h4>分解候補ビュー</h4>" + renderTokenBreakdown(data.decomposition);
    grid.appendChild(breakdownCard);

    // Bar chart: similarity to full
    const barCard = document.createElement("div");
    barCard.className = "viz-card";
    barCard.innerHTML = "<h4>「" + esc(query) + "」との類似度</h4>"
      + renderBarChart(data.component_analysis, "label", "similarity_to_full", simColor);
    grid.appendChild(barCard);

    // UMAP
    if (data.umap) {
      const umapCard = renderUmapScatter("tokenViz", data.umap);
      if (umapCard) grid.appendChild(umapCard);
    }

    // Compare pairs
    if (data.full_vs_compare && data.full_vs_compare.length > 0) {
      const cmpCard = document.createElement("div");
      cmpCard.className = "viz-card viz-full";
      cmpCard.innerHTML = "<h4>クエリ vs 比較テキスト</h4>"
        + renderPairList(data.full_vs_compare, "query", "compare_text", "similarity");
      grid.appendChild(cmpCard);
    }

    const diagCard = document.createElement("div");
    diagCard.className = "viz-card viz-full";
    diagCard.innerHTML = "<h4>検索理由分析</h4>" + renderRetrievalDiagnostics(data.retrieval_diagnostics);
    grid.appendChild(diagCard);

    const scoreMatrixItems = data.retrieval_diagnostics || [];
    if (scoreMatrixItems.length > 0 && scoreMatrixItems[0].component_scores) {
      const cols = scoreMatrixItems[0].component_scores.map((score) => score.unit);
      const rows = scoreMatrixItems.map((item) => item.text || item.id || "-");
      const matrix = scoreMatrixItems.map((item) => item.component_scores.map((score) => score.similarity));
      const matrixCard = document.createElement("div");
      matrixCard.className = "viz-card viz-full";
      matrixCard.innerHTML = "<h4>文書 x 単位 スコア行列</h4>"
        + renderScoreMatrix(rows, cols, matrix, { rowLabelTitle: "文書", min: 0, max: 1 });
      grid.appendChild(matrixCard);
    }

    el.appendChild(grid);
    appendHtml(el, renderExplanation(data));
    appendHtml(el, renderJsonToggle(data));
  } catch (e) { alert(e.message); }
  finally { setLoading(btn, false); }
}

// ─── Q3: Exact Match ──────────────────────────────────────────────────────

async function runExactMatch(evt) {
  const btn = getButtonFromEvent(evt);
  const query = document.getElementById("exactQuery").value.trim();
  const phrases = document.getElementById("exactPhrases").value.split("\n").map(s => s.trim()).filter(Boolean);
  const excludePhrases = document.getElementById("excludePhrases").value.split("\n").map(s => s.trim()).filter(Boolean);
  const boost = parseFloat(document.getElementById("exactBoost").value) || 0.1;
  const exclude = document.getElementById("excludeNonExact").checked;
  if (!query) return alert("クエリを入力してください");
  setLoading(btn, true);
  try {
    await ensureSampleDocumentsReady();
    const data = await api("/experiments/exact-match", {
      query,
      exact_phrases: phrases,
      exclude_phrases: excludePhrases,
      exact_boost: boost,
      exclude_without_exact: exclude
    });
    const el = document.getElementById("exactViz");
    prepareResultStage(el);

    const grid = document.createElement("div");
    grid.className = "viz-grid";

    // Standard results
    const stdCard = document.createElement("div");
    stdCard.className = "viz-card";
    stdCard.innerHTML = "<h4>通常検索結果</h4>" + renderSearchResults(data.standard_search);
    grid.appendChild(stdCard);

    // Boosted results
    const bstCard = document.createElement("div");
    bstCard.className = "viz-card";
    bstCard.innerHTML = "<h4>完全一致ブースト結果</h4>" + renderSearchResults(data.exact_match_boosted, true);
    grid.appendChild(bstCard);

    const shiftCard = document.createElement("div");
    shiftCard.className = "viz-card viz-full";
    shiftCard.innerHTML = "<h4>順位変化</h4>"
      + renderRankShift(data.standard_search, data.exact_match_boosted, {
        standardLabel: "通常",
        adjustedLabel: "完全一致後",
      });
    grid.appendChild(shiftCard);

    el.appendChild(grid);
    appendHtml(el, renderExplanation(data));
    appendHtml(el, renderJsonToggle(data));
  } catch (e) { alert(e.message); }
  finally { setLoading(btn, false); }
}

function renderSearchResults(results, showExact = false) {
  if (!results || results.length === 0) {
    return renderEmptyState("結果がありません", "検索コーパスを確認してからもう一度実行してください。");
  }
  let html = '<div class="pair-list">';
  for (const r of results) {
    const sim = r.ranking_score ?? r.similarity ?? r.weighted_similarity ?? 0;
    const cls = scoreBadgeClass(sim);
    let badge = "";
    if (showExact && r.exact_match) badge = '<span class="exact-badge">EXACT</span>';
    let detail = "";
    if (showExact) {
      const exacts = r.matched_exact_phrases && r.matched_exact_phrases.length > 0
        ? `一致: ${r.matched_exact_phrases.map(esc).join(", ")}`
        : "一致: なし";
      const base = r.base_similarity !== undefined ? ` / cosine ${r.base_similarity.toFixed(4)}` : "";
      const rank = r.ranking_score !== undefined ? ` / rank ${r.ranking_score.toFixed(4)}` : "";
      detail = `<div class="result-detail">${exacts}${base}${rank}</div>`;
    }
    html += `<div class="pair-card">
      <div class="pair-texts grow">${r.metadata && r.metadata.title ? `<div class="result-title">${esc(r.metadata.title)}</div>` : ""}${esc(r.text ? r.text.substring(0, 80) : "")}${badge}${detail}</div>
      <div class="score-badge ${cls}">${sim.toFixed(4)}</div>
    </div>`;
  }
  html += "</div>";
  return html;
}

// ─── Q4: Weighting ────────────────────────────────────────────────────────

async function runWeightingCompare(evt) {
  const btn = getButtonFromEvent(evt);
  setLoading(btn, true);
  try {
    const scenarios = [
      collectWeightScenario("A", 0),
      collectWeightScenario("B", 1),
    ];
    const data = await api("/experiments/weighting/example", { scenarios });
    renderWeightingExampleCorpus(document.getElementById("weightExampleViz"), data);
    const el = document.getElementById("weightViz");
    renderWeightingCompareResults(el, data);
    appendHtml(el, renderExplanation(data));
    appendHtml(el, renderJsonToggle(data));
  } catch (e) { alert(e.message); }
  finally { setLoading(btn, false); }
}

async function loadWeightingExample(force = false) {
  const corpusEl = document.getElementById("weightExampleViz");
  const resultEl = document.getElementById("weightViz");
  if (!corpusEl || !resultEl || (corpusEl.dataset.loaded === "true" && !force)) return;

  corpusEl.innerHTML = '<p class="loading-note">読み込み中...</p>';
  try {
    const data = await api("/experiments/weighting/example");
    weightingCompareDefaults = cloneWeightingScenarios(data.scenarios || DEFAULT_WEIGHTING_COMPARE_SCENARIOS);
    renderWeightScenarioEditor("A", weightingCompareDefaults[0]);
    renderWeightScenarioEditor("B", weightingCompareDefaults[1]);
    renderWeightingExampleCorpus(corpusEl, data);
    corpusEl.dataset.loaded = "true";
    renderWeightingCompareResults(resultEl, data);
    appendHtml(resultEl, renderExplanation(data));
  } catch (e) {
    corpusEl.innerHTML = renderEmptyState("読み込みに失敗しました", e.message, "error");
  }
}

// ─── Q5: Visual ───────────────────────────────────────────────────────────

async function runVisual(evt) {
  const btn = getButtonFromEvent(evt);
  const query = document.getElementById("visualQuery").value.trim();
  const rewrites = document.getElementById("visualRewrites").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (!query) return alert("クエリを入力してください");
  if (visualSlides.length === 0) return alert("比較する画像を用意してください");
  setLoading(btn, true);
  try {
    const data = await api("/experiments/visual", {
      query,
      rewrite_candidates: rewrites,
      images: visualSlides.map((slide) => slide.data_url),
      image_labels: visualSlides.map((slide) => slide.label),
    });
    const el = document.getElementById("visualViz");
    prepareResultStage(el);

    const grid = document.createElement("div");
    grid.className = "viz-grid";

    if (data.mode === "image") {
      const barCard = document.createElement("div");
      barCard.className = "viz-card";
      barCard.innerHTML = '<h4>「' + esc(query) + '」と画像の類似度</h4>'
        + renderBarChart(data.image_similarity_analysis, "image_label", "similarity", simColor);
      grid.appendChild(barCard);

      const strengthCard = document.createElement("div");
      strengthCard.className = "viz-card";
      strengthCard.innerHTML = "<h4>当たりやすいプロンプト候補</h4>"
        + renderBarChart(data.prompt_image_analysis.prompt_strengths, "prompt", "max_similarity", simColor);
      grid.appendChild(strengthCard);

      const matrixCard = document.createElement("div");
      matrixCard.className = "viz-card viz-full";
      matrixCard.innerHTML = "<h4>プロンプト x 画像 行列</h4>"
        + renderScoreMatrix(
          data.prompt_image_analysis.prompts,
          data.prompt_image_analysis.images.map((image) => image.label),
          data.prompt_image_analysis.matrix,
          { rowLabelTitle: "プロンプト", min: 0, max: 1 }
        );
      grid.appendChild(matrixCard);

      const imageCard = document.createElement("div");
      imageCard.className = "viz-card viz-full";
      imageCard.innerHTML = "<h4>画像ランキング</h4>"
        + renderVisualImageResults(data.image_similarity_analysis, visualSlides);
      grid.appendChild(imageCard);

      if (data.prompt_tips && data.prompt_tips.length > 0) {
        const tipCard = document.createElement("div");
        tipCard.className = "viz-card viz-full";
        tipCard.innerHTML = "<h4>書き方のヒント</h4><div class='token-chip-list'>"
          + data.prompt_tips.map((tip) => `<span class="token-chip">${esc(tip)}</span>`).join("")
          + "</div>";
        grid.appendChild(tipCard);
      }
    }

    el.appendChild(grid);
    appendHtml(el, renderExplanation(data));
    appendHtml(el, renderJsonToggle(data));
  } catch (e) { alert(e.message); }
  finally { setLoading(btn, false); }
}

// ─── Q6: Delimiters ──────────────────────────────────────────────────────

async function runDelimiters(evt) {
  const btn = getButtonFromEvent(evt);
  const keywords = document.getElementById("delimKeywords").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (!keywords.length) return alert("キーワードを入力してください");
  setLoading(btn, true);
  try {
    await ensureSampleDocumentsReady();
    const data = await api("/experiments/delimiters", { keywords });
    const el = document.getElementById("delimViz");
    prepareResultStage(el);

    const grid = document.createElement("div");
    grid.className = "viz-grid";

    const summaryCard = document.createElement("div");
    summaryCard.className = "viz-card";
    summaryCard.innerHTML = "<h4>比較サマリー</h4>"
      + renderDelimiterSummary(data.delimiter_analysis, data.search_comparison);
    grid.appendChild(summaryCard);

    const catalogCard = document.createElement("div");
    catalogCard.className = "viz-card viz-full";
    catalogCard.innerHTML = "<h4>区切り文字一覧</h4>"
      + renderDelimiterCatalog(data.delimiter_catalog);
    grid.appendChild(catalogCard);

    // Heatmap
    if (data.similarity_matrix) {
      grid.appendChild(renderHeatmapCard(data.similarity_matrix.labels, data.similarity_matrix.matrix));
    }

    // Bar: distance from baseline
    const sortedDelimiterAnalysis = [...(data.delimiter_analysis || [])]
      .sort((a, b) => (b.similarity_to_baseline || 0) - (a.similarity_to_baseline || 0));
    const barCard = document.createElement("div");
    barCard.className = "viz-card";
    barCard.innerHTML = "<h4>基準（半角スペース）との類似度</h4>"
      + renderBarChart(sortedDelimiterAnalysis, "delimiter_display", "similarity_to_baseline", simColor);
    grid.appendChild(barCard);

    // UMAP
    if (data.umap) {
      const umapCard = renderUmapScatter("delimViz", data.umap);
      if (umapCard) grid.appendChild(umapCard);
    }

    // Search comparison
    if (data.search_comparison && data.search_comparison.length > 0) {
      const scCard = document.createElement("div");
      scCard.className = "viz-card viz-full";
      scCard.innerHTML = "<h4>区切り文字別検索結果比較</h4>"
        + renderSearchComparisonTable(data.search_comparison, "delimiter_display", "区切り");
      grid.appendChild(scCard);
    }

    el.appendChild(grid);
    appendHtml(el, renderExplanation(data));
    appendHtml(el, renderJsonToggle(data));
  } catch (e) { alert(e.message); }
  finally { setLoading(btn, false); }
}

// ─── Documents ────────────────────────────────────────────────────────────

async function addDocs() {
  const raw = document.getElementById("docTexts").value.trim();
  if (!raw) return alert("テキストを入力してください");
  const method = document.getElementById("chunkMethod").value || undefined;
  const preserveStructuredText = method === "paragraphs" || method === "slides";
  const texts = preserveStructuredText ? [raw] : raw.split(/\n\s*\n/).filter(Boolean);
  const source = document.getElementById("docSource").value || "manual";
  try {
    const data = await api("/documents", { texts, chunk_method: method, source });
    const el = document.getElementById("docViz");
    prepareResultStage(el);
    el.innerHTML = `<div class="viz-card"><h4>追加結果</h4><p>${data.added}件追加 / 合計${data.total_documents}件</p></div>`;
    checkHealth(); loadDocs();
  } catch (e) { alert(e.message); }
}

async function loadDocs() {
  try {
    const data = await api("/documents");
    const list = document.getElementById("docList");
    if (!data.documents || data.documents.length === 0) {
      list.innerHTML = renderEmptyState("ドキュメントはありません", "まだ文書が登録されていません。");
      return;
    }
    let html = `<div class="viz-card"><h4>登録済み (${data.total}件)</h4><div class="doc-scroll">`;
    for (const doc of data.documents) {
      html += `<div class="doc-entry">
        <strong>${esc(doc.id)}</strong> <span class="doc-entry-meta">[${esc(doc.source || "-")}]</span><br>
        ${esc(doc.text)}</div>`;
    }
    html += "</div></div>";
    list.innerHTML = html;
  } catch { document.getElementById("docList").innerHTML = ""; }
}

async function clearDocs() {
  if (!confirm("全てのドキュメントを削除しますか？")) return;
  try {
    await apiDelete("/documents");
    sampleDocumentsReady = false;
    document.getElementById("docList").innerHTML = "";
    document.getElementById("docViz").innerHTML = "";
    checkHealth();
  }
  catch (e) { alert(e.message); }
}

async function loadSampleDocs() {
  try {
    const data = await api("/documents", { texts: SAMPLE_DOCUMENTS, source: "sample" });
    sampleDocumentsReady = true;
    const el = document.getElementById("docViz");
    prepareResultStage(el);
    el.innerHTML = `<div class="viz-card"><h4>サンプルデータ投入完了</h4><p>${data.added}件追加</p></div>`;
    checkHealth(); loadDocs();
  } catch (e) { alert(e.message); }
}

loadDocs();
registerVisualImageInput();
loadVisualSampleSlides();
loadWeightingExample();
