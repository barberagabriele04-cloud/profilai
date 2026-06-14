// ===== profilai — 3D graph controller, built on top of 3d-force-graph =====
// Manages: node creation, germination animation, hover highlight, particles,
// camera moves, cluster consolidation.

(function () {
  'use strict';

  const COLORS = {
    dormant: { r: 245, g: 241, b: 232, a: 0.18 },   // #f5f1e8 / warm white, almost dust
    seed:    { r: 245, g: 241, b: 232, a: 0.30 },   // block-seed dormant, slightly brighter
    cyan:    { r: 127, g: 217, b: 255, a: 0.85 },   // active recent
    cyanBright: { r: 127, g: 217, b: 255, a: 1.0 },
    viola:   { r: 168, g: 156, b: 255, a: 0.75 },   // consolidated
    white:   { r: 255, g: 255, b: 255, a: 1.0 },    // hover focus
  };

  const KIND = { BLOCK: 'block', SECTION: 'section', TRAIT: 'trait' };

  function rgba(c, a) {
    return `rgba(${c.r}, ${c.g}, ${c.b}, ${a == null ? c.a : a})`;
  }

  // Build one canvas-texture for soft circular sprite (used for glow halos and dust)
  function makeGlowTexture(THREE, color) {
    const c = document.createElement('canvas');
    c.width = c.height = 128;
    const ctx = c.getContext('2d');
    const grad = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
    grad.addColorStop(0,   `rgba(${color.r},${color.g},${color.b},1)`);
    grad.addColorStop(0.3, `rgba(${color.r},${color.g},${color.b},0.45)`);
    grad.addColorStop(0.7, `rgba(${color.r},${color.g},${color.b},0.08)`);
    grad.addColorStop(1,   `rgba(${color.r},${color.g},${color.b},0)`);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 128, 128);
    const tex = new THREE.CanvasTexture(c);
    tex.needsUpdate = true;
    return tex;
  }

  // ===== Initial seed topology (S1 / S3 start) =====
  // 5 block-seed nodes; small amount of dust-traits to fill the void.
  function makeSeedData() {
    const nodes = window.BLOCKS.map((b, i) => ({
      id: b.id,
      kind: KIND.BLOCK,
      block: b.id,
      label: b.name,
      state: 'dormant',  // becomes 'active' when block starts, 'consolidated' when done
      size: 6.4,
      _born: 0, _bornStart: -10000,  // already born
    }));
    // a few dust traits floating ambient (not connected to anything)
    for (let i = 0; i < 14; i++) {
      nodes.push({
        id: 'dust-' + i,
        kind: KIND.TRAIT,
        block: null,
        label: '·',
        state: 'dust',
        size: 1.4,
        _born: 1, _bornStart: -10000,
      });
    }
    // No links yet — seeds are isolated. (Block 1 ignites later.)
    return { nodes, links: [] };
  }

  // ===== Controller =====
  class GraphCtl {
    constructor(host, opts = {}) {
      this.host = host;
      this.opts = opts;
      this.THREE = window.THREE;
      this.nodes = [];
      this.links = [];
      this.byId = {};
      this.activeBlock = null;   // currently-active block id
      this.consolidated = new Set();
      this.hoverNode = null;
      this.hoverNeighbors = new Set();
      this.hoverLinks = new Set();
      this.now = performance.now();
      this._onHover = opts.onHover || (() => {});
      this._onClick = opts.onClick || (() => {});
      this._mode = 'seed';

      // Init the graph
      const fg = ForceGraph3D({ extraRenderers: [] })(host)
        .backgroundColor('rgba(0,0,0,0)')      // transparent — CSS provides background
        .showNavInfo(false)
        .nodeRelSize(1)
        .nodeVal(n => n.size || 2)
        .nodeOpacity(1)              // we'll do our own opacity via materials
        .nodeResolution(10)
        .linkColor(() => 'rgba(127,217,255,0.28)')
        .linkOpacity(0.32)
        .linkWidth(0.7)
        .linkCurvature(0.18)         // curved links — more organic
        .linkCurveRotation(link => (link._kind === 'bridge' ? Math.PI/3 : 0))
        .linkDirectionalParticleColor(() => 'rgba(127,217,255,0.98)')
        .linkDirectionalParticleWidth(2.0)
        .linkDirectionalParticleSpeed(0.012)
        .nodeThreeObjectExtend(false)
        .nodeThreeObject(this._buildNodeObj.bind(this))
        .onNodeHover(node => this._handleHover(node))
        .onNodeClick(node => { this._handleHover(node); this._onClick(node); })
        .enableNodeDrag(true)
        .warmupTicks(40)
        .cooldownTime(Infinity);     // never stop — keep it alive (jiggle)

      // Forces tuning: clusters with internal gravity, looser inter-cluster.
      const d3 = window.d3 || fg.d3Force;
      // Charge (repel)
      fg.d3Force('charge').strength(-110).distanceMax(420);
      fg.d3Force('link')
        .distance(link => {
          // Block→Section short, Section→Trait shorter, cross-block longer
          if (link._kind === 'block-section') return 32;
          if (link._kind === 'section-trait') return 18;
          return 60;
        })
        .strength(0.5);
      fg.d3Force('center').strength(0.06);

      // Custom radial-cluster force: each node attracted to its block-seed position
      const clusterForce = (alpha) => {
        const k = 0.04 * alpha;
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

      // Place block-seeds on a pseudo-spiral
      this._placeSeeds();

      // Initial camera
      fg.cameraPosition({ x: 0, y: 60, z: 360 }, { x: 0, y: 0, z: 0 }, 0);

      // Slow auto-rotate
      this._autoRotateRate = 0.0003;
      this._lastInteract = performance.now();

      // Glow textures cache
      this._glowCyan = makeGlowTexture(this.THREE, COLORS.cyan);
      this._glowViola = makeGlowTexture(this.THREE, COLORS.viola);
      this._glowWarm  = makeGlowTexture(this.THREE, COLORS.dormant);

      this.fg = fg;
      this._setData(makeSeedData());

      // Wire ambient rotation + per-frame node-mat updates
      this._tick = this._tick.bind(this);
      requestAnimationFrame(this._tick);

      // Resize
      const onResize = () => this._resize();
      window.addEventListener('resize', onResize);
      this._resize();

      // Soft fog so distant nodes melt into background
      const scene = fg.scene();
      scene.fog = new this.THREE.Fog(0x070809, 240, 900);

      // Ambient starfield — gives depth to empty regions
      this._spawnStarfield();

      // Camera interactions reset rotate timer
      const renderer = fg.renderer();
      ['mousedown','wheel','touchstart'].forEach(ev =>
        renderer.domElement.addEventListener(ev, () => {
          this._lastInteract = performance.now();
        }, { passive: true })
      );

      // Reduce controls noise
      const controls = fg.controls();
      if (controls) {
        controls.rotateSpeed = 0.7;
        controls.zoomSpeed = 0.6;
        controls.panSpeed = 0.6;
      }
    }

    _placeSeeds() {
      // 5 seeds on a pseudo-spiral around origin, biased to camera-facing plane
      const R = 110;
      for (let i = 0; i < 5; i++) {
        const t = i / 5;
        const angle = t * Math.PI * 2 + 0.4;
        const r = R * (0.75 + 0.4 * t);
        const seed = window.BLOCKS[i];
        const node = makeSeedData().nodes.find(n => n.id === seed.id); // we'll set positions in _setData
        // We'll mutate positions in _setData
      }
    }

    _setData(data) {
      this.nodes = data.nodes;
      this.links = data.links;
      this.byId = {};
      for (const n of this.nodes) this.byId[n.id] = n;

      // Position block-seeds on pseudo-spiral
      const R = 130;
      let bi = 0;
      for (const n of this.nodes) {
        if (n.kind === KIND.BLOCK) {
          const t = bi / 5;
          const angle = t * Math.PI * 2 + 0.4;
          const r = R * (0.78 + 0.32 * t);
          n.fx = undefined; n.fy = undefined; n.fz = undefined;
          n.x = Math.cos(angle) * r;
          n.y = (t - 0.5) * 60;
          n.z = Math.sin(angle) * r;
          bi++;
        } else if (n.kind === KIND.TRAIT && !n.block) {
          // ambient dust — scattered far
          if (n.x === undefined) {
            n.x = (Math.random() - 0.5) * 700;
            n.y = (Math.random() - 0.5) * 380;
            n.z = (Math.random() - 0.5) * 700;
          }
        }
      }

      this.fg.graphData(data);
    }

    _resize() {
      const w = this.host.clientWidth || window.innerWidth;
      const h = this.host.clientHeight || window.innerHeight;
      this.fg.width(w).height(h);
    }

    // -- Build a custom Three.js object per node: sphere + stacked halos + (block ring) --
    _buildNodeObj(node) {
      const T = this.THREE;
      const g = new T.Group();

      // Core sphere — higher resolution for block-seeds
      const size = node.size || 2;
      const segs = node.kind === KIND.BLOCK ? 24 : node.kind === KIND.SECTION ? 16 : 12;
      const geom = new T.SphereGeometry(size, segs, segs);
      const colorObj = this._stateColor(node);
      const mat = new T.MeshBasicMaterial({
        color: new T.Color(colorObj.r/255, colorObj.g/255, colorObj.b/255),
        transparent: true,
        opacity: colorObj.a,
        depthWrite: false,
      });
      const mesh = new T.Mesh(geom, mat);
      g.add(mesh);
      node._mesh = mesh;
      node._mat = mat;

      // Inner tight halo
      const haloInner = new T.Sprite(new T.SpriteMaterial({
        map: this._haloTextureFor(node),
        color: 0xffffff,
        transparent: true,
        opacity: this._haloOpacity(node),
        depthWrite: false,
        blending: T.AdditiveBlending,
      }));
      const haloInnerSize = size * this._haloScale(node) * 0.75;
      haloInner.scale.set(haloInnerSize, haloInnerSize, 1);
      g.add(haloInner);
      node._halo = haloInner;

      // Outer wide halo — softer atmosphere
      const haloOuter = new T.Sprite(new T.SpriteMaterial({
        map: this._haloTextureFor(node),
        color: 0xffffff,
        transparent: true,
        opacity: this._haloOpacity(node) * 0.45,
        depthWrite: false,
        blending: T.AdditiveBlending,
      }));
      const haloOuterSize = size * this._haloScale(node) * 1.7;
      haloOuter.scale.set(haloOuterSize, haloOuterSize, 1);
      g.add(haloOuter);
      node._haloOuter = haloOuter;

      // Subtle ring around block-seeds — slow rotation gives "orbit feel"
      if (node.kind === KIND.BLOCK) {
        const ringGeom = new T.RingGeometry(size * 1.9, size * 2.1, 48);
        const ringMat = new T.MeshBasicMaterial({
          color: new T.Color(127/255, 217/255, 255/255),
          transparent: true,
          opacity: 0.08,
          side: T.DoubleSide,
          depthWrite: false,
        });
        const ring = new T.Mesh(ringGeom, ringMat);
        ring.rotation.x = Math.PI / 2.4;  // tilted
        g.add(ring);
        node._ring = ring;
        node._ringMat = ringMat;
      }

      return g;
    }

    _haloTextureFor(node) {
      if (node.state === 'consolidated') return this._glowViola;
      if (node.state === 'active' || node.state === 'born' || node.state === 'block-active') return this._glowCyan;
      return this._glowWarm;
    }

    _haloOpacity(node) {
      if (node.kind === KIND.BLOCK && node.state === 'block-active') return 0.55;
      if (node.kind === KIND.BLOCK && node.state === 'consolidated') return 0.40;
      if (node.kind === KIND.BLOCK) return 0.18;
      if (node.state === 'born') return 0.7;
      if (node.state === 'active') return 0.30;
      if (node.state === 'consolidated') return 0.22;
      return 0;
    }

    _haloScale(node) {
      if (node.kind === KIND.BLOCK) return 5.6;
      if (node.kind === KIND.SECTION) return 4.0;
      return 3.2;
    }

    _stateColor(node) {
      // Hover overrides
      if (this.hoverNode && node === this.hoverNode) return COLORS.white;
      if (this.hoverNode && this.hoverNeighbors.has(node.id)) return COLORS.cyanBright;

      switch (node.state) {
        case 'born':         return COLORS.cyanBright;
        case 'active':       return COLORS.cyan;
        case 'block-active': return COLORS.cyan;
        case 'consolidated': return COLORS.viola;
        case 'dust':         return { r: 245, g: 241, b: 232, a: 0.08 };
        default:             return node.kind === KIND.BLOCK ? COLORS.seed : COLORS.dormant;
      }
    }

    // -- HOVER -------------------------------------------------------------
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
    }

    _refreshAllMaterials() {
      for (const n of this.nodes) {
        if (!n._mat) continue;
        const c = this._stateColor(n);
        let alpha = c.a;
        // dim non-neighbors when hovering
        if (this.hoverNode && n !== this.hoverNode && !this.hoverNeighbors.has(n.id)) {
          alpha = Math.min(alpha, 0.08);
        }
        n._mat.color.setRGB(c.r/255, c.g/255, c.b/255);
        n._mat.opacity = alpha;
        if (n._halo) {
          let ho = this._haloOpacity(n);
          if (this.hoverNode && n !== this.hoverNode && !this.hoverNeighbors.has(n.id)) ho = 0;
          if (this.hoverNode && n === this.hoverNode) ho = 0.95;
          n._halo.material.opacity = ho;
          n._halo.material.map = this._haloTextureFor(n);
        }
        if (n._haloOuter) {
          let ho2 = this._haloOpacity(n) * 0.45;
          if (this.hoverNode && n !== this.hoverNode && !this.hoverNeighbors.has(n.id)) ho2 = 0;
          if (this.hoverNode && n === this.hoverNode) ho2 = 0.55;
          n._haloOuter.material.opacity = ho2;
          n._haloOuter.material.map = this._haloTextureFor(n);
        }
        if (n._ringMat) {
          let ro = n.state === 'block-active' ? 0.20 : n.state === 'consolidated' ? 0.16 : 0.07;
          if (this.hoverNode && n !== this.hoverNode && !this.hoverNeighbors.has(n.id)) ro = 0;
          n._ringMat.opacity = ro;
          // ring color: cyan when active, viola when consolidated
          if (n.state === 'consolidated') n._ringMat.color.setRGB(168/255, 156/255, 255/255);
          else n._ringMat.color.setRGB(127/255, 217/255, 255/255);
        }
      }
      // Update link opacity globally based on hover
      this.fg.linkColor((link) => {
        if (!this.hoverNode) return 'rgba(127,217,255,0.28)';
        return this.hoverLinks.has(link) ? 'rgba(127,217,255,0.8)' : 'rgba(127,217,255,0.04)';
      });
    }

    // -- Per-frame tick --------------------------------------------------
    _tick(t) {
      this.now = t;

      // Auto-rotation when idle
      if (t - this._lastInteract > 1800) {
        const cam = this.fg.camera();
        const rate = this._autoRotateRate;
        const r = Math.hypot(cam.position.x, cam.position.z);
        const ang = Math.atan2(cam.position.z, cam.position.x) + rate;
        cam.position.x = Math.cos(ang) * r;
        cam.position.z = Math.sin(ang) * r;
        cam.lookAt(0, 0, 0);
      }

      // Per-node animations (germinate scale-in, pulse for 'born', halo breathing)
      for (const n of this.nodes) {
        if (!n._mesh) continue;
        let scale = 1;

        if (n._bornStart != null && t > n._bornStart) {
          const dt = (t - n._bornStart);
          if (dt < 600) {
            // ease-out cubic
            const k = 1 - Math.pow(1 - dt/600, 3);
            scale = 0.0 + 1.05 * k;
          } else if (dt < 1800 && n.state === 'born') {
            // pulse 1.2s
            scale = 1 + 0.10 * Math.sin((dt - 600) / 1200 * Math.PI * 2);
          } else if (n.state === 'born') {
            // transition to 'active'
            n.state = 'active';
            const c = this._stateColor(n);
            if (n._mat) {
              n._mat.color.setRGB(c.r/255, c.g/255, c.b/255);
              n._mat.opacity = c.a;
            }
            if (n._halo) n._halo.material.opacity = this._haloOpacity(n);
          }
        }

        // Active state subtle breathing
        if (n.state === 'active' && n.kind === KIND.TRAIT) {
          scale *= 1 + 0.04 * Math.sin(t / 700 + (n._phase || 0));
        }

        // Block-seed breathing
        if (n.kind === KIND.BLOCK) {
          const breathe = 1 + 0.03 * Math.sin(t / 1400 + (n._phase || 0));
          scale *= breathe;
        }

        n._mesh.scale.setScalar(scale);
        if (n._halo) {
          const baseHalo = this._haloScale(n) * (n.size || 2) * 0.75;
          n._halo.scale.set(baseHalo * (0.95 + 0.1 * Math.sin(t/900 + (n._phase||0))), baseHalo, 1);
        }
        if (n._haloOuter) {
          const baseHaloOut = this._haloScale(n) * (n.size || 2) * 1.7;
          n._haloOuter.scale.set(
            baseHaloOut * (0.97 + 0.06 * Math.sin(t/1300 + (n._phase||0))),
            baseHaloOut * (0.97 + 0.06 * Math.cos(t/1300 + (n._phase||0))),
            1
          );
        }
        if (n._ring) {
          // ring slowly rotates around its local Z (which appears tilted)
          n._ring.rotation.z = (n._phase || 0) + t * 0.00018;
        }
      }

      // Starfield drift — subtle parallax
      if (this._starfield) {
        this._starfield.rotation.y = t * 0.000012;
      }

      requestAnimationFrame(this._tick);
    }

    // -- Public API used by app.jsx --------------------------------------

    // Get current state of a block-seed
    getBlockState(blockId) {
      return this.byId[blockId] ? this.byId[blockId].state : null;
    }

    // Activate a block: ignite the seed cyan, soft-zoom camera to it.
    startBlock(blockId) {
      const seed = this.byId[blockId];
      if (!seed) return;
      seed.state = 'block-active';
      seed.size = 8;  // grow ~30%
      this.activeBlock = blockId;

      // Re-add node (rebuild three obj) — easier: just refresh materials
      this._refreshNodeMeshSize(seed);
      this._refreshAllMaterials();

      // Ignition shockwave (cyan)
      this._spawnShockwave(seed, { color: { r: 127, g: 217, b: 255 } });

      // Soft-zoom camera toward this seed cluster
      const distance = 240;
      const lookAt = { x: seed.x, y: seed.y, z: seed.z };
      const dir = {
        x: seed.x === 0 ? 1 : seed.x, y: seed.y, z: seed.z === 0 ? 1 : seed.z
      };
      const dlen = Math.hypot(dir.x, dir.y, dir.z) || 1;
      const camPos = {
        x: seed.x + (dir.x/dlen) * distance,
        y: seed.y + 30,
        z: seed.z + (dir.z/dlen) * distance,
      };
      this.fg.cameraPosition(camPos, lookAt, 1500);
    }

    _refreshNodeMeshSize(n) {
      if (!n._mesh) return;
      // Replace geometry to reflect new size
      n._mesh.geometry.dispose();
      n._mesh.geometry = new this.THREE.SphereGeometry(n.size || 2, 12, 12);
    }

    // Add new section + trait nodes (germinated) bound to a section.
    // payload: { sectionId, traits: ['t-12','t-13'], block }
    germinate({ block, sectionId, sectionName, traits }) {
      const data = { nodes: this.nodes.slice(), links: this.links.slice() };

      // Ensure section node exists
      let section = this.byId[sectionId];
      if (!section) {
        section = {
          id: sectionId, kind: KIND.SECTION, block,
          label: sectionName || sectionId,
          state: 'born',
          size: 3.2,
          _bornStart: performance.now(),
          _phase: Math.random() * 6.28,
        };
        // Position near block seed with small offset
        const seed = this.byId[block];
        const r = 26 + Math.random() * 10;
        const theta = Math.random() * Math.PI * 2;
        const phi = (Math.random() - 0.5) * 0.8;
        section.x = seed.x + Math.cos(theta) * Math.cos(phi) * r;
        section.y = seed.y + Math.sin(phi) * r;
        section.z = seed.z + Math.sin(theta) * Math.cos(phi) * r;
        data.nodes.push(section);
        data.links.push({ source: block, target: sectionId, _kind: 'block-section' });
      }

      // Cinematic camera micro-pulse toward the section/cluster being grown
      this._cameraMicroPulse({ x: section.x, y: section.y, z: section.z }, 0.08, 1500);

      // Stagger trait germination (80ms each, max 5)
      const list = traits.slice(0, 5);
      list.forEach((tid, i) => {
        setTimeout(() => {
          if (this.byId[tid]) return;
          const meta = (window.TRAITS || []).find(t => t.id === tid) || {};
          const trait = {
            id: tid, kind: KIND.TRAIT, block,
            label: meta.label || ('tratto ' + tid),
            desc: meta.desc,
            section: sectionId,
            state: 'born',
            size: 1.8 + Math.random() * 0.6,
            _bornStart: performance.now(),
            _phase: Math.random() * 6.28,
          };
          // place near section
          const s = this.byId[sectionId] || this.byId[block];
          const r = 12 + Math.random() * 8;
          const theta = Math.random() * Math.PI * 2;
          const phi = (Math.random() - 0.5) * 0.9;
          trait.x = s.x + Math.cos(theta) * Math.cos(phi) * r;
          trait.y = s.y + Math.sin(phi) * r;
          trait.z = s.z + Math.sin(theta) * Math.cos(phi) * r;

          const cur = { nodes: this.nodes.slice(), links: this.links.slice() };
          cur.nodes.push(trait);
          // 1-2 links: to section, and maybe to a sibling trait
          cur.links.push({ source: sectionId, target: tid, _kind: 'section-trait' });
          // Particles transient (handled via linkDirectionalParticles update below)
          const sibs = cur.nodes.filter(n => n.section === sectionId && n.id !== tid && n.kind === KIND.TRAIT);
          if (sibs.length && Math.random() < 0.5) {
            const sib = sibs[Math.floor(Math.random()*sibs.length)];
            cur.links.push({ source: sib.id, target: tid, _kind: 'trait-trait' });
          }
          this._setData(cur);

          // Set transient particles on the new link
          this.fg.linkDirectionalParticles(l => {
            if (l.target && (l.target.id === tid || l.target === tid)) return 2;
            return 0;
          });
          setTimeout(() => {
            this.fg.linkDirectionalParticles(0);
          }, 4000);

        }, i * 80);
      });

      this._setData(data);
    }

    // When a block completes: wipe cluster from center→edge from cyan→viola.
    consolidateBlock(blockId, done) {
      const cluster = this.nodes.filter(n => n.block === blockId);
      const seed = this.byId[blockId];

      // Cinematic shockwave: expanding torus from the seed
      this._spawnShockwave(seed);

      cluster.forEach(n => {
        const dx = (n.x - seed.x), dy = (n.y - seed.y), dz = (n.z - seed.z);
        const d = Math.hypot(dx, dy, dz);
        const delay = Math.min(900, d * 14);
        setTimeout(() => {
          n.state = 'consolidated';
          if (n._mat) {
            const c = COLORS.viola;
            n._mat.color.setRGB(c.r/255, c.g/255, c.b/255);
            n._mat.opacity = c.a;
          }
          if (n._halo) {
            n._halo.material.map = this._glowViola;
            n._halo.material.opacity = this._haloOpacity(n);
          }
          if (n._haloOuter) {
            n._haloOuter.material.map = this._glowViola;
            n._haloOuter.material.opacity = this._haloOpacity(n) * 0.45;
          }
        }, delay);
      });

      // Stabilize block-seed bigger
      setTimeout(() => {
        seed.state = 'consolidated';
        seed.size = 7;
        this._refreshNodeMeshSize(seed);
        // Camera: pull back & frame the next block too
        const nextIx = window.BLOCKS.findIndex(b => b.id === blockId) + 1;
        const nextSeed = nextIx < window.BLOCKS.length ? this.byId[window.BLOCKS[nextIx].id] : null;
        let look = { x: 0, y: 0, z: 0 };
        if (nextSeed) {
          look = { x: (seed.x + nextSeed.x)/2, y: (seed.y + nextSeed.y)/2, z: (seed.z + nextSeed.z)/2 };
        }
        const cam = { x: look.x * 0.4, y: 70, z: 360 };
        this.fg.cameraPosition(cam, look, 1800);

        this.consolidated.add(blockId);
        if (done) setTimeout(done, 1200);
      }, 1200);
    }

    // Expanding ring of light from a position — used on block-complete and ignition.
    _spawnShockwave(seed, opts = {}) {
      const T = this.THREE;
      const color = opts.color || { r: 168, g: 156, b: 255 };
      const geom = new T.RingGeometry(2, 3, 64);
      const mat = new T.MeshBasicMaterial({
        color: new T.Color(color.r/255, color.g/255, color.b/255),
        transparent: true, opacity: 0.9,
        side: T.DoubleSide,
        depthWrite: false,
        blending: T.AdditiveBlending,
      });
      const ring = new T.Mesh(geom, mat);
      ring.position.set(seed.x, seed.y, seed.z);
      // face the camera roughly
      const cam = this.fg.camera();
      ring.lookAt(cam.position.x, cam.position.y, cam.position.z);
      this.fg.scene().add(ring);

      const start = performance.now();
      const duration = 1600;
      const tick = () => {
        const dt = performance.now() - start;
        const p = dt / duration;
        if (p >= 1) {
          this.fg.scene().remove(ring);
          geom.dispose(); mat.dispose();
          return;
        }
        const ease = 1 - Math.pow(1 - p, 3);
        const scale = 1 + ease * 30;
        ring.scale.setScalar(scale);
        mat.opacity = 0.9 * (1 - p);
        requestAnimationFrame(tick);
      };
      tick();
    }

    // Briefly lerp the camera toward a target then back — used on germination.
    _cameraMicroPulse(targetPos, intensity = 0.06, duration = 1400) {
      // Use fg.cameraPosition() for proper tweening that doesn't fight controls.
      const cur = this.fg.cameraPosition();
      const start = { x: cur.x, y: cur.y, z: cur.z };
      const biased = {
        x: start.x + (targetPos.x - start.x) * intensity,
        y: start.y + (targetPos.y - start.y) * intensity,
        z: start.z + (targetPos.z - start.z) * intensity,
      };
      const half = Math.floor(duration / 2);
      // Forward to bias, looking at targetPos slightly
      this.fg.cameraPosition(biased, {
        x: targetPos.x * 0.4, y: targetPos.y * 0.4, z: targetPos.z * 0.4
      }, half);
      // Back to start
      setTimeout(() => {
        this.fg.cameraPosition(start, { x: 0, y: 0, z: 0 }, duration - half);
      }, half);
      // suppress auto-rotate while this is running
      this._lastInteract = performance.now() + duration;
    }

    // Genesi animation phases.
    startGenesisPhase1() {
      this.fg.linkColor(() => 'rgba(127,217,255,0.92)').linkOpacity(0.92);
      this.fg.linkDirectionalParticles(4);
      this.fg.linkDirectionalParticleSpeed(0.018);
      this.fg.linkDirectionalParticleWidth(2.6);
      // Progressively thicken links — links pulsing alive
      let t = 0;
      const thicken = () => {
        t += 0.05;
        if (t > 1) return;
        this.fg.linkWidth(0.7 + t * 2.1);
        setTimeout(thicken, 60);
      };
      thicken();
    }
    startGenesisPhase2() {
      // Camera move to baricenter, faster particles
      this.fg.cameraPosition({ x: 0, y: 30, z: 220 }, { x: 0, y: 0, z: 0 }, 2500);
      this.fg.linkDirectionalParticleSpeed(0.030);
      this.fg.linkDirectionalParticleWidth(3.4);
    }
    startGenesisPhase3() {
      // Slow Z rotation handled by auto-rotate; emerge solid at center
      this._autoRotateRate = 0.0012;
      // Dim the network so the crystal reads against it
      for (const n of this.nodes) {
        if (!n._mat) continue;
        n._mat.opacity = Math.min(n._mat.opacity, 0.18);
        if (n._halo) n._halo.material.opacity = Math.min(n._halo.material.opacity, 0.12);
        if (n._haloOuter) n._haloOuter.material.opacity = Math.min(n._haloOuter.material.opacity, 0.06);
      }
      this.fg.linkOpacity(0.14);
      this.fg.linkWidth(0.6);
      this.fg.linkColor(() => 'rgba(168,156,255,0.25)');
      // Frame the crystal
      this.fg.cameraPosition({ x: 0, y: 10, z: 130 }, { x: 0, y: 0, z: 0 }, 2000);
      this._spawnCrystal();
    }
    _spawnCrystal() {
      const T = this.THREE;
      if (this._crystal) return;
      const group = new T.Group();

      // SHELL 1: outer cyan wireframe icosahedron (largest)
      const outerGeom = new T.IcosahedronGeometry(26, 1);
      const outerMat = new T.MeshBasicMaterial({
        color: new T.Color(127/255, 217/255, 255/255),
        wireframe: true,
        transparent: true, opacity: 0,
        depthWrite: false,
      });
      const outer = new T.Mesh(outerGeom, outerMat);
      group.add(outer);

      // SHELL 2: mid viola octahedron (counter-rotating)
      const midGeom = new T.OctahedronGeometry(18, 0);
      const midMat = new T.MeshBasicMaterial({
        color: new T.Color(168/255, 156/255, 255/255),
        wireframe: true,
        transparent: true, opacity: 0,
        depthWrite: false,
      });
      const mid = new T.Mesh(midGeom, midMat);
      group.add(mid);

      // SHELL 3: inner solid (warm-white core)
      const coreGeom = new T.IcosahedronGeometry(8, 1);
      const coreMat = new T.MeshBasicMaterial({
        color: new T.Color(255/255, 250/255, 240/255),
        transparent: true, opacity: 0,
        depthWrite: false,
      });
      const core = new T.Mesh(coreGeom, coreMat);
      group.add(core);

      // Glow halo sprite (bloom-like)
      const glowTex = makeGlowTexture(T, { r: 127, g: 217, b: 255, a: 1 });
      const glow = new T.Sprite(new T.SpriteMaterial({
        map: glowTex,
        color: 0xffffff,
        transparent: true, opacity: 0,
        depthWrite: false,
        blending: T.AdditiveBlending,
      }));
      glow.scale.set(150, 150, 1);
      group.add(glow);

      // Particle ring orbiting around crystal — 80 points on a torus
      const ringCount = 90;
      const ringPos = new Float32Array(ringCount * 3);
      const ringPhase = new Float32Array(ringCount);
      const baseR = 40;
      for (let i = 0; i < ringCount; i++) {
        const t = (i / ringCount) * Math.PI * 2;
        const wobble = Math.random() * 0.4;
        const r = baseR + wobble * 8;
        ringPos[i*3]   = Math.cos(t) * r;
        ringPos[i*3+1] = (Math.random() - 0.5) * 4;
        ringPos[i*3+2] = Math.sin(t) * r;
        ringPhase[i] = t;
      }
      const ringGeom = new T.BufferGeometry();
      ringGeom.setAttribute('position', new T.BufferAttribute(ringPos, 3));
      const ringMat = new T.PointsMaterial({
        size: 1.8,
        map: glowTex,
        color: new T.Color(127/255, 217/255, 255/255),
        transparent: true, opacity: 0,
        depthWrite: false,
        blending: T.AdditiveBlending,
        sizeAttenuation: true,
      });
      const ringPoints = new T.Points(ringGeom, ringMat);
      group.add(ringPoints);

      // 12 thin emanating rays — long cylinders pointing outward
      const rays = [];
      for (let i = 0; i < 12; i++) {
        const len = 70;
        const rayGeom = new T.CylinderGeometry(0.05, 0.6, len, 8, 1, true);
        const rayMat = new T.MeshBasicMaterial({
          color: new T.Color(127/255, 217/255, 255/255),
          transparent: true, opacity: 0,
          depthWrite: false,
          blending: T.AdditiveBlending,
          side: T.DoubleSide,
        });
        const ray = new T.Mesh(rayGeom, rayMat);
        // Orient radially: rotate to point outward in a random direction
        const theta = (i / 12) * Math.PI * 2;
        const phi = (Math.random() - 0.5) * 0.6;
        const dir = new T.Vector3(
          Math.cos(theta) * Math.cos(phi),
          Math.sin(phi),
          Math.sin(theta) * Math.cos(phi)
        );
        // Position so the cylinder STARTS at origin and extends outward
        ray.position.copy(dir.clone().multiplyScalar(len/2));
        // Align cylinder's Y axis with dir
        const up = new T.Vector3(0,1,0);
        ray.quaternion.setFromUnitVectors(up, dir.clone().normalize());
        rays.push({ mesh: ray, mat: rayMat, dir });
        group.add(ray);
      }

      this.fg.scene().add(group);
      this._crystal = group;
      this._crystalMats = { outer: outerMat, mid: midMat, core: coreMat, glow: glow.material, ring: ringMat };
      this._crystalRays = rays;
      this._crystalRing = ringPoints;
      this._crystalRingGeom = ringGeom;
      this._crystalRingPhase = ringPhase;
      this._crystalShells = { outer, mid, core };

      const start = performance.now();
      const animate = () => {
        if (!this._crystal) return;
        const dt = performance.now() - start;

        // Counter-rotation
        outer.rotation.x = dt / 2400;
        outer.rotation.y = dt / 2000;
        mid.rotation.x = -dt / 1700;
        mid.rotation.z = dt / 2200;
        core.rotation.x = dt / 1000;
        core.rotation.y = dt / 1200;

        // Pulsing scale on the whole group
        const pulse = 1 + 0.035 * Math.sin(dt / 700);
        group.scale.setScalar(pulse);

        // Fade-in over ~3.5s
        const fade = Math.min(1, dt / 3500);
        outerMat.opacity = fade * 0.92;
        midMat.opacity   = fade * 0.78;
        coreMat.opacity  = fade * 0.85;
        glow.material.opacity = fade * 0.55;
        ringMat.opacity = fade * 0.85;
        rays.forEach((r, i) => {
          // ray opacity pulses individually so they shimmer
          const phase = (dt / 800) + i * 0.7;
          r.mat.opacity = fade * (0.18 + 0.25 * Math.abs(Math.sin(phase)));
        });

        // Animate ring points: each point drifts along the orbit
        const posAttr = ringGeom.attributes.position;
        for (let i = 0; i < ringCount; i++) {
          const t = ringPhase[i] + dt * 0.0009;
          const r = baseR + Math.sin(t * 3 + i) * 3.5;
          posAttr.array[i*3]   = Math.cos(t) * r;
          posAttr.array[i*3+1] = Math.sin(t * 5 + i * 0.3) * 5;
          posAttr.array[i*3+2] = Math.sin(t) * r;
        }
        posAttr.needsUpdate = true;

        // Group itself rotates slowly on Z
        group.rotation.z = dt * 0.0002;

        if (dt < 60000) requestAnimationFrame(animate);
      };
      animate();
    }

    // Programmatic reset to seed state.
    resetToSeed() {
      this._setData(makeSeedData());
      this.activeBlock = null;
      this.consolidated.clear();
      if (this._crystal) {
        this.fg.scene().remove(this._crystal);
        this._crystal = null;
        this._crystalRays = null;
        this._crystalRing = null;
      }
      this.fg.linkOpacity(0.32);
      this.fg.linkWidth(0.7);
      this.fg.linkColor(() => 'rgba(127,217,255,0.28)');
      this.fg.linkDirectionalParticles(0);
      this.fg.linkDirectionalParticleSpeed(0.012);
      this.fg.linkDirectionalParticleWidth(2.0);
      this._autoRotateRate = 0.0003;
      this._refreshAllMaterials();
      this.fg.cameraPosition({ x: 0, y: 60, z: 360 }, { x: 0, y: 0, z: 0 }, 800);
    }

    // Ambient starfield — gives the void some depth.
    _spawnStarfield() {
      const T = this.THREE;
      const N = 800;
      const positions = new Float32Array(N * 3);
      const colors = new Float32Array(N * 3);
      const sizes = new Float32Array(N);
      for (let i = 0; i < N; i++) {
        // Distribute on a sphere far from origin
        const r = 700 + Math.random() * 1100;
        const theta = Math.random() * Math.PI * 2;
        const phi = Math.acos(2 * Math.random() - 1);
        positions[i*3]   = r * Math.sin(phi) * Math.cos(theta);
        positions[i*3+1] = r * Math.cos(phi) * 0.45;  // flatten to wide disc
        positions[i*3+2] = r * Math.sin(phi) * Math.sin(theta);
        // 95% warm-white, 5% cool cyan
        const tone = Math.random();
        if (tone < 0.04) {
          colors[i*3]=127/255; colors[i*3+1]=217/255; colors[i*3+2]=255/255;
        } else if (tone < 0.08) {
          colors[i*3]=168/255; colors[i*3+1]=156/255; colors[i*3+2]=255/255;
        } else {
          colors[i*3]=245/255; colors[i*3+1]=241/255; colors[i*3+2]=232/255;
        }
        sizes[i] = 0.7 + Math.random() * 1.6;
      }
      const geom = new T.BufferGeometry();
      geom.setAttribute('position', new T.BufferAttribute(positions, 3));
      geom.setAttribute('color', new T.BufferAttribute(colors, 3));
      geom.setAttribute('size', new T.BufferAttribute(sizes, 1));

      // Simple shader for round, soft, distance-attenuated stars
      const tex = makeGlowTexture(T, { r: 255, g: 255, b: 255, a: 1 });
      const mat = new T.PointsMaterial({
        size: 2.4,
        map: tex,
        transparent: true,
        depthWrite: false,
        vertexColors: true,
        opacity: 0.55,
        blending: T.AdditiveBlending,
        sizeAttenuation: true,
      });
      const points = new T.Points(geom, mat);
      points.renderOrder = -1;
      this.fg.scene().add(points);
      this._starfield = points;
    }

    // ===== Build the complete consolidated network (for S8) =====
    populateFull() {
      // Wipe existing dynamic stuff
      if (this._crystal) { this.fg.scene().remove(this._crystal); this._crystal = null; }
      const nodes = [];
      const links = [];

      // 5 block-seeds, consolidated state, on the pseudo-spiral
      const R = 130;
      const blockNodes = {};
      window.BLOCKS.forEach((b, i) => {
        const t = i / 5;
        const angle = t * Math.PI * 2 + 0.4;
        const r = R * (0.78 + 0.32 * t);
        const n = {
          id: b.id, kind: KIND.BLOCK, block: b.id, label: b.name,
          state: 'consolidated',
          size: 7,
          x: Math.cos(angle) * r,
          y: (t - 0.5) * 60,
          z: Math.sin(angle) * r,
          _phase: Math.random() * 6.28,
          _bornStart: -10000,
        };
        nodes.push(n);
        blockNodes[b.id] = n;
      });

      // Sections clustered around their block
      const sectionNodes = {};
      window.SECTIONS.forEach((s) => {
        const seed = blockNodes[s.block];
        const r = 26 + Math.random() * 10;
        const theta = Math.random() * Math.PI * 2;
        const phi = (Math.random() - 0.5) * 0.8;
        const n = {
          id: s.id, kind: KIND.SECTION, block: s.block, label: s.name,
          state: 'consolidated',
          size: 3.4,
          x: seed.x + Math.cos(theta) * Math.cos(phi) * r,
          y: seed.y + Math.sin(phi) * r,
          z: seed.z + Math.sin(theta) * Math.cos(phi) * r,
          _phase: Math.random() * 6.28,
          _bornStart: -10000,
        };
        nodes.push(n);
        sectionNodes[s.id] = n;
        links.push({ source: s.block, target: s.id, _kind: 'block-section' });
      });

      // Traits orbiting their section
      const traitsBySection = {};
      window.TRAITS.forEach((tr) => {
        const sec = sectionNodes[tr.section];
        if (!sec) return;
        const r = 12 + Math.random() * 8;
        const theta = Math.random() * Math.PI * 2;
        const phi = (Math.random() - 0.5) * 0.9;
        const n = {
          id: tr.id, kind: KIND.TRAIT, block: sec.block, section: tr.section,
          label: tr.label, desc: tr.desc,
          state: 'consolidated',
          size: 1.9 + Math.random() * 0.5,
          x: sec.x + Math.cos(theta) * Math.cos(phi) * r,
          y: sec.y + Math.sin(phi) * r,
          z: sec.z + Math.sin(theta) * Math.cos(phi) * r,
          _phase: Math.random() * 6.28,
          _bornStart: -10000,
        };
        nodes.push(n);
        (traitsBySection[tr.section] = traitsBySection[tr.section] || []).push(n);
        links.push({ source: tr.section, target: tr.id, _kind: 'section-trait' });
      });

      // Inter-trait links within a section (sibling triangulation)
      Object.values(traitsBySection).forEach(arr => {
        if (arr.length < 2) return;
        for (let i = 0; i < arr.length - 1; i++) {
          if (Math.random() < 0.55) {
            links.push({ source: arr[i].id, target: arr[i+1].id, _kind: 'trait-trait' });
          }
        }
      });

      // A few inter-cluster "bridge" links — cross-block thin connections.
      // (the brief says "i blocchi restano regioni separate ma connesse")
      const bridgePairs = [
        ['B1','B2'], ['B2','B3'], ['B3','B4'], ['B4','B5'], ['B1','B5'], ['B2','B4']
      ];
      bridgePairs.forEach(([a, b]) => {
        // pick a random section in each
        const sa = window.SECTIONS.filter(s => s.block === a);
        const sb = window.SECTIONS.filter(s => s.block === b);
        if (!sa.length || !sb.length) return;
        const A = sa[Math.floor(Math.random()*sa.length)].id;
        const B = sb[Math.floor(Math.random()*sb.length)].id;
        links.push({ source: A, target: B, _kind: 'bridge' });
      });

      this._setData({ nodes, links });
      this.consolidated = new Set(window.BLOCKS.map(b => b.id));

      // Render style: consolidated link palette (viola tint) + slow auto-rotate
      this.fg.linkOpacity(0.36);
      this.fg.linkWidth(0.7);
      this.fg.linkColor(() => 'rgba(168,156,255,0.34)');
      this.fg.linkDirectionalParticles(0);
      this._autoRotateRate = 0.0004;

      // Camera: pull back to frame the whole constellation
      this.fg.cameraPosition({ x: 0, y: 80, z: 460 }, { x: 0, y: 0, z: 0 }, 1800);

      // Force refresh so materials apply consolidated colors
      setTimeout(() => this._refreshAllMaterials(), 30);
    }

    // Lookup a node by id (for external panels).
    getNode(id) { return this.byId[id] || null; }
  }

  window.makeGraph = function (host, opts) { return new GraphCtl(host, opts); };
})();
