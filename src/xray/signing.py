"""Detached snapshot/evidence signatures.

Keys live in a local keyfile, never in the snapshot. HMAC-SHA256 is the
operator-managed mode; Ed25519 is the asymmetric mode a buyer can verify with a
public key only. Signatures cover the exact bytes of the file, so pretty
printing or a field reorder invalidates them.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from xray.paths import write_text_within

ALGORITHMS = {"hmac-sha256", "ed25519"}


class SignatureError(ValueError):
    """A signature is missing, malformed, or does not match the file."""


def _material(value: str, *, label: str) -> bytes:
    if not isinstance(value, str) or not value:
        raise SignatureError(f"{label} is empty")
    text = value.strip()
    try:
        if text.lower().startswith("base64:"):
            return base64.b64decode(text.split(":", 1)[1], validate=True)
        if text.lower().startswith("hex:"):
            return bytes.fromhex(text.split(":", 1)[1])
        if text.startswith("-----BEGIN"):
            return text.encode("utf-8")
        # A plain JSON string is treated as UTF-8 key material. This is
        # convenient for a local operator key but still length-checked below.
        return text.encode("utf-8")
    except (binascii.Error, ValueError) as exc:
        raise SignatureError(f"{label} is not valid base64/hex/PEM") from exc


def _key_id(algorithm: str, public_material: bytes) -> str:
    return hashlib.sha256(algorithm.encode("ascii") + b":" + public_material).hexdigest()[:16]


@dataclass(frozen=True)
class SigningKey:
    """A keyfile-backed signer/verifier. Key material is never serialised."""

    algorithm: str
    key_id: str
    _secret: bytes | None = field(default=None, repr=False)
    _private: Ed25519PrivateKey | None = field(default=None, repr=False)
    _public: Ed25519PublicKey | None = field(default=None, repr=False)
    public_key: str | None = None

    @classmethod
    def from_file(cls, path: str | Path) -> "SigningKey":
        key_path = Path(path).expanduser()
        try:
            data = json.loads(key_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SignatureError(f"cannot read signing keyfile {key_path.name}: {exc}") from exc
        if not isinstance(data, dict):
            raise SignatureError("signing keyfile must contain a JSON object")
        algorithm = str(data.get("algorithm", "")).lower()
        if algorithm not in ALGORITHMS:
            raise SignatureError(
                f"unsupported signing algorithm {algorithm!r}; use hmac-sha256 or ed25519"
            )

        if algorithm == "hmac-sha256":
            secret = _material(str(data.get("key", "")), label="HMAC key")
            if len(secret) < 32:
                raise SignatureError("HMAC key must be at least 32 bytes")
            key_id = str(data.get("key_id") or _key_id(algorithm, secret))
            return cls(algorithm=algorithm, key_id=key_id, _secret=secret)

        private_value = data.get("private_key")
        public_value = data.get("public_key")
        if private_value:
            material = _material(str(private_value), label="Ed25519 private key")
            try:
                if material.startswith(b"-----BEGIN"):
                    private = serialization.load_pem_private_key(material, password=None)
                    if not isinstance(private, Ed25519PrivateKey):
                        raise SignatureError("PEM key is not Ed25519")
                else:
                    private = Ed25519PrivateKey.from_private_bytes(material)
            except (ValueError, TypeError) as exc:
                raise SignatureError(f"invalid Ed25519 private key: {exc}") from exc
            public = private.public_key()
            raw_public = public.public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            key_id = str(data.get("key_id") or _key_id(algorithm, raw_public))
            return cls(
                algorithm=algorithm,
                key_id=key_id,
                _private=private,
                _public=public,
                public_key=base64.b64encode(raw_public).decode("ascii"),
            )
        if public_value:
            material = _material(str(public_value), label="Ed25519 public key")
            try:
                if material.startswith(b"-----BEGIN"):
                    public = serialization.load_pem_public_key(material)
                    if not isinstance(public, Ed25519PublicKey):
                        raise SignatureError("PEM key is not Ed25519")
                else:
                    public = Ed25519PublicKey.from_public_bytes(material)
            except (ValueError, TypeError) as exc:
                raise SignatureError(f"invalid Ed25519 public key: {exc}") from exc
            raw_public = public.public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            key_id = str(data.get("key_id") or _key_id(algorithm, raw_public))
            return cls(
                algorithm=algorithm,
                key_id=key_id,
                _public=public,
                public_key=base64.b64encode(raw_public).decode("ascii"),
            )
        raise SignatureError("Ed25519 keyfile needs private_key or public_key")

    @property
    def can_sign(self) -> bool:
        return self._secret is not None or self._private is not None

    def sign(self, payload: bytes) -> bytes:
        if self.algorithm == "hmac-sha256":
            if self._secret is None:
                raise SignatureError("this keyfile cannot sign HMAC payloads")
            return hmac.new(self._secret, payload, hashlib.sha256).digest()
        if self._private is None:
            raise SignatureError("this keyfile has no Ed25519 private key")
        return self._private.sign(payload)

    def verify(self, payload: bytes, signature: bytes) -> bool:
        if self.algorithm == "hmac-sha256":
            if self._secret is None:
                return False
            expected = hmac.new(self._secret, payload, hashlib.sha256).digest()
            return hmac.compare_digest(expected, signature)
        if self._public is None:
            return False
        try:
            self._public.verify(signature, payload)
        except InvalidSignature:
            return False
        return True


def load_signing_key(value: str | Path | SigningKey | None) -> SigningKey | None:
    if value is None:
        return None
    if isinstance(value, SigningKey):
        return value
    path = Path(value).expanduser()
    if not path.is_file():
        raise SignatureError(f"signing keyfile does not exist: {path}")
    return SigningKey.from_file(path)


def load_signing_key_from_env() -> SigningKey | None:
    value = os.environ.get("XRAY_SIGNING_KEY")
    return load_signing_key(value) if value else None


def signature_path(path: str | Path) -> Path:
    return Path(str(path) + ".sig")


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def sign_bytes(payload: bytes, key: SigningKey) -> dict:
    return {
        "algorithm": key.algorithm,
        "key_id": key.key_id,
        "signature": _b64(key.sign(payload)),
    }


def sign_file(path: str | Path, key: SigningKey, *, target: str | Path | None = None) -> Path:
    path = Path(path)
    signature_file = Path(target) if target is not None else signature_path(path)
    _signature_must_stay_beside(path, signature_file)
    payload = path.read_bytes()
    document = sign_bytes(payload, key)
    if signature_file.is_symlink():
        raise SignatureError(f"signature for {path.name} is a symlink")
    write_text_within(
        signature_file.parent,
        signature_file.name,
        json.dumps(document, indent=2, sort_keys=True) + "\n",
        label="signature",
    )
    return signature_file


def verify_bytes(payload: bytes, document: dict, key: SigningKey) -> None:
    if not isinstance(document, dict):
        raise SignatureError("signature document must be a JSON object")
    if document.get("algorithm") != key.algorithm:
        raise SignatureError("signature algorithm does not match the configured key")
    if document.get("key_id") != key.key_id:
        raise SignatureError("signature key id does not match the configured key")
    encoded = document.get("signature")
    if not isinstance(encoded, str):
        raise SignatureError("signature document has no signature")
    try:
        supplied = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SignatureError("signature is not valid base64") from exc
    if not key.verify(payload, supplied):
        raise SignatureError("signature does not match the file contents")


def verify_file(path: str | Path, key: SigningKey, *, signature: str | Path | None = None,
                require: bool = True) -> bool:
    path = Path(path)
    signature_file = Path(signature) if signature is not None else signature_path(path)
    _signature_must_stay_beside(path, signature_file)
    if not signature_file.exists():
        if require:
            raise SignatureError(f"missing signature for {path.name}")
        return False
    try:
        document = json.loads(signature_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SignatureError(f"cannot read signature for {path.name}") from exc
    verify_bytes(path.read_bytes(), document, key)
    return True


def verify_if_present(path: str | Path, key: SigningKey | None) -> bool:
    """Verify a sidecar if present; require it whenever a key is configured."""

    signature_file = signature_path(path)
    if key is None:
        if signature_file.exists():
            raise SignatureError(
                f"{Path(path).name} is signed; configure XRAY_SIGNING_KEY to verify it"
            )
        return False
    return verify_file(path, key, require=True)


def _signature_must_stay_beside(path: Path, signature_file: Path) -> None:
    """A sidecar symlink must not turn verification into an outside read."""

    parent = path.resolve().parent
    try:
        resolved = signature_file.resolve()
    except OSError as exc:  # pragma: no cover - platform dependent
        raise SignatureError(f"cannot resolve signature path for {path.name}") from exc
    if not resolved.is_relative_to(parent):
        raise SignatureError(f"signature for {path.name} escapes its directory")
