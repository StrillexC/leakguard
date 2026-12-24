"""LeakGuard web: GitHub FinOps audit with an honest paywall.

Free/demo is limited (top findings only, fixes locked). Pro unlocks after a
valid license code, issued only after payment (e.g. PayPal) is confirmed.
License codes are HMAC-signed with LICENSE_SECRET (environment only, never
hardcoded): LG1.<base64url payload>.<hex signature>. The Android app verifies
codes against POST /license/verify on this server, because an APK can always
be reverse-engineered -- real protection is server-side license checks, not
client-side DRM. Configure via environment: GITHUB_CLIENT_ID,
GITHUB_CLIENT_SECRET, SESSION_SECRET, LICENSE_SECRET, LICENSE_ADMIN_TOKEN,
PAYPAL_CHECKOUT_URL.
"""
import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

app = FastAPI(title="LeakGuard")
CLIENT_ID = os.environ.get("GITHUB_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("GITHUB_CLIENT_SECRET", "")
SECRET = os.environ.get("SESSION_SECRET", "dev-only-change-me").encode()
LICENSE_SECRET = os.environ.get("LICENSE_SECRET", "").encode()
LICENSE_ADMIN_TOKEN = os.environ.get("LICENSE_ADMIN_TOKEN", "")
PAYPAL_CHECKOUT_URL = os.environ.get("PAYPAL_CHECKOUT_URL", "https://TU-DOMINIO-CHECKOUT.com")
FREE_FINDING_LIMIT = 3
COOKIE = "leakguard_session"


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue_license(email: str, days: int = 365) -> str:
    """Mint a Pro license. Call only after payment is confirmed."""
    if not LICENSE_SECRET:
        raise RuntimeError("LICENSE_SECRET not configured")
    payload = {"plan": "pro", "email": email, "exp": int(time.time()) + days * 86400}
    body = _b64e(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(LICENSE_SECRET, body.encode(), hashlib.sha256).hexdigest()
    return f"LG1.{body}.{sig}"


def verify_license(code: str):
    """Return payload dict for a valid, unexpired Pro license, else None."""
    if not LICENSE_SECRET or not code:
        return None
    try:
        prefix, body, sig = code.strip().split(".")
        if prefix != "LG1":
            return None
        expected = hmac.new(LICENSE_SECRET, body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(_b64d(body))
        if payload.get("plan") != "pro" or payload.get("exp", 0) <= time.time():
            return None
        return payload
    except Exception:
        return None


def is_pro(sess) -> bool:
    return bool(sess) and sess.get("plan") == "pro" and sess.get("license_exp", 0) > time.time()


def sign(payload: dict) -> str:
    raw = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    sig = hmac.new(SECRET, raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def unsign(value: str):
    try:
        raw, sig = value.rsplit(".", 1)
        if not hmac.compare_digest(sig, hmac.new(SECRET, raw.encode(), hashlib.sha256).hexdigest()):
            return None
        data = json.loads(base64.urlsafe_b64decode(raw))
        return data if data.get("exp", 0) > time.time() else None
    except Exception:
        return None


def session(request: Request):
    return unsign(request.cookies.get(COOKIE, ""))


def http_json(method, url, token=None, body=None, form=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "LeakGuard-Web/1.0"}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        headers["Accept"] = "application/json"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except Exception:
            return exc.code, {}
    except Exception:
        return 0, {}


def gh(path, token):
    return http_json("GET", "https://api.github.com" + path, token=token)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>LeakGuard</title>
<style>body{font-family:system-ui;background:#070b14;color:#f1f5f9;margin:0;padding:24px}
.card{max-width:760px;margin:24px auto;background:#0f1624;border:1px solid #1e293b;border-radius:16px;padding:24px}
input,button{width:100%;padding:12px;margin-top:10px;border-radius:10px;border:1px solid #1e293b;background:#151f32;color:#f1f5f9;box-sizing:border-box}
button{font-weight:700;cursor:pointer}.primary{background:#2563eb}.muted{color:#94a3b8}.green{color:#10b981}
table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #1e293b;text-align:left}</style></head>
<body><div class="card">__BODY__</div></body></html>"""


def page(body):
    return HTMLResponse(PAGE.replace("__BODY__", body))


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if session(request):
        return RedirectResponse("/dashboard", status_code=303)
    oauth = ('<a href="/auth/github"><button class="primary">Sign in with GitHub (OAuth)</button></a>'
             if CLIENT_ID else '<p class="muted">OAuth not configured: set GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET.</p>')
    return page(f"""<h1>💸 LeakGuard</h1>
<p>Stop burning $500–$3,000/month on unused GitHub Copilot seats and unoptimized CI/CD runners.</p>
{oauth}
<form method="post" action="/auth/token"><input name="token" type="password" placeholder="ghp_… or github_pat_…" required>
<button>Sign in with token</button></form>
<form method="post" action="/auth/demo"><button>🧪 Demo mode (free, limited)</button></form>
<p class="muted">Free/demo shows the top {FREE_FINDING_LIMIT} findings with fixes locked.
<strong>LeakGuard Pro — $49 one-time</strong> unlocks every finding, copy-ready fixes and export.</p>
<a href="{html.escape(PAYPAL_CHECKOUT_URL)}"><button class="primary">Buy Pro with PayPal</button></a>
<p class="muted">After payment you receive a license code; activate it on the dashboard.</p>""")


@app.get("/auth/github")
def auth_github(request: Request):
    if not CLIENT_ID:
        return RedirectResponse("/", status_code=303)
    state = secrets.token_urlsafe(24)
    redirect_uri = str(request.base_url).rstrip("/") + "/auth/callback"
    url = "https://github.com/login/oauth/authorize?" + urllib.parse.urlencode({
        "client_id": CLIENT_ID, "redirect_uri": redirect_uri,
        "scope": "read:user read:org repo", "state": state})
    resp = RedirectResponse(url, status_code=303)
    resp.set_cookie("leakguard_state", state, httponly=True, samesite="lax", max_age=600)
    return resp


@app.get("/auth/callback")
def auth_callback(request: Request, code: str = "", state: str = ""):
    if not code or not state or state != request.cookies.get("leakguard_state"):
        return RedirectResponse("/", status_code=303)
    status, data = http_json("POST", "https://github.com/login/oauth/access_token", form={
        "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, "code": code})
    token = data.get("access_token", "")
    if status != 200 or not token:
        return RedirectResponse("/", status_code=303)
    return _login({"mode": "live", "token": token})


@app.post("/auth/token")
def auth_token(token: str = Form(...)):
    status, user = gh("/user", token.strip())
    if status != 200 or not user.get("login"):
        return page('<h1>Invalid token</h1><p><a href="/">Back</a></p>')
    return _login({"mode": "live", "token": token.strip()})


@app.post("/auth/demo")
def auth_demo():
    return _login({"mode": "demo", "token": ""})


def _login(data):
    data["exp"] = time.time() + 7 * 86400
    resp = RedirectResponse("/dashboard", status_code=303)
    resp.set_cookie(COOKIE, sign(data), httponly=True, samesite="lax", max_age=7 * 86400)
    return resp


@app.post("/license/verify")
async def license_verify(request: Request):
    """Used by the Android app: server-side check, no secret in the APK."""
    try:
        code = (await request.json()).get("license", "")
    except Exception:
        code = ""
    payload = verify_license(code)
    resp = JSONResponse({"valid": bool(payload),
                         "plan": payload.get("plan") if payload else "free",
                         "exp": payload.get("exp", 0) if payload else 0})
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp


@app.post("/license/issue")
async def license_issue(request: Request):
    """Admin only: mint a license after PayPal payment is confirmed."""
    if not LICENSE_ADMIN_TOKEN or not hmac.compare_digest(
            request.headers.get("x-admin-token", ""), LICENSE_ADMIN_TOKEN):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    body = await request.json()
    return JSONResponse({"license": issue_license(body.get("email", ""), int(body.get("days", 365)))})


@app.post("/license/activate")
def license_activate(request: Request, license: str = Form(...)):
    sess = session(request)
    if not sess:
        return RedirectResponse("/", status_code=303)
    payload = verify_license(license)
    if not payload:
        return page('<h1>Invalid or expired license</h1><p><a href="/dashboard">Back</a></p>')
    sess["plan"] = "pro"
    sess["license_exp"] = payload["exp"]
    resp = RedirectResponse("/dashboard", status_code=303)
    resp.set_cookie(COOKIE, sign(sess), httponly=True, samesite="lax", max_age=7 * 86400)
    return resp


@app.post("/logout")
def logout():
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie(COOKIE)
    return resp


def analyze_yaml(repo, file, text):
    leaks, low = [], text.lower()
    if "macos-" in low:
        leaks.append(("CI/CD Runners", "HIGH", repo, file, "macOS runner (10x Linux cost)", 120, "runs-on: ubuntu-latest"))
    elif "windows-" in low:
        leaks.append(("CI/CD Runners", "MEDIUM", repo, file, "Windows runner (2x Linux cost)", 35, "runs-on: ubuntu-latest"))
    if "cancel-in-progress" not in low and ("pull_request" in low or "push" in low):
        leaks.append(("CI/CD Concurrency", "HIGH", repo, file, "No cancel-in-progress for stale builds", 65,
                      "concurrency:\n  group: ${{ github.workflow }}-${{ github.ref }}\n  cancel-in-progress: true"))
    if "timeout-minutes" not in low:
        leaks.append(("CI/CD Safeguards", "MEDIUM", repo, file, "No timeout-minutes (6h hang risk)", 45, "timeout-minutes: 15"))
    if any(x in low for x in ("npm ", "pip ", "pytest")) and "cache:" not in low and "actions/cache" not in low:
        leaks.append(("CI/CD Caching", "MEDIUM", repo, file, "Dependencies installed without cache", 50, "cache: 'npm'"))
    return leaks


def audit(token):
    leaks = []
    _, user = gh("/user", token)
    _, orgs_data = gh("/user/orgs", token)
    orgs = [o["login"] for o in orgs_data] if isinstance(orgs_data, list) else []
    _, repos_data = gh("/user/repos?sort=updated&per_page=8", token)
    repos = repos_data if isinstance(repos_data, list) else []
    cutoff30 = datetime.now(timezone.utc) - timedelta(days=30)
    for org in orgs[:4]:
        status, data = gh(f"/orgs/{org}/copilot/billing/seats?per_page=100", token)
        if status == 200 and isinstance(data.get("seats"), list):
            inactive = [s for s in data["seats"] if not s.get("last_activity_at")
                        or datetime.fromisoformat(s["last_activity_at"].replace("Z", "+00:00")) < cutoff30]
            if inactive:
                leaks.append(("Copilot / Licenses", "CRITICAL", f"org:{org}", "Copilot Billing",
                              f"{len(inactive)} inactive Copilot seat(s) (>30d)", len(inactive) * 19,
                              f"DELETE /orgs/{org}/copilot/billing/selected_users"))
    cutoff14 = datetime.now(timezone.utc) - timedelta(days=14)
    for repo in repos[:6]:
        full = repo["full_name"]
        status, data = gh(f"/repos/{full}/actions/artifacts?per_page=30", token)
        if status == 200 and isinstance(data.get("artifacts"), list):
            old = [a for a in data["artifacts"]
                   if datetime.fromisoformat(a["created_at"].replace("Z", "+00:00")) < cutoff14]
            if old:
                mb = sum(a.get("size_in_bytes", 0) for a in old) / 1048576
                leaks.append(("Storage / Artifacts", "MEDIUM", full, "Artifacts",
                              f"{len(old)} artifact(s) >14 days ({mb:.1f} MB)",
                              max(5, round(mb / 1024 * 7.5)), "retention-days: 5"))
        status, data = gh(f"/repos/{full}/contents/.github/workflows", token)
        if status == 200 and isinstance(data, list):
            for wf in data[:3]:
                if wf.get("name", "").endswith((".yml", ".yaml")):
                    st, f = gh(f"/repos/{full}/contents/.github/workflows/{wf['name']}", token)
                    if st == 200 and f.get("content"):
                        try:
                            text = base64.b64decode(f["content"]).decode("utf-8", "ignore")
                            leaks += analyze_yaml(full, f".github/workflows/{wf['name']}", text)
                        except Exception:
                            pass
    return user.get("login", ""), sorted(leaks, key=lambda x: -x[5])


DEMO_LEAKS = [
    ("Copilot / Licenses", "CRITICAL", "org:acme-fintech", "Copilot Seats", "14 unused Copilot seats (>30d)", 546, "Remove inactive seats"),
    ("CI/CD Runners", "HIGH", "acme/core-api", "test.yml", "macOS runner (10x cost)", 320, "runs-on: ubuntu-latest"),
    ("CI/CD Concurrency", "HIGH", "acme/web", "pr.yml", "No concurrency cancel-in-progress", 145, "cancel-in-progress: true"),
    ("Storage / Artifacts", "MEDIUM", "acme/mobile", "Artifacts", "420 artifacts >14 days (18.4 GB)", 95, "retention-days: 5"),
]


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    sess = session(request)
    if not sess:
        return RedirectResponse("/", status_code=303)
    if sess.get("mode") == "demo":
        login, leaks = "acme-cto-demo (DEMO)", DEMO_LEAKS
    else:
        login, leaks = audit(sess.get("token", ""))
        if not login:
            return RedirectResponse("/", status_code=303)
    pro = is_pro(sess)
    visible = leaks if pro else leaks[:FREE_FINDING_LIMIT]
    locked = 0 if pro else max(0, len(leaks) - FREE_FINDING_LIMIT)
    monthly = sum(x[5] for x in visible)

    def row(x):
        fix = f"<pre>{html.escape(x[6])}</pre>" if pro else "<pre>🔒 Fix locked — LeakGuard Pro</pre>"
        return (f"<tr><td>{html.escape(x[1])}</td><td>{html.escape(x[0])}<br>"
                f"<span class='muted'>{html.escape(x[2])} · {html.escape(x[3])}</span><br>"
                f"{html.escape(x[4])}{fix}</td>"
                f"<td class='green'><strong>-${x[5]}/mo</strong></td></tr>")

    rows = "".join(row(x) for x in visible)
    plan_banner = ("<p class='green'><strong>⭐ LeakGuard Pro active</strong></p>" if pro else f"""
<p><strong>Free plan:</strong> top {FREE_FINDING_LIMIT} findings, fixes locked.
{locked} more finding(s) hidden.</p>
<a href="{html.escape(PAYPAL_CHECKOUT_URL)}"><button class="primary">Buy Pro with PayPal — $49</button></a>
<form method="post" action="/license/activate">
<input name="license" placeholder="LG1.…" required>
<button>Activate license</button></form>""")
    return page(f"""<h1>💸 LeakGuard</h1><p class="muted">@{html.escape(login)}</p>
{plan_banner}
<p>{'Estimated leak' if pro else 'Visible leak (free)'}: <strong class="green">${monthly:,}/month</strong>
· ${monthly * 12:,}/year · {len(visible)} of {len(leaks)} finding(s) shown</p>
<table>{rows or '<tr><td>✅ No leaks detected.</td></tr>'}</table>
<form method="post" action="/logout"><button>Log out</button></form>""")


@app.get("/healthz")
def healthz():
    return JSONResponse({"ok": True})
