"""Demo end-to-end: simula un utente che completa il colloquio e produce un SKILL.md.

Modalità:
  --simulated  (default)  Usa FakeLLMClient con risposte canned. Costo: $0. Verifica solo
                          il wiring; il SKILL.md prodotto è simbolico.

  --real                  Usa l'API Anthropic reale. Richiede ANTHROPIC_API_KEY valida.
                          Simula un utente "Marco" che risponde a tutte le domande del
                          questionario con risposte plausibili.

Uso:
  python -m scripts.demo_interview --simulated
  python -m scripts.demo_interview --real
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

# Setup minimo env per i settings
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./storage/data/demo.db")


# Risposte sintetiche di un finto utente "Marco". Ordinate per blocco/sezione.
USER_TURNS = [
    "ok, iniziamo",
    "Studio diritto privato per l'esame universitario. Ci sto dietro da 8 mesi.",
    "So applicare le regole base sui contratti, fare un atto giuridico semplice.",
    "Non so ancora la responsabilità precontrattuale.",
    "Circa 18 ore a settimana.",
    "A strappi, soprattutto nei weekend e qualche sera.",
    "Perché devo passare l'esame.",
    "Sotto sotto perché voglio diventare avvocato.",
    "Allora, prendi il contratto: è un accordo tra due parti per costituire o modificare un rapporto giuridico.",
    "Perché serve una manifestazione di volontà reciproca.",
    "Le obbligazioni nascenti da contratto, mi sento sicuro.",
    "Ieri sera quando ho fatto un esercizio su un caso pratico.",
    "La differenza tra negozio giuridico e contratto, mi confonde sempre.",
    "Forse perché li ho studiati troppo vicini, mi sembrano uguali.",
    "Sì, pensavo che la capacità giuridica e quella di agire fossero la stessa cosa.",
    "L'ho scoperto sbagliando una domanda d'esame.",
    "Studiare per sintesi: mi viene bene ma non saprei dire perché.",
    "Forse perché mi obbliga a riformulare con parole mie.",
    # Blocco 2
    "Stamattina, nei primi 10 minuti ho aperto il libro e ho letto.",
    "No, non avevo in mente un obiettivo preciso.",
    "Mi sembra di aver capito quando rileggendo non incespico più.",
    "L'ho usato ieri sera quando ripassavo i diritti reali.",
    "Sì, mi succede spesso, direi 6 volte su 10.",
    "L'ultima volta era sulla rappresentanza, pensavo di sapere e poi ho fatto confusione tra diretta e indiretta.",
    "Torno indietro e rileggo le due pagine.",
    "L'ho fatto ieri.",
    "Di solito passo subito ad altro.",
    "Perché penso che il riposo serva di più.",
    "Penso che il tema fosse troppo difficile per me.",
    "L'ultima volta era un esame e ho pensato 'non sono portato per questa cosa'.",
    "Rileggo molto, scrivo riassunti, qualche volta faccio mappe.",
    "L'ultima volta ho letto il capitolo 3 volte, poi ho scritto un riassunto, poi l'ho riletto.",
    "Quello che ricordo: rileggo prima.",
    "Me l'ha insegnato il liceo, da solo non ho cambiato.",
    "Distribuirei l'ora più o meno equamente tra gli 8 argomenti.",
    "Gli ultimi 3 giorni rileggo tutto in fretta.",
    "Cerco di fare degli schemi che mettano in contrasto i due istituti.",
    "Mi è successo con possesso e detenzione, l'ho risolto facendo una tabellina.",
    "Ne ho sentito parlare ma non sono sicuro che funzionino davvero.",
    "Non le uso quasi mai.",
    "Direi 7 su 10 a rileggere, 3 a provare a ricordare.",
    "Perché rileggere mi dà sicurezza, ricordare mi dà ansia.",
    # Blocco 3
    "d) Mi serve, anche quando non mi va.",
    "Ieri sera, quando ero stanco ma ho aperto comunque il libro.",
    "In gran parte decido io, anche se il programma è dato.",
    "Posso scegliere quale capitolo affrontare prima, l'ho fatto stamattina.",
    "Quando ho risolto un caso pratico di responsabilità extracontrattuale.",
    "Quando ho fatto un compito sui beni e mi sentivo perso.",
    "Studio da solo, non ho un gruppo di studio.",
    "No, non ho qualcuno con cui parlarne, mi manca.",
    "Mi prendo una pausa, vado a correre.",
    "Sì, ha funzionato per quel pomeriggio.",
    "Dopo 20 minuti circa.",
    "Me ne accorgo dopo, quando mi rendo conto di aver letto senza capire.",
    "Sì, una pagina intera, mi succede 3 volte a settimana.",
    "Mi sento confuso dopo i primi 3-4 passaggi.",
    "Mi fermo e provo a ripetere a memoria.",
    "a) avere prima il quadro generale poi i dettagli.",
    "Sì, dipende dalla materia: in storia preferisco il passo dopo passo.",
    "Stanco, ma soddisfatto se ho capito qualcosa.",
    "Mezz'ora di pausa basta di solito.",
    "Sì, nel diritto pubblico mi si frigge la testa più in fretta.",
    "Perché lì manca la casistica, è tutta teoria.",
    # Blocco 4
    "Uso Google Calendar, ma non sempre.",
    "Ieri mi è scappata una scadenza per il libro da rendere in biblioteca.",
    "Questa settimana sto rivedendo i diritti reali, poi farò un esercizio.",
    "In media solo per 3-4 settimane su 8.",
    "Mi capita 2-3 volte di non riuscire a fare quello che avevo deciso.",
    "Vince il telefono, mi distraggo facilmente.",
    "Scrivania in camera, libro, computer, telefono accanto.",
    "Il telefono è il problema, ma mi sembra che il posto sia ok.",
    "c) Inizio con slancio e perdo colpi.",
    "Mi è successo questo mese: ho ripreso un corso e dopo 2 settimane ho mollato.",
    "Cerco di farlo a piccoli pezzi.",
    "L'ultima volta era un capitolo noioso sui beni demaniali, l'ho fatto in 4 sessioni brevi.",
    "c) collegarlo a qualcosa che già so.",
    "L'ultima volta che ho studiato la rappresentanza, ho pensato 'è come quando uno fa il delegato in calcio'.",
    "b) imparare bene quello che mi serve.",
    "Sì, dipende dalla materia: il diritto romano mi appassiona di più, lì voglio andare a fondo.",
    "Sì, sui contratti atipici, perché li trovo curiosi.",
    "L'ho letto stamattina su un blog.",
    "Sì, mi capita di pensare che l'autore semplifichi.",
    "Su un libro di filosofia del diritto, dissento sulla nozione di giustizia.",
    "Un esempio concreto.",
    "Ho capito la nozione di causa del contratto grazie al caso del 'matrimonio per gioco'.",
    "Voglio vedere un esempio prima, poi provo.",
    "L'ultima volta ho fatto un esercizio sull'ipoteca dopo aver visto un caso svolto.",
    "Evito gli audio puri, mi distraggo subito.",
    "Perché non mi piace stare fermo ad ascoltare.",
    "Sì, i video lunghi mi annoiano subito.",
    "Da sempre, anche al liceo.",
    # Blocco 5
    "b) migliorabile, ma fino a un certo punto.",
    "Un professore del liceo mi disse che non ero portato per le materie astratte.",
    "Davanti a qualcosa di molto difficile, mi paralizzo un attimo.",
    "L'ultima volta è stato la settimana scorsa con i diritti reali.",
    "Penso che conti più il lavoro, ma il talento aiuta.",
    "Conosco un amico che è migliorato tanto in matematica, ha cambiato metodo.",
    "Mi appassionano il calcio, il tennis e il cinema italiano.",
    "Saprei spiegare bene il calcio.",
    "Sì, in tattica calcistica c'è il concetto di ruolo che mi ricorda la rappresentanza.",
    "Sì, un collegamento di forma: la giurisprudenza è come un campionato di lungo periodo.",
    "Mi restano impressi i casi di cronaca giudiziaria, e gli aneddoti storici.",
    "Anni fa ho imparato il teorema di Pitagora con un esempio sulla scala appoggiata al muro.",
    "d) almeno non scendere sotto un mio minimo.",
    "Mi sembra di rispondere come sono davvero.",
    "Quando sbaglio mi do dello stupido.",
    "L'ultima volta ho riletto la pagina 10 volte e poi mi sono arrabbiato.",
    "Quando è troppo facile mi insospettisco.",
    "Cerco di alzare l'asticella, raramente tiro il fiato.",
    "b) compiti dove non sai come andrà, ma solo se sono da solo.",
    "Sì, in pubblico preferisco compiti sicuri.",
    "Ho un po' di ansia da prestazione, specialmente agli orali.",
    "Da sempre, anche a scuola.",
    "Il primo anno di università è stato bello, avevo un gruppo di studio.",
    "Ricordo che parlare delle cose le rendeva chiare.",
    "L'anno scorso ho rimandato due esami, sono stato due mesi giù.",
    "Ne sono uscito cambiando manuali, passando ai sintetici.",
    "Sì, il professore del primo anno che mi disse 'il diritto è un linguaggio, va parlato'.",
    "Mi ha lasciato l'idea che lo studio sia anche conversazione.",
    "Probabilmente che a volte mi blocco quando devo decidere da dove iniziare.",
    "Sì, mi paralizza la scelta del prossimo capitolo.",
]


async def run_demo_simulated() -> None:
    """Simulazione completa con LLMClient finto. Non chiama l'API."""
    sys.path.insert(0, str(Path(__file__).parent.parent))

    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.db.base import Base
    from app.db import models  # noqa: F401
    from app.services.interview_service import process_user_turn
    from app.services.session_repo import create_session, get_or_create_user, load_registry
    from tests.conftest import FakeLLMClient

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    SM = async_sessionmaker(bind=engine, expire_on_commit=False)

    fake = FakeLLMClient()
    block_idx = [1]
    section_completed_calls = [0]

    def faker(**kw):
        if kw.get("tool_choice"):
            return {
                "section_id": str(block_idx[0] - 1),
                "data": {"value": "stub"},
                "confidence": "media",
                "section_completed": (section_completed_calls[0] % 4 == 3),
            }
        # Ogni 22 turni utente, simuliamo un riassunto di fine blocco
        n_user = sum(1 for t in fake.calls if t.get("messages") and isinstance(t["messages"][-1].get("content"), str) and t["messages"][-1]["role"] == "user")
        if n_user > 0 and n_user % 22 == 0 and block_idx[0] <= 5:
            b = block_idx[0]
            block_idx[0] += 1
            return f"""📋 RIASSUNTO BLOCCO {b} — Sintesi simulata
Esempio di mini-riassunto del blocco.
🟢 Cosa è emerso: cose interessanti.
🟡 Cosa vorrei capire meglio: altre cose.

Vuoi:
a) andare avanti col Blocco {b + 1 if b < 5 else 'Profilo finale'}
b) una pausa breve
c) fermarci e riprendere un'altra volta?"""
        return f"Capito. Vuoi raccontarmi un esempio concreto degli ultimi giorni?"

    fake.get_response = faker

    async with SM() as db:
        user = await get_or_create_user(db)
        session = await create_session(db, user_id=user.user_id)

        for i, msg in enumerate(USER_TURNS, start=1):
            r = await process_user_turn(db=db, client=fake, session=session, user_message=msg)
            await db.flush()
            if r.mini_summary:
                print(f"[turn {i}] [FINE BLOCCO {r.block - 1 if r.block_completed else r.block}]")
            elif i % 10 == 0:
                print(f"[turn {i}] block={r.block} section={r.section} cost~0$")

        registry = load_registry(session)
        print(f"\nRegistry blocks_completed: {registry.blocks_completed}/5")
        print(f"Sections with data: {sum(1 for s in registry.sections.values() if s.data)}")
        print(f"Evidence items: {len(registry.evidence_log)}")
        print(f"\nTotale chiamate LLM (mock): {len(fake.calls)}")

    print(
        "\n✅ Demo simulata completata. Per generare un SKILL.md reale, esegui:\n"
        "   python -m scripts.demo_interview --real\n"
        "(richiede ANTHROPIC_API_KEY valida; costo stimato ~$0.95)"
    )


async def run_demo_real() -> None:
    """Demo con API reale. Costo stimato ~$0.95."""
    if not os.environ.get("ANTHROPIC_API_KEY") or os.environ["ANTHROPIC_API_KEY"] in ("", "test-key", "fake"):
        sys.exit("ANTHROPIC_API_KEY non configurata. Esci.")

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

    engine = create_async_engine("sqlite+aiosqlite:///./storage/data/demo.db", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    SM = async_sessionmaker(bind=engine, expire_on_commit=False)
    client = get_llm_client()

    async with SM() as db:
        user = await get_or_create_user(db)
        session = await create_session(db, user_id=user.user_id)
        await db.commit()

        # Apertura
        from app.api.interview import start_interview as _  # warm-up imports

        for i, msg in enumerate(USER_TURNS[:30], start=1):
            print(f"[user turn {i}] {msg[:60]}...")
            r = await process_user_turn(db=db, client=client, session=session, user_message=msg)
            await db.commit()
            print(f"[assistant] {r.assistant_message[:100]}...")
            if r.mini_summary:
                print(f"🎯 FINE BLOCCO {r.block - 1}")

        version = await generate_profile_skill_md(
            db=db, client=client, session=session,
            user_name_or_anonymous="Marco (demo)", is_major_update=False,
        )
        await db.commit()

        print(
            f"\n✅ SKILL.md generato: {version.skill_md_path}\n"
            f"   Versione: {version.version}\n"
            f"   Qualità: {version.interview_quality}\n"
            f"   Costo totale: ${version.total_cost_usd:.4f}"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--real", action="store_true", help="Usa l'API Anthropic reale (costoso)")
    args = parser.parse_args()
    if args.real:
        asyncio.run(run_demo_real())
    else:
        asyncio.run(run_demo_simulated())


if __name__ == "__main__":
    main()
