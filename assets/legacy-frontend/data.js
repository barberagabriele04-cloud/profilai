// ===== profilai — registry of blocks/sections/traits + scripted demo turns =====

// 5 blocchi (psicologia cognitiva, evidence-based — niente VARK/stili).
window.BLOCKS = [
  { id: 'B1', name: 'Contesto cognitivo',     code: 'B1' },
  { id: 'B2', name: 'Apprendimento e memoria', code: 'B2' },
  { id: 'B3', name: 'Attenzione e regolazione', code: 'B3' },
  { id: 'B4', name: 'Motivazione e obiettivi', code: 'B4' },
  { id: 'B5', name: 'Espressione e comunicazione', code: 'B5' },
];

// 13 sezioni (2-3 per blocco).
window.SECTIONS = [
  { id: 'S1.1', block: 'B1', name: 'modalità rappresentative' },
  { id: 'S1.2', block: 'B1', name: 'carico cognitivo' },
  { id: 'S1.3', block: 'B1', name: 'fonti di rumore' },

  { id: 'S2.1', block: 'B2', name: 'pratica ripetuta' },
  { id: 'S2.2', block: 'B2', name: 'elaborazione profonda' },
  { id: 'S2.3', block: 'B2', name: 'recupero attivo' },

  { id: 'S3.1', block: 'B3', name: 'ambienti che reggono' },
  { id: 'S3.2', block: 'B3', name: 'transizioni e pause' },

  { id: 'S4.1', block: 'B4', name: 'senso e direzione' },
  { id: 'S4.2', block: 'B4', name: 'ostacoli ricorrenti' },
  { id: 'S4.3', block: 'B4', name: 'orizzonte temporale' },

  { id: 'S5.1', block: 'B5', name: 'registro preferito' },
  { id: 'S5.2', block: 'B5', name: 'output e feedback' },
];

// Tratti — campi semantici estratti dalle risposte dell'utente.
window.TRAITS = [
  { id: 't-1',  section: 'S1.1', label: "spiegare per capire",       desc: "Il momento di comprensione coincide col momento in cui ridici a voce." },
  { id: 't-2',  section: 'S1.1', label: "click in dialogo",          desc: "Le cose si chiariscono quando le rimetti in mano a qualcun altro." },
  { id: 't-3',  section: 'S1.1', label: "quaderno di spiegazioni",   desc: "Tieni un archivio di spiegazioni per studenti immaginari." },
  { id: 't-4',  section: 'S1.2', label: "astrazione che scivola",    desc: "Senza esempio concreto, l'idea sparisce dopo due giorni." },
  { id: 't-5',  section: 'S1.2', label: "bisogno di ancora",         desc: "La memoria a lungo termine si appiglia all'esempio, non al concetto." },
  { id: 't-6',  section: 'S1.3', label: "rumore di fondo",           desc: "Un caffè aperto, una mensa: meglio del silenzio assoluto." },
  { id: 't-7',  section: 'S1.3', label: "il silenzio inquieta",      desc: "Stanza vuota = stato di allarme, non di concentrazione." },

  { id: 't-8',  section: 'S2.3', label: "le note come ancora",       desc: "Senza le proprie note il riavvio è regressivo." },
  { id: 't-9',  section: 'S2.3', label: "titoli e grassetti",        desc: "Fallback: scorrere i landmark del testo invece di ricostruire." },
  { id: 't-10', section: 'S2.3', label: "recupero attivo (evitato)", desc: "Conosce il valore del ricordare a freddo, ma lo evita perché espone." },
  { id: 't-11', section: 'S2.1', label: "pratica nel corpo",         desc: "La pratica distribuita è naturale sulla musica, non sulla teoria." },
  { id: 't-12', section: 'S2.1', label: "non transferisce",          desc: "Strategia efficace su un dominio fisico, ma non trasferita al teorico." },

  { id: 't-13', section: 'S3.1', label: "stessa frase, terza volta", desc: "Riconosce il segnale di uscita — ma sempre in ritardo." },
  { id: 't-14', section: 'S3.2', label: "rientro corporeo",          desc: "Cammina, cambia postura. Non si convince mentalmente." },
  { id: 't-15', section: 'S3.2', label: "libro aperto come segno",   desc: "Si rifiuta di chiudere 'il contratto' con l'interruzione." },

  { id: 't-16', section: 'S4.1', label: "scadenza esterna",          desc: "Da solo non si basta — il tempo deve essere ancorato a qualcosa fuori." },
  { id: 't-17', section: 'S4.1', label: "destinatario specifico",    desc: "Non basta l'obiettivo: serve qualcuno a cui consegnare." },
  { id: 't-18', section: 'S4.3', label: "orizzonte che si dilata",   desc: "Senza ancoraggio il tempo si allunga senza che ne tenga conto." },

  { id: 't-19', section: 'S5.1', label: "voce in movimento",         desc: "Pensa camminando. Da fermo perde il filo." },
  { id: 't-20', section: 'S5.1', label: "scrittura come imbuto",     desc: "Troppo lenta per il pensiero — utile come archivio, non come motore." },
  { id: 't-21', section: 'S5.2', label: "domande, non giudizi",      desc: "Il feedback interrogativo lo porta avanti; quello valutativo lo ferma." },
];

// Scripted demo conversation — focus su blocco 1 (pieno) poi accelera.
// Ogni step: kind ∈ { 'assistant', 'user', 'block-complete', 'start-block', 'pause-section' }
// 'user' steps definiscono anche quali tratti germinano.

window.DEMO = [
  // ===== Inizio: il colloquio si apre sul blocco 1 =====
  { kind: 'start-block',  block: 'B1' },
  { kind: 'assistant',    text: 'Iniziamo da qualcosa di concreto. Pensa all\'ultima volta che hai capito davvero qualcosa di nuovo — non solo memorizzato, capito. Cosa stavi facendo?' },
  { kind: 'user',         text: 'Stavo cercando di spiegarlo a un amico al bar. A metà spiegazione mi sono accorto che non lo sapevo davvero, e proprio lì è cliccato.', traits: ['t-1', 't-2'], section: 'S1.1' },

  { kind: 'assistant',    text: 'Interessante. Quel "spiegare a qualcuno" — succede spesso che ti aiuti?' },
  { kind: 'user',         text: 'Sempre. Ho un quaderno di "spiegazioni a immaginari studenti". Mi viene meglio così che leggere e rileggere.', traits: ['t-3'], section: 'S1.1' },

  { kind: 'assistant',    text: 'E quando una cosa ti scivola via — non si fissa proprio — cosa noti? Tipo di contenuto, momento, contesto?' },
  { kind: 'user',         text: 'Mi scivola via tutto ciò che è solo astratto. Senza esempio concreto a cui agganciarlo, dopo due giorni è polvere.', traits: ['t-4', 't-5'], section: 'S1.2' },

  { kind: 'assistant',    text: 'Cosa rende un ambiente "abitabile" per pensare bene, secondo te?' },
  { kind: 'user',         text: 'Silenzio sì, ma non totale. Caffè aperto va benissimo. Stanza vuota e silenzio assoluto mi inquieta.', traits: ['t-6', 't-7'], section: 'S1.3' },

  { kind: 'block-complete', block: 'B1', summary: `In questo primo blocco è emerso che pensi attraverso **spiegazioni vive** — il momento in cui capisci coincide con il momento in cui ridici. Le idee si fissano quando hai un *esempio concreto* a cui legarle: l'astrazione pura ti scivola via. Lavori meglio in ambienti con un *rumore di fondo modulato* (caffè, mensa, stanza con altre persone in attività). Il silenzio totale è una condizione, non la condizione.\n\nQuesti sono indizi, non etichette. Continueremo a rifinirli.` },

  // ===== Blocco 2: 3 turni, poi completa =====
  { kind: 'start-block',  block: 'B2' },
  { kind: 'assistant',    text: 'Bene. Spostiamoci su come trattieni le cose nel tempo. Quando devi tornare su un argomento dopo settimane, qual è la prima cosa che fai?' },
  { kind: 'user',         text: 'Cerco le mie note. Ma se non le trovo, riapro il libro e leggo solo i titoli e i grassetti.', traits: ['t-8', 't-9'], section: 'S2.3' },

  { kind: 'assistant',    text: 'Ripassi mai a freddo — senza fonti aperte, provando a ricostruire?' },
  { kind: 'user',         text: 'Raramente. Mi sento esposto. Ma quando lo faccio funziona meglio, lo so.', traits: ['t-10'], section: 'S2.3' },

  { kind: 'assistant',    text: 'E la pratica ripetuta — ripetere a distanze crescenti, esercizi distribuiti — fa parte di come studi?' },
  { kind: 'user',         text: 'Sulla teoria no, sulla musica sì. Con il sax è ovvio, con la storia non mi viene in mente.', traits: ['t-11', 't-12'], section: 'S2.1' },

  { kind: 'block-complete', block: 'B2', summary: `Conosci il valore del **recupero attivo** ma lo eviti perché ti espone. Sai che funziona — lo sperimenti già in un dominio fisico (musica) — ma non lo trasferisci alla teoria. Le tue note sono un *ancoraggio*: se ci sono, riprendi; se mancano, regredisci al titolo+grassetto.\n\nPotrebbe essere utile esplicitare quella conoscenza che già hai sul corpo.` },

  // ===== Blocco 3: 2 turni, accelerato =====
  { kind: 'start-block',  block: 'B3' },
  { kind: 'assistant',    text: 'Quando ti accorgi di non essere più presente in quello che stai facendo — cosa succede subito prima?' },
  { kind: 'user',         text: 'Mi accorgo che sto leggendo la stessa frase per la terza volta. A quel punto è già tardi.', traits: ['t-13'], section: 'S3.1' },

  { kind: 'assistant',    text: 'E come rientri, di solito?' },
  { kind: 'user',         text: 'Cambio postura, mi alzo, faccio dieci passi. Non chiudo il libro, lo lascio aperto come un segno.', traits: ['t-14', 't-15'], section: 'S3.2' },

  { kind: 'block-complete', block: 'B3', summary: `Hai un **segnale di uscita** chiaro (rilettura della stessa frase) ma lo riconosci sempre *in ritardo*. Il rientro è corporeo, non mentale — cammini, non ti convinci. Lasciare il libro aperto è una scelta sottile: ti rifiuti di chiudere "il contratto" con l'interruzione.\n\nC'è qui un meccanismo che vale la pena nominare.` },

  // ===== Blocco 4 e 5: sintetici, per arrivare alla fine =====
  { kind: 'start-block',  block: 'B4' },
  { kind: 'assistant',    text: 'Pensa a un progetto che hai portato a termine. Cosa l\'ha tenuto in piedi?' },
  { kind: 'user',         text: 'Una scadenza esterna e l\'idea di consegnarlo a qualcuno di specifico. Da solo non mi basto.', traits: ['t-16', 't-17'], section: 'S4.1' },

  { kind: 'assistant',    text: 'E uno che hai abbandonato — cosa ti ha fatto mollare?' },
  { kind: 'user',         text: 'L\'orizzonte si è allungato senza che me ne accorgessi. Da tre settimane è diventato "quando avrò tempo".', traits: ['t-18'], section: 'S4.3' },

  { kind: 'block-complete', block: 'B4', summary: `**Hai bisogno di un destinatario**, non solo di un obiettivo. Il tempo, quando non è ancorato a una consegna, si dilata in modo che non sai gestire. Non è disciplina: è geometria.\n\nLa direzione viene da fuori più che da dentro — non è un difetto, è un'informazione su dove mettere le strutture.` },

  { kind: 'start-block',  block: 'B5' },
  { kind: 'assistant',    text: 'Quando spieghi qualcosa che ti sta a cuore, in che modo lo fai meglio: a voce, scritto, disegnato, fatto vedere?' },
  { kind: 'user',         text: 'A voce, ma camminando. Da fermo perdo il filo. Scritto è troppo lento, mi annoio prima di finire.', traits: ['t-19', 't-20'], section: 'S5.1' },

  { kind: 'assistant',    text: 'E che tipo di feedback ti serve per migliorare?' },
  { kind: 'user',         text: 'Domande, non giudizi. "E qui cosa intendi?" mi fa pensare. "Bravo" non mi serve.', traits: ['t-21'], section: 'S5.2' },

  { kind: 'block-complete', block: 'B5', summary: `Pensi **in movimento, ad alta voce**, in dialogo. La scrittura è un imbuto stretto per te: utile come archivio, non come pensiero. Cerchi un feedback *interrogativo*, non valutativo — il "ti restituisco una domanda" ti porta avanti, il giudizio ti ferma.\n\nQuesto chiude i 5 blocchi.`, isFinal: true },
];
