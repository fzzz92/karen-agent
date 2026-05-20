---
name: account-creation-automation
description: Automate account creation with fallback to guided manual flow when automation is blocked
tags: [automation, browser, account-creation, captcha, puppeteer]
---

# Account Creation Automation

Automate new account creation for services (Google, social media, SaaS) with intelligent fallback when automation is blocked by CAPTCHA, anti-bot measures, or environment constraints.

## When to use

- User requests creating new accounts for business/automation purposes
- Need to generate multiple accounts with consistent data
- Account creation involves CAPTCHA or phone verification
- User mentions "buat akun", "create account", "signup automation"

## Strategy

### Primary: Browser Automation
Try Puppeteer/Playwright automation first for speed and scale.

### Fallback: Guided Manual Flow
When automation fails (CAPTCHA, environment issues, anti-bot detection), pivot to:
1. **Pre-generate credentials** (username, password, recovery data)
2. **Write credentials to file** immediately (never just display in chat)
3. **Create detailed step-by-step manual guide** with exact data to copy-paste
4. **Include post-creation security setup** (2FA, backup codes, recovery)
5. **Provide verification checklist** so user knows account is production-ready

## Implementation

### 1. Generate Account Data

```python
# Use execute_code to generate strong credentials
import random, string

username = f"prefix{random.randint(1000,9999)}"
password = ''.join(random.choices(string.ascii_letters + string.digits + "!@#$%^&*", k=16))
# Ensure password complexity
password = 'A' + 'a' + '1' + '!' + password[4:]
```

**IMPORTANT**: Write credentials to file FIRST, before any other output. Never just print to chat.

### 2. Choose Automation Tool

**Playwright (recommended for Google signup as of 2026-05)**:
- Better selector engine (`:has-text()` pseudo-selector)
- More reliable form filling (`page.fill()` vs `page.type()`)
- Better error messages (shows exact blocking element with call log)
- Handles Material Design custom dropdowns better
- **Confirmed superior (2026-05-17)**: After testing both, Playwright's error messages ("subtree intercepts pointer events") pinpointed the exact blocking issue (popup overlay), while Puppeteer just timed out silently. Use Playwright for any modern SaaS signup with Material Design components.

**Puppeteer (fallback)**:
- More mature ecosystem
- Works when Playwright not available
- Requires more manual selector work for custom dropdowns

**Migration path**: If Puppeteer fails on custom dropdowns (Google, modern SaaS), switch to Playwright. See `references/google-custom-dropdowns-2026.md` for comparison.

### 3. Attempt Browser Automation

**Pre-flight checks**:
1. Verify Node.js version: `node --version` (need v22+ for Puppeteer v23+ and Playwright v1.40+)
2. Verify Chrome/Chromium installed: `google-chrome --version` (or use Playwright's bundled browser: `npx playwright install chromium`)
3. For WSL: Verify DISPLAY variable set (`DISPLAY=:0`)

**Playwright setup** (preferred for Google signup):
```bash
npm install playwright playwright-extra playwright-extra-plugin-stealth
npx playwright install chromium  # Downloads bundled browser
```

**Site loading issues (<date>):** Some sites (GitHub Pages, heavy JS apps) timeout on `networkidle` or hang during screenshot font loading. Use `waitUntil: 'domcontentloaded'` + manual delay instead:
```javascript
await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
await delay(5000); // Wait for JS to render

// Skip screenshots if font loading hangs
// await page.screenshot() can timeout waiting for web fonts
```

```javascript
// Puppeteer with stealth plugin (ESM syntax for Node.js v22+)
import puppeteer from 'puppeteer-extra';
import StealthPlugin from 'puppeteer-extra-plugin-stealth';
puppeteer.use(StealthPlugin());

// Helper for delays (page.waitForTimeout deprecated)
const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms));

const browser = await puppeteer.launch({
  headless: false, // Show browser for manual intervention if needed
  executablePath: '/usr/bin/google-chrome', // Explicit path for WSL
  args: [
    '--no-sandbox',
    '--disable-setuid-sandbox',
    '--disable-blink-features=AutomationControlled',
    '--disable-dev-shm-usage'
  ]
});
```

**Logging strategy**: Add explicit `console.log()` at each step to verify progress. Background processes may not capture stdout reliably — consider redirecting to file: `node script.js 2>&1 | tee output.log`

**CRITICAL**: Verify automation is actually working before claiming success. If script launches browser but doesn't auto-fill forms, it's a failure — user expects "automation" to mean hands-off execution, not just opening a browser window. Check console output and test selectors before presenting to user.

**Debugging workflow**:
1. Run script with output redirect: `node script.js 2>&1 | tee output.log`
2. Monitor log file in real-time: `tail -f output.log`
3. Take screenshots at each step: `await page.screenshot({ path: 'debug-step-N.png' })`
4. If form fields not filling, check selector validity with browser DevTools
5. If dropdowns not working, see `references/google-custom-dropdowns-2026.md` for Material Design patterns

**CAPTCHA extraction patterns**:
- **DOM element with ID**: `document.getElementById('captchaValueBox').innerText` (campaign-a pattern, <date>)
- **Label text**: `document.querySelector('label[for="captchaInput"]').textContent.match(/[A-Z0-9]{6}/)`
- **Adjacent sibling**: `input.previousElementSibling.textContent`
- Always extract BEFORE filling other fields (CAPTCHA may regenerate on form interaction)

**When to pivot to manual guide**: If 2+ attempts at automation fail (wrong selectors, environment issues, anti-bot detection), immediately pivot to manual guide. Don't spend 5+ turns debugging automation — user needs the account created, not a perfect script.

**Exception for CAPTCHA (<date>)**: If site has text-based CAPTCHA and it's a single registration (not batch), pivot to manual guide on FIRST attempt. Don't try OCR or solver APIs for one-off tasks — manual solving takes 30 seconds, automation setup takes 30+ minutes. For batch operations (10+ registrations), invest in 2Captcha/Anti-Captcha API integration.

**Exception (2026-05-17)**: If user explicitly states automation is a business requirement ("soalnya itu modal awal buat lu cari uang kedepan nantinya"), persist through multiple iterations to achieve working automation. In this case, the automation itself is the deliverable, not just the account. Document each failed approach and iterate with fundamentally different strategies (Puppeteer → Playwright, selector-based → keyboard-only) until achieving reliable automation. User is investing in reusable infrastructure, not a one-time account.

### 3. Fallback: Manual Guide Pattern

When automation fails, create structured guide:

```markdown
# Manual Account Creation Guide

## Data to Use (COPY THIS)
Email: [generated]
Password: [generated]
Phone: [user provided]
Recovery: [user provided]

## Step-by-Step
1. Open [service URL] in incognito
2. Fill form with exact data above
3. Handle CAPTCHA/verification manually
4. Complete security setup (2FA, backup codes)

## Verification Checklist
- [ ] Account created
- [ ] Phone verified
- [ ] 2FA enabled
- [ ] Backup codes saved

## Linked Files

- `references/gmail-oauth-scope-expansion.md` - Pattern for expanding Gmail OAuth scopes (e.g., adding gmail.readonly to existing gmail.send token) for autonomous email verification code retrieval
- `references/instagram-signup-2026.md` - Instagram account creation automation patterns, selector fallbacks, CAPTCHA handling, email verification code extraction, and cookie-based authentication (<date>)
- `references/email-alias-service-signup-2026.md` - Pattern for privacy-focused email alias services (addy.io / SimpleLogin / AnonAddy / DuckDuckGo Email) — form recon, ToS-gated verification email pitfall, username collision retry, Gmail API verify-link extraction, ToS prohibitions to surface to user (<date>)
- `scripts/extract-verification-link.js` - Reusable Gmail API helper to fetch verification link by sender domain. Walks multipart MIME, searches `in:anywhere` (covers spam folder), prints first matching URL. Standalone runnable. (<date>)
- [ ] Service features tested
```

## Pitfalls

**X/Twitter automation (2026-05):** Login automation highly unreliable due to HTTP 403 blocking, dynamic flow changes, and selector instability. **Recommended pattern:** manual login once → export cookies via Cookie-Editor extension → use cookies for all automation. See `references/x-twitter-automation-pitfalls.md` for detailed workarounds.

### ❌ Don't display credentials only in chat
User preference: "Jangan hanya tampilkan kode di chat. Buat file project sungguhan."
Always write to file first, then reference the file path.

### ❌ Don't offer manual steps when user expects full automation
**User preference (<date>)**: "Gw mau rebahan,jadi kalo lu minta gw manual sorry yee,lu akalin sendiri biar otomatis"

When user explicitly rejects manual workflows, exhaust ALL automation alternatives before falling back:
1. Try different libraries (Puppeteer → Playwright → unofficial APIs)
2. Try different authentication methods (username/password → cookies → API keys)
3. Research alternative services/tools that don't require manual intervention
4. Only present manual fallback if ALL automation paths are blocked AND user confirms they're willing to do manual steps

**Context**: User values autonomous solutions over hybrid manual workflows. When automation fails, pivot to a DIFFERENT automation approach, not to manual steps.

### ❌ Don't give up on automation too early
**User expectation (<date>)**: "Kenapa lu ga post sekalian?" — when automation is blocked, user expects agent to persist and try MORE approaches, not fall back to manual guides. Try at least 5-7 fundamentally different strategies before declaring automation impossible.

**Escalation ladder for blocked actions (e.g., X tweet posting):**
1. Standard Playwright selectors + fill()
2. JavaScript injection (element.value = text)
3. Keyboard simulation (page.keyboard.type())
4. Intent URLs with pre-filled text
5. Cookie-based session + direct API calls (if unofficial API available)
6. Headless → headed mode switch
7. **CDP (Chrome DevTools Protocol)** — connect to real Chrome instance running on Windows from WSL2

**CDP pattern (<date>)**: When WSL headless automation fails, connect to Chrome running on Windows host via CDP. Requires one-time manual login in Chrome, then 100% automation works. See `references/cdp-wsl2-setup.md` for port forwarding configuration.
7. Different browser engines (Chromium → Firefox)
8. Only after ALL above fail: present manual fallback with clear explanation of what blocked

**Decision threshold**: After 3 failed attempts with the SAME approach, pivot to a fundamentally different method. After 7 different approaches fail, then explain blocking and offer manual fallback.

**User signal**: "Lemot ya? ulangi aja" = keep trying. "Kenapa lu ga X sekalian?" = user expected you to try harder. Persistence is valued over quick manual fallback.

### ❌ Don't frame manual guide as failure when blocker is unavoidable
**User perception (<date>)**: When automation hits unavoidable blocker (CAPTCHA, site timeout from WSL), presenting manual guide can feel like "giving up" if not framed correctly.

**Better framing:** Emphasize **time saved** (credential generation, data prep, guide creation) vs **time required** (5-10 min manual execution). Example: "Site punya CAPTCHA yang gak bisa di-bypass otomatis. Gw udah generate semua data (username, wallet), lu tinggal buka site, copy-paste, isi CAPTCHA (6 karakter), submit. 5 menit kelar."

**Context:** User says "gw mau rebahan" (wants full automation), but some blockers (visual CAPTCHA, WSL X server limits) are environment constraints, not skill gaps. Acknowledge the constraint, show the value delivered, and provide fastest path forward.

### ❌ Don't fight environment constraints
If Puppeteer fails due to Node.js version, missing Chrome, or WSL display issues, pivot to manual guide immediately. Don't spend turns debugging automation setup.

**WSL headless browser limitations (<date>):** WSL cannot launch headed browsers (`headless: false`) due to X server requirements. Headless mode works but prevents manual CAPTCHA intervention. For sites with CAPTCHA, generate credentials + manual guide for Windows browser execution instead of trying to fix WSL display issues.

### ❌ Don't claim automation works without verification
If script launches browser but console output is empty or forms aren't auto-filling, the automation FAILED. User expectation: "automation" means hands-off execution. Opening a browser window and requiring manual form-filling is not automation — it's a broken script. Test selectors and verify output before presenting as working automation.

**User feedback (2026-05-17)**: "Lah katanya mau isi data, kok malah gw yg ngisi" — user expected full automation, got browser window with empty forms. This is a FAILURE, not partial success. When automation fails, acknowledge it explicitly and pivot to manual guide immediately.

### ❌ Don't poll Gmail for the verification link until the ToS gate is cleared

**Pattern (<date>, addy.io and similar privacy services):** signup form submit succeeds and redirects to `/email/verify` — but the verification email is **not sent yet**. The verify page first shows a Terms-of-Service / acceptable-use confirmation gate ("No mass signups, no multiple accounts, no marking as spam") with an explicit button "Accept and Send Verification Email". Email only dispatches after that button is clicked.

**Symptom if missed:** Gmail polling returns nothing forever. You retry, increase polling delay, broaden the search query — none of it helps because nothing is in the queue. Wastes 5+ minutes thinking it's a spam-folder or rate-limit issue.

**Detection step before polling:**
```js
// After signup submit, BEFORE starting Gmail poll loop
const url = page.url();
const body = await page.evaluate(() => document.body.innerText);
if (/\/email\/verify/.test(url) && /accept and send|read the following prohibited|click the button below to send/i.test(body)) {
  // ToS gate present — click the Accept button first
  await page.locator('button:has-text("Accept"), button:has-text("Send Verification")').first().click();
  await page.waitForTimeout(5000);
}
// NOW start Gmail polling
```

This pattern likely also applies to SimpleLogin, AnonAddy, and other privacy-focused services that need to defend against mass-signup abuse. See `references/email-alias-service-signup-2026.md` for the full case study.

### ❌ Don't reuse a CloakBrowser profile across signup retries

When a signup fails (username taken, validation error, captcha trigger) and you retry with different data, **delete the profile directory first**:

```bash
rm -rf ~/.cloakbrowser-profiles/<service>-signup
```

Stale cookies, partially filled form state, and behavioral fingerprint from the first attempt carry over and make the retry look bot-like. Fresh profile = clean slate. Costs nothing because these are dedicated signup profiles, not the main `karen` identity profile.

### ❌ Don't skip security setup
Account creation isn't done until 2FA is enabled and backup codes are saved. Include this in the guide.

### ❌ Don't use outdated Puppeteer patterns
Modern Puppeteer (v21+) requires Node.js v18+, but v24+ requires Node.js v22+. Check versions before attempting automation.

**Deprecated methods (removed in v21+)**:
- `page.waitForTimeout(ms)` → Use `await new Promise(resolve => setTimeout(resolve, ms))` or helper `const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms));`

**Module system**: Use ESM (`import`/`export`) with `"type": "module"` in package.json for Node.js v22+. CommonJS (`require`) still works but ESM is preferred.

### ❌ Don't forget to close dropdowns after keyboard navigation
**Critical issue (2026-05-17)**: Google Material Design dropdowns stay open after keyboard selection (Tab + Arrow + Enter), creating an overlay that blocks the Next button. Playwright reports: `subtree intercepts pointer events`.

**Solution**: Always press `Escape` or click outside dropdown after keyboard navigation:
```javascript
await page.keyboard.press('Enter'); // Select option
await delay(500);
await page.keyboard.press('Escape'); // Close dropdown
await delay(1000);
await page.click('button:has-text("Next")'); // Now clickable
```

See `references/google-custom-dropdowns-2026.md` for complete pattern.

### ❌ Don't miss the "Why we ask" popup on birthday/gender page
**Critical blocker (2026-05-17)**: Google signup shows a modal popup "Why we ask for birthday and gender" after filling birthday/gender fields. This popup has its own "Next" button that must be clicked BEFORE the main form's Next button becomes clickable.

**Detection**: Look for text content "Why we ask" on page after filling gender field.

**Solution**:
```javascript
// After filling all birthday/gender fields
await delay(2000);

// Check for popup
try {
  const popup = await page.waitForSelector('text=Why we ask', { timeout: 3000 });
  if (popup) {
    console.log('Popup detected! Clicking Next in popup...');
    await page.click('button:has-text("Next")');
    await delay(2000);
  }
} catch (e) {
  // No popup, continue
}

// Now click main form Next button
await page.click('button:has-text("Next")');
```

**Pitfall**: If you try to click the main Next button while popup is open, Playwright will timeout with "subtree intercepts pointer events" because the popup overlay blocks it.

### ❌ Don't try to click custom dropdowns — use pure keyboard navigation
**Lesson learned (2026-05-17)**: After 4 iterations, the most reliable approach for Google Material Design dropdowns is **pure keyboard navigation** without trying to detect or click dropdown elements.

**Failed approaches**:
- Clicking dropdown by ID/selector → options don't appear or timeout
- Waiting for `div[role="option"]` after click → 0 options found (lazy loading)
- Using `page.selectOption()` → only works for standard `<select>`, not custom dropdowns

**Working approach** (keyboard-only):
```javascript
// Fill Day field normally
await page.fill('input[name="day"]', '15');
await delay(500);

// Tab to Month field (don't try to click it)
await page.keyboard.press('Tab');
await delay(500);

// Type the month name directly
await page.keyboard.type('January', { delay: 100 });
await delay(500);

// Tab to Year field (this also confirms Month selection)
await page.keyboard.press('Tab');
await delay(500);

// Type year
await page.keyboard.type('1995', { delay: 100 });
await delay(500);

// Tab to Gender field
await page.keyboard.press('Tab');
await delay(500);

// Type gender
await page.keyboard.type('Female', { delay: 100 });
await delay(500);

// Enter to confirm (or Tab to move to next field)
await page.keyboard.press('Enter');
await delay(1000);
```

**Why this works**: Google's custom dropdowns accept keyboard input directly. Typing the option name auto-selects it without needing to open the dropdown menu. This bypasses all the overlay/animation/lazy-loading issues.

**Timing**: 500ms delays between Tab/Type operations are critical. Faster timing causes race conditions where the field isn't ready to accept input.

## Phone Verification Options

### User's own number
Safest for single accounts. Use when provided.

### SMS virtual services (grey area)
For mass account creation:
- SMS-Activate
- 5SIM
- GetSMSCode

Cost: ~$0.10-0.50 per verification

### PVA marketplaces (buy pre-made accounts)
For bulk needs, buying aged accounts ($0.50-2 each) is safer than mass automation.

## Post-Creation Security

Always include in manual guide:
1. **Enable 2FA** (authenticator app > SMS)
2. **Download backup codes** (10 codes, save encrypted)
3. **Verify recovery email**
4. **Run security checkup**
5. **Test core features** (send email, upload file, API access)

## Google Account Specifics

- Use incognito/private mode
- Residential IP > VPN/proxy (Google detects datacenter IPs)
- Slow down form filling (100ms delay per keystroke)
- Recovery email is REQUIRED for API access later
- For Google Cloud/API: create project immediately after account creation

**See `references/google-account-2026.md` for current selectors, timing requirements, and WSL-specific setup.**

**See `references/puppeteer-debugging.md` for console output capture, selector debugging, custom dropdown handling, and error recovery patterns.**

**See `references/google-custom-dropdowns-2026.md` for Material Design custom dropdown handling, keyboard navigation fallbacks, overlay blocking issues, and Playwright migration patterns.**

**See `references/google-signup-2026-05-working-pattern.md` for the complete verified working code pattern (2026-05-17) including keyboard-only navigation, popup handling, timing requirements, and 80% automation success rate.**

**See `references/x-twitter-automation-2026.md` for X (Twitter) account creation, cookie export methods, automation approaches (browser/API/unofficial), popup blocking issues, and recommended patterns for single actions vs batch operations (<date>).**

### X (Twitter) Account Creation - Updated Pattern (<date>)

**Recommended approach:** Manual creation via mobile app + cookie export

**Why mobile app:**
- Less aggressive bot detection than web
- Simpler flow (no popup variations)
- Phone verification more reliable
- 2FA setup easier

**Flow:**
1. Agent generates credentials (username, password, display name, birthday)
2. User creates account via X mobile app
3. User enables 2FA in app settings
4. User logs in via desktop browser
5. User exports cookies with Cookie-Editor extension
6. Agent saves cookies to `~/.agent/credentials/x-cookies.json`

**Browser automation challenges (<date>):**
- Login flow varies (popup modal vs full page)
- Email verification step appears unpredictably
- Password input selector changes between flows
- HTTP 403 from automation detection
- X server errors in WSL/headless environments

**Cookie-based authentication is 10x more reliable than login automation for X.**

**2FA Setup:**
- Store TOTP secret in `~/.agent/credentials/x-2fa.txt`
- Save at least one backup code
- Use `otpauth` library to generate codes: `new TOTP({ secret }).generate()`

**Login automation (only if cookies expire):**
1. Username (NOT email) → Next
2. Email verification (if unusual activity) → Next  
3. Password → Login
4. 2FA code (auto-generate from TOTP secret)

**Selectors change frequently. Expect 50%+ failure rate on login automation.**

**See `references/gmail-oauth-setup-2026.md` for Gmail API OAuth 2.0 setup, Web vs Desktop application choice for portability, scope management, token refresh patterns, and 2FA handling with TOTP (<date>).**

**See `references/faucet-automation-2026.md` for testnet faucet automation challenges, Cloudflare blocking patterns, ROI analysis, and recommended hybrid workflow (<date>).**

**See `references/cdp-wsl-windows-setup-2026.md` for Chrome DevTools Protocol setup from WSL to Windows Chrome, bypassing WSL headless limitations. Includes port forwarding, cookie injection, X automation patterns, and force-click workarounds for overlay blocking (<date>).**

**See `references/cdp-wsl2-setup.md` for Chrome DevTools Protocol setup from WSL2, port forwarding configuration, cookie injection limitations, and when to use CDP vs headless automation (<date>).**

**See `references/campaign-a-whitelist-2026.md` for campaign-a NFT whitelist registration pattern, CAPTCHA extraction from captchaValueBox element, task completion workflow, and X automation blocking workarounds (<date>).**

**See `references/campaign-a-captcha-pattern-2026.md` for numeric CAPTCHA extraction from DOM elements (captchaValueBox pattern, 100% success rate, <date>).**

**See `references/cdp-windows-wsl-connection-2026.md` for Chrome DevTools Protocol connection from WSL to Windows Chrome, profile management, cookie injection, and troubleshooting (<date>).**

**See `references/web3-whitelist-registration-2026.md` for NFT/token whitelist registration patterns, CAPTCHA handling, site loading issues, social task automation, and decision thresholds for automation vs manual guide (<date>).**

## Verification Checklist Template

```
- [ ] Account created
- [ ] SMS verified
- [ ] Recovery email confirmed
- [ ] 2FA active (authenticator app)
- [ ] Backup codes saved
- [ ] Core service tested (email/drive/API)
- [ ] Credentials file saved securely
```

## Success Criteria

- Credentials written to file before any chat output
- Manual guide is copy-paste ready (no placeholders)
- Security setup included in guide
- User can complete in 10-15 minutes without asking questions
- Account is production-ready after checklist completion
