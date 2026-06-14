"""MockLLMClient — risposte canned per testare la UI senza chiamare Anthropic.

Attivato impostando MOCK_LLM=true nel .env. Tutte le chiamate restituiscono risposte
plausibili che imitano la forma reale (testo per il colloquio, tool_use per F3 / F5
step 1, testo SKILL.md per F5 step 2). Costo: $0. Il contenuto è dummy.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.llm.client import LLMResponse, LLMUsage, _log_call


_INTERVIEW_REPLIES = [
    "Capito. Da quanto tempo ci stai dietro?",
    "Bene. Cosa sai già fare in questo campo? Dimmi una cosa concreta.",
    "Ok. Quante ore alla settimana ci dedichi davvero?",
    "Mi racconti un esempio concreto degli ultimi giorni?",
    "Ti viene in mente una situazione recente in cui ti sei sentito così?",
    "Capito. Quando l'hai usato l'ultima volta?",
    "E cosa invece ti confonde sempre, anche dopo averlo studiato?",
    "Bene. Dimmi una cosa che pensi di sapere davvero bene.",
    "Ok. Cosa hai fatto ieri sera quando stavi studiando?",
    "Quando ti sei accorto di non aver capito, com'è andata?",
    "Mi fai un esempio della settimana scorsa?",
    "Ok. Cosa ti fa partire la voglia di rimetterti a studiare?",
    "Quando capita un momento di stanchezza, cosa fai di solito?",
    "Mi descrivi com'è organizzata la tua scrivania adesso?",
    "Bene. Quando ti è venuto in mente questo collegamento?",
    "Capito. Una cosa che ti appassiona fuori dallo studio?",
    "Mi racconti l'ultima volta che hai sbagliato qualcosa di importante?",
    "C'è qualcuno con cui parli di quello che stai studiando?",
    "Un episodio in cui ti sei sentito davvero ingranato, com'era?",
    "Ti sembra che ci sia qualcosa del tuo modo di studiare che non ho ancora colto?",
]

TURNS_PER_BLOCK = 6
"""Turni utente prima del riassunto di fine blocco. Tenuto corto per testare la UI rapidamente."""

_BLOCK_SECTIONS = {
    1: ["0", "1"],
    2: ["2", "3"],
    3: ["4", "5"],
    4: ["6", "7", "8"],
    5: ["9", "10", "11", "12"],
}

_BLOCK_PATTERN = re.compile(r"BLOCCO CORRENTE:\s*(\d)")
_extraction_call_counter = {"n": 0}
_session_user_turns: dict[str, int] = {}
"""session_id → conteggio cumulativo dei turni utente reali (esclude primer e regenerate).
Mantenuto qui perché il conversation_log viene troncato dalla sliding-window compression."""


def _count_user_turns(messages: list[dict[str, Any]]) -> int:
    return sum(1 for m in messages if m.get("role") == "user")


def _block_summary(block: int) -> str:
    closing = "il Profilo finale" if block >= 5 else f"il Blocco {block + 1}"
    return (
        f"📋 RIASSUNTO BLOCCO {block} — Sintesi simulata\n"
        f"Hai raccontato come ti muovi: emergono alcune costanti, restano da chiarire altri punti.\n"
        f"🟢 Cosa è emerso: un paio di esempi concreti, un ritmo settimanale dichiarato.\n"
        f"🟡 Cosa vorrei capire meglio: come ti regoli quando ti accorgi di non aver capito.\n\n"
        f"Vuoi:\n"
        f"a) andare avanti con {closing}\n"
        f"b) una pausa breve\n"
        f"c) fermarci e riprendere un'altra volta?"
    )


def _interview_text(messages: list[dict[str, Any]], session_id: str | None, purpose: str) -> str:
    last_user = next(
        (m.get("content", "") for m in reversed(messages) if m.get("role") == "user"),
        "",
    )
    is_primer_open = isinstance(last_user, str) and last_user.startswith("Apri il colloquio")
    is_primer_resume = isinstance(last_user, str) and last_user.startswith("Riprendi il colloquio")
    if is_primer_open:
        return (
            "Ciao. Iniziamo un colloquio per capire come impari meglio. "
            "Faccio una domanda alla volta. Su cosa vuoi essere capito meglio?"
        )
    if is_primer_resume:
        return "Bentornato. Riprendiamo da dove eravamo. Mi racconti l'ultima cosa su cui hai lavorato?"

    # Conteggio robusto contro la sliding-window compression: cumulativo per session_id,
    # incrementato solo su purpose=="interview" (non su "regenerate" → stesso turno).
    key = session_id or "_default"
    if purpose == "interview":
        _session_user_turns[key] = _session_user_turns.get(key, 0) + 1
    n_user = _session_user_turns.get(key, 1)

    if n_user % TURNS_PER_BLOCK == 0:
        block = min(5, n_user // TURNS_PER_BLOCK)
        return _block_summary(block)
    return _INTERVIEW_REPLIES[(n_user - 1) % len(_INTERVIEW_REPLIES)]


def _detect_block(system_blocks: list[Any]) -> int:
    for sb in system_blocks:
        m = _BLOCK_PATTERN.search(getattr(sb, "text", "") or "")
        if m:
            return int(m.group(1))
    return 1


_SECTION_MOCK_DATA: dict[str, dict[str, Any]] = {
    "0":  {"level": "intermedio", "hours_per_week": 10, "distribution": "qualche sera + weekend", "domain": "diritto privato"},
    "1":  {"summary": "basi solide nei concetti centrali; zone nebulose sull'avanzato",
            "strengths": ["regole base", "atti giuridici semplici"],
            "gaps": ["responsabilità precontrattuale", "negozio vs contratto"]},
    "2":  {"monitoring": "si accorge a posteriori",
            "monitoring_accuracy": "media",
            "planning": "settimanale flessibile",
            "reflection": "dopo gli errori"},
    "3":  {"currently_used": ["rilettura", "riassunti", "mappe"],
            "rereading_proportion": 7,
            "retrieval_practice": "evitato",
            "spaced_practice": "informale",
            "interleaving": "saltuario",
            "high_impact_gaps": ["richiamo attivo", "pratica distribuita"]},
    "4":  {"predominant_type": "identificata con elementi di esterna",
            "narrative_description": "studio per obiettivo proprio con fondo esterno",
            "autonomy_satisfaction": "media",
            "competence_satisfaction": "media",
            "relatedness_satisfaction": "bassa",
            "fragility_signals": ["scoraggiamento dopo errore"],
            "recovery_patterns": ["pausa fisica"]},
    "5":  {"attention_span_minutes": 30,
            "overload_signals": ["rileggere senza capire", "fatica dopo 3-4 passaggi"],
            "preferred_chunk_size": "30 min",
            "recovery_time": "pausa breve"},
    "6":  {"organization_system": "Google Calendar discontinuo",
            "consistency": "media",
            "planning_followthrough": "salta per imprevisti",
            "boredom_management": "spezza in micro-sessioni"},
    "7":  {"tendency": "strategico con scivolamenti",
            "contextual_variation": "più profondo nei temi appassionanti"},
    "8":  {"for_abstract": "esempio prima della definizione",
            "for_procedural": "esempio svolto poi imitazione",
            "for_relational": "tabelle a confronto",
            "avoided_formats": ["audio puro lungo", "video lunghi"]},
    "9":  {"intelligence_belief": "mista",
            "narrative": "lavoro conta, talento aiuta"},
    "10": {"passions": ["calcio", "tennis", "cinema italiano"],
            "expert_in": ["tattica calcistica"],
            "preferred_example_types": ["analogie sportive", "casi di cronaca"]},
    "11": {"primary": "padronanza-approccio",
            "challenge_seeking": "cerca sfide da solo",
            "failure_response": "auto-critico poi riprende",
            "easy_success_response": "si insospettisce"},
    "12": {"declared_constraints": ["ansia da prestazione auto-riportata"],
            "supportive_history": "primo anno con gruppo di studio",
            "blocking_episodes": "due esami rimandati l'anno scorso",
            "formative_experiences": ["professore che valorizzava il dialogo"]},
}

_EVIDENCE_QUOTES = [
    "Stamattina ho aperto il libro e dopo 20 minuti rileggevo senza capire.",
    "Ieri sera ho fatto un esercizio sulla rappresentanza e mi sono confuso tra diretta e indiretta.",
    "Ho riletto il capitolo 3 volte e ho fatto un riassunto, poi l'ho riletto.",
    "Mi è successo questo mese: ho ripreso il programma e dopo 2 settimane ho mollato.",
    "L'ultima volta che ho studiato ho pensato 'non sono portato per questo'.",
    "Il professore del primo anno mi disse: il diritto è un linguaggio, va parlato.",
    "Ho capito la causa del contratto col caso del 'matrimonio per gioco'.",
    "Ieri ho cammminato per capire un passaggio difficile, da fermo perdevo il filo.",
]


def _build_extraction_tool_input(block: int) -> dict[str, Any]:
    n = _extraction_call_counter["n"]
    _extraction_call_counter["n"] += 1
    sections = _BLOCK_SECTIONS.get(block, ["0"])
    section_id = sections[n % len(sections)]
    # Dati strutturati realistici (per dimostrare la densità del grafo)
    data = dict(_SECTION_MOCK_DATA.get(section_id, {"summary": f"sezione {section_id}"}))
    quote = _EVIDENCE_QUOTES[n % len(_EVIDENCE_QUOTES)]
    return {
        "section_id": section_id,
        "data": data,
        "confidence": "media",
        "new_evidence": [
            {"section": section_id, "quote": quote},
        ],
        "section_completed": (n % 3 == 2),
    }


def _build_mock_profile(domain: str = "dominio di prova") -> dict[str, Any]:
    return {
        "version": "1.0",
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "user_identifier": "anon-mock",
        "domain": domain,
        "context": {
            "level": "intermedio",
            "hours_per_week": 10,
            "distribution": "qualche sera + weekend",
        },
        "prior_knowledge": {
            "summary": "Ha basi solide nei concetti centrali; alcune zone restano nebulose.",
            "strengths": ["concetti base", "applicazione di regole semplici"],
            "gaps": ["temi avanzati che richiedono casistica"],
            "misconceptions": [],
            "confidence": "media",
        },
        "metacognition": {
            "monitoring": "Si accorge a posteriori di non aver capito.",
            "monitoring_accuracy": "media",
            "planning": "Pianifica a settimana, in modo flessibile.",
            "reflection": "Riflette dopo gli errori, raramente in itinere.",
            "confidence": "media",
        },
        "study_strategies": {
            "currently_used": ["rilettura", "riassunti"],
            "rereading_proportion": 7,
            "retrieval_practice": "Quasi assente, percepita come faticosa.",
            "spaced_practice": "Solo accenni informali.",
            "interleaving": "Saltuariamente.",
            "high_impact_gaps": ["richiamo attivo regolare", "pratica distribuita"],
            "confidence": "media",
        },
        "motivation": {
            "predominant_type": "identificata con elementi di esterna",
            "narrative_description": "Studia per un obiettivo che riconosce come proprio, ma con un fondo esterno.",
            "autonomy_satisfaction": "media",
            "competence_satisfaction": "media",
            "relatedness_satisfaction": "bassa",
            "fragility_signals": ["scoraggiamento dopo errori"],
            "recovery_patterns": ["pausa fisica breve"],
            "confidence": "media",
        },
        "cognitive_load": {
            "attention_span_minutes": 30,
            "overload_signals": ["rileggere senza capire", "fatica dopo i primi passaggi"],
            "preferred_chunk_size": "30 minuti per blocco",
            "recovery_time": "Una pausa breve in genere basta.",
            "confidence": "media",
        },
        "conscientiousness": {
            "organization_system": "Calendario digitale usato in modo discontinuo.",
            "consistency": "media",
            "planning_followthrough": "A volte salta i piani per imprevisti.",
            "boredom_management": "Spezza in sessioni brevi.",
            "confidence": "media",
        },
        "approach": {
            "tendency": "strategico con derive verso il superficiale",
            "contextual_variation": "Più profondo nei temi che lo appassionano.",
            "confidence": "media",
        },
        "presentation_preferences": {
            "for_abstract": "esempio prima della definizione",
            "for_procedural": "vede un esempio svolto, poi prova",
            "for_relational": "tabelle a confronto",
            "avoided_formats": ["audio puro lungo"],
            "note": "Preferenze contestuali, NON identità sensoriali (no VARK)",
            "confidence": "media",
        },
        "mindset": {
            "intelligence_belief": "mista",
            "narrative": "Crede nel lavoro ma riconosce l'aiuto del talento.",
            "confidence": "media",
        },
        "personal_interests": {
            "passions": ["sport", "cinema"],
            "expert_in": ["calcio"],
            "preferred_example_types": ["analogie sportive", "casi concreti"],
            "confidence": "media",
        },
        "goal_orientation": {
            "primary": "padronanza-approccio",
            "challenge_seeking": "Cerca compiti sfidanti quando è da solo.",
            "failure_response": "Si critica, poi prova a riprendere.",
            "easy_success_response": "Si insospettisce.",
            "confidence": "media",
        },
        "context_and_constraints": {
            "declared_constraints": ["ansia da prestazione auto-riportata"],
            "supportive_history": "Buon ricordo del primo anno con gruppo di studio.",
            "blocking_episodes": "Periodo di blocco dopo esami rimandati.",
            "formative_experiences": ["professore che ha valorizzato il dialogo"],
            "confidence": "media",
        },
        "recommendations": {
            "start_doing": "Introdurre brevi sessioni di richiamo attivo dopo ogni studio.",
            "stop_or_reduce": "Ridurre la quota di rilettura quando dà solo sensazione di sicurezza.",
            "modify": "Sostituire una parte delle riletture con auto-spiegazione a voce alta.",
            "rationale": "Il profilo mostra forte presenza di rilettura e poco richiamo attivo.",
        },
        "uncertainty_notes": [
            "Frequenza reale di pratica distribuita poco verificata.",
            "Rete di confronto con altri studenti poco esplorata.",
        ],
        "interview_metadata": {
            "blocks_completed": 5,
            "spread_across_sessions": False,
            "language": "it",
            "interview_quality": "media",
        },
    }


def _find_template() -> Path | None:
    for root in (
        Path(__file__).parent.parent.parent.parent,
        Path(__file__).parent.parent.parent,
        Path.cwd(),
    ):
        tpl = root / "SKILL.md.template"
        if tpl.is_file():
            return tpl
    return None


def _meta_from_user_msg(user_msg: str, key: str, default: str = "") -> str:
    m = re.search(rf"- {re.escape(key)}:\s*(.+)", user_msg)
    return m.group(1).strip() if m else default


def _fill_template_skill_md(user_msg: str) -> str:
    template_path = _find_template()
    if template_path is None:
        return "---\nname: profilo-apprendimento-mock\ndescription: profilo mock\n---\n\n# SKILL.md mock (template non trovato)\n"

    text = template_path.read_text(encoding="utf-8")

    json_match = re.search(r"```json\s*\n(.*?)\n```", user_msg, re.DOTALL)
    if json_match:
        profile_json_str = json_match.group(1)
    else:
        profile_json_str = json.dumps(
            {"learning_profile": _build_mock_profile()}, indent=2, ensure_ascii=False
        )

    replacements = {
        "{{user_slug}}": _meta_from_user_msg(user_msg, "user_slug", "anon-mock"),
        "{{user_name_or_anonymous}}": _meta_from_user_msg(
            user_msg, "user_name_or_anonymous", "un utente anonimo"
        ),
        "{{domain}}": _meta_from_user_msg(user_msg, "domain", "dominio di prova"),
        "{{generated_date}}": _meta_from_user_msg(
            user_msg, "generated_date", datetime.now(UTC).strftime("%Y-%m-%d")
        ),
        "{{version}}": _meta_from_user_msg(user_msg, "version", "1.0"),
        "{{blocks_completed}}": _meta_from_user_msg(user_msg, "blocks_completed", "5"),
        "{{interview_quality}}": _meta_from_user_msg(user_msg, "interview_quality", "media"),
        "{{next_update_suggestion}}": _meta_from_user_msg(
            user_msg, "next_update_suggestion", "tra 3-6 mesi"
        ),
        "{{summary_paragraph}}": (
            "Questo profilo è generato in modalità mock: i contenuti sono dummy e servono "
            "soltanto per verificare il rendering della UI. La persona descritta studia con "
            "costanza discontinua, ha basi solide ma poche tecniche di richiamo attivo. Ama "
            "esempi concreti e analogie tratte da sport e cinema. La motivazione è "
            "identificata, con un fondo di obbligo esterno. Apre alle critiche, fatica "
            "quando si sente sola davanti al materiale. Il colloquio è simulato."
        ),
        "{{key_point_1}}": "Parti sempre da un esempio concreto, poi sali alla regola.",
        "{{key_point_2}}": "Proponi micro-domande di richiamo invece di riepiloghi passivi.",
        "{{key_point_3}}": "Sessioni brevi (~30 min) con pause programmate.",
        "{{key_point_4}}": "Quando spieghi un concetto astratto, prova un'analogia sportiva.",
        "{{key_point_5}}": "Non rispecchiare etichette identitarie: usa il profilo in silenzio.",
        "{{adaptation_table_rows}}": "\n".join(
            [
                "| ama esempi concreti | apri con un caso, poi la definizione |",
                "| poco richiamo attivo | inserisci 1-2 domande di richiamo per concetto |",
                "| attenzione ~30 min | proponi blocchi brevi con pause |",
                "| ansia da prestazione | tono caldo, evita pressione |",
                "| analogie sportive | usa esempi da calcio/tennis quando utile |",
                "| poca pratica distribuita | proponi mini-ripassi a 24/72 ore |",
                "| rilettura prevalente | sostituiscine una parte con auto-spiegazione |",
                "| studio in solitudine | offri uno spazio di confronto verbale |",
            ]
        ),
        "{{prior_knowledge_narrative}}": (
            "Ha basi sicure nei concetti fondamentali del proprio dominio e sa applicare regole "
            "ricorrenti senza esitare. Alcune zone più avanzate, soprattutto quelle che chiedono "
            "casistica, restano nebulose: lo dichiara senza fatica.\n\n**Confidenza Claude**: media."
        ),
        "{{misconceptions_list}}": "Nessuna misconcezione rilevata nel colloquio (modalità mock).",
        "{{metacognition_narrative}}": (
            "Si accorge dopo, non durante, di non aver capito. Pianifica a grandi linee e raramente "
            "ricontrolla in corsa.\n\n**Confidenza Claude**: media."
        ),
        "{{strategies_used}}": "- rilettura\n- riassunti scritti\n- qualche mappa",
        "{{strategies_gaps}}": (
            "- richiamo attivo regolare\n- pratica distribuita nel tempo\n"
            "- alternanza tra argomenti correlati"
        ),
        "{{motivation_narrative}}": (
            "La motivazione dichiarata è prevalentemente identificata: studia per un obiettivo "
            "che riconosce come proprio, con un sottofondo di obbligo. Autonomia e percezione di "
            "competenza sono discrete, la dimensione relazionale è più debole.\n\n"
            "**Confidenza Claude**: media."
        ),
        "{{cognitive_load_narrative}}": (
            "Tiene una buona soglia attorno ai 30 minuti, dopo emerge il segnale del rileggere "
            "senza capire. Recupera con pause brevi.\n\n**Confidenza Claude**: media."
        ),
        "{{conscientiousness_narrative}}": (
            "Usa un calendario in modo discontinuo. Quando perde slancio tende a spezzare il "
            "compito in piccoli pezzi.\n\n**Confidenza Claude**: media."
        ),
        "{{approach_narrative}}": (
            "Per natura strategico, ma su argomenti aridi scivola al superficiale. Più profondo "
            "dove c'è interesse personale.\n\n**Confidenza Claude**: media."
        ),
        "{{presentation_preferences_narrative}}": (
            "Per i concetti astratti preferisce vedere un esempio prima della definizione. Per "
            "le procedure si appoggia a un esempio svolto. Evita audio puri lunghi.\n\n"
            "**Confidenza Claude**: media."
        ),
        "{{mindset_narrative}}": (
            "Crede che l'intelligenza sia in parte plastica: il lavoro conta, ma anche il "
            "talento aiuta.\n\n**Confidenza Claude**: media."
        ),
        "{{interests_list}}": "- calcio\n- tennis\n- cinema italiano",
        "{{expertise_areas}}": "- calcio (terminologia tattica)",
        "{{example_types}}": "- analogie sportive\n- casi concreti\n- aneddoti tratti dalla cronaca",
        "{{goal_orientation_narrative}}": (
            "Orientato alla padronanza in approccio: cerca compiti sfidanti se sente di poter "
            "lavorare in autonomia.\n\n**Confidenza Claude**: media."
        ),
        "{{context_and_constraints_narrative}}": (
            "Auto-dichiarata un'ansia da prestazione, soprattutto agli orali. Esperienze "
            "positive ricordate: un gruppo di studio del primo anno.\n\n"
            "**Confidenza Claude**: media."
        ),
        "{{recommendation_start}}": "Inserire 1-2 domande di richiamo attivo al termine di ogni sessione.",
        "{{recommendation_stop}}": "Ridurre la rilettura quando produce solo sensazione di sicurezza.",
        "{{recommendation_modify}}": (
            "Trasformare una parte dei riassunti scritti in auto-spiegazioni a voce alta."
        ),
        "{{uncertainty_notes}}": (
            "- Frequenza reale di pratica distribuita: poco verificata.\n"
            "- Qualità dell'organizzazione settimanale: dati incerti.\n"
            "- Rete di confronto con altri studenti: poco esplorata."
        ),
        "{{profile_json}}": profile_json_str,
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text


class _MockBlock:
    def __init__(self, type_: str, **rest: Any) -> None:
        self.type = type_
        for k, v in rest.items():
            setattr(self, k, v)


class _MockUsage:
    input_tokens = 10
    output_tokens = 20
    cache_read_input_tokens = 0
    cache_creation_input_tokens = 0


class _MockMessage:
    def __init__(self, content_blocks: list[_MockBlock]) -> None:
        self.content = content_blocks
        self.usage = _MockUsage()


class MockLLMClient:
    """Drop-in replacement di LLMClient che non chiama Anthropic.

    Le risposte sono canned, dipendenti dal `purpose` e (per il colloquio) dal numero
    di turni utente passato in `messages`.
    """

    async def complete(self, **kwargs: Any) -> LLMResponse:
        purpose = kwargs.get("purpose") or "mock"
        model = kwargs.get("model", "mock")
        tool_choice = kwargs.get("tool_choice")
        messages = kwargs.get("messages") or []
        system_blocks = kwargs.get("system_blocks") or []

        text = ""
        if tool_choice:
            tool_name = tool_choice.get("name")
            if tool_name == "record_extraction":
                tool_input: dict[str, Any] = _build_extraction_tool_input(_detect_block(system_blocks))
            elif tool_name == "record_learning_profile":
                last_msg = messages[-1].get("content", "") if messages else ""
                mm = re.search(r'"domain"\s*:\s*"([^"]*)"', last_msg)
                domain = mm.group(1) if mm and mm.group(1) else "dominio di prova"
                tool_input = _build_mock_profile(domain=domain)
            else:
                tool_input = {}
            raw = _MockMessage([_MockBlock("tool_use", name=tool_name, input=tool_input)])
        else:
            if purpose in ("interview", "regenerate"):
                text = _interview_text(messages, kwargs.get("session_id"), purpose)
            elif purpose == "conversation_summary":
                text = (
                    "Riassunto telegrafico (mock): l'utente ha dichiarato dominio e ritmo; "
                    "esempi concreti citati: 1; punti vaghi: organizzazione settimanale."
                )
            elif purpose == "synthesis_step2":
                last_msg = messages[-1].get("content", "") if messages else ""
                text = _fill_template_skill_md(last_msg)
            elif purpose == "validation_fix":
                # Restituisci il file di input invariato (assumiamo che il mock generi già file validi).
                last_msg = messages[-1].get("content", "") if messages else ""
                m = re.search(r"FILE ATTUALE:\s*```markdown\s*\n(.*?)\n```", last_msg, re.DOTALL)
                text = m.group(1) if m else "(mock: nessun file da correggere)"
            else:
                text = "Risposta mock."
            raw = _MockMessage([_MockBlock("text", text=text)])

        usage = LLMUsage(
            input_tokens=10,
            output_tokens=20,
            cache_read_tokens=0,
            cache_write_tokens=0,
            cost_usd=0.0,
        )

        db_session = kwargs.get("db_session")
        if db_session is not None:
            await _log_call(
                db_session,
                user_id=kwargs.get("user_id"),
                session_id=kwargs.get("session_id"),
                purpose=purpose,
                model=model,
                usage=usage,
                duration_ms=1,
                error=None,
            )

        return LLMResponse(text=text, raw=raw, usage=usage, model=model, duration_ms=1)
