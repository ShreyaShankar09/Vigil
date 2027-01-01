# Vigil demo deployment runbook (60 minutes)

This deploys a **demo using synthetic/fake data only**. Do not enter real case,
personal, or evidence data. The analysis is presumptive, not a laboratory result.

## Before starting

- Use the `model-v2-drug-specific` branch in `ShreyaShankar09/Vigil`.
- Have Render and Vercel accounts, and access to this repository.
- Keep `.env.render.local` private. Never commit it, paste its contents into
  chat, or put secret values in screenshots or logs.
- Evidence photos are encrypted and stored in the database, not on the web
  service's local disk. The free Postgres database expires after 30 days, so
  this is not durable evidence storage. Export or discard demo data before then.

## Timed deployment

### 0–5 minutes: confirm the source

Confirm the intended branch is selected and that `render.yaml` is at the
repository root. Do not deploy `main`.

### 5–10 minutes: generate deployment credentials

In PowerShell at the repository root, run:

```powershell
.\scripts\gen-secrets.ps1
```

It creates `.env.render.local` with a JWT secret, a 32-byte data-encryption key,
and strong demo officer/admin credentials. It prints only `written`. The file is
git-ignored. Keep it local and use its values privately in the Render dashboard.
The generated officer ID satisfies the application's eight-character
letter/digit rule.

### 10–25 minutes: create the Render Blueprint (backend first)

1. In Render, choose **New + → Blueprint** (or **Blueprints → New Blueprint
   Instance**) and connect `ShreyaShankar09/Vigil`.
2. Select `model-v2-drug-specific`, review the root `render.yaml`, and apply the
   Blueprint.
3. For the prompted `sync: false` values, enter `JWT_SECRET`, `DATA_KEY_HEX`,
   and the bootstrap officer/admin values from `.env.render.local`. For initial
   `CORS_ORIGINS`, use `https://example.invalid`; replace it with the actual
   Vercel origin later. Never generate `DATA_KEY_HEX` through Render because it
   must be exactly 64 hexadecimal characters.
4. `DATABASE_URL` is connected to the Blueprint's free Postgres database.
   Render supplies `PORT`. The container migrates the database, creates tables,
   bootstraps only missing accounts, then starts the API.
5. Wait for the web service deploy to finish and confirm
   `https://<backend-hostname>/health` returns HTTP 200.

The Blueprint places the free web service and free database in the same
Singapore region. The free web service sleeps after about 15 minutes idle and
may take about one minute to cold-start.

### 25–40 minutes: deploy the frontend to Vercel

1. In Vercel, import `ShreyaShankar09/Vigil` and select
   `model-v2-drug-specific`.
2. Set the project Root Directory to `narcotrace-frontend`.
3. Set the build-time environment variable `VITE_API_URL` to the backend URL,
   with no trailing slash (for example, `https://<backend hostname>`).
4. Deploy and confirm the Vercel deployment serves the sign-in page.

Vercel uses `vercel.json` for the single-page-app route rewrite. Changes to
`VITE_API_URL` require a new frontend build/deployment.

### 40–50 minutes: configure CORS and redeploy the backend

1. Copy the exact Vercel origin (scheme and hostname only; no path or trailing
   slash), for example `https://<project>.vercel.app`.
2. The initial backend boot has now completed. Remove all `BOOTSTRAP_*`
   variables from the Render service's Environment settings; the officer/admin
   records remain, and bootstrap never overwrites existing accounts.
3. Set `CORS_ORIGINS` to the exact Vercel origin, save, and redeploy the
   backend once. Do not include the API URL; this must be the browser-visible
   frontend origin.
4. Wait for `/health` to return HTTP 200 again.

### 50–60 minutes: smoke-test and secure the demo

In a PowerShell window at the repository root, set the deployment URLs and load
the officer credentials without printing them:

```powershell
$secrets = ConvertFrom-StringData (Get-Content .env.render.local -Raw)
$env:BACKEND_URL = 'https://<backend hostname>'
$env:FRONTEND_URL = 'https://<project>.vercel.app'
$env:OFFICER_ID = $secrets.BOOTSTRAP_OFFICER_ID
$env:OFFICER_PASSWORD = $secrets.BOOTSTRAP_OFFICER_PASSWORD
.\scripts\smoke-live.ps1
Remove-Variable secrets
```

The script checks health, CORS preflight, officer login, an authenticated
`/me` read, and frontend `/` and `/login`. It prints PASS/FAIL per check and
does not print credentials or tokens. Resolve any FAIL before sharing the demo.
Change the demo officer/admin passwords on first sign-in if prompted. Keep the
JWT and data-encryption keys private and stable; changing the data key makes
existing encrypted photos unreadable.

## Rollback

1. In Render, open the web service's **Events** and redeploy the last known-good
   deployment. Do not switch to `main`.
2. In Vercel, open **Deployments** and promote the last known-good deployment.
3. If a database migration or encryption-key change is involved, stop and
   preserve the database before attempting recovery. Do not manually downgrade
   the schema or replace the data key. The free database is not a backup and
   expires after 30 days.

## Troubleshooting

| Symptom | Check and recovery |
| --- | --- |
| Render build fails | Confirm the selected branch and backend root directory (`narcotrace-backend`). Read the deploy build log for the first error and verify the production requirements file is present. |
| `/health` returns 502 | Check Render deploy/runtime logs for startup or migration errors; confirm the Blueprint database is available and `DATABASE_URL` is connected. Wait for the free service to finish starting. Do not print secrets while diagnosing. |
| Browser reports CORS | Set `CORS_ORIGINS` to the exact Vercel origin, without a path or trailing slash, then save and redeploy the backend. |
| Login returns 401 | Use the generated officer ID/password from the local ignored file. IDs must be exactly eight ASCII letters/digits. Bootstrap does not reset an account that already exists; change/reset that account through the app's supported account flow. |
| Frontend is blank | Check the Vercel build log and browser console; verify the project root is `narcotrace-frontend`, `VITE_API_URL` is the correct backend URL, and redeploy after changing build-time variables. |

## Free-tier limitations

- Render's free web service sleeps after roughly 15 minutes without traffic; a
  cold start can take roughly one minute.
- Render's free Postgres expires after 30 days. Back up/export anything needed
  before expiration; do not use this demo for real evidence or production
  retention.
- Photos are encrypted in the database. They are not persisted on the web
  service's local filesystem, but are subject to the database's free-tier
  expiration.
