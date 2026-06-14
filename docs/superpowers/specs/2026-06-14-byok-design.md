# BYOK — Bring Your Own (API) Key — Design

**Data:** 2026-06-14
**Obiettivo:** su un'istanza pubblica di profilai, ogni utente usa la **propria** API key Anthropic, inserita dalla UI. Il server non usa mai una key propria per le chiamate degli utenti, e non persiste mai la key dell'utente.

## Decisioni (confermate con l'utente)

1. **Modello d'uso:** istanza pubblica + BYOK dalla UI.
2. **Gestione key:** mai salvata. Vive nel browser (`localStorage`) e viaggia in un header HTTP a ogni richiesta. Il server non la persiste mai (né DB né RAM persistente).
3. **Fallback `.env`:** nessuno per il web server. Per le chiamate reali la key utente è **sempre obbligatoria**; se manca → `HTTP 401`. La key in `.env` resta solo per gli script CLI (`demo_interview --real`).

## Approccio scelto

**A) Header per-richiesta + dependency FastAPI.** La key viaggia in `X-Anthropic-Api-Key`; una dependency costruisce `LLMClient(api_key=...)` al volo. Stateless, sfrutta `LLMClient.__init__(api_key=...)` e il wrapper `call()` già esistenti.

Scartati: (B) key nel body JSON di ogni richiesta — invasivo, rischio nei log; (C) token di sessione effimero in RAM — reintroduce stato/custodia, contro "mai salvata".

**Nota sul modello proxy:** la key transita comunque attraverso il backend (il browser non può chiamare Anthropic direttamente). Garanzia = "mai *persistita*", da dichiarare in UI.

## Componenti

### Backend
1. `app/core/settings.py` — `anthropic_api_key: str | None = Field(default=None, ...)`. Il server parte senza key.
2. `app/api/deps.py` — nuova dependency `user_llm_client(x_anthropic_api_key: str | None = Header(None))`:
   - mock mode (`get_mock_mode()`) → `MockLLMClient`
   - key non vuota → `LLMClient(api_key=key)`
   - altrimenti → `HTTPException(401, "API key Anthropic richiesta")`
   Sostituisce `LlmClientDep` nei 5 endpoint (`interview.py` ×3, `profile.py` ×2). `LlmClientDep`/`llm_client()` legacy rimosso o deprecato.
3. `app/main.py` — exception handler:
   - `anthropic.AuthenticationError` / `PermissionDeniedError` → `401` ("API key non valida")
   - `anthropic.RateLimitError` → `429`
   Nessun dettaglio della key nei messaggi/log.
4. `app/api/config.py` — `POST /api/config/validate-key`: chiamata minima (max_tokens=1) con la key in header; ritorna `{valid: bool, detail?: str}`. Non logga la key.

### Frontend
5. `static/api.js` — `call()` legge la key da `localStorage` (`profilai.api_key`) e la mette in `X-Anthropic-Api-Key` se presente. Helpers `getApiKey/setApiKey`. Su `401` con codice dedicato, espone `e.code = 'NO_API_KEY'`. Nuovi metodi `validateKey()`.
6. `static/app.jsx` — Landing: scelta "reale · api" mostra campo key + disclosure ("inviata al server solo per chiamare Anthropic, mai salvata") + link a console.anthropic.com + pulsante "cambia/cancella". Start in modalità reale è bloccato finché la key non è presente (e validata). Modalità mock → nessuna key.

### Sicurezza
7. Key mai loggata, mai in DB, mai nelle risposte. `api_call_log` resta solo metadati.

### Test
8. `tests/test_deps.py` (nuovo): mock mode → MockLLMClient; reale senza header → 401; reale con header → `LLMClient` con quella key. Mapping `AuthenticationError` → 401 (handler). I test esistenti girano a livello service con `fake_llm`, non toccati.

### Docs
9. `README.md` + `backend/README.md`: sezione BYOK; `ANTHROPIC_API_KEY` in `.env` ora opzionale (solo script/CLI). `.env.example` aggiornato con commento.

## Fuori scope (YAGNI)

- Persistenza/cifratura della key utente (esplicitamente escluso).
- Auth utenti, rate limiting per-IP (annotati come raccomandazioni di deploy, non implementati ora).
