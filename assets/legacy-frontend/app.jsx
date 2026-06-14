// ===== profilai — React UI shell (S1 landing, S3 colloquio, S4 modal, S7 genesi, S8 file) =====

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
function Landing({ onStart }) {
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
          <div className="brand-actions">
            <button className="btn btn-primary" onClick={onStart}>
              comincia →
            </button>
            <button className="btn-ghost">ho già iniziato</button>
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

// ---------- S2 Onboarding (compact, 4 stack frases) ----------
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
function ChatPanel({ messages, blockLabel, sectionLabel, turn, typing, paused }) {
  const scrollRef = useRef(null);
  useEffect(() => {
    if (!scrollRef.current) return;
    scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages.length, typing]);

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

      <div className="chat-input">
        <textarea
          placeholder="scrivi…"
          rows={1}
          value=""
          readOnly
          aria-label="risposta"
        ></textarea>
        <button className="send disabled" tabIndex={-1}>
          invia
          <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M2 8 L14 8 M9 3 L14 8 L9 13" />
          </svg>
        </button>
      </div>
    </aside>
  );
}

// ---------- S4 Block-complete modal ----------
function BlockCompleteModal({ block, summary, onContinue, onPause, onStop, isFinal }) {
  const ix = window.BLOCKS.findIndex(b => b.id === block) + 1;
  // Render summary with **bold**, *italic*, special highlight in serif.
  const parts = renderRichText(summary);
  return (
    <div className="modal-shroud">
      <div className="modal" role="dialog" aria-modal="true">
        <div className="header-row">
          <span className="badge-block">BLOCK {fmt2(ix)} · CONSOLIDATED</span>
          <span className="mono" style={{ color: 'var(--ink-faint)' }}>·····</span>
        </div>
        <h2>{window.BLOCKS[ix-1].name.toLowerCase()}</h2>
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
  // Lightweight: handle **bold**, *italic*. Newlines → <br/><br/>.
  const out = [];
  const paragraphs = text.split(/\n\n+/);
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

// ---------- S8 Profilo consegnato (full-bleed graph + floating panels) ----------
function ProfiloScreen({ quality, version, onReset, hoverNode, selectedNode, onClearSelection }) {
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
            <button className="btn btn-primary">scarica SKILL.md ↓</button>
            <button className="btn">copia il percorso</button>
            <button className="btn-ghost" onClick={onReset} style={{ marginTop: 6 }}>ricomincia demo</button>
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

// ---------- Demo controller bar ----------
function DemoBar({ step, total, screen, screenKey, demoIx, onPrev, onNext, onSkipScreen, onReset }) {
  const prevDisabled = screenKey === 'landing' || (screenKey === 'colloquio' && demoIx <= 0);
  return (
    <div className="demo-bar">
      <span className="label">DEMO</span>
      <span className="scene">{screen}</span>
      <span className="sep">·</span>
      <span><span className="step-num">{fmt2(step+1)}</span>/<span>{fmt2(total)}</span></span>
      <button onClick={onPrev} disabled={prevDisabled}>← prev</button>
      <button className="primary" onClick={onNext}>avanti →</button>
      <button onClick={onSkipScreen}>jump</button>
      <button onClick={onReset}>reset</button>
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
  const [demoIx, setDemoIx] = useState(-1);  // pointer into DEMO script
  const [messages, setMessages] = useState([]);
  const [activeBlock, setActiveBlock] = useState(null);
  const [activeSection, setActiveSection] = useState(null);
  const [consolidated, setConsolidated] = useState(new Set());
  const [turn, setTurn] = useState(0);
  const [typing, setTyping] = useState(false);
  const [modal, setModal] = useState(null);  // { block, summary, isFinal }
  const [genesisPhase, setGenesisPhase] = useState(0);
  const [genesisTape, setGenesisTape] = useState('');
  const [hoverNode, setHoverNode] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);

  const graphHostRef = useRef(null);
  const graphRef = useRef(null);
  const transitionLockRef = useRef(false);  // guards rapid screen transitions
  const appliedStepsRef = useRef(new Set()); // idempotency: each step applied at most once

  // Init graph once
  useEffect(() => {
    if (!graphHostRef.current || graphRef.current) return;
    graphRef.current = window.makeGraph(graphHostRef.current, {
      onHover: (node) => setHoverNode(node),
      onClick: (node) => setSelectedNode(node),
    });
  }, []);

  // Block & section labels for chat header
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

  // Demo step total (within colloquio screen)
  const demoTotal = window.DEMO.length;

  // ---- Step actions ----
  const applyStep = useCallback((ix, opts = {}) => {
    if (ix < 0 || ix >= demoTotal) return;
    if (appliedStepsRef.current.has(ix)) return;  // idempotent
    appliedStepsRef.current.add(ix);
    const step = window.DEMO[ix];
    const g = graphRef.current;
    setDemoIx(ix);

    if (step.kind === 'start-block') {
      setActiveBlock(step.block);
      if (g) g.startBlock(step.block);
      // Append a tiny system "block opens" assistant message if not first
      const ixBlock = window.BLOCKS.findIndex(b => b.id === step.block);
      const blockName = window.BLOCKS[ixBlock].name;
      setMessages(m => [...m, {
        role: 'assistant',
        text: `— ${blockName.toLowerCase()} —`,
        isMeta: true,
      }]);
    }

    if (step.kind === 'assistant') {
      if (opts.fast) {
        setMessages(m => [...m, { role: 'assistant', text: step.text }]);
      } else {
        setTyping(true);
        setTimeout(() => {
          setTyping(false);
          setMessages(m => [...m, { role: 'assistant', text: step.text }]);
        }, 700);
      }
    }

    if (step.kind === 'user') {
      setMessages(m => [...m, { role: 'user', text: step.text }]);
      setTurn(t => t + 1);
      if (step.section) {
        setActiveSection(step.section);
        const sectionDef = window.SECTIONS.find(s => s.id === step.section);
        if (g) g.germinate({
          block: step.block || sectionDef?.block || activeBlock,
          sectionId: step.section,
          sectionName: sectionDef?.name,
          traits: step.traits || [],
        });
      }
    }

    if (step.kind === 'block-complete') {
      if (g) {
        if (opts.fast) {
          // Skip modal — just consolidate visually
          g.consolidateBlock(step.block);
          setConsolidated(prev => { const n = new Set(prev); n.add(step.block); return n; });
        } else {
          g.consolidateBlock(step.block, () => {
            // After consolidation animation, show modal
            setModal({ block: step.block, summary: step.summary, isFinal: !!step.isFinal });
          });
        }
      }
    }
  }, [demoTotal, activeBlock]);

  // ---- Demo control ----
  const handleNext = () => {
    if (transitionLockRef.current) return;
    if (screen === 'landing') {
      transitionLockRef.current = true;
      setScreen('onboarding');
      setTimeout(() => { transitionLockRef.current = false; }, 300);
      return;
    }
    if (screen === 'onboarding') {
      transitionLockRef.current = true;
      setScreen('colloquio');
      setTimeout(() => { applyStep(0); transitionLockRef.current = false; }, 200);
      return;
    }
    if (screen === 'colloquio') {
      if (modal) {
        // user resolves modal via button; "avanti" auto-acts as "continua"
        handleModalContinue();
        return;
      }
      if (demoIx + 1 < demoTotal) {
        applyStep(demoIx + 1);
      } else {
        // End → go to genesi
        startGenesis();
      }
      return;
    }
    if (screen === 'genesi') return;  // auto-progresses
    if (screen === 'profilo') return;
  };

  const handlePrev = () => {
    if (screen === 'profilo') { setScreen('genesi'); return; }
    if (screen === 'genesi') { setScreen('colloquio'); return; }
    if (screen === 'colloquio') {
      if (demoIx <= 0) { setScreen('onboarding'); setDemoIx(-1); appliedStepsRef.current.clear(); return; }
      // Going back is destructive — for the demo, just rewind one message visually
      setMessages(m => m.slice(0, -1));
      appliedStepsRef.current.delete(demoIx);
      setDemoIx(demoIx - 1);
      return;
    }
    if (screen === 'onboarding') { setScreen('landing'); return; }
  };

  const handleSkipScreen = () => {
    if (screen === 'landing') { setScreen('colloquio'); setTimeout(() => fastForwardToBlock(2), 100); return; }
    if (screen === 'onboarding') { setScreen('colloquio'); setTimeout(() => applyStep(0), 100); return; }
    if (screen === 'colloquio') { startGenesis(); return; }
    if (screen === 'genesi') { finishGenesis(); return; }
  };

  // Fast-forward: silently apply steps up to a target block opening.
  const fastForwardToBlock = (blockIx) => {
    // Find demo index of `start-block` whose block matches BLOCKS[blockIx]
    if (!window.BLOCKS[blockIx]) return;
    const targetBlock = window.BLOCKS[blockIx].id;
    let stop = window.DEMO.findIndex(s => s.kind === 'start-block' && s.block === targetBlock);
    if (stop < 0) stop = window.DEMO.length;
    // apply each step quickly (fast typing)
    let i = 0;
    const tick = () => {
      if (i >= stop) return;
      applyStep(i, { fast: true });
      i++;
      setTimeout(tick, 90);
    };
    tick();
  };

  // ---- Modal actions ----
  const handleModalContinue = () => {
    if (!modal) return;
    const wasFinal = modal.isFinal;
    setConsolidated(prev => { const n = new Set(prev); n.add(modal.block); return n; });
    setModal(null);
    if (wasFinal) {
      startGenesis();
      return;
    }
    // Advance to the next step (which should be a 'start-block' for the next block)
    setTimeout(() => applyStep(demoIx + 1), 600);
  };
  const handleModalPause = () => { setModal(null); };
  const handleModalStop = () => {
    if (!modal) return;
    setConsolidated(prev => { const n = new Set(prev); n.add(modal.block); return n; });
    setModal(null);
    startGenesis();
  };

  // ---- Genesi ----
  const startGenesis = () => {
    setModal(null);   // suppress any lingering block-complete modal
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

    setTimeout(finishGenesis, 12500);
  };
  const finishGenesis = () => {
    setModal(null);   // ensure no modal carries over
    setScreen('profilo');
    // Build full consolidated network as the centerpiece of S8
    setTimeout(() => {
      if (graphRef.current) graphRef.current.populateFull();
    }, 200);
  };

  // ---- Reset ----
  const handleReset = () => {
    setScreen('landing');
    setDemoIx(-1);
    setMessages([]);
    setActiveBlock(null);
    setActiveSection(null);
    setConsolidated(new Set());
    setTurn(0);
    setTyping(false);
    setModal(null);
    setGenesisPhase(0);
    setSelectedNode(null);
    appliedStepsRef.current.clear();
    transitionLockRef.current = false;
    if (graphRef.current) graphRef.current.resetToSeed();
  };

  // Screen label for demo bar
  const screenLabel = {
    landing: 'S1 LANDING',
    onboarding: 'S2 ONBOARDING',
    colloquio: 'S3 COLLOQUIO',
    genesi: 'S7 GENESIS',
    profilo: 'S8 PROFILE',
  }[screen];

  return (
    <>
      <div className="canvas-host" ref={graphHostRef}></div>
      <div className="vignette"></div>
      <div className="grain"></div>

      {screen === 'landing'    && <Landing    onStart={() => { if (transitionLockRef.current) return; transitionLockRef.current = true; setScreen('onboarding'); setTimeout(() => { transitionLockRef.current = false; }, 300); }} />}
      {screen === 'onboarding' && <Onboarding onDone ={() => { if (transitionLockRef.current) return; transitionLockRef.current = true; setScreen('colloquio'); setTimeout(() => { applyStep(0); transitionLockRef.current = false; }, 200); }} />}

      {screen === 'colloquio' && (
        <>
          <div className="session-meta">
            <span className="mono"><span className="pulse"></span>profilai · {blockLabel} · {sectionLabel} · TURN {fmt2(turn)}</span>
            <BlockDots currentBlockId={activeBlock} consolidatedSet={consolidated} />
          </div>
          <div className="session-tools">
            <button className="tool-btn" title="pausa"><svg viewBox="0 0 16 16" fill="currentColor"><rect x="4" y="3" width="3" height="10"/><rect x="9" y="3" width="3" height="10"/></svg></button>
            <button className="tool-btn" title="info"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.3"><circle cx="8" cy="8" r="6"/><path d="M8 11 V7 M8 5.2 V5"/></svg></button>
          </div>
          <ChatPanel
            messages={messages}
            blockLabel={blockLabel}
            sectionLabel={sectionLabel}
            turn={turn}
            typing={typing}
            paused={!!modal}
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
            quality="alta"
            version="0001"
            onReset={handleReset}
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
          onContinue={handleModalContinue}
          onPause={handleModalPause}
          onStop={handleModalStop}
        />
      )}

      <DemoBar
        step={Math.max(0, demoIx)}
        total={demoTotal}
        screen={screenLabel}
        screenKey={screen}
        demoIx={demoIx}
        onPrev={handlePrev}
        onNext={handleNext}
        onSkipScreen={handleSkipScreen}
        onReset={handleReset}
      />
    </>
  );
}

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<App />);
