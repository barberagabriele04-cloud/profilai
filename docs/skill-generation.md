# Generazione del SKILL.md di profilo — documentazione tecnica

Questo documento spiega come il programma esterno deve generare il file `SKILL.md` di profilo personale a partire dai dati raccolti nel colloquio strutturato.

## Flusso complessivo

```
[Programma esterno: app di colloquio]
       │
       │  conduce il colloquio in 5 blocchi (anche su più sessioni)
       │  raccoglie risposte, costruisce knowledge base interna
       │
       ▼
[Knowledge base utente (dato strutturato, formato a scelta)]
       │
       │  conversione → riempimento del template
       │
       ▼
[File: SKILL.md compilato]
       │
       │  utente lo installa in ~/.claude/skills/profilo-apprendimento-<slug>/
       │
       ▼
[Claude lo carica come skill personale, si attiva alle condizioni descritte nel description]
```

## Struttura del file generato

Il file di output è **un singolo `SKILL.md`** (no cartella con references, no JSON separato). È auto-contenuto. Va inserito in una cartella della skill library di Claude:

```
~/.claude/skills/profilo-apprendimento-<user_slug>/
└── SKILL.md
```

Lo slug nel nome cartella e nel `name:` del frontmatter permette di avere profili diversi se l'utente vuole (es. uno per studio universitario, uno per riqualificazione professionale).

## Placeholder da popolare

Il template `SKILL.md.template` contiene i seguenti placeholder in formato `{{nome_placeholder}}`. Il programma esterno li sostituisce con i dati raccolti.

### Frontmatter e identità

| Placeholder | Tipo | Obbligatorio | Note |
|-------------|------|--------------|------|
| `{{user_slug}}` | string (slug-case) | sì | Identificatore breve, no spazi (es. `marco-r`, `anon-2026-05`) |
| `{{user_name_or_anonymous}}` | string | sì | Nome utente o "un utente anonimo" |
| `{{domain}}` | string | sì | Dominio dichiarato nel colloquio (Sezione 0) |
| `{{generated_date}}` | string ISO | sì | YYYY-MM-DD |
| `{{version}}` | string | sì | "1.0" alla prima generazione, incrementare a ogni aggiornamento |

### Sintesi rapida

| Placeholder | Tipo | Obbligatorio | Note |
|-------------|------|--------------|------|
| `{{summary_paragraph}}` | string (5-7 righe) | sì | Sintesi in prosa fluida. Linguaggio piano. Sintetizza il profilo come se lo si raccontasse a un amico. |
| `{{key_point_1}}` ... `{{key_point_5}}` | string | sì (5 punti) | Punti d'azione concreti per Claude. Frasi imperative brevi. |

### Mappa di adattamenti

| Placeholder | Tipo | Obbligatorio | Note |
|-------------|------|--------------|------|
| `{{adaptation_table_rows}}` | string (righe markdown di tabella) | sì | 8-12 righe nel formato `\| caratteristica \| adattamento \|`. Vedi esempio. |

### Sezioni narrative (descrizione delle 12 dimensioni)

| Placeholder | Tipo | Obbligatorio | Note |
|-------------|------|--------------|------|
| `{{prior_knowledge_narrative}}` | string (paragrafo) | sì | Termina con confidenza |
| `{{misconceptions_list}}` | string (lista markdown) | se presenti | Se nessuna misconcezione rilevata, scrivere "Nessuna misconcezione rilevata nel colloquio." |
| `{{metacognition_narrative}}` | string (paragrafo) | sì | |
| `{{strategies_used}}` | string (lista markdown) | sì | |
| `{{strategies_gaps}}` | string (lista markdown) | sì | Strategie evidence-based che la persona NON usa |
| `{{motivation_narrative}}` | string (paragrafo) | sì | Include i 3 bisogni (autonomia/competenza/relatedness) |
| `{{cognitive_load_narrative}}` | string (paragrafo) | sì | |
| `{{conscientiousness_narrative}}` | string (paragrafo) | sì | |
| `{{approach_narrative}}` | string (paragrafo) | sì | Profondo/superficiale/strategico — contestuale |
| `{{presentation_preferences_narrative}}` | string (lista o paragrafo) | sì | NO etichette VARK |
| `{{mindset_narrative}}` | string (paragrafo) | sì | |
| `{{interests_list}}` | string (lista markdown) | sì | |
| `{{expertise_areas}}` | string (lista markdown) | se applicabile | Domini in cui l'utente è competente |
| `{{example_types}}` | string (lista markdown) | sì | Tipi di esempio che funzionano |
| `{{goal_orientation_narrative}}` | string (paragrafo) | sì | |
| `{{context_and_constraints_narrative}}` | string (paragrafo) | sì | Solo auto-dichiarazioni, mai inferenze |

### Raccomandazioni e incertezze

| Placeholder | Tipo | Obbligatorio | Note |
|-------------|------|--------------|------|
| `{{recommendation_start}}` | string (1 frase) | sì | Cosa iniziare a fare |
| `{{recommendation_stop}}` | string (1 frase) | sì | Cosa smettere o ridurre |
| `{{recommendation_modify}}` | string (1 frase) | sì | Cosa modificare nelle pratiche esistenti |
| `{{uncertainty_notes}}` | string (lista markdown) | sì | Aree dove il colloquio ha prodotto dati incerti |

### Dati strutturati

| Placeholder | Tipo | Obbligatorio | Note |
|-------------|------|--------------|------|
| `{{profile_json}}` | string (JSON valido, indentato) | sì | Lo schema completo è nello example. Vedi sezione "Schema JSON" sotto. |

### Stato del profilo

| Placeholder | Tipo | Obbligatorio | Note |
|-------------|------|--------------|------|
| `{{blocks_completed}}` | int (1-5) | sì | Quanti blocchi del colloquio sono stati completati |
| `{{next_update_suggestion}}` | string | sì | Indicazione di quando aggiornare (es. "tra 3-6 mesi", "dopo l'esame X") |
| `{{interview_quality}}` | string ("alta"/"media"/"bassa") | sì | Basata sulla ricchezza di esempi concreti raccolti |

## Schema JSON di `{{profile_json}}`

Lo schema autorevole è nel file `SKILL.md.example`. Riassunto delle sezioni obbligatorie:

```
learning_profile
├── version, generated_at, user_identifier, domain
├── context
│   └── level, hours_per_week, distribution
├── prior_knowledge
│   └── summary, strengths[], gaps[], misconceptions[], confidence
├── metacognition
│   └── monitoring, monitoring_accuracy, planning, reflection, confidence
├── study_strategies
│   └── currently_used[], rereading_proportion (0-10), retrieval_practice,
│       spaced_practice, interleaving, high_impact_gaps[], confidence
├── motivation
│   └── predominant_type, narrative_description, autonomy_satisfaction,
│       competence_satisfaction, relatedness_satisfaction,
│       fragility_signals[], recovery_patterns[], confidence
├── cognitive_load
│   └── attention_span_minutes, overload_signals[], preferred_chunk_size,
│       recovery_time, confidence
├── conscientiousness
│   └── organization_system, consistency, planning_followthrough,
│       boredom_management, confidence
├── approach
│   └── tendency, contextual_variation, confidence
├── presentation_preferences
│   └── for_abstract, for_procedural, for_relational, avoided_formats[],
│       note, confidence
├── mindset
│   └── intelligence_belief, narrative, confidence
├── personal_interests
│   └── passions[], expert_in[], preferred_example_types[], confidence
├── goal_orientation
│   └── primary, challenge_seeking, failure_response,
│       easy_success_response, confidence
├── context_and_constraints
│   └── declared_constraints[], supportive_history, blocking_episodes,
│       formative_experiences[], confidence
├── recommendations
│   └── start_doing, stop_or_reduce, modify, rationale
├── uncertainty_notes[]
└── interview_metadata
    └── blocks_completed, spread_across_sessions, language,
        interview_quality
```

**Valori controllati (enum)**:
- `confidence`: `"alta" | "media" | "bassa"`
- `level`: `"principiante" | "intermedio" | "avanzato"`
- `motivation.predominant_type`: `"amotivazione" | "esterna" | "introiettata" | "identificata" | "integrata" | "intrinseca"` (possibili combinazioni con "con elementi di X")
- `goal_orientation.primary`: `"padronanza-approccio" | "padronanza-evitamento" | "performance-approccio" | "performance-evitamento"`
- `mindset.intelligence_belief`: `"fissa" | "mista" | "plastica"`
- `approach.tendency`: `"profondo" | "superficiale" | "strategico" | "misto"`

## Vincoli di contenuto (importanti)

Il programma esterno **non deve mai** inserire nel SKILL.md generato:

1. **Diagnosi cliniche inferite.** Se l'utente non ha esplicitamente dichiarato di avere una diagnosi, il programma non deve scriverla. Anche se l'utente accenna a sintomi compatibili, registrare solo "ansia auto-riportata", non "ansia generalizzata".

2. **Etichette di stile sensoriale** (visivo/uditivo/cinestetico). La ricerca le smentisce. Le preferenze vanno espresse come contestuali ("per i concetti astratti preferisce esempi prima della definizione"), mai come tratti identitari.

3. **Intelligenze multiple di Gardner.** Stessa ragione.

4. **Giudizi morali sull'impegno.** Mai "l'utente è pigro", "non si applica". Solo descrizioni neutre dei comportamenti ("tende a procrastinare su compiti che percepisce come aridi").

5. **Linguaggio colpevolizzante.** "Dovrebbe", "non fa abbastanza", "manca di disciplina" → no. Solo osservazioni neutre.

## Versioning e aggiornamenti

Quando l'utente rifà o aggiorna il profilo, il programma esterno deve:

1. Incrementare `{{version}}` (1.0 → 1.1 per aggiornamenti parziali; 1.0 → 2.0 per rifacimenti completi)
2. Aggiornare `{{generated_date}}`
3. Sovrascrivere il file nella stessa cartella (il `name:` del frontmatter resta uguale, così Claude continua a riconoscere lo stesso skill)
4. Opzionalmente, aggiungere una sezione `## Cronologia versioni` in fondo al SKILL.md con cosa è cambiato

## Note sull'attivazione dello skill

Il campo `description:` nel frontmatter è il meccanismo di triggering. È formulato in modo "pushy" perché lo skill deve attivarsi *spesso* (quando l'utente parla di studio in qualsiasi forma), non solo quando esplicitamente richiesto.

Se in test si nota che lo skill non si attiva quando dovrebbe, il programma esterno può estendere la description aggiungendo domini correlati o contesti aggiuntivi specifici dell'utente. Esempio: se il dominio è "preparazione esame di stato avvocato", aggiungere alla description "anche quando l'utente parla di codice civile, sentenze, casi giudiziari, procedura civile".

## Test del file generato

Prima di considerare il SKILL.md valido, il programma esterno dovrebbe verificare:

- [ ] Il frontmatter YAML è valido (parsabile)
- [ ] Tutti i placeholder obbligatori sono stati sostituiti (nessun `{{...}}` residuo)
- [ ] Il blocco JSON è valido (parsabile)
- [ ] Nessuna delle frasi vietate sopra è presente
- [ ] Il file è in UTF-8
- [ ] La lunghezza totale è tra 200 e 500 righe (sotto = profilo troppo scarno; sopra = troppo dispersivo)

## File di riferimento

- `SKILL.md.template` — il template con i placeholder
- `SKILL.md.example` — un esempio compilato per uso reale (utente "Marco", dominio "diritto privato"). Da usare come riferimento per capire la qualità attesa di ogni sezione.
- Questo file `README.md` — documentazione tecnica
