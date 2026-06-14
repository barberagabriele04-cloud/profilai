// ===== profilai — client API + helpers =====
// Centralizza tutte le chiamate al backend FastAPI, gestione user_id in
// localStorage, gestione errori.
//
// Espone `window.API` con i metodi pubblici. Tutti gli endpoint sono relativi
// (stesso origin del frontend) — assumendo che FastAPI serva sia /api/* che /.

(function () {
  'use strict';

  const STORAGE_KEY = 'profilai.user_id';
  const API_KEY_STORAGE = 'profilai.api_key';

  function getUserId() {
    try { return localStorage.getItem(STORAGE_KEY); } catch (_) { return null; }
  }
  function setUserId(id) {
    try {
      if (id) localStorage.setItem(STORAGE_KEY, id);
      else localStorage.removeItem(STORAGE_KEY);
    } catch (_) { /* ignore */ }
  }

  // BYOK: la key vive solo nel browser e viaggia in un header a ogni chiamata.
  // Non viene mai inviata al backend per essere salvata.
  function getApiKey() {
    try { return localStorage.getItem(API_KEY_STORAGE) || null; } catch (_) { return null; }
  }
  function setApiKey(key) {
    try {
      if (key) localStorage.setItem(API_KEY_STORAGE, key.trim());
      else localStorage.removeItem(API_KEY_STORAGE);
    } catch (_) { /* ignore */ }
  }
  function hasApiKey() {
    const k = getApiKey();
    return !!(k && k.trim());
  }

  // Wrapper di fetch con timeout e parsing JSON sicuro.
  async function call(path, opts = {}) {
    const init = {
      method: opts.method || 'GET',
      headers: { 'Accept': 'application/json' },
    };
    if (opts.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(opts.body);
    }
    // BYOK: allega la key dell'utente se presente (override possibile via opts.apiKey).
    const apiKey = opts.apiKey !== undefined ? opts.apiKey : getApiKey();
    if (apiKey && apiKey.trim()) {
      init.headers['X-Anthropic-Api-Key'] = apiKey.trim();
    }
    let res;
    try {
      res = await fetch(path, init);
    } catch (netErr) {
      const e = new Error('Backend non raggiungibile. Il server è avviato? (' + netErr.message + ')');
      e.code = 'NETWORK';
      throw e;
    }
    let payload = null;
    try { payload = await res.json(); } catch (_) { /* not JSON */ }
    if (!res.ok) {
      const detail = (payload && (payload.detail || payload.message)) || res.statusText;
      const e = new Error(`HTTP ${res.status}: ${detail}`);
      e.code = res.status === 402 ? 'BUDGET_EXCEEDED'
        : res.status === 401 ? 'NO_API_KEY'
        : ('HTTP_' + res.status);
      e.status = res.status;
      e.payload = payload;
      throw e;
    }
    return payload;
  }

  // ---------- Sessions ----------
  async function createSession() {
    const r = await call('/api/sessions', { method: 'POST' });
    setUserId(r.user_id);
    return r;
  }
  async function getSession(userId) {
    return await call('/api/sessions/' + encodeURIComponent(userId));
  }

  // ---------- Interview ----------
  async function startInterview(userId) {
    return await call('/api/interview/' + encodeURIComponent(userId) + '/start', { method: 'POST' });
  }
  async function sendMessage(userId, content) {
    return await call('/api/interview/' + encodeURIComponent(userId) + '/message', {
      method: 'POST',
      body: { content },
    });
  }
  async function pauseInterview(userId) {
    return await call('/api/interview/' + encodeURIComponent(userId) + '/pause', { method: 'POST' });
  }
  async function resumeInterview(userId) {
    return await call('/api/interview/' + encodeURIComponent(userId) + '/resume', { method: 'POST' });
  }

  // ---------- Profile ----------
  async function previewProfile(userId) {
    return await call('/api/profile/' + encodeURIComponent(userId) + '/preview');
  }
  async function getGraph(userId) {
    return await call('/api/profile/' + encodeURIComponent(userId) + '/graph');
  }
  async function generateProfile(userId) {
    return await call('/api/profile/' + encodeURIComponent(userId) + '/generate', { method: 'POST' });
  }
  function downloadUrl(userId) {
    return '/api/profile/' + encodeURIComponent(userId) + '/download';
  }
  async function listVersions(userId) {
    return await call('/api/profile/' + encodeURIComponent(userId) + '/versions');
  }

  // ---------- Health ----------
  async function health() {
    return await call('/api/health');
  }

  // ---------- Config / mode (mock vs API reale) ----------
  async function getMode() {
    return await call('/api/config/mode');
  }
  async function setMode(mock) {
    return await call('/api/config/mode', { method: 'POST', body: { mock: !!mock } });
  }
  // Valida una key (senza salvarla lato server). Passa la key esplicitamente
  // così si può validare prima di memorizzarla in localStorage.
  async function validateKey(key) {
    return await call('/api/config/validate-key', { method: 'POST', apiKey: key, body: {} });
  }

  // ---------- Mapping: backend block (int 1-5) → frontend Bx ID ----------
  function backendBlockToFrontend(blockN) {
    if (!blockN) return null;
    return 'B' + blockN;
  }
  function frontendBlockToBackend(blockId) {
    if (!blockId) return 1;
    const m = /^B(\d+)$/.exec(blockId);
    return m ? parseInt(m[1], 10) : 1;
  }

  // Pick 1-2 random traits dal blocco corrente per la germinazione visiva.
  // Il backend non ritorna traits — questi sono puramente decorativi.
  function pickRandomTraits(blockId, count = 2) {
    if (!window.TRAITS || !window.SECTIONS) return { sectionId: null, sectionName: null, traits: [] };
    const sectionsInBlock = window.SECTIONS.filter(s => s.block === blockId);
    if (sectionsInBlock.length === 0) return { sectionId: null, sectionName: null, traits: [] };
    const sec = sectionsInBlock[Math.floor(Math.random() * sectionsInBlock.length)];
    const candidates = window.TRAITS.filter(t => t.section === sec.id);
    if (candidates.length === 0) return { sectionId: sec.id, sectionName: sec.name, traits: [] };
    const shuffled = candidates.slice().sort(() => Math.random() - 0.5);
    const picked = shuffled.slice(0, Math.min(count, candidates.length)).map(t => t.id);
    return { sectionId: sec.id, sectionName: sec.name, traits: picked };
  }

  // URL query helper
  function getQueryParam(name) {
    const url = new URL(window.location.href);
    return url.searchParams.get(name);
  }
  function isDemoMode() {
    return getQueryParam('demo') === '1' || getQueryParam('demo') === 'true';
  }

  window.API = {
    getUserId, setUserId,
    getApiKey, setApiKey, hasApiKey,
    createSession, getSession,
    startInterview, sendMessage, pauseInterview, resumeInterview,
    previewProfile, getGraph, generateProfile, downloadUrl, listVersions,
    health,
    getMode, setMode, validateKey,
    backendBlockToFrontend, frontendBlockToBackend,
    pickRandomTraits,
    getQueryParam, isDemoMode,
  };
})();
