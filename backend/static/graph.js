// ===== profilai — 3D nodal network controller (v2, cinematic) =====
//
// Pipeline grafica:
//  - PBR materials (MeshPhysicalMaterial con clearcoat + IBL)
//  - Environment map procedurale brand-colorata, pre-filtrata via PMREMGenerator
//  - 4 luci (hemi sky/ground + key warm + cyan fill + viola rim)
//  - Geometrie diversificate: blocks=sfere grandi, sections=sfere medie,
//    traits=icosaedri sfaccettati ("gemme")
//  - Bloom selettivo: solo i nodi con emissive>threshold bloomano,
//    starfield e dust restano sotto soglia
//  - FXAA dopo il bloom per AA su silhouette
//  - Tone mapping ACESFilmic + output sRGB
//  - Niente sprite halo (resi obsoleti dal bloom), niente "dust traits"
//    floating senza scopo
//
// API pubblica (compat con app.jsx):
//   makeGraph(host, { onHover, onClick }) → controller con
//     .startBlock(id), .germinate(payload), .consolidateBlock(id, cb),
//     .populateFull(), .resetToSeed(),
//     .startGenesisPhase1/2/3(), .getNode(id)

(function () {
  'use strict';

  const KIND = { BLOCK: 'block', SECTION: 'section', TRAIT: 'trait' };

  // ---------- Brand palette (linear sRGB tuples) ----------
  const PALETTE = {
    dormant:    [0.58, 0.74, 0.88],  // ice-blue pale (dormant orbs catch the env)
    iceBlue:    [0.70, 0.86, 0.98],  // softer hi-light
    cyan:       [0.50, 0.85, 1.00],  // brand cyan
    cyanBright: [0.62, 0.92, 1.00],
    viola:      [0.66, 0.61, 1.00],  // brand viola
    white:      [0.98, 0.99, 1.00],  // slightly cool white
  };

  function setRGB(c, [r, g, b]) { c.setRGB(r, g, b); return c; }

  // ============================================================
  //  ENVIRONMENT MAP (procedural, brand-coloured, pre-filtered)
  // ============================================================
  function makeBrandEnvMap(T) {
    const c = document.createElement('canvas');
    c.width = 1024; c.height = 512;
    const ctx = c.getContext('2d');
    // Vertical sky→horizon→ground gradient
    const g = ctx.createLinearGradient(0, 0, 0, 512);
    g.addColorStop(0.00, '#02040a');                  // deep night
    g.addColorStop(0.30, '#070d1c');
    g.addColorStop(0.46, '#152740');
    g.addColorStop(0.52, '#6e7fb4');                  // bright equator
    g.addColorStop(0.55, '#3d7fa0');                  // azure horizon kicker
    g.addColorStop(0.62, '#0a1424');
    g.addColorStop(1.00, '#010204');                  // deep ground
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 1024, 512);
    // Soft hotspots around the horizon — give specular highlights points
    const spots = [
      { x: 160, y: 256, r: 150, color: 'rgba(127, 217, 255, 0.55)' },
      { x: 520, y: 248, r: 160, color: 'rgba(168, 156, 255, 0.42)' },
      { x: 860, y: 260, r: 130, color: 'rgba(150, 220, 255, 0.45)' },
    ];
    spots.forEach(s => {
      const rg = ctx.createRadialGradient(s.x, s.y, 0, s.x, s.y, s.r);
      rg.addColorStop(0, s.color);
      rg.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, 1024, 512);
    });
    const tex = new T.CanvasTexture(c);
    tex.mapping = T.EquirectangularReflectionMapping;
    if (T.SRGBColorSpace) tex.colorSpace = T.SRGBColorSpace;
    else if (T.sRGBEncoding != null) tex.encoding = T.sRGBEncoding;
    tex.needsUpdate = true;
    return tex;
  }

  // ============================================================
  //  SEED COMPOSITION — 5 blocks on a tilted pentagon
  // ============================================================
  function pentagonPositions() {
    const R = 145;
    const out = [];
    for (let i = 0; i < 5; i++) {
      const angle = (i / 5) * Math.PI * 2 - Math.PI / 2; // start at top
      out.push({
        x: Math.cos(angle) * R,
        y: Math.sin(angle * 0.6) * 28 + (i % 2 === 0 ? -8 : 12), // gentle 3D tilt
        z: Math.sin(angle) * R,
      });
    }
    return out;
  }

  function makeSeedData() {
    const positions = pentagonPositions();
    const nodes = window.BLOCKS.map((b, i) => ({
      id: b.id,
      kind: KIND.BLOCK,
      block: b.id,
      label: b.name,
      state: 'dormant',
      size: 7.2,
      x: positions[i].x,
      y: positions[i].y,
      z: positions[i].z,
      _phase: Math.random() * Math.PI * 2,
      _bornStart: -10000,
    }));
    // Decorative ring links between adjacent blocks — gives the eye a network
    // shape even before any section is born.
    const links = [];
    for (let i = 0; i < 5; i++) {
      links.push({
        source: window.BLOCKS[i].id,
        target: window.BLOCKS[(i + 1) % 5].id,
        _kind: 'ring',
      });
    }
    return { nodes, links };
  }

  // ============================================================
  //  CONTROLLER
  // ============================================================
  class GraphCtl {
    constructor(host, opts = {}) {
      const T = this.THREE = window.THREE;
      this.host = host;
      this.opts = opts;
      this.nodes = [];
      this.links = [];
      this.byId = {};
      this.activeBlock = null;
      this.consolidated = new Set();
      this.hoverNode = null;
      this.hoverNeighbors = new Set();
      this.hoverLinks = new Set();
      this._onHover = opts.onHover || (() => {});
      this._onClick = opts.onClick || (() => {});
      this._lastInteract = performance.now();

      // ---------- ForceGraph3D setup ----------
      const fg = ForceGraph3D({ extraRenderers: [] })(host)
        .backgroundColor('rgba(0,0,0,0)')
        .showNavInfo(false)
        .nodeRelSize(1)
        .nodeVal(n => n.size || 2)
        .nodeOpacity(1)
        .nodeResolution(12)
        .linkColor(l => this._linkColor(l))
        .linkOpacity(0.48)
        .linkWidth(0.85)
        .linkCurvature(0.10)
        .linkResolution(20)
        // Niente più "trenini" di particelle direzionali sui link — sostituiti
        // dal sistema di fireflies ambient (vedi _spawnFireflies)
        .linkDirectionalParticles(0)
        .nodeThreeObjectExtend(false)
        .nodeThreeObject(this._buildNodeObj.bind(this))
        .onNodeHover(n => this._handleHover(n))
        .onNodeClick(n => { this._handleHover(n); this._onClick(n); })
        .enableNodeDrag(true)
        .warmupTicks(60)
        .cooldownTime(Infinity);

      // Forces tuning: cluster gravity, distance per link kind
      fg.d3Force('charge').strength(-130).distanceMax(480);
      fg.d3Force('link')
        .distance(l => {
          if (l._kind === 'block-section') return 34;
          if (l._kind === 'section-trait') return 17;
          if (l._kind === 'ring' || l._kind === 'bridge') return 95;
          return 50;
        })
        .strength(0.55);
      fg.d3Force('center').strength(0.05);

      // Soft per-block cluster attraction (sections+traits pulled toward their block-seed)
      const clusterForce = (alpha) => {
        const k = 0.045 * alpha;
        for (const n of this.nodes) {
          if (n.kind === KIND.BLOCK || !n.block) continue;
          const target = this.byId[n.block];
          if (!target) continue;
          n.vx += (target.x - n.x) * k;
          n.vy += (target.y - n.y) * k;
          n.vz += (target.z - n.z) * k;
        }
      };
      fg.d3Force('cluster', clusterForce);

      // Initial camera — slight high angle, cinematic FOV
      const cam = fg.camera();
      if (cam && cam.isPerspectiveCamera) {
        cam.fov = 52;
        cam.near = 1;
        cam.far = 1600;
        cam.updateProjectionMatrix();
      }
      fg.cameraPosition({ x: 30, y: 80, z: 380 }, { x: 0, y: 0, z: 0 }, 0);

      this.fg = fg;
      const scene = fg.scene();
      const renderer = fg.renderer();

      // ---------- Renderer: tone mapping + correct color space ----------
      renderer.toneMapping = T.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.10;
      renderer.physicallyCorrectLights = true;
      if (T.SRGBColorSpace && 'outputColorSpace' in renderer) {
        renderer.outputColorSpace = T.SRGBColorSpace;
      } else if (T.sRGBEncoding != null) {
        renderer.outputEncoding = T.sRGBEncoding;
      }

      // ---------- Environment map for PBR reflections ----------
      const envTex = makeBrandEnvMap(T);
      const pmrem = new T.PMREMGenerator(renderer);
      pmrem.compileEquirectangularShader();
      const envRT = pmrem.fromEquirectangular(envTex);
      this._envMap = envRT.texture;
      scene.environment = this._envMap;
      envTex.dispose();
      pmrem.dispose();

      // ---------- Fog: atmospheric, blue-tinted ----------
      scene.fog = new T.Fog(0x070d18, 240, 980);

      // ---------- Lighting: four-light setup for strong 3D modeling ----------
      // Hemisphere: blue sky / very dark deep blue ground. Low intensity so dark
      // sides stay dark and volumes read.
      const hemi = new T.HemisphereLight(0xb8dffb, 0x050a14, 0.32);
      scene.add(hemi);
      // Key: cool white, slightly above & front-right. Carves the highlight.
      const key = new T.DirectionalLight(0xf5f8ff, 1.45);
      key.position.set(240, 320, 200);
      scene.add(key);
      // Cyan fill: opposite-side, large attenuation — wraps shadow side in azure
      const cyanFill = new T.PointLight(0x86d8ff, 2.5, 1600, 1.7);
      cyanFill.position.set(-300, 110, 220);
      scene.add(cyanFill);
      // Viola rim: back-low for separation
      const violaRim = new T.PointLight(0xa89cff, 1.30, 1200, 1.8);
      violaRim.position.set(200, -160, -240);
      scene.add(violaRim);
      // Moon glow: pure azure from behind+below, just rims the silhouettes
      const moonGlow = new T.PointLight(0x4fb8ff, 1.10, 1100, 1.9);
      moonGlow.position.set(0, -100, -340);
      scene.add(moonGlow);
      this._lights = { hemi, key, cyanFill, violaRim, moonGlow };

      // ---------- Post-processing (bloom + FXAA) ----------
      this._setupPostprocessing(renderer);

      // ---------- Decorative starfield (sub-bloom-threshold) ----------
      this._spawnStarfield();
      // ---------- Subtle nebula band behind the network ----------
      this._spawnNebulaBand();
      // ---------- Ambient fireflies drifting in the volume ----------
      this._spawnFireflies();

      // ---------- Seed data ----------
      this._setData(makeSeedData());

      // ---------- Pointer interactions reset auto-sway timer ----------
      ['mousedown', 'wheel', 'touchstart'].forEach(ev =>
        renderer.domElement.addEventListener(ev, () => {
          this._lastInteract = performance.now();
        }, { passive: true })
      );

      // ---------- Controls tuning + full navigation ----------
      const ctrls = fg.controls();
      if (ctrls) {
        ctrls.rotateSpeed = 0.55;
        ctrls.zoomSpeed = 0.55;
        ctrls.panSpeed = 0.7;
        ctrls.enableDamping = true;
        ctrls.dampingFactor = 0.10;
        ctrls.enablePan = true;
        // Pan with left+shift OR middle/right button (default)
        if (ctrls.mouseButtons) {
          ctrls.mouseButtons.LEFT = T.MOUSE.ROTATE;
          ctrls.mouseButtons.MIDDLE = T.MOUSE.DOLLY;
          ctrls.mouseButtons.RIGHT = T.MOUSE.PAN;
        }
        // Limit zoom to keep network on screen at extremes
        ctrls.minDistance = 60;
        ctrls.maxDistance = 1100;
      }
      // Double-click on a node → smooth-zoom focus on it
      renderer.domElement.addEventListener('dblclick', (ev) => {
        const node = this._pickNodeAt(ev);
        if (node) this.focusNode(node, 1500);
      });
      // Keyboard shortcuts: F=fit, R=reset, 1-5=focus block, Space=toggle sway
      this._installKeyboardNav();
      // HUD with the available controls
      this._installHud();

      // ---------- Resize handler ----------
      this._onResize = this._resize.bind(this);
      window.addEventListener('resize', this._onResize);
      this._resize();

      // ---------- Anim loop ----------
      this._tick = this._tick.bind(this);
      requestAnimationFrame(this._tick);
    }

    // ============================================================
    //  POST-PROCESSING: bloom + FXAA
    // ============================================================
    _setupPostprocessing(renderer) {
      const T = this.THREE;
      const composer = this.fg.postProcessingComposer && this.fg.postProcessingComposer();
      if (!composer || !T.UnrealBloomPass) return;
      const w = this.host.clientWidth || window.innerWidth;
      const h = this.host.clientHeight || window.innerHeight;
      // Bloom: threshold 0.42 → solo emissive vere bloomano, starfield no.
      const bloom = new T.UnrealBloomPass(new T.Vector2(w, h), 0.72, 0.55, 0.42);
      composer.addPass(bloom);
      this._bloomPass = bloom;
      // FXAA on top of bloom for clean silhouettes
      if (T.ShaderPass && T.FXAAShader) {
        const fxaa = new T.ShaderPass(T.FXAAShader);
        const pr = renderer.getPixelRatio();
        fxaa.material.uniforms.resolution.value.set(1 / (w * pr), 1 / (h * pr));
        composer.addPass(fxaa);
        this._fxaaPass = fxaa;
      }
    }

    _resize() {
      const w = this.host.clientWidth || window.innerWidth;
      const h = this.host.clientHeight || window.innerHeight;
      this.fg.width(w).height(h);
      if (this._bloomPass) this._bloomPass.setSize(w, h);
      if (this._fxaaPass) {
        const pr = this.fg.renderer().getPixelRatio();
        this._fxaaPass.material.uniforms.resolution.value.set(1 / (w * pr), 1 / (h * pr));
      }
    }

    // ============================================================
    //  NODE OBJECT — geometry + material per kind
    // ============================================================
    _buildNodeObj(node) {
      const T = this.THREE;
      const g = new T.Group();
      const size = node.size || 2;

      // All kinds = smooth spheres for visual coherence;
      // resolution scales with size so silhouettes stay clean.
      let geom;
      if (node.kind === KIND.BLOCK) {
        geom = new T.SphereGeometry(size, 96, 64);
      } else if (node.kind === KIND.SECTION) {
        geom = new T.SphereGeometry(size, 56, 40);
      } else {
        geom = new T.SphereGeometry(size, 36, 28);
      }

      const palette = this._paletteFor(node);
      const em = this._emissiveFor(node);
      const MaterialClass = T.MeshPhysicalMaterial || T.MeshStandardMaterial;
      const isBlock = node.kind === KIND.BLOCK;
      const isSection = node.kind === KIND.SECTION;

      const mat = new MaterialClass({
        color: new T.Color(...palette.rgb),
        emissive: new T.Color(...em.rgb),
        emissiveIntensity: em.intensity,
        // PBR-tuned per kind. Block = pearl-glass (light transmission for
        // sub-surface depth), Section = brushed metal, Trait = polished sphere.
        metalness: isBlock ? 0.30 : isSection ? 0.65 : 0.78,
        roughness: isBlock ? 0.16 : isSection ? 0.24 : 0.22,
        clearcoat: isBlock ? 1.0 : isSection ? 0.75 : 0.45,
        clearcoatRoughness: isBlock ? 0.05 : 0.10,
        // Light scatters through the block surface a bit — gives "pearl" look
        transmission: isBlock ? 0.18 : 0,
        thickness: isBlock ? 1.4 : 0,
        ior: isBlock ? 1.45 : 1.5,
        envMapIntensity: 1.45,
        transparent: palette.alpha < 0.95,
        opacity: palette.alpha,
      });
      const mesh = new T.Mesh(geom, mat);
      g.add(mesh);
      node._mesh = mesh;
      node._mat = mat;

      // Subtle equatorial ring only on block-seeds — orbit feel,
      // very low opacity so it doesn't compete with bloom
      if (isBlock) {
        const ringGeom = new T.RingGeometry(size * 1.85, size * 1.92, 64);
        const ringMat = new T.MeshBasicMaterial({
          color: new T.Color(127/255, 217/255, 255/255),
          transparent: true,
          opacity: 0.10,
          side: T.DoubleSide,
          depthWrite: false,
          blending: T.AdditiveBlending,
        });
        const ring = new T.Mesh(ringGeom, ringMat);
        ring.rotation.x = Math.PI / 2.3;
        g.add(ring);
        node._ring = ring;
        node._ringMat = ringMat;
      }

      // Pre-compute floating offset basis to give each node a sense of life
      node._floatA = 0.18 + Math.random() * 0.22;
      node._floatF = 0.3 + Math.random() * 0.5;
      node._floatPx = Math.random() * 6.28;
      node._floatPy = Math.random() * 6.28;
      node._floatPz = Math.random() * 6.28;

      return g;
    }

    // Surface color (linear sRGB) + alpha
    _paletteFor(node) {
      if (this.hoverNode && node === this.hoverNode) {
        return { rgb: PALETTE.white, alpha: 1 };
      }
      if (this.hoverNode && this.hoverNeighbors.has(node.id)) {
        return { rgb: PALETTE.cyanBright, alpha: 1 };
      }
      switch (node.state) {
        case 'born':         return { rgb: PALETTE.cyanBright, alpha: 1 };
        case 'active':       return { rgb: PALETTE.cyan,       alpha: 1 };
        case 'block-active': return { rgb: PALETTE.cyan,       alpha: 1 };
        case 'consolidated': return { rgb: PALETTE.viola,      alpha: 1 };
        default:
          // dormant — warm pale, slight transparency
          return { rgb: PALETTE.dormant, alpha: node.kind === KIND.BLOCK ? 0.92 : 0.70 };
      }
    }

    // Emissive contribution for bloom
    _emissiveFor(node) {
      if (this.hoverNode && node === this.hoverNode) {
        return { rgb: [1, 1, 1], intensity: 1.20 };
      }
      if (this.hoverNode && this.hoverNeighbors.has(node.id)) {
        return { rgb: PALETTE.cyan, intensity: 0.95 };
      }
      switch (node.state) {
        case 'born':         return { rgb: PALETTE.cyan,    intensity: 1.20 };
        case 'active':       return { rgb: PALETTE.cyan,    intensity: 0.85 };
        case 'block-active': return { rgb: PALETTE.cyan,    intensity: 0.95 };
        case 'consolidated': return { rgb: PALETTE.viola,   intensity: 0.85 };
        default:
          // Dormant: minimal azure glow — below bloom threshold so it doesn't
          // halo, but keeps the metallic dormant orbs from going pitch black.
          return { rgb: PALETTE.iceBlue,
                   intensity: node.kind === KIND.BLOCK ? 0.12 : 0.06 };
      }
    }

    _linkColor(link) {
      const sourceId = typeof link.source === 'object' ? link.source.id : link.source;
      const targetId = typeof link.target === 'object' ? link.target.id : link.target;
      // Hover beam highlight
      if (this.hoverNode && this.hoverLinks.has(link)) return 'rgba(127,217,255,0.85)';
      if (this.hoverNode) return 'rgba(127,217,255,0.05)';

      const src = this.byId[sourceId];
      const tgt = this.byId[targetId];
      const bothConsolidated = src && tgt && src.state === 'consolidated' && tgt.state === 'consolidated';
      const anyConsolidated = (src && src.state === 'consolidated') || (tgt && tgt.state === 'consolidated');
      const anyActive = (src && (src.state === 'active' || src.state === 'block-active' || src.state === 'born'))
                    || (tgt && (tgt.state === 'active' || tgt.state === 'block-active' || tgt.state === 'born'));

      if (link._kind === 'ring' || link._kind === 'bridge') {
        if (bothConsolidated) return 'rgba(168,156,255,0.30)';
        return 'rgba(127,217,255,0.10)';
      }
      if (bothConsolidated) return 'rgba(168,156,255,0.45)';
      if (anyConsolidated)  return 'rgba(168,156,255,0.32)';
      if (anyActive)        return 'rgba(127,217,255,0.42)';
      return 'rgba(127,217,255,0.16)';
    }

    // ============================================================
    //  DATA WIRING
    // ============================================================
    _setData(data) {
      this.nodes = data.nodes;
      this.links = data.links;
      this.byId = {};
      for (const n of this.nodes) this.byId[n.id] = n;
      this.fg.graphData(data);
    }

    // ============================================================
    //  HOVER
    // ============================================================
    _handleHover(node) {
      this.hoverNode = node || null;
      this.hoverNeighbors = new Set();
      this.hoverLinks = new Set();
      if (node) {
        for (const l of this.links) {
          const s = typeof l.source === 'object' ? l.source.id : l.source;
          const t = typeof l.target === 'object' ? l.target.id : l.target;
          if (s === node.id) { this.hoverNeighbors.add(t); this.hoverLinks.add(l); }
          else if (t === node.id) { this.hoverNeighbors.add(s); this.hoverLinks.add(l); }
        }
        this._lastInteract = performance.now();
      }
      this._onHover(node);
      this._refreshAllMaterials();
      this.fg.linkColor(l => this._linkColor(l));
    }

    _refreshAllMaterials() {
      for (const n of this.nodes) {
        if (!n._mat) continue;
        const p = this._paletteFor(n);
        const em = this._emissiveFor(n);
        let alpha = p.alpha;
        let emInt = em.intensity;
        const dimmed = this.hoverNode && n !== this.hoverNode && !this.hoverNeighbors.has(n.id);
        if (dimmed) {
          alpha = Math.min(alpha, 0.10);
          emInt *= 0.10;
        }
        setRGB(n._mat.color, p.rgb);
        n._mat.opacity = alpha;
        n._mat.transparent = alpha < 0.99;
        if (n._mat.emissive) {
          setRGB(n._mat.emissive, em.rgb);
          n._mat.emissiveIntensity = emInt;
        }
        if (n._ringMat) {
          let ro = n.state === 'block-active' ? 0.24 : n.state === 'consolidated' ? 0.18 : 0.08;
          if (dimmed) ro = 0;
          n._ringMat.opacity = ro;
          if (n.state === 'consolidated') n._ringMat.color.setRGB(168/255, 156/255, 255/255);
          else n._ringMat.color.setRGB(127/255, 217/255, 255/255);
        }
      }
    }

    // ============================================================
    //  PER-FRAME TICK
    // ============================================================
    _tick(t) {
      // Subtle Lissajous camera sway when idle (skip if sway disabled)
      if (this._swayEnabled !== false && t - this._lastInteract > 2200) {
        const cam = this.fg.camera();
        if (cam) {
          const r = Math.hypot(cam.position.x, cam.position.z);
          const baseAng = Math.atan2(cam.position.z, cam.position.x);
          const sway = Math.sin(t / 9000) * 0.0006 + Math.cos(t / 14000) * 0.0004;
          const ang = baseAng + sway;
          cam.position.x = Math.cos(ang) * r;
          cam.position.z = Math.sin(ang) * r;
          cam.position.y += Math.sin(t / 7000) * 0.04 - Math.sin((t - 16) / 7000) * 0.04;
          cam.lookAt(0, 0, 0);
        }
      }

      // Per-node anim: scale-in on born + gentle float + ring rotation
      for (const n of this.nodes) {
        if (!n._mesh) continue;
        let scale = 1;

        // Scale-in animation on born
        if (n._bornStart != null && t > n._bornStart) {
          const dt = t - n._bornStart;
          if (dt < 700) {
            const k = 1 - Math.pow(1 - dt / 700, 3);
            scale = 0.0 + 1.06 * k;
          } else if (dt < 1900 && n.state === 'born') {
            // brief pulse
            scale = 1 + 0.07 * Math.sin((dt - 700) / 1200 * Math.PI * 2);
          } else if (n.state === 'born') {
            // settle to 'active'
            n.state = 'active';
            const p = this._paletteFor(n);
            const em = this._emissiveFor(n);
            setRGB(n._mat.color, p.rgb);
            n._mat.opacity = p.alpha;
            if (n._mat.emissive) {
              setRGB(n._mat.emissive, em.rgb);
              n._mat.emissiveIntensity = em.intensity;
            }
          }
        }

        // Gentle breathing for active states only — tiny, easy
        if (n.state === 'active' || n.state === 'block-active' || n.state === 'consolidated') {
          const breathe = 1 + 0.02 * Math.sin(t / 1700 + (n._phase || 0));
          scale *= breathe;
        }

        n._mesh.scale.setScalar(scale);

        // Float — micro-displacement on the THREE object position. Doesn't fight d3 forces.
        if (n._floatA) {
          const ax = Math.sin(t * 0.001 * n._floatF + n._floatPx) * n._floatA;
          const ay = Math.sin(t * 0.001 * n._floatF * 0.83 + n._floatPy) * n._floatA;
          const az = Math.sin(t * 0.001 * n._floatF * 0.67 + n._floatPz) * n._floatA;
          n._mesh.position.set(ax, ay, az);
        }

        // Slow ring rotation around block-seeds
        if (n._ring) {
          n._ring.rotation.z = (n._phase || 0) + t * 0.00015;
        }
      }

      // Starfield very slow rotation
      if (this._starfield) this._starfield.rotation.y = t * 0.00001;
      if (this._nebula) this._nebula.rotation.z = t * 0.000018;
      // Drift fireflies
      this._tickFireflies(t);

      requestAnimationFrame(this._tick);
    }

    // ============================================================
    //  PUBLIC API
    // ============================================================
    getBlockState(blockId) {
      return this.byId[blockId] ? this.byId[blockId].state : null;
    }

    startBlock(blockId) {
      const seed = this.byId[blockId];
      if (!seed) return;
      seed.state = 'block-active';
      seed.size = 8.4;
      this.activeBlock = blockId;
      this._refreshNodeMeshSize(seed);
      this._refreshAllMaterials();
      this._spawnShockwave(seed, [0.50, 0.85, 1.00]);

      // Soft-zoom toward the seed cluster
      const distance = 260;
      const dlen = Math.hypot(seed.x, seed.y, seed.z) || 1;
      const camPos = {
        x: seed.x + (seed.x / dlen) * distance,
        y: seed.y + 40,
        z: seed.z + (seed.z / dlen) * distance,
      };
      this.fg.cameraPosition(camPos, { x: seed.x, y: seed.y, z: seed.z }, 1500);
    }

    _refreshNodeMeshSize(n) {
      if (!n._mesh) return;
      const T = this.THREE;
      let g;
      if (n.kind === KIND.BLOCK) g = new T.SphereGeometry(n.size || 2, 96, 64);
      else if (n.kind === KIND.SECTION) g = new T.SphereGeometry(n.size || 2, 56, 40);
      else g = new T.SphereGeometry(n.size || 2, 36, 28);
      n._mesh.geometry.dispose();
      n._mesh.geometry = g;
    }

    // Germinate new section + trait nodes connected to a section.
    germinate({ block, sectionId, sectionName, traits }) {
      const data = { nodes: this.nodes.slice(), links: this.links.slice() };
      const seed = this.byId[block];
      if (!seed) return;
      const now = performance.now();

      let section = this.byId[sectionId];
      if (!section) {
        const a = Math.random() * Math.PI * 2;
        const ph = (Math.random() - 0.5) * 0.7;
        const r = 28 + Math.random() * 8;
        section = {
          id: sectionId,
          kind: KIND.SECTION,
          block,
          label: sectionName,
          state: 'born',
          size: 3.6,
          x: seed.x + Math.cos(a) * Math.cos(ph) * r,
          y: seed.y + Math.sin(ph) * r,
          z: seed.z + Math.sin(a) * Math.cos(ph) * r,
          _phase: Math.random() * 6.28,
          _bornStart: now,
        };
        data.nodes.push(section);
        data.links.push({ source: block, target: sectionId, _kind: 'block-section' });
      }
      (traits || []).forEach((tid, i) => {
        if (this.byId[tid]) return;
        const a = (i / Math.max(1, traits.length)) * Math.PI * 2 + Math.random() * 0.6;
        const ph = (Math.random() - 0.5) * 0.9;
        const r = 13 + Math.random() * 8;
        const sx = section.x + Math.cos(a) * Math.cos(ph) * r;
        const sy = section.y + Math.sin(ph) * r;
        const sz = section.z + Math.sin(a) * Math.cos(ph) * r;
        const traitDef = (window.TRAITS || []).find(tr => tr.id === tid);
        const tnode = {
          id: tid,
          kind: KIND.TRAIT,
          block,
          section: sectionId,
          label: traitDef ? traitDef.label : tid,
          desc: traitDef ? traitDef.desc : '',
          state: 'born',
          size: 1.9 + Math.random() * 0.5,
          x: sx, y: sy, z: sz,
          _phase: Math.random() * 6.28,
          _bornStart: now + 80 * (i + 1),
        };
        data.nodes.push(tnode);
        data.links.push({ source: sectionId, target: tid, _kind: 'section-trait' });
      });

      this._setData(data);
      // Tiny shockwave from the section
      this._spawnShockwave(section, [0.50, 0.85, 1.00], 0.6);
    }

    // Consolidate: turn cluster viola, ripple from seed outward.
    consolidateBlock(blockId, onPeak) {
      const seed = this.byId[blockId];
      if (!seed) return;
      const cluster = this.nodes.filter(n =>
        n.id === blockId || n.block === blockId
      );
      this._spawnShockwave(seed, [0.66, 0.61, 1.00]);
      seed.state = 'consolidated';
      this.consolidated.add(blockId);

      cluster.forEach(n => {
        const dx = n.x - seed.x, dy = n.y - seed.y, dz = n.z - seed.z;
        const d = Math.hypot(dx, dy, dz);
        const delay = Math.min(900, d * 14);
        setTimeout(() => {
          n.state = 'consolidated';
          if (n._mat) {
            const p = this._paletteFor(n);
            const em = this._emissiveFor(n);
            setRGB(n._mat.color, p.rgb);
            n._mat.opacity = p.alpha;
            if (n._mat.emissive) {
              setRGB(n._mat.emissive, em.rgb);
              n._mat.emissiveIntensity = em.intensity;
            }
          }
          if (n._ringMat) {
            n._ringMat.color.setRGB(168/255, 156/255, 255/255);
            n._ringMat.opacity = 0.18;
          }
        }, delay);
      });
      // Refresh link colors after ~peak
      setTimeout(() => {
        this.fg.linkColor(l => this._linkColor(l));
        if (onPeak) onPeak();
      }, 700);
    }

    // ============================================================
    //  GENESIS PHASES — celebrate the network
    // ============================================================
    startGenesisPhase1() {
      // Phase 1: threads brighten, camera moves in slightly. Niente trenini.
      this.fg.linkOpacity(0.62);
      this.fg.linkWidth(1.05);
      this.fg.cameraPosition({ x: 0, y: 60, z: 310 }, { x: 0, y: 0, z: 0 }, 2400);
      // Boost firefly density visually via opacity
      if (this._fireflies) this._fireflies.mat.opacity = 0.78;
    }
    startGenesisPhase2() {
      // Phase 2: bloom intensifies, fireflies brighter
      if (this._bloomPass) this._bloomPass.strength = 0.95;
      this.fg.cameraPosition({ x: 0, y: 40, z: 260 }, { x: 0, y: 0, z: 0 }, 2200);
      if (this._fireflies) this._fireflies.mat.opacity = 0.92;
    }
    startGenesisPhase3() {
      // Consolidate everything: viola palette
      for (const n of this.nodes) {
        n.state = 'consolidated';
      }
      this.fg.linkOpacity(0.68);
      this.fg.linkWidth(1.35);
      this.fg.linkColor(l => 'rgba(168,156,255,0.55)');
      if (this._lights) {
        this._lights.cyanFill.color.setRGB(168/255, 156/255, 255/255);
        this._lights.cyanFill.intensity = 2.4;
        this._lights.violaRim.intensity = 1.6;
      }
      if (this._bloomPass) {
        this._bloomPass.strength = 0.88;
        this._bloomPass.threshold = 0.32;
      }
      this.fg.cameraPosition({ x: 0, y: 70, z: 380 }, { x: 0, y: 0, z: 0 }, 2400);
      this._refreshAllMaterials();
    }

    // Build the full consolidated network (S8)
    populateFull() {
      const positions = pentagonPositions();
      const nodes = [];
      const links = [];
      const blockMap = {};
      window.BLOCKS.forEach((b, i) => {
        const n = {
          id: b.id, kind: KIND.BLOCK, block: b.id, label: b.name,
          state: 'consolidated',
          size: 7.4,
          x: positions[i].x, y: positions[i].y, z: positions[i].z,
          _phase: Math.random() * 6.28,
          _bornStart: -10000,
        };
        nodes.push(n);
        blockMap[b.id] = n;
      });
      const sectionMap = {};
      window.SECTIONS.forEach(s => {
        const seed = blockMap[s.block];
        const r = 27 + Math.random() * 9;
        const a = Math.random() * Math.PI * 2;
        const ph = (Math.random() - 0.5) * 0.8;
        const n = {
          id: s.id, kind: KIND.SECTION, block: s.block, label: s.name,
          state: 'consolidated', size: 3.6,
          x: seed.x + Math.cos(a) * Math.cos(ph) * r,
          y: seed.y + Math.sin(ph) * r,
          z: seed.z + Math.sin(a) * Math.cos(ph) * r,
          _phase: Math.random() * 6.28, _bornStart: -10000,
        };
        nodes.push(n);
        sectionMap[s.id] = n;
        links.push({ source: s.block, target: s.id, _kind: 'block-section' });
      });
      const traitsBySection = {};
      window.TRAITS.forEach(tr => {
        const sec = sectionMap[tr.section];
        if (!sec) return;
        const r = 12 + Math.random() * 7;
        const a = Math.random() * Math.PI * 2;
        const ph = (Math.random() - 0.5) * 0.9;
        const n = {
          id: tr.id, kind: KIND.TRAIT, block: sec.block, section: tr.section,
          label: tr.label, desc: tr.desc,
          state: 'consolidated', size: 1.9 + Math.random() * 0.45,
          x: sec.x + Math.cos(a) * Math.cos(ph) * r,
          y: sec.y + Math.sin(ph) * r,
          z: sec.z + Math.sin(a) * Math.cos(ph) * r,
          _phase: Math.random() * 6.28, _bornStart: -10000,
        };
        nodes.push(n);
        (traitsBySection[tr.section] = traitsBySection[tr.section] || []).push(n);
        links.push({ source: tr.section, target: tr.id, _kind: 'section-trait' });
      });
      // Sibling triangulation within sections
      Object.values(traitsBySection).forEach(arr => {
        for (let i = 0; i < arr.length - 1; i++) {
          if (Math.random() < 0.55) {
            links.push({ source: arr[i].id, target: arr[i+1].id, _kind: 'trait-trait' });
          }
        }
      });
      // Inter-block ring + a few diagonal bridges
      for (let i = 0; i < 5; i++) {
        links.push({
          source: window.BLOCKS[i].id,
          target: window.BLOCKS[(i + 1) % 5].id,
          _kind: 'ring',
        });
      }
      const bridgePairs = [['B1','B3'], ['B2','B4'], ['B3','B5']];
      bridgePairs.forEach(([a, b]) => {
        const sa = window.SECTIONS.find(s => s.block === a);
        const sb = window.SECTIONS.find(s => s.block === b);
        if (sa && sb) links.push({ source: sa.id, target: sb.id, _kind: 'bridge' });
      });

      this._setData({ nodes, links });
      this.consolidated = new Set(window.BLOCKS.map(b => b.id));
      this.fg.linkOpacity(0.50);
      this.fg.linkWidth(0.9);
      this.fg.linkColor(l => this._linkColor(l));
      this.fg.linkDirectionalParticles(0);
      this.fg.cameraPosition({ x: 0, y: 90, z: 460 }, { x: 0, y: 0, z: 0 }, 1800);
      setTimeout(() => this._refreshAllMaterials(), 40);
    }

    resetToSeed() {
      this._setData(makeSeedData());
      this.activeBlock = null;
      this.consolidated.clear();
      this.fg.linkOpacity(0.48);
      this.fg.linkWidth(0.85);
      this.fg.linkColor(l => this._linkColor(l));
      if (this._fireflies) this._fireflies.mat.opacity = 0.55;
      if (this._bloomPass) {
        this._bloomPass.strength = 0.72;
        this._bloomPass.threshold = 0.42;
      }
      if (this._lights) {
        this._lights.cyanFill.color.setRGB(127/255, 217/255, 255/255);
        this._lights.cyanFill.intensity = 2.0;
        this._lights.violaRim.intensity = 1.25;
      }
      this._refreshAllMaterials();
      this.fg.cameraPosition({ x: 30, y: 80, z: 380 }, { x: 0, y: 0, z: 0 }, 800);
    }

    getNode(id) { return this.byId[id] || null; }

    // ============================================================
    //  APPLY BACKEND-DERIVED GRAPH — il grafo deriva dal registry reale
    // ============================================================
    // Aspetta { nodes: [{id, kind, label, block, section, state, confidence, detail}], links: [...] }
    // Il primo nodo per ogni id NEW germina con animazione; quelli esistenti
    // hanno solo `state` aggiornato. I nodi orfani vengono lasciati al loro stato.
    applyBackendGraph(payload) {
      if (!payload || !payload.nodes) return;
      const now = performance.now();
      const existing = this.byId;
      const newNodes = [];
      const newLinks = (payload.links || []).map(l => ({
        source: l.source, target: l.target, _kind: l.kind || 'block-section',
      }));

      // Conserva la posizione dei nodi che già esistono (così d3-force non li sballa)
      const positions = {};
      for (const id in existing) {
        const n = existing[id];
        if (n.x !== undefined) positions[id] = { x: n.x, y: n.y, z: n.z };
      }

      // Mappa kind del backend → kind/size/confidence interni
      const kindFor = (bn) => {
        switch (bn.kind) {
          case 'block':         return { kind: KIND.BLOCK,   size: 7.2 };
          case 'section':       return { kind: KIND.SECTION, size: 3.6 };
          case 'field':         return { kind: KIND.TRAIT,   size: 2.0 };
          case 'evidence':      return { kind: KIND.TRAIT,   size: 1.5 };
          case 'misconception': return { kind: KIND.TRAIT,   size: 2.2 };
          case 'gap':           return { kind: KIND.TRAIT,   size: 1.8 };
          case 'observation':   return { kind: KIND.TRAIT,   size: 1.4 };
          default:              return { kind: KIND.TRAIT,   size: 1.5 };
        }
      };
      // Stato del backend → stato interno (con special 'born' per la prima volta)
      const stateFor = (bn, isNew) => {
        if (isNew && bn.state === 'active') return 'born';
        if (bn.state === 'consolidated') return 'consolidated';
        if (bn.state === 'active') return 'active';
        return 'dormant';
      };

      for (const bn of payload.nodes) {
        const kinfo = kindFor(bn);
        const isNew = !existing[bn.id];
        const base = {
          id: bn.id,
          kind: kinfo.kind,
          block: bn.block ? `B${bn.block}` : null,
          section: bn.section || null,
          label: bn.label,
          desc: bn.detail || null,
          backendKind: bn.kind,
          confidence: bn.confidence,
          size: kinfo.size,
          state: stateFor(bn, isNew),
        };
        if (isNew) {
          // Posizione iniziale: cluster del blocco di appartenenza
          const seedId = base.block;
          const seed = existing[seedId];
          if (seed && seed.x !== undefined) {
            const a = Math.random() * Math.PI * 2;
            const ph = (Math.random() - 0.5) * 0.8;
            const r = bn.kind === 'section' ? 30 : 16 + Math.random() * 10;
            base.x = seed.x + Math.cos(a) * Math.cos(ph) * r;
            base.y = seed.y + Math.sin(ph) * r;
            base.z = seed.z + Math.sin(a) * Math.cos(ph) * r;
          }
          base._phase = Math.random() * Math.PI * 2;
          base._bornStart = now + newNodes.length * 60; // stagger 60ms
        } else {
          const prev = existing[bn.id];
          Object.assign(base, {
            x: prev.x, y: prev.y, z: prev.z,
            _phase: prev._phase, _bornStart: prev._bornStart,
          });
        }
        newNodes.push(base);
      }

      this._setData({ nodes: newNodes, links: newLinks });
      // Refresh material colors against the new states
      setTimeout(() => this._refreshAllMaterials(), 20);
    }

    // ============================================================
    //  EFFECTS
    // ============================================================
    _spawnShockwave(origin, rgb, scaleMul = 1) {
      const T = this.THREE;
      const geom = new T.RingGeometry(0.6, 0.9, 64);
      const mat = new T.MeshBasicMaterial({
        color: new T.Color(...rgb),
        transparent: true,
        opacity: 0.85,
        side: T.DoubleSide,
        depthWrite: false,
        blending: T.AdditiveBlending,
      });
      const ring = new T.Mesh(geom, mat);
      ring.position.set(origin.x || 0, origin.y || 0, origin.z || 0);
      ring.lookAt(this.fg.camera().position);
      this.fg.scene().add(ring);
      const start = performance.now();
      const target = 70 * scaleMul;
      const dur = 900 * scaleMul;
      const animate = () => {
        const dt = performance.now() - start;
        const k = Math.min(1, dt / dur);
        const eased = 1 - Math.pow(1 - k, 2);
        const s = 1 + eased * target;
        ring.scale.setScalar(s);
        ring.lookAt(this.fg.camera().position);
        mat.opacity = 0.85 * (1 - k) * (1 - k);
        if (k < 1) requestAnimationFrame(animate);
        else {
          this.fg.scene().remove(ring);
          geom.dispose();
          mat.dispose();
        }
      };
      requestAnimationFrame(animate);
    }

    // ============================================================
    //  BACKGROUND DECOR
    // ============================================================
    // ============================================================
    //  AMBIENT FIREFLIES — soft drifting light points inside the volume
    // ============================================================
    _spawnFireflies() {
      const T = this.THREE;
      const N = 70;
      const positions = new Float32Array(N * 3);
      const colors = new Float32Array(N * 3);
      const phases = new Float32Array(N);
      const speeds = new Float32Array(N);
      const radii = new Float32Array(N);
      const yBands = new Float32Array(N);
      const orbitAxes = new Float32Array(N);

      for (let i = 0; i < N; i++) {
        // Toroidal volume around the network: r ∈ [70, 260], y band thin
        const r = 70 + Math.random() * 190;
        const ang = Math.random() * Math.PI * 2;
        positions[i*3]   = Math.cos(ang) * r;
        positions[i*3+1] = (Math.random() - 0.5) * 90;
        positions[i*3+2] = Math.sin(ang) * r;
        // Cyan-leaning palette with occasional viola spark
        const tone = Math.random();
        if (tone < 0.18)      { colors[i*3]=0.66; colors[i*3+1]=0.61; colors[i*3+2]=1.00; }
        else if (tone < 0.55) { colors[i*3]=0.62; colors[i*3+1]=0.92; colors[i*3+2]=1.00; }
        else                  { colors[i*3]=0.86; colors[i*3+1]=0.96; colors[i*3+2]=1.00; }
        phases[i] = Math.random() * Math.PI * 2;
        speeds[i] = 0.00010 + Math.random() * 0.00018;        // angular velocity
        radii[i]  = r;
        yBands[i] = positions[i*3+1];
        orbitAxes[i] = ang;
      }
      const geom = new T.BufferGeometry();
      geom.setAttribute('position', new T.BufferAttribute(positions, 3));
      geom.setAttribute('color', new T.BufferAttribute(colors, 3));

      // Soft glow sprite for each firefly (canvas radial gradient)
      const tex = (() => {
        const c = document.createElement('canvas');
        c.width = c.height = 64;
        const ctx = c.getContext('2d');
        const g = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
        g.addColorStop(0, 'rgba(255,255,255,1)');
        g.addColorStop(0.35, 'rgba(255,255,255,0.55)');
        g.addColorStop(1, 'rgba(255,255,255,0)');
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, 64, 64);
        return new T.CanvasTexture(c);
      })();

      const mat = new T.PointsMaterial({
        size: 3.6,
        map: tex,
        vertexColors: true,
        transparent: true,
        opacity: 0.55,
        depthWrite: false,
        blending: T.AdditiveBlending,
        sizeAttenuation: true,
      });
      const points = new T.Points(geom, mat);
      points.renderOrder = -1;
      this.fg.scene().add(points);
      this._fireflies = {
        points, geom, mat,
        n: N, phases, speeds, radii, yBands, orbitAxes,
      };
    }

    _tickFireflies(t) {
      const f = this._fireflies;
      if (!f) return;
      const pos = f.geom.attributes.position.array;
      for (let i = 0; i < f.n; i++) {
        // Slow orbital drift around the y-axis + gentle y bobbing
        const ang = f.orbitAxes[i] + f.speeds[i] * t;
        const r = f.radii[i] + Math.sin(t * 0.0006 + f.phases[i]) * 6;
        pos[i*3]   = Math.cos(ang) * r;
        pos[i*3+1] = f.yBands[i] + Math.sin(t * 0.0008 + f.phases[i] * 1.3) * 8;
        pos[i*3+2] = Math.sin(ang) * r;
      }
      f.geom.attributes.position.needsUpdate = true;
      // Soft pulsing opacity
      f.mat.opacity = 0.46 + 0.10 * Math.sin(t * 0.0008);
    }

    // ============================================================
    //  NAVIGATION — pickRay + smooth focus + keyboard
    // ============================================================
    _pickNodeAt(ev) {
      const T = this.THREE;
      const renderer = this.fg.renderer();
      const rect = renderer.domElement.getBoundingClientRect();
      const x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      const y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      const ray = new T.Raycaster();
      ray.setFromCamera({ x, y }, this.fg.camera());
      // Test against all node meshes
      const meshes = this.nodes.map(n => n._mesh).filter(Boolean);
      const hits = ray.intersectObjects(meshes, false);
      if (!hits.length) return null;
      const hitMesh = hits[0].object;
      return this.nodes.find(n => n._mesh === hitMesh) || null;
    }

    // Smoothly move the camera so it frames `node`
    focusNode(node, durationMs = 1200) {
      if (!node) return;
      const target = { x: node.x, y: node.y, z: node.z };
      // Look from a slight off-axis angle for cinematic framing
      const dir = new this.THREE.Vector3(node.x, node.y + 14, node.z).normalize();
      const dist = node.kind === KIND.BLOCK ? 95 : node.kind === KIND.SECTION ? 60 : 38;
      const camPos = {
        x: target.x + dir.x * dist + 20,
        y: target.y + dist * 0.5,
        z: target.z + dir.z * dist + 20,
      };
      this.fg.cameraPosition(camPos, target, durationMs);
      this._lastInteract = performance.now();
    }

    fitView(durationMs = 1200) {
      // Compute bounding sphere of current nodes, fit camera to it
      let cx = 0, cy = 0, cz = 0, n = 0;
      for (const node of this.nodes) {
        cx += node.x; cy += node.y; cz += node.z; n++;
      }
      if (!n) return;
      cx /= n; cy /= n; cz /= n;
      let maxD = 0;
      for (const node of this.nodes) {
        const d = Math.hypot(node.x - cx, node.y - cy, node.z - cz);
        if (d > maxD) maxD = d;
      }
      const distance = Math.max(220, maxD * 2.8);
      this.fg.cameraPosition(
        { x: cx + distance * 0.25, y: cy + distance * 0.35, z: cz + distance * 0.85 },
        { x: cx, y: cy, z: cz },
        durationMs,
      );
      this._lastInteract = performance.now();
    }

    resetCamera(durationMs = 900) {
      this.fg.cameraPosition({ x: 30, y: 80, z: 380 }, { x: 0, y: 0, z: 0 }, durationMs);
      this._lastInteract = performance.now();
    }

    _installKeyboardNav() {
      // Don't steal focus from text inputs (chat textarea, etc.)
      const isEditable = (el) =>
        el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.isContentEditable);
      window.addEventListener('keydown', (ev) => {
        if (isEditable(document.activeElement)) return;
        switch (ev.key.toLowerCase()) {
          case 'f': this.fitView(); break;
          case 'r': this.resetCamera(); break;
          case ' ': this._swayEnabled = !this._swayEnabled; ev.preventDefault(); break;
          case '1': case '2': case '3': case '4': case '5': {
            const id = 'B' + ev.key;
            const n = this.byId[id];
            if (n) this.focusNode(n, 1300);
            break;
          }
          case 'escape': this.fitView(); break;
        }
      });
      this._swayEnabled = true;
    }

    _installHud() {
      // Discrete keyboard-control overlay; positioned bottom-right.
      // Hidden until the user presses '?' or hovers it.
      const wrap = document.createElement('div');
      wrap.className = 'graph-hud';
      wrap.innerHTML = `
        <div class="graph-hud-toggle" title="comandi grafici (premi ?)">⌘</div>
        <div class="graph-hud-panel">
          <div class="row"><kbd>drag</kbd><span>ruota</span></div>
          <div class="row"><kbd>tasto destro</kbd><span>pan</span></div>
          <div class="row"><kbd>rotella</kbd><span>zoom</span></div>
          <div class="row"><kbd>dbl-click</kbd><span>focus su nodo</span></div>
          <div class="row"><kbd>1</kbd>–<kbd>5</kbd><span>focus blocco</span></div>
          <div class="row"><kbd>F</kbd><span>fit view</span></div>
          <div class="row"><kbd>R</kbd><span>reset camera</span></div>
          <div class="row"><kbd>Spazio</kbd><span>pausa rotazione</span></div>
        </div>`;
      document.body.appendChild(wrap);
      this._hud = wrap;
      window.addEventListener('keydown', (ev) => {
        const a = document.activeElement;
        if (a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA' || a.isContentEditable)) return;
        if (ev.key === '?') wrap.classList.toggle('open');
      });
    }

    _spawnStarfield() {
      const T = this.THREE;
      const N = 1100;
      const positions = new Float32Array(N * 3);
      const colors = new Float32Array(N * 3);
      for (let i = 0; i < N; i++) {
        const r = 720 + Math.random() * 1200;
        const theta = Math.random() * Math.PI * 2;
        const phi = Math.acos(2 * Math.random() - 1);
        positions[i*3]   = r * Math.sin(phi) * Math.cos(theta);
        positions[i*3+1] = r * Math.cos(phi) * 0.5;
        positions[i*3+2] = r * Math.sin(phi) * Math.sin(theta);
        const tone = Math.random();
        if (tone < 0.05) { colors[i*3]=0.50; colors[i*3+1]=0.85; colors[i*3+2]=1.00; }
        else if (tone < 0.09) { colors[i*3]=0.66; colors[i*3+1]=0.61; colors[i*3+2]=1.00; }
        else { colors[i*3]=0.85; colors[i*3+1]=0.83; colors[i*3+2]=0.78; }
      }
      const geom = new T.BufferGeometry();
      geom.setAttribute('position', new T.BufferAttribute(positions, 3));
      geom.setAttribute('color', new T.BufferAttribute(colors, 3));
      // Tiny dots — well below bloom threshold so they stay sharp pinpricks
      const mat = new T.PointsMaterial({
        size: 1.4,
        vertexColors: true,
        transparent: true,
        opacity: 0.42,
        depthWrite: false,
        sizeAttenuation: true,
      });
      const points = new T.Points(geom, mat);
      points.renderOrder = -1;
      this.fg.scene().add(points);
      this._starfield = points;
    }

    _spawnNebulaBand() {
      const T = this.THREE;
      // A wide flat plane behind the network, with a faint radial nebula painted
      // on canvas. Sits below the network and gives the void atmospheric depth.
      const c = document.createElement('canvas');
      c.width = c.height = 512;
      const ctx = c.getContext('2d');
      const g = ctx.createRadialGradient(256, 256, 0, 256, 256, 256);
      g.addColorStop(0.00, 'rgba(127, 217, 255, 0.22)');
      g.addColorStop(0.35, 'rgba(168, 156, 255, 0.12)');
      g.addColorStop(0.70, 'rgba(10, 14, 28, 0.05)');
      g.addColorStop(1.00, 'rgba(0, 0, 0, 0)');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 512, 512);
      const tex = new T.CanvasTexture(c);
      const geom = new T.PlaneGeometry(900, 900);
      const mat = new T.MeshBasicMaterial({
        map: tex,
        transparent: true,
        opacity: 0.55,
        depthWrite: false,
        blending: T.AdditiveBlending,
      });
      const plane = new T.Mesh(geom, mat);
      plane.position.set(0, 0, -480);
      plane.renderOrder = -2;
      this.fg.scene().add(plane);
      this._nebula = plane;
    }
  }

  window.makeGraph = function (host, opts) { return new GraphCtl(host, opts); };
})();
