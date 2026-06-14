"""Generazione del 'Riassunto di stato' formattato per pausa cross-sessione.

Formato definito in questionario_profilo_apprendimento_v3.md (sezione "Riassunto di stato").
Permette all'utente di copiare/incollare in una nuova chat per riprendere.
"""

from app.schemas.enums import Block
from app.schemas.registry import ProfileRegistry

_BLOCK_TITLES = {
    1: "Punto di partenza e cosa sai già",
    2: "Come studi e quali tecniche usi",
    3: "Perché lo fai e come regge la tua testa",
    4: "Come ti organizzi, come affronti il nuovo, cosa ti aiuta",
    5: "Cosa pensi di te, passioni, obiettivi, contesto",
}


def _section_summary_line(section_id: str, data: dict) -> str:
    if not data:
        return f"  • Sezione {section_id}: (nessun dato strutturato ancora)"
    keys = list(data.keys())[:5]
    snippets = []
    for k in keys:
        v = data[k]
        if isinstance(v, list):
            v_str = ", ".join(str(x) for x in v[:3]) + ("..." if len(v) > 3 else "")
        else:
            v_str = str(v)[:80]
        snippets.append(f"{k}={v_str}")
    return f"  • Sezione {section_id}: " + "; ".join(snippets)


def build_state_summary(registry: ProfileRegistry) -> str:
    last_block = registry.blocks_completed
    next_block: Block | None = (
        registry.current_block if registry.blocks_completed < 5 else None
    )

    lines = [
        "═══════════════════════════════════════════",
        "RIASSUNTO DI STATO — PROFILAZIONE APPRENDIMENTO",
        "═══════════════════════════════════════════",
        "",
        f"📌 ULTIMO BLOCCO COMPLETATO: {f'Blocco {last_block}' if last_block else 'nessuno (sei in {registry.current_block})'}",
        f"📌 PROSSIMO BLOCCO: {f'Blocco {next_block} — {_BLOCK_TITLES[next_block]}' if next_block else 'colloquio completo'}",
        "",
        "—— DATI RACCOLTI FINORA ——",
        "",
        f"[DOMINIO]: {registry.domain or '(non ancora dichiarato)'}",
    ]

    if registry.sections.get("0"):
        s0 = registry.sections["0"].data
        hours = s0.get("hours_per_week", "?")
        dist = s0.get("distribution", "")
        lines.append(f"[CONTESTO]: {hours} ore/sett, {dist}")

    lines.append("")

    block_to_sections = {
        1: ["0", "1"],
        2: ["2", "3"],
        3: ["4", "5"],
        4: ["6", "7", "8"],
        5: ["9", "10", "11", "12"],
    }
    block_titles = {
        1: "Punto di partenza e conoscenze pregresse",
        2: "Come studia e tecniche",
        3: "Motivazione e carico cognitivo",
        4: "Organizzazione, approccio, preferenze",
        5: "Mindset, passioni, obiettivi, contesto",
    }

    for b in range(1, 6):
        if b > registry.current_block:
            break
        lines.append(f"[BLOCCO {b} — {block_titles[b]}]")
        for sid in block_to_sections[b]:
            snap = registry.sections.get(sid)
            if snap:
                lines.append(_section_summary_line(sid, snap.data))
        lines.append("")

    if registry.evidence_log:
        lines.append("[ESEMPI CONCRETI CITATI DALL'UTENTE]")
        for ev in registry.evidence_log[-8:]:
            quote = ev.quote[:120] + ("..." if len(ev.quote) > 120 else "")
            lines.append(f"  • (sez {ev.section}) «{quote}»")
        lines.append("")

    obs = registry.open_observations
    if obs.to_deepen or obs.contradictions or obs.unverified_data_markers:
        lines.append("—— OSSERVAZIONI APERTE ——")
        for x in obs.to_deepen:
            lines.append(f"🟡 da approfondire: {x}")
        for x in obs.contradictions:
            lines.append(f"🔴 possibile contraddizione: {x}")
        for x in obs.unverified_data_markers:
            lines.append(f"⚪ dato non verificato: {x}")
        lines.append("")

    lines.extend(
        [
            "—— ISTRUZIONI PER RIPRENDERE ——",
            "",
            "Sei un LLM che sta conducendo un questionario di profilazione",
            "dell'apprendimento. Riprendi dal blocco indicato sopra seguendo le regole",
            "del protocollo. Saluta brevemente, riassumi in 2 righe dove eravamo,",
            "e parti con la prima domanda del nuovo blocco.",
            "",
            "═══════════════════════════════════════════",
        ]
    )

    return "\n".join(lines)
