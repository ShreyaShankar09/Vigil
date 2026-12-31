# Deployment guide

VIGIL is a demo application using **fake/synthetic data only**. It is not approved for real
casework or real evidence. Never upload actual case records, personal information, or real
investigation photos to this demo.

## 1. Prepare production values

Generate two different 32-byte values, once for `JWT_SECRET` and once for `DATA_KEY_HEX`.
In PowerShell, run this block twice and copy each output directly into the hosting dashboard:

```powershell
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
[BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
$rng.Dispose()
```

Each output is 64 hexadecimal characters. Keep both private, do not reuse either value from
development, and do not put them in source control. `JWT_SECRET` must be at least 32
characters; `DATA_KEY_HEX` must be exactly 64 hex characters.

## 2. Deploy the backend and managed PostgreSQL on Render

1. Sign in to the Render dashboard and select **New + > PostgreSQL**.
2. Choose a database name and region. Keep the database and web service in the same region,
   create the database, then open its **Info** page.
3. Copy the **Internal Database URL** for use as a secret in the web service settings. Use
   the URL with SQLAlchemy's psycopg driver scheme:
   `postgresql+psycopg://<user>:<password>@<host>:<port>/<database>`. Preserve the credentials
   from Render; only change a leading `postgres://` or `postgresql://` to
   `postgresql+psycopg://` if required.
4. Select **New + > Web Service**, connect the `ShreyaShankar09/Vigil` repository, and choose
   the `model-v2-drug-specific` branch.
5. Set **Root Directory** to `narcotrace-backend`, choose **Docker** as the runtime, and leave
   the Dockerfile path as `Dockerfile`. The Dockerfile installs `requirements-prod.txt` and
   starts Uvicorn on Render's injected `$PORT`.
6. Set the health check path to `/health`.
7. Add these web-service environment variables under **Environment**:

   | Name | Value |
   | --- | --- |
   | `ENVIRONMENT` | `production` |
   | `DATABASE_URL` | The managed database URL in `postgresql+psycopg://` form |
   | `JWT_SECRET` | First independently generated 64-character value |
   | `DATA_KEY_HEX` | Second independently generated 64-character value |
   | `CORS_ORIGINS` | Comma-separated exact browser origins; add the Vercel URL after step 3 |
   | `STRIP_EXIF_GPS` | `false`, unless GPS EXIF removal is specifically required |
   | `PORT` | Supplied by Render; do not set a fixed value |

   Do not add these values to GitHub, a Dockerfile, or a committed `.env` file.
8. Before using the API, apply the database migrations with `alembic upgrade head` from the
   service working directory. If the service plan exposes a pre-deploy command, set that
   command there; otherwise run it once from the Render service shell before creating users.
   The production app intentionally does not run migrations automatically at startup.
9. Deploy the service. Copy its public URL, for example
   `https://<service-name>.onrender.com`, and confirm
   `https://<service-name>.onrender.com/health` returns `{"status":"ok"}`.

### Bootstrap an administrator and demo officer

1. From the Render service shell, run `python -m app.seed --admin` once. Enter the initial
   zonal administrator ID, name, zone, and a unique password when prompted. The ID must be
   exactly 8 ASCII letters and digits (no spaces or punctuation), matching the sign-in and
   account-management rules. This command refuses to create another initial administrator
   if one already exists.
2. Open the deployed VIGIL frontend and sign in as that administrator.
3. Open **Officers** (`/admin/officers`) and create a `field_officer` demo account with a
   unique ID of exactly 8 ASCII letters and digits and a temporary password of at least 10
   characters. Give those credentials only to the demo operator and change the password on
   first sign-in.
4. Do not use the checked-in E2E test accounts in a public deployment.

## 3. Deploy the frontend on Vercel

1. In Vercel, select **Add New > Project**, import `ShreyaShankar09/Vigil`, and choose the
   `model-v2-drug-specific` branch.
2. Set **Root Directory** to `narcotrace-frontend` and confirm the framework preset is
   **Vite**. Use `npm run build` as the build command and `dist` as the output directory.
3. Add the frontend environment variable:

   | Name | Value |
   | --- | --- |
   | `VITE_API_URL` | The Render backend origin, such as `https://<service-name>.onrender.com`, with no trailing slash |

   No backend secret belongs in Vercel. `.env.example` contains only the local development
   API URL.
4. Deploy the project and copy its production URL, such as
   `https://<project-name>.vercel.app`.
5. Return to Render > backend service > **Environment**. Set `CORS_ORIGINS` to the exact
   Vercel origin (for example, `https://<project-name>.vercel.app`; add additional trusted
   origins as comma-separated values only if needed), save, and redeploy the backend.

The frontend's `vercel.json` rewrites client-side routes to `/index.html`; the frontend API
client reads `VITE_API_URL` and falls back to `http://localhost:8000` for local development.

## 4. Post-deployment checklist

- [ ] `GET /health` returns HTTP 200 and `{"status":"ok"}`.
- [ ] The frontend opens at the Vercel URL and browser requests to the Render API pass CORS.
- [ ] The demo field officer can sign in, change the temporary password, and sign out.
- [ ] An administrator can list and manage officers; access is denied to other roles.
- [ ] Use only a generated synthetic fixture to exercise capture/analysis and confirm results
      remain marked presumptive and synthetic.
- [ ] Verify a demo evidence record and its custody chain; download a demo Form 6 PDF.
- [ ] Restart the backend and verify PostgreSQL-backed demo records remain available.
- [ ] Confirm no secrets or real personal/case data were added to logs, artifacts, or source
      control.
