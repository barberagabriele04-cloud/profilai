# profilai backend

Backend per profilazione dell'apprendimento basata su psicologia cognitiva evidence-based. Conduce un colloquio strutturato in italiano (5 blocchi, ~50-70 turni) con Claude e produce un `SKILL.md` personale che l'utente installa nella propria skill library di Claude.

Specifica autoritativa: `docs/prompt-backend.md`, `docs/questionario_profilo_apprendimento_v3.md`, e i template runtime `SKILL.md.template`, `SKILL.md.example` nella root del progetto.

## Stack

- **Python 3.11+** con **FastAPI** (async)
- **SQLAlchemy 2.0** + **Alembic** — SQLite per MVP, switch a Postgres senza modifiche codice
- **Anthropic SDK** ufficiale, multi-modello per ottimizzazione costi:
  - `claude-sonnet-4-6` — conduzione del colloquio
  - `claude-haiku-4-5-20251001` — estrazione strutturata F3 + compressione sliding window
  - `claude-opus-4-7` — sintesi finale a 2 passaggi (F5)
- **Prompt caching** nativo su tutto ciò che è statico (regole, banlist, esempi, template)
- **AES-256-GCM** per crittografia at-rest di registry e profile JSON

## Costi attesi

Per un colloquio completo (~50-70 turni, 5 blocchi):

| Voce | Calcolo | Costo |
|------|---------|-------|
| Conduzione Sonnet con caching | ~250k input (80% cached) + ~30k output | ~$0.60 |
| Estrazione F3 (Haiku) × ~25 chiamate | ~50k input + ~10k output | ~$0.10 |
| Sintesi F5 Opus 2 passaggi | ~25k input (parzialmente cached) + ~6k output | ~$0.25 |
| **Totale** | | **~$0.95** |

Soglia di allerta: $2/colloquio. Se superata, il backend blocca con HTTP 402 (`COST_ALERT_USD_PER_INTERVIEW` in `.env`).

## Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/Mac

pip install -e ".[dev]"
cp .env.example .env             # ANTHROPIC_API_KEY opzionale (BYOK: key per-utente dalla UI)

alembic upgrade head
uvicorn app.main:app --reload
```

- UI di test: <http://localhost:8000/>
- OpenAPI (Swagger): <http://localhost:8000/docs>
- Health check: <http://localhost:8000/api/health>

### Variabili d'ambiente

| Variabile | Default | Note |
|-----------|---------|------|
| `ANTHROPIC_API_KEY` | (opzionale) | Solo per script CLI. Il web server usa BYOK: ogni utente invia la propria key via header `X-Anthropic-Api-Key`, mai salvata |
| `DATABASE_URL` | `sqlite+aiosqlite:///./storage/data/profilai.db` | Postgres: `postgresql+asyncpg://...` |
| `STORAGE_PATH` | `./storage/skills` | Dove vengono salvati i `SKILL.md` |
| `ENCRYPTION_KEY_BASE64` | (auto-generato la prima volta) | 32 byte base64. **In produzione** gestire via KMS/vault |
| `COST_ALERT_USD_PER_INTERVIEW` | `2.0` | Soglia di blocco per colloquio |
| `MODEL_INTERVIEW` | `claude-sonnet-4-6` | |
| `MODEL_EXTRACTION` | `claude-haiku-4-5-20251001` | |
| `MODEL_SYNTHESIS` | `claude-opus-4-7` | |

## Endpoint API

Tutti gli endpoint sotto `/api/`. Documentazione interattiva su `/docs`.

| Metodo | Path | Scopo |
|--------|------|-------|
| `POST` | `/api/sessions` | Crea utente anonimo (UUID) |
| `GET` | `/api/sessions/{user_id}` | Stato della sessione corrente |
| `POST` | `/api/interview/{user_id}/start` | Inizia (o riprende) il colloquio |
| `POST` | `/api/interview/{user_id}/message` | Invia un messaggio, riceve risposta LLM |
| `POST` | `/api/interview/{user_id}/pause` | Genera il "Riassunto di stato" cross-sessione |
| `POST` | `/api/interview/{user_id}/resume` | Riprende dal blocco corrente |
| `GET` | `/api/profile/{user_id}/preview` | Mostra il registry JSON in costruzione |
| `POST` | `/api/profile/{user_id}/generate` | Esegue la pipeline F5 e genera il `SKILL.md` |
| `GET` | `/api/profile/{user_id}/download` | Scarica l'ultimo `SKILL.md` generato |
| `GET` | `/api/profile/{user_id}/versions` | Lista tutte le versioni del profilo |
| `POST` | `/api/profile/{user_id}/update` | Rigenera (minor o major version bump) |
| `DELETE` | `/api/users/{user_id}` | Cancellazione GDPR completa |
| `GET` | `/api/users/{user_id}/export` | Export GDPR di tutti i dati personali |

## Struttura

```
backend/
├── app/
│   ├── api/                      # router FastAPI
│   │   ├── sessions.py
│   │   ├── interview.py
│   │   ├── profile.py
│   │   ├── users.py              # GDPR delete/export
│   │   └── deps.py               # DI: db_session, llm_client
│   ├── core/
│   │   ├── settings.py           # pydantic-settings, .env
│   │   └── pricing.py            # tariffe + compute_cost_usd
│   ├── db/
│   │   ├── base.py               # DeclarativeBase
│   │   ├── models.py             # User, InterviewSession, ProfileVersion, ApiCallLog
│   │   └── session.py            # async engine + session factory (lazy)
│   ├── llm/
│   │   ├── client.py             # LLMClient con prompt caching + telemetria
│   │   ├── budget.py             # guardia di costo per sessione
│   │   ├── prompt_builder.py     # system blocks (cacheable / non-cacheable)
│   │   ├── sliding_window.py     # compressione Haiku dei turni vecchi
│   │   ├── extraction.py         # F3: estrazione strutturata Haiku
│   │   ├── extraction_hints.py   # hint per sezione del questionario
│   │   ├── synthesis.py          # F5: pipeline 2 passaggi (Opus)
│   │   ├── response_check.py     # validazione hard-coded delle risposte Sonnet
│   │   └── skill_validator.py    # validazione del SKILL.md finale
│   ├── protocol/
│   │   ├── rules.py              # regole non-negoziabili, banlist, rilancio (compresso)
│   │   └── blocks.py             # pacchetti di domande per i 5 blocchi
│   ├── schemas/
│   │   ├── profile.py            # LearningProfile Pydantic (autorevole)
│   │   ├── registry.py           # ProfileRegistry (knowledge base incrementale)
│   │   ├── api.py                # DTO request/response
│   │   └── enums.py              # Literal types per valori controllati
│   ├── services/
│   │   ├── interview_service.py  # orchestratore del singolo turno
│   │   ├── profile_service.py    # generazione SKILL.md + versioning
│   │   ├── session_repo.py       # repository session con encryption trasparente
│   │   ├── registry_merge.py     # merge incrementale ExtractionResult → Registry
│   │   └── state_summary.py      # Riassunto di stato per pausa cross-sessione
│   ├── utils/
│   │   ├── crypto.py             # AES-256-GCM at-rest
│   │   └── logging.py
│   └── main.py                   # FastAPI app
├── alembic/                       # migrazioni
├── scripts/
│   └── demo_interview.py          # demo end-to-end (simulata o reale)
├── static/
│   └── index.html                 # chat UI minimale (vanilla JS)
├── storage/
│   ├── data/                      # DB SQLite + chiave encryption (gitignored)
│   └── skills/                    # SKILL.md generati (gitignored)
├── tests/
│   ├── conftest.py                # fixture: db in-memory, fake LLM
│   ├── test_response_check.py
│   ├── test_registry_merge.py
│   ├── test_skill_validator.py
│   ├── test_crypto.py
│   ├── test_pricing.py
│   ├── test_prompt_builder.py
│   └── test_interview_flow.py
├── pyproject.toml
├── alembic.ini
└── .env.example
```

## Ottimizzazioni costo attive

Riferimento `prompt-backend.md` sezione "Ottimizzazioni costo OBBLIGATORIE":

- **A. Prompt caching**: `cacheable_1` (regole+closing, ~700 token) è invariante per tutta la sessione → cache hit dal 2° turno per tutti i 50+ turni. `cacheable_2` (greeting+blocco corrente, ~600 token) cache hit per la durata del blocco (15-20 min). Vedi `app/llm/prompt_builder.py`.
- **B. Compressione protocollo**: `questionario_v3.md` (~6000 token) → `protocol/rules.py` + `protocol/blocks.py` (~2000 token per blocco). Test in `test_prompt_builder.py::test_system_prompt_size_under_target`.
- **C. Sliding window**: buffer di 8 turni, compressione Haiku ogni 15 turni. Vedi `app/llm/sliding_window.py`.
- **D. Estrazione su Haiku**: F3 usa `MODEL_EXTRACTION` (default Haiku 4.5). Verifica in `app/llm/extraction.py`.
- **E. Output verboso bloccato**: `response_check.py` rifiuta turni > 180 parole (esenti mini-riassunti).

## Telemetria costi

Ogni chiamata API viene registrata su `api_call_log` con:
- `purpose` (`interview` / `extraction` / `synthesis_step1` / `synthesis_step2` / `validation_fix` / `regenerate` / `conversation_summary`)
- `model`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`, `cost_usd`

Query SQL d'esempio per costo per sessione:

```sql
SELECT session_id, purpose, model,
       SUM(input_tokens) AS in_tok,
       SUM(cache_read_tokens) AS cache_r,
       SUM(cache_write_tokens) AS cache_w,
       SUM(output_tokens) AS out_tok,
       ROUND(SUM(cost_usd), 4) AS cost
FROM api_call_log
GROUP BY session_id, purpose, model
ORDER BY session_id;
```

Cache hit rate atteso (in produzione, dopo turno 3 di ogni blocco): ≥ 70%. Se più basso, audit dei system prompts.

## Demo end-to-end

```bash
# Modalità simulata (LLM fake, costo $0 — verifica solo il wiring)
python -m scripts.demo_interview

# Modalità reale (chiamate Anthropic, costo stimato ~$0.95)
python -m scripts.demo_interview --real
```

La modalità reale produce un `SKILL.md` in `storage/skills/profilo-apprendimento-<slug>/SKILL.md`.

## Test

```bash
python -m pytest               # 41 test
python -m pytest -v --cov=app  # con coverage
```

I test sono divisi tra:
- **Puri** (no I/O esterno): `test_response_check`, `test_registry_merge`, `test_skill_validator`, `test_crypto`, `test_pricing`, `test_prompt_builder`
- **Integrazione con fake LLM**: `test_interview_flow` — simula un turno completo con DB in-memory e mock dell'API Anthropic

## Privacy e GDPR

- `ProfileRegistry` e `LearningProfile` JSON sono crittografati AES-256-GCM at-rest in DB
- `conversation_log` (ultimi N turni) è in chiaro (cancellato dopo compressione + cancellabile via DELETE)
- Nessun dato sensibile loggato in `api_call_log` (solo metadata di chiamata)
- Endpoint `DELETE /api/users/:user_id` cancella tutto (DB + file su disco)
- Endpoint `GET /api/users/:user_id/export` produce un JSON con tutti i dati personali per portabilità

## Note di produzione

- **Encryption key**: in dev la chiave viene auto-generata in `storage/data/.encryption_key`. **In produzione** configurare `ENCRYPTION_KEY_BASE64` (32 byte base64) gestita da KMS/vault.
- **Database**: SQLite va bene fino a poche centinaia di utenti. Per multi-utenza concorrente passare a Postgres (`pip install -e ".[postgres]"`).
- **Rate limiting**: non implementato. Aggiungere se serve esposizione pubblica.
- **Auth**: l'MVP è anonimo via UUID in cookie/localStorage. Per multi-tenant aggiungere auth.
