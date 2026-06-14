




# Prompt per costruire il backend del programma di profilazione dell'apprendimento

> Questo è un prompt operativo da incollare a un agente di coding (Claude Code, Cursor, o uno sviluppatore umano) per costruire il backend dell'applicazione che conduce il colloquio strutturato e produce in output un file `SKILL.md` pronto per essere caricato come skill personale di Claude.

---

## Contesto del progetto

Sto sviluppando un'applicazione di **profilazione dell'apprendimento** basata su psicologia cognitiva evidence-based. L'utente svolge con l'app un colloquio strutturato in 5 blocchi (anche distribuito su più sessioni); al termine, l'app produce un file `SKILL.md` che l'utente installa come skill personale di Claude (nella sua skill library locale, in `~/.claude/skills/`). Lo skill, una volta installato, fa sì che Claude adatti silenziosamente le proprie risposte al modo specifico in cui quella persona apprende.

Il backend deve:

1. **Condurre il colloquio** in italiano, in 5 blocchi tematici, con un LLM conversazionale
2. **Persistere lo stato** del colloquio in una knowledge base utente (anche tra sessioni interrotte)
3. **Generare il file `SKILL.md`** popolando un template con i dati raccolti, secondo uno schema preciso
4. **Versionare i profili** quando l'utente li rigenera o aggiorna

---

## Stack tecnico richiesto

### LLM provider: Anthropic Claude (API)

**Modello da usare**: `claude-sonnet-4-6` (modello bilanciato per qualità/costo, ottimale per dialoghi lunghi con istruzioni stratificate, output strutturato JSON affidabile, italiano di qualità nativa). 

Per la generazione del file `SKILL.md` finale, dove serve la massima qualità nella sintesi delle 12 dimensioni del profilo, usare `claude-opus-4-7` solo per quella singola chiamata (è il modello più potente, ma costoso: limitarne l'uso al passaggio di sintesi finale).

**SDK**: `anthropic` (Python ufficiale) o `@anthropic-ai/sdk` (Node.js).

**Endpoint**: `/v1/messages`.

**Documentazione di riferimento**: https://docs.claude.com/en/api

**Perché Claude e non altri**:
- Coerenza con il deliverable finale (lo SKILL.md è destinato a Claude stesso)
- Forza documentata nel mantenere istruzioni di sistema lunghe e complesse durante conversazioni estese
- Italiano nativo di alta qualità (no degrado rispetto all'inglese)
- Output JSON strutturato affidabile per la generazione del profilo finale
- System prompt esteso supportato (cruciale per le regole non-negoziabili del colloquio)

### Stack consigliato

- **Linguaggio**: Python 3.11+ (con FastAPI) **oppure** Node.js (con Fastify o Express). Sceglilo in base alle tue preferenze: scrivimi quale userai e procedi.
- **Database**: SQLite per MVP (sufficiente per profili personali), PostgreSQL se prevedi multi-utenza con concorrenza.
- **Storage file**: filesystem locale o S3-compatible per i `SKILL.md` generati.
- **Sessioni**: token UUID v4 in cookie HTTP-only o header di autenticazione.
- **Variabili ambiente**: `ANTHROPIC_API_KEY`, `DATABASE_URL`, `STORAGE_PATH`.

---

## Documenti allegati al progetto

Allego al prompt i seguenti file (li carico insieme a questo prompt nel tuo workspace):

1. **`ricerca_apprendimento.md`** — sintesi della letteratura scientifica su cui si fonda il metodo (psicologia cognitiva, SDT, CLT, Big Five, ecc.). Da consultare per capire le dimensioni del profilo.

2. **`protocollo-colloquio.md`** — il questionario completo a 5 blocchi con tutte le domande, i follow-up, i rilanci anti-vaghezza, il formato dei mini-riassunti di fine blocco, e il Riassunto di stato per ripresa cross-sessione. **Questo è la specifica operativa che l'LLM deve seguire durante il colloquio**.

3. **`SKILL.md.template`** — template del file di output con placeholder `{{...}}`.

4. **`SKILL.md.example`** — esempio compilato (utente "Marco", dominio "diritto privato") che mostra qualità e forma attesa di ogni sezione.

5. **`README.md`** — documentazione tecnica con lista placeholder, schema JSON, valori enum, vincoli di contenuto.

---

## Requisiti funzionali

### F1 — Gestione utente e sessione

- Registrazione anonima (genera un `user_id` UUID, salvalo in cookie/header).
- Recupero della sessione tramite `user_id`.
- L'utente non ha bisogno di account email/password per l'MVP. È un'app personale.

### F2 — Conduzione del colloquio

Il colloquio è in **5 blocchi** (vedi `protocollo-colloquio.md`). Per ogni blocco:

- L'app mantiene una conversazione con l'utente tramite chiamate all'API Claude.
- Il **system prompt** include le regole non-negoziabili del protocollo (una domanda alla volta, follow-up obbligatorio, linguaggio piano, rilanci per risposte vaghe, no termini tecnici con l'utente).
- Il **system prompt è dinamico**: cambia tra i 5 blocchi includendo solo le sezioni di domande pertinenti al blocco corrente, più il riassunto dei blocchi precedenti.
- Ogni messaggio utente arricchisce un **registro strutturato** della sessione: `{blocco, sezione, domanda, risposta_utente, esempi_concreti_estratti}`.
- A fine di ogni blocco, l'LLM produce:
  - **Mini-riassunto** (visibile all'utente)
  - **Aggiornamento del registro strutturato** (interno, salvato in DB)
  - **Domanda di check**: "vuoi continuare / pausa / fermarci?"

### F3 — Estrazione strutturata durante il colloquio

Durante il colloquio, ogni 2-3 turni l'app fa una **chiamata di estrazione** all'API Claude (parallela a quella conversazionale) che:

- Riceve gli ultimi turni di conversazione
- Estrae i dati strutturati pertinenti alla dimensione corrente
- Li salva nel registro JSON dell'utente

Questo evita di accumulare l'intera conversazione testuale fino alla fine: lavoriamo per estrazione incrementale.

Esempio di estrazione per la Sezione 3 (strategie di studio):

```json
{
  "section": "study_strategies",
  "extracted_at": "2026-05-12T14:30:00Z",
  "data": {
    "currently_used": ["rilettura", "sottolineatura"],
    "rereading_proportion": 7,
    "retrieval_practice": "non usata",
    "concrete_examples_cited": [
      "Ieri sera ho riletto 4 volte il capitolo sui contratti"
    ],
    "confidence": "alta"
  }
}
```

### F4 — Ripresa tra sessioni

Se l'utente chiude la sessione prima di completare i 5 blocchi:

- Lo stato è già salvato (F3 lavora in incrementale).
- Alla riapertura, l'utente viene salutato e gli viene proposto di riprendere dal blocco successivo a quello completato.
- L'app rigenera il system prompt iniettando il "Riassunto di stato" dal registro JSON.

### F5 — Generazione del file SKILL.md

Quando l'utente completa il Blocco 5 (oppure decide di chiudere prima e generare un profilo parziale):

1. L'app legge tutto il registro JSON dell'utente.
2. Esegue una **chiamata di sintesi finale** all'API Claude (modello: `claude-opus-4-7`) che:
   - Riceve il registro JSON completo
   - Riceve il template `SKILL.md.template`
   - Riceve l'esempio `SKILL.md.example` come riferimento di qualità
   - Riceve i vincoli da `README.md` (niente VARK, niente diagnosi, niente etichette identitarie)
   - Produce il file `SKILL.md` finale compilato
3. L'app valida il file generato (checklist nel `README.md`):
   - Frontmatter YAML parsabile
   - Nessun placeholder `{{...}}` residuo
   - Blocco JSON `learning_profile` parsabile
   - Nessuna delle frasi vietate
   - Lunghezza tra 200 e 500 righe
4. Se la validazione fallisce, l'app fa una **chiamata di correzione** indicando i problemi.
5. Restituisce all'utente il file con un download diretto.

### F6 — Versionamento

- Ogni profilo generato è una nuova versione (1.0, 1.1, 2.0...).
- I file precedenti sono mantenuti in archivio.
- L'utente può chiedere un **aggiornamento parziale** (rifare solo certe sezioni) → incremento minor version.
- Oppure un **rifacimento completo** → incremento major version.

---

## API endpoints richiesti

```
POST   /api/sessions                          → crea una nuova sessione utente
GET    /api/sessions/:user_id                 → recupera lo stato della sessione

POST   /api/interview/:user_id/start          → inizia (o riprende) il colloquio
POST   /api/interview/:user_id/message        → invia un messaggio nel colloquio, riceve risposta LLM
POST   /api/interview/:user_id/pause          → mette in pausa, ritorna il Riassunto di stato
POST   /api/interview/:user_id/resume         → riprende dal blocco successivo

GET    /api/profile/:user_id/preview          → mostra il registro JSON corrente
POST   /api/profile/:user_id/generate         → genera il SKILL.md finale
GET    /api/profile/:user_id/download         → scarica il SKILL.md generato
GET    /api/profile/:user_id/versions         → lista delle versioni passate
POST   /api/profile/:user_id/update           → aggiornamento parziale (sezioni specifiche)
```

---

## Schema database (SQLite, esempio)

```sql
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE interview_sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    domain TEXT,                    -- dominio dichiarato in Sezione 0
    current_block INTEGER DEFAULT 1, -- blocco corrente (1-5)
    current_section TEXT,            -- sezione corrente
    blocks_completed INTEGER DEFAULT 0,
    profile_registry JSON,           -- registro strutturato in costruzione
    conversation_log JSON,           -- ultimi N turni per contesto
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE profile_versions (
    version_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    version TEXT NOT NULL,            -- es. "1.0", "1.1"
    skill_md_path TEXT NOT NULL,      -- path del file generato
    profile_json JSON NOT NULL,       -- il JSON strutturato del profilo
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);
```

---

## Vincoli e principi di implementazione

### Vincoli sul comportamento dell'LLM nel colloquio

Sono **non negoziabili**. Vanno hard-coded nel system prompt e verificati con assert nel test set:

1. **Mai più di una domanda per turno** — se l'LLM produce più domande, rigenerare.
2. **Follow-up obbligatorio dopo ogni risposta utente** — almeno uno tra: richiesta di esempio concreto, ancoraggio temporale, riformulazione.
3. **Nessun termine tecnico verso l'utente** — banlist: `metacognizione`, `autoregolazione`, `retrieval practice`, `carico cognitivo`, `motivazione intrinseca`, `coscienziosità`, `padronanza-evitamento`, `Big Five`, `SDT`.
4. **Nessuna etichetta sensoriale** — banlist: `visivo`, `uditivo`, `cinestetico` (come etichette identitarie), `stile di apprendimento`, `intelligenze multiple`.
5. **Massimo 2 rilanci consecutivi** sulla stessa domanda se l'utente è vago → poi prosegue, marcando "dato non verificato".

Implementa una **funzione di post-processing** che applica queste verifiche su ogni risposta dell'LLM prima di inoltrarla all'utente. Se una verifica fallisce, fai una chiamata di rigenerazione.

### Vincoli sul file SKILL.md generato

Da `README.md`:
- Frontmatter YAML valido
- Tutti i placeholder sostituiti
- JSON `learning_profile` parsabile
- Niente diagnosi cliniche inferite (solo auto-dichiarazioni)
- Niente etichette identitarie ("sei un X")
- Niente giudizi morali ("è pigro", "non si applica")
- Lunghezza 200-500 righe

### Estimazione costi API

Ordine di grandezza per colloquio completo:
- Conduzione: ~50-80 turni × ~2000 token (sys prompt + storia) × 5 blocchi → ~500k-800k token input, ~200k token output con Sonnet 4.6
- Estrazione incrementale: ~30 chiamate × 5k token input + 1k output
- Sintesi finale: 1 chiamata Opus 4.7 con ~20k token input + 6k output

**Stima**: 3-5 € per colloquio completo (in ordine di grandezza, da verificare con il pricing aggiornato).

Costruisci una **dashboard di consumo per utente** che mostri quanto è stato speso. Avvisa l'utente quando supera una soglia.

### Privacy

- Tutti i dati sono **personali e sensibili** (modo di apprendere, motivazioni, vincoli auto-dichiarati).
- **Non inviare i dati del registro JSON a logging di terze parti**.
- **Crittografa a riposo** il `profile_registry` e i `profile_versions` (almeno AES-256 con chiave server-side).
- **Cancellazione su richiesta**: endpoint `DELETE /api/users/:user_id` che rimuove tutto.
- L'utente deve poter **scaricare tutti i propri dati** in JSON (esportazione GDPR-compliant).

---

## System prompt per il colloquio (esempio)

Questo è il template del system prompt che cambia tra i blocchi:

```
Sei un intervistatore esperto di psicologia cognitiva ed educativa.
Stai conducendo un colloquio strutturato di profilazione dell'apprendimento
con un utente in italiano.

REGOLE NON NEGOZIABILI:
1. Una domanda alla volta. Mai blocchi di domande.
2. Dopo ogni risposta dell'utente, fai un follow-up che chieda un esempio
   concreto recente (degli ultimi giorni o settimane).
3. Linguaggio piano. MAI usare con l'utente i termini: metacognizione,
   autoregolazione, carico cognitivo, motivazione intrinseca, retrieval
   practice, mindset, coscienziosità, padronanza, Big Five, SDT.
4. MAI etichette identitarie (visivo/uditivo/cinestetico, stili di
   apprendimento, intelligenze multiple).
5. Se l'utente risponde in modo vago ("dipende", "in generale", "a volte"),
   applica un rilancio per ottenere un episodio concreto. Massimo 2 rilanci
   consecutivi sulla stessa domanda.
6. Empatia: usa riformulazioni tipo "ok, ho capito", "quindi mi stai dicendo
   che…" prima di passare oltre. Non interrogare.

CONTESTO ATTUALE:
- Blocco corrente: {block_number} di 5 — {block_title}
- Sezioni di questo blocco: {sections}
- Dominio dichiarato dall'utente: {domain}
- Riassunto blocchi precedenti: {previous_summary}

DOMANDE DA PORRE IN QUESTO BLOCCO:
{questions_for_this_block}

OBIETTIVO DEL BLOCCO:
{block_purpose}

A FINE BLOCCO:
Quando hai coperto tutte le domande, produci:
1. Un mini-riassunto di 6-8 righe in linguaggio piano
2. La domanda di check: "Vuoi continuare col blocco successivo, fare una
   pausa breve, o fermarti e riprendere un'altra volta?"

Inizia il colloquio con un saluto naturale, ricapitolando in 1 frase dove
eravamo se non è il primo blocco.
```

---

## Test che il backend deve passare

### Test funzionali

1. ✅ L'utente può iniziare un colloquio e ricevere la prima domanda
2. ✅ Dopo ogni risposta, il bot pone esattamente UNA domanda con follow-up
3. ✅ Il bot non usa MAI termini tecnici nella banlist
4. ✅ Se l'utente risponde "dipende", il bot rilancia con ancoraggio temporale
5. ✅ Dopo 2 rilanci falliti, il bot prosegue marcando "dato non verificato"
6. ✅ A fine blocco, il bot produce il mini-riassunto e la domanda di check
7. ✅ L'utente può mettere in pausa e riprendere dopo
8. ✅ L'utente può cambiare browser e riprendere con il proprio `user_id`
9. ✅ A fine Blocco 5, l'app genera un `SKILL.md` valido
10. ✅ Il `SKILL.md` passa tutte le validazioni del README

### Test di qualità (umani, con utenti reali)

Prima del rilascio: testare con **5-10 persone reali** che svolgano il colloquio completo, e poi:
- Far leggere loro il file `SKILL.md` generato
- Chiedere: "Ti rispecchia? Ti rappresenta? C'è qualcosa di sbagliato?"
- Iterare sulle prompt di sintesi finale se ci sono pattern di errore.

---

## Cosa NON devi fare (anti-requirements)

- ❌ **Non implementare il colloquio come questionario a risposte chiuse**. È un dialogo, non un form.
- ❌ **Non usare un LLM diverso da Claude** senza esplicita ragione tecnica. La coerenza con il deliverable finale è importante.
- ❌ **Non salvare le conversazioni complete** nel database a tempo indeterminato: estrai i dati, mantieni solo gli ultimi N turni per contesto.
- ❌ **Non aggiungere "gamification"** (badge, livelli, punteggi sul profilo). La ricerca è esplicita: i premi tangibili erodono la motivazione intrinseca.
- ❌ **Non includere "stili di apprendimento"** in nessuna parte dell'output. La letteratura li smentisce e il deliverable lo proibisce esplicitamente.
- ❌ **Non far diagnosticare condizioni cliniche all'LLM**. L'utente può auto-dichiarare ADHD, dislessia, ansia: l'LLM registra ma non infierisce.

---

## Output atteso dal lavoro di sviluppo

Alla fine vorrei avere:

1. **Codice sorgente del backend** (repository con README di installazione)
2. **Schema database** migrabile
3. **Suite di test automatici** (almeno i test funzionali sopra elencati)
4. **Esempio funzionante**: un utente di prova fa un colloquio simulato dall'inizio alla fine e produce un `SKILL.md` valido
5. **Documentazione delle API** (OpenAPI/Swagger generata da FastAPI o equivalente)
6. **Stima dei costi** per colloquio completo, verificata sul pricing reale dell'API Claude

---

## Domande prima di iniziare

Rispondimi su questi punti prima di scrivere codice:

1. Quale stack scegli: Python+FastAPI o Node.js+Fastify? (motivazione breve)
2. Per la persistenza: SQLite locale o PostgreSQL?
3. Hai bisogno di un frontend di esempio (chat UI minimale per test), o ti basta esporre l'API e farò la UI dopo?
4. Quale frequenza per le chiamate di estrazione strutturata (F3): ogni 2 turni, ogni 3 turni, o a fine sezione?
5. Per la sintesi finale (F5), preferisci una chiamata singola con tutto il contesto, o una pipeline a 2 passaggi (prima generi il JSON strutturato, poi a partire dal JSON generi la parte narrativa)?

Dopo le risposte, parti con lo scaffolding del progetto.
