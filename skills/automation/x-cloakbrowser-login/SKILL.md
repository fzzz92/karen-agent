---
name: x-cloakbrowser-login
description: Automate X (Twitter) fresh login via CloakBrowser with humanized typing — bypass behavioral anti-bot, save fresh cookies for reuse. Use when X cookies expired or need login from new profile.
---

# X (Twitter) Fresh Login via CloakBrowser

## When to use

- `x-cookies.json` returns 401 from X API (`Could not authenticate you`)
- Login form silently resets to step 1 after username submit (anti-bot trigger)
- Need fresh cookies for new identity profile (`karen`, `alice`, etc)
- Token rotation suspected after long inactive period

## TL;DR — the decision tree (read this first)

X anti-bot scrutiny scales with how unfamiliar the (account × device × IP × browser) tuple is to X's servers. Different starting points need different strategies:

| Starting state | First-line approach | Why |
|---|---|---|
| **Aged account previously logged in from this WSL setup** | CloakBrowser fresh login script (this skill) | X already trusts this combo — stealth + humanization usually clears |
| **Fresh / never-logged-from-here account** | **Manual login in real Windows Chrome → CDP cookie extract** | First-login behavioral check on fresh combo is nearly always rejected silently from WSL Chromium, even with full humanization. Don't burn iterations. See `references/fresh-account-first-login.md`. |
| **Cookies expired (was working, now 401)** | CloakBrowser fresh login from same profile | Cookies portable per-account once X trusts the combo |

If you're unsure which bucket you're in, **try CloakBrowser once**. If the username step silently resets (form back to step 1, no error, no captcha), you're in the fresh-account bucket — switch to manual+CDP-extract immediately rather than tweaking humanization.

## Decision tree: which path to use

| Account state | Path | Why |
|---|---|---|
| Aged account, previous successful CloakBrowser login | CloakBrowser fresh login (`x-fresh-login.js`) | Stealth + humanized typing usually lands; behavioral fingerprint already trusted from prior session |
| **Fresh account, first-ever login from this WSL/IP** | **CDP extract path** (`scripts/x-cdp-extract.js`) | CloakBrowser will silently fail — see "Fresh account first login" below |
| Cookies expired but account active | CloakBrowser fresh login | Re-login on aged account usually clean |
| Login keeps form-resetting despite humanized script | CDP extract path | Account is in soft behavioral lock; iteration won't help |

When in doubt: try CloakBrowser once. If first attempt form-resets, **immediately** switch to CDP path — don't iterate timings/selectors, the failure is account-level not script-level.

## Fresh account first login — CDP fallback path

**The pattern that breaks CloakBrowser entirely:** a brand-new X account on its first-ever login attempt from a given WSL/IP. Symptoms observed in this exact scenario:

- Form fills correctly (email/handle accepted, Next button enabled, no error UI)
- Pressing Enter (or clicking Next): brief loading spinner, then form silently resets to step 1
- Input field cleared, no error message, no captcha, no "unusual activity" prompt
- Both `headless: true` and `headless: false` (visible WSLg) fail identically
- Both `LOGIN_VIA=username` and `LOGIN_VIA=email` fail identically
- Humanization timing is correct (verified by screenshot: ID typed, button enabled)

**Root cause is account-level, not script-level:**
- X scrutinizes first login from a new device/IP especially hard for fresh accounts
- WSL Chromium IP has no organic browsing history → flagged
- CloakBrowser stealth covers static fingerprint but **cannot fake "this device has organically used the internet for weeks"** — that's the signal X actually checks for fresh-account first-login
- Aged accounts skip this gate because the account itself has trust history

**Fallback: CDP cookie extraction.** Have the user log in once via their real Windows Chrome (organic history, real mouse movement, IP already trusted from daily use), then attach via CDP and copy the resulting cookies into `~/.agent/credentials/x-cookies.json` where downstream airdrop scripts already read them.

### Steps

1. **Verify Windows Chrome CDP is reachable** from WSL:
   ```bash
   GATEWAY=$(ip route | grep default | awk '{print $3}')
   curl -s --max-time 3 http://$GATEWAY:9222/json/version
   ```
   Should return Chrome browser info. If not, Chrome on Windows needs to be started with `--remote-debugging-port=9222` first.

2. **Tell the user to log in manually** in their already-running Chrome:
   - Open `https://x.com/i/flow/login` in a new tab
   - Login normally with email + password
   - Wait until they reach `x.com/home` (timeline visible)
   - Have them confirm "done" / "udah"

3. **Run extractor**:
   ```bash
   CDP_URL=http://<windows-host-ip>:9222 node ~/.hermes/skills/automation/x-cloakbrowser-login/scripts/x-cdp-extract.js
   ```
   Script auto-finds auth_token + ct0, saves to `~/.agent/credentials/x-cookies.json`, then verifies via `api.x.com/1.1/account/settings.json` (expects 200 + `screen_name`).

4. **Critical: tell user NOT to log out.** Logout invalidates the auth_token server-side. Cookies harvest only works while their Chrome session stays alive. Cookies expire ~1 year on inactivity, but a single explicit logout kills them instantly.

### Why CDP-attach-and-drive (open new tab + automate from CDP) ALSO fails

Tested this path during the session — opened a new tab via CDP and ran the same humanized form-fill flow. Result: modal renders empty (white box) in the screenshot, then form-resets the same way. CDP **attach to extract cookies after manual login** works. CDP **attach to drive a new login** does not — same behavioral trigger. The only reliable trigger is real human mouse + keyboard input on a real Chrome.

## Critical insight: behavioral fingerprinting

CloakBrowser stealth lolos **static fingerprint** (webdriver=false, UA, plugins, canvas) **by default**. Tapi X anti-bot juga cek **behavioral patterns**:

| Detection | Symptom | Fix |
|-----------|---------|-----|
| `fill()` instan-set value | Form resets after Next click | Use `keyboard.type()` per char |
| Locator `.click()` button | Form resets / no advance | Use `keyboard.press('Enter')` |
| Constant delays | Same pattern flagged | Random 80-220ms inter-key, 800-2000ms inter-step |
| Zero focus delay before typing | Bot signature | `await delay(800 + random*400)` after `.click()` |

**Stealth lolos ≠ login berhasil.** Stealth pass anti-bot baseline; humanized timing pass behavioral baseline.

## Prerequisites

```bash
# Credentials
~/.agent/credentials/x-account.json    # { username, email, password, twofa: bool }
~/.agent/credentials/x-2fa.txt         # OPTIONAL — only if account has 2FA, contains "TOTP Secret: XXXXX..."

# Workspace
~/airdrop-cloak/            # has cloakbrowser + otplib@12 installed
~/.cloakbrowser-profiles/   # profile dir, default: karen/
```

The script must treat the 2FA file as optional — guard `fs.readFileSync` with `fs.existsSync` and only throw when a 2FA prompt actually appears with no secret available. Hard-requiring `x-2fa.txt` blocks every non-2FA account from logging in.

## Steps

### 1. Verify deps

```bash
cd ~/airdrop-cloak
node -e "const {authenticator}=require('otplib'); console.log(authenticator.generate('<TOTP_SECRET>'))"
# Should print 6-digit code
```

If TypeError on `authenticator`: `npm install otplib@12 --save` (v13+ removed the `authenticator` API).

## Run modes

```bash
cd ~/airdrop-cloak
node x-fresh-login.js                          # default: profile 'karen', headless, login via username
HEADLESS=false node x-fresh-login.js           # debug — visible browser via WSLg
CLOAK_PROFILE=karen-x node x-fresh-login.js    # sub-profile (don't wipe main 'karen' profile)
LOGIN_VIA=email node x-fresh-login.js          # type acc.email instead of acc.username at step 1
```

**Always use a sub-profile name (e.g. `karen-x`) for X login**, not the main `karen` profile. The script wipes the profile dir on every run (line: `fs.rmSync(PROFILE_PATH, { recursive: true })`). If you run with `CLOAK_PROFILE=karen` you nuke Gmail/addy/Discord cookies the user worked hard to set up.

Expected output:
```
✅✅✅ LOGIN SUCCESS!
💾 Saved 14 cookies → ~/.agent/credentials/x-cookies.json
   auth_token=...  ct0=...
```

### 3. Verify cookies portable

```bash
CLOAK_PROFILE=karen-verify node test-x-login.js
# Should print: ✅ LOGIN SUCCESS — logged in as @<handle>
```

Use throwaway profile name to ensure cookies work even from zero-state profile.

## Key script template

```javascript
import { launchPersistentContext } from 'cloakbrowser';
import { authenticator } from 'otplib';

// Human-like typing — random 80-220ms per char
async function humanType(page, text) {
  for (const ch of text) {
    await page.keyboard.type(ch);
    await delay(80 + Math.random() * 140);
  }
}

const context = await launchPersistentContext({
  userDataDir: PROFILE_PATH,
  headless: true,
  humanize: true,             // CloakBrowser native humanize
  timezone: 'Asia/Jakarta',
  locale: 'en-US',
});

const page = context.pages()[0] || await context.newPage();
await page.goto('https://x.com/i/flow/login', { waitUntil: 'domcontentloaded' });
await delay(4000 + Math.random() * 2000);

// Username — click first (focus event), then type humanly, then Enter
const userInput = page.locator('input[autocomplete="username"]').first();
await userInput.click();
await delay(800 + Math.random() * 400);
await humanType(page, username);
await delay(1200 + Math.random() * 800);
await page.keyboard.press('Enter');     // NOT button.click()
await delay(5000 + Math.random() * 2000);

// Password
const passInput = page.locator('input[type="password"]').first();
await passInput.click();
await delay(800);
await humanType(page, password);
await delay(1500);
await page.keyboard.press('Enter');
await delay(6000);

// 2FA
const totpInput = page.locator('input[name="text"], input[autocomplete="one-time-code"]').first();
if (await totpInput.isVisible({ timeout: 6000 })) {
  const code = authenticator.generate(TOTP_SECRET);
  await totpInput.click();
  await humanType(page, code);
  await page.keyboard.press('Enter');
  await delay(6000);
}
```

## Cookie format (compatible across tools)

Save as JSON with `cookies` wrapper key — works with Playwright `addCookies`, Puppeteer-extra, manual injection:

```javascript
const xCookies = (await context.cookies())
  .filter(c => /\.?(x\.com|twitter\.com)$/.test(c.domain));

const formatted = xCookies.map(c => ({
  name: c.name,
  value: c.value,
  domain: c.domain,
  path: c.path,
  expirationDate: c.expires > 0 ? c.expires : undefined,
  httpOnly: c.httpOnly,
  secure: c.secure,
  sameSite: c.sameSite === 'None' ? 'no_restriction'
          : c.sameSite === 'Strict' ? 'strict' : 'lax',
}));

fs.writeFileSync(COOKIE_OUT, JSON.stringify({ cookies: formatted }, null, 2));
fs.chmodSync(COOKIE_OUT, 0o600);  // protect creds
```

## Login success signals

Verify with all 3:

```javascript
const sig = await page.evaluate(() => ({
  hasNav: !!document.querySelector('nav[role="navigation"]'),
  hasTimeline: !!document.querySelector('[data-testid="primaryColumn"]'),
  hasLoginBtn: !!document.querySelector('[data-testid="loginButton"]'),
}));

const loggedIn = sig.hasNav && sig.hasTimeline && !sig.hasLoginBtn;
```

Final URL should be `https://x.com/home`. If still at `/i/flow/login` or `/` → not logged in.

## Escalation: when humanization itself fails

The "Pitfalls #6" failure mode (form silently resets to step 1 after Enter, no error, no captcha) **can persist even with full humanization**. Observed 2026-05-20 on a fresh `your-handle` account, both headless and `HEADLESS=false` via WSLg, both `LOGIN_VIA=username` and `LOGIN_VIA=email`, identical reset. Form valid (vision-checked: email typed correctly, Next button enabled, no error border) — server-side reject silent.

This is account-level + transport-level suspicion stacking, not a script bug. Stop iterating after the second identical failure. Skill rule says: failed twice → diagnose root cause, switch approach.

**Escalation ladder (try in order, stop when one works):**

1. **Different login identifier** — `LOGIN_VIA=email` vs default username. Sometimes one path is flagged, the other isn't. ~5 sec to retry, do this first.
2. **Visible browser via WSLg** — `HEADLESS=false`. If WSLg present (`ls /mnt/wslg`), Chromium gets a real X server, less headless signal.
3. **Real Windows Chrome via CDP proxy** — bail out of CloakBrowser entirely. The proxy at `/mnt/c/Users/Public/cdp-proxy-node.js` exposes Windows Chrome (profile `C:\chrome-agent-profile`) at `localhost:8250`. Real browser = zero stealth artifacts to detect. Start the proxy in Windows, attach Playwright via `chromium.connectOverCDP('http://localhost:8250')`, drive the login there.
4. **Manual cookie import** — last resort, but the FASTEST path for the user. Faza logs in once on his actual phone/desktop Chrome, exports x.com cookies via Cookie-Editor extension as JSON, sends the blob to Karen. Karen writes it to `~/.agent/credentials/x-cookies.json` in the formatted shape (`{ cookies: [...] }`) and skips login entirely. Cookies portable across profiles per the verify step at the top of this skill, so this just works.

**Don't loop on humanization tweaks past attempt 2.** Adding more random ms, different selectors, different click order — does not move the needle on a flagged account. The bottleneck is the transport layer, not the timing curve. Tell the user the diagnosis in one sentence and offer the escalation options as a numbered choice.

## Recovery protocol when CloakBrowser login itself is rejected (2026-05-20)

Even on a fresh account with no shadowban history, X's first-login behavioral check from a WSL Chromium can silently reject form submission — Enter key fires, no error appears, but the form **resets to step 1 with the input cleared**. Tried in this session for `@your-handle`:

| Layer | Observation |
|-------|-------------|
| Field validation | Email `your-handle@gmail.com` accepted, Next button active, no red border |
| Submit | `keyboard.press('Enter')` fires, page transitions briefly |
| Result | Modal returns to step 1, input field empty, no error/captcha |
| Retry headless | Same |
| Retry HEADLESS=false (WSLg) | Same — visible vs headless made no difference |
| Retry via username `your-handle` instead of email | Same — switching identifier didn't help |

This means: anti-bot is rejecting the **WSL-Chromium fingerprint as a category**, not the credential or the typing pattern. Stealth + humanize is not enough for X first-login on a fresh account.

**Don't burn time iterating on humanization, selectors, or delays — switch tracks immediately.** The reliable path is:

1. **User logs in once manually** in their real Windows Chrome (the daily-driver browser, not a CloakBrowser-style automation profile)
2. **Agent extracts cookies via CDP** without ever touching the login form
3. **Agent uses extracted cookies** for all subsequent X actions (post, RT, follow, etc.)

This works because the user's real Chrome has organic browsing history, real mouse/keyboard noise, real residential IP reputation, and possibly prior X session cookies — fingerprint signals X's anti-bot trusts.

### CDP cookie-extraction pattern

Prerequisites:
- User's Windows Chrome started with `--remote-debugging-port=9222 --user-data-dir=C:\chrome-agent-profile` (or whichever profile they use)
- WSL can reach the CDP endpoint (typically `http://<windows-host-ip>:9222` via Windows host gateway, or `localhost:9222` if WSL2 mirrored networking)
- User has manually logged into X and reached `x.com/home` (timeline visible) — DO NOT extract before they confirm login complete

Script: `scripts/x-cdp-extract.js` (under this skill). Run after user signals "udah/done":

```bash
CDP_URL=http://<windows-host-ip>:9222 node x-cdp-extract.js
```

Behavior:
- Connects via Playwright `chromium.connectOverCDP()`
- Aggregates cookies across all browser contexts (handles Chrome's profile-per-context model)
- Filters to `*.x.com` and `*.twitter.com`, dedupes by `name|domain|path`
- Writes `~/.agent/credentials/x-cookies.json` in the same `{cookies: [...]}` shape used by the rest of the airdrop fleet
- Verifies `auth_token`, `ct0`, `twid` are present — without these, login wasn't actually committed
- Hits `api.x.com/1.1/account/settings.json` with the extracted cookies as a final auth-confirmation check

### Cookie-health diagnostic

If extraction returns ONLY guest cookies (`guest_id`, `__cf_bm`, `personalization_id`, `gt`, `att`) and **no** `auth_token`/`ct0`/`twid`, the user did NOT actually complete login. Common reasons:

- They're stuck mid-flow on the OAuth roundtrip (e.g. clicked "Sign in with Google" and hit a Google session-expired page) — session reaches `api.x.com/oauth/authenticate` but never commits to `x.com/home`
- They closed the tab before the redirect-to-home completed
- They're logged into a different Chrome profile/instance than the one CDP is attached to
- Login succeeded but in an incognito context that CDP can't see

**Diagnostic — list current X-related tabs in the attached Chrome:**

```bash
curl -s http://<windows-host-ip>:9222/json | python3 -c "
import json, sys
tabs = json.load(sys.stdin)
for t in tabs:
    if t.get('type')=='page' and ('x.com' in t.get('url','') or 'twitter.com' in t.get('url','') or 'accounts.google' in t.get('url','')):
        print(t['url'][:100])
"
```

If you see lots of `accounts.google.com/v3/signin/identifier` and `api.x.com/oauth/authenticate` with no `x.com/home`, the OAuth flow is stuck — tell the user to skip "Sign in with Google" and use the password form directly.

## Pitfalls

1. **`fill()` looks fast = bot.** Always use keystroke-level typing for X.
2. **Button click via Playwright locator may not register state change.** `Enter` key is server-truth.
3. **otplib v13+ broke API.** Pin to `otplib@12` until script migrated to new `generate()` async API.
4. **Symlink `node_modules` breaks ESM resolution.** Install deps directly in workspace, no symlinks.
5. **Reusing profile that has stale Cloudflare bot challenge** — wipe `~/.cloakbrowser-profiles/<name>/` if login keeps failing in mysterious ways.
6. **Form silently resets** to step 1 if behavioral check fails — no error message, no captcha. Only signal: input field still asks for username after Enter.
7. **2FA selector overlaps with username field** (both can match `input[name="text"]`). Order matters: check 2FA prompt only AFTER password step succeeded.
8. **Fresh-account first login from WSL almost always fails silently.** When the (account, device, IP, browser) tuple is new to X, behavioral fingerprinting rejects login regardless of humanization quality. Both `headless: true` and `headless: false` (WSLg) hit the same wall — root cause is account-level scrutiny, not script-level. **Don't iterate on timing/humanization for fresh accounts. Switch to manual+CDP-extract path immediately** (see "Manual login + CDP cookie extract" section). Verified 2026-05-20: humanized typing, focus delays, `Enter` key, visible WSLg, identifier-via-email all rejected for fresh `your-handle` account; manual login in real Windows Chrome succeeded first try. See `references/fresh-account-first-login.md`.
9. **2FA file load is mandatory in default `x-fresh-login.js`.** Script crashes at startup if `~/.agent/credentials/x-2fa.txt` missing even when account has no 2FA. Patch makes it optional — skip 2FA load if file absent, only fail if X actually prompts for OTP. See script template above.

## Post verification (CRITICAL — never trust API 200 alone)

After any tweet/reply/RT action, X webapp may return success at every layer yet the tweet **never appears on profile**. This is shadowban/ghost-ban behavior, not a runtime error. Symptoms hit during <date> session:

| Layer | Response | Reality |
|-------|----------|---------|
| `CreateTweet` GraphQL | `200 OK` | "Accepted" by server |
| Compose modal | Closed | Looks like success |
| Page URL | Redirect to `/home` | Normal post flow |
| Profile page | **Tweet absent** | ❌ Tweet ghost-banned |

**Verification recipe (mandatory after any post):**

```js
// 1. BEFORE posting — capture baseline
await page.goto('https://x.com/<handle>', { waitUntil: 'domcontentloaded' });
await delay(8000);
const baselineUrl = await page.evaluate(() => {
  const links = Array.from(document.querySelectorAll('a[href*="/<handle>/status/"]'));
  return links.map(a => a.href.split('?')[0]).find(u => /\/status\/\d+$/.test(u)) || '';
});

// 2. POST tweet (humanized)
// ... compose + type + Post button click ...

// 3. AFTER posting — return to profile and re-check
await page.goto('https://x.com/<handle>', { waitUntil: 'domcontentloaded' });
await delay(10000);  // longer wait — feed may lag

const newUrl = await page.evaluate(() => {
  const links = Array.from(document.querySelectorAll('a[href*="/<handle>/status/"]'));
  return links.map(a => a.href.split('?')[0]).find(u => /\/status\/\d+$/.test(u)) || '';
});

if (newUrl === baselineUrl) {
  // Tweet did NOT appear — likely shadowbanned, do NOT proceed to use this URL
  throw new Error('Post did not appear on profile — possible shadowban');
}

// Optional: verify content matches what we typed (defense against grabbing wrong tweet)
const newText = await page.evaluate(/* extract tweetText for newUrl */);
assert(newText.includes(EXPECTED_PHRASE));
```

**Why this matters for downstream airdrops:** if you submit a shadowbanned tweet URL to a campaign verifier, the verifier will fetch the tweet via X's public API (also returns ghost) and silently reject. Pipeline looks green, you get nothing. ALWAYS verify post-side before submit-side.

## Shadowban affects ALL write actions, not just tweets

When tweet ghost-ban is observed, **every other write endpoint on the same account is also soft-locked** — webapp shows success, server discards mutation. Confirmed for `@your-handle` in a single session:

| Action | Client response | Server reality |
|--------|----------------|----------------|
| Post tweet | `CreateTweet` 200, modal closes, redirect to `/home` | Tweet absent from profile |
| Rename username | `settingsDetailSave` click, no error toast | Field reverts to old value on reload |
| Change email | OTP delivered, code accepted, `Verify` clicks through | Email on `/settings/email` unchanged |
| Like / RT / Follow | (likely same pattern, not exhaustively tested) | (likely silently dropped) |

**Diagnostic shortcut:** before investing time debugging "why did rename fail" or "why did email change fail" on a suspect account, run the **post-and-check** test from the previous section first. If a fresh tweet doesn't appear on profile, the entire account is in soft-lock and NO write will land. Don't burn iterations on selectors / timing / humanization — the problem is account-level, not script-level. Tell the user immediately and switch to the recovery protocol below.

### Per-action verification recipes

**Username rename:**
```js
// AFTER clicking Save on /settings/screen_name
await page.goto('https://x.com/settings/screen_name', { waitUntil: 'domcontentloaded' });
await delay(6000);
const fieldValue = await page.evaluate(() =>
  document.querySelector('input[name="typedScreenName"]')?.value || ''
);
if (fieldValue !== NEW_USERNAME) throw new Error('Rename rejected — field reverted');
```

**Email change:**
```js
// AFTER OTP verify
await page.goto('https://x.com/settings/email', { waitUntil: 'domcontentloaded' });
await delay(5000);
const currentEmail = await page.evaluate(() =>
  document.querySelector('input[name="current_email"]')?.value
);
if (currentEmail !== NEW_EMAIL) throw new Error('Email change rejected — still old email');
```

### Receiving X verification codes via addy.io alias

When changing X email to an alias-style address (e.g. to free up the real Gmail for another account), X sends the OTP to that NEW address — so the alias must already forward somewhere readable BEFORE you submit the change. addy.io catch-all does this without pre-creating the alias:

1. Pick a tag on the fly: `karen-x-archive@<your-addy-username>.<alias-domain>.example`
2. Submit it as the new email in X's flow → X mail server delivers to addy.io
3. addy.io auto-forwards to the real Gmail recipient configured on the addy.io account
4. Fetch OTP via Gmail OAuth (script `~/check-gmail-oauth.js` or equivalent) with query: `(x.com OR twitter) verification newer_than:5m`
5. The OTP arrives within ~10s of the X "send code" click; codes are valid ~10 min so don't dawdle between trigger and submit
6. Submit code via `input[autocomplete="one-time-code"]`, typing with `keyboard.press()` per char (not `fill()`), wait for `Verify` button to enable, click

**Crucial:** the OTP delivery layer is INDEPENDENT of the account write-lock layer. Getting and submitting the right OTP does not mean the change committed. ALWAYS run the per-action verification recipe above after any apparent success — soft-locked accounts will accept OTP, accept Verify click, and then quietly throw away the change.

## Shadowban triggers and recovery

Suspected triggers observed in this session for `@your-handle`:

| Trigger | Threshold (rough) |
|---------|-------------------|
| Tweet velocity | 5+ posts in <2 hours |
| Reply velocity | 3+ replies on different airdrop tweets in <1 hour |
| Like+RT bursts | 20+ engagement actions in 30 min |
| Promotional content | Posts with multiple `@mention` + project keywords (RWA/perps/whitelist) within 24h of other airdrop activity |
| Wallet-address replies | 2+ replies posting `0x...` wallet within 1 hour |

**Recovery protocol:**
1. **STOP all X actions** for 24-48h on the affected account
2. Don't re-attempt posting — each retry compounds the suppression
3. Don't switch to a different IP/profile and re-login same account — fingerprint is account-level once flagged
4. After cooldown, post organic content first (no @mention, no link, no airdrop keyword), verify it appears, then resume automation gradually

**Prevention:**
- Spread campaign activity across days, not concentrated in one session
- Post organic content (not airdrop) every few campaign actions to reset behavioral profile
- Treat the Karen X account as a high-value asset — N campaigns are bound to its handle, account loss = catastrophic for all of them

## Auto-recovery: detect 401 and re-login

```javascript
// In airdrop scripts, before using cookies:
const apiCheck = await fetch('https://api.x.com/1.1/account/settings.json', { ... });
if (apiCheck.status === 401) {
  console.log('🔄 Cookies expired, running fresh login...');
  await execAsync('node ~/airdrop-cloak/x-fresh-login.js');
  // Reload cookies after re-login
}
```

## Verifying cookies WITHOUT api.x.com (bearer rotation issue)

The hardcoded public X bearer token (`<x-public-bearer>...`) **rotates periodically**. When that happens, hitting `api.x.com/1.1/account/settings.json` returns `401 Could not authenticate you` even though `auth_token` and `ct0` are perfectly valid for browsing. Confirmed 2026-05-20: fresh cookies from manual login → `api.x.com` and `x.com/i/api/1.1/account/settings.json` both 401, while `x.com/home` returned 200 with full timeline.

**Reliable verification recipe — use HTML scrape, not API:**

```bash
curl -s -L --max-time 15 'https://x.com/home' \
  -H "Cookie: auth_token=$AUTH; ct0=$CT0; twid=$TWID" \
  -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/148.0.0.0 Safari/537.36" \
  -o /tmp/x-home.html -w "HTTP:%{http_code}\n"

# Three signals — all three must match for "logged in":
grep -oE '"screen_name":"[^"]*"' /tmp/x-home.html   # → screen_name appears
grep -c 'data-testid="loginButton"' /tmp/x-home.html   # → must be 0
# HTTP 200 (NOT a 302 redirect to /)
```

If `screen_name` appears in the HTML and `loginButton` count is 0, cookies are valid. Don't waste time hunting a current bearer token just to verify auth — the HTML signal is canonical.

## Manual fallback: Cookie-Editor export when behavioral detection wins

Some accounts get stuck in a state where **every automation path triggers behavioral detection silently** — login form resets to step 1 with no captcha, no error message, regardless of how humanized the typing is. Confirmed 2026-05-20 for `@your-handle`:

| Path attempted | Result |
|----------------|--------|
| CloakBrowser headless + humanized typing + Enter key | Form reset silent |
| CloakBrowser headful (HEADLESS=false) via WSLg | Form reset silent (same) |
| CDP attach to existing Windows Chrome + automate login | Modal renders blank white box |

**Don't burn iterations.** When 3+ paths fail with the same silent-reset signature, the account fingerprint is at the network/IP level — no amount of in-script humanization will fix it. The reliable escape hatch:

### The escape hatch (works every time)

1. **User logs in manually** in their daily-driver Chrome (real human, real network history, real mouse movement noise — passes behavioral check trivially)
2. User installs **Cookie-Editor** extension: https://chromewebstore.google.com/detail/cookie-editor/hlkenndednhfkekhgcdicdfddnkalmdm
3. While at `https://x.com/home`, click Cookie-Editor → **Export → JSON** (NOT Netscape format — JSON is what airdrop scripts expect)
4. User pastes the JSON array into chat
5. Agent saves to `~/.agent/credentials/x-cookies.json` after wrapping in `{"cookies": [...]}` shape and converting field names

**Cookie-Editor JSON shape** uses these field names (note `expirationDate`, `sameSite` strings, `hostOnly`, `session`):

```json
[
  {
    "domain": ".x.com",
    "expirationDate": 1813823099.822701,
    "hostOnly": false,
    "httpOnly": true,
    "name": "auth_token",
    "path": "/",
    "sameSite": "no_restriction",
    "secure": true,
    "session": false,
    "storeId": null,
    "value": "<40-char hex>"
  },
  ...
]
```

**Critical cookies — if any of these missing, login wasn't actually committed:**
- `auth_token` (40-char hex) — primary session token
- `ct0` (very long hex) — CSRF token
- `twid` (`u%3D<user_id>`) — encodes the numeric user_id, useful for confirming account identity

**Conversion to airdrop-script format:** wrap in `{"cookies": [...]}`, normalize `sameSite` to `lax` / `strict` / `no_restriction`, drop `hostOnly`/`session`/`storeId`. See `~/airdrop-cloak/x-cdp-extract.js` for the standard wrapper format.

### Why manual login + paste is preferred over CDP cookie extraction

CDP `connectOverCDP()` to a separately-launched `chrome-agent-profile` instance can also extract cookies, but in practice that Chrome instance often runs in Session 0 (invisible to user) or fails to render the login modal cleanly. Going via the user's daily Chrome with Cookie-Editor sidesteps every such Windows-side gremlin. Only fall back to CDP extraction if user explicitly wants it.

### Tracking what cookies came from where

Save a stamp in `~/.agent/credentials/x-account.json` so future sessions know if cookies are from manual export vs auto-login:

```json
{
  "username": "...",
  "user_id": "<user-id>",
  "screen_name": "your-handle",
  "cookies_path": "/home/.../x-cookies.json",
  "cookies_obtained": "2026-05-20 manual login → Cookie-Editor export"
}
```

## Verification

```bash
# Standalone test using fresh profile
CLOAK_PROFILE=test-$(date +%s) node test-x-login.js

# Should output: ✅ LOGIN SUCCESS — logged in as @your-handle
```

## Support files

- `scripts/x-cdp-extract.js` — extract X cookies from a manually-logged-in Windows Chrome via CDP. Use as the recovery path when CloakBrowser auto-login is rejected by behavioral anti-bot (see "Recovery protocol when CloakBrowser login itself is rejected" section). Verifies `auth_token`/`ct0`/`twid` and runs an `api.x.com/1.1/account/settings.json` check before declaring success.

## Manual login + CDP cookie extract (fresh-account path)

When the script reset-loop signals a fresh-account fingerprint reject (see Pitfall #8), don't keep tweaking the script. Take this path instead.

**Architecture:**
1. User logs in manually in their **real Windows Chrome** (instance running with `--remote-debugging-port=9222 --user-data-dir=C:\chrome-agent-profile`)
2. CDP attach from WSL via `chromium.connectOverCDP('http://<windows-ip>:9222')`
3. Pull `auth_token`, `ct0`, `twid` cookies from the live session
4. Save to `~/.agent/credentials/x-cookies.json`

**Why this works** when scripted login fails:
- Real human keystrokes / mouse trajectory pass behavioral checks
- IP+device already has organic browsing history that X trusts
- CDP attach to existing Chrome ≠ launching new Chromium with stealth — no fingerprint to detect
- One manual login establishes trust; cookies are then portable for all programmatic actions

**Extractor script:** `~/airdrop-cloak/x-cdp-extract.js` — connects to CDP, filters cookies by `x.com|twitter.com` domain, dedupes, writes `x-cookies.json` with `cookies` wrapper key, then calls `api.x.com/1.1/account/settings.json` with `auth_token`+`ct0` to verify and print `@screen_name`.

**Critical handle on the user side — they need a visible Chrome window.** Windows Chrome launched via Scheduled Task / SYSTEM principal, or with stale lockfiles, can be running and CDP-responsive but **not show a window** to the user. Symptoms:
- `curl http://<ip>:9222/json/version` returns Chrome version normally
- Tabs listed via CDP `/json` exist
- User insists "I don't see the browser"

Fix: relaunch Chrome with explicit `--start-maximized --new-window` and clean lockfiles first. See `references/fresh-account-first-login.md` for the PowerShell script that does this without killing the user's regular browsing Chrome (filters by `chrome-agent-profile` in commandline via `Get-CimInstance Win32_Process`, NOT `tasklist /v` which doesn't expose commandline reliably).

**Cookie extraction flow:**
1. Open new tab in CDP-attached Chrome via `PUT http://<ip>:9222/json/new?<url>`
2. Tell user to log in (skip Google/Apple OAuth — direct password is more reliable; OAuth flows on x.com chain through `accounts.google.com` and `api.x.com/oauth/authenticate` and frequently get stuck on consent screens)
3. After user confirms login complete, list tabs via `GET /json` and verify a tab is at `x.com/home` or similar logged-in URL (NOT still at `/i/flow/login` or stuck at `/oauth/authenticate`)
4. Run extractor — if it returns only `guest_id`/`__cf_bm`/`personalization_id` cookies (no `auth_token`/`ct0`), login didn't commit. Don't pretend success.

**Health check after extract:**
```js
const auth = cookies.find(c => c.name === 'auth_token');
const ct0 = cookies.find(c => c.name === 'ct0');
if (!auth || !ct0) { /* login incomplete, do not declare success */ }
```

The 3 must-have cookies: `auth_token` (session), `ct0` (CSRF), `twid` (user id, format `u%3D<numeric>`). Without all three, downstream API calls will 401.

## Verification
