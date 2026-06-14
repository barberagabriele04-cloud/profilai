"""Derivazione di una rappresentazione a grafo del ProfileRegistry.

Mappa ogni elemento del registry (sezioni, campi estratti, evidenze, misconcezioni,
osservazioni aperte) in nodi+link che il frontend 3D renderizza come schema vivo.

Il grafo NON è uno snapshot decorativo: la sua densità riflette letteralmente la
ricchezza dei dati estratti dal colloquio. Un colloquio appena iniziato mostra
5 blocchi dormant e 13 sezioni pallide; un colloquio completo mostra ~80-120 nodi
collegati che rappresentano: campi dati, esempi concreti, misconcezioni, lacune.

Tipi di nodo:
  block          — uno dei 5 blocchi del protocollo (5 sempre)
  section        — una delle 13 sezioni 0-12 (13 sempre)
  field          — una chiave di section.data (dimensione estratta)
  evidence       — un esempio concreto citato dall'utente nel colloquio
  misconception  — una misconcezione rilevata (auto-correggibile)
  gap            — una lacuna o tecnica evidence-based che l'utente NON usa
  observation    — un punto aperto cross-section (to_deepen / contradiction)

Stati di un nodo (riflettono la pipeline):
  dormant      — il blocco/sezione non è ancora stato toccato
  active       — il blocco/sezione è quello corrente o ha dati parziali
  consolidated — il blocco/sezione è chiuso, o l'item è "evidence" (irreversibile)
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.protocol.blocks import BLOCK_TITLES, SECTION_TITLES, SECTION_TO_BLOCK, human_label
from app.schemas.enums import Block
from app.schemas.registry import ProfileRegistry


# ============================================================
#  Pydantic schemas (response del nuovo endpoint)
# ============================================================


class GraphNode(BaseModel):
    id: str
    kind: str   # block | section | field | evidence | misconception | gap | observation
    label: str
    block: int | None = None
    section: str | None = None
    state: str   # dormant | active | consolidated
    confidence: str | None = None
    detail: str | None = None    # tooltip / hover text


class GraphLink(BaseModel):
    source: str
    target: str
    kind: str   # block-section | section-field | section-evidence | section-misconception
                # | section-gap | section-observation | ring | bridge


class GraphStats(BaseModel):
    blocks: int
    sections_with_data: int
    fields: int
    evidence: int
    misconceptions: int
    gaps: int
    observations: int


class GraphResponse(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    links: list[GraphLink] = Field(default_factory=list)
    stats: GraphStats


# ============================================================
#  Builder
# ============================================================


# Chiavi del data dict che NON devono diventare nodi "field" (sono container, non
# dimensioni; gli elementi al loro interno diventano nodi di altri tipi).
_NON_FIELD_KEYS = {"misconceptions"}

# Chiavi specifiche da promuovere a nodo "gap" invece che "field"
_GAP_KEYS = {"high_impact_gaps", "gaps", "fragility_signals", "overload_signals"}


def _truncate(s: str, n: int = 60) -> str:
    s = str(s).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def _summary_of_value(v: Any) -> str:
    if isinstance(v, list):
        return ", ".join(_truncate(str(x), 30) for x in v[:3]) + ("…" if len(v) > 3 else "")
    if isinstance(v, dict):
        return _truncate(", ".join(f"{k}={v[k]}" for k in list(v)[:2]), 60)
    return _truncate(str(v), 80)


def build_graph(registry: ProfileRegistry) -> GraphResponse:
    nodes: list[GraphNode] = []
    links: list[GraphLink] = []

    blocks_completed = registry.blocks_completed
    current_block = registry.current_block

    # ---------- 1. BLOCCHI (5 fissi) ----------
    for b in (1, 2, 3, 4, 5):
        if b <= blocks_completed:
            state = "consolidated"
        elif b == current_block:
            state = "active"
        else:
            state = "dormant"
        nodes.append(GraphNode(
            id=f"B{b}",
            kind="block",
            label=BLOCK_TITLES[b],
            block=b,
            state=state,
        ))

    # Anello decorativo fra blocchi adiacenti
    for i in range(5):
        links.append(GraphLink(
            source=f"B{i+1}",
            target=f"B{((i+1) % 5) + 1}",
            kind="ring",
        ))

    # ---------- 2. SEZIONI (13 fisse: 0-12) ----------
    for sid in SECTION_TITLES:
        block: Block = SECTION_TO_BLOCK.get(sid, 1)
        snap = registry.sections.get(sid)
        if snap and snap.completed:
            state = "consolidated"
        elif snap and snap.data:
            state = "active"
        elif sid == registry.current_section:
            state = "active"
        else:
            state = "dormant"
        nodes.append(GraphNode(
            id=f"S{sid}",
            kind="section",
            label=SECTION_TITLES[sid],
            block=block,
            section=sid,
            state=state,
            confidence=snap.confidence if snap else None,
        ))
        links.append(GraphLink(source=f"B{block}", target=f"S{sid}", kind="block-section"))

    # ---------- 3. FIELDS (chiavi del data dict di ogni sezione) ----------
    for sid, snap in registry.sections.items():
        block = SECTION_TO_BLOCK.get(sid)
        if block is None or not snap.data:
            continue
        for key, value in snap.data.items():
            if key in _NON_FIELD_KEYS:
                continue
            kind = "gap" if key in _GAP_KEYS else "field"
            # I gap diventano un nodo per ogni voce della lista (non un singolo nodo container)
            if kind == "gap" and isinstance(value, list):
                for i, item in enumerate(value):
                    gid = f"G{sid}.{key}.{i}"
                    nodes.append(GraphNode(
                        id=gid,
                        kind="gap",
                        label=_truncate(str(item), 40),
                        block=block,
                        section=sid,
                        state="consolidated" if snap.completed else "active",
                        confidence=snap.confidence,
                        detail=f"{human_label(key)}: {item}",
                    ))
                    links.append(GraphLink(source=f"S{sid}", target=gid, kind="section-gap"))
            else:
                fid = f"F{sid}.{key}"
                nodes.append(GraphNode(
                    id=fid,
                    kind=kind,
                    label=human_label(key),
                    block=block,
                    section=sid,
                    state="consolidated" if snap.completed else "active",
                    confidence=snap.confidence,
                    detail=_summary_of_value(value),
                ))
                links.append(GraphLink(source=f"S{sid}", target=fid, kind="section-field"))

    # ---------- 4. EVIDENCE (esempi concreti citati dall'utente) ----------
    for i, ev in enumerate(registry.evidence_log):
        block = SECTION_TO_BLOCK.get(ev.section)
        if block is None:
            continue
        eid = f"E{i}"
        nodes.append(GraphNode(
            id=eid,
            kind="evidence",
            label=_truncate(ev.quote, 40),
            block=block,
            section=ev.section,
            state="consolidated",
            detail=ev.quote,
        ))
        links.append(GraphLink(source=f"S{ev.section}", target=eid, kind="section-evidence"))

    # ---------- 5. MISCONCEPTIONS ----------
    misc_idx = 0
    for sid, snap in registry.sections.items():
        block = SECTION_TO_BLOCK.get(sid)
        if block is None:
            continue
        misconceptions = snap.data.get("misconceptions") if snap.data else None
        if not isinstance(misconceptions, list):
            continue
        for m in misconceptions:
            if not isinstance(m, dict):
                continue
            topic = m.get("topic", "?")
            believes = m.get("what_user_believes", "")
            reality = m.get("likely_reality", "")
            mid = f"M{misc_idx}"
            misc_idx += 1
            nodes.append(GraphNode(
                id=mid,
                kind="misconception",
                label=_truncate(topic, 36),
                block=block,
                section=sid,
                state="consolidated",
                confidence=m.get("confidence"),
                detail=f"crede: {believes}\nrealtà probabile: {reality}",
            ))
            links.append(GraphLink(source=f"S{sid}", target=mid, kind="section-misconception"))

    # ---------- 6. OBSERVATIONS aperte (cross-section, agganciate al block corrente) ----------
    obs = registry.open_observations
    obs_block = registry.current_block  # le observations sono "live" → ancorate al blocco attivo
    for i, item in enumerate(obs.to_deepen):
        oid = f"O.deepen.{i}"
        nodes.append(GraphNode(
            id=oid,
            kind="observation",
            label=_truncate(item, 36),
            block=obs_block,
            state="active",
            detail=f"da approfondire: {item}",
        ))
        links.append(GraphLink(source=f"B{obs_block}", target=oid, kind="section-observation"))
    for i, item in enumerate(obs.contradictions):
        oid = f"O.contra.{i}"
        nodes.append(GraphNode(
            id=oid,
            kind="observation",
            label=_truncate(item, 36),
            block=obs_block,
            state="active",
            detail=f"possibile contraddizione: {item}",
        ))
        links.append(GraphLink(source=f"B{obs_block}", target=oid, kind="section-observation"))

    # ---------- 7. BRIDGES inter-block (decorativi, fissi) ----------
    for src, dst in (("B1", "B3"), ("B2", "B4"), ("B3", "B5")):
        links.append(GraphLink(source=src, target=dst, kind="bridge"))

    stats = GraphStats(
        blocks=5,
        sections_with_data=sum(1 for s in registry.sections.values() if s.data),
        fields=sum(1 for n in nodes if n.kind == "field"),
        evidence=sum(1 for n in nodes if n.kind == "evidence"),
        misconceptions=sum(1 for n in nodes if n.kind == "misconception"),
        gaps=sum(1 for n in nodes if n.kind == "gap"),
        observations=sum(1 for n in nodes if n.kind == "observation"),
    )

    return GraphResponse(nodes=nodes, links=links, stats=stats)
