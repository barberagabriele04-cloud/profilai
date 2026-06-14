"""Test della validazione hard-coded delle risposte LLM."""

import pytest

from app.llm.response_check import check_response, BANLIST_TECHNICAL, BANLIST_VARK


def test_simple_valid_turn():
    r = check_response("Capisco. Quando è successo l'ultima volta?")
    assert r.ok
    assert r.violations == []


def test_two_questions_rejected():
    r = check_response("Capisci? E poi dimmi: quando è successo?")
    assert not r.ok
    assert any("Più di una domanda" in v for v in r.violations)


def test_banlist_technical_rejected():
    for term in ["metacognizione", "retrieval practice", "carico cognitivo", "mindset", "SDT"]:
        text = f"Stiamo parlando di {term}. Vuoi continuare?"
        r = check_response(text)
        assert not r.ok, f"banlist '{term}' should be rejected"
        assert any(term.lower() in v.lower() for v in r.violations)


def test_banlist_vark_rejected():
    r = check_response("Probabilmente sei un visivo. Vuoi parlarmene?")
    assert not r.ok
    assert any("visivo" in v.lower() for v in r.violations)


def test_end_of_block_check_exempt():
    text = """📋 RIASSUNTO BLOCCO 1 — Punto di partenza
Studi diritto privato da 8 mesi. 18 ore/sett a strappi.
🟢 Cosa è emerso: capisci le procedure.
🟡 Cosa vorrei capire meglio: i collegamenti tra istituti.

Vuoi:
a) andare avanti col Blocco 2
b) una pausa breve
c) fermarci e riprendere un'altra volta?"""
    r = check_response(text)
    assert r.ok, f"Expected end-of-block check to be exempt, got: {r.violations}"


def test_excessive_length_rejected():
    long_text = "Capisco e mi sembra molto significativo quello che hai detto, " * 30 + "Quando?"
    r = check_response(long_text)
    assert not r.ok
    assert any("troppo lungo" in v.lower() for v in r.violations)


def test_feedback_message_present_when_violations():
    r = check_response("Stiamo parlando di mindset. Capisci?")
    assert not r.ok
    msg = r.feedback_message()
    assert "protocollo" in msg.lower()
    assert "mindset" in msg.lower()
