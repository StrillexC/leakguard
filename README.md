# 💸 LeakGuard — GitHub FinOps Audit

**Stop burning $500–$3,000/month on unused GitHub Copilot seats and unoptimized CI/CD runners.**

🌐 **Website:** https://strillexc.github.io/leakguard/  
🧪 **Free web demo:** https://strillexc.github.io/leakguard/demo.html

LeakGuard audits your GitHub account/organization and surfaces the money leaks
most teams never notice, with a concrete fix for each finding:

- **Inactive Copilot seats** ($19–$39/month each) unused for 30+ days
- **macOS runners** (10x the per-minute cost of Linux) and Windows runners (2x)
- **Missing `concurrency.cancel-in-progress`** — stale builds burning minutes
- **No dependency cache** — reinstalling packages on every push
- **No `timeout-minutes`** — a hung job can consume up to 6 hours
- **Forgotten artifacts** accumulating storage past 14 days

## Quick start (2 minutes)

### Web app (FastAPI)

```bash
cd web
pip install -r requirements.txt
GITHUB_CLIENT_ID=... GITHUB_CLIENT_SECRET=... SESSION_SECRET=... \
  uvicorn app:app --host 0.0.0.0 --port 8000
```

Or deploy the included `web/Dockerfile` on Railway/Render. Login is mandatory
before the dashboard: GitHub OAuth, personal access token, or demo mode.
Tokens are kept only in a signed HttpOnly cookie — never stored server-side.

### Android APK

Every push to `main` compiles the APK in GitHub Actions. Download the
**LeakGuard-APK** artifact (`app-debug.apk`) from the latest
[Actions run](../../actions/workflows/build-apk.yml), or build locally:

```bash
cd android
gradle assembleDebug --no-daemon
# → app/build/outputs/apk/debug/app-debug.apk
```

## Pricing

| Plan | Price | Includes |
|---|---|---|
| **Free Open-Source** | $0 | Basic audit (web + APK), top 3 findings, fixes locked + demo mode |
| **Pro Bundle** | **$49 one-time via PayPal** or **$99/month** for companies | Web + APK fully unlocked by license code + deployment support |

👉 **[Buy LeakGuard Pro with PayPal](https://TU-DOMINIO-CHECKOUT.com)** — after payment you receive a license code that unlocks Pro in the web app and the Android APK.

## Paywall (honest limits)

- **Free/demo:** top 3 findings, fixes locked, no CSV export.
- **Pro:** every finding, copy-ready fixes and export, unlocked by a signed
  license code (`LG1.…`) issued only after payment is confirmed.
- Licenses are HMAC-signed server-side with `LICENSE_SECRET` (environment
  only). The Android app verifies codes against `POST /license/verify` on the
  web server — no secret ships in the APK. An APK can always be
  reverse-engineered, so there is no unbreakable client-side DRM; real
  protection is the server-side license check.
- Issue a license after confirming PayPal payment:
  `POST /license/issue` with header `x-admin-token: $LICENSE_ADMIN_TOKEN`
  and JSON `{"email": "buyer@example.com", "days": 365}`.
- Try the free web demo now:
  https://strillexc.github.io/leakguard/demo.html — top 3 findings, fixes
  locked, no sign-up. For a real audit, deploy `web/` (Railway/Render) and
  sign in with GitHub OAuth/token.

## Repository layout

```
docs/      Commercial landing page (GitHub Pages)
web/       FastAPI app (OAuth / token / demo login → audit dashboard)
android/   Native Android app (Kotlin + WebView, GitHub Device Flow / token / demo)
.github/   CI that compiles the APK on every push to main
```

## Security

- No tokens, keys, or `.env` files in this repo — configuration is environment-only.
- The Android app only talks to `api.github.com` and `github.com/login/*`.
- Audit is read-only: LeakGuard reports fixes, it never modifies your repos.
