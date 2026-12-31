from datetime import datetime, timezone
import hashlib

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.anchor import (
    build_merkle_tree,
    compute_leaf_hash,
    create_daily_anchor,
    generate_ed25519_keypair,
    get_merkle_proof,
    sign_anchor_payload,
    verify_anchor_receipt,
    verify_merkle_proof,
)
from app.models import Base, CustodyEvent, Evidence


def test_leaf_hash_computation():
    eid = "NT-TEST-001"
    head_hash = "a" * 64
    leaf = compute_leaf_hash(eid, head_hash)
    assert len(leaf) == 32
    # Check deterministic format: SHA256(0x00 || UTF8(evidence_id) || 0x00 || raw_32_byte_head_hash)
    expected = hashlib.sha256(
        b"\x00" + eid.encode("utf-8") + b"\x00" + bytes.fromhex(head_hash)
    ).digest()
    assert leaf == expected


def test_merkle_tree_construction_and_proof():
    records = [
        ("NT-003", "3" * 64),
        ("NT-001", "1" * 64),
        ("NT-002", "2" * 64),
    ]

    # Determinism: different input order gives identical tree
    tree1 = build_merkle_tree(records)
    tree2 = build_merkle_tree(list(reversed(records)))
    assert tree1.root == tree2.root
    assert tree1.leaf_evidence_ids == ["NT-001", "NT-002", "NT-003"]

    # Verify proofs for each leaf
    for eid, head in records:
        proof = get_merkle_proof(tree1, eid)
        assert verify_merkle_proof(eid, head, proof, tree1.root) is True

    # Tampered leaf or hash must fail verification
    proof = get_merkle_proof(tree1, "NT-001")
    assert verify_merkle_proof("NT-001", "f" * 64, proof, tree1.root) is False
    assert verify_merkle_proof("NT-TAMPER", "1" * 64, proof, tree1.root) is False


def test_ed25519_signing_and_verification():
    priv_pem, pub_pem = generate_ed25519_keypair()
    date_utc = "2026-11-25"
    root = "e" * 64
    key_id = "test-key-2026"

    receipt = sign_anchor_payload(date_utc, 42, root, key_id, priv_pem)
    assert receipt["algorithm"] == "Ed25519"
    assert verify_anchor_receipt(receipt, pub_pem) is True

    # Tampered receipt must fail
    tampered = dict(receipt)
    tampered["payload"] = dict(receipt["payload"])
    tampered["payload"]["leaf_count"] = 43
    assert verify_anchor_receipt(tampered, pub_pem) is False

    # Different key must fail
    _, other_pub = generate_ed25519_keypair()
    assert verify_anchor_receipt(receipt, other_pub) is False


def test_database_daily_anchor():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        # Seed test evidence
        eid = "NT-ANCHOR-01"
        session.add(
            Evidence(
                id=eid,
                case_id="CASE-01",
                officer_id="ANCHOR01",
                zone="North",
                test_kit_id="KIT-COC-04",
                sample_type="powder",
                verdict="positive",
                substance="Cocaine",
                confidence=95.0,
                reaction_color="blue",
                model_version="test",
                captured_at=datetime.now(timezone.utc),
                device_id="dev-1",
                image_sha256="0" * 64,
                image_enc=b"enc",
            )
        )
        session.flush()
        # Add two custody events
        session.add(
            CustodyEvent(
                evidence_id=eid,
                seq=0,
                payload={"label": "Sealed"},
                prev_hash="0" * 64,
                hash="1" * 64,
            )
        )
        session.add(
            CustodyEvent(
                evidence_id=eid,
                seq=1,
                payload={"label": "Laboratory Received"},
                prev_hash="1" * 64,
                hash="2" * 64,
            )
        )
        session.commit()

        priv_pem, pub_pem = generate_ed25519_keypair()
        receipt = create_daily_anchor(session, "key-test", priv_pem)

        assert receipt["payload"]["leaf_count"] >= 1
        assert eid in receipt["evidence_ids"]
        assert verify_anchor_receipt(receipt, pub_pem) is True
