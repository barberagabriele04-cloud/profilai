"""Test della crittografia at-rest."""

import os

import pytest

from app.utils.crypto import decrypt, decrypt_str, encrypt, encrypt_str


def test_roundtrip_bytes():
    pt = b"profilo sensibile dell'utente"
    ct = encrypt(pt)
    assert ct != pt
    assert decrypt(ct) == pt


def test_roundtrip_str():
    pt = "Marco ha ansia da prestazione (auto-riportata)"
    ct = encrypt_str(pt)
    recovered = decrypt_str(ct)
    assert recovered == pt


def test_tamper_detection_raises():
    ct = bytearray(encrypt_str("dati personali"))
    ct[-1] ^= 0xFF
    with pytest.raises(Exception):
        decrypt_str(bytes(ct))


def test_nonce_is_random():
    pt = "stesso plaintext"
    ct1 = encrypt_str(pt)
    ct2 = encrypt_str(pt)
    assert ct1 != ct2, "Same plaintext must produce different ciphertexts (random nonce)"
