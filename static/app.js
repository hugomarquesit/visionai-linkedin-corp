/* app.js — VisionAI Corporate LinkedIn Manager */

const API = '';
let dashboardChart = null;
let analyticsChart = null;
let engagementChart = null;

// ═══════════════════════════════════════════════════════ UTILS

function $(id) { return document.getElementById(id); }

let toastContainer = null;

function _ensureToastContainer() {
  if (toastContainer) return toastContainer;
  toastContainer = document.createElement('div');
  toastContainer.id = 'toast-container';
  toastContainer.className = 'toast-container';
  document.body.appendChild(toastContainer);
  return toastContainer;
}

function showToast(msg, type = 'info', duration = 4000) {
  const container = _ensureToastContainer();
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.innerHTML = `
    <div style="display:flex; align-items:flex-start; gap:10px;">
      <span style="font-size:13px; line-height:1.5;">${msg}</span>
    </div>
    <progress value="100" max="100"></progress>
  `;
  container.appendChild(t);

  // Anima a barra de progresso
  const progress = t.querySelector('progress');
  let start = Date.now();
  const anim = setInterval(() => {
    const elapsed = Date.now() - start;
    const pct = Math.max(0, 100 - (elapsed / duration) * 100);
    progress.value = pct;
    if (pct <= 0) clearInterval(anim);
  }, 50);

  setTimeout(() => {
    t.style.animation = 'fadeOut 300ms ease forwards';
    setTimeout(() => t.remove(), 300);
  }, duration);
  return t;
}

function showConfirm(title, text, onConfirm, onCancel, confirmText = 'Confirmar', cancelText = 'Cancelar') {
  // Remove modal existente se houver
  const existing = document.querySelector('.modal-overlay');
  if (existing) existing.remove();

  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  overlay.innerHTML = `
    <div class="modal-card">
      <div class="modal-title">${title}</div>
      <div class="modal-text">${text}</div>
      <div class="modal-actions">
        <button class="btn-secondary" id="modal-cancel">${cancelText}</button>
        <button class="btn-ai" id="modal-confirm">${confirmText}</button>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);

  // Força reflow para animação
  requestAnimationFrame(() => overlay.classList.add('visible'));

  const btnConfirm = overlay.querySelector('#modal-confirm');
  const btnCancel = overlay.querySelector('#modal-cancel');
  const cleanup = () => {
    overlay.classList.remove('visible');
    setTimeout(() => overlay.remove(), 200);
    btnConfirm.removeEventListener('click', handleConfirm);
    btnCancel.removeEventListener('click', handleCancel);
    overlay.removeEventListener('click', handleBackdrop);
  };

  const handleConfirm = (e) => {
    e.stopPropagation();
    cleanup();
    if (onConfirm) onConfirm();
  };
  const handleCancel = (e) => {
    e.stopPropagation();
    cleanup();
    if (onCancel) onCancel();
  };
  const handleBackdrop = (e) => {
    if (e.target === overlay) {
      cleanup();
      if (onCancel) onCancel();
    }
  };

  btnConfirm.addEventListener('click', handleConfirm);
  btnCancel.addEventListener('click', handleCancel);
  overlay.addEventListener('click', handleBackdrop);
}

function setButtonLoading(btn, loading, loadingText = null) {
  if (!btn) return;
  if (loading) {
    btn.classList.add('btn-loading');
    btn.disabled = true;
    const originalText = btn.innerHTML;
    btn.dataset.originalHtml = originalText;
    if (loadingText) {
      btn.innerHTML = `<span class="btn-spinner"></span> ${loadingText}`;
    } else {
      btn.innerHTML = `<span class="btn-spinner"></span> ${originalText}`;
    }
  } else {
    btn.classList.remove('btn-loading');
    btn.disabled = false;
    if (btn.dataset.originalHtml) {
      btn.innerHTML = btn.dataset.originalHtml;
      delete btn.dataset.originalHtml;
    }
  }
}

function setLoading(btnTextId, spinnerId, loading, text = null) {
  const btnText = $(btnTextId);
  const spinner = $(spinnerId);
  if (!btnText || !spinner) return;
  if (loading) {
    btnText.textContent = text || btnText.textContent;
    spinner.classList.remove('hidden');
    btnText.closest('button').disabled = true;
  } else {
    spinner.classList.add('hidden');
    if (text) btnText.textContent = text;
    btnText.closest('button').disabled = false;
  }
}

function formatNum(n) {
  if (n === null || n === undefined || n === '—') return '—';
  const num = Number(n);
  if (isNaN(num)) return '—';
  if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
  if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
  return num.toString();
}

function formatDate(ms) {
  if (!ms) return '—';
  const d = new Date(ms);
  return d.toLocaleDateString('pt-BR', { month: 'short', year: '2-digit' });
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function renderMarkdownLite(str) {
  if (!str) return '';
  return escapeHtml(str)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>');
}

async function apiFetch(path, opts = {}) {
  const res = await fetch(API + path, {
    credentials: 'include',
    ...opts,
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

// ═══════════════════════════════════════════════════════ RADAR DE TENDÊNCIAS DA WEB & RECURSOS AVANÇADOS
let cachedWebTrends = [];
let webTrendsReqSeq = 0;
let cachedExtractedPosts = [];
let currentSourceUrl = '';

async function loadWebTrends(query = '', forceRefresh = false) {
  const mySeq = ++webTrendsReqSeq;
  const container = $('web-trends-panel-container') || $('web-trends-container');
  const btn = $('btn-fetch-web-trends-panel') || $('btn-fetch-web-trends');
  const searchBtn = $('btn-search-web-news');
  if (!container) return;

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '⏳ Escaneando a Web...';
  }
  if (searchBtn) {
    searchBtn.disabled = true;
    searchBtn.innerHTML = '⏳ Buscando...';
  }
  const qLabel = query ? ` para "${escapeHtml(query)}"` : '';
  container.innerHTML = `<div class="empty-state"><p class="chip-loading">✦ Varrendo Bing News, Google News e Hacker News${qLabel} e sintetizando insights B2B...</p></div>`;

  try {
    let url = '/api/ai/web-trends?';
    if (query) url += `query=${encodeURIComponent(query)}&`;
    if (forceRefresh) url += `refresh=true&`;

    const { ok, data } = await apiFetch(url);
    if (mySeq !== webTrendsReqSeq) return; // Ignora resposta antiga se o usuário fez busca mais nova

    if (btn) { btn.disabled = false; btn.innerHTML = '🌐 Varredura Nova na Web'; }
    if (searchBtn) { searchBtn.disabled = false; searchBtn.innerHTML = '🌐 Buscar na Web (Notícias & Fontes)'; }

    if (ok && data.trends && Array.isArray(data.trends) && data.trends.length > 0) {
      cachedWebTrends = data.trends;
      renderTrendsList(data.trends);
      showToast(`${data.trends.length} resultados reais encontrados${query ? ' para "' + query + '"' : ''}!`, 'success');
    } else {
      container.innerHTML = `<div class="empty-state"><p>Nenhuma tendência encontrada${qLabel}. Tente outro termo ou clique em "🌐 Buscar na Web".</p></div>`;
    }
  } catch (e) {
    if (mySeq !== webTrendsReqSeq) return;
    if (btn) { btn.disabled = false; btn.innerHTML = '🌐 Varredura Nova na Web'; }
    if (searchBtn) { searchBtn.disabled = false; searchBtn.innerHTML = '🌐 Buscar na Web (Notícias & Fontes)'; }
    container.innerHTML = '<div class="empty-state"><p>Erro de conexão ao buscar notícias.</p></div>';
  }
}

function searchWebTrendsAction() {
  const input = $('trend-search-input');
  const query = input ? input.value.trim() : '';
  if (!query) {
    loadWebTrends('', true);
    return;
  }
  showToast(`Varrendo notícias e fontes na internet para: "${query}"...`, 'info');
  loadWebTrends(query, true);
}
window.searchWebTrendsAction = searchWebTrendsAction;

function renderTrendsList(trends) {
  const container = $('web-trends-panel-container') || $('web-trends-container');
  if (!container) return;

  if (!trends || trends.length === 0) {
    container.innerHTML = '<div class="empty-state"><p>Nenhuma notícia ou paper encontrado para este tema. Tente termos mais amplos e clique em "🌐 Buscar na Web".</p></div>';
    return;
  }

  container.innerHTML = trends.map((t, idx) => {
    const isPaper = (t.category || '').toUpperCase().includes('PAPER') || (t.source_url || '').includes('arxiv.org') || (t.source_url || '').includes('huggingface.co');
    const isHN = t.source_type === 'debate_tecnico';
    const typeIcon = isPaper ? '📚 Paper' : (isHN ? '🔥 Debate Técnico' : '📰 Imprensa');
    const typeBg = isPaper ? 'rgba(245,158,11,0.16)' : (isHN ? 'rgba(249,115,22,0.18)' : 'rgba(56,189,248,0.14)');
    const typeColor = isPaper ? '#fbbf24' : (isHN ? '#fb923c' : '#38bdf8');
    const sourceBadge = t.source_name || (isPaper ? 'HuggingFace / ArXiv' : 'Fonte Web');
    const pubDate = t.published_at ? ` · ${escapeHtml(t.published_at)}` : '';
    return `
    <div class="card" id="trend-card-${idx}" style="border-left:4px solid #9EFF00; background: rgba(15, 23, 42, 0.85); display:flex; flex-direction:column; justify-content:space-between;">
      <div>
        <div class="draft-header mb-2" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:8px;">
          <span class="chip-badge" style="background:rgba(158,255,0,0.15); color:#9EFF00; padding:4px 10px; border-radius:12px; font-weight:700; font-size:11px;">📡 ${escapeHtml(t.category || 'MERCADO B2B')}</span>
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button class="btn btn-outline btn-sm" id="btn-brief-trend-${idx}" onclick="summarizeTrendAction(${idx})" style="padding:5px 10px; font-size:11.5px; font-weight:700; border-color:#38bdf8; color:#38bdf8; background:transparent;">🧠 Ler &amp; Resumir</button>
            <button class="btn btn-primary btn-sm" onclick="generatePostFromTrend(${idx}, 'organization')" style="padding:5px 10px; font-size:11.5px; font-weight:700;">🏢 Post VisionAI</button>
            <button class="btn btn-secondary btn-sm" onclick="generatePostFromTrend(${idx}, 'member')" style="padding:5px 10px; font-size:11.5px; font-weight:700; border-color:#a78bfa; color:#c4b5fd;">👤 Post Hugo</button>
          </div>
        </div>
        <h4 style="color:#ffffff; font-size:15px; margin-bottom:8px; line-height:1.4;">${escapeHtml(t.title)}</h4>
        <p style="font-size:13px; color:#94a3b8; margin-bottom:10px; line-height:1.5;">${escapeHtml(t.summary)}</p>
        <div id="trend-briefing-${idx}" class="hidden" style="background:rgba(2,6,23,0.75); border:1px solid rgba(56,189,248,0.35); border-radius:8px; padding:12px; margin-bottom:10px; font-size:12.5px; color:#e2e8f0; line-height:1.5;"></div>
        
        ${t.pdf_preview_ptbr ? `
          <details style="background:#020617; border:1px solid #334155; border-radius:8px; padding:10px 14px; margin-bottom:10px; font-size:13px; color:#cbd5e1;">
            <summary style="font-weight:700; color:#9EFF00; cursor:pointer; outline:none;">📄 Ver Prévia Completa do PDF / Conteúdo Extraído (PT-BR)</summary>
            <div style="margin-top:10px; line-height:1.6; white-space:pre-wrap; border-top:1px solid #1e293b; padding-top:10px;">${escapeHtml(t.pdf_preview_ptbr)}</div>
          </details>
        ` : ''}

        ${t.source_url ? `<div style="margin-bottom:8px; display:flex; align-items:center; gap:8px; flex-wrap:wrap;"><span style="font-size:11px; background:${typeBg}; color:${typeColor}; padding:2px 8px; border-radius:8px; font-weight:700;">${typeIcon} · ${escapeHtml(sourceBadge)}${pubDate}</span><a href="${escapeHtml(t.source_url)}" target="_blank" rel="noopener" style="color:#00E5FF; text-decoration:underline; font-size:12px; font-weight:600;">🔗 Abrir fonte original ↗</a></div>` : ''}
      </div>
      <div style="font-size:12px; color:#9EFF00; font-weight:600; background:rgba(2,6,23,0.6); padding:8px; border-radius:6px; border:1px solid rgba(158,255,0,0.2);">💡 Impacto B2B: ${escapeHtml(t.impact_b2b || '')}</div>
    </div>`;
  }).join('');
}

async function searchPapersMatchAction() {
  const input = $('trend-search-input');
  const query = input ? input.value.trim() : '';
  if (!query) {
    showToast('Digite um tema para relacionar papers acadêmicos', 'warning');
    return;
  }
  showToast(`Buscando papers e realizando match técnico para: "${query}"...`, 'info');
  loadHuggingFacePapersAction(query);
}

async function loadHuggingFacePapersAction(query = '') {
  const container = $('web-trends-panel-container') || $('web-trends-container');
  if (!container) return;

  container.innerHTML = '<div class="empty-state"><p class="chip-loading">✦ Buscando Papers no HuggingFace / ArXiv e gerando prévia do PDF em PT-BR...</p></div>';

  try {
    const url = `/api/ai/trending-papers${query ? '?query=' + encodeURIComponent(query) : ''}`;
    const { ok, data } = await apiFetch(url);
    if (ok && data.papers && Array.isArray(data.papers) && data.papers.length > 0) {
      cachedWebTrends = data.papers.map(p => ({
        id: p.paper_id,
        title: p.title,
        category: 'MATCH DE PAPER IA (HUGGINGFACE/ARXIV)',
        summary: p.summary,
        pdf_preview_ptbr: p.pdf_preview_ptbr || p.summary,
        impact_b2b: `Autores: ${p.authors} | Publicado: ${p.published_at || '2026'}`,
        suggested_topic: `Estudo de Caso & Análise do Paper: ${p.title}`,
        source_url: p.paper_url
      }));
      renderTrendsList(cachedWebTrends);
      showToast(`${data.papers.length} Papers com prévia de PDF em PT-BR carregados!`, 'success');
    } else {
      if (query) {
        showToast(`Sem papers no ArXiv para "${query}" — buscando notícias e fontes na Web...`, 'info');
        loadWebTrends(query, true);
      } else {
        container.innerHTML = '<div class="empty-state"><p>Nenhum paper encontrado para este tema. Tente outra palavra-chave.</p></div>';
      }
    }
  } catch (e) {
    container.innerHTML = '<div class="empty-state"><p>Erro de conexão ao buscar Papers do HuggingFace.</p></div>';
  }
}

function filterWebTrends(query) {
  if (!cachedWebTrends || !Array.isArray(cachedWebTrends)) return;
  const q = query.toLowerCase().trim();
  if (!q) { renderTrendsList(cachedWebTrends); return; }

  const filtered = cachedWebTrends.filter(t =>
    t.title.toLowerCase().includes(q) ||
    t.summary.toLowerCase().includes(q) ||
    (t.category && t.category.toLowerCase().includes(q))
  );
  renderTrendsList(filtered);
}

function filterWebTrendsCategory(cat) {
  if (!cachedWebTrends || !Array.isArray(cachedWebTrends)) return;
  if (!cat) { renderTrendsList(cachedWebTrends); return; }

  const filtered = cachedWebTrends.filter(t =>
    t.category && t.category.toUpperCase().includes(cat.toUpperCase())
  );
  renderTrendsList(filtered);
}

window.filterWebTrends = filterWebTrends;
window.filterWebTrendsCategory = filterWebTrendsCategory;
window.loadHuggingFacePapersAction = loadHuggingFacePapersAction;
window.searchPapersMatchAction = searchPapersMatchAction;

async function summarizeTrendAction(idx) {
  const item = cachedWebTrends[idx];
  const box = $(`trend-briefing-${idx}`);
  const btn = $(`btn-brief-trend-${idx}`);
  if (!item || !box) return;

  box.classList.remove('hidden');
  box.innerHTML = '<span class="chip-loading">🧠 Agente lendo o conteúdo da matéria e montando briefing executivo...</span>';
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Lendo...'; }

  try {
    const { ok, data } = await apiFetch('/api/ai/trends/summarize', {
      method: 'POST',
      body: JSON.stringify({
        title: item.title || '',
        source_url: item.source_url || '',
        source_name: item.source_name || '',
        snippet: item.summary || '',
      }),
    });
    if (btn) { btn.disabled = false; btn.textContent = '🧠 Ler & Resumir'; }
    if (!ok || !data?.ok) {
      box.innerHTML = '<span style="color:#f87171;">Não foi possível ler a matéria agora.</span>';
      return;
    }
    item._briefing = data;
    const facts = (data.key_facts || []).map(f => `<li style="margin-bottom:3px;">${escapeHtml(f)}</li>`).join('');
    const readBadge = data.read_full_article
      ? '<span style="color:#9EFF00; font-size:11px; font-weight:700;">✅ Artigo completo lido</span>'
      : '<span style="color:#fbbf24; font-size:11px; font-weight:700;">ℹ️ Síntese da manchete/resumo (site com restrição de leitura)</span>';
    box.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
        <strong style="color:#38bdf8;">🧠 Briefing Executivo do Agente</strong>
        ${readBadge}
      </div>
      <div style="margin-bottom:8px;">${escapeHtml(data.executive_summary || '')}</div>
      ${facts ? `<ul style="margin:0 0 8px 16px; padding:0; color:#cbd5e1;">${facts}</ul>` : ''}
      <div style="font-size:12px; color:#9EFF00; margin-bottom:4px;"><strong>🏢 Ângulo VisionAI:</strong> ${escapeHtml(data.angle_visionai || '')}</div>
      <div style="font-size:12px; color:#c4b5fd; margin-bottom:4px;"><strong>👤 Ângulo Hugo Marques:</strong> ${escapeHtml(data.angle_hugo || '')}</div>
      ${data.editorial_caution ? `<div style="font-size:11.5px; color:#fbbf24;"><strong>⚠️ Cuidado Editorial:</strong> ${escapeHtml(data.editorial_caution)}</div>` : ''}
    `;
    showToast('Briefing pronto! Agora escolha 🏢 Post VisionAI ou 👤 Post Hugo.', 'success');
  } catch (e) {
    if (btn) { btn.disabled = false; btn.textContent = '🧠 Ler & Resumir'; }
    box.innerHTML = '<span style="color:#f87171;">Erro de rede ao ler matéria.</span>';
  }
}
window.summarizeTrendAction = summarizeTrendAction;

async function generatePostFromTrend(idx, target = 'organization') {
  const item = cachedWebTrends[idx];
  if (!item) return;

  currentSourceUrl = item.source_url || "";
  const voiceMode = (target === 'member') ? 'founder' : 'corporate';
  const isArxiv = (item.source_url || '').toLowerCase().includes('arxiv.org');

  // Aplica o preset COMPLETO e isolado (Pessoal Hugo vs Empresa VisionAI) já no 1º clique!
  if (typeof applyVoicePreset === 'function') {
    applyVoicePreset(voiceMode, { fromTrend: true, isArxiv });
  } else {
    if ($('gen-publish-target')) $('gen-publish-target').value = target;
    if ($('gen-voice-mode')) $('gen-voice-mode').value = voiceMode;
    if ($('gen-web-research')) $('gen-web-research').checked = false;
  }

  // Se o usuário já rodou "Ler & Resumir", injeta o briefing real + ângulo escolhido (corte limpo por palavra)
  const rawTopic = item._briefing
    ? `${item.title} | ${item._briefing.executive_summary || ''} | Ângulo: ${target === 'member' ? (item._briefing.angle_hugo || '') : (item._briefing.angle_visionai || '')}`
    : `${item.title}${item.summary ? ' — ' + item.summary : ''}`;
  item.suggested_topic = rawTopic.length > 380 ? rawTopic.substring(0, 380).replace(/\s+\S*$/, '') : rawTopic;

  // Exibe a prévia completa do PDF em PT-BR no Canvas do Gerador
  if (item.pdf_preview_ptbr && $('paper-pdf-preview-box') && $('paper-pdf-preview-content')) {
    $('paper-pdf-preview-content').innerText = `📑 Título: ${item.title}\n\n📄 PRÉVIA EXTRAÍDA DO PDF (PT-BR):\n${item.pdf_preview_ptbr}\n\n🔗 Fonte: ${item.source_url || ''}`;
    $('paper-pdf-preview-box').classList.remove('hidden');
  }

  // Marca no banco SQLite como usado para não repetir
  apiFetch('/api/ai/web-trends/mark-used', {
    method: 'POST',
    body: JSON.stringify({ trend_id: item.id, topic: item.suggested_topic || item.title })
  });

  const card = $(`trend-card-${idx}`);
  if (card) card.style.opacity = '0.4';

  switchStudio('generate');
  const topicInput = $('gen-topic');
  if (topicInput) topicInput.value = item.suggested_topic || item.title;

  showToast(`Gerando post sobre tendência: ${item.title.substring(0, 30)}...`, 'info');
  generatePost();
}

let currentCarouselPdfB64 = null;
let currentCarouselTitle = null;
let currentCarouselPostText = null;
let currentCarouselSlides = [];
let currentCarouselSlideIdx = 0;

function updateCarouselSlideDisplay() {
  const imgEl = $('carousel-current-slide-img');
  const badgeEl = $('carousel-slide-counter');
  if (!imgEl || !currentCarouselSlides.length) return;

  const slideB64 = currentCarouselSlides[currentCarouselSlideIdx];
  const slideMime = (slideB64 && slideB64.startsWith('PHN2Z')) ? 'image/svg+xml' : 'image/png';
  imgEl.src = `data:${slideMime};base64,${slideB64}`;
  if (badgeEl) badgeEl.textContent = `Slide ${currentCarouselSlideIdx + 1} de ${currentCarouselSlides.length}`;

  for (let i = 0; i < currentCarouselSlides.length; i++) {
    const thumb = $(`carousel-thumb-${i}`);
    if (thumb) {
      if (i === currentCarouselSlideIdx) {
        thumb.style.borderColor = '#9EFF00';
        thumb.style.boxShadow = '0 0 10px rgba(158,255,0,0.5)';
        thumb.style.opacity = '1';
      } else {
        thumb.style.borderColor = 'rgba(255,255,255,0.2)';
        thumb.style.boxShadow = 'none';
        thumb.style.opacity = '0.5';
      }
    }
  }
}

function prevCarouselSlide() {
  if (currentCarouselSlideIdx > 0) {
    currentCarouselSlideIdx--;
    updateCarouselSlideDisplay();
  }
}

function nextCarouselSlide() {
  if (currentCarouselSlideIdx < currentCarouselSlides.length - 1) {
    currentCarouselSlideIdx++;
    updateCarouselSlideDisplay();
  }
}

function selectCarouselSlide(idx) {
  if (idx >= 0 && idx < currentCarouselSlides.length) {
    currentCarouselSlideIdx = idx;
    updateCarouselSlideDisplay();
  }
}

function openPdfInNewWindow() {
  if (!currentCarouselPdfB64) return;
  try {
    const byteChars = atob(currentCarouselPdfB64);
    const byteNumbers = new Array(byteChars.length);
    for (let i = 0; i < byteChars.length; i++) {
      byteNumbers[i] = byteChars.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    const blob = new Blob([byteArray], { type: 'application/pdf' });
    const blobUrl = URL.createObjectURL(blob);
    window.open(blobUrl, '_blank');
  } catch (err) {
    showToast('Erro ao abrir PDF: ' + err.message, 'error');
  }
}

async function generateCarouselPdfAction() {
  const topic = $('carousel-topic') && $('carousel-topic').value.trim() ? $('carousel-topic').value.trim() : ($('gen-topic') ? $('gen-topic').value.trim() : '');
  if ($('carousel-topic') && !$('carousel-topic').value.trim() && topic) {
    $('carousel-topic').value = topic;
  }
  const count = $('carousel-slides-count') ? parseInt($('carousel-slides-count').value) : 5;
  const tone = $('gen-tone') ? $('gen-tone').value : 'engenharia_direta';
  const objective = $('gen-content-objective') ? $('gen-content-objective').value : 'lideranca_pensamento';
  const artStyle = $('gen-art-style') ? $('gen-art-style').value : 'photo';
  const overlayStyle = $('carousel-theme-style') ? $('carousel-theme-style').value : 'swiss_light';
  const targetAudience = $('gen-target-audience') ? $('gen-target-audience').value.trim() : '';
  const webResearch = $('gen-web-research') ? $('gen-web-research').checked : false;

  const previewArea = $('carousel-preview-area');
  const btn = $('btn-generate-carousel');
  const publishNowBtn = $('btn-publish-carousel-now');

  if (!topic) {
    showToast('Informe o tema do carrossel em PDF', 'error');
    return;
  }

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '⏳ Criando slides com tom, estilo e regras da marca...';
  }

  if (previewArea) {
    previewArea.innerHTML = `<div class="empty-state" style="padding:40px 20px;"><div class="empty-icon" style="animation:spin 1s linear infinite;font-size:36px;margin-bottom:12px;">📄</div><p style="font-weight:700;color:#9EFF00;font-size:16px;margin-bottom:6px;">A IA está construindo o seu carrossel em PDF e a legenda executiva do post...</p><p style="font-size:13px;color:#94a3b8;">${webResearch ? 'Pesquisando dados inéditos ao vivo na web...' : 'Gerando imagens e layout corporativo em PDF (10-25s)...'}</p></div>`;
  }

  try {
    const { ok, data } = await apiFetch('/api/ai/generate-carousel', {
      method: 'POST',
      body: JSON.stringify({
        topic: topic,
        slides_count: count,
        tone: tone,
        content_objective: objective,
        art_style: artStyle,
        overlay_style: overlayStyle,
        target_audience: targetAudience,
        web_research: webResearch,
        source_url: (typeof currentSourceUrl !== 'undefined' && currentSourceUrl) ? currentSourceUrl : ''
      })
    });

    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '📄 Gerar Carrossel em PDF';
    }

    if (ok && data.pdf_base64) {
      currentCarouselPdfB64 = data.pdf_base64;
      currentCarouselTitle = data.title || topic;
      currentCarouselPostText = data.caption || data.post_text || `✦ ${currentCarouselTitle}\n\nConfira a análise prática no carrossel e compartilhe sua visão nos comentários!`;
      currentCarouselSlides = data.slides_preview || data.slides_previews || [];
      currentCarouselSlideIdx = 0;

      const pdfDataUrl = `data:application/pdf;base64,${data.pdf_base64}`;

      if (publishNowBtn) {
        publishNowBtn.classList.remove('hidden');
        publishNowBtn.style.display = 'block';
      }

      if (previewArea) {
        const slideMime = (s) => (s && s.startsWith('PHN2Z')) ? 'image/svg+xml' : 'image/png';
        let thumbsHtml = '';
        if (currentCarouselSlides.length) {
          thumbsHtml = currentCarouselSlides.map((s, i) => `
            <img id="carousel-thumb-${i}" src="data:${slideMime(s)};base64,${s}" onclick="selectCarouselSlide(${i})" style="width:64px;height:64px;object-fit:cover;border-radius:8px;border:2px solid ${i === 0 ? '#9EFF00' : 'rgba(255,255,255,0.2)'};cursor:pointer;opacity:${i === 0 ? '1' : '0.5'};transition:all 0.2s ease;"/>
          `).join('');
        }

        const firstSlideSrc = currentCarouselSlides.length ? `data:${slideMime(currentCarouselSlides[0])};base64,${currentCarouselSlides[0]}` : pdfDataUrl;

        previewArea.innerHTML = `
          <div class="card mb-3" style="text-align:center;background:#0d1527;border:1px solid rgba(158,255,0,0.3);border-radius:16px;padding:20px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;flex-wrap:wrap;gap:8px;">
              <h4 style="color:#9EFF00;margin:0;font-size:18px;">✅ Carrossel PDF Gerado (${data.slides_count} Slides)</h4>
              <span id="carousel-slide-counter" class="badge" style="background:rgba(158,255,0,0.15);color:#9EFF00;border:1px solid rgba(158,255,0,0.4);padding:4px 12px;border-radius:20px;font-weight:700;">Slide 1 de ${data.slides_count}</span>
            </div>
            <p style="font-size:13px;color:#94a3b8;margin-bottom:16px;text-align:left;">${escapeHtml(data.title)}</p>

            <!-- Visualizador Interativo de Slides -->
            <div style="position:relative;width:100%;max-width:540px;margin:0 auto 16px auto;background:#050811;border-radius:14px;overflow:hidden;box-shadow:0 8px 32px rgba(0,0,0,0.6);border:1px solid rgba(255,255,255,0.1);">
              <img id="carousel-current-slide-img" src="${firstSlideSrc}" style="width:100%;aspect-ratio:1/1;object-fit:contain;display:block;"/>
              
              <button onclick="prevCarouselSlide()" style="position:absolute;left:12px;top:50%;transform:translateY(-50%);background:rgba(5,8,17,0.85);color:#fff;border:1px solid rgba(255,255,255,0.2);border-radius:50%;width:44px;height:44px;font-size:18px;cursor:pointer;display:flex;align-items:center;justify-content:center;box-shadow:0 4px 12px rgba(0,0,0,0.5);z-index:10;">◄</button>
              
              <button onclick="nextCarouselSlide()" style="position:absolute;right:12px;top:50%;transform:translateY(-50%);background:rgba(5,8,17,0.85);color:#fff;border:1px solid rgba(255,255,255,0.2);border-radius:50%;width:44px;height:44px;font-size:18px;cursor:pointer;display:flex;align-items:center;justify-content:center;box-shadow:0 4px 12px rgba(0,0,0,0.5);z-index:10;">►</button>
            </div>

            <!-- Faixa de Miniaturas dos Slides -->
            <div style="display:flex;gap:8px;justify-content:center;margin-bottom:20px;overflow-x:auto;padding-bottom:8px;">
              ${thumbsHtml}
            </div>

            <!-- Caixa Editável de Legenda do Post (LinkedIn) -->
            <div style="background:#050811;border:1px solid rgba(0,229,255,0.25);border-radius:12px;padding:14px;margin-bottom:18px;text-align:left;">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <span style="font-size:12px;font-weight:700;color:#00E5FF;">📝 Legenda do Post no LinkedIn (Editável):</span>
              </div>
              <textarea id="carousel-post-text-input" class="input-field" style="width:100%;min-height:120px;font-size:13px;line-height:1.6;background:rgba(15,23,42,0.6);border:1px solid rgba(255,255,255,0.1);border-radius:8px;color:#e2e8f0;resize:vertical;padding:10px;" onchange="currentCarouselPostText = this.value">${escapeHtml(currentCarouselPostText)}</textarea>
            </div>

            <!-- Botões de Ação -->
            <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap;">
              <a href="${pdfDataUrl}" download="carrossel-corporate.pdf" class="btn btn-primary btn-sm" style="font-weight:700;">📥 Baixar PDF (${data.slides_count} slides)</a>
              <button class="btn btn-secondary btn-sm" onclick="openPdfInNewWindow()">👁️ Abrir PDF Completo</button>
              <button class="btn btn-primary btn-sm" onclick="publishCarouselNowAction()" style="background:linear-gradient(135deg, #00E5FF, #0088FF); font-weight:700;">🚀 Publicar no LinkedIn</button>
              <button class="btn btn-secondary btn-sm" onclick="sendCarouselToCalendar()">📅 Agendar no LinkedIn</button>
            </div>
          </div>
        `;
      }
      showToast('Carrossel PDF criado com sucesso!', 'success');
    } else {
      const errMsg = data && data.detail ? escapeHtml(data.detail) : 'Ocorreu uma falha no modelo de IA ativo. Tente novamente.';
      if (previewArea) {
        previewArea.innerHTML = `<div class="card mb-3" style="text-align:center;border:1px solid #ef4444;background:rgba(239,68,68,0.1);padding:24px;"><div class="empty-icon" style="font-size:32px;margin-bottom:8px;">⚠️</div><h4 style="color:#f87171;margin-bottom:6px;">Erro ao Gerar Carrossel em PDF</h4><p style="font-size:13px;color:#cbd5e1;">${errMsg}</p></div>`;
      }
      showToast(`Erro ao gerar carrossel: ${errMsg}`, 'error');
    }
  } catch (e) {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '📄 Gerar Carrossel em PDF';
    }
    const connErr = escapeHtml(e.message || 'Falha de rede');
    if (previewArea) {
      previewArea.innerHTML = `<div class="card mb-3" style="text-align:center;border:1px solid #ef4444;background:rgba(239,68,68,0.1);padding:24px;"><div class="empty-icon" style="font-size:32px;margin-bottom:8px;">⚠️</div><h4 style="color:#f87171;margin-bottom:6px;">Erro de Conexão</h4><p style="font-size:13px;color:#cbd5e1;">${connErr}</p></div>`;
    }
    showToast(`Erro de conexão: ${e.message}`, 'error');
  }
}

async function publishCarouselNowAction() {
  if (!currentCarouselPdfB64) {
    showToast('Gere um carrossel em PDF primeiro antes de publicar', 'error');
    return;
  }

  const btn = $('btn-publish-carousel-now');
  if (btn) {
    btn.disabled = true;
    btn.textContent = '🔄 Publicando carrossel...';
  }

  try {
    const topic = currentCarouselTitle || ($('carousel-topic') ? $('carousel-topic').value.trim() : 'Carrossel Corporate');
    const postCaption = $('carousel-post-text-input') ? $('carousel-post-text-input').value.trim() : (currentCarouselPostText || topic);
    const { ok, data } = await apiFetch('/api/posts/publish-carousel', {
      method: 'POST',
      body: JSON.stringify({
        pdf_base64: currentCarouselPdfB64,
        title: topic,
        text: postCaption
      })
    });

    if (btn) {
      btn.disabled = false;
      btn.textContent = '🚀 Publicar Carrossel Agora';
    }

    if (ok) {
      showToast('Carrossel publicado no LinkedIn com sucesso!', 'success');
    } else {
      showToast(data.detail || 'Erro ao publicar carrossel', 'error');
    }
  } catch (e) {
    if (btn) {
      btn.disabled = false;
      btn.textContent = '🚀 Publicar Carrossel Agora';
    }
    showToast('Erro de rede ao publicar carrossel', 'error');
  }
}

window.publishCarouselNowAction = publishCarouselNowAction;

function sendCarouselToCalendar() {
  switchTab('calendar');
  const topic = currentCarouselTitle || ($('carousel-topic') ? $('carousel-topic').value : 'Carrossel PDF VisionAI');
  const postCaption = $('carousel-post-text-input') ? $('carousel-post-text-input').value.trim() : (currentCarouselPostText || topic);
  if ($('sched-topic')) $('sched-topic').value = topic;
  if ($('sched-text')) $('sched-text').value = postCaption;
}

function useExtractedPost(idx) {
  const post = cachedExtractedPosts[idx];
  if (!post) return;

  switchStudio('generate');
  if ($('gen-topic')) $('gen-topic').value = post.topic || 'Documento Interno VisionAI';
  if ($('gen-editable-text')) $('gen-editable-text').value = post.content;
  if ($('gen-text-content')) $('gen-text-content').textContent = post.content;
  if ($('live-editor-box')) $('live-editor-box').classList.remove('hidden');
  if ($('gen-output-content')) $('gen-output-content').classList.remove('hidden');
  if ($('gen-empty-state')) $('gen-empty-state').classList.add('hidden');
  if ($('gen-actions')) $('gen-actions').classList.remove('hidden');
  showToast('Post carregado no editor principal!', 'info');
}

async function uploadDocumentFile(file) {
  if (!file) return;
  const formData = new FormData();
  formData.append('file', file);

  showToast('Processando PDF/Documento corporativo...', 'info');

  try {
    const res = await fetch(API + '/api/brand/upload-document', {
      method: 'POST',
      credentials: 'include',
      body: formData,
    });
    const data = await res.json();
    const container = $('doc-extracted-posts-container');

    if (res.ok && data.generated_posts && data.generated_posts.length > 0) {
      cachedExtractedPosts = data.generated_posts;
      if (container) {
        container.innerHTML = data.generated_posts.map((p, idx) => `
          <div class="card mb-3" style="border-left:4px solid #0055FF; background: rgba(15, 23, 42, 0.85);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              <span style="font-weight:700;color:#0055FF;">POST ${p.post_number || idx + 1}: ${escapeHtml(p.topic || '')}</span>
              <button class="btn btn-primary btn-sm" onclick="useExtractedPost(${idx})">⚡ Usar este Post</button>
            </div>
            <p style="font-size:12px;color:#94a3b8;margin-bottom:8px;"><strong>Ângulo:</strong> ${escapeHtml(p.angle || '')}</p>
            <div style="font-size:13px;white-space:pre-wrap;color:#f8fafc;background:rgba(0,0,0,0.3);padding:12px;border-radius:8px;">${escapeHtml(p.content || '')}</div>
          </div>
        `).join('');
      }
      showToast(`Documento extraído com sucesso! ${data.generated_posts.length} posts gerados`, 'success');
    } else {
      showToast('Erro ao processar documento', 'error');
    }
  } catch (e) {
    showToast(`Erro de conexão no upload do PDF: ${e.message}`, 'error');
  }
}

// ═══════════════════════════════════════════════════════ CALENDÁRIO & AGENDAMENTO
async function loadScheduledPosts() {
  const container = $('scheduled-posts-list');
  if (!container) return;

  const { ok, data } = await apiFetch('/api/posts/scheduled');
  if (ok && Array.isArray(data) && data.length > 0) {
    container.innerHTML = data.map(p => `
      <div class="draft-card" style="border-left: 3px solid ${p.status === 'published' ? '#9EFF00' : p.status === 'failed' ? '#ef4444' : '#3b82f6'};">
        <div class="draft-header">
          <span class="draft-topic">📅 ${escapeHtml(p.topic)}</span>
          <span class="draft-date" style="color:#9EFF00;font-weight:700;">${new Date(p.scheduled_at).toLocaleString('pt-BR')}</span>
        </div>
        <div class="draft-snippet">${escapeHtml(p.post_text ? p.post_text.substring(0, 120) + '...' : '')}</div>
        <div class="draft-actions" style="margin-top:8px;display:flex;justify-content:space-between;align-items:center;">
          <span class="badge-status ${p.status}">${p.status.toUpperCase()}</span>
          ${p.status === 'pending' ? `<button class="btn-mini danger" onclick="cancelScheduledPost(${p.id})">Cancelar Agendamento</button>` : ''}
        </div>
      </div>
    `).join('');
  } else {
    container.innerHTML = '<div class="empty-state"><p>Nenhum post agendado na fila.</p></div>';
  }
}

async function schedulePostFromCalendar() {
  const topic = $('sched-topic') ? $('sched-topic').value.trim() : '';
  const dtVal = $('sched-datetime') ? $('sched-datetime').value : '';
  const text = $('sched-text') ? $('sched-text').value.trim() : '';

  if (!dtVal || !text) {
    showToast('Preencha a data/horário e o conteúdo do post', 'error');
    return;
  }

  const payload = {
    topic: topic || 'Post Agendado',
    text: text,
    scheduled_at: dtVal,
    image_base64: currentGeneratedImageBase64,
    image_mime: currentGeneratedImageMime,
    media_type: currentGeneratedMediaType || 'image'
  };

  const { ok, data } = await apiFetch('/api/posts/schedule', {
    method: 'POST',
    body: JSON.stringify(payload)
  });

  if (ok) {
    showToast('Post agendado com sucesso!', 'success');
    if ($('sched-topic')) $('sched-topic').value = '';
    if ($('sched-text')) $('sched-text').value = '';
    loadScheduledPosts();
  } else {
    showToast(`Erro ao agendar: ${data.detail || 'Falha'}`, 'error');
  }
}

async function cancelScheduledPost(id) {
  if (!confirm('Deseja cancelar este agendamento?')) return;
  const { ok } = await apiFetch(`/api/posts/scheduled/${id}`, { method: 'DELETE' });
  if (ok) {
    showToast('Agendamento cancelado', 'success');
    loadScheduledPosts();
  }
}

// Expose handlers to window scope for HTML onclick bindings
window.loadWebTrends = loadWebTrends;
window.generatePostFromTrend = generatePostFromTrend;
window.generateCarouselPdfAction = generateCarouselPdfAction;
window.sendCarouselToCalendar = sendCarouselToCalendar;
window.uploadDocumentFile = uploadDocumentFile;
window.useExtractedPost = useExtractedPost;
window.loadScheduledPosts = loadScheduledPosts;
window.schedulePostFromCalendar = schedulePostFromCalendar;
window.cancelScheduledPost = cancelScheduledPost;
window.filterTopicsByCategory = typeof filterTopicsByCategory !== 'undefined' ? filterTopicsByCategory : function () { };
window.selectAutoTopic = typeof selectAutoTopic !== 'undefined' ? selectAutoTopic : function () { };
window.autoGenerate1Click = typeof autoGenerate1Click !== 'undefined' ? autoGenerate1Click : function () { };

document.addEventListener('DOMContentLoaded', init);

// ═══════════════════════════════════════════════════════ AUTH

let currentUserRole = 'admin';

function applyRolePermissions(role) {
  currentUserRole = role || 'admin';
  const isReviewer = currentUserRole === 'reviewer';
  document.body.classList.toggle('reviewer-readonly', isReviewer);

  // Esconde abas administrativas e de geração IA para conta de revisão
  ['studio', 'ai-settings'].forEach(tabName => {
    const btn = document.querySelector(`.nav-item[data-tab="${tabName}"]`);
    if (btn) btn.style.display = isReviewer ? 'none' : '';
  });

  // Esconde botões de escrita/publicação/geração na UI (backend também bloqueia com 403)
  ['publish-post-btn', 'open-studio-btn', 'send-post-approval-btn', 'btn-generate-weekly-pack', 'btn-run-agent-audit'].forEach(id => {
    const el = $(id);
    if (el) el.style.display = isReviewer ? 'none' : '';
  });

  const existingBanner = $('reviewer-mode-badge');
  if (isReviewer && !existingBanner) {
    const sidebarOrg = document.querySelector('.sidebar-org-badge');
    if (sidebarOrg) {
      const badge = document.createElement('div');
      badge.id = 'reviewer-mode-badge';
      badge.style.cssText = 'margin:8px 0 4px; padding:6px 10px; border-radius:8px; background:rgba(59,130,246,0.16); border:1px solid rgba(59,130,246,0.35); color:#93c5fd; font-size:11px; font-weight:700; text-align:center;';
      badge.textContent = '👁️ Modo Revisão (Somente Leitura)';
      sidebarOrg.parentNode.insertBefore(badge, sidebarOrg);
    }
  } else if (!isReviewer && existingBanner) {
    existingBanner.remove();
  }
}

async function checkAuth() {
  const { data } = await apiFetch('/api/auth/status');
  if (data && data.authenticated) {
    applyRolePermissions(data.role || 'admin');
  }
  return Boolean(data && data.authenticated);
}

async function doLogin(e) {
  e.preventDefault();
  const user = $('login-user').value.trim();
  const pass = $('login-pass').value.trim();
  $('login-error').classList.add('hidden');

  // Validação inline simples
  let hasError = false;
  if (!user) {
    showFieldError('login-user', 'Preencha o utilizador');
    hasError = true;
  }
  if (!pass) {
    showFieldError('login-pass', 'Preencha a password');
    hasError = true;
  }
  if (hasError) return;

  setLoading('login-btn-text', null, false);
  $('login-btn').disabled = true;
  $('login-btn-text').textContent = 'A entrar...';
  const spinner = $('login-spinner');
  if (spinner) spinner.classList.remove('hidden');

  const { ok, data } = await apiFetch('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username: user, password: pass }),
  });

  if (spinner) spinner.classList.add('hidden');
  if (ok) {
    applyRolePermissions(data?.role || 'admin');
    showApp();
    loadDashboard();
    if ((data?.role || 'admin') !== 'reviewer') {
      loadAutoTopics();
    }
    loadDrafts();
  } else {
    $('login-error').classList.remove('hidden');
    $('login-btn').disabled = false;
    $('login-btn-text').textContent = 'Entrar';
  }
}

function showFieldError(fieldId, message) {
  const el = $(fieldId);
  if (!el) return;
  el.classList.add('error');
  // Remove erro ao digitar novamente
  el.addEventListener('input', () => {
    el.classList.remove('error');
  }, { once: true });
}

async function doLogout() {
  await apiFetch('/api/auth/logout', { method: 'POST' });
  $('app').classList.add('hidden');
  $('login-screen').classList.remove('hidden');
  $('login-pass').value = '';
}

function showApp() {
  $('login-screen').classList.add('hidden');
  $('app').classList.remove('hidden');
}

// ═══════════════════════════════════════════════════════ NAVIGATION

function switchTab(tab) {
  document.querySelectorAll('.tab-section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
  $(`tab-${tab}`)?.classList.add('active');
  document.querySelector(`[data-tab="${tab}"]`)?.classList.add('active');

  // Lazy load on visit
  if (tab === 'analytics') loadAnalytics();
  if (tab === 'followers') loadFollowers();
  if (tab === 'org') { loadOrg(); loadBrandDNASettings(); }
  if (tab === 'calendar') { loadScheduledPosts(); restoreCachedWeeklyPack(); }
  if (tab === 'profile') loadProfile();
  if (tab === 'posts') { loadPostsOrgInfo(); loadDrafts(); loadGovernanceQueue(); loadPublishedPosts(); }
  if (tab === 'studio') loadAutoTopics();
  if (tab === 'ai-settings') { loadAIConfig(); loadLinkedInConfig(); loadLinkedInPersonalConfig(); loadTelegramConfig(); }
}

function switchStudio(panel) {
  document.querySelectorAll('.studio-tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.studio-panel').forEach(p => p.classList.remove('active'));
  document.querySelector(`[data-studio="${panel}"]`)?.classList.add('active');
  $(`studio-${panel}`)?.classList.add('active');

  if (panel === 'carousel') {
    if ($('carousel-topic') && !$('carousel-topic').value.trim() && $('gen-topic') && $('gen-topic').value.trim()) {
      $('carousel-topic').value = $('gen-topic').value.trim();
    }
  }

  if (panel === 'web-trends' && cachedWebTrends.length === 0) {
    loadWebTrends();
  }
}

// ═══════════════════════════════════════════════════════ DASHBOARD

async function loadDashboard() {
  $('ai-insight-text').textContent = 'Gerando insight executivo com o modelo de IA ativo...';
  ['kpi-followers', 'kpi-impressions', 'kpi-likes', 'kpi-comments', 'kpi-engagement']
    .forEach(id => { if ($(id)) $(id).textContent = '…'; });

  const { ok, data } = await apiFetch('/api/dashboard');
  if (!ok) { showToast('Erro ao carregar dashboard', 'error'); return; }

  // KPIs
  const kpis = data.kpis || {};
  const pageStats = data.page_stats || {};
  const pipeline = data.pipeline || {};

  const totalFollowers = kpis.followers ?? 0;
  const totalImpressions = kpis.total_impressions_12m ?? 0;
  const totalLikes = kpis.total_likes_12m ?? 0;
  const totalComments = kpis.total_comments_12m ?? 0;
  const avgEngagement = kpis.avg_engagement_pct ?? 0;
  const pageViews = pageStats.page_views ?? 0;
  const websiteClicks = pageStats.website_clicks ?? 0;
  const pendingApprovals = pipeline.pending_approvals ?? 0;

  $('kpi-followers').textContent = formatNum(totalFollowers);
  $('kpi-impressions').textContent = formatNum(totalImpressions);
  $('kpi-likes').textContent = formatNum(totalLikes);
  $('kpi-comments').textContent = formatNum(totalComments);
  $('kpi-engagement').textContent = avgEngagement + '%';
  if ($('kpi-page-views')) $('kpi-page-views').textContent = formatNum(pageViews);
  if ($('kpi-website-clicks')) $('kpi-website-clicks').textContent = `cliques no site: ${formatNum(websiteClicks)}`;
  if ($('kpi-pending-approvals')) $('kpi-pending-approvals').textContent = formatNum(pendingApprovals);

  // Mostrar/ocultar estado vazio aprimorado quando não há dados
  const hasAnyData = totalFollowers > 0 || totalImpressions > 0 || totalLikes > 0 || totalComments > 0 || pageViews > 0 || websiteClicks > 0 || pendingApprovals > 0;
  const kpiContainer = $('kpi-grid-container');
  const emptyState = $('dashboard-empty-state');
  if (kpiContainer && emptyState) {
    if (hasAnyData) {
      kpiContainer.classList.remove('hidden');
      emptyState.classList.add('hidden');
    } else {
      kpiContainer.classList.add('hidden');
      emptyState.classList.remove('hidden');
    }
  }

  // Sidebar
  $('sidebar-org-name').textContent = data.org?.name || 'VisionAI';
  $('sidebar-followers').textContent = formatNum(data.kpis?.followers);

  // AI Insight
  $('ai-insight-text').innerHTML = renderMarkdownLite(data.ai_insight || 'Sem insights disponíveis.');

  // Chart
  const monthly = data.monthly_data || [];
  const labels = monthly.map(m => m.period_start ? formatDate(m.period_start) : 'Acumulado');
  const impressions = monthly.map(m => m.impressions);
  const likes = monthly.map(m => m.likes);
  const comments = monthly.map(m => m.comments);

  const statusEl = $('dashboard-chart-status');
  if (statusEl) {
    if (monthly.length === 0) {
      const diag = data.diagnostics || {};
      const msg = diag.share_stats_ok === false && diag.share_stats_status
        ? `LinkedIn Share Statistics retornou HTTP ${diag.share_stats_status}. Verifique as permissões do app corporativo em Config IA & APIs.`
        : 'Ainda não há histórico mensal de publicações nos últimos 12 meses na página corporativa. Publique pelo Estúdio IA para popular o gráfico.';
      statusEl.textContent = msg;
      statusEl.classList.remove('hidden');
    } else {
      statusEl.classList.add('hidden');
    }
  }

  if (dashboardChart) dashboardChart.destroy();
  dashboardChart = new Chart($('dashboard-chart'), {
    type: 'bar',
    data: {
      labels,
      datasets: [
        { label: 'Impressões', data: impressions, backgroundColor: 'rgba(79,126,248,0.7)', borderRadius: 4 },
        { label: 'Likes', data: likes, backgroundColor: 'rgba(52,211,153,0.7)', borderRadius: 4 },
        { label: 'Comentários', data: comments, backgroundColor: 'rgba(167,139,250,0.7)', borderRadius: 4 },
      ],
    },
    options: chartOptions(),
  });

  if (typeof loadGrowthAgentAudits === 'function') loadGrowthAgentAudits();
}

function chartOptions() {
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false }, tooltip: { mode: 'index', intersect: false } },
    scales: {
      x: { grid: { color: '#1e2540' }, ticks: { color: '#8a95b0', font: { size: 11 } } },
      y: { grid: { color: '#1e2540' }, ticks: { color: '#8a95b0', font: { size: 11 } }, beginAtZero: true },
    },
  };
}

// ═══════════════════════════════════════════════════════ ANALYTICS

async function loadAnalytics() {
  $('analytics-ai-text').textContent = 'Gerando análise de performance com a IA...';
  const { ok, data } = await apiFetch('/api/analytics');
  if (!ok) { showToast('Erro ao carregar analytics', 'error'); return; }

  $('analytics-ai-text').innerHTML = renderMarkdownLite(data.ai_insights || 'Sem insights disponíveis.');

  const elements = data.raw?.elements || [];
  const labels = elements.map(e => e.timeRange?.start ? formatDate(e.timeRange.start) : 'Acumulado');
  const impressions = elements.map(e => e.totalShareStatistics?.impressionCount || 0);
  const engagements = elements.map(e => parseFloat((e.totalShareStatistics?.engagement || 0) * 100).toFixed(2));

  if (analyticsChart) analyticsChart.destroy();
  analyticsChart = new Chart($('analytics-chart'), {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: 'Impressões',
        data: impressions,
        borderColor: '#4f7ef8',
        backgroundColor: 'rgba(79,126,248,0.1)',
        borderWidth: 2,
        fill: true,
        tension: 0.4,
        pointBackgroundColor: '#4f7ef8',
      }],
    },
    options: chartOptions(),
  });

  if (engagementChart) engagementChart.destroy();
  engagementChart = new Chart($('engagement-chart'), {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: 'Engagement %',
        data: engagements,
        borderColor: '#a78bfa',
        backgroundColor: 'rgba(167,139,250,0.1)',
        borderWidth: 2,
        fill: true,
        tension: 0.4,
        pointBackgroundColor: '#a78bfa',
      }],
    },
    options: chartOptions(),
  });

  // Mostrar/ocultar estado vazio aprimorado quando não há dados de analytics
  const hasAnalyticsData = impressions.some(v => v > 0) || engagements.some(v => v > 0);
  const chartsContainer = $('analytics-charts-container');
  const emptyState = $('analytics-empty-state');
  if (chartsContainer && emptyState) {
    if (hasAnalyticsData) {
      chartsContainer.classList.remove('hidden');
      emptyState.classList.add('hidden');
    } else {
      chartsContainer.classList.add('hidden');
      emptyState.classList.remove('hidden');
    }
  }
}

// ═══════════════════════════════════════════════════════ FOLLOWERS

async function loadFollowers() {
  $('total-followers-kpi').textContent = '…';
  $('followers-ai-text').textContent = 'A analisar seguidores com a IA...';
  $('followers-breakdown').innerHTML = '';

  const { ok, data } = await apiFetch('/api/followers');
  if (!ok) { showToast('Erro ao carregar seguidores', 'error'); return; }

  $('total-followers-kpi').textContent = formatNum(data.count);
  $('followers-ai-text').textContent = data.ai_analysis || 'Sem análise disponível.';

  // Render demographic breakdowns
  const stats = data.statistics?.elements?.[0] || {};
  const groups = [
    { key: 'followerCountsByIndustry', label: 'Por Indústria', nameKey: 'industry' },
    { key: 'followerCountsBySeniority', label: 'Por Seniority', nameKey: 'seniority' },
    { key: 'followerCountsByFunction', label: 'Por Função', nameKey: 'function' },
    { key: 'followerCountsByStaffCountRange', label: 'Por Tamanho de Empresa', nameKey: 'staffCountRange' },
  ];

  const container = $('followers-breakdown');
  groups.forEach(g => {
    const items = stats[g.key] || [];
    if (!items.length) return;
    const maxCount = Math.max(...items.map(i => (i.followerCounts?.organicFollowerCount || 0)));

    const card = document.createElement('div');
    card.className = 'followers-group-card';
    card.innerHTML = `<div class="followers-group-title">${g.label}</div>` +
      items.slice(0, 8).map(item => {
        const count = item.followerCounts?.organicFollowerCount || 0;
        const pct = maxCount > 0 ? (count / maxCount * 100) : 0;
        const nameRaw = item[g.nameKey] || '—';
        const name = nameRaw.replace('urn:li:', '').replace(/:/g, ' ').slice(0, 24);
        return `<div class="followers-group-item">
          <span class="followers-item-label">${name}</span>
          <div class="followers-bar-wrap"><div class="followers-bar" style="width:${pct}%"></div></div>
          <span class="followers-item-count">${count}</span>
        </div>`;
      }).join('');
    container.appendChild(card);
  });

  const followerCount = data.count || 0;
  const kpiContainer = $('followers-kpi-container');
  const emptyState = $('followers-empty-state');
  if (kpiContainer && emptyState) {
    if (followerCount > 0) {
      kpiContainer.classList.remove('hidden');
      emptyState.classList.add('hidden');
    } else {
      kpiContainer.classList.add('hidden');
      emptyState.classList.remove('hidden');
    }
  }
}

// ═══════════════════════════════════════════════════════ ORG

async function loadOrg() {
  const { ok, data } = await apiFetch('/api/org');
  if (!ok) { showToast('Erro ao carregar organização', 'error'); return; }

  const org = data.org?.data || {};
  $('org-details').innerHTML = `
    <div class="org-info-row"><span class="org-info-label">Nome</span><span class="org-info-value">${org.localizedName || '—'}</span></div>
    <div class="org-info-row"><span class="org-info-label">Vanity URL</span><span class="org-info-value">linkedin.com/company/${org.vanityName || '—'}</span></div>
    <div class="org-info-row"><span class="org-info-label">Descrição</span><span class="org-info-value">${org.description?.localized?.pt_BR || org.description?.localized?.en_US || '—'}</span></div>
    <div class="org-info-row"><span class="org-info-label">Website</span><span class="org-info-value">${org.websiteUrl || '—'}</span></div>
    <div class="org-info-row"><span class="org-info-label">ID</span><span class="org-info-value">${org.id || '—'}</span></div>
  `;

  const admins = data.admins?.data?.elements || [];
  if (admins.length === 0) {
    $('org-admins-list').innerHTML = '<div class="text-muted" style="color:var(--text-muted);font-size:13px">Nenhum administrador encontrado</div>';
    return;
  }
  $('org-admins-list').innerHTML = admins.map(a => {
    const ra = a['roleAssignee~'] || {};
    const firstName = ra.firstName?.localized?.pt_BR || ra.firstName?.localized?.en_US || '';
    const lastName = ra.lastName?.localized?.pt_BR || ra.lastName?.localized?.en_US || '';
    const initials = (firstName[0] || '') + (lastName[0] || '') || 'A';
    return `<div class="admin-item">
      <div class="admin-avatar">${initials.toUpperCase()}</div>
      <div>
        <div class="admin-name">${firstName} ${lastName}</div>
        <div class="admin-role">Administrador</div>
      </div>
    </div>`;
  }).join('');
}

async function loadPostsOrgInfo() {
  const el = $('org-info-display');
  if (!el) return;
  const { ok, data } = await apiFetch('/api/org');
  if (!ok) return;
  const org = data.org?.data || {};
  el.innerHTML = `
    <div class="org-info-row"><span class="org-info-label">Página</span><span class="org-info-value">${org.localizedName || 'VisionAi'}</span></div>
    <div class="org-info-row"><span class="org-info-label">URL</span><span class="org-info-value">linkedin.com/company/${org.vanityName || 'visionaicombr'}</span></div>
    <div class="org-info-row"><span class="org-info-label">ID Org</span><span class="org-info-value">${org.id || '106355456'}</span></div>
  `;
}

// ═══════════════════════════════════════════════════════ PROFILE

async function loadProfile() {
  $('profile-network-size').textContent = '…';
  const { ok, data } = await apiFetch('/api/analytics/profile');
  if (!ok) { showToast('Erro ao carregar perfil', 'error'); return; }

  $('profile-network-size').textContent = formatNum(data.network_size);

  const followers = data.followers_count || data.profile_views?.followers_count || 0;
  const totals = data.post_totals || data.post_analytics?.totals || {};
  const hasTotals = Object.keys(totals).length > 0;
  const daily = data.profile_views?.elements || [];

  let html = '';
  if (!followers && !hasTotals && daily.length === 0) {
    html = '<div class="empty-state"><div class="empty-icon">📊</div><p>Sem dados de analytics pessoais retornados pela API para este período.</p></div>';
  } else {
    html += `
      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(140px, 1fr)); gap:10px; margin-bottom:16px;">
        <div style="background:rgba(2,6,23,0.55); padding:12px; border-radius:8px; border:1px solid rgba(148,163,184,0.15);">
          <div style="font-size:11px; color:#94a3b8; text-transform:uppercase;">Seguidores Pessoais</div>
          <div style="font-size:22px; font-weight:800; color:#9EFF00; margin-top:4px;">${formatNum(followers)}</div>
        </div>
        <div style="background:rgba(2,6,23,0.55); padding:12px; border-radius:8px; border:1px solid rgba(148,163,184,0.15);">
          <div style="font-size:11px; color:#94a3b8; text-transform:uppercase;">Impressões (30d)</div>
          <div style="font-size:22px; font-weight:800; color:#f8fafc; margin-top:4px;">${formatNum(totals.impressions || 0)}</div>
        </div>
        <div style="background:rgba(2,6,23,0.55); padding:12px; border-radius:8px; border:1px solid rgba(148,163,184,0.15);">
          <div style="font-size:11px; color:#94a3b8; text-transform:uppercase;">Alcance Único (30d)</div>
          <div style="font-size:22px; font-weight:800; color:#38bdf8; margin-top:4px;">${formatNum(totals.members_reached || 0)}</div>
        </div>
        <div style="background:rgba(2,6,23,0.55); padding:12px; border-radius:8px; border:1px solid rgba(148,163,184,0.15);">
          <div style="font-size:11px; color:#94a3b8; text-transform:uppercase;">Reações (30d)</div>
          <div style="font-size:22px; font-weight:800; color:#34d399; margin-top:4px;">${formatNum(totals.reactions || 0)}</div>
        </div>
        <div style="background:rgba(2,6,23,0.55); padding:12px; border-radius:8px; border:1px solid rgba(148,163,184,0.15);">
          <div style="font-size:11px; color:#94a3b8; text-transform:uppercase;">Comentários (30d)</div>
          <div style="font-size:22px; font-weight:800; color:#a78bfa; margin-top:4px;">${formatNum(totals.comments || 0)}</div>
        </div>
        <div style="background:rgba(2,6,23,0.55); padding:12px; border-radius:8px; border:1px solid rgba(148,163,184,0.15);">
          <div style="font-size:11px; color:#94a3b8; text-transform:uppercase;">Reposts (30d)</div>
          <div style="font-size:22px; font-weight:800; color:#fbbf24; margin-top:4px;">${formatNum(totals.reshares || 0)}</div>
        </div>
      </div>`;

    if (daily.length) {
      html += '<div style="font-size:11px; text-transform:uppercase; color:var(--text-muted); margin-bottom:8px; font-weight:700;">Novos Seguidores por Dia (Recente)</div>';
      html += daily.slice(-7).reverse().map(v => {
        const dr = v.dateRange?.start;
        const lbl = dr ? `${String(dr.day).padStart(2, '0')}/${String(dr.month).padStart(2, '0')}/${dr.year}` : '—';
        return `<div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border);font-size:13px">
          <span style="color:var(--text-secondary)">${lbl}</span>
          <span style="color:#9EFF00;font-weight:600">+${v.memberFollowersCount || 0} seguidores</span>
        </div>`;
      }).join('');
    }
  }
  $('profile-analytics-display').innerHTML = html;
}

// ═══════════════════════════════════════════════════════ POSTS

let currentGeneratedImageBase64 = null;
let currentGeneratedImageMime = 'image/jpeg';

async function publishPost() {
  const text = $('post-text').value.trim();
  const visibility = $('post-visibility').value;
  const draft = $('post-draft').checked;

  if (!text) { showToast('Escreva o conteúdo do post antes de publicar', 'error'); return; }

  const btn = $('publish-post-btn');
  btn.disabled = true;
  btn.textContent = draft ? 'A guardar...' : 'A publicar no LinkedIn...';
  const btnSpinner = btn.querySelector('.spinner');
  if (btnSpinner) btnSpinner.classList.remove('hidden');
  $('post-result').className = 'result-box hidden';

  const payload = {
    text,
    visibility,
    draft,
    target: $('post-target') ? $('post-target').value : 'organization',
    image_base64: currentGeneratedImageBase64,
    image_mime: currentGeneratedImageMime
  };

  const { ok, data } = await apiFetch('/api/posts', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

  if (btnSpinner) btnSpinner.classList.add('hidden');
  btn.disabled = false;
  btn.textContent = draft ? 'Guardar Rascunho' : 'Publicar no LinkedIn';

  const resultEl = $('post-result');
  resultEl.classList.remove('hidden');
  if (ok) {
    resultEl.className = 'result-box success';
    resultEl.textContent = draft
      ? '✅ Rascunho guardado com sucesso!'
      : `✅ Post publicado na página VisionAI! ${data.id ? 'ID: ' + data.id : ''}`;
    $('post-text').value = '';
    showToast('Post publicado com sucesso!', 'success');
  } else {
    resultEl.className = 'result-box error';
    resultEl.textContent = `❌ Erro: ${data.detail || data.error || 'Erro desconhecido'}`;
    showToast('Erro ao publicar post', 'error');
  }
}

// ═══════════════════════════════════════════════════════ AUTO TOPICS & DRAFTS

let cachedAutoTopics = [];
let activeCategoryFilter = '';
let topicSearchQuery = '';

async function loadAutoTopics(forceRefresh = false) {
  const chipsContainer = $('auto-topics-chips');
  const btnRefresh = $('btn-refresh-topics');
  if (!chipsContainer) return;

  if (forceRefresh) {
    if (btnRefresh) {
      btnRefresh.disabled = true;
      btnRefresh.innerHTML = '⏳ Gerando Tópicos...';
    }
    chipsContainer.innerHTML = '<span class="chip-loading">🧠 IA analisando os 6 serviços do site visionai.com.br...</span>';
  }

  let url = '/api/ai/auto-topics';
  if (forceRefresh) url += '?refresh=true';

  const { ok, data } = await apiFetch(url);

  if (btnRefresh) {
    btnRefresh.disabled = false;
    btnRefresh.innerHTML = '🔄 Buscar Novos Tópicos';
  }

  if (ok && data.topics && data.topics.length > 0) {
    cachedAutoTopics = data.topics;
    renderAutoTopics();
    if (forceRefresh) {
      showToast('Novos tópicos gerados com sucesso!', 'success');
    }
  } else {
    chipsContainer.innerHTML = '<span class="chip-sub">Nenhuma sugestão carregada. Tente novamente.</span>';
  }
}

function renderAutoTopics() {
  const chipsContainer = $('auto-topics-chips');
  if (!chipsContainer) return;

  let filtered = cachedAutoTopics;

  if (activeCategoryFilter) {
    const catLower = activeCategoryFilter.toLowerCase();
    filtered = filtered.filter(t => (t.category || '').toLowerCase().includes(catLower));
  }

  if (topicSearchQuery) {
    const qLower = topicSearchQuery.toLowerCase();
    filtered = filtered.filter(t =>
      (t.topic || '').toLowerCase().includes(qLower) ||
      (t.category || '').toLowerCase().includes(qLower)
    );
  }

  if (filtered.length === 0) {
    chipsContainer.innerHTML = '<span class="chip-sub">Nenhum tópico encontrado para o filtro selecionado.</span>';
    return;
  }

  chipsContainer.innerHTML = filtered.map((t) => {
    const realIdx = cachedAutoTopics.indexOf(t);
    const catLabel = t.category || 'VisionAI';
    return `
      <div class="topic-chip-card" onclick="selectAutoTopic(${realIdx}, false)">
        <div class="topic-chip-header">
          <span class="chip-badge">${catLabel}</span>
          <div class="chip-actions">
            <button class="btn-chip-action btn-use" onclick="event.stopPropagation(); selectAutoTopic(${realIdx}, false)" title="Usar este tema no formulário">
              ✍️ Usar
            </button>
            <button class="btn-chip-action btn-gen" onclick="event.stopPropagation(); selectAutoTopic(${realIdx}, true)" title="Gerar post com este tema imediatamente">
              ⚡ Gerar
            </button>
          </div>
        </div>
        <div class="topic-chip-body">${t.topic}</div>
      </div>
    `;
  }).join('');
}

function filterTopicsByCategory(cat) {
  activeCategoryFilter = cat;
  const pills = document.querySelectorAll('#topics-category-filters .pill-filter');
  pills.forEach(pill => {
    const pillText = pill.innerText.trim();
    if ((!cat && pillText.startsWith('Todas')) || (cat && pillText.toLowerCase().includes(cat.toLowerCase()))) {
      pill.classList.add('active');
    } else {
      pill.classList.remove('active');
    }
  });
  renderAutoTopics();
}

function onSearchTopicsInput() {
  const input = $('topics-search-input');
  if (input) {
    topicSearchQuery = input.value.trim();
    renderAutoTopics();
  }
}

function selectAutoTopic(index, autoGenerate = false) {
  const item = cachedAutoTopics[index];
  if (!item) return;

  const topicInput = $('gen-topic');
  if (topicInput) topicInput.value = item.topic;
  if ($('carousel-topic')) $('carousel-topic').value = item.topic;

  if (item.format && $('gen-format')) $('gen-format').value = item.format;
  if (item.tone && $('gen-tone')) $('gen-tone').value = item.tone;

  if (autoGenerate) {
    showToast(`Gerando criativo para: ${item.category}...`, 'info');
    generatePost();
  } else {
    showToast(`Tema selecionado: ${item.category}`, 'info');
    if (topicInput) topicInput.focus();
  }
}

async function autoGenerate1Click() {
  if (cachedAutoTopics.length === 0) {
    await loadAutoTopics();
  }
  if (cachedAutoTopics.length > 0) {
    const randomIndex = Math.floor(Math.random() * cachedAutoTopics.length);
    selectAutoTopic(randomIndex, true);
  } else {
    showToast('Carregando tópicos antes de gerar...', 'info');
    await loadAutoTopics(true);
    if (cachedAutoTopics.length > 0) {
      selectAutoTopic(0, true);
    }
  }
}

let cachedDraftsById = {};

async function loadDrafts() {
  const draftsContainer = $('drafts-list');
  if (!draftsContainer) return;

  const { ok, data } = await apiFetch('/api/posts/drafts');
  const badge = $('drafts-count-badge');
  if (ok && Array.isArray(data) && data.length > 0) {
    if (badge) badge.textContent = String(data.length);
    cachedDraftsById = {};
    data.forEach(d => { cachedDraftsById[d.id] = d; });
    draftsContainer.innerHTML = data.map(d => {
      const originLabel = d.format_type === 'weekly_pack'
        ? 'Semana Editorial'
        : d.format_type === 'manual_draft'
          ? 'Rascunho Manual'
          : 'Estúdio IA';
      return `
      <div class="draft-card">
        <div class="draft-header">
          <span class="draft-topic">
            <span style="font-size:10px; background:rgba(158,255,0,0.14); color:#9EFF00; padding:2px 7px; border-radius:8px; margin-right:6px; font-weight:700;">${escapeHtml(originLabel)}</span>
            ${escapeHtml(d.topic || 'Criativo sem título')}
          </span>
          <span class="draft-date">${d.created_at ? new Date(d.created_at).toLocaleDateString('pt-BR') : ''}</span>
        </div>
        <div class="draft-snippet">${escapeHtml(d.post_text ? d.post_text.substring(0, 180) + (d.post_text.length > 180 ? '...' : '') : '')}</div>
        <div class="draft-actions">
          <button class="btn-mini primary" onclick="useDraftById(${Number(d.id)})">Usar no Post</button>
          <button class="btn-mini" onclick="openDraftInStudio(${Number(d.id)})">Abrir no Estúdio</button>
          <button class="btn-mini danger" onclick="deleteDraftItem(${Number(d.id)})">Excluir</button>
        </div>
      </div>`;
    }).join('');
  } else {
    if (badge) badge.textContent = '0';
    draftsContainer.innerHTML = `
      <div class="empty-state-enhanced">
        <div class="empty-icon-large">📝</div>
        <h3>Nenhum rascunho ainda</h3>
        <p>Comece criando seu primeiro post no Estúdio IA ou escreva diretamente na Gestão de Posts.</p>
        <div class="empty-actions">
          <button class="btn-ai" onclick="switchTab('studio')">✦ Criar no Estúdio IA</button>
          <button class="btn-secondary" id="refresh-drafts-empty">🔄 Atualizar</button>
        </div>
      </div>
    `;
  }
}

function loadPostIntoStudioCanvas({ topic = '', content = '', image_base64 = '', image_mime = 'image/jpeg', media_type = 'image', autoGenerateImage = false } = {}) {
  switchTab('studio');
  switchStudio('generate');
  if ($('gen-topic')) $('gen-topic').value = topic;
  if ($('gen-text-content')) $('gen-text-content').textContent = content;
  const editableText = $('gen-editable-text');
  if (editableText) {
    editableText.value = content;
    editableText.oninput = () => {
      if ($('gen-text-content')) $('gen-text-content').textContent = editableText.value;
      if ($('gen-chars')) $('gen-chars').textContent = `${editableText.value.length} caracteres`;
    };
  }
  if ($('gen-chars')) $('gen-chars').textContent = `${content.length} caracteres`;
  if ($('gen-empty-state')) $('gen-empty-state').classList.add('hidden');
  if ($('gen-output-content')) $('gen-output-content').classList.remove('hidden');
  if ($('live-editor-box')) $('live-editor-box').classList.remove('hidden');
  if ($('gen-actions')) $('gen-actions').classList.remove('hidden');
  if ($('gen-meta')) $('gen-meta').classList.remove('hidden');
  if (typeof updateLiveCanvasAuthorHeader === 'function') {
    updateLiveCanvasAuthorHeader($('gen-voice-mode') ? $('gen-voice-mode').value : 'corporate');
  }

  if (image_base64) {
    updateMediaDisplay(image_base64, image_mime || 'image/jpeg', media_type || 'image');
  } else {
    updateMediaDisplay(null, null, 'image');
    if (autoGenerateImage && content && typeof regenerateMediaFromText === 'function') {
      regenerateMediaFromText();
    }
  }
}

function openDraftInStudio(id) {
  const draft = cachedDraftsById[id];
  if (!draft) return;
  loadPostIntoStudioCanvas({
    topic: draft.topic || '',
    content: draft.post_text || '',
    image_base64: draft.image_base64 || '',
    image_mime: 'image/jpeg',
    media_type: 'image',
    autoGenerateImage: !draft.image_base64,
  });
  showToast(draft.image_base64 ? 'Rascunho e imagem carregados no Live Canvas!' : 'Rascunho aberto no Estúdio — gerando foto FLUX para o Live Canvas...', 'info');
}
window.openDraftInStudio = openDraftInStudio;

async function loadPublishedPosts() {
  const container = $('published-posts-list');
  const badge = $('published-count-badge');
  if (!container) return;
  container.innerHTML = '<div class="empty-state"><p class="chip-loading">Sincronizando publicações da página VisionAI no LinkedIn...</p></div>';

  const { ok, data } = await apiFetch('/api/posts/published?count=20');
  if (!ok) {
    container.innerHTML = '<div class="empty-state"><p>Erro ao consultar posts publicados.</p></div>';
    return;
  }
  const posts = data.posts || [];
  if (badge) badge.textContent = String(posts.length);

  if (!posts.length) {
    const diag = data.diagnostics || {};
    const detail = (!data.linkedin_ok && diag.status)
      ? `LinkedIn API retornou HTTP ${diag.status}. Verifique permissões do app corporativo em Config IA & APIs.`
      : 'Nenhum post publicado retornado para esta página corporativa ainda.';
    container.innerHTML = `<div class="empty-state"><p>${escapeHtml(detail)}</p></div>`;
    return;
  }

  container.innerHTML = posts.map((p, idx) => {
    const dt = p.created_at ? new Date(p.created_at).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '';
    const state = (p.lifecycle_state || 'PUBLISHED').toUpperCase();
    const stateColor = state === 'PUBLISHED' ? '#9EFF00' : '#f59e0b';
    const stateBg = state === 'PUBLISHED' ? 'rgba(21,128,61,0.2)' : 'rgba(245,158,11,0.2)';
    const snippet = (p.text || '(Post sem texto / apenas mídia)').substring(0, 260);
    return `
      <div class="draft-card" style="border-left: 3px solid ${stateColor};">
        <div class="draft-header">
          <span class="draft-topic">
            <span style="font-size:10px; background:${stateBg}; color:${stateColor}; padding:2px 8px; border-radius:8px; margin-right:6px; font-weight:700;">${escapeHtml(state)}</span>
            ${dt ? escapeHtml(dt) : 'LinkedIn'}
          </span>
          <span class="draft-date">${escapeHtml(p.visibility || 'PUBLIC')}</span>
        </div>
        <div class="draft-snippet" style="white-space:pre-wrap;">${escapeHtml(snippet)}${(p.text || '').length > 260 ? '...' : ''}</div>
        <div class="draft-actions">
          ${p.url ? `<a href="${escapeHtml(p.url)}" target="_blank" rel="noopener" class="btn-mini primary" style="text-decoration:none;">🔗 Abrir no LinkedIn</a>` : ''}
          ${p.urn ? `<button class="btn-mini" onclick="togglePostComments('${escapeHtml(p.urn)}', ${idx})">💬 Comentários</button>` : ''}
          ${p.urn && currentUserRole !== 'reviewer' ? `<button class="btn-mini danger" onclick="deletePublishedPost('${escapeHtml(p.urn)}')">Excluir do LinkedIn</button>` : ''}
        </div>
        <div id="comments-box-${idx}" class="hidden" style="margin-top:10px; padding:10px; border-radius:8px; background:rgba(2,6,23,0.6); border:1px solid rgba(148,163,184,0.18);"></div>
      </div>`;
  }).join('');
  window._cachedPublishedPosts = posts;
}

async function deletePublishedPost(urn) {
  if (!urn || !confirm('Tem certeza que deseja excluir este post permanentemente da página VisionAI no LinkedIn?')) return;
  const { ok, data } = await apiFetch('/api/posts', {
    method: 'DELETE',
    body: JSON.stringify({ post_urn: urn }),
  });
  if (ok && data?.ok) {
    showToast('Post removido do LinkedIn.', 'success');
    loadPublishedPosts();
  } else {
    showToast('Não foi possível excluir o post no LinkedIn.', 'error');
  }
}
window.loadPublishedPosts = loadPublishedPosts;
window.deletePublishedPost = deletePublishedPost;

async function deleteDraftItem(id) {
  if (!confirm('Deseja excluir este rascunho?')) return;
  const { ok } = await apiFetch(`/api/posts/drafts/${id}`, { method: 'DELETE' });
  if (ok) {
    showToast('Rascunho excluído', 'success');
    loadDrafts();
  }
}

function useDraftById(id) {
  const draft = cachedDraftsById[id];
  if (!draft) return;
  $('post-text').value = draft.post_text || '';
  switchTab('posts');
  showToast('Rascunho carregado no editor!', 'success');
}
window.useDraftById = useDraftById;

// ═══════════════════════════════════════════════════════ AI STUDIO

let currentMediaMode = 'image';
let currentGeneratedMediaType = 'image';

function updateMediaDisplay(b64, mime, mediaType = 'image', description = null) {
  const container = $('gen-image-container');
  const imgEl = $('gen-image');
  const videoEl = $('gen-video');
  const badgeEl = $('media-type-badge');

  if (!container || !imgEl || !videoEl) return;

  if (!b64) {
    container.classList.add('hidden');
    imgEl.classList.add('hidden');
    videoEl.classList.add('hidden');
    currentGeneratedImageBase64 = null;
    return;
  }

  container.classList.remove('hidden');
  currentGeneratedImageBase64 = b64;
  currentGeneratedImageMime = mime;
  currentGeneratedMediaType = mediaType;

  const isVideo = Boolean(mime && mime.includes('video'));

  if (isVideo) {
    imgEl.classList.add('hidden');
    videoEl.classList.remove('hidden');
    videoEl.src = b64.startsWith('data:') ? b64 : `data:${mime || 'video/mp4'};base64,${b64}`;
    if (badgeEl) badgeEl.textContent = '🎬 Vídeo Anexado (VisionAI)';
  } else {
    videoEl.classList.add('hidden');
    imgEl.classList.remove('hidden');

    const cleanB64 = b64.trim();
    const isSvg = (mime && mime.includes('svg')) || cleanB64.startsWith('<svg') || cleanB64.startsWith('PHN2Z');
    if (cleanB64.startsWith('<svg') || cleanB64.includes('<?xml')) {
      imgEl.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(cleanB64)}`;
    } else {
      const actualMime = (mime && !mime.includes('video')) ? mime : (isSvg ? 'image/svg+xml' : 'image/jpeg');
      imgEl.src = cleanB64.startsWith('data:') ? cleanB64 : `data:${actualMime};base64,${cleanB64}`;
    }
    if (badgeEl) {
      if (isSvg) {
        badgeEl.textContent = '⚠️ Card Fallback (clique em 🖼️ Refazer Foto)';
      } else if (description) {
        badgeEl.innerHTML = `📸 <strong>Fotografia Editorial:</strong> ${escapeHtml(description)}`;
      } else {
        badgeEl.textContent = '📸 Fotografia Editorial FLUX';
      }
    }
  }
}

async function generatePost() {
  const topic = $('gen-topic') ? $('gen-topic').value.trim() : '';
  const format = $('gen-format') ? $('gen-format').value : 'standard';
  const tone = $('gen-tone') ? $('gen-tone').value : 'visionario';
  const voice = $('gen-voice-mode') ? $('gen-voice-mode').value : 'corporate';
  const objective = $('gen-content-objective') ? $('gen-content-objective').value : 'corporativo_sales';
  const webResearch = $('gen-web-research') ? $('gen-web-research').checked : false;
  const overlayStyle = $('gen-overlay-style') ? $('gen-overlay-style').value : 'photo_pure';
  const artStyle = $('gen-art-style') ? $('gen-art-style').value : 'auto';
  const aspectRatio = $('gen-aspect-ratio') ? $('gen-aspect-ratio').value : '4:5';

  if (!topic) { showToast('Insira um tema para gerar o post', 'error'); return; }

  setLoading('gen-btn-text', 'gen-spinner', true, webResearch ? 'Pesquisando na web & gerando com IA (15-25s)...' : 'A gerar com IA (10-20s)...');
  if ($('gen-actions')) $('gen-actions').classList.add('hidden');
  if ($('gen-meta')) $('gen-meta').classList.add('hidden');
  if ($('live-editor-box')) $('live-editor-box').classList.add('hidden');
  if ($('gen-output-content')) $('gen-output-content').classList.add('hidden');
  if ($('gen-image-container')) $('gen-image-container').classList.add('hidden');
  if ($('gen-text-content')) $('gen-text-content').textContent = "";

  if ($('gen-empty-state')) {
    $('gen-empty-state').classList.remove('hidden');
    const authorLabel = voice === 'founder' ? 'post pessoal (Hugo Marques)' : 'texto corporativo (VisionAI)';
    $('gen-empty-state').innerHTML = `<div class="empty-icon" style="animation:spin 1s linear infinite">✦</div><p>${webResearch ? 'Pesquisando notícias e dados ao vivo na web...' : `A IA está criando o seu ${authorLabel} e peça visual. Por favor, aguarde...`}</p>`;
  }

  try {
    const { ok, data } = await apiFetch('/api/ai/generate-post', {
      method: 'POST',
      body: JSON.stringify({
        topic,
        format_type: format,
        tone,
        media_type: currentMediaMode,
        voice_mode: voice,
        content_objective: objective,
        web_research: webResearch,
        overlay_style: overlayStyle,
        art_style: artStyle,
        aspect_ratio: aspectRatio,
        source_url: (typeof currentSourceUrl !== 'undefined' && currentSourceUrl) ? currentSourceUrl : ''
      }),
    });

    setLoading('gen-btn-text', 'gen-spinner', false, '✦ Gerar Post & Criativo Visual');

    if (ok && data && data.content) {
      if (typeof updateLiveCanvasAuthorHeader === 'function') {
        updateLiveCanvasAuthorHeader(voice);
      }
      if ($('gen-empty-state')) $('gen-empty-state').classList.add('hidden');
      if ($('gen-output-content')) $('gen-output-content').classList.remove('hidden');

      // Inject Text
      if ($('gen-text-content')) $('gen-text-content').textContent = data.content;
      const editableText = $('gen-editable-text');
      if (editableText) {
        editableText.value = data.content;
        editableText.oninput = () => {
          if ($('gen-text-content')) $('gen-text-content').textContent = editableText.value;
          if ($('gen-chars')) $('gen-chars').textContent = `${editableText.value.length} caracteres`;
        };
        if ($('live-editor-box')) $('live-editor-box').classList.remove('hidden');
      }

      // Inject Image or Video
      updateMediaDisplay(data.image_base64, data.image_mime, data.media_type || currentMediaMode, data.image_description);
      const vpEl = $('gen-visual-prompt-preview');
      if (vpEl) {
        if (data.image_prompt) {
          vpEl.innerHTML = `<strong style="color:#9EFF00;">🎨 Cena gerada pela IA (FLUX):</strong> ${escapeHtml(data.image_prompt)}`;
          vpEl.classList.remove('hidden');
        } else {
          vpEl.classList.add('hidden');
        }
      }

      if ($('gen-chars')) $('gen-chars').textContent = `${data.char_count || data.content.length} caracteres`;
      if ($('gen-model-tag')) $('gen-model-tag').textContent = data.model || 'modelo ativo';
      if ($('gen-quality-badge')) {
        if (data.quality_score) {
          $('gen-quality-badge').textContent = `Nota Editorial: ${data.quality_score}/10`;
          $('gen-quality-badge').classList.remove('hidden');
        } else {
          $('gen-quality-badge').classList.add('hidden');
        }
      }
      if ($('gen-meta')) $('gen-meta').classList.remove('hidden');
  if (typeof updateLiveCanvasAuthorHeader === 'function') {
    updateLiveCanvasAuthorHeader($('gen-voice-mode') ? $('gen-voice-mode').value : 'corporate');
  }
      if ($('gen-actions')) $('gen-actions').classList.remove('hidden');
      showToast('Criativo gerado com sucesso!', 'success');
      if (typeof loadDrafts === 'function') loadDrafts();
    } else {
      if ($('gen-empty-state')) {
        $('gen-empty-state').classList.remove('hidden');
        $('gen-empty-state').innerHTML = `<div class="empty-icon">⚠️</div><p>Erro ao gerar post: ${data && data.detail ? escapeHtml(data.detail) : 'Ocorreu uma falha no modelo de IA ativo. Tente novamente.'}</p>`;
      }
      showToast('Erro ao gerar post', 'error');
    }
  } catch (err) {
    setLoading('gen-btn-text', 'gen-spinner', false, '✦ Gerar Post & Criativo Visual');
    if ($('gen-empty-state')) {
      $('gen-empty-state').classList.remove('hidden');
      $('gen-empty-state').innerHTML = `<div class="empty-icon">⚠️</div><p>Erro de conexão ao gerar post: ${escapeHtml(err.message || 'Falha de rede')}. Tente novamente.</p>`;
    }
    showToast('Erro de conexão ao gerar post', 'error');
  }
}

async function publishGeneratedPost() {
  const editableText = $('gen-editable-text') ? $('gen-editable-text').value.trim() : '';
  const textContent = $('gen-text-content') ? $('gen-text-content').textContent.trim() : '';
  const text = editableText || textContent;

  if (!text) {
    showToast('Nenhum texto disponível para publicar.', 'error');
    return;
  }

  const btn = $('btn-publish-now');
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '⏳ Publicando no LinkedIn...';
  }

  const publishTarget = $('gen-publish-target') ? $('gen-publish-target').value : 'organization';
  showToast(
    publishTarget === 'member'
      ? 'Enviando publicação para o perfil pessoal Hugo Marques no LinkedIn...'
      : 'Enviando publicação para a página oficial da VisionAI no LinkedIn...',
    'info'
  );

  const payload = {
    text: text,
    visibility: "PUBLIC",
    draft: false,
    target: publishTarget,
    image_base64: currentGeneratedImageBase64,
    image_mime: currentGeneratedImageMime || "image/jpeg"
  };

  const { ok, data } = await apiFetch('/api/posts', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

  if (btn) {
    btn.disabled = false;
    btn.innerHTML = '🚀 Publicar Agora no LinkedIn';
  }

  if (ok && data.ok !== false) {
    showToast('🎉 Post publicado com sucesso no LinkedIn da VisionAI!', 'success');
  } else {
    showToast(`Erro ao publicar no LinkedIn: ${data.detail || data.message || 'Falha de conexão.'}`, 'error');
  }
}

function openScheduleModal() {
  const editableText = $('gen-editable-text') ? $('gen-editable-text').value.trim() : '';
  const textContent = $('gen-text-content') ? $('gen-text-content').textContent.trim() : '';
  const text = editableText || textContent;
  const topic = $('gen-topic') ? $('gen-topic').value.trim() : '';

  if (!text) {
    showToast('Nenhum post gerado para agendar.', 'error');
    return;
  }

  switchTab('calendar');
  if ($('sched-topic')) $('sched-topic').value = topic;
  if ($('sched-text')) $('sched-text').value = text;

  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  tomorrow.setHours(10, 0, 0, 0);
  const isoStr = tomorrow.toISOString().slice(0, 16);
  if ($('sched-datetime')) $('sched-datetime').value = isoStr;

  showToast('Defina a data/horário e confirme o agendamento!', 'info');
}

window.publishGeneratedPost = publishGeneratedPost;
window.openScheduleModal = openScheduleModal;

function updateLiveCanvasAuthorHeader(voiceMode) {
  const isFounder = voiceMode === 'founder';
  const av = $('li-preview-avatar');
  const au = $('li-preview-author');
  const sub = $('li-preview-sub');
  const badge = $('gen-live-canvas-badge');
  const objLabel = $('gen-objective-label');
  if (av) {
    av.textContent = isFounder ? 'HM' : 'V';
    av.style.background = isFounder ? 'linear-gradient(135deg, #a78bfa, #38bdf8)' : 'linear-gradient(135deg, #9EFF00, #00E5FF)';
  }
  if (au) {
    au.innerHTML = isFounder
      ? 'Hugo Marques <span class="li-badge" style="color:#a78bfa; font-size:12px;">• Perfil Pessoal</span>'
      : 'VisionAI <span class="li-badge" style="color:#9EFF00; font-size:12px;">✓ Org</span>';
  }
  if (sub) {
    sub.textContent = isFounder
      ? 'Tecnologia, Arquitetura Enterprise & IA • 1.332 seguidores'
      : 'Engenharia de IA Aplicada • visionai.com.br';
  }
  if (badge) {
    badge.textContent = isFounder ? 'Hugo Marques · Feed Pessoal' : 'VisionAI · Feed Corporativo';
    badge.style.color = isFounder ? '#c4b5fd' : '#9EFF00';
    badge.style.background = isFounder ? 'rgba(167,139,250,0.18)' : 'rgba(158,255,0,0.15)';
  }
  if (objLabel) {
    objLabel.textContent = isFounder
      ? 'Objetivo Editorial (Perfil Pessoal — Hugo Marques)'
      : 'Objetivo Editorial (Mix 70 / 20 / 10 VisionAI)';
  }
}

function applyVoicePreset(voiceMode, { fromTrend = false, isArxiv = false } = {}) {
  const isFounder = voiceMode === 'founder';
  if ($('gen-voice-mode')) $('gen-voice-mode').value = isFounder ? 'founder' : 'corporate';
  if ($('gen-publish-target')) $('gen-publish-target').value = isFounder ? 'member' : 'organization';
  if ($('gen-content-objective')) {
    $('gen-content-objective').value = isFounder
      ? 'pensamento_pessoal'
      : (isArxiv ? 'educativo_academic' : 'engenharia_campo');
  }
  if ($('gen-format')) $('gen-format').value = 'insight';
  if ($('gen-tone')) $('gen-tone').value = isFounder ? 'diagnostico_executivo' : 'engenharia_direta';
  if ($('gen-overlay-style')) $('gen-overlay-style').value = 'photo_pure';
  if ($('gen-art-style')) $('gen-art-style').value = 'auto';
  if (fromTrend && $('gen-web-research')) $('gen-web-research').checked = false;
  if ($('custom-visual-hint') && fromTrend) $('custom-visual-hint').value = '';
  updateLiveCanvasAuthorHeader(isFounder ? 'founder' : 'corporate');
}
window.applyVoicePreset = applyVoicePreset;

function syncVoiceAndTarget() {
  const voice = $('gen-voice-mode') ? $('gen-voice-mode').value : 'corporate';
  applyVoicePreset(voice, { fromTrend: false });
}
window.syncVoiceAndTarget = syncVoiceAndTarget;

async function regenerateMediaFromText(forcedMediaType = null) {
  const editable = $('gen-editable-text') ? $('gen-editable-text').value.trim() : '';
  const bodyTxt = $('gen-text-content') ? $('gen-text-content').textContent.trim() : '';
  const revisedText = editable || bodyTxt;
  if (!revisedText) { showToast('Gere ou escreva o texto do post antes de gerar uma nova mídia.', 'error'); return; }

  const targetMedia = forcedMediaType || (currentMediaMode === 'video' ? 'video' : 'image');
  const topic = $('gen-topic') ? $('gen-topic').value.trim() : '';
  const tone = $('gen-tone') ? $('gen-tone').value : 'engenharia_direta';
  const objective = $('gen-content-objective') ? $('gen-content-objective').value : 'engenharia_campo';
  const overlayStyle = $('gen-overlay-style') ? $('gen-overlay-style').value : 'photo_pure';
  const artStyle = $('gen-art-style') ? $('gen-art-style').value : 'auto';
  const aspectRatio = $('gen-aspect-ratio') ? $('gen-aspect-ratio').value : '4:5';
  const voiceMode = $('gen-voice-mode') ? $('gen-voice-mode').value : 'corporate';
  const customVisualHint = $('custom-visual-hint') ? $('custom-visual-hint').value.trim() : '';

  const imgBtn = $('regenerate-media-btn');
  const vidBtn = $('regenerate-video-btn');
  const qImgBtn = $('quick-regen-img-btn');
  const qVidBtn = $('quick-regen-vid-btn');
  const loadingOverlay = $('gen-media-loading');
  const container = $('gen-image-container');
  if (container) container.classList.remove('hidden');
  if (loadingOverlay) {
    loadingOverlay.textContent = targetMedia === 'video'
      ? '⏳ Gerando vídeo MP4 alinhado ao post (~18s)...'
      : '⏳ Gerando nova fotografia FLUX alinhada ao post (~12s)...';
    loadingOverlay.classList.remove('hidden');
  }
  [imgBtn, vidBtn, qImgBtn, qVidBtn].forEach(b => { if (b) b.disabled = true; });
  if (targetMedia === 'video' && vidBtn) vidBtn.textContent = '⏳ Gerando Vídeo MP4 (~18s)...';
  else if (imgBtn) imgBtn.textContent = '⏳ Gerando Nova Foto (~12s)...';

  showToast(
    targetMedia === 'video'
      ? 'Gerando vídeo editorial MP4 alinhado ao texto do post (~18s)...'
      : 'Gerando nova fotografia FLUX alinhada ao texto do post (~12s)...',
    'info'
  );

  try {
    const { ok, data } = await apiFetch('/api/ai/regenerate-media', {
      method: 'POST',
      body: JSON.stringify({
        revised_text: revisedText,
        media_type: targetMedia,
        overlay_style: overlayStyle,
        art_style: artStyle,
        aspect_ratio: aspectRatio,
        voice_mode: voiceMode,
        custom_visual_hint: customVisualHint,
        topic: topic,
        tone: tone,
        content_objective: objective
      }),
    });

    [imgBtn, vidBtn, qImgBtn, qVidBtn].forEach(b => { if (b) b.disabled = false; });
    if (imgBtn) imgBtn.textContent = '🖼️ Gerar Nova Foto';
    if (vidBtn) vidBtn.textContent = '🎥 Gerar Vídeo MP4';
    if (loadingOverlay) loadingOverlay.classList.add('hidden');

    if (ok && data && data.image_base64) {
      updateMediaDisplay(data.image_base64, data.image_mime, data.media_type || targetMedia);
      const vpEl = $('gen-visual-prompt-preview');
      if (vpEl && data.image_prompt) {
        vpEl.innerHTML = `<strong style="color:#9EFF00;">🎨 Cena gerada pela IA (FLUX):</strong> ${escapeHtml(data.image_prompt)}`;
        vpEl.classList.remove('hidden');
      }
      const isSvgFb = (data.image_mime || '').includes('svg') || data.image_model === 'svg-fallback';
      showToast(
        isSvgFb
          ? 'NVIDIA FLUX indisponível neste segundo — exibindo card editorial fallback. Tente novamente em instantes.'
          : ((data.image_mime || '').includes('video')
            ? 'Vídeo MP4 gerado e sincronizado no Live Canvas!'
            : 'Nova foto FLUX gerada e sincronizada no Live Canvas!'),
        isSvgFb ? 'warning' : 'success'
      );
    } else {
      showToast('Erro ao gerar nova mídia. Tente novamente.', 'error');
    }
  } catch (e) {
    [imgBtn, vidBtn, qImgBtn, qVidBtn].forEach(b => { if (b) b.disabled = false; });
    if (imgBtn) imgBtn.textContent = '🖼️ Gerar Nova Foto';
    if (vidBtn) vidBtn.textContent = '🎥 Gerar Vídeo MP4';
    if (loadingOverlay) loadingOverlay.classList.add('hidden');
    showToast('Erro de conexão ao gerar mídia.', 'error');
  }
}
window.regenerateMediaFromText = regenerateMediaFromText;

async function uploadCustomMediaFile(file) {
  if (!file) return;

  const formData = new FormData();
  formData.append('file', file);

  showToast('Enviando mídia...', 'info');

  try {
    const res = await fetch(API + '/api/media/upload', {
      method: 'POST',
      credentials: 'include',
      body: formData,
    });
    const data = await res.json();
    if (res.ok && data.media_b64) {
      updateMediaDisplay(data.media_b64, data.media_mime, data.media_type);
      showToast(`Mídia carregada com sucesso (${data.filename})!`, 'success');
    } else {
      showToast('Erro no upload da mídia', 'error');
    }
  } catch (e) {
    showToast(`Erro de conexão no upload: ${e.message}`, 'error');
  }
}

function copyGeneratedPost() {
  const text = $('gen-editable-text') ? $('gen-editable-text').value : $('gen-text-content').textContent;
  if (!text) { showToast('Nenhum post gerado para copiar', 'error'); return; }
  navigator.clipboard.writeText(text).then(() => showToast('Copiado!', 'success'));
}

function sendToPostsTab() {
  const text = $('gen-editable-text') ? $('gen-editable-text').value : $('gen-text-content').textContent;
  if (!text) { showToast('Nenhum post gerado para enviar', 'error'); return; }
  if ($('post-text')) $('post-text').value = text;
  switchTab('posts');
  showToast('Conteúdo e mídia salvos na Gestão de Posts', 'success');
}

async function publishGeneratedPostDirectly() {
  const text = $('gen-editable-text') ? $('gen-editable-text').value.trim() : $('gen-text-content').textContent.trim();
  if (!text) { showToast('Gere um post primeiro antes de publicar', 'error'); return; }

  const btn = $('publish-direct-btn');
  if (btn) {
    btn.disabled = true;
    btn.textContent = '🚀 Publicando no LinkedIn...';
  }

  const payload = {
    text,
    visibility: 'PUBLIC',
    draft: false,
    image_base64: currentGeneratedImageBase64,
    image_mime: currentGeneratedImageMime,
    media_type: currentGeneratedMediaType
  };

  const { ok, data } = await apiFetch('/api/posts', {
    method: 'POST',
    body: JSON.stringify(payload),
  });

  if (btn) {
    btn.disabled = false;
    btn.textContent = '🚀 Publicar no LinkedIn';
  }

  if (ok && (data.id || data.ok)) {
    showToast('🎉 Post publicado na página da VisionAI no LinkedIn!', 'success');
    alert(`🎉 Sucesso!\nPost publicado na página da VisionAI no LinkedIn!\nID do Post: ${data.id || 'Confirmado'}`);
  } else {
    const err = data.detail || data.error || 'Falha ao comunicar com API LinkedIn';
    showToast(`Erro ao publicar: ${err}`, 'error');
    alert(`❌ Erro ao publicar no LinkedIn:\n${err}`);
  }
}

async function reviewPost() {
  const draft = $('review-draft').value.trim();
  if (!draft) { showToast('Cole um rascunho para analisar', 'error'); return; }

  setLoading('review-btn-text', 'review-spinner', true, 'A analisar com IA...');
  $('review-output').innerHTML = '<div class="empty-state"><div class="empty-icon" style="animation:spin 1s linear infinite">🔍</div><p>A IA está a analisar o rascunho...</p></div>';

  const { ok, data } = await apiFetch('/api/ai/review-post', {
    method: 'POST',
    body: JSON.stringify({ draft }),
  });

  setLoading('review-btn-text', 'review-spinner', false, '✦ Analisar com IA');

  if (!ok) { showToast('Erro na análise', 'error'); return; }

  if (data.score !== undefined) {
    $('review-output').innerHTML = `
      <div class="review-card">
        <div class="review-label">Pontuação</div>
        <div class="review-score">${data.score}<span style="font-size:16px;color:var(--text-muted)">/10</span></div>
      </div>
      <div class="review-card">
        <div class="review-section-title">✅ Pontos Fortes</div>
        <ul class="review-list">${(data.strengths || []).map(s => `<li>${s}</li>`).join('')}</ul>
      </div>
      <div class="review-card">
        <div class="review-section-title">🔧 Melhorias</div>
        <ul class="review-list">${(data.improvements || []).map(i => `<li>${i}</li>`).join('')}</ul>
      </div>
      <div class="review-card">
        <div class="review-section-title">✦ Versão Melhorada pela IA</div>
        <div class="review-improved">${data.improved_version || '—'}</div>
      </div>
    `;
  } else {
    $('review-output').innerHTML = `<div class="review-card"><div class="review-improved">${data.raw || '—'}</div></div>`;
  }
  showToast('Análise concluída!', 'success');
}

async function generateStrategy() {
  const period = parseInt($('strategy-period').value);
  setLoading('strategy-btn-text', 'strategy-spinner', true, 'A gerar estratégia...');
  $('strategy-output').innerHTML = '<div class="empty-state"><div class="empty-icon" style="animation:spin 1s linear infinite">📅</div><p>A IA está a construir o seu plano editorial...</p></div>';

  const { ok, data } = await apiFetch('/api/ai/content-strategy', {
    method: 'POST',
    body: JSON.stringify({ period_days: period }),
  });

  setLoading('strategy-btn-text', 'strategy-spinner', false, '✦ Gerar Estratégia');

  if (!ok || data.raw) {
    $('strategy-output').innerHTML = `<div class="review-card"><div class="review-improved">${data.raw || 'Erro ao gerar estratégia'}</div></div>`;
    return;
  }

  const pillarsHtml = (data.content_pillars || []).map(p => `
    <div class="strategy-pillar">
      <div class="pillar-name">${p.pillar}</div>
      <div class="pillar-bar-wrap"><div class="pillar-bar" style="width:${p.percentage}%"></div></div>
      <div class="pillar-pct">${p.percentage}%</div>
      <div class="pillar-rationale">${p.rationale}</div>
    </div>`).join('');

  const ideasHtml = (data.post_ideas || []).map(i => `
    <div class="post-idea-card">
      <div class="idea-week">Semana ${i.week}</div>
      <div class="idea-topic">${i.topic}</div>
      <div class="idea-format">${i.format}</div>
      <div class="idea-hook">"${i.hook}"</div>
    </div>`).join('');

  const hashtagsHtml = (data.hashtag_strategy || []).map(h => `<span class="hashtag-chip">${h}</span>`).join('');

  $('strategy-output').innerHTML = `
    <div class="strategy-summary">${data.strategy_summary || ''}</div>
    <div style="font-size:12px;text-transform:uppercase;color:var(--text-muted);font-weight:600;margin-bottom:12px">Pilares de Conteúdo</div>
    <div class="strategy-grid">${pillarsHtml}</div>
    <div style="font-size:12px;text-transform:uppercase;color:var(--text-muted);font-weight:600;margin:20px 0 12px">Ideias de Posts</div>
    ${ideasHtml}
    <div style="font-size:12px;text-transform:uppercase;color:var(--text-muted);font-weight:600;margin:16px 0 10px">Hashtags Recomendadas</div>
    <div class="hashtags-output" style="display:flex">${hashtagsHtml}</div>
  `;
  showToast('Estratégia gerada!', 'success');
}

async function generateHashtags() {
  const topic = $('hashtag-topic').value.trim();
  const count = parseInt($('hashtag-count').value) || 8;
  if (!topic) { showToast('Insira um tema', 'error'); return; }

  setLoading('hashtags-btn-text', 'hashtags-spinner', true, 'A gerar...');
  $('hashtags-output').classList.add('hidden');

  const { ok, data } = await apiFetch('/api/ai/hashtags', {
    method: 'POST',
    body: JSON.stringify({ topic, count }),
  });

  setLoading('hashtags-btn-text', 'hashtags-spinner', false, '✦ Gerar Hashtags com IA');

  if (!ok) { showToast('Erro ao gerar hashtags', 'error'); return; }

  const hashtags = data.hashtags || [];
  $('hashtags-output').innerHTML = hashtags.map(h => `
    <span class="hashtag-chip" onclick="navigator.clipboard.writeText('${h}').then(()=>showToast('${h} copiado!','success'))">${h}</span>
  `).join('');
  $('hashtags-output').classList.remove('hidden');
  showToast(`${hashtags.length} hashtags geradas!`, 'success');
}

// ═══════════════════════════════════════════════════════ INIT

async function init() {
  // Check auth
  const authed = await checkAuth();
  if (authed) {
    showApp();
    loadDashboard();
  } else {
    $('login-screen').classList.remove('hidden');
  }

  const addEv = (id, event, fn) => {
    const el = $(id);
    if (el) el.addEventListener(event, fn);
  };

  // Login & Logout
  addEv('login-form', 'submit', doLogin);
  addEv('logout-btn', 'click', doLogout);

  // Nav + Tooltips
  const navTooltips = {
    dashboard: 'Dashboard Executivo — Visão geral das métricas da página LinkedIn',
    posts: 'Gestão de Posts — Criar, revisar e publicar posts no LinkedIn',
    studio: 'Estúdio IA — Gerar posts e criativos com inteligência artificial',
    analytics: 'Analytics — Performance detalhada com insights da IA',
    calendar: 'Calendário — Planejamento editorial de conteúdo',
    followers: 'Seguidores — Análise demográfica da audiência',
    org: 'Organização — Informações da página corporativa VisionAI',
    profile: 'Perfil Pessoal — Gestão do perfil de Hugo Marques',
    'ai-settings': 'Admin & APIs — Configurações de IA, LinkedIn, Telegram e governança',
  };
  document.querySelectorAll('.nav-item').forEach(btn => {
    const tab = btn.dataset.tab;
    if (tab && navTooltips[tab]) btn.title = navTooltips[tab];
    btn.setAttribute('aria-label', navTooltips[tab] || btn.textContent.trim());
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  // ARIA labels para elementos principais da página
  document.querySelectorAll('.page-header h1').forEach(h => {
    if (!h.getAttribute('aria-label')) h.setAttribute('aria-label', h.textContent.trim());
  });

  // Mobile menu toggle
  const btnMobile = $('btn-mobile-menu');
  const btnClose = $('btn-close-sidebar');
  const sidebarEl = document.querySelector('.sidebar');
  if (btnMobile && btnClose && sidebarEl) {
    btnMobile.addEventListener('click', () => sidebarEl.classList.add('open'));
    btnClose.addEventListener('click', () => sidebarEl.classList.remove('open'));
    // Fechar ao clicar em um item de navegação (mobile)
    document.querySelectorAll('.nav-item').forEach(item => {
      item.addEventListener('click', () => sidebarEl.classList.remove('open'));
    });
  }

  // Studio tabs
  document.querySelectorAll('.studio-tab').forEach(btn => {
    btn.addEventListener('click', () => switchStudio(btn.dataset.studio));
  });

  // Dashboard & Refresh Buttons
  addEv('refresh-dashboard', 'click', loadDashboard);
  addEv('refresh-dashboard-empty', 'click', loadDashboard);
  addEv('refresh-analytics', 'click', loadAnalytics);
  addEv('refresh-followers', 'click', loadFollowers);
  addEv('refresh-org', 'click', loadOrg);
  addEv('refresh-profile', 'click', loadProfile);
  addEv('publish-post-btn', 'click', publishPost);
  addEv('open-studio-btn', 'click', () => switchTab('studio'));
  addEv('refresh-drafts-btn', 'click', loadDrafts);
  addEv('refresh-drafts-empty', 'click', loadDrafts);
  addEv('refresh-governance-empty', 'click', loadGovernanceQueue);
  addEv('refresh-analytics-empty', 'click', loadAnalytics);
  addEv('refresh-followers-empty', 'click', loadFollowers);

  // Studio — Generate & Auto
  addEv('generate-post-btn', 'click', generatePost);
  addEv('auto-generate-1click-btn', 'click', autoGenerate1Click);
  addEv('copy-gen-btn', 'click', copyGeneratedPost);
  addEv('send-to-posts-btn', 'click', sendToPostsTab);
  addEv('review-post-btn', 'click', reviewPost);
  addEv('generate-strategy-btn', 'click', generateStrategy);
  addEv('generate-hashtags-btn', 'click', generateHashtags);

  // Media Mode Tabs (Image / Video / Custom Upload)
  document.querySelectorAll('.media-tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.media-tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentMediaMode = btn.dataset.mediaType || 'image';
      const customUploadBox = $('custom-upload-box');
      const docUploadBox = $('doc-upload-box');

      if (customUploadBox) customUploadBox.classList.add('hidden');
      if (docUploadBox) docUploadBox.classList.add('hidden');

      if (currentMediaMode === 'custom') {
        if (customUploadBox) customUploadBox.classList.remove('hidden');
      } else if (currentMediaMode === 'doc') {
        if (docUploadBox) docUploadBox.classList.remove('hidden');
      }
    });
  });

  // Custom File & Doc Upload Listeners
  const triggerFileBtn = $('trigger-file-btn');
  const customFileInput = $('custom-file-input');
  if (triggerFileBtn && customFileInput) {
    triggerFileBtn.addEventListener('click', () => customFileInput.click());
    customFileInput.addEventListener('change', (e) => {
      if (e.target.files && e.target.files[0]) {
        uploadCustomMediaFile(e.target.files[0]);
      }
    });
  }

  const triggerDocFileBtn = $('trigger-doc-file-btn');
  const docFileInput = $('doc-file-input');
  if (triggerDocFileBtn && docFileInput) {
    triggerDocFileBtn.addEventListener('click', () => docFileInput.click());
    docFileInput.addEventListener('change', (e) => {
      if (e.target.files && e.target.files[0]) {
        uploadDocumentFile(e.target.files[0]);
      }
    });
  }

  const docPanelFileInput = $('doc-panel-file-input');
  if (docPanelFileInput) {
    docPanelFileInput.addEventListener('change', (e) => {
      if (e.target.files && e.target.files[0]) {
        uploadDocumentFile(e.target.files[0]);
      }
    });
  }

  // Live Text Canvas Editor Sync & Regenerate Media Button
  const editableTextEl = $('gen-editable-text');
  if (editableTextEl) {
    editableTextEl.addEventListener('input', (e) => {
      const val = e.target.value;
      if ($('gen-text-content')) $('gen-text-content').textContent = val;
      if ($('gen-chars')) $('gen-chars').textContent = `${val.length} caracteres`;
    });
  }
  // regenerate-media-btn já chama regenerateMediaFromText('image') via onclick (evita disparo duplo)

  if (authed) {
    loadAutoTopics();
    loadDrafts();
    loadScheduledPosts();
    loadBrandDNASettings();
  }
}

async function loadBrandDNASettings() {
  try {
    const { ok, data } = await apiFetch('/api/brand-dna');
    if (ok) {
      if ($('dna-company-name')) $('dna-company-name').value = data.company_name || '';
      if ($('dna-website-url')) $('dna-website-url').value = data.website_url || '';
      if ($('dna-industry')) $('dna-industry').value = data.industry || '';
      if ($('dna-target-audience')) $('dna-target-audience').value = data.target_audience || '';
      if ($('dna-tone-of-voice')) $('dna-tone-of-voice').value = data.tone_of_voice || '';
      if ($('dna-core-services')) $('dna-core-services').value = data.core_services || '';
      if ($('dna-differentials')) $('dna-differentials').value = data.differentials || '';
      if ($('dna-content-pillars')) $('dna-content-pillars').value = data.content_pillars || '';
    }
  } catch (e) {
    console.warn('Falha ao carregar Brand DNA:', e);
  }
}

async function saveBrandDNAAction() {
  const companyName = $('dna-company-name') ? $('dna-company-name').value.trim() : '';
  const websiteUrl = $('dna-website-url') ? $('dna-website-url').value.trim() : '';
  const industry = $('dna-industry') ? $('dna-industry').value.trim() : '';
  const targetAudience = $('dna-target-audience') ? $('dna-target-audience').value.trim() : '';
  const toneOfVoice = $('dna-tone-of-voice') ? $('dna-tone-of-voice').value.trim() : '';
  const coreServices = $('dna-core-services') ? $('dna-core-services').value.trim() : '';
  const differentials = $('dna-differentials') ? $('dna-differentials').value.trim() : '';
  const contentPillars = $('dna-content-pillars') ? $('dna-content-pillars').value.trim() : '';

  try {
    const { ok, data } = await apiFetch('/api/brand-dna', {
      method: 'POST',
      body: JSON.stringify({
        company_name: companyName,
        website_url: websiteUrl,
        industry: industry,
        target_audience: targetAudience,
        tone_of_voice: toneOfVoice,
        core_services: coreServices,
        differentials: differentials,
        content_pillars: contentPillars
      })
    });

    if (ok) {
      showToast('Brand DNA salvo e persistido com sucesso no banco SQLite!', 'success');
    } else {
      showToast('Erro ao salvar Brand DNA', 'error');
    }
  } catch (e) {
    showToast('Erro de rede ao salvar Brand DNA', 'error');
  }
}

window.loadBrandDNASettings = loadBrandDNASettings;
window.saveBrandDNAAction = saveBrandDNAAction;

// ═══════════════════════════════════════════════════════ IA, MODELOS & API KEYS
let aiModelsCatalog = [];
let aiCurrentConfig = {};

function renderAIModelOptions() {
  const hasNvidia = !!aiCurrentConfig.nvidia_key_configured;
  const hasGemini = !!aiCurrentConfig.gemini_key_configured;

  const updateProviderSelect = (selId, isImage) => {
    const sel = $(selId);
    if (!sel) return;
    Array.from(sel.options).forEach(opt => {
      if (opt.value === 'nvidia') {
        opt.disabled = !hasNvidia;
        opt.textContent = (isImage ? 'NVIDIA GenAI (FLUX.2 / FLUX 3)' : 'NVIDIA Build / NIM (Free Endpoints & Economia)') + (hasNvidia ? '' : ' [Desativado — Sem API Key]');
      } else if (opt.value === 'gemini') {
        opt.disabled = !hasGemini;
        opt.textContent = (isImage ? 'Google Gemini Image' : 'Google Gemini') + (hasGemini ? '' : ' [Desativado — Sem API Key]');
      }
    });
    if (sel.value === 'nvidia' && !hasNvidia && hasGemini) sel.value = 'gemini';
    if (sel.value === 'gemini' && !hasGemini && hasNvidia) sel.value = 'nvidia';
  };

  updateProviderSelect('ai-text-provider', false);
  updateProviderSelect('ai-image-provider', true);

  const textProv = $('ai-text-provider')?.value || 'nvidia';
  const imgProv = $('ai-image-provider')?.value || 'nvidia';

  const textModels = aiModelsCatalog.filter(m => m.modality === 'text' && m.provider === textProv);
  const imgModels = aiModelsCatalog.filter(m => m.modality === 'image' && m.provider === imgProv);

  const fillSelect = (elId, list, selectedVal) => {
    const el = $(elId);
    if (!el) return;
    const provEnabled = list.length > 0 && list.some(m => m.enabled !== false);
    el.disabled = !provEnabled;
    el.innerHTML = list.map(m => {
      const enabled = m.enabled !== false;
      const badge = !enabled ? ' [DESATIVADO — Sem API Key]' : (m.free_endpoint ? ' [FREE]' : '');
      return `<option value="${escapeHtml(m.id)}" ${enabled ? '' : 'disabled'}>${escapeHtml(m.label || m.id)}${badge}</option>`;
    }).join('');
    if (selectedVal && list.some(m => m.id === selectedVal && m.enabled !== false)) {
      el.value = selectedVal;
    } else {
      const firstEnabled = list.find(m => m.enabled !== false) || list[0];
      if (firstEnabled) el.value = firstEnabled.id;
    }
  };

  fillSelect('ai-text-model', textModels, aiCurrentConfig.text_model);
  fillSelect('ai-fast-model', textModels, aiCurrentConfig.fast_model);
  fillSelect('ai-image-model', imgModels, aiCurrentConfig.image_model);

  if ($('btn-clear-nv-key')) $('btn-clear-nv-key').disabled = !hasNvidia;
  if ($('btn-clear-gm-key')) $('btn-clear-gm-key').disabled = !hasGemini;
}

async function clearProviderKeyAction(provider) {
  const label = provider === 'nvidia' ? 'NVIDIA' : 'Gemini';
  if (!confirm(`Remover a API Key da ${label} e desativar todos os modelos ${label}?`)) return;
  const payload = {
    sync_env: $('ai-sync-env')?.checked !== false,
    ...(provider === 'nvidia' ? { clear_nvidia_key: true } : { clear_gemini_key: true }),
  };
  try {
    const { ok, data } = await apiFetch('/api/ai/config', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (ok && data.ok) {
      showToast(`Chave ${label} removida e modelos ${label} desativados!`, 'success');
      await loadAIConfig();
    } else {
      showToast(data.detail || `Erro ao desativar ${label}`, 'error');
    }
  } catch (e) {
    showToast(`Erro de rede ao desativar ${label}`, 'error');
  }
}
window.clearProviderKeyAction = clearProviderKeyAction;

async function loadAIConfig() {
  try {
    const { ok, data } = await apiFetch('/api/ai/models');
    if (!ok || !data.ok) {
      showToast('Erro ao carregar catálogo de modelos de IA', 'error');
      return;
    }
    aiModelsCatalog = data.models || [];
    aiCurrentConfig = data.config || {};

    if ($('ai-text-provider')) $('ai-text-provider').value = aiCurrentConfig.text_provider || 'nvidia';
    if ($('ai-image-provider')) $('ai-image-provider').value = aiCurrentConfig.image_provider || 'nvidia';
    if ($('ai-reasoning-effort')) $('ai-reasoning-effort').value = aiCurrentConfig.reasoning_effort || 'medium';
    if ($('ai-enable-thinking')) $('ai-enable-thinking').checked = !!aiCurrentConfig.enable_thinking;
    if ($('ai-fallback-gemini')) $('ai-fallback-gemini').checked = aiCurrentConfig.fallback_to_gemini !== false;

    renderAIModelOptions();

    const nvStatus = $('nv-key-status');
    if (nvStatus) {
      if (aiCurrentConfig.nvidia_key_configured) {
        nvStatus.textContent = `✅ Configurada (${aiCurrentConfig.nvidia_key_masked})`;
        nvStatus.style.color = '#9EFF00';
      } else {
        nvStatus.textContent = '⚠️ Não configurada';
        nvStatus.style.color = '#f59e0b';
      }
    }

    const gmStatus = $('gm-key-status');
    if (gmStatus) {
      if (aiCurrentConfig.gemini_key_configured) {
        gmStatus.textContent = `✅ Configurada (${aiCurrentConfig.gemini_key_masked})`;
        gmStatus.style.color = '#9EFF00';
      } else {
        gmStatus.textContent = '⚠️ Não configurada';
        gmStatus.style.color = '#f59e0b';
      }
    }

    if ($('ai-last-provider')) $('ai-last-provider').textContent = (aiCurrentConfig.last_used_provider || '—').toUpperCase();
    if ($('ai-last-model')) $('ai-last-model').textContent = aiCurrentConfig.last_used_model || '—';
  } catch (e) {
    showToast('Erro de rede ao carregar configurações de IA', 'error');
  }
}

async function saveAIConfigAction() {
  const payload = {
    text_provider: $('ai-text-provider')?.value || 'nvidia',
    text_model: $('ai-text-model')?.value || '',
    fast_model: $('ai-fast-model')?.value || '',
    image_provider: $('ai-image-provider')?.value || 'nvidia',
    image_model: $('ai-image-model')?.value || '',
    reasoning_effort: $('ai-reasoning-effort')?.value || 'medium',
    enable_thinking: $('ai-enable-thinking')?.checked || false,
    fallback_to_gemini: $('ai-fallback-gemini')?.checked !== false,
    sync_env: $('ai-sync-env')?.checked !== false,
  };

  const nvInput = $('ai-nvidia-key')?.value.trim();
  const gmInput = $('ai-gemini-key')?.value.trim();
  if (nvInput) payload.nvidia_api_key = nvInput;
  if (gmInput) payload.gemini_api_key = gmInput;

  try {
    const { ok, data } = await apiFetch('/api/ai/config', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (ok && data.ok) {
      if ($('ai-nvidia-key')) $('ai-nvidia-key').value = '';
      if ($('ai-gemini-key')) $('ai-gemini-key').value = '';
      showToast(data.message || 'Modelos e API Keys atualizados com sucesso!', 'success');
      await loadAIConfig();
    } else {
      showToast(data.detail || 'Erro ao salvar configuração de IA', 'error');
    }
  } catch (e) {
    showToast('Erro de rede ao salvar configuração de IA', 'error');
  }
}

async function testAIModelAction(kind = 'text') {
  const resultEl = $('ai-test-result');
  const modelId = kind === 'image' ? $('ai-image-model')?.value : $('ai-text-model')?.value;
  const provider = kind === 'image' ? $('ai-image-provider')?.value : $('ai-text-provider')?.value;
  const keyOverride = provider === 'nvidia' ? $('ai-nvidia-key')?.value.trim() : $('ai-gemini-key')?.value.trim();

  if (!modelId) {
    showToast('Selecione um modelo para testar', 'warning');
    return;
  }

  if (resultEl) {
    resultEl.style.color = '#00E5FF';
    resultEl.textContent = `⏳ Testando ${modelId}...`;
  }

  try {
    const { ok, data } = await apiFetch('/api/ai/test', {
      method: 'POST',
      body: JSON.stringify({ model_id: modelId, api_key: keyOverride || null }),
    });
    if (ok && data.ok) {
      if (resultEl) {
        resultEl.style.color = '#9EFF00';
        resultEl.textContent = `✅ ${data.model} respondeu em ${data.latency_ms}ms — ${data.preview}`;
      }
      showToast(`Modelo ${data.model} validado (${data.latency_ms}ms)!`, 'success');
    } else {
      if (resultEl) {
        resultEl.style.color = '#f87171';
        resultEl.textContent = `❌ Falha em ${modelId}: ${data.error || data.detail || 'Erro desconhecido'}`;
      }
      showToast('Falha no teste do modelo', 'error');
    }
  } catch (e) {
    if (resultEl) {
      resultEl.style.color = '#f87171';
      resultEl.textContent = `❌ Erro de rede ao testar ${modelId}`;
    }
  }
}

window.loadAIConfig = loadAIConfig;
window.renderAIModelOptions = renderAIModelOptions;
window.saveAIConfigAction = saveAIConfigAction;
window.testAIModelAction = testAIModelAction;

// ═══════════════════════════════════════════════════════ LINKEDIN ADMIN CONFIG
async function loadLinkedInConfig() {
  try {
    const { ok, data } = await apiFetch('/api/linkedin/config');
    if (!ok || !data.ok) return;
    const cfg = data.config || {};
    if ($('li-client-id')) $('li-client-id').value = cfg.client_id || '';
    if ($('li-org-id')) $('li-org-id').value = cfg.org_id || '';
    if ($('li-person-urn')) $('li-person-urn').value = cfg.person_urn || '';
    if ($('li-api-version')) $('li-api-version').value = cfg.api_version || '202604';
    if ($('li-redirect-uri') && data.oauth_redirect_uri) $('li-redirect-uri').textContent = data.oauth_redirect_uri;
    if ($('li-oauth-btn') && data.oauth_authorize_url) $('li-oauth-btn').href = data.oauth_authorize_url;

    const setStatus = (elId, configured, masked) => {
      const el = $(elId);
      if (!el) return;
      el.textContent = configured ? `✅ ${masked}` : '⚠️ Não configurado';
      el.style.color = configured ? '#9EFF00' : '#f59e0b';
    };
    setStatus('li-secret-status', cfg.client_secret_configured, cfg.client_secret_masked);
    setStatus('li-access-status', cfg.access_token_configured, cfg.access_token_masked);
    setStatus('li-refresh-status', cfg.refresh_token_configured, cfg.refresh_token_masked);
  } catch (e) {
    showToast('Erro ao carregar configurações do LinkedIn', 'error');
  }
}

async function saveLinkedInConfigAction() {
  const payload = {
    client_id: $('li-client-id')?.value.trim() || undefined,
    org_id: $('li-org-id')?.value.trim() || undefined,
    person_urn: $('li-person-urn')?.value.trim() || undefined,
    api_version: $('li-api-version')?.value.trim() || undefined,
    sync_env: true,
  };
  const secret = $('li-client-secret')?.value.trim();
  const access = $('li-access-token')?.value.trim();
  const refresh = $('li-refresh-token')?.value.trim();
  if (secret) payload.client_secret = secret;
  if (access) payload.access_token = access;
  if (refresh) payload.refresh_token = refresh;

  try {
    const { ok, data } = await apiFetch('/api/linkedin/config', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (ok && data.ok) {
      if ($('li-client-secret')) $('li-client-secret').value = '';
      if ($('li-access-token')) $('li-access-token').value = '';
      if ($('li-refresh-token')) $('li-refresh-token').value = '';
      showToast(data.message || 'Configurações do LinkedIn salvas!', 'success');
      await loadLinkedInConfig();
      await testLinkedInAction();
    } else {
      showToast(data.detail || 'Erro ao salvar configurações do LinkedIn', 'error');
    }
  } catch (e) {
    showToast('Erro de rede ao salvar LinkedIn', 'error');
  }
}

async function testLinkedInAction() {
  const badge = $('li-conn-badge');
  const out = $('li-test-result');
  if (out) { out.style.color = '#00E5FF'; out.textContent = '⏳ Testando conexão com a API do LinkedIn...'; }
  try {
    const { ok, data } = await apiFetch('/api/linkedin/test', { method: 'POST' });
    if (ok && data.connected) {
      if (badge) { badge.textContent = '✅ Conectado'; badge.style.color = '#9EFF00'; }
      if (out) {
        out.style.color = '#9EFF00';
        out.textContent = `✅ Conectado! Org: ${data.org_name || 'VisionAI'} | Perfil: ${data.person_name || '—'} | Seguidores: ${data.followers} | API v${data.api_version}`;
      }
    } else {
      if (badge) { badge.textContent = '❌ Desconectado / Expirado'; badge.style.color = '#f87171'; }
      if (out) {
        out.style.color = '#f87171';
        out.textContent = `❌ Falha na conexão: ${data.error || data.detail || 'Token inválido ou expirado'}`;
      }
    }
  } catch (e) {
    if (out) { out.style.color = '#f87171'; out.textContent = '❌ Erro de rede ao testar LinkedIn'; }
  }
}

async function refreshLinkedInTokenAction() {
  const out = $('li-test-result');
  if (out) { out.style.color = '#00E5FF'; out.textContent = '🔄 Renovando Access Token via Refresh Token...'; }
  try {
    const { ok, data } = await apiFetch('/api/linkedin/refresh-token', { method: 'POST' });
    if (ok && data.ok) {
      showToast('Access Token do LinkedIn renovado com sucesso!', 'success');
      await loadLinkedInConfig();
      await testLinkedInAction();
    } else {
      if (out) { out.style.color = '#f87171'; out.textContent = `❌ Não foi possível renovar: ${data.error || 'Erro desconhecido'}`; }
      showToast('Falha ao renovar token — verifique Client Secret/Refresh Token ou use OAuth', 'error');
    }
  } catch (e) {
    showToast('Erro de rede ao renovar token do LinkedIn', 'error');
  }
}

window.loadLinkedInConfig = loadLinkedInConfig;
window.saveLinkedInConfigAction = saveLinkedInConfigAction;
window.testLinkedInAction = testLinkedInAction;
window.refreshLinkedInTokenAction = refreshLinkedInTokenAction;

// ═══════════════════════════════════════════════════════ LINKEDIN PERFIL PESSOAL
async function loadLinkedInPersonalConfig() {
  const { ok, data } = await apiFetch('/api/linkedin/personal/config');
  if (!ok || !data?.ok) return;
  const cfg = data.config || {};
  if ($('lip-client-id')) $('lip-client-id').value = cfg.client_id || '';
  if ($('lip-redirect-uri') && data.oauth_redirect_uri) $('lip-redirect-uri').textContent = data.oauth_redirect_uri;
  if ($('lip-oauth-btn') && data.oauth_authorize_url) $('lip-oauth-btn').href = data.oauth_authorize_url;
  const setSt = (id, on, masked) => {
    const el = $(id);
    if (!el) return;
    el.textContent = on ? `✅ ${masked}` : '⚠️ Não configurado';
    el.style.color = on ? '#9EFF00' : '#f59e0b';
  };
  setSt('lip-secret-status', cfg.client_secret_configured, cfg.client_secret_masked);
  setSt('lip-access-status', cfg.access_token_configured, cfg.access_token_masked);
  const pill = $('lip-status-pill');
  if (pill) {
    pill.textContent = cfg.access_token_configured ? '✅ Conectado' : 'Não conectado';
    pill.style.color = cfg.access_token_configured ? '#9EFF00' : '#94a3b8';
  }
  if ($('lip-person-info')) $('lip-person-info').textContent = cfg.person_urn || '—';
}

async function saveLinkedInPersonalConfigAction() {
  const payload = {};
  const cid = $('lip-client-id')?.value.trim();
  const sec = $('lip-client-secret')?.value.trim();
  if (cid) payload.client_id = cid;
  if (sec) payload.client_secret = sec;
  const { ok, data } = await apiFetch('/api/linkedin/personal/config', { method: 'POST', body: JSON.stringify(payload) });
  if (ok && data?.ok) {
    if ($('lip-client-secret')) $('lip-client-secret').value = '';
    showToast('Credenciais do perfil pessoal salvas! Agora clique em "Conectar Perfil Pessoal (OAuth)".', 'success');
    loadLinkedInPersonalConfig();
  } else {
    showToast('Erro ao salvar credenciais do perfil pessoal.', 'error');
  }
}

async function testLinkedInPersonalAction() {
  const out = $('lip-test-result');
  if (out) { out.style.color = '#00E5FF'; out.textContent = '⏳ Testando conexão do perfil pessoal...'; }
  const { ok, data } = await apiFetch('/api/linkedin/personal/test', { method: 'POST' });
  if (ok && data?.connected) {
    if (out) { out.style.color = '#9EFF00'; out.textContent = `✅ Conectado como ${data.person_name || '—'} (${data.email || ''}) · ${data.person_urn}`; }
    loadLinkedInPersonalConfig();
  } else {
    if (out) { out.style.color = '#f87171'; out.textContent = `❌ ${data?.error || 'Falha na conexão'}`; }
  }
}

window.loadLinkedInPersonalConfig = loadLinkedInPersonalConfig;
window.saveLinkedInPersonalConfigAction = saveLinkedInPersonalConfigAction;
window.testLinkedInPersonalAction = testLinkedInPersonalAction;

// ═══════════════════════════════════════════════════════ MARKETING ATIVO (WEEKLY PACK)
let cachedWeeklyPack = [];

function renderWeeklyPackItems(items) {
  const container = $('weekly-pack-container');
  if (!container || !Array.isArray(items) || !items.length) return;
  container.innerHTML = items.map((item, idx) => `
    <div class="card mb-3" style="background:rgba(15,23,42,0.85); border-left:4px solid #9EFF00;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
        <div>
          <span class="chip-badge" style="background:rgba(21,128,61,0.2); color:#9EFF00; padding:3px 10px; border-radius:10px; font-size:11px; font-weight:700;">${escapeHtml(item.day_label)} · ${escapeHtml(item.mix_label)}</span>
          <span class="chip-badge" style="background:rgba(255,255,255,0.08); color:#e2e8f0; padding:3px 10px; border-radius:10px; font-size:11px; font-weight:700; margin-left:6px;">Nota: ${item.quality_score}/10</span>
          ${item.draft_id ? `<span class="chip-badge" style="background:rgba(59,130,246,0.18); color:#93c5fd; padding:3px 9px; border-radius:10px; font-size:11px; margin-left:6px;">Salvo nos Rascunhos</span>` : ''}
        </div>
        <div style="display:flex; gap:8px;">
          <button class="btn-secondary btn-sm" onclick="editWeeklyPackItem(${idx})">✏️ Abrir no Estúdio</button>
          <button class="btn-primary btn-sm" onclick="approveAndScheduleWeeklyItem(${idx})">📅 Aprovar e Agendar</button>
        </div>
      </div>
      <div style="font-size:13px; white-space:pre-wrap; color:#e2e8f0; background:rgba(2,6,23,0.6); padding:12px; border-radius:8px; line-height:1.55;">${escapeHtml(item.content)}</div>
    </div>
  `).join('');
}

function restoreCachedWeeklyPack() {
  if (cachedWeeklyPack.length) {
    renderWeeklyPackItems(cachedWeeklyPack);
    return;
  }
  try {
    const raw = localStorage.getItem('visionai_last_weekly_pack');
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length) {
        cachedWeeklyPack = parsed;
        renderWeeklyPackItems(cachedWeeklyPack);
      }
    }
  } catch (e) {}
}

async function generateWeeklyPackAction() {
  const btn = $('btn-generate-weekly-pack');
  const container = $('weekly-pack-container');
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Gerando 3 posts em paralelo + Quality Gate (~8s)...'; }
  if (container) container.innerHTML = '<div class="empty-state"><p class="chip-loading">✦ Montando semana editorial 70/20/10 em paralelo com revisão automática de qualidade...</p></div>';

  try {
    const { ok, data } = await apiFetch('/api/ai/weekly-pack?posts_count=3', { method: 'POST' });
    if (btn) { btn.disabled = false; btn.textContent = '⚡ Gerar Semana Editorial (3 Posts)'; }
    if (!ok || !data.items || !data.items.length) {
      if (container) container.innerHTML = '<div class="empty-state"><p>Não foi possível gerar o pacote semanal. Verifique a chave de IA em Config IA &amp; APIs.</p></div>';
      return;
    }
    cachedWeeklyPack = data.items;
    try { localStorage.setItem('visionai_last_weekly_pack', JSON.stringify(cachedWeeklyPack)); } catch (e) {}
    renderWeeklyPackItems(cachedWeeklyPack);
    if (container) container.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    if (typeof loadDrafts === 'function') loadDrafts();
    showToast(`Semana editorial gerada (${cachedWeeklyPack.length} posts salvos nos Rascunhos)!`, 'success');
  } catch (e) {
    if (btn) { btn.disabled = false; btn.textContent = '⚡ Gerar Semana Editorial (3 Posts)'; }
    showToast('Erro de rede ao gerar semana editorial', 'error');
  }
}

async function approveAndScheduleWeeklyItem(idx) {
  const item = cachedWeeklyPack[idx];
  if (!item) return;
  const { ok } = await apiFetch('/api/posts/schedule', {
    method: 'POST',
    body: JSON.stringify({
      topic: item.topic,
      text: item.content,
      scheduled_at: item.suggested_datetime,
      media_type: 'image',
    }),
  });
  if (ok) {
    showToast(`Post de ${item.day_label} aprovado e agendado!`, 'success');
    loadScheduledPosts();
  } else {
    showToast('Erro ao agendar post da semana', 'error');
  }
}

function editWeeklyPackItem(idx) {
  const item = cachedWeeklyPack[idx];
  if (!item) return;
  loadPostIntoStudioCanvas({
    topic: item.topic || '',
    content: item.content || '',
    image_base64: '',
    autoGenerateImage: true,
  });
  showToast('Post da semana carregado no Estúdio — gerando foto FLUX automaticamente no Live Canvas...', 'info');
}

window.generateWeeklyPackAction = generateWeeklyPackAction;
window.approveAndScheduleWeeklyItem = approveAndScheduleWeeklyItem;
window.editWeeklyPackItem = editWeeklyPackItem;

// ═══════════════════════════════════════════════════════ GROWTH AGENT MONITOR
let cachedAgentActions = [];

function renderGrowthAgentReport(report) {
  const body = $('agent-audit-body');
  const badge = $('agent-health-badge');
  const meta = $('agent-model-meta');
  if (!body) return;

  if (!report) {
    if (badge) badge.textContent = 'Pronto para 1ª auditoria';
    body.innerHTML = '<div class="empty-state" style="padding:18px;"><p style="margin:0;">Nenhuma auditoria registrada ainda. Clique em <b>"⚡ Executar Auditoria Agora"</b> (ou aguarde o ciclo diário automático).</p></div>';
    return;
  }

  const score = Number(report.health_score || 0);
  if (badge) {
    badge.textContent = `Saúde Editorial: ${score}/100`;
    badge.style.color = score >= 75 ? '#9EFF00' : score >= 50 ? '#fbbf24' : '#f87171';
    badge.style.background = score >= 75 ? 'rgba(21,128,61,0.25)' : score >= 50 ? 'rgba(245,158,11,0.2)' : 'rgba(239,68,68,0.2)';
  }
  if (meta) {
    const dt = report.created_at ? new Date(report.created_at).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';
    meta.textContent = dt ? `Última auditoria: ${dt}` : 'Monitoramento diário ativo';
  }

  const diagnosis = Array.isArray(report.diagnosis) ? report.diagnosis : [];
  const actions = Array.isArray(report.actions) ? report.actions : [];
  cachedAgentActions = actions;

  const diagHtml = diagnosis.map(d => {
    const sev = (d.severity || 'media').toLowerCase();
    const color = sev === 'alta' ? '#f87171' : sev === 'baixa' ? '#9EFF00' : '#fbbf24';
    return `
      <div style="padding:8px 12px; border-radius:8px; background:rgba(2,6,23,0.55); border-left:3px solid ${color}; font-size:12.5px; color:#e2e8f0;">
        <strong style="color:${color}; text-transform:uppercase; font-size:10.5px; letter-spacing:0.4px;">${escapeHtml(d.area || 'Análise')} · ${escapeHtml(sev)}</strong>
        <div style="margin-top:3px; line-height:1.45;">${escapeHtml(d.finding || '')}</div>
      </div>`;
  }).join('');

  const actionsHtml = actions.map((a, idx) => {
    const pri = (a.priority || 'media').toLowerCase();
    const priColor = pri === 'alta' ? '#9EFF00' : '#93c5fd';
    return `
      <div style="padding:12px; border-radius:8px; background:rgba(15,23,42,0.85); border:1px solid rgba(148,163,184,0.16); display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:10px;">
        <div style="flex:1; min-width:220px;">
          <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap; margin-bottom:4px;">
            <span style="font-size:10px; font-weight:700; text-transform:uppercase; color:${priColor}; background:rgba(158,255,0,0.12); padding:2px 7px; border-radius:8px;">${escapeHtml(a.category || 'marketing')} · ${escapeHtml(pri)}</span>
            <strong style="font-size:13px; color:#f8fafc;">${escapeHtml(a.title || '')}</strong>
          </div>
          <div style="font-size:12px; color:#94a3b8; line-height:1.45;">${escapeHtml(a.rationale || '')}</div>
        </div>
        <button class="btn-primary btn-sm" id="btn-agent-act-${idx}" onclick="executeGrowthAgentAction(${idx})">
          ✦ ${escapeHtml(a.cta_label || 'Gerar Post Corretivo')}
        </button>
      </div>`;
  }).join('');

  body.innerHTML = `
    <div style="font-size:13.5px; color:#e2e8f0; line-height:1.55; background:rgba(2,6,23,0.45); padding:12px 14px; border-radius:8px; margin-bottom:12px;">
      ${renderMarkdownLite(report.summary || '')}
    </div>
    ${diagHtml ? `<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:8px; margin-bottom:14px;">${diagHtml}</div>` : ''}
    ${actionsHtml ? `<div style="font-size:11.5px; text-transform:uppercase; letter-spacing:0.6px; color:#94a3b8; font-weight:700; margin-bottom:8px;">Ações Recomendadas (1 Clique · Aprovação Humana)</div><div style="display:flex; flex-direction:column; gap:8px;">${actionsHtml}</div>` : ''}
  `;
}

async function loadGrowthAgentAudits() {
  const { ok, data } = await apiFetch('/api/agent/audits?limit=5');
  if (!ok) return;
  renderGrowthAgentReport(data.latest || null);
}

async function runGrowthAgentAudit() {
  const btn = $('btn-run-agent-audit');
  const body = $('agent-audit-body');
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Auditando métricas + posts...'; }
  if (body) body.innerHTML = '<div class="empty-state" style="padding:18px;"><p class="chip-loading">🤖 Agente Monitor analisando Dashboard, 7 posts publicados e pipeline com skills VisionAI...</p></div>';
  try {
    const { ok, data } = await apiFetch('/api/agent/run', { method: 'POST' });
    if (btn) { btn.disabled = false; btn.textContent = '⚡ Executar Auditoria Agora'; }
    if (ok && data?.ok) {
      renderGrowthAgentReport(data);
      showToast(`Auditoria concluída (Saúde: ${data.health_score}/100)!`, 'success');
    } else {
      showToast('Erro ao executar auditoria do agente.', 'error');
    }
  } catch (e) {
    if (btn) { btn.disabled = false; btn.textContent = '⚡ Executar Auditoria Agora'; }
    showToast('Erro de rede ao acionar Agente Monitor.', 'error');
  }
}

async function executeGrowthAgentAction(idx) {
  const action = cachedAgentActions[idx];
  if (!action) return;
  const btn = $(`btn-agent-act-${idx}`);
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Gerando rascunho...'; }
  try {
    const { ok, data } = await apiFetch('/api/agent/execute-action', {
      method: 'POST',
      body: JSON.stringify({
        title: action.title || '',
        topic: action.suggested_topic || action.title || '',
        objective: action.suggested_objective || 'engenharia_campo',
      }),
    });
    if (btn) { btn.disabled = false; btn.textContent = `✦ ${action.cta_label || 'Gerar Post Corretivo'}`; }
    if (ok && data?.content) {
      if (typeof loadDrafts === 'function') loadDrafts();
      loadPostIntoStudioCanvas({
        topic: action.suggested_topic || action.title || '',
        content: data.content || '',
        image_base64: data.image_base64 || '',
        image_mime: data.image_mime || 'image/jpeg',
        media_type: data.media_type || 'image',
        autoGenerateImage: !data.image_base64,
      });
      showToast('Post corretivo gerado e salvo nos Rascunhos — gerando foto FLUX no Live Canvas!', 'success');
    } else {
      showToast('Não foi possível gerar o post corretivo.', 'error');
    }
  } catch (e) {
    if (btn) { btn.disabled = false; btn.textContent = `✦ ${action.cta_label || 'Gerar Post Corretivo'}`; }
    showToast('Erro de rede ao executar ação do agente.', 'error');
  }
}

window.loadGrowthAgentAudits = loadGrowthAgentAudits;
window.runGrowthAgentAudit = runGrowthAgentAudit;
window.executeGrowthAgentAction = executeGrowthAgentAction;

// ═══════════════════════════════════════════════════════ COMMENTS INBOX, GOVERNANCE & TELEGRAM
async function togglePostComments(urn, idx) {
  const box = $(`comments-box-${idx}`);
  if (!box) return;
  if (!box.classList.contains('hidden')) {
    box.classList.add('hidden');
    return;
  }
  box.classList.remove('hidden');
  box.innerHTML = '<div style="font-size:12px; color:#94a3b8;">Carregando comentários do LinkedIn...</div>';

  const { ok, data } = await apiFetch(`/api/posts/comments?post_urn=${encodeURIComponent(urn)}`);
  const comments = (ok && data?.comments) ? data.comments : [];
  const isRev = currentUserRole === 'reviewer';

  let listHtml = comments.length
    ? comments.map((c, cidx) => `
        <div style="padding:8px; border-bottom:1px solid rgba(148,163,184,0.12); font-size:12.5px; color:#e2e8f0;">
          <div style="color:#94a3b8; font-size:11px; margin-bottom:3px;">${c.created_at ? new Date(c.created_at).toLocaleString('pt-BR') : 'Comentário'}</div>
          <div>${escapeHtml(c.text || '')}</div>
          ${!isRev ? `<button class="btn-mini mt-1" onclick="suggestCommentReplyAction(${idx}, ${cidx})">✦ Sugerir Resposta IA</button>` : ''}
        </div>
      `).join('')
    : '<div style="font-size:12px; color:#94a3b8; margin-bottom:8px;">Nenhum comentário ainda neste post.</div>';

  window[`_comments_${idx}`] = comments;

  const replyForm = !isRev ? `
    <div style="margin-top:8px; display:flex; flex-direction:column; gap:6px;">
      <textarea id="reply-input-${idx}" class="textarea" rows="2" placeholder="Escreva uma resposta como VisionAI ou Hugo Marques (ou clique em Sugerir Resposta IA)..."></textarea>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button class="btn-mini primary" onclick="sendCommentReplyAction('${escapeHtml(urn)}', ${idx}, false, true)">🏢 Responder como VisionAI</button>
        <button class="btn-mini" style="border-color:#a78bfa; color:#c4b5fd;" onclick="sendCommentReplyAction('${escapeHtml(urn)}', ${idx}, false, false)">👤 Comentar como Hugo Marques</button>
        <button class="btn-mini" onclick="sendCommentReplyAction('${escapeHtml(urn)}', ${idx}, true, true)">📤 Enviar p/ Aprovação (Telegram)</button>
      </div>
    </div>` : '';

  box.innerHTML = listHtml + replyForm;
}

async function suggestCommentReplyAction(postIdx, commentIdx) {
  const post = (window._cachedPublishedPosts || [])[postIdx] || {};
  const comment = (window[`_comments_${postIdx}`] || [])[commentIdx] || {};
  const input = $(`reply-input-${postIdx}`);
  if (input) input.value = 'Gerando sugestão técnica com IA...';
  const { ok, data } = await apiFetch('/api/posts/comments/suggest-reply', {
    method: 'POST',
    body: JSON.stringify({ post_text: post.text || '', comment_text: comment.text || '' }),
  });
  if (ok && data?.suggested_reply && input) {
    input.value = data.suggested_reply;
    showToast('Sugestão de resposta pronta para revisão!', 'success');
  } else if (input) {
    input.value = '';
    showToast('Não foi possível gerar sugestão de resposta.', 'error');
  }
}

async function sendCommentReplyAction(urn, idx, enqueueOnly, asOrg = true) {
  const input = $(`reply-input-${idx}`);
  const replyText = input ? input.value.trim() : '';
  if (!replyText) { showToast('Escreva a resposta antes de enviar.', 'warning'); return; }
  const { ok, data } = await apiFetch('/api/posts/comments/reply', {
    method: 'POST',
    body: JSON.stringify({ post_urn: urn, reply_text: replyText, as_org: Boolean(asOrg), enqueue_only: Boolean(enqueueOnly) }),
  });
  if (ok && data?.ok) {
    if (input) input.value = '';
    showToast(
      enqueueOnly
        ? 'Resposta enviada para Fila de Governança / Telegram!'
        : (asOrg ? 'Resposta publicada como VisionAI!' : 'Comentário publicado como Hugo Marques!'),
      'success'
    );
    if (enqueueOnly) loadGovernanceQueue();
  } else {
    showToast('Erro ao enviar resposta.', 'error');
  }
}

async function loadGovernanceQueue() {
  const listEl = $('governance-queue-list');
  const badge = $('gov-pending-badge');
  if (!listEl) return;
  const { ok, data } = await apiFetch('/api/governance/queue?limit=25');
  if (!ok) return;
  const items = data.items || [];
  if (badge) badge.textContent = String(data.pending_count || 0);
  if (!items.length) {
    listEl.innerHTML = `
      <div class="empty-state-enhanced">
        <div class="empty-icon-large">🛡️</div>
        <h3>Fila de governança vazia</h3>
        <p>Não há itens aguardando aprovação. Quando houver, você poderá revisar e decidir aqui ou pelo Telegram.</p>
        <div class="empty-actions">
          <button class="btn-secondary" id="refresh-governance-empty">🔄 Atualizar Fila</button>
        </div>
      </div>
    `;
    return;
  }
  const isRev = currentUserRole === 'reviewer';
  listEl.innerHTML = items.map(it => {
    const st = (it.status || 'pending').toLowerCase();
    const color = st === 'published' ? '#9EFF00' : st === 'pending' ? '#38bdf8' : st === 'approved' ? '#a78bfa' : '#f87171';
    const targetLbl = it.item_type === 'post_member' ? '👤 Hugo Marques' : it.item_type === 'comment_reply' ? '💬 Comentário' : '🏢 VisionAI';
    const mediaLbl = it.has_media ? (it.media_type === 'video' ? '🎥 MP4' : '🖼️ FLUX') : '📝 Texto';
    return `
      <div class="draft-card" style="border-left:3px solid ${color};">
        <div class="draft-header">
          <span class="draft-topic">
            <span style="font-size:10px; background:rgba(255,255,255,0.08); color:${color}; padding:2px 7px; border-radius:8px; margin-right:6px; font-weight:700; text-transform:uppercase;">${escapeHtml(st)}</span>
            ${escapeHtml(targetLbl)} · ${escapeHtml(mediaLbl)} · ${escapeHtml(it.title || '')}
          </span>
          <span class="draft-date">${it.decided_by ? `via ${escapeHtml(it.decided_by)}` : (it.created_at ? new Date(it.created_at).toLocaleDateString('pt-BR') : '')}</span>
        </div>
        <div class="draft-snippet">${escapeHtml((it.content || '').substring(0, 200))}${(it.content || '').length > 200 ? '...' : ''}</div>
        ${st === 'pending' && !isRev ? `
          <div class="draft-actions">
            <button class="btn-mini primary" onclick="decideGovernanceItem(${Number(it.id)}, 'publish')">✅ Aprovar e Publicar</button>
            <button class="btn-mini" onclick="decideGovernanceItem(${Number(it.id)}, 'schedule')">📅 Agendar (09h)</button>
            <button class="btn-mini danger" onclick="decideGovernanceItem(${Number(it.id)}, 'reject')">❌ Rejeitar</button>
          </div>` : ''}
      </div>`;
  }).join('');
}

async function decideGovernanceItem(id, action) {
  if (action === 'publish' && !confirm('Confirmar aprovação e publicação imediata no LinkedIn?')) return;
  const { ok, data } = await apiFetch(`/api/governance/queue/${id}/decide`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  });
  if (ok && data?.ok) {
    showToast(`Decisão registrada (${data.status})!`, 'success');
    loadGovernanceQueue();
    if (action === 'publish') loadPublishedPosts();
  } else {
    showToast(`Falha na decisão: ${data?.error || 'erro'}`, 'error');
  }
}

async function sendStudioPostToApproval() {
  const editable = $('gen-editable-text') ? $('gen-editable-text').value.trim() : '';
  const content = editable || ($('gen-text-content') ? $('gen-text-content').textContent.trim() : '');
  const topic = $('gen-topic') ? $('gen-topic').value.trim() : '';
  const publishTarget = $('gen-publish-target') ? $('gen-publish-target').value : 'organization';
  if (!content) { showToast('Gere ou escreva um post antes de enviar para aprovação.', 'warning'); return; }
  const { ok, data } = await apiFetch('/api/governance/queue', {
    method: 'POST',
    body: JSON.stringify({
      item_type: publishTarget === 'member' ? 'post_member' : 'post_org',
      title: topic || content.split('\n')[0].substring(0, 80),
      content,
      media_type: currentGeneratedMediaType || 'image',
      image_base64: currentGeneratedImageBase64 || '',
      image_mime: currentGeneratedImageMime || 'image/jpeg',
      source: 'studio',
      notify_telegram: true,
    }),
  });
  if (ok && data?.ok) {
    showToast(data.telegram_notified ? 'Enviado para Fila de Governança e Telegram!' : 'Salvo na Fila de Governança (configure o Telegram em Admin & APIs para receber no celular).', 'success');
    loadGovernanceQueue();
  } else {
    showToast('Erro ao enviar para fila de governança.', 'error');
  }
}

async function sendManualPostToApproval() {
  const content = $('post-text') ? $('post-text').value.trim() : '';
  if (!content) { showToast('Escreva o post antes de enviar para aprovação.', 'warning'); return; }
  const target = $('post-target') ? $('post-target').value : 'organization';
  const { ok, data } = await apiFetch('/api/governance/queue', {
    method: 'POST',
    body: JSON.stringify({
      item_type: target === 'member' ? 'post_member' : 'post_org',
      title: content.split('\n')[0].substring(0, 80),
      content,
      media_type: currentGeneratedImageBase64 ? (currentGeneratedMediaType || 'image') : 'none',
      image_base64: currentGeneratedImageBase64 || '',
      image_mime: currentGeneratedImageMime || 'image/jpeg',
      source: 'manual',
      notify_telegram: true,
    }),
  });
  if (ok && data?.ok) {
    showToast(data.telegram_notified ? 'Enviado para aprovação no Telegram + Fila!' : 'Adicionado à Fila de Governança!', 'success');
    loadGovernanceQueue();
  } else {
    showToast('Erro ao enviar para fila de governança.', 'error');
  }
}

async function loadTelegramConfig() {
  const { ok, data } = await apiFetch('/api/telegram/config');
  if (!ok || !data?.config) return;
  const c = data.config;
  if ($('tg-chat-id')) $('tg-chat-id').value = c.chat_id || '';
  if ($('tg-enabled')) $('tg-enabled').checked = Boolean(c.enabled);
  if ($('tg-auto-audits')) $('tg-auto-audits').checked = Boolean(c.auto_notify_audits);
  if ($('tg-auto-drafts')) $('tg-auto-drafts').checked = Boolean(c.auto_notify_drafts);
  if ($('tg-token-status')) $('tg-token-status').textContent = c.bot_token_configured ? `Configurado (${c.bot_token_masked})` : 'Não configurado';
  if ($('tg-status-pill')) {
    $('tg-status-pill').textContent = c.configured ? '✅ Conectado' : 'Não configurado';
    $('tg-status-pill').style.color = c.configured ? '#9EFF00' : '#94a3b8';
  }
}

async function saveTelegramConfigAction() {
  const payload = {
    chat_id: $('tg-chat-id')?.value.trim() || '',
    enabled: $('tg-enabled')?.checked,
    auto_notify_audits: $('tg-auto-audits')?.checked,
    auto_notify_drafts: $('tg-auto-drafts')?.checked,
  };
  const tok = $('tg-bot-token')?.value.trim();
  if (tok) payload.bot_token = tok;
  const { ok } = await apiFetch('/api/telegram/config', { method: 'POST', body: JSON.stringify(payload) });
  if (ok) {
    if ($('tg-bot-token')) $('tg-bot-token').value = '';
    showToast('Configuração do Telegram salva com segurança!', 'success');
    loadTelegramConfig();
  } else {
    showToast('Erro ao salvar configuração do Telegram.', 'error');
  }
}

async function testTelegramAction() {
  const resEl = $('tg-test-result');
  if (resEl) resEl.textContent = 'Enviando mensagem de teste...';
  const { ok, data } = await apiFetch('/api/telegram/test', { method: 'POST' });
  if (ok && data?.ok) {
    if (resEl) resEl.innerHTML = '<span style="color:#9EFF00;">✅ Mensagem entregue no seu Telegram!</span>';
  } else {
    if (resEl) resEl.innerHTML = `<span style="color:#f87171;">❌ Falha: ${escapeHtml(data?.error || 'verifique Bot Token e Chat ID')}</span>`;
  }
}

async function registerTelegramWebhookAction() {
  const resEl = $('tg-test-result');
  if (resEl) resEl.textContent = 'Registrando webhook seguro...';
  const { ok, data } = await apiFetch('/api/telegram/register-webhook', { method: 'POST' });
  if (ok && data?.ok) {
    if (resEl) resEl.innerHTML = `<span style="color:#9EFF00;">✅ Webhook registrado: <code>${escapeHtml(data.webhook_url || '')}</code></span>`;
  } else {
    if (resEl) resEl.innerHTML = `<span style="color:#f87171;">❌ Erro ao registrar webhook: ${escapeHtml(data?.error || '')}</span>`;
  }
}

window.togglePostComments = togglePostComments;
window.suggestCommentReplyAction = suggestCommentReplyAction;
window.sendCommentReplyAction = sendCommentReplyAction;
window.loadGovernanceQueue = loadGovernanceQueue;
window.decideGovernanceItem = decideGovernanceItem;
window.sendStudioPostToApproval = sendStudioPostToApproval;
window.sendManualPostToApproval = sendManualPostToApproval;
window.loadTelegramConfig = loadTelegramConfig;
window.saveTelegramConfigAction = saveTelegramConfigAction;
window.testTelegramAction = testTelegramAction;
window.registerTelegramWebhookAction = registerTelegramWebhookAction;
