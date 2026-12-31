"""Daily off-box custody chain-head anchor with deterministic Merkle tree and Ed25519 signing."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import CustodyEvent, Evidence


@dataclass(frozen=True)
class MerkleProofStep:
    sibling: str
    is_left: bool


@dataclass(frozen=True)
class MerkleTree:
    root: str
    leaves: list[str]
    leaf_evidence_ids: list[str]
    levels: list[list[bytes]]


def compute_leaf_hash(evidence_id: str, head_hash_hex: str) -> bytes:
    """leaf = SHA256(0x00 || UTF8(evidence_id) || 0x00 || raw_32_byte_head_hash)"""
    raw_head = binascii.unhexlify(head_hash_hex)
    if len(raw_head) != 32:
        raise ValueError(f"Head hash must be 32 bytes (64 hex characters), got {len(raw_head)} bytes")
    return hashlib.sha256(
        b"\x00" + evidence_id.encode("utf-8") + b"\x00" + raw_head
    ).digest()


def build_merkle_tree(records: list[tuple[str, str]]) -> MerkleTree:
    """Build deterministic Merkle tree over leaves sorted by evidence ID.
    
    records: list of (evidence_id, head_hash_hex)
    """
    if not records:
        empty_root = hashlib.sha256(b"").hexdigest()
        return MerkleTree(root=empty_root, leaves=[], leaf_evidence_ids=[], levels=[[]])

    # Sort strictly by evidence ID
    sorted_records = sorted(records, key=lambda item: item[0])
    leaf_ids = [item[0] for item in sorted_records]
    current_level = [compute_leaf_hash(eid, h_hex) for eid, h_hex in sorted_records]
    levels: list[list[bytes]] = [current_level]

    while len(current_level) > 1:
        next_level: list[bytes] = []
        if len(current_level) % 2 != 0:
            current_level = current_level + [current_level[-1]]
        for i in range(0, len(current_level), 2):
            left = current_level[i]
            right = current_level[i + 1]
            parent = hashlib.sha256(b"\x01" + left + right).digest()
            next_level.append(parent)
        levels.append(next_level)
        current_level = next_level

    root_hex = current_level[0].hex()
    leaves_hex = [b.hex() for b in levels[0]]
    return MerkleTree(root=root_hex, leaves=leaves_hex, leaf_evidence_ids=leaf_ids, levels=levels)


def get_merkle_proof(tree: MerkleTree, evidence_id: str) -> list[dict[str, Any]]:
    """Generate Merkle audit proof for a specific evidence_id."""
    if evidence_id not in tree.leaf_evidence_ids:
        raise KeyError(f"Evidence ID {evidence_id} not in Merkle tree")

    index = tree.leaf_evidence_ids.index(evidence_id)
    proof: list[dict[str, Any]] = []

    for level in tree.levels[:-1]:
        padded_level = level + [level[-1]] if len(level) % 2 != 0 else level
        sibling_index = index ^ 1
        is_left = sibling_index < index
        proof.append({
            "sibling": padded_level[sibling_index].hex(),
            "is_left": is_left,
        })
        index //= 2

    return proof


def verify_merkle_proof(
    evidence_id: str,
    head_hash_hex: str,
    proof: list[dict[str, Any]],
    expected_root: str,
) -> bool:
    """Verify that (evidence_id, head_hash_hex) belongs to expected_root given the proof."""
    current = compute_leaf_hash(evidence_id, head_hash_hex)

    for step in proof:
        sibling = bytes.fromhex(step["sibling"])
        is_left = step["is_left"]
        if is_left:
            current = hashlib.sha256(b"\x01" + sibling + current).digest()
        else:
            current = hashlib.sha256(b"\x01" + current + sibling).digest()

    return current.hex().lower() == expected_root.lower()


def canonical_payload(date_utc: str, leaf_count: int, root: str, key_id: str) -> bytes:
    """Canonical UTF-8 JSON payload for signature."""
    payload = {
        "date_utc": date_utc,
        "key_id": key_id,
        "leaf_count": leaf_count,
        "merkle_root": root,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def generate_ed25519_keypair() -> tuple[bytes, bytes]:
    """Generate Ed25519 private and public keys in PEM format."""
    private_key = ed25519.Ed25519PrivateKey.generate()
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private_pem, public_pem


def sign_anchor_payload(
    date_utc: str,
    leaf_count: int,
    root: str,
    key_id: str,
    private_key_pem: bytes,
) -> dict[str, Any]:
    """Sign anchor payload with Ed25519 private key."""
    private_key = serialization.load_pem_private_key(private_key_pem, password=None)
    if not isinstance(private_key, ed25519.Ed25519PrivateKey):
        raise TypeError("Private key must be Ed25519")

    payload_bytes = canonical_payload(date_utc, leaf_count, root, key_id)
    signature = private_key.sign(payload_bytes)

    return {
        "payload": {
            "date_utc": date_utc,
            "key_id": key_id,
            "leaf_count": leaf_count,
            "merkle_root": root,
        },
        "signature_b64": base64.b64encode(signature).decode("ascii"),
        "algorithm": "Ed25519",
    }


def verify_anchor_receipt(receipt: dict[str, Any], public_key_pem: bytes) -> bool:
    """Verify signed anchor receipt using Ed25519 public key."""
    public_key = serialization.load_pem_public_key(public_key_pem)
    if not isinstance(public_key, ed25519.Ed25519PublicKey):
        raise TypeError("Public key must be Ed25519")

    payload_data = receipt["payload"]
    payload_bytes = canonical_payload(
        payload_data["date_utc"],
        int(payload_data["leaf_count"]),
        payload_data["merkle_root"],
        payload_data["key_id"],
    )
    signature = base64.b64decode(receipt["signature_b64"])
    try:
        public_key.verify(signature, payload_bytes)
        return True
    except Exception:
        return False


def collect_latest_chain_heads(session: Session) -> list[tuple[str, str]]:
    """Query current head hash for every evidence item in the database."""
    # Find max sequence number for each evidence_id
    subquery = (
        select(
            CustodyEvent.evidence_id,
            func.max(CustodyEvent.seq).label("max_seq"),
        )
        .group_by(CustodyEvent.evidence_id)
        .subquery()
    )

    query = select(CustodyEvent.evidence_id, CustodyEvent.hash).join(
        subquery,
        (CustodyEvent.evidence_id == subquery.c.evidence_id)
        & (CustodyEvent.seq == subquery.c.max_seq),
    )

    return session.execute(query).fetchall()


def create_daily_anchor(
    session: Session,
    key_id: str,
    private_key_pem: bytes,
    date_utc: str | None = None,
) -> dict[str, Any]:
    """Execute complete daily anchor: read DB, build Merkle tree, and sign payload."""
    if date_utc is None:
        date_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    records = collect_latest_chain_heads(session)
    tree = build_merkle_tree(records)
    receipt = sign_anchor_payload(date_utc, len(records), tree.root, key_id, private_key_pem)
    receipt["evidence_ids"] = tree.leaf_evidence_ids
    return receipt
