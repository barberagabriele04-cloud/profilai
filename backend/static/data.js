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
