"""CLI utility for running daily custody Merkle chain-head anchor and verification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Add app to path
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session

from app.anchor import (
    build_merkle_tree,
    create_daily_anchor,
    generate_ed25519_keypair,
    get_merkle_proof,
    verify_anchor_receipt,
    verify_merkle_proof,
)
from app.db import engine


def main() -> None:
    parser = argparse.ArgumentParser(description="NarcoTrace Daily Merkle Chain-Head Anchor")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Key generation
    gen_keys = subparsers.add_parser("genkeys", help="Generate Ed25519 keypair for signing")
    gen_keys.add_argument("--out-dir", type=Path, default=Path("."), help="Directory to save keys")

    # Anchor database
    anchor_cmd = subparsers.add_parser("anchor", help="Compute daily Merkle anchor and sign receipt")
    anchor_cmd.add_argument("--key", type=Path, required=True, help="Path to Ed25519 private key PEM")
    anchor_cmd.add_argument("--key-id", default="anchor-key-1", help="Key identifier")
    anchor_cmd.add_argument("--out", type=Path, default=Path("anchor_receipt.json"), help="Output receipt path")

    # Verify receipt
    verify_cmd = subparsers.add_parser("verify", help="Verify anchor receipt signature")
    verify_cmd.add_argument("receipt", type=Path, help="Path to anchor receipt JSON")
    verify_cmd.add_argument("--public-key", type=Path, required=True, help="Path to Ed25519 public key PEM")

    args = parser.parse_args()

    if args.command == "genkeys":
        priv_pem, pub_pem = generate_ed25519_keypair()
        priv_path = args.out_dir / "anchor_ed25519.pem"
        pub_path = args.out_dir / "anchor_ed25519.pub"
        priv_path.write_bytes(priv_pem)
        pub_path.write_bytes(pub_pem)
        print(f"Generated Ed25519 private key: {priv_path}")
        print(f"Generated Ed25519 public key:  {pub_path}")

    elif args.command == "anchor":
        priv_pem = args.key.read_bytes()
        with Session(engine) as session:
            receipt = create_daily_anchor(session, args.key_id, priv_pem)
        args.out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(f"Created anchor receipt: {args.out}")
        print(f"Root: {receipt['payload']['merkle_root']}")
        print(f"Leaves anchored: {receipt['payload']['leaf_count']}")

    elif args.command == "verify":
        receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
        pub_pem = args.public_key.read_bytes()
        valid = verify_anchor_receipt(receipt, pub_pem)
        if valid:
            print("Receipt signature is VALID (Ed25519).")
            print(f"Date: {receipt['payload']['date_utc']}")
            print(f"Leaves: {receipt['payload']['leaf_count']}")
            print(f"Root: {receipt['payload']['merkle_root']}")
        else:
            print("Receipt signature is INVALID!", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
