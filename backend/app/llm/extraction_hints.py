"""Hints per Haiku su cosa estrarre per ciascuna sezione del questionario.

Ogni hint è una stringa compatta in italiano che descrive i campi attesi per
quella sezione, con tipi e valori controllati. Pilota l'estrazione strutturata
mantenendo lo schema (Pydantic LearningProfile) come fonte autorevole della
normalizzazione finale (F5-step1).

NON tradurre in inglese: italiano è il linguaggio operativo del progetto e
mantiene allineamento col questionario e l'output finale.
"""

SECTION_HINTS: dict[str, str] = {
    "0": (
        "Punto di partenza. Estrai: domain (str, una sola materia/competenza/lingua), "
        "level (principiante/intermedio/avanzato — inferito), hours_per_week (int 0-168), "
        "distribution (str, es. 'a strappi'/'quotidiana'/'concentrata in 1-2 giorni'), "
        "duration_started (str libera, es. '8 mesi'), reasons (list di motivazioni dichiarate, "
        "anche superficiali e profonde insieme)."
    ),
    "1": (
        "Conoscenze pregresse. Estrai: things_can_do (list), things_cannot_do_yet (list), "
        "topics_confidently_known (list), topics_confused (list), past_wrong_belief (str|None, "
        "una cosa di cui era sicuro e poi era sbagliata), successful_without_explanation (str|None). "
        "Annota possibili MISCONCEZIONI sotto 'misconceptions': list di {topic, what_user_believes, "
        "likely_reality (deducila ma marca confidence 'media/bassa' se incerto), confidence}."
    ),
    "2": (
        "Come studia davvero. Estrai: first_10_min_behavior (str), goal_setting_per_session "
        "(bool|str), monitoring_signal (str, come capisce se sta capendo), monitoring_accuracy "
        "('alta'/'media'/'bassa' — basata sull'auto-dichiarato 'penso di sapere e poi sbaglio'), "
        "fail_self_assessment_frequency (int 0-10 / 'pensavo di sapere e poi sbagliato' su 10 volte), "
        "mind_wander_recovery (str), post_study_reflection (str, 'sì/no/raramente'), "
        "attribution_on_failure (str, es. 'colpa mia'/'sfortuna'/'metodo')."
    ),
    "3": (
        "Strategie di studio. Estrai: currently_used (list, es. ['rilettura','sottolineatura',"
        "'mappe']), rereading_proportion (int 0-10), retrieval_practice (str — 'non usata'/"
        "'occasionale'/'sistematica'), spaced_practice (str), interleaving (str), "
        "knowledge_of_terms ('sì/no/parziale' per ripasso a distanza e testarsi attivamente), "
        "high_impact_gaps (list, dedotta — strategie efficaci che NON usa, es. "
        "'retrieval practice','spaced','self-explanation','interleaving')."
    ),
    "4": (
        "Motivazione. Estrai: chosen_phrase (str, lettera scelta a-f in 4.1 + frase), "
        "predominant_type (uno tra: amotivazione/esterna/introiettata/identificata/integrata/"
        "intrinseca; ammessa combinazione 'X con elementi di Y'), narrative_description (str), "
        "autonomy (str: alta/media/bassa), competence (str: alta/media/bassa), "
        "relatedness (str: alta/media/bassa — studia da solo/in gruppo, ha qualcuno con cui parla), "
        "fragility_signals (list, cosa fa cadere la motivazione), recovery_patterns (list)."
    ),
    "5": (
        "Carico cognitivo. Estrai: attention_span_minutes (int), mind_wander_detection_timing "
        "(str, 'subito'/'dopo qualche minuto'/'dopo molto'), forget_after_reading_frequency (str, "
        "es. 'quotidiano'/'settimanale'), reaction_to_step_overload (str), preferred_chunk_size "
        "('quadro generale poi dettagli'/'un passo alla volta'/'misto'), recovery_time (str), "
        "overload_signals (list), specific_overload_topic (str|None)."
    ),
    "6": (
        "Coscienziosità. Estrai: organization_system (str), consistency (alta/media/bassa), "
        "planning_followthrough (str, es. 'parte forte si sfilaccia'), unmet_intentions_per_week "
        "(int|str), what_wins (str, cosa vince sull'altro quando salta), study_space (str), "
        "boredom_management (str — come fa con compiti noiosi necessari), task_switching "
        "('finisce'/'molte aperte'/'inizia con slancio')."
    ),
    "7": (
        "Approccio. Estrai: first_action_on_new (lettera a-e in 7.1: 'definizione'/'perché'/"
        "'collegamento'/'utilità'/'avanti'), exam_target (lettera a-c: 'passare'/'imparare'/"
        "'capire a fondo'), goes_beyond_curriculum (bool|str + esempi), critical_reading "
        "(bool|str + esempi), tendency (profondo/superficiale/strategico/misto), "
        "contextual_variation (str)."
    ),
    "8": (
        "Preferenze di presentazione (CONTESTUALI, NON identitarie). Estrai: best_for_abstract "
        "(str, es. 'esempi prima della definizione'), best_for_procedural (str, es. 'caso svolto "
        "poi regola'), best_for_relational (str, es. 'tabelle a colonne'/'mappe'), avoided_formats "
        "(list, es. ['video lunghi','audio puro']), avoided_reasons (str|None), recently_bored_by "
        "(str|None)."
    ),
    "9": (
        "Mindset. Estrai: intelligence_belief (uno tra: fissa/mista/plastica; ammessa formulazione "
        "'mista più verso fissa'), narrative (str, episodi citati), reaction_to_difficulty (str), "
        "talent_vs_work_ratio (str)."
    ),
    "10": (
        "Passioni e agganci. Estrai: passions (list 3+), expert_in (list — quali sa spiegare bene), "
        "noticed_cross_links (str|None — collegamenti tra passioni e studio), preferred_example_types "
        "(list — storici/reali/tecnici/controintuitivi/divertenti/sportivi), memorable_example_from_past "
        "(str|None)."
    ),
    "11": (
        "Orientamento agli obiettivi. Estrai: primary (padronanza-approccio/padronanza-evitamento/"
        "performance-approccio/performance-evitamento), narrative_choice (lettera a-d di 11.1), "
        "failure_response (str), easy_success_response (str), challenge_seeking (str: alta/media/"
        "bassa, anche contesto-dipendente)."
    ),
    "12": (
        "Contesto e vincoli (SOLO AUTO-DICHIARAZIONI). Estrai: declared_constraints (list — lavoro, "
        "famiglia, salute, ansia, ADHD/dislessia/diagnosi auto-riportate). MAI inferire diagnosi non "
        "dichiarate. supportive_history (str|None), blocking_episodes (str|None), recovery_method "
        "(str|None), formative_experiences (list — persone/libri/episodi), unprompted_additions "
        "(str|None — risposta a 12.5)."
    ),
}


def get_hints_for_block(section_ids: list[str]) -> str:
    """Concatena hints di tutte le sezioni del blocco corrente."""
    parts = []
    for sid in section_ids:
        hint = SECTION_HINTS.get(sid)
        if hint:
            parts.append(f"--- Sezione {sid} ---\n{hint}")
    return "\n\n".join(parts)
