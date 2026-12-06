/**
 * AgriScan Lab — vanilla JS console.
 * No build step: served as static files by the PHP/Apache container at /lab/.
 */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const LABELS = {
  bacterial_blight: 'Bệnh bạc lá',
  blast: 'Bệnh đạo ôn',
  brown_spot: 'Bệnh đốm nâu',
  tungro: 'Bệnh vàng lùn',
  healthy: 'Lá khỏe',
  uncertain: 'Không chắc chắn',
};

const state = {
  models: [],
  captures: [],
  captureImage: null,
  predictImage: null,
  compareImage: null,
};

/* ── API ─────────────────────────────────────────────────────────── */

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    ...options,
  });
  let data = null;
  try { data = await res.json(); } catch { /* non-json */ }
  if (!res.ok) {
    const msg = data?.message || data?.detail || data?.error || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

function setBanner(message, type = 'warn') {
  const el = $('#banner');
  if (!message) { el.classList.add('hidden'); return; }
  el.textContent = message;
  el.classList.toggle('error', type === 'error');
  el.classList.remove('hidden');
}

function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

function imgUrl(u) {
  if (!u) return '';
  try {
    const url = new URL(u, window.location.href);
    return url.pathname + url.search;
  } catch {
    return u;
  }
}

function fmtDate(v) {
  if (!v) return '—';
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return String(v);
  return d.toLocaleString('vi-VN', { hour12: false });
}

function labelText(v) {
  return LABELS[v] || v || '—';
}

function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ''));
    reader.onerror = () => reject(new Error('Không đọc được file ảnh.'));
    reader.readAsDataURL(file);
  });
}

/* ── Dropzones ───────────────────────────────────────────────────── */

function setupDropzone(dropSel, fileSel, previewSel, placeholderSel, key) {
  const drop = $(dropSel);
  const file = $(fileSel);
  const preview = $(previewSel);
  const placeholder = $(placeholderSel);

  const apply = async (f) => {
    if (!f || !f.type.startsWith('image/')) return;
    const dataUrl = await fileToDataUrl(f);
    state[key] = dataUrl;
    preview.src = dataUrl;
    preview.classList.remove('hidden');
    if (placeholder) placeholder.classList.add('hidden');
  };

  drop.addEventListener('click', () => file.click());
  file.addEventListener('change', () => apply(file.files?.[0]));
  drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('drag'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('drag'));
  drop.addEventListener('drop', (e) => {
    e.preventDefault();
    drop.classList.remove('drag');
    apply(e.dataTransfer?.files?.[0]);
  });
}

/* ── Loaders ─────────────────────────────────────────────────────── */

async function loadHealth() {
  const pill = $('#health-pill');
  try {
    const h = await api('/lab/health');
    const ok = h.status === 'ok';
    pill.classList.toggle('ok', ok);
    pill.classList.toggle('bad', !ok);
    pill.innerHTML = `<span class="dot"></span><span>${ok ? 'Model service OK' : 'Model service lỗi'}</span>`;
    $('#stat-captures').textContent = h.captures ?? 0;
    $('#stat-orchards').textContent = h.orchards ?? 0;
    $('#stat-models').textContent = (h.models || []).length;
    $('#stat-model-status').textContent = ok ? 'OK' : 'Degraded';
    if (!ok) {
      setBanner(h.model_service?.error || 'Model service chưa sẵn sàng. Kiểm tra container lab-model.', 'error');
    } else {
      setBanner('');
    }
  } catch (e) {
    pill.classList.add('bad');
    pill.innerHTML = '<span class="dot"></span><span>API lỗi</span>';
    setBanner(`Không gọi được /lab/health: ${e.message}`, 'error');
  }
}

async function loadModels() {
  const box = $('#model-cards');
  try {
    const data = await api('/lab/models');
    state.models = data.models || [];
    renderModels();
    populateModelSelect();
  } catch (e) {
    state.models = [];
    box.innerHTML = `<p class="muted">Không tải được model: ${esc(e.message)}</p>`;
  }
}

function populateModelSelect() {
  const sel = $('#predict-model');
  if (!sel) return;
  if (!state.models.length) {
    sel.innerHTML = '<option value="">— chưa có model —</option>';
    return;
  }
  sel.innerHTML = state.models.map((m) => (
    `<option value="${esc(m.name)}">${esc(m.name)} · v${esc(m.version || '?')}</option>`
  )).join('');
  const preferred = state.models.find((m) => m.name === 'hsv_svm_rice') || state.models[0];
  if (preferred) sel.value = preferred.name;
}

function renderModels() {
  const box = $('#model-cards');
  if (!state.models.length) {
    box.innerHTML = '<p class="muted">Chưa có model trong MODEL_DIR. Chạy train_classical.py rồi rebuild lab-model.</p>';
    return;
  }
  box.innerHTML = state.models.map((m) => {
    const g = m.metrics?.grouped_80_20?.accuracy;
    const r = m.metrics?.random_80_20?.accuracy;
    return `
      <article class="card model-card">
        <div class="card-head">
          <h3>${esc(m.name)}</h3>
          <span class="pill">v${esc(m.version || '?')}</span>
        </div>
        <p class="model-meta">${esc(m.kind || '')} · crop ${esc(m.crop || '')} · ${esc((m.classes || []).length)} lớp</p>
        <div class="metric-row"><span>Grouped accuracy</span><b>${g == null ? '—' : (g * 100).toFixed(2) + '%'}</b></div>
        <div class="metric-row"><span>Random accuracy</span><b>${r == null ? '—' : (r * 100).toFixed(2) + '%'}</b></div>
        <div class="metric-row"><span>Train lúc</span><span>${esc(fmtDate(m.trained_at))}</span></div>
        <p class="model-meta">${(m.classes || []).map((c) => esc(labelText(c))).join(' · ')}</p>
      </article>
    `;
  }).join('');
}

async function loadStats() {
  try {
    const s = await api('/lab/stats');
    renderLabelBars(s.by_label || []);
    fillOrchardFilter(s.by_orchard || []);
    const total = (s.by_label || []).reduce((a, b) => a + Number(b.n || 0), 0);
    const agr = s.agreement || {};
    $('#stats-agreement').textContent = agr.accuracy == null
      ? `${total} ảnh`
      : `Đồng thuận ${agr.correct}/${agr.n} (${(agr.accuracy * 100).toFixed(1)}%)`;
  } catch (e) {
    $('#label-bars').innerHTML = `<p class="muted">Lỗi stats: ${esc(e.message)}</p>`;
  }
}

function renderLabelBars(rows) {
  const box = $('#label-bars');
  if (!rows.length) { box.innerHTML = '<p class="muted">Chưa có dữ liệu.</p>'; return; }
  const max = Math.max(...rows.map((r) => Number(r.n || 0)), 1);
  box.innerHTML = rows.map((r) => `
    <div class="bar-row">
      <span>${esc(labelText(r.label))}</span>
      <div class="bar-track"><div class="bar-fill" style="width:${(Number(r.n) / max) * 100}%"></div></div>
      <b>${esc(r.n)}</b>
    </div>
  `).join('');
}

function fillOrchardFilter(rows) {
  const sel = $('#filter-orchard');
  const current = sel.value;
  sel.innerHTML = '<option value="">Tất cả</option>' + rows.map((r) => (
    `<option value="${esc(r.orchard_id)}">${esc(r.orchard_id)} (${esc(r.n)})</option>`
  )).join('');
  if (current) sel.value = current;
}

async function loadCaptures() {
  const tbody = $('#dataset-body');
  const params = new URLSearchParams({ limit: '200' });
  const orchard = $('#filter-orchard')?.value;
  const label = $('#filter-label')?.value;
  if (orchard) params.set('orchard_id', orchard);
  if (label) params.set('label', label);
  try {
    const data = await api(`/lab/captures?${params.toString()}`);
    state.captures = data.captures || [];
    renderCapturesTable();
    renderRecent();
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="10" class="muted">Lỗi tải dữ liệu: ${esc(e.message)}</td></tr>`;
  }
}

function renderCapturesTable() {
  const tbody = $('#dataset-body');
  if (!state.captures.length) {
    tbody.innerHTML = '<tr><td colspan="10" class="muted">Chưa có dữ liệu.</td></tr>';
    return;
  }
  tbody.innerHTML = state.captures.map((c) => {
    const pred = c.prediction || {};
    const ok = pred.label && c.label && pred.label === c.label;
    return `
      <tr>
        <td><img src="${esc(imgUrl(c.image))}" alt="" loading="lazy" /></td>
        <td><code>${esc(c.id)}</code></td>
        <td>${esc(c.orchard_id)}</td>
        <td>${esc(c.plant_id || '—')} / ${esc(c.leaf_id || '—')}</td>
        <td><span class="badge">${esc(labelText(c.label))}</span></td>
        <td>${pred.label ? `<span class="badge ${ok ? 'ok' : 'bad'}">${esc(labelText(pred.label))}</span>` : '—'}</td>
        <td>${pred.confidence == null ? '—' : Number(pred.confidence).toFixed(1) + '%'}</td>
        <td>${esc(pred.model_name || '—')}</td>
        <td>${esc(fmtDate(c.captured_at || c.created_at))}</td>
        <td><button class="btn danger" data-del="${esc(c.id)}">Xoá</button></td>
      </tr>
    `;
  }).join('');

  $$('[data-del]', tbody).forEach((btn) => {
    btn.addEventListener('click', async () => {
      if (!confirm('Xoá mẫu này?')) return;
      try {
        await api(`/lab/captures/${encodeURIComponent(btn.dataset.del)}`, { method: 'DELETE' });
        await loadAll();
      } catch (e) {
        alert(`Không xoá được: ${e.message}`);
      }
    });
  });
}

function renderRecent() {
  const box = $('#recent-captures');
  if (!state.captures.length) { box.innerHTML = '<p class="muted">Chưa có ảnh.</p>'; return; }
  box.innerHTML = state.captures.slice(0, 6).map((c) => `
    <div class="recent-item">
      <img src="${esc(imgUrl(c.image))}" alt="" loading="lazy" />
      <p>${esc(c.orchard_id)} · ${esc(labelText(c.label))}</p>
    </div>
  `).join('');
}

async function loadAll() {
  await Promise.allSettled([loadHealth(), loadModels(), loadStats(), loadCaptures()]);
}

/* ── Capture form ───────────────────────────────────────────────── */

async function submitCapture(e) {
  e.preventDefault();
  const status = $('#capture-status');
  if (!state.captureImage) {
    status.textContent = 'Chọn ảnh trước.';
    status.className = 'status err';
    return;
  }
  const form = e.currentTarget;
  const fd = new FormData(form);
  const payload = {
    image: state.captureImage,
    crop: 'rice',
    orchard_id: fd.get('orchard_id'),
    plant_id: fd.get('plant_id'),
    leaf_id: fd.get('leaf_id'),
    label: fd.get('label'),
    severity: fd.get('severity'),
    notes: fd.get('notes'),
    gps_lat: fd.get('gps_lat'),
    gps_lon: fd.get('gps_lon'),
    device: navigator.userAgent.slice(0, 120),
    annotator: fd.get('annotator'),
    label_source: 'expert',
    captured_at: new Date().toISOString(),
  };
  status.textContent = 'Đang lưu…';
  status.className = 'status';
  try {
    const data = await api('/lab/captures', { method: 'POST', body: JSON.stringify(payload) });
    status.textContent = `Đã lưu ${data.capture?.id || ''}`;
    status.className = 'status ok';
    form.reset();
    state.captureImage = null;
    $('#capture-preview').classList.add('hidden');
    $('#capture-placeholder').classList.remove('hidden');
    await loadAll();
  } catch (err) {
    status.textContent = `Lỗi: ${err.message}`;
    status.className = 'status err';
  }
}

/* ── Predict form ────────────────────────────────────────────────── */

async function submitPredict(e) {
  e.preventDefault();
  const status = $('#predict-status');
  if (!state.predictImage) {
    status.textContent = 'Chọn ảnh trước.';
    status.className = 'status err';
    return;
  }
  const fd = new FormData(e.currentTarget);
  const label = String(fd.get('label') || 'uncertain');
  const orchard = String(fd.get('orchard_id') || 'unknown');
  const model = String(fd.get('model') || '');
  status.textContent = 'Đang lưu mẫu…';
  status.className = 'status';

  let captureId = null;
  try {
    const cap = await api('/lab/captures', {
      method: 'POST',
      body: JSON.stringify({
        image: state.predictImage,
        crop: 'rice',
        orchard_id: orchard,
        plant_id: fd.get('plant_id'),
        leaf_id: fd.get('leaf_id'),
        label,
        severity: label === 'healthy' ? 'healthy' : (label === 'uncertain' ? 'unknown' : 'warning'),
        notes: fd.get('notes'),
        device: navigator.userAgent.slice(0, 120),
        annotator: 'lab-web',
        label_source: label === 'uncertain' ? 'unknown' : 'expert',
        captured_at: new Date().toISOString(),
      }),
    });
    captureId = cap.capture?.id || null;
  } catch (err) {
    status.textContent = `Lỗi lưu mẫu: ${err.message}`;
    status.className = 'status err';
    return;
  }

  status.textContent = 'Đang dự đoán…';
  try {
    const data = await api('/lab/predict', {
      method: 'POST',
      body: JSON.stringify({
        image: state.predictImage,
        crop: 'rice',
        model,
        capture_id: captureId,
      }),
    });
    renderPrediction(data.prediction, label);
    status.textContent = captureId ? `Đã lưu ${captureId}` : 'Đã dự đoán';
    status.className = 'status ok';
    await loadAll();
  } catch (err) {
    status.textContent = `Lỗi dự đoán: ${err.message}`;
    status.className = 'status err';
  }
}

function renderPrediction(pred, expertLabel) {
  const box = $('#predict-result');
  box.classList.remove('hidden');
  $('#predict-label').textContent = labelText(pred.disease);
  $('#predict-meta').textContent = `${pred.model_name || 'model'} · v${pred.model_version || '?'} · ${pred.latency_ms ?? '?'} ms`;
  $('#predict-confidence').textContent = `${Number(pred.confidence || 0).toFixed(1)}%`;
  $('#predict-recommendation').textContent = pred.recommendation || '';

  const topk = pred.topk || [];
  const max = Math.max(...topk.map((t) => Number(t.score || 0)), 1);
  $('#predict-topk').innerHTML = topk.map((t) => `
    <div class="topk-row">
      <span>${esc(t.display_label || labelText(t.label))}</span>
      <div class="topk-track"><div class="topk-fill" style="width:${(Number(t.score) / max) * 100}%"></div></div>
      <b>${Number(t.score).toFixed(1)}%</b>
    </div>
  `).join('');

  const verdict = $('#predict-verdict');
  if (!expertLabel || expertLabel === 'uncertain') {
    verdict.textContent = 'Chưa có nhãn chuyên gia để đối chiếu.';
    verdict.className = 'verdict';
  } else if (pred.disease === expertLabel) {
    verdict.textContent = `Đúng: model khớp nhãn "${labelText(expertLabel)}".`;
    verdict.className = 'verdict ok';
  } else {
    verdict.textContent = `Sai: model đoán "${labelText(pred.disease)}", nhãn là "${labelText(expertLabel)}".`;
    verdict.className = 'verdict bad';
  }
}

/* ── Compare ─────────────────────────────────────────────────────── */

async function runCompare() {
  const status = $('#compare-status');
  const box = $('#compare-results');
  if (!state.compareImage) {
    status.textContent = 'Chọn ảnh trước.';
    status.className = 'status err';
    return;
  }
  if (!state.models.length) {
    status.textContent = 'Chưa có model.';
    status.className = 'status err';
    return;
  }
  status.textContent = 'Đang chạy…';
  status.className = 'status';
  const rows = [];
  for (const m of state.models) {
    try {
      const data = await api('/lab/predict', {
        method: 'POST',
        body: JSON.stringify({ image: state.compareImage, crop: 'rice', model: m.name }),
      });
      rows.push({ model: m.name, version: m.version, ...data.prediction });
    } catch (e) {
      rows.push({ model: m.name, version: m.version, error: e.message });
    }
  }
  const best = rows.reduce((a, b) => (Number(b.confidence || 0) > Number(a.confidence || 0) ? b : a), rows[0]);
  box.innerHTML = `
    <div class="table-wrap">
      <table class="compare-table">
        <thead><tr><th>Model</th><th>Top-1</th><th>Confidence</th><th>Latency</th></tr></thead>
        <tbody>
          ${rows.map((r) => r.error ? `
            <tr><td>${esc(r.model)}</td><td colspan="3" class="muted">${esc(r.error)}</td></tr>
          ` : `
            <tr class="${r === best ? 'win' : ''}">
              <td><b>${esc(r.model)}</b><br><span class="muted">v${esc(r.version || '?')}</span></td>
              <td>${esc(labelText(r.disease))}</td>
              <td>${Number(r.confidence || 0).toFixed(1)}%</td>
              <td>${r.latency_ms ?? '—'} ms</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    </div>
  `;
  status.textContent = 'Xong.';
  status.className = 'status ok';
}

/* ── Tabs / init ─────────────────────────────────────────────────── */

function activateTab(name) {
  $$('.tab').forEach((t) => t.classList.toggle('active', t.dataset.tab === name));
  $$('.panel').forEach((p) => p.classList.toggle('active', p.id === `tab-${name}`));
  if (location.hash !== `#${name}`) {
    history.replaceState(null, '', `#${name}`);
  }
  if (name === 'dataset' || name === 'overview') loadCaptures();
  if (name === 'models') loadModels();
  if (name === 'overview') loadHealth();
}

function init() {
  $$('.tab').forEach((t) => t.addEventListener('click', () => activateTab(t.dataset.tab)));

  setupDropzone('#capture-drop', '#capture-file', '#capture-preview', '#capture-placeholder', 'captureImage');
  setupDropzone('#predict-drop', '#predict-file', '#predict-preview', '#predict-placeholder', 'predictImage');
  setupDropzone('#compare-drop', '#compare-file', '#compare-preview', '#compare-placeholder', 'compareImage');

  $('#capture-form').addEventListener('submit', submitCapture);
  $('#predict-form').addEventListener('submit', submitPredict);
  $('#compare-run').addEventListener('click', runCompare);

  $('#refresh-overview').addEventListener('click', loadAll);
  $('#refresh-recent').addEventListener('click', loadCaptures);
  $('#refresh-dataset').addEventListener('click', loadCaptures);
  $('#refresh-models').addEventListener('click', loadModels);
  $('#apply-filters').addEventListener('click', loadCaptures);
  $('#filter-orchard').addEventListener('change', loadCaptures);
  $('#filter-label').addEventListener('change', loadCaptures);

  const initial = (location.hash || '').replace('#', '');
  if (['overview', 'capture', 'predict', 'compare', 'dataset', 'models'].includes(initial)) {
    activateTab(initial);
  }
  loadAll();
}

document.addEventListener('DOMContentLoaded', init);
