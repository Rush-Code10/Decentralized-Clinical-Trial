from __future__ import annotations

import base64
import hashlib
import json


class AESEncryptionSimulator:
    """Small symmetric wrapper that simulates encrypted local storage."""

    def __init__(self, key_material: str) -> None:
        self._key = hashlib.sha256(key_material.encode("utf-8")).digest()

    def encrypt_json(self, payload: dict) -> str:
        raw = json.dumps(payload, sort_keys=True).encode("utf-8")
        cipher = bytes(byte ^ self._key[index % len(self._key)] for index, byte in enumerate(raw))
        return base64.b64encode(cipher).decode("ascii")

    def decrypt_json(self, token: str) -> dict:
        cipher = base64.b64decode(token.encode("ascii"))
        raw = bytes(byte ^ self._key[index % len(self._key)] for index, byte in enumerate(cipher))
        return json.loads(raw.decode("utf-8"))


class NoiseChannel:
    """Simulates a Noise/TLS session wrapper over peer transport."""

    def __init__(self, shared_secret: str) -> None:
        self._key = hashlib.blake2b(shared_secret.encode("utf-8"), digest_size=32).digest()

    def seal(self, payload: bytes) -> bytes:
        return bytes(byte ^ self._key[index % len(self._key)] for index, byte in enumerate(payload))

    def open(self, payload: bytes) -> bytes:
        return self.seal(payload)
