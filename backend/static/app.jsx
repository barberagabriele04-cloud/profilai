// ===== profilai — React UI shell (S1 landing, S3 colloquio, S4 modal, S7 genesi, S8 file) =====
//
// L'app chiama il backend FastAPI tramite window.API. Ogni utente usa la PROPRIA
// API key Anthropic (BYOK): inserita dalla landing, salvata solo nel browser.

const { useState, useEffect, useRef, useCallback, useMemo } = React;

// ---------- Helpers ----------
const fmt2 = (n) => String(n).padStart(2, '0');

// ---------- BlockDots ----------
function BlockDots({ currentBlockId, consolidatedSet }) {
  return (
    <span className="dots" aria-label="block progress">
      {window.BLOCKS.map((b) => {
        const done = consolidatedSet.has(b.id);
        const cur = b.id === currentBlockId && !done;
        return (
          <span
            key={b.id}
            className={'d' + (done ? ' done' : '') + (cur ? ' current' : '')}
            title={b.name}
          />
        );
      })}
    </span>
  );
}

// ---------- TopMark ----------
function TopMark() {
  return (
    <div className="top-mark">
      <span className="pulse"></span>profilai · session active
    </div>
  );
}

// ---------- S1 Landing ----------
function Landing({ onStart, onResume, hasExistingSession, apiKey, onSaveApiKey, onClearApiKey }) {
  const [keyDraft, setKeyDraft] = useState('');
  const [keyStatus, setKeyStatus] = useState(null); // null|'validating'|'valid'|'invalid'
  const [keyMsg, setKeyMsg] = useState('');
  const hasKey = !!(apiKey && apiKey.trim());

  const handleSaveKey = async () => {
    const k = keyDraft.trim();
    if (!k) return;
    setKeyStatus('validating'); setKeyMsg('verifico la key…');
    try {
      const r = await window.API.validateKey(k);
      if (r && r.valid) {
        onSaveApiKey(k);
        setKeyDraft('');
        setKeyStatus('valid'); setKeyMsg('key valida — salvata solo nel tuo browser');
      } else {
        setKeyStatus('invalid'); setKeyMsg((r && r.detail) || 'key non valida');
      }
    } catch (e) {
      setKeyStatus('invalid'); setKeyMsg(e.message || 'errore di validazione');
    }
  };
  const handleClearKey = () => {
    onClearApiKey();
    setKeyStatus(null); setKeyMsg(''); setKeyDraft('');
  };

  return (
    <>
      <div className="top-mark">
        <span className="pulse"></span>profilai
      </div>

      <div className="landing">
        <div className="landing-card">
          <h1 className="brand-mark">profila<span className="dot">i</span></h1>
          <p className="brand-tag">
            una conversazione di un'ora<br/>per capire come impari
          </p>

          <div className="mode-toggle">
            <div className="mode-hint mono-lc">
              chiamate reali a claude con la tua key · ~$0.95 a colloquio
            </div>

            <div className="api-key-panel">
              {hasKey ? (
                <div className="api-key-saved mono-lc">
                  <span>✓ key impostata (••••{(apiKey || '').slice(-4)})</span>
                  <button type="button" className="btn-ghost btn-xs" onClick={handleClearKey}>cambia</button>
                </div>
              ) : (
                <>
                  <input
                    type="password"
                    className="api-key-input"
                    placeholder="sk-ant-..."
                    value={keyDraft}
                    autoComplete="off"
                    spellCheck={false}
                    onChange={(e) => setKeyDraft(e.target.value)}
                    onKeyDown={(e) => { if (e.key === 'Enter') handleSaveKey(); }}
                  />
                  <button
                    type="button"
                    className="btn btn-xs"
                    onClick={handleSaveKey}
                    disabled={!keyDraft.trim() || keyStatus === 'validating'}
                  >
                    {keyStatus === 'validating' ? 'verifico…' : 'usa questa key'}
                  </button>
                </>
              )}
              {keyMsg && (
                <div className={'api-key-msg mono-lc ' + (keyStatus === 'invalid' ? 'err' : keyStatus === 'valid' ? 'ok' : '')}>
                  {keyMsg}
                </div>
              )}
              <div className="api-key-note mono-lc">
                la tua key resta nel browser e viene inviata al server solo per chiamare Anthropic — mai salvata.{' '}
                <a href="https://console.anthropic.com/settings/keys" target="_blank" rel="noopener noreferrer">crea una key</a>
              </div>
            </div>
          </div>

          <div className="brand-actions">
            <button
              className="btn btn-primary"
              onClick={onStart}
              disabled={!hasKey}
              title={!hasKey ? 'inserisci la tua API key per cominciare' : undefined}
            >
              comincia →
            </button>
            <button
              className="btn-ghost"
              onClick={onResume}
              disabled={!hasExistingSession || !hasKey}
              style={(!hasExistingSession || !hasKey) ? { opacity: 0.4, cursor: 'not-allowed' } : {}}
            >
              ho già iniziato
            </button>
          </div>
        </div>
      </div>

      <div className="landing-meta">
        <div className="mono">v0.4 · italiano · evidence-based</div>
        <a className="mono">cos'è</a>
      </div>
    </>
  );
}

// ---------- S2 Onboarding ----------
function Onboarding({ onDone }) {
  const [step, setStep] = useState(0);
  const frases = [
    "Ti farò domande, una alla volta. Rispondi come parli.",
    "Sono 5 blocchi di ~10 minuti. Puoi fermarti dopo ognuno.",
    "Niente è giusto o sbagliato. Quello che dici resta tuo.",
    "Alla fine ti consegno un file da dare a Claude.",
  ];

  return (
    <>
      <TopMark />
      <div className="onboarding">
        <div className="onboarding-stack">
          {frases.map((f, i) => (
            <div
              key={i}
              className={'ob-card ' + (i < step ? 'passed' : i === step ? 'current' : 'future')}
            >
              <span className="ix">{fmt2(i+1)}</span>
              <span>{f}</span>
            </div>
          ))}
          <div className="onboarding-actions">
            {step > 0 && <button className="btn-ghost" onClick={() => setStep(step-1)}>← indietro</button>}
            {step < frases.length - 1 ? (
              <button className="btn" onClick={() => setStep(step+1)}>continua →</button>
            ) : (
              <button className="btn btn-primary" onClick={onDone}>inizia il colloquio →</button>
            )}
          </div>
        </div>
      </div>
    </>
  );
}

// ---------- Chat panel ----------
function ChatPanel({ messages, blockLabel, sectionLabel, turn, typing, paused, readOnly, onSubmit }) {
  const scrollRef = useRef(null);
  const [draft, setDraft] = useState('');
  useEffect(() => {
    if (!scrollRef.current) return;
    scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages.length, typing]);

  const canSubmit = !readOnly && !typing && !paused && draft.trim().length > 0;

  const handleSubmit = (e) => {
    if (e) e.preventDefault();
    if (!canSubmit) return;
    const text = draft.trim();
    setDraft('');
    onSubmit(text);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <aside className="chat-panel" aria-label="colloquio">
      <div className="chat-header">
        <div className="label">
          {blockLabel} · {sectionLabel} · TURN {fmt2(turn)}
        </div>
        <div className="turn">{paused ? 'PAUSED' : 'LIVE'}</div>
      </div>

      <div className="chat-scroll" ref={scrollRef}>
        {messages.map((m, i) => (
          <div key={i} className={'msg ' + m.role}>
            {m.text.split('\n').map((line, j) => (
              <p key={j} style={{ margin: '0 0 6px 0' }}>{line}</p>
            ))}
          </div>
        ))}
        {typing && (
          <div className="msg assistant">
            <em>la rete sta ascoltando</em><span className="typing-shimmer"></span>
          </div>
        )}
      </div>

      <form className="chat-input" onSubmit={handleSubmit}>
        <textarea
          placeholder={readOnly ? "scrivi…" : (paused ? "pausa…" : "scrivi…")}
          rows={1}
          value={readOnly ? '' : draft}
          onChange={readOnly ? undefined : (e) => setDraft(e.target.value)}
          onKeyDown={readOnly ? undefined : handleKeyDown}
          readOnly={readOnly}
          aria-label="risposta"
        ></textarea>
        <button
          type="submit"
          className={'send ' + (canSubmit ? '' : 'disabled')}
          tabIndex={canSubmit ? 0 : -1}
          disabled={!canSubmit}
        >
          invia
          <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M2 8 L14 8 M9 3 L14 8 L9 13" />
          </svg>
        </button>
      </form>
    </aside>
  );
}

// ---------- S4 Block-complete modal ----------
function BlockCompleteModal({ block, summary, onContinue, onPause, onStop, isFinal }) {
  const ix = window.BLOCKS.findIndex(b => b.id === block) + 1;
  const parts = renderRichText(summary);
  return (
    <div className="modal-shroud">
      <div className="modal" role="dialog" aria-modal="true">
        <div className="header-row">
          <span className="badge-block">BLOCK {fmt2(ix)} · CONSOLIDATED</span>
          <span className="mono" style={{ color: 'var(--ink-faint)' }}>·····</span>
        </div>
        <h2>{window.BLOCKS[ix-1]?.name?.toLowerCase() || 'blocco'}</h2>
        <div className="summary">{parts}</div>
        <div className="modal-actions">
          {isFinal ? (
            <>
              <button onClick={onContinue} style={{ gridColumn: 'span 3', borderColor: 'var(--cyan-mid)', color: 'var(--cyan)' }}>
                genera il mio profilo →
              </button>
            </>
          ) : (
            <>
              <button onClick={onContinue}>continua adesso</button>
              <button onClick={onPause}>pausa breve (5 min)</button>
              <button onClick={onStop}>fermati qui</button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function renderRichText(text) {
  const out = [];
  const paragraphs = String(text || '').split(/\n\n+/);
  paragraphs.forEach((p, i) => {
    const tokens = [];
    let buf = '';
    let j = 0;
    while (j < p.length) {
      if (p.slice(j, j+2) === '**') {
        if (buf) tokens.push(buf), buf = '';
        const end = p.indexOf('**', j+2);
        if (end > -1) {
          tokens.push(<span key={`b${i}-${j}`} className="hl">{p.slice(j+2, end)}</span>);
          j = end + 2; continue;
        }
      }
      if (p[j] === '*') {
        if (buf) tokens.push(buf), buf = '';
        const end = p.indexOf('*', j+1);
        if (end > -1) {
          tokens.push(<em key={`i${i}-${j}`}>{p.slice(j+1, end)}</em>);
          j = end + 1; continue;
        }
      }
      buf += p[j]; j++;
    }
    if (buf) tokens.push(buf);
    out.push(<p key={i} style={{ margin: '0 0 14px 0' }}>{tokens}</p>);
  });
  return out;
}

// ---------- S7 Genesi overlay ----------
function GenesiOverlay({ phase, tape }) {
  return (
    <>
      <div className="genesi-title">
        <h1>il profilo sta cristallizzando</h1>
        <div className="sub">PHASE {phase} · GENESIS</div>
      </div>
      <div className="genesi-overlay">
        <div className="genesi-tape">
          <span className="dot"></span>{tape}
        </div>
      </div>
    </>
  );
}

// ---------- S8 Profilo consegnato ----------
function ProfiloScreen({ quality, version, onReset, onDownload, onCopyPath, hoverNode, selectedNode, onClearSelection }) {
  const node = selectedNode || hoverNode;
  return (
    <>
      <div className="profilo-title">
        <div className="eyebrow">PROFILE · v{version} · QUALITY {quality.toUpperCase()}</div>
        <h1>il tuo profilo, cristallizzato</h1>
      </div>

      <div className="profilo-screen">
        <div className="profilo-card">
          <div className="file-icon">
            <div className="file-glyph"></div>
            <div>
              <div className="profilo-name">SKILL-{version}.md</div>
              <div className="profilo-quality">QUALITY {quality.toUpperCase()} · 5/5 BLOCKS</div>
            </div>
          </div>

          <div className="howto">
            <h3>COME SI USA</h3>
            <ol>
              <li><span className="n">01</span>Scarica il file qui sotto.</li>
              <li><span className="n">02</span>Copialo in <code>~/.claude/skills/profilo/SKILL.md</code></li>
              <li><span className="n">03</span>Apri Claude. Userà il profilo silenziosamente.</li>
            </ol>
          </div>

          <div className="profilo-actions">
            <button className="btn btn-primary" onClick={onDownload}>scarica SKILL.md ↓</button>
            <button className="btn" onClick={onCopyPath}>copia il percorso</button>
            <button className="btn-ghost" onClick={onReset} style={{ marginTop: 6 }}>
              inizia un nuovo colloquio
            </button>
          </div>
        </div>

        <NodeDetail node={node} onClear={onClearSelection} hasSelection={!!selectedNode} />

        <div className="legend">
          <h4>LEGENDA</h4>
          <ul>
            <li><span className="swatch sw-block lg"></span>blocco · 5 nodi</li>
            <li><span className="swatch sw-section"></span>sezione · 13 nodi</li>
            <li><span className="swatch sw-trait"></span>tratto · 21 nodi</li>
          </ul>
          <div className="tip">passa col mouse sui pallini · click per fissare · trascina i nodi · ruota la scena</div>
        </div>
      </div>
    </>
  );
}

function NodeDetail({ node, onClear, hasSelection }) {
  if (!node) return <div className="node-detail"></div>;
  const kindLabel = node.kind === 'block' ? 'BLOCK' : node.kind === 'section' ? 'SECTION' : 'TRAIT';
  const blockDef = node.block ? window.BLOCKS.find(b => b.id === node.block) : null;
  const sectionDef = node.section ? window.SECTIONS.find(s => s.id === node.section) : null;
  let meta = '';
  if (node.kind === 'block') meta = `5 sezioni · ${window.TRAITS.filter(t => window.SECTIONS.find(s=>s.id===t.section)?.block === node.id).length} tratti`;
  else if (node.kind === 'section') meta = `${blockDef?.name || ''} · ${window.TRAITS.filter(t => t.section === node.id).length} tratti`;
  else if (node.kind === 'trait') meta = `${blockDef?.name || ''} · ${sectionDef?.name || ''}`;

  return (
    <div className={'node-detail ' + (node ? 'show' : '')}>
      <div className="nd-kind">{kindLabel}{hasSelection ? ' · PINNED' : ''}</div>
      <div className="nd-label">{node.label || node.id}</div>
      <div className="nd-meta">{meta}</div>
      {node.desc && <div className="nd-desc">{node.desc}</div>}
      {hasSelection && (
        <button onClick={onClear} className="mono" style={{ marginTop: 12, color: 'var(--ink-faint)', cursor: 'pointer' }}>
          × deseleziona
        </button>
      )}
    </div>
  );
}

// ---------- Hover callout ----------
function HoverCallout({ node }) {
  if (!node) return <div className="hover-callout"></div>;
  const kindLabel = node.kind === 'block' ? 'BLOCK' : node.kind === 'section' ? 'SECTION' : 'TRAIT';
  return (
    <div className="hover-callout show">
      <span className="label">{kindLabel} · </span>
      {node.label || node.id}
    </div>
  );
}

// ==============================================================
//                        ROOT APP
// ==============================================================
function App() {
  const [screen, setScreen] = useState('landing');
  const [messages, setMessages] = useState([]);
  const [activeBlock, setActiveBlock] = useState(null);
  const [activeSection, setActiveSection] = useState(null);
  const [consolidated, setConsolidated] = useState(new Set());
  const [turn, setTurn] = useState(0);
  const [typing, setTyping] = useState(false);
  const [modal, setModal] = useState(null);
  const [genesisPhase, setGenesisPhase] = useState(0);
  const [genesisTape, setGenesisTape] = useState('');
  const [hoverNode, setHoverNode] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);

  // ---- API-mode state ----
  const [userId, setUserId] = useState(() => (window.API ? window.API.getUserId() : null));
  const [hasExistingSession, setHasExistingSession] = useState(false);
  const [profileMeta, setProfileMeta] = useState({ version: '1.0', quality: 'media' });
  const [errorBanner, setErrorBanner] = useState(null);
  const [apiKey, setApiKeyState] = useState(() => (window.API ? window.API.getApiKey() : null));
  const [interviewCompleted, setInterviewCompleted] = useState(false);
  const lastBlockRef = useRef(null);

  const graphHostRef = useRef(null);
  const graphRef = useRef(null);
  const transitionLockRef = useRef(false);

  // Init graph once
  useEffect(() => {
    if (!graphHostRef.current || graphRef.current) return;
    graphRef.current = window.makeGraph(graphHostRef.current, {
      onHover: (node) => setHoverNode(node),
      onClick: (node) => setSelectedNode(node),
    });
  }, []);

  // Check for existing session on mount
  useEffect(() => {
    if (!userId) return;
    window.API.getSession(userId).then(s => {
      if (s && s.has_active_interview) setHasExistingSession(true);
    }).catch(() => {
      window.API.setUserId(null);
      setUserId(null);
    });
  }, []);

  const handleSaveApiKey = useCallback((k) => {
    window.API.setApiKey(k);
    setApiKeyState(k);
  }, []);
  const handleClearApiKey = useCallback(() => {
    window.API.setApiKey(null);
    setApiKeyState(null);
  }, []);

  const blockLabel = useMemo(() => {
    if (!activeBlock) return 'BLOCK 01';
    const ix = window.BLOCKS.findIndex(b => b.id === activeBlock) + 1;
    return 'BLOCK ' + fmt2(ix);
  }, [activeBlock]);

  const sectionLabel = useMemo(() => {
    if (!activeSection) return 'SECTION 01';
    const ix = window.SECTIONS.findIndex(s => s.id === activeSection) + 1;
    return 'SECTION ' + fmt2(ix);
  }, [activeSection]);

  // ========================================================================
  //              API MODE: real backend calls
  // ========================================================================

  const maybeStartBlock = useCallback((blockNum) => {
    const frontendBlock = window.API.backendBlockToFrontend(blockNum);
    if (frontendBlock === lastBlockRef.current) return;
    lastBlockRef.current = frontendBlock;
    setActiveBlock(frontendBlock);
    const g = graphRef.current;
    if (g) g.startBlock(frontendBlock);
    const blockDef = window.BLOCKS.find(b => b.id === frontendBlock);
    if (blockDef) {
      setMessages(m => [...m, { role: 'assistant', text: `— ${blockDef.name.toLowerCase()} —`, isMeta: true }]);
    }
  }, []);

  // Pull the graph from the backend (deriva dal registry reale) e lascia
  // che il controller faccia il diff + germination dei nodi nuovi.
  const syncGraphFromBackend = useCallback(async () => {
    const g = graphRef.current;
    if (!g || !window.API || !userId) return;
    try {
      const payload = await window.API.getGraph(userId);
      g.applyBackendGraph(payload);
      const activeSec = (payload.nodes || []).find(n => n.kind === 'section' && n.state === 'active');
      if (activeSec) setActiveSection(activeSec.id);
    } catch (_) { /* graph sync è best-effort */ }
  }, [userId]);

  const handleApiStart = useCallback(async () => {
    try {
      setErrorBanner(null);
      let uid = window.API.getUserId();
      if (!uid) {
        const r = await window.API.createSession();
        uid = r.user_id;
      }
      setUserId(uid);
      setScreen('onboarding');
    } catch (e) {
      setErrorBanner(e.message);
    }
  }, []);

  const handleApiOnboardingDone = useCallback(async () => {
    if (!userId) { setErrorBanner('Nessun user_id disponibile.'); return; }
    try {
      setErrorBanner(null);
      setScreen('colloquio');
      setTyping(true);
      const r = await window.API.startInterview(userId);
      setTyping(false);
      maybeStartBlock(r.block);
      setMessages(m => [...m, { role: 'assistant', text: r.assistant_message }]);
      syncGraphFromBackend();
    } catch (e) {
      setTyping(false);
      setErrorBanner(e.message);
    }
  }, [userId, maybeStartBlock, syncGraphFromBackend]);

  const handleApiSubmit = useCallback(async (text) => {
    if (!userId) return;
    if (interviewCompleted) return; // guard: la sessione è chiusa, non inviare altri /message
    setMessages(m => [...m, { role: 'user', text }]);
    setTurn(t => t + 1);
    setTyping(true);
    try {
      const r = await window.API.sendMessage(userId, text);
      setTyping(false);
      maybeStartBlock(r.block);

      if (r.interview_completed) setInterviewCompleted(true);

      if (r.block_completed && r.mini_summary) {
        setMessages(m => [...m, { role: 'assistant', text: r.mini_summary }]);
        const g = graphRef.current;
        const isFinal = !!r.interview_completed;
        const justConsolidatedBackend = isFinal ? r.block : Math.max(1, r.block - 1);
        const frontendBlock = window.API.backendBlockToFrontend(justConsolidatedBackend);
        if (g) {
          g.consolidateBlock(frontendBlock, () => {
            setConsolidated(prev => { const n = new Set(prev); n.add(frontendBlock); return n; });
            setModal({ block: frontendBlock, summary: r.mini_summary, isFinal });
            syncGraphFromBackend();
          });
        } else {
          setConsolidated(prev => { const n = new Set(prev); n.add(frontendBlock); return n; });
          setModal({ block: frontendBlock, summary: r.mini_summary, isFinal });
          syncGraphFromBackend();
        }
      } else {
        setMessages(m => [...m, { role: 'assistant', text: r.assistant_message }]);
        // Il grafo viene letto dal backend dopo ogni turno → riflette i dati estratti
        syncGraphFromBackend();
      }
    } catch (e) {
      setTyping(false);
      // 404 = sessione chiusa lato server (es. dopo blocco 5). Allinea lo stato e
      // proponi la genesi invece di mostrare un errore generico all'utente.
      if (e.status === 404) {
        setInterviewCompleted(true);
        setModal({ block: 'B5', summary: '📋 RIASSUNTO BLOCCO 5 — Il colloquio è completo.\n\nVuoi procedere con la generazione del profilo?', isFinal: true });
        return;
      }
      setErrorBanner(e.message);
      setMessages(m => [...m, { role: 'assistant', text: '[errore: ' + e.message + ']' }]);
    }
  }, [userId, interviewCompleted, maybeStartBlock, syncGraphFromBackend]);

  const handleApiModalContinue = useCallback(() => {
    const wasFinal = !!modal?.isFinal;
    setModal(null);
    if (wasFinal) {
      startGenesis();
      return;
    }
    handleApiSubmit('a, andiamo avanti');
  }, [modal]);

  const handleApiModalPause = useCallback(async () => {
    setModal(null);
    if (!userId) return;
    try {
      const r = await window.API.pauseInterview(userId);
      setMessages(m => [...m, {
        role: 'assistant',
        text: '— riassunto di stato (salvalo per riprendere in nuova sessione) —\n\n' + r.state_summary_markdown,
        isMeta: true,
      }]);
    } catch (e) {
      setErrorBanner(e.message);
    }
  }, [userId]);

  const handleApiModalStop = useCallback(() => {
    setModal(null);
    startGenesis();
  }, []);

  const startGenesis = useCallback(async () => {
    setModal(null);
    setScreen('genesi');
    setGenesisPhase(1);
    setGenesisTape('sto raccogliendo i fili…');
    const g = graphRef.current;
    if (g) g.startGenesisPhase1();

    setTimeout(() => {
      setGenesisPhase(2);
      setGenesisTape('sto cercando i nodi che parlano fra loro…');
      if (g) g.startGenesisPhase2();
    }, 3000);
    setTimeout(() => {
      setGenesisPhase(3);
      setGenesisTape('sto distillando…');
      if (g) g.startGenesisPhase3();
    }, 7000);

    if (!userId) { finishGenesis(); return; }
    try {
      const r = await window.API.generateProfile(userId);
      setProfileMeta({ version: r.version || '1.0', quality: r.interview_quality || 'media' });
      finishGenesis();
    } catch (e) {
      setErrorBanner('Generazione SKILL.md fallita: ' + e.message);
      finishGenesis();
    }
  }, [userId]);

  const finishGenesis = useCallback(() => {
    setModal(null);
    setScreen('profilo');
    setTimeout(() => {
      if (graphRef.current) graphRef.current.populateFull();
    }, 200);
  }, []);

  // ========================================================================
  //                            ROUTING
  // ========================================================================

  const handleStart = () => {
    if (transitionLockRef.current) return;
    transitionLockRef.current = true;
    handleApiStart().finally(() => { transitionLockRef.current = false; });
  };

  const handleResume = useCallback(async () => {
    let uid = window.API.getUserId();
    if (!uid) {
      uid = window.prompt('Inserisci il tuo user_id (UUID):');
      if (!uid) return;
      window.API.setUserId(uid);
      setUserId(uid);
    }
    try {
      setScreen('colloquio');
      setTyping(true);
      const r = await window.API.resumeInterview(uid);
      setTyping(false);
      maybeStartBlock(r.block);
      setMessages(m => [...m, { role: 'assistant', text: r.assistant_message }]);
      syncGraphFromBackend();
    } catch (e) {
      setTyping(false);
      setErrorBanner(e.message);
    }
  }, [maybeStartBlock, syncGraphFromBackend]);

  const handleOnboardingDone = () => {
    if (transitionLockRef.current) return;
    transitionLockRef.current = true;
    handleApiOnboardingDone().finally(() => { transitionLockRef.current = false; });
  };

  const handleSubmit = (text) => {
    handleApiSubmit(text);
  };

  const handleReset = () => {
    setScreen('landing');
    setMessages([]);
    setActiveBlock(null);
    setActiveSection(null);
    setConsolidated(new Set());
    setTurn(0);
    setTyping(false);
    setModal(null);
    setGenesisPhase(0);
    setSelectedNode(null);
    setErrorBanner(null);
    lastBlockRef.current = null;
    transitionLockRef.current = false;
    setInterviewCompleted(false);
    if (graphRef.current) graphRef.current.resetToSeed();
    window.API.setUserId(null);
    setUserId(null);
    setHasExistingSession(false);
  };

  const handleDownload = () => {
    if (!userId) return;
    window.location.href = window.API.downloadUrl(userId);
  };
  const handleCopyPath = () => {
    const path = '~/.claude/skills/profilo/SKILL.md';
    try {
      navigator.clipboard.writeText(path);
      setErrorBanner('Percorso copiato negli appunti: ' + path);
      setTimeout(() => setErrorBanner(null), 2500);
    } catch (_) {
      alert('Copia manualmente: ' + path);
    }
  };

  return (
    <>
      <div className="canvas-host" ref={graphHostRef}></div>
      <div className="vignette"></div>
      <div className="grain"></div>

      {errorBanner && (
        <div style={{
          position: 'fixed', top: 16, left: '50%', transform: 'translateX(-50%)',
          background: 'rgba(180, 83, 9, 0.95)', color: '#fff',
          padding: '10px 20px', borderRadius: 6, fontSize: 13, zIndex: 10000,
          maxWidth: '80vw', textAlign: 'center',
        }}>{errorBanner}</div>
      )}

      {screen === 'landing'    && <Landing    onStart={handleStart} onResume={handleResume} hasExistingSession={hasExistingSession} apiKey={apiKey} onSaveApiKey={handleSaveApiKey} onClearApiKey={handleClearApiKey} />}
      {screen === 'onboarding' && <Onboarding onDone={handleOnboardingDone} />}

      {screen === 'colloquio' && (
        <>
          <div className="session-meta">
            <span className="mono"><span className="pulse"></span>profilai · {blockLabel} · {sectionLabel} · TURN {fmt2(turn)}</span>
            <BlockDots currentBlockId={activeBlock} consolidatedSet={consolidated} />
          </div>
          <div className="session-tools">
            <button className="tool-btn" title="pausa" onClick={() => handleApiModalPause()}>
              <svg viewBox="0 0 16 16" fill="currentColor"><rect x="4" y="3" width="3" height="10"/><rect x="9" y="3" width="3" height="10"/></svg>
            </button>
            <button className="tool-btn" title="info"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.3"><circle cx="8" cy="8" r="6"/><path d="M8 11 V7 M8 5.2 V5"/></svg></button>
          </div>
          <ChatPanel
            messages={messages}
            blockLabel={blockLabel}
            sectionLabel={sectionLabel}
            turn={turn}
            typing={typing}
            paused={!!modal || interviewCompleted}
            readOnly={interviewCompleted}
            onSubmit={handleSubmit}
          />
          <HoverCallout node={hoverNode} />
        </>
      )}

      {screen === 'genesi' && (
        <>
          <GenesiOverlay phase={genesisPhase} tape={genesisTape} />
        </>
      )}

      {screen === 'profilo' && (
        <>
          <ProfiloScreen
            quality={profileMeta.quality}
            version={profileMeta.version}
            onReset={handleReset}
            onDownload={handleDownload}
            onCopyPath={handleCopyPath}
            hoverNode={hoverNode}
            selectedNode={selectedNode}
            onClearSelection={() => setSelectedNode(null)}
          />
        </>
      )}

      {modal && (
        <BlockCompleteModal
          block={modal.block}
          summary={modal.summary}
          isFinal={modal.isFinal}
          onContinue={handleApiModalContinue}
          onPause={handleApiModalPause}
          onStop={handleApiModalStop}
        />
      )}
    </>
  );
}

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<App />);
