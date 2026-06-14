"""Quick end-to-end test contro l'API Anthropic reale.

Simula un utente "Marco" che risponde a ~8 domande del Blocco 1, poi genera
il SKILL.md parziale e lo valida. Costo stimato: ~$0.30-0.50.

Stampa al termine:
- Trascrizione del colloquio (turni completi)
- Telemetria (modello, token, costo per chiamata)
- Validazione SKILL.md (issues se presenti)
- Path del file generato
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import sqlalchemy as sa

# Forza UTF-8 sullo stdout di Windows per gestire emoji nei contenuti LLM.
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass


# Risposte sintetiche di un finto utente "Marco". Coprono Sezione 0 e parte della 1.
USER_TURNS = [
    "Ok, partiamo.",
    "Sto studiando diritto privato per l'esame universitario. Ci sto dietro da 8 mesi.",
    "Diciamo che so applicare le regole base sui contratti — distinzioni tra essenziali e accidentali, "
    "come si forma il consenso. Ieri ho fatto un esercizio sul caso di un contratto annullabile per "
    "errore essenziale e me la sono cavata.",
    "Circa 18 ore a settimana, sì.",
    "A strappi: weekend pieno, durante la settimana solo qualche sera dopo lavoro.",
    "Perché devo passare l'esame entro luglio. La data è fissata.",
    "Sotto sotto perché voglio fare l'avvocato, è quello che ho in testa da un paio d'anni.",
    "Una cosa che mi confonde sempre è la differenza tra negozio giuridico e contratto: anche se l'ho "
    "studiata, mi capita di usarli come se fossero la stessa cosa. Ieri al telefono con un amico ho "
    "detto 'è un negozio bilaterale' parlando di una vendita e lui mi ha corretto.",
]


async def main() -> None:
    # Cleanup DB precedente per partire pulito (importante per il test isolato)
    db_path = Path("./storage/data/quick_test.db")
    if db_path.is_file():
        db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path}"

    # Re-import settings con la nuova DATABASE_URL
    import importlib
    import app.core.settings
    importlib.reload(app.core.settings)
    import app.db.session
    importlib.reload(app.db.session)

    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.db.base import Base
    from app.db import models  # noqa: F401
    from app.llm.client import get_llm_client
    from app.services.interview_service import process_user_turn
    from app.services.profile_service import generate_profile_skill_md
    from app.services.session_repo import (
        append_turn,
        create_session,
        get_or_create_user,
        load_registry,
        save_registry,
    )
    from app.llm.prompt_builder import build_interview_system_blocks
    from app.core.settings import settings

    print("=" * 70)
    print("PROFILAI — QUICK TEST CONTRO API ANTHROPIC REALE")
    print(f"Models: interview={settings.model_interview}")
    print(f"        extraction={settings.model_extraction}")
    print(f"        synthesis={settings.model_synthesis}")
    print(f"Cost guard: ${settings.cost_alert_usd_per_interview}")
    print("=" * 70)

    engine = create_async_engine(settings.database_url, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    SM = async_sessionmaker(bind=engine, expire_on_commit=False)
    client = get_llm_client()

    async with SM() as db:
        user = await get_or_create_user(db)
        session = await create_session(db, user_id=user.user_id)
        await db.commit()
        print(f"\nuser_id={user.user_id[:8]}... session_id={session.session_id[:8]}...\n")

        # STEP 1: kick-off (LLM produce il saluto di apertura)
        registry = load_registry(session)
        system_blocks = build_interview_system_blocks(
            current_block=1, domain=None, previous_summaries=[],
            conversation_summary=None, is_first_turn_ever=True,
        )
        opening = await client.complete(
            messages=[{"role": "user", "content": "(primer interno: apri il colloquio)"}],
            system_blocks=system_blocks,
            model=settings.model_interview,
            purpose="interview",
            max_tokens=400, temperature=0.5,
            db_session=db,
            user_id=user.user_id, session_id=session.session_id,
        )
        opening_text = opening.text.strip()
        print(f"[OPENING]\n{opening_text}\n")
        append_turn(session, role="assistant", content=opening_text)
        save_registry(session, registry)
        await db.commit()

        # STEP 2-N: turni utente reali
        for i, msg in enumerate(USER_TURNS, start=1):
            print(f"[USER {i}] {msg[:100]}{'...' if len(msg) > 100 else ''}")
            try:
                r = await process_user_turn(
                    db=db, client=client, session=session, user_message=msg
                )
                await db.commit()
                print(f"[ASSIST {i}] {r.assistant_message}\n")
            except Exception as e:
                print(f"[ERROR] turn {i}: {type(e).__name__}: {e}\n")
                import traceback
                traceback.print_exc()
                break

        # STEP 3: stato registry
        registry = load_registry(session)
        print("=" * 70)
        print("REGISTRY STATE")
        print("=" * 70)
        print(f"current_block={registry.current_block} blocks_completed={registry.blocks_completed}")
        print(f"domain={registry.domain}")
        print(f"sections con dati: {sorted(registry.sections.keys())}")
        print(f"evidence_log entries: {len(registry.evidence_log)}")
        for s_id, snap in sorted(registry.sections.items()):
            print(f"  Sezione {s_id}: conf={snap.confidence} keys={list(snap.data.keys())[:5]}")

        # STEP 4: telemetria
        print("\n" + "=" * 70)
        print("TELEMETRIA CHIAMATE API")
        print("=" * 70)
        from app.db.models import ApiCallLog
        stmt = sa.select(ApiCallLog).order_by(ApiCallLog.id)
        rows = (await db.execute(stmt)).scalars().all()
        total = 0.0
        cache_read_total = 0
        cache_write_total = 0
        input_total = 0
        for r in rows:
            print(
                f"  {r.purpose:<22} {r.model:<35} "
                f"in={r.input_tokens:>5} out={r.output_tokens:>4} "
                f"cache_r={r.cache_read_tokens:>5} cache_w={r.cache_write_tokens:>5} "
                f"${r.cost_usd:.5f}"
            )
            total += r.cost_usd
            cache_read_total += r.cache_read_tokens
            cache_write_total += r.cache_write_tokens
            input_total += r.input_tokens

        print(f"\nTotal chiamate: {len(rows)}")
        print(f"Total cost: ${total:.4f}")
        if input_total + cache_read_total > 0:
            cache_hit_pct = cache_read_total / (input_total + cache_read_total) * 100
            print(f"Cache hit rate (input): {cache_hit_pct:.1f}%")

        # STEP 5: genera SKILL.md
        print("\n" + "=" * 70)
        print("GENERAZIONE SKILL.MD (F5 pipeline, 2 passaggi Opus)")
        print("=" * 70)
        try:
            version = await generate_profile_skill_md(
                db=db, client=client, session=session,
                user_name_or_anonymous="Marco (test)",
                is_major_update=False,
            )
            await db.commit()
            print(f"✓ version={version.version}")
            print(f"✓ path={version.skill_md_path}")
            print(f"✓ interview_quality={version.interview_quality}")
            print(f"✓ total_cost_usd=${version.total_cost_usd:.4f}")

            # STEP 6: validazione
            skill_md = Path(version.skill_md_path).read_text(encoding="utf-8")
            from app.llm.skill_validator import validate_skill_md
            report = validate_skill_md(skill_md)
            print(f"\n[VALIDATION] ok={report.ok} lines={report.line_count}")
            if not report.ok:
                for i in report.issues:
                    print(f"  - [{i.code}] {i.message[:120]}")

            # Stampa prime 60 righe + ultime 30 del SKILL.md
            lines = skill_md.splitlines()
            print(f"\n[SKILL.MD PREVIEW — prime 60 righe di {len(lines)}]")
            print("\n".join(lines[:60]))
            print(f"\n[... {len(lines) - 90} righe centrali omesse ...]\n")
            print("\n".join(lines[-30:]))

        except Exception as e:
            print(f"[ERROR in F5] {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()

    await engine.dispose()
    print("\n" + "=" * 70)
    print("FINE TEST")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
