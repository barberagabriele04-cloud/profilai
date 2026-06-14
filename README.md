# profilai

**profilai** conduce un colloquio strutturato in italiano (5 blocchi, ~50–70 turni), basato su psicologia cognitiva *evidence-based*, e genera un file **`SKILL.md`** personale che installi nella tua skill library di Claude. Una volta installato, Claude adatta silenziosamente le sue risposte al tuo profilo di apprendimento.

> Niente VARK / "stili di apprendimento", niente diagnosi cliniche, niente etichette identitarie, niente gamification. Le scelte di design derivano dalla letteratura citata in [`docs/ricerca_apprendimento.md`](docs/ricerca_apprendimento.md).

## Stack

- **Backend**: Python 3.11+ · FastAPI (async) · SQLAlchemy 2.0 + Alembic · SQLite (default) → Postgres
- **LLM**: Anthropic SDK ufficiale, multi-modello per ottimizzazione costi
  - `claude-sonnet-4-6` — conduzione del colloquio
  - `claude-haiku-4-5` — estrazione strutturata + compressione
  - `claude-opus-4-7` — sintesi finale del `SKILL.md`
- **Frontend**: chat UI in vanilla JS + React (UMD), grafo 3D del profilo — servita da FastAPI in `backend/static/`
- **Sicurezza dati**: AES-256-GCM at-rest per profili e registry · endpoint GDPR export/delete

## Quick start

```bash
git clone <questa-repo>
cd profilai/backend

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS

pip install -e ".[dev]"

cp .env.example .env            # va bene anche senza API key (vedi BYOK sotto)

alembic upgrade head
uvicorn app.main:app --reload
```

Apri **<http://localhost:8000/>** per la UI · **/docs** per Swagger · **/api/health** per l'health check.

### API key — Bring Your Own Key (BYOK)

profilai usa un modello **BYOK**: ogni utente inserisce la **propria** API key Anthropic
direttamente dalla UI (scegli la modalità *reale · api* nella landing). La key:

- vive **solo nel tuo browser** (`localStorage`) e viaggia in un header (`X-Anthropic-Api-Key`) a ogni chiamata;
- **non viene mai salvata** dal server (né su disco né nel DB);
- è usata solo per inoltrare le chiamate ad Anthropic, sotto il tuo account.

Genera una key su <https://console.anthropic.com/settings/keys>. Il server **non** usa
mai una key propria per le chiamate degli utenti: chi ospita un'istanza pubblica non
paga per gli altri. La variabile `ANTHROPIC_API_KEY` in `.env` è **opzionale** e serve
soltanto agli script CLI (`python -m scripts.demo_interview --real`).

### Provare senza spendere

Nel file `.env` imposta `MOCK_LLM=true`: il backend usa un client fittizio con risposte preconfezionate (costo $0), utile per testare la UI e il wiring senza chiamare l'API.

### Costo reale

Un colloquio completo costa **~$0.95** (con prompt caching attivo). C'è una soglia di blocco a `$2.0`/colloquio configurabile con `COST_ALERT_USD_PER_INTERVIEW`.

## Configurazione (`.env`)

| Variabile | Default | Note |
|-----------|---------|------|
| `ANTHROPIC_API_KEY` | *(opzionale)* | Solo per script CLI. Il web server usa BYOK (key per-utente dalla UI) |
| `DATABASE_URL` | SQLite locale | Postgres: `postgresql+asyncpg://...` |
| `STORAGE_PATH` | `./storage/skills` | Dove vengono salvati i `SKILL.md` |
| `ENCRYPTION_KEY_BASE64` | *(auto-generata)* | 32 byte base64. **In produzione** gestire via KMS/vault |
| `COST_ALERT_USD_PER_INTERVIEW` | `2.0` | Soglia di blocco per colloquio |
| `MOCK_LLM` | `false` | `true` = client fittizio, costo $0 |

La chiave di crittografia, se non fornita, viene generata automaticamente al primo avvio in `storage/data/.encryption_key` (mai committata).

## Struttura del progetto

```
profilai/
├── backend/                 # l'applicazione (FastAPI + LLM pipeline) — vedi backend/README.md
│   ├── app/                 # api, core, db, llm, protocol, schemas, services, utils
│   ├── static/              # frontend servito (chat UI + grafo 3D)
│   ├── tests/               # 41 test (puri + integrazione con fake LLM)
│   └── README.md            # documentazione tecnica dettagliata del backend
├── SKILL.md.template        # template del file generato (letto a runtime)
├── SKILL.md.example         # esempio completo di output (letto a runtime + test)
├── docs/                    # specifiche e ricerca
│   ├── prompt-backend.md                          # specifica autoritativa del backend
│   ├── questionario_profilo_apprendimento_v3.md   # protocollo canonico del colloquio
│   ├── ricerca_apprendimento.md                   # base scientifica e bibliografia
│   └── skill-generation.md                        # come viene generato il SKILL.md
└── assets/                  # immagini, snapshot zip, frontend standalone legacy
```

## Sicurezza

- I segreti (`.env`, chiavi di crittografia) sono in `.gitignore` e **non** vanno mai committati.
- Se forki/cloni, usa una **tua** API key — nessuna chiave è inclusa nella repo.
- Profili e dati personali sono cifrati at-rest; `DELETE /api/users/{id}` cancella tutto (GDPR).

## Licenza

[MIT](LICENSE) © 2026 Gabriele Barbera
