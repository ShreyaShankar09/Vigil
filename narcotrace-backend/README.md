# NarcoTrace backend

The root [Quick start](../README.md#quick-start) runs the app with Docker Compose. For local
development, install `requirements.txt` and run `uvicorn app.main:app --reload` from this
directory, then run `python -m app.seed --admin` to interactively create the first zonal
administrator. Development secrets are generated and saved to `.env` on first startup;
production requires `ENVIRONMENT=production`, `DATABASE_URL`, comma-separated `CORS_ORIGINS`,
a 32-character `JWT_SECRET`, and a 64-character hexadecimal `DATA_KEY_HEX`.

Access tokens expire after 15 minutes. Login also sets a rotating, eight-hour refresh cookie
(`HttpOnly`, `SameSite=Strict`). Authenticated endpoints require `Authorization: Bearer <token>`;
password changes and admin officer management are available at `/auth/change-password` and
`/admin/officers`. New officers must change their initial password before using other API routes.
Login failures are limited to five per officer ID and ten per IP in 15 minutes.

Alembic migrations run on application startup only when `ENV=dev`. In production, run
`alembic upgrade head` as a deployment step before starting the API. Run
`pytest -q --cov=app --cov-report=term-missing --cov-fail-under=85 tests` for backend tests.
The coverage configuration excludes `app/ml/`; CI also migrates against PostgreSQL 16.
See [the API reference](../docs/API.md) for authorization, evidence endpoints, and machine codes.

## Endpoints
POST /auth/login | GET /model/info | GET /kits | **POST /analyze** (multipart: `file`, `kit_id`) |
POST /sync/evidence | GET /evidence | GET /evidence/{id} | GET /evidence/{id}/image |
GET /evidence/{id}/custody | POST /evidence/{id}/custody | GET /evidence/{id}/verify |
GET /evidence/{id}/form6.pdf | POST /admin/evidence/{id}/release | GET /dashboard/summary

## Drug-specific model pipeline
The dataset is `../data/narcotrace-drug-dataset/` with fixed `train/`, `val/`, and `test/`
folders organised as `<reagent>/<class>/*.jpg`, plus `manifest.csv`, `kits.json`, and
`reference_colors.csv`/`.json`. It is SYNTHETIC training and evaluation data, not real laboratory evidence.

```powershell
cd narcotrace-backend
.\.venv\Scripts\python.exe ml\train.py --epochs 12 --seed 7
.\.venv\Scripts\python.exe ml\evaluate.py --split val
.\.venv\Scripts\python.exe ml\export.py
```

The optional `--lab-features` experiment concatenates normalized mean Lab from the prepared
sample crop with the image embedding. Keep its model and validation reports in separate
directories; select using `val` and use `test` only once for the final choice.
After selection, run `ml\evaluate.py --split test` with a new `--report-dir` once; never use
that report to tune another setup.

For the one-epoch/5%-data smoke pipeline:

```powershell
.\.venv\Scripts\python.exe ml\train.py --smoke --output-dir ..\.pipeline-smoke\models
.\.venv\Scripts\python.exe ml\evaluate.py --split val --model-dir ..\.pipeline-smoke\models --report-dir ..\.pipeline-smoke\reports
.\.venv\Scripts\python.exe ml\export.py --model-dir ..\.pipeline-smoke\models
```

Training writes `app/ml/models/narcotrace_drug_classifier.keras`, `labels.json`, and
`model_card.json`. Evaluation writes synthetic held-out metrics and confusion matrices to
`ml/reports/` by default. Export writes float16 TFLite only when its validation top-1 accuracy
drop is under 1 percentage point, otherwise falling back to uncompressed float32; dynamic-int8
is considered only when float16 meets that limit. Test data is never used for tuning.

`app/ml/classifier.py` loads only `app/ml/models/model_card.json`, `labels.json`, and the
TFLite artefact named by the card. `kits.py` loads the reagent taxonomy and reference groups
from `app/ml/kits.json` and `app/ml/reference_colors.json`. All outputs are presumptive and
must be confirmed by laboratory analysis.

## Status
Run and tested here: login, /analyze (auth, validation, calibration, verdicts), CORS preflight, policy tests.
Not yet connected to the app: /sync/evidence, custody, Form 6, dashboard (custody + AES-GCM were unit-tested earlier). Form 6 wording is a placeholder, not the official NDPS text.
Security: default JWT secret and all-zero AES key are for local dev only.

### Pillow advisory exception
CI temporarily ignores only `CVE-2026-137940`: no fixed Pillow release is available. The
application accepts JPEG, PNG, and WebP uploads (not TIFF), does not call Pillow's vulnerable
`ImageMath` operations, and does not pass uploaded images to PDF generation. This is a scoped
scanner exception, not a claim that Pillow is patched. Reassess the exception when Pillow
publishes a fix, then remove the `pip-audit` and Trivy ignores.
