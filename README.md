# 💸 LeakGuard — GitHub FinOps Audit

**Stop burning $500–$3,000/month on unused GitHub Copilot seats and unoptimized CI/CD runners.**

🌐 **Website:** https://strillexc.github.io/leakguard/

LeakGuard audits your GitHub account/organization and surfaces money leaks: inactive Copilot seats ($19–$39/month), macOS runners 10x, Windows 2x, missing concurrency/cache/timeout, forgotten artifacts.

## Quick start
Web: cd web; pip install -r requirements.txt; uvicorn app:app --host 0.0.0.0 --port 8000. Login mandatory GitHub OAuth/token/demo.
Android: Actions compiles APK; download LeakGuard-APK artifact or cd android; gradle assembleDebug --no-daemon.

## Pricing
Free Open-Source $0 basic audit + demo.
Pro Bundle $49 USDC one-time or $99/month companies: Web SaaS + APK + advanced rules + deployment support.
Get LeakGuard Pro: https://TU-DOMINIO-CHECKOUT.com

## Layout
docs/ landing, web/ FastAPI, android/ native app, .github/ APK CI.
Security: no tokens/keys/.env in repo; read-only audit.
