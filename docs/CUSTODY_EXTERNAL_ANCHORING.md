# External custody-chain anchoring proposal

This is a design proposal only; no external anchoring is implemented.

At a regular interval and on finalization, publish the 64-character custody
chain head plus the evidence ID, UTC timestamp, and hash algorithm identifier
to a trusted external log. The external log should append-only (for example,
RFC 3161 timestamping or a transparency-log-style service), return a signed
receipt, and preserve the signed receipt with the evidence export.

No photo bytes or custody payload data need to leave the system. Consumers
must verify the local chain, then verify the receipt against the external
service's public key or certificate chain. A new external anchor must never
replace local verification and must not change the existing genesis or
canonical-JSON custody hash contract.

Operational requirements:
- retries and idempotency by evidence ID plus chain head;
- monitoring for anchor lag and conflicting heads;
- independent key rotation and certificate expiry handling;
- no claim that anchoring proves image authenticity or legal admissibility.
