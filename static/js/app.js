/**
 * static/js/app.js
 * VoiceIQ frontend — WebSocket real-time client + REST API interactions
 */

// ── State ─────────────────────────────────────────────────────────────────────
const state = {
  sessionId:   crypto.randomUUID(),
  docId:       null,
  callSid:     null,
  ws:          null,
  wsReady:     false,
  currentQaEl: null,      // live streaming answer element
  counts: { answered: 0, cached: 0, unanswered: 0 },
  summaryData: { answered: [], cached: [], unanswered: [], all: [] },
};

// ── DOM refs ──────────────────────────────────────────────────────────────────
const $ = id => document.getElementById(id);

const dom = {
  // sidebar
  fileInput:       $('fileInput'),
  uploadZone:      $('uploadZone'),
  uploadProgress:  $('uploadProgress'),
  progressFill:    $('progressFill'),
  docBox:          $('docBox'),
  docName:         $('docName'),
  docMeta:         $('docMeta'),
  docPreview:      $('docPreview'),
  uploadBtn:       $('uploadBtn'),

  phoneInput:      $('phoneInput'),
  callBtn:         $('callBtn'),
  sessionBadge:    $('sessionBadge'),
  wsBadge:         $('wsBadge'),

  // main panel
  callBar:         $('callBar'),
  callStatusText:  $('callStatusText'),
  callSidText:     $('callSidText'),
  callBadge:       $('callBadge'),
  thinking:        $('thinking'),
  qaList:          $('qaList'),
  qaEmpty:         $('qaEmpty'),

  // terminal
  termBody:        $('termBody'),

  // stats
  statsBar:        $('statsBar'),
  statAnswered:    $('statAnswered'),
  statCached:      $('statCached'),
  statUnanswered:  $('statUnanswered'),

  // unanswered panel
  unansweredPanel: $('unansweredPanel'),

  // summary modal
  summaryOverlay:   $('summaryOverlay'),
  summaryMeta:      $('summaryMeta'),
  sumAnswered:      $('sumAnswered'),
  sumCached:        $('sumCached'),
  sumUnanswered:    $('sumUnanswered'),
  sumTotal:         $('sumTotal'),
  sumAnsweredList:  $('sumAnsweredList'),
  sumUnansweredList:$('sumUnansweredList'),
  sumAllList:       $('sumAllList'),
  unansweredList:  $('unansweredList'),
  unansweredCount: $('unansweredCount'),

  // pipeline nodes
  pipeDoc:         $('pipeDoc'),
  pipeParse:       $('pipeParse'),
  pipeCall:        $('pipeCall'),
  pipeSTT:         $('pipeSTT'),
  pipeSearch:      $('pipeSearch'),
  pipeTTS:         $('pipeTTS'),
};

// ── Session label ─────────────────────────────────────────────────────────────
dom.sessionBadge.textContent = state.sessionId.slice(0, 8).toUpperCase();

// ── WebSocket ─────────────────────────────────────────────────────────────────
function connectWS() {
  // Use localhost for WebSocket when accessing locally
  const isLocalhost = location.hostname === 'localhost' || location.hostname === '127.0.0.1';
  const wsHost = isLocalhost ? 'localhost:8000' : location.host;
  const proto = isLocalhost ? 'ws' : (location.protocol === 'https:' ? 'wss' : 'ws');
  const url   = `${proto}://${wsHost}/ws/session/${state.sessionId}`;

  state.ws = new WebSocket(url);

  state.ws.onopen = () => {
    state.wsReady = true;
    dom.wsBadge.className = 'status-pill online';
    dom.wsBadge.innerHTML = '<span class="status-dot blink"></span>WS LIVE';
    log('system', 'WebSocket connected — real-time stream active');
  };

  state.ws.onclose = () => {
    state.wsReady = false;
    dom.wsBadge.className = 'status-pill idle';
    dom.wsBadge.innerHTML = '<span class="status-dot"></span>WS OFF';
    // Only log if page is visible to avoid spam
    if (!document.hidden) {
      log('error', 'WebSocket disconnected. Reconnecting in 3s…');
    }
    setTimeout(connectWS, 3000);
  };

  state.ws.onerror = () => {
    log('error', 'WebSocket error');
  };

  state.ws.onmessage = e => {
    try {
      const { event, data } = JSON.parse(e.data);
      handleWSEvent(event, data);
    } catch (_) {}
  };
}

// Keep-alive ping every 25s
setInterval(() => {
  if (state.ws?.readyState === WebSocket.OPEN) {
    state.ws.send(JSON.stringify({ event: 'ping' }));
  }
}, 25000);

// ── WebSocket event handler ───────────────────────────────────────────────────
function handleWSEvent(event, data) {
  switch (event) {

    case 'connected':
      log('system', data.message);
      break;

    case 'pong':
      break;

    case 'call_status': {
      const s = data.status;
      updateCallStatus(s, data.call_sid);
      log('info', `Call status → ${s.toUpperCase()}`);
      activatePipe(dom.pipeCall);

      // Timer + Waveform control
      if (s === 'in-progress') {
        startTimer();
        startWaveform();
      }
      if (['completed', 'failed', 'busy', 'no-answer'].includes(s)) {
        stopTimer();
        stopWaveform();
        resetCallBtn();
        dom.thinking.classList.remove('show');
        if (s === 'completed') {
          fetchQALog();
          setTimeout(() => showSummary(), 1200);
        }
      }
      break;
    }

    case 'stt_result':
      log('stt', `🎙 STT: "${data.transcript}"`);
      activatePipe(dom.pipeSTT);
      state._lastQuestion = data.transcript;
      break;

    case 'agent_thinking':
      dom.thinking.classList.add('show');
      activatePipe(dom.pipeSearch);
      break;

    case 'answer_stream': {
      dom.thinking.classList.remove('show');
      activatePipe(dom.pipeTTS);

      // Only process when done=true (single final message)
      if (!data.done) break;

      const ts     = new Date().toLocaleTimeString();
      const q      = state._lastQuestion || data.question || '(unknown)';
      const a      = (data.partial || '').replace(/^\[.*?\]\s*/,'').trim(); // remove [heading] prefix
      const cached = !!state._isCached;

      // Track in summary
      if (cached) {
        state.counts.cached++;
        state._isCached = false;
        state.summaryData.cached.push({ q, a, ts });
      } else {
        state.counts.answered++;
        state.summaryData.answered.push({ q, a, ts });
      }
      state.summaryData.all.push({ q, a, answered: true, cached, ts });
      state._lastQuestion = '';
      updateStats();

      // Show in Q&A feed — single entry
      dom.qaEmpty?.remove();
      const entry = document.createElement('div');
      entry.className = 'qa-entry';
      entry.innerHTML = `
        <div class="qa-question">
          <span class="qa-q-label">Q</span>
          <span class="qa-q-text">${escHtml(q)}</span>
        </div>
        <div class="qa-answer">
          <span class="qa-a-label">A</span>
          <span class="qa-a-text">${escHtml(a)}</span>
        </div>
        <div class="qa-ts">${ts}</div>
      `;
      dom.qaList.prepend(entry);
      state.currentQaEl = null;

      log('answer', `💬 Agent: "${a.slice(0,70)}"`); 
      break;
    }

    case 'doc_loaded':
      log('info', `Document loaded: ${data.filename} (${data.word_count} words)`);
      activatePipe(dom.pipeDoc);
      activatePipe(dom.pipeParse);
      break;

    case 'unanswered': {
      dom.thinking.classList.remove('show');
      const uq = data.question || state._lastQuestion || '(unknown)';
      const uts = new Date().toLocaleTimeString();
      log('error', `❌ Unanswered: "${uq}"`);
      showUnanswered(uq);
      state.counts.unanswered++;
      state.summaryData.unanswered.push({ q: uq, ts: uts });
      state.summaryData.all.push({ q: uq, a: null, answered: false, ts: uts });
      state._lastQuestion = '';
      updateStats();
      break;
    }

    case 'error':
      log('error', `Error: ${data.message}`);
      toast(data.message, 'error');
      break;
  }
}

// ── Upload ────────────────────────────────────────────────────────────────────
dom.uploadZone.addEventListener('dragover', e => {
  e.preventDefault();
  dom.uploadZone.classList.add('drag-over');
});
dom.uploadZone.addEventListener('dragleave', () => dom.uploadZone.classList.remove('drag-over'));
dom.uploadZone.addEventListener('drop', e => {
  e.preventDefault();
  dom.uploadZone.classList.remove('drag-over');
  if (e.dataTransfer.files[0]) handleUpload(e.dataTransfer.files[0]);
});
dom.fileInput.addEventListener('change', e => {
  if (e.target.files[0]) handleUpload(e.target.files[0]);
});

// Upload button triggers file picker
dom.uploadBtn.addEventListener('click', () => dom.fileInput.click());

async function handleUpload(file) {
  const allowed = ['.pdf', '.txt', '.docx', '.md', '.csv'];
  const ext = '.' + file.name.split('.').pop().toLowerCase();
  if (!allowed.includes(ext)) {
    toast(`Unsupported type: ${ext}`, 'error');
    log('error', `Unsupported file type: ${ext}`);
    return;
  }

  const maxBytes = 10 * 1024 * 1024;
  if (file.size > maxBytes) {
    toast('File too large (max 10 MB)', 'error');
    log('error', `File too large: ${(file.size/1024/1024).toFixed(1)} MB`);
    return;
  }

  log('info', `Uploading: ${file.name} (${(file.size/1024).toFixed(0)} KB)`);

  // Progress animation
  dom.uploadProgress.classList.add('show');
  dom.uploadBtn.disabled = true;
  dom.uploadBtn.innerHTML = '<div class="spinner"></div> INDEXING…';

  let p = 0;
  const t = setInterval(() => {
    p = Math.min(p + Math.random() * 18, 88);
    dom.progressFill.style.width = p + '%';
  }, 100);

  const fd = new FormData();
  fd.append('file', file);

  try {
    const res = await fetch('/api/upload', { method: 'POST', body: fd });

    let data;
    try {
      data = await res.json();
    } catch (_) {
      throw new Error(`Server returned non-JSON response (status ${res.status})`);
    }

    clearInterval(t);
    dom.progressFill.style.width = '100%';
    setTimeout(() => {
      dom.uploadProgress.classList.remove('show');
      dom.progressFill.style.width = '0%';
    }, 600);

    if (!res.ok) {
      const msg = typeof data.detail === 'string'
        ? data.detail
        : JSON.stringify(data.detail) || `Upload failed (${res.status})`;
      throw new Error(msg);
    }

    state.docId = data.doc_id;

    // Show doc info
    dom.docName.textContent    = data.filename;
    dom.docMeta.textContent    = `${data.word_count.toLocaleString()} words · indexed`;
    dom.docPreview.textContent = data.preview + '…';
    dom.docBox.classList.add('show');

    dom.callBtn.disabled = false;
    dom.uploadBtn.innerHTML = '✓ DOCUMENT READY';

    log('info', `✓ Uploaded: ${data.filename} (${data.word_count} words)`);
    toast('Document indexed!', 'success');
    activatePipe(dom.pipeDoc);
    activatePipe(dom.pipeParse);

  } catch (err) {
    clearInterval(t);
    dom.uploadProgress.classList.remove('show');
    dom.uploadBtn.disabled = false;
    dom.uploadBtn.innerHTML = '↑ UPLOAD DOCUMENT';
    const msg = err instanceof Error ? err.message : String(err);
    toast(msg, 'error');
    log('error', `Upload failed: ${msg}`);
  }
}

// ── Call ──────────────────────────────────────────────────────────────────────
dom.callBtn.addEventListener('click', initiateCall);

async function initiateCall() {
  const phone = dom.phoneInput.value.trim();
  if (!phone) { toast('Enter a phone number', 'error'); return; }
  if (!state.docId) { toast('Upload a document first', 'error'); return; }

  // Reset previous call state
  resetCallState();

  dom.callBtn.disabled = true;
  dom.callBtn.innerHTML = '<div class="spinner"></div> DIALING…';

  try {
    const res = await fetch('/api/call', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        phone_number: phone,
        doc_id: state.docId,
        session_id: state.sessionId,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Call failed');

    state.callSid = data.call_sid;
    showCallBar('Dialing…', data.call_sid, 'ringing');
    log('info', `Call initiated → SID: ${data.call_sid}`);
    toast(`Calling ${phone}`, 'success');
    activatePipe(dom.pipeCall);

  } catch (err) {
    resetCallBtn();
    toast(err.message, 'error');
    log('error', err.message);
  }
}

function resetCallBtn() {
  dom.callBtn.disabled = !state.docId;
  dom.callBtn.innerHTML = '📞 CALL USER NOW';
}

function resetCallState() {
  // Clear all previous call data before new call
  state.summaryData   = { answered: [], cached: [], unanswered: [], all: [] };
  state.counts        = { answered: 0, cached: 0, unanswered: 0 };
  state.currentQaEl   = null;
  state._lastQuestion = '';
  state._isCached     = false;

  // Clear UI
  dom.qaList.innerHTML = `<div id="qaEmpty" style="text-align:center;padding:40px 20px;font-family:var(--font-mono);font-size:11px;color:var(--text-dim)">Conversation will appear here during the call…</div>`;
  dom.statsBar.style.display = 'none';
  dom.statAnswered.textContent   = '0';
  dom.statCached.textContent     = '0';
  dom.statUnanswered.textContent = '0';

  if (dom.unansweredPanel)  dom.unansweredPanel.style.display  = 'none';
  if (dom.unansweredList)   dom.unansweredList.innerHTML  = '';
  if (dom.unansweredCount)  dom.unansweredCount.textContent = '0 questions';

  dom.thinking.classList.remove('show');
  dom.callBar.classList.remove('show');
  dom.summaryOverlay.style.display = 'none';

  // Stop timer + waveform — directly, no recursion
  stopTimer();
  stopWaveform();
}

// ── Call status UI ────────────────────────────────────────────────────────────
const STATUS_MAP = {
  'queued':      { text: 'Queued — waiting to dial',      cls: 'ringing' },
  'initiated':   { text: 'Initiating call…',              cls: 'ringing' },
  'ringing':     { text: '📳 Ringing…',                   cls: 'ringing' },
  'in-progress': { text: '🔴 Live — Agent active',        cls: 'active'  },
  'completed':   { text: '✅ Call completed',              cls: 'done'    },
  'failed':      { text: '❌ Call failed',                 cls: 'error'   },
  'busy':        { text: '⚠️ Line busy',                  cls: 'error'   },
  'no-answer':   { text: '⚠️ No answer',                  cls: 'error'   },
};

function showCallBar(text, sid, cls) {
  dom.callBar.classList.add('show');
  dom.callStatusText.textContent = text;
  dom.callSidText.textContent    = sid ? `SID: ${sid}` : '';
  dom.callBadge.textContent      = cls.toUpperCase();
  dom.callBadge.className        = `status-pill ${cls}`;
}

function updateCallStatus(status, sid) {
  const info = STATUS_MAP[status] || { text: status, cls: 'idle' };
  showCallBar(info.text, sid || state.callSid, info.cls);
}

// ── Q&A log ───────────────────────────────────────────────────────────────────
function createQAEntry(initialAnswer, question = '') {
  const entry = document.createElement('div');
  entry.className = 'qa-entry';
  entry.innerHTML = `
    <div class="qa-question">
      <span class="qa-q-label">Q</span>
      <span class="qa-q-text">${escHtml(question || '(processing…)')}</span>
    </div>
    <div class="qa-answer">
      <span class="qa-a-label">A</span>
      <span class="qa-a-text answer-stream">${escHtml(initialAnswer)}</span>
    </div>
    <div class="qa-ts">${new Date().toLocaleTimeString()}</div>
  `;
  dom.qaList.prepend(entry);

  // Update question when STT result arrives
  const lastStt = Array.from(dom.termBody.querySelectorAll('.log-line.stt')).pop();
  if (lastStt) {
    const match = lastStt.textContent.match(/🎙 STT: "(.+)"/);
    if (match) entry.querySelector('.qa-q-text').textContent = match[1];
  }

  return entry;
}

async function fetchQALog() {
  try {
    const res  = await fetch(`/api/session/${state.sessionId}/qa`);
    const data = await res.json();
    if (!data.entries?.length) return;

    // Sync full conversation from server into summaryData
    data.entries.forEach(e => {
      const ts  = new Date(e.timestamp * 1000).toLocaleTimeString();
      const key = (e.question || '').slice(0, 40);
      const alreadyIn = state.summaryData.all.some(x => (x.q||'').slice(0,40) === key);

      if (!alreadyIn) {
        if (e.answer === '[Not found in document]') {
          state.summaryData.unanswered.push({ q: e.question, ts });
          state.summaryData.all.push({ q: e.question, a: null, answered: false, ts });
          state.counts.unanswered++;
        } else {
          state.summaryData.answered.push({ q: e.question, a: e.answer, ts });
          state.summaryData.all.push({ q: e.question, a: e.answer, answered: true, cached: false, ts });
          state.counts.answered++;
        }
      }
    });

    updateStats();
    log('system', `Session synced: ${data.entries.length} Q&A entries`);
  } catch (e) {
    log('error', `fetchQALog: ${e.message}`);
  }
}

// ── Stats update ─────────────────────────────────────────────────────────────
function updateStats() {
  dom.statsBar.style.display = 'flex';
  dom.statAnswered.textContent   = state.counts.answered;
  dom.statCached.textContent     = state.counts.cached;
  dom.statUnanswered.textContent = state.counts.unanswered;
}

// ── Unanswered display ───────────────────────────────────────────────────────
function showUnanswered(question) {
  dom.qaEmpty?.remove();

  // Add to Q&A feed as red card
  const entry = document.createElement('div');
  entry.className = 'qa-entry unanswered-entry';
  entry.innerHTML = `
    <div class="qa-question unanswered-q">
      <span class="qa-q-label" style="color:var(--red);background:var(--red-light);border-color:rgba(239,68,68,0.2)">Q</span>
      <span class="qa-q-text">${escHtml(question)}</span>
    </div>
    <div class="qa-answer unanswered-a">
      <span style="font-size:11px;color:var(--red);font-family:var(--font-mono);background:var(--red-light);padding:4px 10px;border-radius:6px;border:1px solid rgba(239,68,68,0.2)">
        ❌ NOT FOUND IN DOCUMENT
      </span>
    </div>
    <div class="qa-ts">${new Date().toLocaleTimeString()}</div>
  `;
  dom.qaList.prepend(entry);

  // Also add to dedicated unanswered panel
  dom.unansweredPanel.style.display = 'block';
  const count = state.counts.unanswered + 1;
  dom.unansweredCount.textContent = count + ' question' + (count !== 1 ? 's' : '');

  const itemId = 'uq-' + Date.now();
  const item = document.createElement('div');
  item.className = 'unanswered-item-wrap';
  item.id = itemId;
  item.innerHTML = `
    <div class="unanswered-item">
      <span class="unanswered-num">Q${count}</span>
      <span class="unanswered-text">${escHtml(question)}</span>
      <span class="unanswered-ts">${new Date().toLocaleTimeString()}</span>
      <button class="add-ans-btn" onclick="openAddAnswer('${itemId}', '${escHtml(question).replace(/'/g,"\'")}')">
        + Add Answer
      </button>
    </div>
    <div class="add-ans-form" id="form-${itemId}" style="display:none">
      <textarea class="add-ans-textarea" id="txt-${itemId}" placeholder="Type the answer here..."></textarea>
      <div class="add-ans-actions">
        <button class="add-ans-cancel" onclick="closeAddAnswer('${itemId}')">Cancel</button>
        <button class="add-ans-save" onclick="saveAnswer('${itemId}', '${escHtml(question).replace(/'/g,"\'")}')">Save Answer</button>
      </div>
    </div>
  `;
  dom.unansweredList.appendChild(item);
}

function openAddAnswer(id, question) {
  document.getElementById('form-' + id).style.display = 'block';
  document.getElementById('txt-' + id).focus();
  // hide button
  document.querySelector('#' + id + ' .add-ans-btn').style.display = 'none';
}

function closeAddAnswer(id) {
  document.getElementById('form-' + id).style.display = 'none';
  document.querySelector('#' + id + ' .add-ans-btn').style.display = 'inline-flex';
}

function saveAnswer(id, question) {
  const txt = document.getElementById('txt-' + id).value.trim();
  if (!txt) { toast('Please type an answer first', 'error'); return; }

  // Save to server
  fetch('/api/add-answer', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      doc_id: state.docId,
      question: question,
      answer: txt,
    }),
  })
  .then(r => r.json())
  .then(data => {
    if (data.success) {
      // Update UI — replace unanswered item with answered style
      const wrap = document.getElementById(id);
      wrap.innerHTML = `
        <div class="unanswered-item saved-answer">
          <span class="unanswered-num" style="color:var(--green);background:var(--green-light);border-color:rgba(16,185,129,0.2)">✓</span>
          <div style="flex:1">
            <div style="font-size:12px;font-weight:600;color:var(--text-bright);margin-bottom:4px">${escHtml(question)}</div>
            <div style="font-size:11px;color:var(--text-mid)">${escHtml(txt)}</div>
          </div>
          <span class="unanswered-ts">saved</span>
        </div>
      `;
      toast('Answer saved! Agent will use it next time.', 'success');
      log('info', '✓ Manual answer saved for: "' + question + '"');

      // Also update summary data
      state.summaryData.unanswered = state.summaryData.unanswered.filter(u => u.q !== question);
      state.summaryData.answered.push({ q: question, a: txt, ts: new Date().toLocaleTimeString() });
      state.counts.unanswered = Math.max(0, state.counts.unanswered - 1);
      state.counts.answered++;
      updateStats();
    } else {
      toast(data.error || 'Failed to save', 'error');
    }
  })
  .catch(() => toast('Server error while saving', 'error'));
}

// ── Pipeline activation ───────────────────────────────────────────────────────
function activatePipe(el) {
  if (!el) return;
  el.classList.add('active');
  setTimeout(() => el.classList.remove('active'), 2000);
}

// ── Terminal log ──────────────────────────────────────────────────────────────
function log(type, message) {
  const line = document.createElement('div');
  line.className = `log-line ${type}`;
  const ts = new Date().toLocaleTimeString('en-GB', { hour12: false });
  line.innerHTML = `<span class="ts">[${ts}]</span>${escHtml(message)}`;
  dom.termBody.appendChild(line);
  dom.termBody.scrollTop = dom.termBody.scrollHeight;

  // Keep max 120 lines
  while (dom.termBody.children.length > 120) {
    dom.termBody.removeChild(dom.termBody.firstChild);
  }
}

// ── Toast ─────────────────────────────────────────────────────────────────────
function toast(msg, type = 'info') {
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.textContent = msg;
  $('toasts').appendChild(t);
  setTimeout(() => t.remove(), 4000);
}

// ── Utils ─────────────────────────────────────────────────────────────────────
function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// ── Boot ──────────────────────────────────────────────────────────────────────

// Enable upload button immediately — no need to wait for WS
dom.uploadBtn.disabled = false;

connectWS();
log('system', `VoiceIQ session started — ID: ${state.sessionId.slice(0, 8).toUpperCase()}`);
log('system', 'Upload a document and enter a phone number to begin.');

// ── Trim answer to 2 sentences max ───────────────────────────────────────────
function trimAnswer(text) {
  if (!text) return '—';
  // Remove document title noise (first line if it looks like a title)
  text = text.replace(/^[A-Za-z\s]+ - [A-Za-z\s]+\n?/, '').trim();
  // Split into sentences and take first 2
  const sentences = text.match(/[^.!?]+[.!?]+/g) || [text];
  return sentences.slice(0, 2).join(' ').trim();
}

// ── Summary Modal ─────────────────────────────────────────────────────────────

function showSummary() {
  const d     = state.summaryData;
  const total = d.answered.length + d.cached.length + d.unanswered.length;
  if (total === 0) return;

  // ── Stats ─────────────────────────────────────────────────────────────────
  dom.sumAnswered.textContent   = d.answered.length;
  dom.sumCached.textContent     = d.cached.length;
  dom.sumUnanswered.textContent = d.unanswered.length;
  dom.sumTotal.textContent      = total;
  dom.summaryMeta.textContent   = `${new Date().toLocaleTimeString()} · ${total} question${total !== 1 ? 's' : ''}`;

  // ── Unanswered box ────────────────────────────────────────────────────────
  const uBox     = document.getElementById('sumUnansweredBox');
  const uList    = document.getElementById('sumUnansweredBoxList');
  const uCount   = document.getElementById('sumUnansweredBoxCount');
  uList.innerHTML = '';

  if (d.unanswered.length > 0) {
    uBox.style.display = 'block';
    uCount.textContent = d.unanswered.length + ' question' + (d.unanswered.length > 1 ? 's' : '');
    d.unanswered.forEach((item, i) => {
      const el = document.createElement('div');
      el.className = 'sum-unanswered-box-item';
      el.innerHTML = `
        <span class="sum-unanswered-box-num">Q${i+1}</span>
        <span>${escHtml(item.q)}</span>
        <span class="sum-time">${item.ts || ''}</span>
      `;
      uList.appendChild(el);
    });
  } else {
    uBox.style.display = 'none';
  }

  // ── Show modal ────────────────────────────────────────────────────────────
  dom.summaryOverlay.style.display = 'flex';

  // ── Generate AI overview ──────────────────────────────────────────────────
  generateOverview(d, total);
}

async function generateOverview(d, total) {
  const overviewEl = document.getElementById('sumOverviewText');
  overviewEl.innerHTML = '<div class="sum-overview-loading"><div class="sum-spinner"></div>Preparing your summary...</div>';

  const allAnswered = [...d.answered, ...d.cached].filter(i => i.q);

  // Build Q&A pairs with actual answers for Claude
  let qaText = '';
  allAnswered.forEach((item, i) => {
    qaText += `Q: ${item.q}\nAnswer given: ${trimAnswer(item.a)}\n\n`;
  });

  const prompt = `You are an AI assistant summarizing a customer support voice call.

The customer called and asked questions. Here are the questions and the answers they received:

${qaText}

Write a helpful, friendly summary FOR THE CUSTOMER in 4-6 sentences.
Rules:
- Write as if speaking directly to the customer (use "you" / "your")
- Include the ACTUAL answers/information they received (phone numbers, addresses, prices etc.)
- Make it useful so they don't need to call again
- Use simple, warm language
- Do NOT mention "document", "AI agent", or technical terms
- Do NOT use bullet points, just flowing sentences
- Start with "During your call, you asked about..." or similar`;

  try {
    const res = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model: 'claude-sonnet-4-20250514',
        max_tokens: 300,
        messages: [{ role: 'user', content: prompt }]
      })
    });

    const data = await res.json();
    const text = data?.content?.[0]?.text || '';

    if (text) {
      overviewEl.innerHTML = `<p class="sum-overview-para">${escHtml(text)}</p>`;
    } else {
      overviewEl.innerHTML = buildFallbackOverview(allAnswered);
    }
  } catch (err) {
    overviewEl.innerHTML = buildFallbackOverview(allAnswered);
  }

  // Save unanswered to admin log
  if (d.unanswered.length > 0) {
    saveUnansweredToAdmin(d.unanswered);
  }
}

function buildFallbackOverview(allAnswered) {
  if (!allAnswered.length) {
    return '<p class="sum-overview-para">No questions were answered during this call.</p>';
  }
  let text = 'During your call, you asked about ';
  const topics = allAnswered.slice(0, 3).map(i => i.q.replace(/[?]/g,'').toLowerCase()).join(', ');
  text += topics + '. ';
  // Include key info from answers
  const firstAnswer = trimAnswer(allAnswered[0]?.a || '');
  if (firstAnswer) text += firstAnswer + ' ';
  text += 'We hope this information was helpful!';
  return `<p class="sum-overview-para">${escHtml(text)}</p>`;
}

// ── Save unanswered questions to admin log ────────────────────────────────────
async function saveUnansweredToAdmin(unanswered) {
  try {
    await fetch('/api/admin/unanswered', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id:  state.sessionId,
        doc_id:      state.docId,
        phone:       document.getElementById('phoneInput').value.trim(),
        timestamp:   new Date().toISOString(),
        questions:   unanswered.map(u => u.q),
      }),
    });
    log('info', `📨 ${unanswered.length} unanswered question(s) sent to admin log`);
  } catch (e) {
    log('error', 'Failed to save admin log');
  }
}

function closeSummary() {
  dom.summaryOverlay.style.display = 'none';
}

function switchTab(tab) {
  // Buttons
  document.querySelectorAll('.sum-tab').forEach(b => b.classList.remove('active'));
  const map = { answered: 0, unanswered: 1, all: 2 };
  document.querySelectorAll('.sum-tab')[map[tab]]?.classList.add('active');
  // Content
  document.querySelectorAll('.sum-tab-content').forEach(c => c.classList.remove('active'));
  document.getElementById('tab' + tab.charAt(0).toUpperCase() + tab.slice(1))?.classList.add('active');
}

function copySummary() {
  const d        = state.summaryData;
  const overview = document.querySelector('.sum-overview-para')?.textContent || '';
  let text = `VOICEIQ — CALL SUMMARY\n`;
  text += `Time: ${new Date().toLocaleString()}\n`;
  text += `${'='.repeat(50)}\n\n`;

  if (overview) {
    text += `OVERVIEW\n${overview}\n\n`;
    text += `${'='.repeat(50)}\n\n`;
  }

  text += `✅ Answered: ${d.answered.length}   ⚡ From Cache: ${d.cached.length}   ❌ Unanswered: ${d.unanswered.length}   💬 Total: ${d.answered.length + d.cached.length + d.unanswered.length}\n\n`;

  if (d.answered.length + d.cached.length > 0) {
    text += `ANSWERED QUESTIONS\n${'-'.repeat(50)}\n`;
    [...d.answered, ...d.cached].filter(i => i.q).forEach((item, i) => {
      text += `Q${i+1}: ${item.q}\nA:  ${trimAnswer(item.a)}\n\n`;
    });
  }

  if (d.unanswered.length > 0) {
    text += `UNANSWERED QUESTIONS\n${'-'.repeat(50)}\n`;
    d.unanswered.forEach((item, i) => {
      text += `Q${i+1}: ${item.q}\n`;
    });
  }

  navigator.clipboard.writeText(text).then(() => {
    toast('Summary copied!', 'success');
  }).catch(() => {
    toast('Copy failed', 'error');
  });
}

// Close on overlay click
document.getElementById('summaryOverlay')?.addEventListener('click', e => {
  if (e.target.id === 'summaryOverlay') closeSummary();
});

// ── Dark / Light Mode ─────────────────────────────────────────────────────────

function toggleTheme() {
  const html = document.documentElement;
  const isDark = html.getAttribute('data-theme') === 'dark';
  const newTheme = isDark ? 'light' : 'dark';
  html.setAttribute('data-theme', newTheme);
  document.getElementById('themeIcon').textContent = isDark ? '🌙' : '☀️';
  localStorage.setItem('voiceiq-theme', newTheme);
}

// Load saved theme on startup
(function loadTheme() {
  const saved = localStorage.getItem('voiceiq-theme') || 'light';
  document.documentElement.setAttribute('data-theme', saved);
  const icon = document.getElementById('themeIcon');
  if (icon) icon.textContent = saved === 'dark' ? '☀️' : '🌙';
})();


// ── Call Timer ────────────────────────────────────────────────────────────────

let timerInterval = null;
let timerSeconds  = 0;

function startTimer() {
  timerSeconds = 0;
  const timerEl = document.getElementById('callTimer');
  const display = document.getElementById('timerDisplay');
  timerEl.style.display = 'flex';

  timerInterval = setInterval(() => {
    timerSeconds++;
    const m = String(Math.floor(timerSeconds / 60)).padStart(2, '0');
    const s = String(timerSeconds % 60).padStart(2, '0');
    display.textContent = `${m}:${s}`;
  }, 1000);
}

function stopTimer() {
  if (timerInterval) {
    clearInterval(timerInterval);
    timerInterval = null;
  }
  const timerEl = document.getElementById('callTimer');
  if (timerEl) timerEl.style.display = 'none';
  timerSeconds = 0;
}


// ── Real-time Waveform ────────────────────────────────────────────────────────

let waveAnimFrame = null;
let waveActive    = false;
let waveData      = new Array(20).fill(0.1);

function startWaveform() {
  waveActive = true;
  const canvas = document.getElementById('waveCanvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  drawWave(ctx, canvas);
}

function stopWaveform() {
  waveActive = false;
  if (waveAnimFrame) {
    cancelAnimationFrame(waveAnimFrame);
    waveAnimFrame = null;
  }
  // Clear canvas
  const canvas = document.getElementById('waveCanvas');
  if (canvas) {
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  }
}

function drawWave(ctx, canvas) {
  if (!waveActive) return;

  const W = canvas.width;
  const H = canvas.height;
  const isDark = document.documentElement.getAttribute('data-theme') === 'dark';

  ctx.clearRect(0, 0, W, H);

  // Shift data left and add new random value
  waveData.shift();
  waveData.push(Math.random() * 0.8 + 0.1);

  // Draw bars
  const barW = W / waveData.length;
  const color = isDark ? '#58a6ff' : '#6366f1';

  waveData.forEach((val, i) => {
    const barH = val * H * 0.85;
    const x    = i * barW + 1;
    const y    = (H - barH) / 2;

    ctx.fillStyle = color;
    ctx.globalAlpha = 0.5 + val * 0.5;
    ctx.beginPath();
    ctx.roundRect(x, y, barW - 2, barH, 2);
    ctx.fill();
  });

  ctx.globalAlpha = 1;
  waveAnimFrame = requestAnimationFrame(() => drawWave(ctx, canvas));
}