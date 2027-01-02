# VIGIL demo deployment

This deploys the `demo-final` branch with the colour-only synthetic model. It is
a presumptive demonstration only: use synthetic sample images and no real case,
personal, or evidence data.

## Render backend

1. In Render, create a Blueprint from `ShreyaShankar09/Vigil` and select branch
   `demo-final`. Confirm the root `render.yaml` and the `narcotrace-backend`
   service are selected.
2. At the repository root in PowerShell, run `.\scripts\gen-secrets.ps1`.
   It creates the ignored `.env.render.local` file and prints only `written`.
   Enter those values privately in Render for `JWT_SECRET`, `DATA_KEY_HEX`,
   `BOOTSTRAP_OFFICER_*`, and `BOOTSTRAP_ADMIN_*`; do not commit or share the file.
   Set `WEBAUTHN_RP_ID` to the frontend hostname (no scheme or port) and
   `WEBAUTHN_ORIGINS` to its exact HTTPS origin (scheme and hostname, no path).
3. Set `CORS_ORIGINS` temporarily to a safe placeholder such as
   `https://example.invalid`, then apply the Blueprint. It provisions Postgres.
   The backend normalizes Render's `postgres://` URL, runs Alembic migrations,
   bootstraps only missing accounts, and starts the API with `ENV=prod`.
4. Wait for `https://<backend-host>/health` to return `{"status":"ok"}`.

## Vercel frontend

1. Import the same repository and select `demo-final`.
2. Set the project root directory to `narcotrace-frontend`.
3. Set the build-time variable `VITE_API_URL` to the backend origin without a
   trailing slash, then deploy. Keep the existing `vercel.json` SPA rewrite.
4. Verify the sign-in page loads and copy its exact origin.

## Connect and smoke-test

1. In Render, set `CORS_ORIGINS` to the Vercel origin (scheme and hostname only)
   and confirm `WEBAUTHN_ORIGINS` matches that same origin and
   `WEBAUTHN_RP_ID` is its hostname; then redeploy the backend.
2. After the first successful bootstrap, remove every `BOOTSTRAP_*` variable
   from Render. Account records remain; bootstrap does not overwrite existing
   accounts.
3. In PowerShell, load the private bootstrap officer credentials without
   printing them, set the two URLs, and run the live smoke test:

   ```powershell
   $secrets = ConvertFrom-StringData (Get-Content .env.render.local -Raw)
   $env:BACKEND_URL = 'https://<backend-host>'
   $env:FRONTEND_URL = 'https://<project>.vercel.app'
   $env:OFFICER_ID = $secrets.BOOTSTRAP_OFFICER_ID
   $env:OFFICER_PASSWORD = $secrets.BOOTSTRAP_OFFICER_PASSWORD
   .\scripts\smoke-live.ps1
   Remove-Variable secrets
   ```

The smoke test checks health, CORS, login, `/me`, and the frontend routes. It
does not print credentials or tokens. Change the bootstrap password at first
sign-in if prompted. Preserve `DATA_KEY_HEX`: changing it makes existing
encrypted evidence images unreadable.

## Operational limits

- The model and sample images are synthetic and not validated for field use.
- Keep the model-status and presumptive-result notices visible.
- Passkey setup requires a secure browser origin (HTTPS, or localhost) and a
  platform authenticator. Depending on the device, verification may use a
  biometric, device PIN, or another OS-approved method.
- Free Render web services sleep while idle; free Postgres has limited retention.
- Do not use this deployment to store real evidence or production records.
