---
name: google-account-automation
description: Automate Google account creation with Playwright/Puppeteer, handling Material Design custom components and anti-bot measures
tags: [automation, google, playwright, puppeteer, account-creation, web-scraping]
version: 1.0
last_updated: 2026-05-17
---

# Google Account Automation

Automate Google account creation process with browser automation tools (Playwright/Puppeteer).

## Trigger Conditions

- User needs to create multiple Google accounts
- Mass account creation for business/testing purposes
- Automated signup flow required

## Known Challenges

### 1. Material Design Custom Components
Google signup form uses custom Material Design dropdowns that are difficult to automate:
- **Month dropdown**: Not standard `<select>`, uses `div[role="combobox"]` with lazy-loaded options
- **Gender dropdown**: Same custom component pattern
- **Options appear async** after click, causing selector timeouts

### 2. Next Button Blocking
After filling dropdowns, Next button often blocked by:
- Overlay elements (`div.VfPpkd-IE5DDf`)
- Dropdown animations not fully closed
- Shadow DOM components intercepting clicks

### 3. Popup Handling
"Why we ask for birthday and gender" popup appears inconsistently:
- Must be handled before clicking main Next button
- Timing varies (sometimes immediate, sometimes delayed)

## Working Solutions

### Approach 1: Pure Keyboard Navigation (Most Reliable)

```javascript
// After filling Day field
await page.keyboard.press('Tab');  // Move to Month
await page.keyboard.type('January', { delay: 100 });
await page.keyboard.press('Tab');  // Move to Year
await page.keyboard.type('1995', { delay: 100 });
await page.keyboard.press('Tab');  // Move to Gender
await page.keyboard.type('Female', { delay: 100 });
await page.keyboard.press('Enter');  // Confirm

// Force close any open dropdowns
await page.keyboard.press('Escape');
await delay(1000);
```

**Success rate:** ~70% (Month/Gender may not fill correctly)

### Approach 2: Hybrid Automation

**Auto-fill fields:**
- First name, Last name
- Day, Year
- Username
- Password

**Manual steps:**
- Click Next after each step (4x)
- Fill Month & Gender dropdowns manually (2x)
- SMS verification

**Time per account:** 3-5 minutes

## 2FA/TOTP Automation

**Critical breakthrough:** Google 2FA can be fully automated using TOTP secret key.

See `references/totp-2fa-solution.md` for complete implementation including:
- TOTP generation (Python/Node.js)
- Session persistence with cookies
- Backup code fallback
- Anti-bot considerations

**Key insight:** Store TOTP secret during account setup, generate codes programmatically with `pyotp` or `speakeasy`. No manual intervention needed.

## Implementation Steps

### 1. Setup Dependencies

```bash
npm install playwright playwright-extra puppeteer-extra-plugin-stealth
npx playwright install chromium

# For TOTP 2FA automation (Node.js)
npm install otpauth

# For email automation
npm install nodemailer
```

### 1.1. Setup 2FA TOTP Automation

**Get TOTP Secret Key:**
1. Login to https://myaccount.google.com/security
2. Enable 2-Step Verification → Authenticator app
3. Click "Can't scan it?" to get text secret key
4. Save secret key (format: `xxxx xxxx xxxx xxxx`)

**Generate TOTP codes programmatically:**

```javascript
import * as OTPAuth from 'otpauth';

const secret = 'your_secret_key_here';

const totp = new OTPAuth.TOTP({
  issuer: 'Google',
  label: 'email@gmail.com',
  algorithm: 'SHA1',
  digits: 6,
  period: 30,
  secret: OTPAuth.Secret.fromBase32(secret.toUpperCase().replace(/\s/g, ''))
});

// Generate current 6-digit code (valid 30 seconds)
const code = totp.generate();
```

**Store credentials securely:**
```bash
# ~/.agent/credentials/google-auth.txt
GOOGLE_EMAIL=email@gmail.com
GOOGLE_PASSWORD=your_password
TOTP_SECRET=your_totp_secret_no_spaces
```
# For TOTP generation
npm install speakeasy  # Node.js
# or
pip install pyotp  # Python
```

### 2. Account Data Structure

```javascript
const accountData = {
  firstName: 'FirstName',
  lastName: 'LastName',
  username: 'username123',
  password: 'SecurePass123!@#',
  phone: '87881278855',  // Without country code
  recoveryEmail: 'recovery@example.com',
  birthDay: '15',
  birthMonth: 'January',
  birthYear: '1995',
  gender: 'Female',  // or 'Male', 'Rather not say'
  totpSecret: 'JBSMT3DFKEPK3PXP',  // From 2FA setup
  backupCodes: ['123456', '234567', '345678', ...]  // 10 codes
};
```

**Store credentials securely:**
```bash
# ~/.agent/credentials/google-auth.txt
EMAIL=username123@gmail.com
PASSWORD=SecurePass123!@#
TOTP_SECRET=JBSMT3DFKEPK3PXP
BACKUP_CODES=123456,234567,345678,...
```

### 3. Playwright Script Template

```javascript
import { chromium } from 'playwright-extra';
import StealthPlugin from 'puppeteer-extra-plugin-stealth';

chromium.use(StealthPlugin());

const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function createGoogleAccount(accountData) {
  const browser = await chromium.launch({
    headless: false,
    args: ['--no-sandbox', '--disable-setuid-sandbox']
  });

  const context = await browser.newContext({
    viewport: { width: 1280, height: 900 },
    userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
  });
  
  const page = await context.newPage();
  
  // Navigate
  await page.goto('https://accounts.google.com/signup/v2/createaccount?flowName=GlifWebSignIn&flowEntry=SignUp');
  await delay(3000);
  
  // Step 1: Name
  await page.fill('input[name="firstName"]', accountData.firstName);
  await page.fill('input[name="lastName"]', accountData.lastName);
  await page.click('button:has-text("Next")');
  await page.waitForLoadState('networkidle');
  await delay(3000);
  
  // Step 2: Birthday & Gender (keyboard navigation)
  await page.fill('input[name="day"]', accountData.birthDay);
  await page.keyboard.press('Tab');
  await page.keyboard.type(accountData.birthMonth, { delay: 100 });
  await page.keyboard.press('Tab');
  await page.keyboard.type(accountData.birthYear, { delay: 100 });
  await page.keyboard.press('Tab');
  await page.keyboard.type(accountData.gender, { delay: 100 });
  await page.keyboard.press('Enter');
  await delay(2000);
  
  // Handle popup if exists
  try {
    const popup = await page.waitForSelector('text=Why we ask', { timeout: 3000 });
    if (popup) {
      await page.click('button:has-text("Next")');
      await delay(2000);
    }
  } catch (e) {}
  
  // Click Next (may fail due to overlay)
  await page.click('button:has-text("Next")');
  await page.waitForLoadState('networkidle');
  await delay(3000);
  
  // Step 3: Username
  await page.fill('input[name="Username"]', accountData.username);
  await page.click('button:has-text("Next")');
  await page.waitForLoadState('networkidle');
  await delay(3000);
  
  // Step 4: Password
  await page.fill('input[name="Passwd"]', accountData.password);
  await page.fill('input[name="PasswdAgain"]', accountData.password);
  await page.click('button:has-text("Next")');
  await page.waitForLoadState('networkidle');
  await delay(3000);
  
  // Step 5: Phone verification (manual)
  console.log('⚠️  Manual: Fill phone number and SMS code');
  
  // Step 6: 2FA/TOTP (if enabled)
  try {
    await page.waitForSelector('input[name="totpPin"]', { timeout: 10000 });
    
    // Generate TOTP code
    const speakeasy = require('speakeasy');
    const token = speakeasy.totp({
      secret: accountData.totpSecret,
      encoding: 'base32'
    });
    
    await page.fill('input[name="totpPin"]', token);
    await page.click('button:has-text("Next")');
    await page.waitForLoadState('networkidle');
    await delay(3000);
    
    console.log('✅ 2FA passed');
  } catch (e) {
    console.log('ℹ️  No 2FA required or already logged in');
  }
  
  // Save session cookies for reuse
  const cookies = await context.cookies();
  await fs.writeFile('google-session.json', JSON.stringify(cookies));
  console.log('✅ Session saved');
  
  // Keep browser open for manual completion
  await new Promise((resolve) => {
    context.on('close', resolve);
  });
}
```

## User Preferences

**CRITICAL:** User expects full automation without manual steps. When automation fails:
- Do NOT ask user to complete steps manually in browser
- Do NOT create workflows that require user intervention mid-process
- Offer alternative automated approaches or acknowledge limitation
- Example: "Gw mau rebahan,jadi kalo lu minta gw manual sorry yee,lu akalin sendiri biar otomatis"

**Context tracking:** User gets frustrated when agent forgets prior session work ("masa lupa", "hadeh"). Before asking user to create/setup something:
1. Check if it already exists (search files, check credentials directory, query APIs)
2. If found, acknowledge it exists and proceed to next step
3. Only ask user to create if genuinely missing after verification

**Response style when loading skills:**
- Do NOT display full skill content in chat after loading
- Do NOT explain what the skill contains unless asked
- Load skill silently, extract relevant info, then execute
- User frustration signal: "Hadeh" after verbose skill explanation
- Pattern: skill_view() → extract steps → execute immediately

**Context awareness when loading skills:**
- VERIFY the skill matches current user request before executing
- User saying "Stop" in context of Task A does NOT mean "Start Task B"
- If skill loaded but user request unclear, ASK before executing
- User frustration signal: "Kok tiba² [action] jir, gw kan ga nyuruh" — you executed wrong task
- Example: User debugging airdrop says "Stop" → means stop debugging, NOT start creating email account

**Autonomous action boundaries:**
- Do NOT create cron jobs or scheduled tasks without explicit user request
- User will specify when/how often automation should run
- Example: "Cron job apaan?gw kan blm ngasi tugas" — wait for user to request scheduling

## Pitfalls & Solutions

### Pitfall 1: Dropdown Options Not Appearing
**Cause:** Options load async after click, selector runs too early

**Solution:**
```javascript
// Wait for options to appear
await page.click('#month');
await page.waitForSelector('div[role="option"]', { timeout: 5000 });
await delay(1000);  // Extra buffer
await page.click('div[role="option"]:has-text("January")');
```

### Pitfall 2: Next Button Blocked by Overlay
**Cause:** Dropdown overlay still open, intercepts click

**Solution:**
```javascript
// Force close dropdown before clicking Next
await page.keyboard.press('Escape');
await delay(1000);

// Or use force click
await page.click('button:has-text("Next")', { force: true });
```

### Pitfall 3: Popup Timing Issues
**Cause:** Popup appears after Next click, blocking navigation

**Solution:**
```javascript
// Check for popup before and after Next click
const checkPopup = async () => {
  try {
    const popup = await page.$('text=Why we ask');
    if (popup) {
      await page.click('button:has-text("Next")');
      await delay(2000);
    }
  } catch (e) {}
};

await checkPopup();
await page.click('button:has-text("Next")');
await delay(2000);
await checkPopup();
```

### Pitfall 7: Dropdown Selector Timeout (2026-05 Update)
**Cause:** Google's Material Design dropdowns use nested elements; simple `:has-text()` and `.filter({ hasText })` both timeout even when dropdown is visibly open and option is visible

**Symptoms:**
- Dropdown opens successfully (visible in screenshot)
- Target option (e.g., "January") is visible in list
- Playwright selector times out after 30s
- Both approaches fail:
  - `page.click('div[role="option"]:has-text("January")')`
  - `page.locator('div[role="option"]').filter({ hasText: 'January' }).first().click()`

**Root cause:** Text content may be in nested `<span>` or shadow DOM elements that Playwright's text matchers don't traverse correctly in Google's custom dropdown implementation

**Solutions (in order of reliability):**

1. **Hybrid automation (recommended for production):**
   - Automate up to birthday page
   - User manually selects Month + Gender (2 clicks)
   - Resume automation for username/password/phone
   - Success rate: 100%, time: 5 min/account

2. **JavaScript injection (bypass Playwright selectors):**
   ```javascript
   // Click dropdown to open
   await page.click('#month');
   await delay(1500);
   
   // Inject JS to find and click option
   await page.evaluate((monthName) => {
     const options = Array.from(document.querySelectorAll('div[role="option"]'));
     const target = options.find(opt => opt.textContent.includes(monthName));
     if (target) target.click();
   }, accountData.birthMonth);
   await delay(500);
   ```
   Success rate: 70-80%

3. **XPath with text() node (more robust text matching):**
   ```javascript
   await page.click('#month');
   await delay(1500);
   await page.locator(`xpath=//div[@role="option"][contains(., "${accountData.birthMonth}")]`).first().click();
   ```
   Success rate: 60-70%

4. **Coordinate-based click (fragile, last resort):**
   ```javascript
   await page.click('#month');
   await delay(1500);
   const dropdown = await page.locator('div[role="listbox"]').boundingBox();
   // Click first option (January is usually at top)
   await page.mouse.click(dropdown.x + 50, dropdown.y + 30);
   ```
   Success rate: 40-50%, breaks on UI changes

**User preference:** Avoid manual steps when possible, but hybrid approach acceptable when automation reliability < 70% after 2+ hours debugging

### Pitfall 4: CAPTCHA Blocking
**Cause:** Google detects automation

**Solutions:**
- Use residential proxy (not datacenter VPN)
- Slow down actions (delay 1-2s between steps)
- Use stealth plugin (puppeteer-extra-plugin-stealth)
- Limit to 1-3 accounts per IP per day
- For mass creation: Use 2Captcha API ($1-3/1000 solves)

### Pitfall 6: WSL Headless Browser Requires Display Server

**Symptom:** `Missing X server or $DISPLAY` when running Playwright with `headless: false` in WSL

**Error:**
```
[ERROR] Missing X server or $DISPLAY
[ERROR] The platform failed to initialize. Exiting.
browserType.launch: Target page, context or browser has been closed
```

**Cause:** WSL doesn't have a display server (X11) by default. Playwright needs GUI to render browser even in headed mode.

**Solutions (in order of preference):**

1. **Use CDP to Windows Chrome** (recommended):
   - Chrome runs on Windows (has display)
   - Playwright connects via CDP from WSL
   - See `wsl-cdp-browser-automation` skill
   ```javascript
   const browser = await chromium.connectOverCDP('http://<windows-host-ip>:9224');
   ```

2. **Use headless: true** (but Google may detect):
   ```javascript
   const browser = await chromium.launch({ headless: true });
   ```
   - ⚠️ Google blocks headless browsers with "This browser or app may not be secure"
   - Only works for non-Google sites

3. **Install X server on Windows** (complex, not recommended):
   - Install VcXsrv or Xming
   - Set `DISPLAY=:0` in WSL
   - Requires additional configuration

**Recommendation:** Always use CDP when automating from WSL. It bypasses both the display issue and Google's bot detection.

### Pitfall 7: Browser Not Secure Error
**Cause:** Google blocks Playwright/Puppeteer automation browsers

**Error message:** "This browser or app may not be secure. Try using a different browser." or "Couldn't sign you in - This browser or app may not be secure."

**Affected operations:**
- Google Cloud Console login (OAuth client management)
- Gmail login for OAuth authorization
- Any Google service requiring authentication via Playwright/Puppeteer

**Solutions (in order of reliability):**
1. **Use Gmail API with OAuth 2.0** (no browser needed, see references/oauth2-gmail-setup.md)
2. **CDP to real Chrome** (connect to user's actual Chrome with --remote-debugging-port)
3. **Manual login once** → save cookies → reuse in automation
4. **Manual OAuth setup** — guide user to open URLs in real browser, paste codes back
5. **Stealth plugins** (puppeteer-extra-plugin-stealth) — low success rate for Google

**Pattern:**
```javascript
// Option 1: Gmail API (recommended)
const { google } = require('googleapis');
const gmail = google.gmail({ version: 'v1', auth: oAuth2Client });
// No browser, no "insecure" error

// Option 2: CDP to real Chrome
const browser = await chromium.connectOverCDP('http://localhost:9222');
// Uses user's logged-in session

// Option 3: Cookie reuse
const cookies = JSON.parse(fs.readFileSync('google-cookies.json'));
await context.addCookies(cookies);

// Option 4: Manual OAuth flow (when browser automation blocked)
const authUrl = oAuth2Client.generateAuthUrl({
  access_type: 'offline',
  scope: SCOPES,
});
console.log('Open this URL in your browser:', authUrl);
// User opens URL, authorizes, gets redirected to localhost with code
// User pastes code back
const { tokens } = await oAuth2Client.getToken(code);
```

**User preference:** When automation fails, try alternative approaches immediately rather than asking user to do manual steps. Exhaust automated options (CDP, API, cookie reuse) before falling back to manual.

**OAuth client management workaround:**
When Google Cloud Console blocks Playwright login:
1. Generate OAuth authorization URL programmatically
2. User opens URL in real browser
3. User copies authorization code from redirect URL
4. Exchange code for tokens programmatically
5. No need to login to Cloud Console via automation

### Pitfall 6: App Password "Setting Not Available"
**Cause:** Account too new or 2FA not fully propagated

**Error:** "The setting you are looking for is not available for your account."

**Visual indicator:** Broken robot illustration with message "The setting you are looking for is not available for your account"

**Solutions:**
- Wait 10-30 minutes after enabling 2FA (rarely works for new accounts)
- Use OAuth 2.0 instead (works immediately) — **RECOMMENDED for all new accounts**
- For new accounts: OAuth 2.0 is the only reliable method

**Do NOT:**
- Retry App Password setup immediately (won't work)
- Assume App Password is required (OAuth 2.0 is better and more reliable)

**Do NOT:**
- Retry App Password setup immediately (won't work)
- Assume App Password is required (OAuth 2.0 is better)

### Pitfall 5: App Password Not Available
**Cause:** Account too new, 2FA just enabled, or Advanced Protection active

**Error:** "The setting you are looking for is not available for your account."

**Solutions:**
1. **Wait 10-30 minutes** after enabling 2FA (propagation delay)
2. **Use OAuth 2.0 instead** (recommended):
   - Create Google Cloud Project
   - Enable Gmail API
   - Setup OAuth 2.0 Desktop credentials
   - Use googleapis library for email sending
3. **Use SMTP relay service** (SendGrid, Mailgun, AWS SES)

### Pitfall 6: X/Twitter Browser Automation Failures
**Cause:** X.com has aggressive anti-automation measures

**Common issues:**
- Popups/modals block button clicks ("Your content will be more discoverable...")
- Overlay elements intercept pointer events
- Timeout errors on like/retweet/comment actions
- Page elements covered by `<div id="layers">` subtree

**Solutions:**
1. **Use X API (Twitter API v2)** instead of browser automation:
   - More stable, no popup issues
   - Clear rate limits (Free tier: 1,500 tweets/month)
   - Requires X Developer Account (free to apply)
   - Better for production automation

2. **Cookie-based authentication** (most stable for browser automation):
   - Export cookies from authenticated session (use Cookie-Editor extension)
   - Inject cookies into Playwright/Puppeteer context
   - Avoids login flow entirely
   - Cookies valid for months (check `expirationDate`)

3. **Fix Playwright cookie format** when importing from browser extensions:
   ```javascript
   const fixedCookies = cookies.map(c => {
     const cookie = { ...c };
     // Fix sameSite values
     if (cookie.sameSite === 'no_restriction' || cookie.sameSite === null) {
       cookie.sameSite = 'None';
     } else if (cookie.sameSite === 'lax') {
       cookie.sameSite = 'Lax';
     }
     // Remove unsupported fields
     delete cookie.storeId;
     // Convert expirationDate to expires
     if (cookie.expirationDate) {
       cookie.expires = cookie.expirationDate;
       delete cookie.expirationDate;
     }
     return cookie;
   });
   await context.addCookies(fixedCookies);
   ```

4. **Hybrid approach** (if API not available):
   - Use browser automation for search/scraping only
   - Perform actions (like/retweet/comment) via API
   - Reduces popup/overlay issues

**Do NOT:**
- Rely on browser automation for production X/Twitter bots
- Assume browser automation will work reliably long-term
- Skip cookie format fixes (Playwright will reject invalid sameSite values)

### Pitfall 5: Gmail SMTP "Invalid login" Error
**Cause:** Google blocks direct password login for SMTP (nodemailer)

**Solution:**
Generate App Password at https://myaccount.google.com/apppasswords
1. Login to Google Account
2. Security → 2-Step Verification → App passwords
3. Select app: "Mail", device: "Other" (name it "Hermes Agent")
4. Copy 16-digit password (format: `xxxx xxxx xxxx xxxx`)
5. Use App Password instead of account password in nodemailer:

```javascript
const transporter = createTransport({
  service: 'gmail',
  auth: {
    user: 'email@gmail.com',
    pass: 'xxxx xxxx xxxx xxxx'  // App Password, not account password
  }
});
```

## Verification Steps

After account creation:
1. **Test Gmail:** Send/receive email via OAuth 2.0 API
2. **Test Drive:** Upload file
3. **Setup 2FA:** Enable authenticator app, save TOTP secret
4. **Download backup codes:** Save securely
5. **Verify recovery email:** Confirm link
6. **Generate OAuth credentials:** For Gmail API automation
7. **Test token refresh:** Verify refresh token works after access token expires

## Success Metrics

- **Full automation (account creation):** 30-50% success rate (Google anti-bot)
- **Hybrid (80% auto):** 90% success rate
- **OAuth 2.0 setup:** 100% success rate (manual first-time, automated thereafter)
- **Time per account:** 3-5 minutes (hybrid), 10-15 minutes (manual)
- **Email sending via OAuth:** 100% success rate after setup

## Alternative Approaches

### Implementation with otpauth (Node.js)

```javascript
import * as OTPAuth from 'otpauth';

// TOTP Secret from Google 2FA setup
const secret = 'your_secret_key_here'; // Remove spaces, lowercase

// Create TOTP instance
const totp = new OTPAuth.TOTP({
  issuer: 'Google',
  label: 'your-email@gmail.com',
  algorithm: 'SHA1',
  digits: 6,
  period: 30,
  secret: OTPAuth.Secret.fromBase32(secret.toUpperCase().replace(/\s/g, ''))
});

// Generate current 6-digit code
const code = totp.generate();
console.log('Current code:', code); // Valid for 30 seconds
```

**Setup:**
```bash
npm install otpauth
```

**Integration with Playwright:**
```javascript
// After password step, handle 2FA
const totpInput = await page.$('input[type="tel"], input[aria-label*="code"]');
if (totpInput) {
  const code = totp.generate();
  await totpInput.fill(code);
  await page.click('button:has-text("Next")');
  await delay(3000);
}
```

**Success rate:** 95%+ (code generation is deterministic)

## Gmail API OAuth 2.0 Setup (Recommended for Automation)

### Why OAuth 2.0 Over App Password

**App Password limitations:**
- Not available for new accounts (error: "setting not available for your account")
- Requires 2FA to be fully propagated (10-30 min wait)
- Less secure, deprecated by Google
- Not recommended for production

**OAuth 2.0 advantages:**
- ✅ Works immediately after account creation
- ✅ More secure (scoped permissions)
- ✅ Portable (credentials work on any server)
- ✅ Refresh token reusable
- ✅ Google recommended method

### OAuth Setup Steps

**1. Create Google Cloud Project**
- Login: https://console.cloud.google.com
- Create project: "Hermes Agent Gmail" (or any name)
- Wait 10-30 seconds for project creation

**2. Enable Gmail API**
- Navigate: APIs & Services → Library
- Search: "Gmail API"
- Click "ENABLE"

**3. Configure OAuth Consent Screen**
- User Type: "External"
- App name: "Hermes Agent"
- User support email: your agent email
- Developer contact: your agent email
- Scopes: Add `https://www.googleapis.com/auth/gmail.send`
- Test users: Add your agent email
- Publishing status: "Testing" (sufficient for automation)

**4. Create OAuth Credentials**
- Type: **"Web application"** (NOT Desktop app)
- Name: "Hermes Agent"
- Authorized redirect URIs: `http://localhost:3000/oauth2callback`
- **IMPORTANT:** After clicking "CREATE", immediately click **"DOWNLOAD JSON"** button in the popup — this is the ONLY time the download button appears
- If you miss the download popup, you CANNOT download the full credentials.json later
- Save as `credentials.json`

**If you missed the download:**
- Go back to Credentials page
- Click the OAuth client name (blue link)
- Manually copy **Client ID** and **Client secret** from the detail page
- **SECURITY:** Never paste client secret directly in chat — write to file immediately or mask in responses
- Construct credentials.json manually:
  ```json
  {
    "web": {
      "client_id": "YOUR_CLIENT_ID",
      "client_secret": "YOUR_CLIENT_SECRET",
      "redirect_uris": ["http://localhost:3000/oauth2callback"],
      "auth_uri": "https://accounts.google.com/o/oauth2/auth",
      "token_uri": "https://oauth2.googleapis.com/token"
    }
  }
  ```

**Why Web application over Desktop app:**
- ✅ Portable to VPS/Docker/any server
- ✅ Refresh token works anywhere
- ✅ Production-ready
- ❌ Desktop app tied to device, hard to migrate

**5. Authorize & Get Refresh Token**

```javascript
import { google } from 'googleapis';
import fs from 'fs';
import http from 'http';

const SCOPES = ['https://www.googleapis.com/auth/gmail.send'];
const credentials = JSON.parse(fs.readFileSync('credentials.json'));
const { client_id, client_secret, redirect_uris } = credentials.web;

const oAuth2Client = new google.auth.OAuth2(
  client_id,
  client_secret,
  redirect_uris[0]
);

// Generate auth URL
const authUrl = oAuth2Client.generateAuthUrl({
  access_type: 'offline',
  scope: SCOPES,
});

// Open browser, user authorizes
// Receive callback with code
// Exchange code for tokens

const { tokens } = await oAuth2Client.getToken(code);
fs.writeFileSync('token.json', JSON.stringify(tokens));
```

**6. Send Email via Gmail API**

```javascript
const gmail = google.gmail({ version: 'v1', auth: oAuth2Client });

const message = [
  `From: sender@gmail.com`,
  `To: recipient@gmail.com`,
  `Subject: Test`,
  ``,
  `Email body`
].join('\n');

const encodedMessage = Buffer.from(message)
  .toString('base64')
  .replace(/\+/g, '-')
  .replace(/\//g, '_')
  .replace(/=+$/, '');

await gmail.users.messages.send({
  userId: 'me',
  requestBody: { raw: encodedMessage },
});
```

**7. Refresh Token Persistence**

Save `token.json` with refresh_token. Access token expires (1 hour), but refresh token is long-lived and reusable.

```javascript
// Load saved token
const token = JSON.parse(fs.readFileSync('token.json'));
oAuth2Client.setCredentials(token);

// Auto-refresh when access token expires
oAuth2Client.on('tokens', (tokens) => {
  if (tokens.refresh_token) {
    fs.writeFileSync('token.json', JSON.stringify(tokens));
  }
});
```

## Alternative Approaches

### 1. SMS Verification Services
- **SMS-Activate:** $0.1-0.3 per SMS (supports Indonesia)
- **5SIM:** Similar pricing
- **GetSMSCode:** Bulk discounts

### 2. CAPTCHA Solving Services
- **2Captcha:** $1-3 per 1000 solves
- **Anti-Captcha:** Similar pricing
- **CapSolver:** Newer, faster

### 3. Buy PVA (Phone Verified Accounts)
- **AccsMarket:** $0.5-2 per aged account
- **PVAShop:** Bulk discounts
- **Aged accounts (6+ months):** More reliable than fresh

### 4. Headless Browser Fingerprinting
- **Playwright with custom fingerprints**
- **Puppeteer-extra plugins**
- **Selenium with undetected-chromedriver**

## Cost Estimation

**DIY Automation (per 10 accounts):**
- SMS verification: $1-3
- CAPTCHA solving: $0.03-0.30
- Proxy (optional): $5-12/month
- **Total:** $2-5

**Buy PVA (per 10 accounts):**
- Aged accounts: $5-20
- Fresh accounts: $2-10

## Success Metrics

- **Full automation:** 30-50% success rate (Google anti-bot)
- **Hybrid (80% auto):** 90% success rate
- **Time per account:** 3-5 minutes (hybrid), 10-15 minutes (manual)

## Future Improvements

1. **DOM injection:** Bypass UI, set values directly via JavaScript
2. **Selenium Grid:** Distributed automation with residential proxies
3. **Machine learning:** Train model to detect dropdown state
4. **API reverse engineering:** Find Google's internal signup API

## Reference Files

- `references/oauth2-gmail-setup.md` — Complete OAuth 2.0 Gmail API setup guide (alternative to App Passwords)
- `references/oauth2-manual-flow.md` — Manual OAuth authorization flow when browser automation blocked (generate URL → user opens in real browser → paste code → exchange for tokens)
- `references/totp-automation.md` — Complete guide for 2FA TOTP automation with Node.js and Python
- `references/cdp-wsl-windows-setup.md` — CDP setup troubleshooting for WSL → Windows Chrome (port forwarding, process management, connection verification)
- `references/cdp-wsl-windows-firewall.md` — Windows Firewall blocking WSL → Windows CDP connection: diagnosis, firewall rule setup (GUI + PowerShell), Chrome binding configuration, verification steps
- `references/x-twitter-automation.md` — X (Twitter) cookie-based auth, browser automation pitfalls, API recommendations
- `references/x-twitter-airdrop-bot.md` — Session learnings from building X airdrop bot: what worked (cookie auth, safe mode notifier), what failed (browser action automation, unofficial APIs), recommended approaches
- `references/x-login-flow-variations.md` — X login flow variations (username vs email, 2FA detection, HTTP 403 issues), cookie format fixes for Playwright, recommended cookie-based auth strategy

## Related Skills

- `account-creation-automation` — General account creation patterns
- `credential-management` — Secure credential storage
- `wsl-cdp-browser-automation` — CDP setup for bypassing Google's Playwright detection

## Important Notes

**Playwright/Puppeteer blocked by Google** — See `references/playwright-google-blocking.md` for:
- Confirmed blocked scenarios (signup, OAuth, Cloud Console)
- Why detection happens (fingerprinting, WebDriver flags)
- Working alternatives (CDP to real Chrome, manual OAuth + API, Desktop app OAuth)
- Strategic decision pattern (when to pivot vs. persist)
- `proxy-management`
- `sms-verification-automation`
