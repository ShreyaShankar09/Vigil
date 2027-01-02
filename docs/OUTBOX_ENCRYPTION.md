# IndexedDB outbox image encryption

The browser creates one origin-scoped AES-256-GCM key marked non-extractable
and stores it in the `vigil-evidence` IndexedDB database. Each image uses a
new random 96-bit IV. The encrypted record stores the IV, ciphertext, media
type, and format version; the plaintext `Blob` is not stored for newly written
records.

Existing version-1 outbox records contain a plaintext `Blob`. On read, the app
decrypts legacy records if encrypted data exists or loads the existing Blob,
then rewrites that record through the encrypted write path. This migration
does not delete or discard queued records.

Limitation: IndexedDB and Web Crypto reduce casual inspection and data
exposure but do not protect against an attacker that already controls the
same-origin application, scripts, or browser profile. A future device-account
passphrase or hardware-backed key can wrap this key, but it is not added here
because it could make existing offline records unavailable when credentials
are lost.
