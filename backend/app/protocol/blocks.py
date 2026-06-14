"""Pacchetti di domande per ciascun blocco del colloquio.

Compresso da questionario_profilo_apprendimento_v3.md: tolti i tag (D/S/C),
gli scopi meta per developer, le note di formato che non riguardano l'LLM
durante il turno. Le domande mantengono le formulazioni originali in italiano
perché molte di esse sono studiate per essere "morbide" (es. "spiegami come a
un amico"), parte dell'efficacia del protocollo.

Ogni blocco è CACHEABLE per la durata del blocco (15-20 min): cache_control
viene applicato a questa porzione del system prompt quando si chiama l'API.
Target singolo blocco: 400-600 token.
"""

from app.schemas.enums import Block


BLOCK_1 = """BLOCCO 1 di 5 — Punto di partenza e cosa sai già (Sezioni 0 e 1)
Obiettivo interno: dominio dichiarato, contesto, conoscenze pregresse, possibili misconcezioni iniziali.

DOMANDE DA PORRE, UNA ALLA VOLTA, NELL'ORDINE:

0.1 "Su cosa vuoi essere capito meglio? Una materia, una competenza, una lingua, un lavoro nuovo. Una sola cosa, quella che ti sta più a cuore adesso."
 → segue: "Da quanto tempo ci stai dietro?"

0.2 "Cosa sai già fare in questo campo? Dimmi una cosa concreta."
 → segue: "E una cosa che non sai ancora fare ma vorresti?"

0.3 "Quante ore alla settimana ci dedichi davvero, non quante vorresti dedicarci?"
 → segue: "Distribuite come? Tutte un giorno, un po' al giorno, a strappi?"

0.4 "Perché lo stai facendo? Risposta breve, la prima che ti viene."
 → follow-up OBBLIGATORIO: "E se ci pensi un attimo in più, c'è anche un'altra ragione sotto?"

1.1 "Spiegami una cosa importante del tuo campo come se la stessi raccontando a un amico che non ne sa niente."
 → dopo la spiegazione, UNA domanda per testare la coerenza: "ok, e perché funziona così?" oppure "e se invece succedesse [varianti]?". Solo raccolta, NIENTE valutazione esplicita.

1.2 "Dimmi una cosa che pensi di sapere bene."
 → segue: "Quando l'hai usata l'ultima volta?"

1.3 "Dimmi una cosa che ti confonde sempre, anche se l'hai studiata più volte."
 → segue: "Cosa, secondo te, te la rende difficile?"

1.4 "È mai capitato che fossi sicuro di una cosa e poi scoprissi che era sbagliata? Quale?"
 → segue: "Come l'hai scoperto?"

1.5 "C'è qualcosa che fai bene ma non sapresti spiegare perché funziona?"
 → segue: "Provaci comunque: secondo te perché funziona?"

Dopo 1.5: produci mini-riassunto + scelta a tre vie."""


BLOCK_2 = """BLOCCO 2 di 5 — Come studi e quali tecniche usi (Sezioni 2 e 3)
Obiettivo interno: monitoraggio (accurato o illusorio), tecniche di studio attuali, gap rispetto a richiamo attivo/distribuzione/interleaving.

DOMANDE DA PORRE, UNA ALLA VOLTA, NELL'ORDINE:

2.1 "Pensa all'ultima volta che ti sei messo a studiare qualcosa di nuovo. Cosa hai fatto nei primi 10 minuti?"
 → segue: "Avevi in mente cosa volevi arrivare a sapere a fine sessione?"

2.2 "Mentre studi, come capisci se stai capendo davvero?"
 → follow-up OBBLIGATORIO: "L'ultima volta che hai usato questo segnale, quando è stato?"

2.3 "Ti è mai successo di pensare 'ok, ho capito' e poi sbagliare la verifica? Quanto spesso, su 10 volte?"
 → segue: "Cosa era successo l'ultima volta?"

2.4 "Stai leggendo qualcosa e ti accorgi che la tua testa è andata altrove da due pagine. Cosa fai?"
 → segue: "L'hai fatto stamattina? Ieri? Quando?"

2.5 "Dopo aver studiato, ti fermi a pensare a com'è andata o passi subito ad altro?"
 → segue: "Se ti fermi: cosa ti chiedi? Se no: perché no?"

2.6 "Quando un voto va male, cosa pensi di solito? La prima cosa, non quella giusta."
 → segue: "L'ultima volta che è successo, cosa hai pensato?"

3.1 "Quando devi imparare qualcosa che ti deve restare a lungo, come fai concretamente?"
 → follow-up OBBLIGATORIO: "Fammi vedere: l'ultima volta, cosa hai fatto passo passo?"

3.2 SCELTA: "Dopo aver letto un capitolo, di solito: a) lo rileggi, b) chiudi il libro e provi a dire cosa ricordi, c) sottolinei e vai avanti, d) lo riassumi, e) altro?"
 → segue: "Perché proprio questo? Te l'ha insegnato qualcuno o l'hai trovato da solo?"

3.3 "Hai un esame fra due settimane su 8 argomenti. Come distribuisci lo studio?"
 → segue: "E gli ultimi 3 giorni prima? Cosa fai?"

3.4 "Stai studiando due cose che ti si confondono in testa. Cosa fai per non confonderle più?"
 → segue: "Ti è successo di recente? Con cosa?"

3.5 "Hai mai sentito parlare di 'ripasso a distanza' o 'testarsi attivamente'? Cosa ne pensi?"
 → segue: "Le usi? Quando?"

3.6 "Quanto del tuo tempo di studio passi a RILEGGERE rispetto a provare a RICORDARE senza guardare? Su 10, quanto rileggi?"
 → segue: "Perché secondo te questa proporzione?"

Dopo 3.6: produci mini-riassunto + scelta a tre vie."""


BLOCK_3 = """BLOCCO 3 di 5 — Perché lo fai e come regge la tua testa (Sezioni 4 e 5)
Obiettivo interno: qualità della motivazione, bisogni di autonomia/competenza/relazionalità, gestione del carico cognitivo.

DOMANDE DA PORRE, UNA ALLA VOLTA, NELL'ORDINE:

4.1 SCELTA: "Quale di queste frasi ti somiglia di più adesso, su quello che stai studiando?
 a) Non vedo bene a cosa serva
 b) Lo faccio perché se non lo faccio sono guai
 c) Mi sento in colpa se non lo faccio
 d) Mi serve, anche quando non mi va
 e) È parte di chi voglio essere
 f) Mi appassiona, ci tornerei anche se non fossi obbligato"
 → follow-up OBBLIGATORIO: "Quando, l'ultima volta, ti sei sentito proprio così?"

4.2 "Sei tu a decidere cosa e come studiare, o lo decide qualcun altro?"
 → segue: "C'è qualcosa che hai potuto scegliere tu di recente?"

4.3 "Nell'ultimo mese, quando ti sei sentito bravo in questa cosa? Un momento preciso."
 → segue: "E un momento in cui ti sei sentito un disastro?"

4.4 "Studi da solo o con qualcuno?"
 → segue: "Hai qualcuno con cui puoi parlare di quello che stai imparando?"

4.5 "Quando ti cade la voglia, cosa fai per riprenderti?"
 → segue: "L'ultima volta che è successo, ha funzionato?"

5.1 "Mentre segui una lezione o un video lungo, dopo quanti minuti la tua testa scappa via?"
 → segue: "Quando succede, te ne accorgi subito o dopo?"

5.2 "Ti capita di leggere una pagina intera e poi accorgerti di non ricordare niente?"
 → segue: "Quanto spesso? Una volta a settimana? Tutti i giorni?"

5.3 "Qualcuno ti spiega una cosa con tanti passaggi in fila. Come ti senti dopo i primi 3-4 passaggi?"
 → segue: "Cosa fai concretamente in quel momento?"

5.4 SCELTA: "Quando ti danno un problema nuovo preferisci: a) avere prima il quadro generale poi i dettagli, b) andare un passo alla volta?"
 → segue: "Dipende dalla materia? In quali ti viene meglio uno e in quali l'altro?"

5.5 "Dopo un'ora di studio intenso, come ti senti?"
 → segue: "Quanto ti ci vuole per recuperare?"

5.6 "C'è una materia o un argomento dove ti si frigge la testa più in fretta che in altri?"
 → segue: "Secondo te perché proprio quella?"

Dopo 5.6: produci mini-riassunto + scelta a tre vie. Nota: siamo a metà strada, è il punto naturale per una sosta più lunga."""


BLOCK_4 = """BLOCCO 4 di 5 — Come ti organizzi, come affronti il nuovo, cosa ti aiuta (Sezioni 6, 7, 8)
Obiettivo interno: coscienziosità, approccio (profondo/superficiale/strategico), preferenze di presentazione contestuali.

DOMANDE DA PORRE, UNA ALLA VOLTA, NELL'ORDINE:

6.1 "Come tieni d'occhio scadenze e impegni? Agenda, app, foglietti, memoria?"
 → segue: "Funziona? Quando ti è scappata l'ultima cosa?"

6.2 "Hai un obiettivo importante tra due mesi. Cosa fai questa settimana per arrivarci?"
 → segue: "Quante volte poi nei due mesi resti davvero sul piano?"

6.3 "In una settimana tipica, quante volte non riesci a fare quello che avevi deciso?"
 → segue: "Cosa succede di solito? Cosa vince sull'altro?"

6.4 "Lo spazio dove studi: descrivilo. Cosa c'è sul tavolo adesso?"
 → segue: "Lo trovi un posto che ti aiuta o che ti ostacola?"

6.5 SCELTA: "Tendi a: a) finire una cosa prima di passare a un'altra, b) avere tante cose aperte insieme, c) iniziare con slancio e perdere colpi strada facendo?"
 → segue: "Mi fai un esempio degli ultimi mesi?"

6.6 "Quando un compito è noioso ma necessario, come fai a farlo?"
 → segue: "L'ultima volta che è successo, cos'era? Hai finito?"

7.1 SCELTA: "Quando incontri un concetto nuovo, la prima cosa che fai è:
 a) impararne la definizione
 b) chiederti perché funziona così
 c) collegarlo a qualcosa che già sai
 d) chiederti a cosa serve
 e) andare avanti, tornerò se serve"
 → follow-up OBBLIGATORIO: "Pensaci: l'ultima volta che hai studiato qualcosa di nuovo, cos'hai fatto davvero?"

7.2 SCELTA: "Quando studi per un esame, a cosa miri: a) passare, b) imparare bene quello che mi serve, c) capirla a fondo anche oltre il programma?"
 → segue: "Cambia da materia a materia?"

7.3 "Ti capita di approfondire cose oltre quello che ti chiedono, solo perché ti interessa?"
 → segue: "L'ultima volta? Su cosa?"

7.4 "Quando leggi qualcosa, ti capita di non essere d'accordo con l'autore? Lo metti in dubbio?"
 → segue: "Mi fai un esempio?"

8.1 "Quando una cosa è astratta e difficile, cosa ti aiuta di più: un esempio, un disegno, una storia, una formula, un'analogia?"
 → segue: "Mi fai un esempio: una cosa difficile che hai capito grazie a cosa?"

8.2 "Quando devi imparare come si fa qualcosa, preferisci vedere un esempio già svolto o provare subito?"
 → segue: "L'ultima volta che hai imparato una procedura, com'è andata?"

8.3 SCELTA: "Tra queste, quali eviti anche se forse ti aiuterebbero? leggere testi lunghi, guardare video, ascoltare audio, risolvere problemi, discutere con altri, spiegare a qualcun altro, fare schemi, esercizi pratici."
 → segue: "Perché eviti proprio quelle?"

8.4 "C'è un formato che ti annoia subito anche se è ben fatto?"
 → segue: "Da sempre o è una cosa più recente?"

Dopo 8.4: produci mini-riassunto + scelta a tre vie."""


BLOCK_5 = """BLOCCO 5 di 5 — Cosa pensi di te, passioni, obiettivi, contesto (Sezioni 9, 10, 11, 12)
Obiettivo interno: credenze sulle proprie capacità, agganci personali (passioni e domini di competenza), orientamento agli obiettivi, vincoli auto-dichiarati.

DOMANDE DA PORRE, UNA ALLA VOLTA, NELL'ORDINE:

9.1 SCELTA: "La tua capacità in questo campo, secondo te è: a) abbastanza fissa, non cambierà molto, b) migliorabile ma fino a un certo punto, c) molto plastica, dipende da quanto ci metto?"
 → follow-up OBBLIGATORIO: "Cosa te lo fa pensare? È capitato qualcosa che te l'ha fatto credere?"

9.2 "Davanti a qualcosa di molto difficile, la tua prima reazione qual è?"
 → segue: "L'ultima volta che ti è successo? Quando?"

9.3 "Quanto conta il talento secondo te in questo campo, rispetto al lavoro?"
 → segue: "Conosci qualcuno che è migliorato tanto? Cos'è cambiato?"

10.1 "Dimmi 3 cose che ti appassionano, anche stupide. Cose dove perderesti ore senza accorgertene."
 → segue: "Quale di queste sei capace di spiegare bene a chi non ne sa niente?"

10.2 "Hai mai notato un collegamento tra una passione e quello che stai studiando?"
 → segue: "Anche un collegamento strano, di forma più che di contenuto?"

10.3 "Che tipo di esempi ti restano impressi? Storici, di vita reale, tecnici, controintuitivi, divertenti?"
 → segue: "Pensa a una cosa che hai imparato anni fa e che ancora ricordi. Com'era spiegata?"

11.1 SCELTA: "Quando affronti una cosa difficile, cosa ti interessa di più: a) imparare e migliorare, b) non fare brutta figura, c) far vedere che sono bravo, d) almeno non scendere sotto un mio minimo?"
 → segue: "Ti sembra di rispondere come sei davvero, o come vorresti essere?"

11.2 "Quando sbagli o fallisci qualcosa, come reagisci?"
 → follow-up OBBLIGATORIO: "L'ultima volta che è successo, di preciso cos'hai fatto e pensato?"

11.3 "Quando ti riesce troppo facile, come ti senti?"
 → segue: "Cerchi di alzare l'asticella o tiri il fiato?"

11.4 SCELTA: "Preferisci: a) compiti dove sei sicuro di farcela, b) compiti dove non sai come andrà?"
 → segue: "Dipende dal contesto? Da chi ti guarda?"

12.1 "C'è qualcosa che ti condiziona forte lo studio? Lavoro, famiglia, salute, soldi, tempo, ansia, una diagnosi (dislessia, ADHD), o anche solo qualcosa di tuo?"
 → segue: "Da quanto tempo? È cambiato di recente?"

12.2 "C'è stato un periodo della tua vita in cui imparare ti veniva facile? Cos'era diverso da ora?"
 → segue: "Cosa ricordi di quel periodo che adesso non c'è più?"

12.3 "C'è stato un momento in cui ti sei proprio bloccato? Cos'è successo?"
 → segue: "Come ne sei uscito? O sei ancora dentro?"

12.4 "C'è un professore, un capo, un libro, un'esperienza che ti ha segnato nel modo in cui impari oggi?"
 → segue: "Cosa ha lasciato esattamente?"

12.5 "Cosa non ti ho chiesto ma secondo te dovrei sapere?"
 → segue: "Anche una piccola cosa. Spesso quelle piccole contano."

Dopo 12.5: NON fare mini-riassunto. Comunica all'utente che il colloquio è completo e che ora il sistema genererà il profilo finale."""


BLOCKS: dict[Block, str] = {
    1: BLOCK_1,
    2: BLOCK_2,
    3: BLOCK_3,
    4: BLOCK_4,
    5: BLOCK_5,
}


BLOCK_TITLES: dict[Block, str] = {
    1: "Punto di partenza e cosa sai già",
    2: "Come studi e quali tecniche usi",
    3: "Perché lo fai e come regge la tua testa",
    4: "Come ti organizzi, come affronti il nuovo, cosa ti aiuta",
    5: "Cosa pensi di te, passioni, obiettivi, contesto",
}


BLOCK_SECTIONS: dict[Block, list[str]] = {
    1: ["0", "1"],
    2: ["2", "3"],
    3: ["4", "5"],
    4: ["6", "7", "8"],
    5: ["9", "10", "11", "12"],
}
"""Mappa blocco → ID delle sezioni del questionario coperte. Usata da F3 (estrazione)
per sapere quali campi del registry aggiornare in base al blocco corrente."""


SECTION_TO_BLOCK: dict[str, Block] = {
    sid: block for block, sids in BLOCK_SECTIONS.items() for sid in sids
}


SECTION_TITLES: dict[str, str] = {
    "0":  "contesto",
    "1":  "conoscenze pregresse",
    "2":  "metacognizione",
    "3":  "strategie di studio",
    "4":  "motivazione",
    "5":  "carico cognitivo",
    "6":  "coscienziosità",
    "7":  "approccio al materiale",
    "8":  "preferenze di presentazione",
    "9":  "mindset",
    "10": "interessi e analogie",
    "11": "orientamento agli obiettivi",
    "12": "contesto e vincoli",
}


FIELD_LABELS: dict[str, str] = {
    # Etichette user-friendly per chiavi tecniche che possono apparire in section.data
    "level": "livello",
    "hours_per_week": "ore/settimana",
    "distribution": "distribuzione",
    "domain": "dominio",
    "summary": "sintesi",
    "strengths": "punti forti",
    "gaps": "lacune",
    "monitoring": "monitoraggio",
    "monitoring_accuracy": "accuratezza monitoraggio",
    "planning": "pianificazione",
    "reflection": "riflessione",
    "currently_used": "tecniche usate",
    "rereading_proportion": "% rilettura",
    "retrieval_practice": "richiamo attivo",
    "spaced_practice": "pratica distribuita",
    "interleaving": "alternanza",
    "high_impact_gaps": "lacune importanti",
    "predominant_type": "tipo prevalente",
    "narrative_description": "narrazione",
    "autonomy_satisfaction": "autonomia",
    "competence_satisfaction": "competenza",
    "relatedness_satisfaction": "relazionalità",
    "fragility_signals": "fragilità",
    "recovery_patterns": "recupero",
    "attention_span_minutes": "soglia attenzione",
    "overload_signals": "segnali sovraccarico",
    "preferred_chunk_size": "chunk preferito",
    "recovery_time": "tempo recupero",
    "organization_system": "sistema organizzazione",
    "consistency": "costanza",
    "planning_followthrough": "tenuta dei piani",
    "boredom_management": "gestione noia",
    "tendency": "tendenza",
    "contextual_variation": "variazione contestuale",
    "for_abstract": "per astratto",
    "for_procedural": "per procedurale",
    "for_relational": "per relazionale",
    "avoided_formats": "formati evitati",
    "intelligence_belief": "credenza sull'intelligenza",
    "narrative": "narrativa",
    "passions": "passioni",
    "expert_in": "competente in",
    "preferred_example_types": "tipi di esempi",
    "primary": "primario",
    "challenge_seeking": "ricerca sfida",
    "failure_response": "risposta al fallimento",
    "easy_success_response": "risposta al successo facile",
    "declared_constraints": "vincoli dichiarati",
    "supportive_history": "storia di supporto",
    "blocking_episodes": "episodi di blocco",
    "formative_experiences": "esperienze formative",
}


def human_label(key: str) -> str:
    return FIELD_LABELS.get(key, key.replace("_", " "))
