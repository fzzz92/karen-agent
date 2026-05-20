---
name: cloakbrowser-stealth-automation
description: Browser automation via CloakBrowser stealth Chromium for tasks that need to bypass Cloudflare Turnstile, FingerprintJS, reCAPTCHA v3, and BrowserScan. Native WSL alternative to CDP→Windows-Chrome when the workflow needs anti-bot stealth without depending on a Windows browser process. Covers install, identity-based profile convention, cookie injection from Chrome dumps, API differences from Playwright, and diagnostic patterns.
---

# CloakBrowser Stealth Automation

Use this when the target site has anti-bot protection that vanilla Playwright/Puppeteer trips, but a CDP→Windows-Chrome bridge is overkill or unavailable. CloakBrowser is a Playwright-compatible stealth Chromium fork — same API surface, fingerprint/UA/webdriver/plugins all spoofed at the binary level (not via CDP emulation that detection scripts can sniff).

When NOT to use: simple scraping with no bot detection (vanilla Playwright is lighter), or workflows that require an already-logged-in Windows browser session (use the CDP skill instead).

## Install layout (this user)

- Library: `~/cloakbrowser/` (npm-installed `cloakbrowser` v0.3.x in `node_modules/`)
- Workspace for converted scripts: `~/airdrop-cloak/`
- `~/airdrop-cloak/node_modules` is a SYMLINK to `~/cloakbrowser/node_modules` — do not `npm install` again, it duplicates the 200MB stealth Chromium.
- Stealth Chromium binary auto-downloads to `~/.cloakbrowser/chromium-<ver>/` on first run (~206MB, one-time).
- `package.json` MUST have `"type": "module"` — CloakBrowser is ESM-only.

## Profile convention — IDENTITY-BASED, never per-site

This is a user-enforced convention. Mirror the CDP `chrome-agent-profile` pattern: ONE profile = ONE identity = all sites share state.

```
~/.cloakbrowser-profiles/
├── karen/   ← default identity (X login, wallet, all airdrop site cookies)
├── alice/   ← second identity for multi-account farming
└── test/    ← throwaway
```

DO NOT create `~/.cloakbrowser-profiles/campaign-b/`, `~/.cloakbrowser-profiles/galxe/`, etc. The user explicitly corrected this — per-site profiles fragment login state and break the "log in once, run any airdrop script" workflow.

Scripts read profile from env: `process.env.CLOAK_PROFILE || 'karen'`. Default is `karen`.

```js
import os from 'os';
import path from 'path';
const PROFILE_NAME = process.env.CLOAK_PROFILE || 'karen';
const PROFILE_PATH = path.join(os.homedir(), '.cloakbrowser-profiles', PROFILE_NAME);
```

## API differences from Playwright (PITFALL)

`launchPersistentContext` does NOT take `userDataDir` as a positional first argument like Playwright. It takes a single options object with `userDataDir` as a field:

```js
// ❌ WRONG — Playwright signature, throws "path argument must be of type string"
await launchPersistentContext(PROFILE_PATH, { headless: true });

// ✅ RIGHT — CloakBrowser signature
await launchPersistentContext({
  userDataDir: PROFILE_PATH,
  headless: true,
  humanize: true,            // human-like mouse/keyboard timing
  timezone: 'Asia/Jakarta',  // applied via --fingerprint-timezone, not CDP emulation
  locale: 'en-US',           // applied via --lang
});
```

`launch()` follows the same pattern (options object only). The non-persistent version is `launch({ headless, humanize, ... })`.

Everything downstream (`page.goto`, `page.fill`, `page.click`, `page.evaluate`, `context.addCookies`, `context.cookies()`) is identical to Playwright because CloakBrowser delegates to `playwright-core` under the hood.

## Cookie injection from Chrome export

Chrome cookie dumps (EditThisCookie, custom export script) need normalization before `context.addCookies()`. Field mapping:

| Chrome export | Playwright field | Notes |
|---|---|---|
| `expirationDate` (float seconds) | `expires` (int seconds) | `Math.floor(expirationDate)` |
| `sameSite: "no_restriction"` | `sameSite: "None"` | also map `"lax"`→`"Lax"`, `"strict"`→`"Strict"` |
| `hostOnly`, `session`, `storeId` | drop | Playwright rejects unknown fields |
| `domain` | `domain` | keep leading dot (`.x.com`) |

The user's X cookie file at `~/.agent/credentials/x-cookies.json` is wrapped: `{ username, exportedAt, cookies: [...] }`. Always check both shapes:

```js
const raw = JSON.parse(fs.readFileSync(COOKIE_PATH, 'utf8'));
const list = raw.cookies || raw;  // handle both wrapped and flat formats
```

Expired cookies are silently dropped by Playwright. After `addCookies`, call `context.cookies()` and compare counts — if N injected ≠ N stored, some expired and you should refresh the dump.

See `references/x-login-cookie-injection.md` for the full template + diagnostic pattern.

## Diagnostic pattern: cookies look valid but auth fails

Symptom: navigate to authed page → redirected to login wall, even though cookies have `expirationDate` years in the future and stealth checks all pass (webdriver=false, UA clean, plugins>0, etc).

Don't blame the stealth or fingerprint first. Hit a server-side auth endpoint directly to separate "session invalid" from "client-side detection":

```js
const apiResp = await page.request.get('https://api.x.com/1.1/account/settings.json', {
  headers: {
    'authorization': 'Bearer <public-x-bearer-token>',
    'x-csrf-token': cookies.find(c => c.name === 'ct0')?.value || '',
    'x-twitter-active-user': 'yes',
    'x-twitter-auth-type': 'OAuth2Session',
  }
});
```

- `200` = session valid, the page-render issue is something else (timing, navigation, selector)
- `401 + code: 32 "Could not authenticate you"` = server rejected the cookies. Refresh the dump from a known-logged-in source (CDP profile, browser extension export). Future expirationDate ≠ valid session — X rotates.
- `403` = session valid but action-blocked (rate limit, suspicious activity)

The same shape works for other sites: pick the most identity-tight authed JSON endpoint and hit it before debugging the UI.

## Stealth verification

Quick sanity check that fingerprint spoofing is active:

```js
const stealth = await page.evaluate(() => ({
  webdriver: navigator.webdriver,         // must be false
  plugins: navigator.plugins.length,      // must be > 0
  ua: navigator.userAgent,                // must NOT contain "Headless"
  languages: navigator.languages,         // should reflect locale
}));
```

A canonical external check is `https://bot.sannysoft.com` — every row should be green.

## Converting Playwright/Puppeteer scripts

Replace import + launch call only. Selectors, navigation, evaluate code stay identical.

```js
// Before
import { chromium } from 'playwright';
const browser = await chromium.launch({ headless: true, args: [...] });
const context = await browser.newContext({ userAgent: '...', viewport: {...} });

// After (no profile)
import { launch } from 'cloakbrowser';
const browser = await launch({ headless: true, humanize: true });
// userAgent + viewport + fingerprint handled automatically — DO NOT pass them.

// After (with persistent identity)
import { launchPersistentContext } from 'cloakbrowser';
const context = await launchPersistentContext({
  userDataDir: path.join(os.homedir(), '.cloakbrowser-profiles', process.env.CLOAK_PROFILE || 'karen'),
  headless: false,
  humanize: true,
});
```

DO NOT pass `userAgent`, `viewport`, `--no-sandbox`, anti-detect args, etc — CloakBrowser sets fingerprint via binary flags (`--fingerprint-*`, `--lang`), and overriding via Playwright context options uses CDP emulation which detection scripts CAN see. Trust the defaults.

## Behavioral fingerprinting — humanize is NOT enough on login flows

`humanize: true` covers mouse movement and gives realistic delays on Playwright's high-level helpers, but it doesn't change the fact that `page.fill()` writes value via JS without emitting `keydown`/`keypress`/`keyup`, and that `locator.click()` on a submit button is detectable as a synthetic event source. Cloudflare-protected login flows (X is the canonical example) layer behavioral detection on top of static fingerprint, and they fail SILENTLY — form resets to step 1 with no error, no captcha, no toast. Logs show the click succeeded, the form just wasn't accepted.

Symptom: username typed, "Next" clicked, page reloads back to step 1 with empty input field. The bounce is the tell.

The patterns that get flagged, in order of severity:

1. `page.fill(selector, value)` — instant value set, no keystroke event sequence
2. `locator(button).click()` to advance forms — synthetic click event
3. Constant inter-keystroke delays (zero variance — humans never type at exactly 50ms)
4. Zero focus-to-first-keystroke gap (humans take 200-1000ms before the first character)

Working pattern: `page.keyboard.type(ch)` per character with random delay 80-220ms, plus `page.keyboard.press('Enter')` to advance instead of clicking buttons:

```js
async function humanType(page, text) {
  for (const ch of text) {
    await page.keyboard.type(ch);
    await delay(80 + Math.random() * 140);
  }
}

await field.click();
await delay(800 + Math.random() * 400);   // pre-type pause
await humanType(page, value);
await delay(1200 + Math.random() * 800);  // pre-advance pause
await page.keyboard.press('Enter');         // not button click
```

This applies to ANY login flow with anti-bot detection, not just X. If a form silently resets after submit, suspect this before suspecting selector breakage.

See `references/x-fresh-login-humanized.md` for the full X login script template (username + email-verify step + password + TOTP) and the debug-shot harness for diagnosing future breakage.

## Pitfalls

- **`humanize: true` slows everything down** — clicks have realistic delay, mouse moves in arcs. Budget extra timeout on `page.click` / `page.fill`. Worth it for anti-bot but overkill for friendly endpoints.
- **`humanize: true` does NOT make `page.fill` look like typing.** It only affects mouse paths and high-level helpers' built-in delays. For login flows that bounce, see the behavioral-fingerprinting section above.
- **First run downloads 206MB Chromium**. Don't run inside a test timeout shorter than 3 minutes the first time.
- **Per-site profiles will be silently created** if you pass an unknown path to `userDataDir`. There's no "profile not found" error. This is why the identity convention has to be enforced at the script level — the lib won't catch the mistake.
- **Cookies with past `expirationDate` are dropped silently** during `addCookies`. Always diff `cookies.length` before vs `(await context.cookies()).length` after.
- **`networkidle` on x.com/home often times out** even with valid session because of long-poll connections. Use `domcontentloaded` + a short manual `delay(5000)` instead.
- **Don't `npm install cloakbrowser` in every workspace**. Symlink `node_modules` to `~/cloakbrowser/node_modules`. Each install pulls a separate 206MB Chromium. (Caveat: ESM resolution sometimes refuses to follow a symlinked `node_modules` and throws `ERR_MODULE_NOT_FOUND` for `cloakbrowser`. If that happens, drop the symlink and `npm install cloakbrowser otplib@12 --save` directly in the workspace — the duplicated cache is annoying but ESM doesn't always cooperate.)
- **otplib v13 breaks 2FA for short secrets.** v13 removed the `authenticator` named export, made `generate` async with an options-object signature, AND enforces `MIN_SECRET_BYTES = 16` (decoded), throwing `SecretTooShortError` for shorter base32 secrets. X's 16-char base32 TOTP secret decodes to 10 bytes and gets rejected. Pin to `otplib@12` (`npm install otplib@12 --save`) for the simple `authenticator.generate(secret)` API. The script in `references/x-fresh-login-humanized.md` assumes v12.

## Existing converted scripts (this user)

`~/airdrop-cloak/`:
- `campaign-a-cloak.js` — campaign-a registration, headless, CAPTCHA pattern matching
- `campaign-b-cloak.js` — campaign-b GTD whitelist, headed, persistent profile
- `galxe-quest-cloak.js` — universal Galxe-style quest runner, takes URL as arg
- `x-fresh-login.js` — humanized X login with TOTP, dumps fresh cookies to `~/.agent/credentials/x-cookies.json` (use when cookies bounce 401)
- `test-x-login.js` — X cookie injection + identity verification template
- `x-debug.js` — deep diagnostic for failed cookie auth

When adding a new airdrop script, copy the closest existing one and modify — same profile convention, same import shape.

## Linked references

- `references/x-login-cookie-injection.md` — cookie format conversion, expiry diagnostic, server-side auth probe
- `references/x-fresh-login-humanized.md` — full fresh-login script template, TOTP via otplib v12, debug-shot harness

## Related skills

- `airdrop-waitlist-automation` — the workflow layer that sits on top. When the task is "submit a campaign waitlist" (follow-on-X + post-tweet + fill-form), use that skill's templates and pitfalls — it already encodes the recon-first / honeypot-skip / tweet-variant / tracker-update pattern. This skill is the browser/stealth foundation.
- `wsl-cdp-browser-automation` — opposite paradigm. Use CDP when you need a real Windows Chrome session (e.g. wallet extensions installed, manual login retained across reboots). Use CloakBrowser when you need stealth + native WSL + scriptable identity profiles.
- `credential-management` — cookies/secrets used by these scripts live under `~/.agent/credentials/`.
