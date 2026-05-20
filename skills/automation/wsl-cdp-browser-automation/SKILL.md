---
name: wsl-cdp-browser-automation
description: WSL to Windows browser automation via CDP (Chrome DevTools Protocol) with port forwarding for X/Twitter and form automation
tags: [automation, wsl, cdp, playwright, twitter, airdrop, whitelist]
success_rate: 90%
last_updated: <date>T16:11:24Z
---

# WSL → Windows CDP Browser Automation

## When to Use
- Running Hermes in WSL but need to control Windows Chrome/Edge
- X/Twitter automation (tweet, quote, follow)
- Airdrop whitelist form submission
- Need persistent browser session with cookies
- **Google/OAuth login automation** — Playwright headless blocked by "This browser or app may not be secure", CDP bypasses detection
- **User preference: CDP is more reliable than Playwright for browser automation** — "buat kerjaan yg buka browser lebih enak itu jarang error" (fewer errors, more stable for production work)

## Two Engines Available (Choose One)

This skill covers TWO browser automation engines for WSL. Pick based on the situation:

| Engine | When to use | Profile location | Notes |
|--------|-------------|------------------|-------|
| **CDP → Windows Chrome** | Need real user session, Windows host always available, Google OAuth | `C:\chrome-agent-profile` | Proxy port 8250, requires Windows running |
| **CloakBrowser (native WSL)** | Cloudflare Turnstile / FingerprintJS / reCAPTCHA targets, no Windows dependency, headless workflows | `~/.cloakbrowser-profiles/<identity>/` | Stealth Chromium, auto-handles bot detection |

**Default:** CDP for established workflows. CloakBrowser for sites that block standard automation (Galxe-style, campaign-b, campaign-a with Turnstile). See `references/cloakbrowser-engine.md` for migration pattern from Playwright/CDP.

## Profile Convention (CRITICAL — mirror across both engines)

**One profile = one identity, NEVER per-site.** This is a hard rule from the user.

User correction: *"Profile cloak tolong samakan cdp, biar ga campur jik nanti gw mau nambahin profile lagi"* — profiles must mirror the CDP `chrome-agent-profile` convention so adding a second identity later doesn't mix state across sites.

```
CDP (Windows):
  C:\chrome-agent-profile\        ← default identity
  C:\chrome-alice-profile\        ← second identity (when added)

CloakBrowser (WSL):
  ~/.cloakbrowser-profiles/<profile-name>/  ← default identity (matches CDP)
  ~/.cloakbrowser-profiles/alice/  ← second identity
```

**Anti-pattern (DO NOT do this):**
```
~/.cloakbrowser-profiles/galxe/       ❌ per-site
~/.cloakbrowser-profiles/campaign-b/     ❌ per-site
~/.cloakbrowser-profiles/campaign-a/       ❌ per-site
```

**Why:** Login X / connect wallet once per identity, share state across all sites. Per-site profiles force re-login on every campaign and fragment cookies/wallet state.

**Default identity name:** `karen` (matches CDP `chrome-agent-profile`).
**Override pattern (env var):** `CLOAK_PROFILE=alice node script.js`

## User Workflow Preferences

**Always write actual files, never just display code in chat:**
- ✅ Use `write_file` or `execute_code` to create real project files
- ✅ Save scripts to `~/` or project directory
- ❌ Don't just show code blocks in chat for deliverables
- Code blocks are for explanation only, not final output
- User quote: "Jangan hanya tampilkan kode di chat. Buat file project sungguhan."

## Working Setup (Tested <date>)

**Architecture:**
- Chrome: `--remote-debugging-port=9222` (localhost only)
- Node.js proxy: Port 9224 (HTTP + WebSocket, listens on 0.0.0.0)
- Proxy rewrites: `ws://localhost:9222` → `ws://<windows-host-ip>:9224`
- WSL connects to: `http://<windows-host-ip>:9224`

**Files:**
- Proxy script: `/mnt/c/Users/Public/cdp-proxy-node.js` (see scripts/cdp-proxy-node.js)
- Test script: `~/test-cdp-connection.js`

**Firewall rules required:**
```powershell
# Run as Administrator
New-NetFirewallRule -DisplayName "WSL Chrome CDP" -Direction Inbound -LocalPort 9222 -Protocol TCP -Action Allow
New-NetFirewallRule -DisplayName "WSL CDP WebSocket" -Direction Inbound -LocalPort 9224 -Protocol TCP -Action Allow
```

## Prerequisites
```bash
# WSL side
node -v  # v18+
npm install playwright http-proxy

# Windows side
Chrome/Edge running with remote debugging enabled
```

## WSL Browser Inventory (run before adding more)

When CDP-to-Windows is the primary automation path, browsers installed *inside* WSL are mostly redundant — but Playwright/Puppeteer caches still accumulate quietly. Audit before installing more or before disk-space cleanup.

```bash
# Native browsers
which google-chrome chromium chromium-browser firefox brave-browser 2>/dev/null

# Playwright managed browsers
ls ~/.cache/ms-playwright/ 2>/dev/null

# Puppeteer managed browsers
ls ~/.cache/puppeteer/ 2>/dev/null

# Sizes
du -sh /usr/bin/google-chrome ~/.cache/ms-playwright ~/.cache/puppeteer 2>/dev/null
```

**Typical findings on a CDP-primary setup:**
- `google-chrome` native (~0 MB symlink, real binary in /opt/google/chrome/)
- `~/.cache/ms-playwright/` ~600MB (chromium + headless shell + ffmpeg)
- `~/.cache/puppeteer/` ~600MB (often multiple Chrome versions stacked)

**Cleanup rules of thumb:**
- Old Puppeteer Chrome zips (e.g. `121.0.x-chrome-linux64.zip` next to `linux-131.x`) → safe to delete the older version
- Playwright cache → keep if any script still uses Playwright headless as fallback; otherwise prunable
- Native `google-chrome` → keep, useful as offline fallback when Windows host is down

Don't auto-delete; surface the inventory and let user decide what's still in use.

## Pattern: WSL → Windows Port Forwarding

**Why CDP over Playwright headless:**
- ✅ Bypasses "This browser or app may not be secure" (Google, Galxe-style, etc.)
- ✅ Reuses real browser cookies → no re-login
- ✅ Human-like fingerprint → lower bot detection
- ❌ Playwright headless: blocked by Google OAuth, X login, many web3 sites

### 1. Start Windows Browser with Remote Debugging
**Windows PowerShell/CMD:**
```powershell
# Chrome
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="C:\selenium\ChromeProfile"

# Edge
"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="C:\selenium\EdgeProfile"
```

**Key flags:**
- `--remote-debugging-port=9222` → CDP endpoint
- `--user-data-dir` → Persistent cookies/session (reuse login)

4. **Connect from WSL**
```javascript
const { chromium } = require('playwright');
const browser = await chromium.connectOverCDP('http://<windows-host-ip>:9224');
const browser = await chromium.connectOverCDP('http://localhost:9222');
const context = browser.contexts()[0]; // Use existing context
const page = context.pages()[0] || await context.newPage();

// Now automate
await page.goto('https://twitter.com');
```

**Why this works:**
- Windows browser exposes CDP on `localhost:9222`
- WSL can access Windows localhost via `localhost` (not `127.0.0.1` in some WSL versions)
- Reuses existing cookies → no re-login needed

## X/Twitter Automation Pattern

### Post Tweet
```javascript
await page.goto('https://twitter.com/compose/tweet');
await page.waitForSelector('[data-testid="tweetTextarea_0"]', { timeout: 10000 });
await page.fill('[data-testid="tweetTextarea_0"]', 'Your tweet text here');
await page.click('[data-testid="tweetButtonInline"]');
await page.waitForTimeout(3000); // Wait for post
```

### Quote Tweet
```javascript
const tweetUrl = 'https://x.com/username/status/1234567890';
await page.goto(tweetUrl);
await page.click('[data-testid="retweet"]');
await page.click('[data-testid="quote"]'); // Not 'Retweet', select 'Quote'
await page.fill('[data-testid="tweetTextarea_0"]', 'Your quote comment');
await page.click('[data-testid="tweetButton"]');
```

### Follow Account
```javascript
await page.goto('https://x.com/username');
await page.click('[data-testid="follow"]'); // or '[aria-label="Follow @username"]'
await page.waitForTimeout(2000);
```

## Form Automation Pattern

### Dynamic Form Submission
```javascript
// Wait for form to load
await page.waitForSelector('input[name="wallet"]', { timeout: 10000 });

// Fill fields
await page.fill('input[name="wallet"]', '0x1234...');
await page.fill('input[name="twitter"]', '@your-handle');

// Handle dynamic validation
await page.waitForTimeout(1000); // Let validation run

// Submit
await page.click('button[type="submit"]');

// Wait for success/error
try {
  await page.waitForSelector('.success-message', { timeout: 5000 });
  console.log('✅ Form submitted');
} catch {
  console.log('⚠️ Manual verification needed');
}
```

## Success Rate: 90%

**Works reliably:**
- ✅ Tweet posting
- ✅ Quote tweets
- ✅ Follow/unfollow
- ✅ Form filling
- ✅ Static validation

**Needs manual fallback (10%):**
- ⚠️ Dynamic validation (CAPTCHA, rate limits)
- ⚠️ 2FA prompts
- ⚠️ Shadowban detection
- ⚠️ Form submission with async validation

## Pitfalls

### 0. Browserbase Anti-Bot Detection (When to Use CDP Instead)
**Symptom:** Registration forms don't submit, OAuth redirects fail silently, or stuck at loading screens

**Sites that block Browserbase:**
- Google OAuth: "This browser or app may not be secure"
- X/Twitter OAuth: Infinite loading at login page
- Modern web apps with aggressive anti-bot (Cloudflare Turnstile, reCAPTCHA v3, fingerprinting)

**Pattern recognition:**
- Form submission with no error, no redirect, no feedback → likely fingerprint detection
- OAuth popup opens but never completes → blocked
- "Waiting for the next swap..." or loading screens that never resolve → blocked

**When this happens:**
1. **Don't retry with Browserbase** — same fingerprint = same block
2. **Switch to CDP approach immediately** — use Windows Chrome via `--remote-debugging-port=9222`
3. **Or manual fallback** — user registers manually, agent continues with credentials

**Why CDP works:**
- Uses user's real browser with real cookies/session
- No automation fingerprint (headless flags, webdriver properties)
- Inherits user's existing logins (Google, X, etc.)

**Example (Nullfee case):**
- Browserbase: 3 attempts, all blocked (manual form, Google OAuth, X OAuth)
- CDP approach: Would have worked (proven on campaign-a/campaign-b with same pattern)

### 1. Port Already in Use
**Cause:** Proxy port changes or firewall blocks new ports

**Symptoms:**
- `curl http://<windows-host-ip>:PORT/json/version` times out
- Playwright `connectOverCDP` timeout
- Port works from Windows but not from WSL

**Solution:**
```powershell
# Add firewall rule for new port (run as Admin)
New-NetFirewallRule -DisplayName "WSL CDP Port XXXX" -Direction Inbound -LocalPort XXXX -Protocol TCP -Action Allow

# Verify rule exists
Get-NetFirewallRule -DisplayName "*WSL*CDP*" | Get-NetFirewallPortFilter
```

**Prevention:** When changing proxy port, add firewall rule immediately. Common ports: 9222 (Chrome), 9224 (proxy default), 8250 (proxy alt)

### Pitfall: Scheduled Task Setup Errors
**Cause:** PowerShell syntax issues in auto-start scripts

**Common errors:**
1. **Emoji encoding:** `✅` in strings causes "missing terminator" error
   - Fix: Use `[OK]` or plain text instead
2. **`&&` operator:** Not supported in PowerShell
   - Fix: Use separate commands or `;` separator
3. **Task not created:** Script runs but `Get-ScheduledTask` returns "not found"
   - Cause: Script error before `Register-ScheduledTask`
   - Fix: Check for red error text in PowerShell output

**Working pattern:**
```powershell
# Use plain text, no emoji
Write-Host "[OK] Chrome CDP auto-start enabled"

# Separate commands, no &&
schtasks /run /tn CDP_Chrome
Start-Sleep -Seconds 3
schtasks /run /tn CDP_Proxy

# Verify task created
Get-ScheduledTask -TaskName CDP_Chrome,CDP_Proxy
```

### Pitfall: UAC Prompts Block Automation
**User frustration signal:** "masa manual mulu jir" — user wants zero manual intervention

**Cause:** `Start-Process -Verb RunAs` triggers UAC every time

**Solution:** One-time scheduled task setup (run as SYSTEM, no UAC)
```powershell
# Setup once as Admin
$action = New-ScheduledTaskAction -Execute "chrome.exe" -Argument "--remote-debugging-port=9222"
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName "CDP_Chrome" -Action $action -Trigger $trigger -Principal $principal

# Start without UAC (forever)
schtasks /run /tn CDP_Chrome
```

**User preference:** Auto-start on boot preferred over manual start scripts

### Port Mismatch Between Script and Proxy

**Symptom:** `browserType.connectOverCDP: Timeout 30000ms exceeded` even though proxy shows "ready"

**Cause:** Automation scripts hardcode port (e.g., 9224) but proxy actually runs on different port (e.g., 8250)

**Diagnosis:**
```bash
# Check what port proxy is actually listening on
powershell.exe -Command "Get-NetTCPConnection -State Listen | Where-Object {\$_.LocalPort -in 9222,9223,9224,8250} | Select-Object LocalPort, State"

# Or check proxy output in PowerShell window
# Look for: "Listening on http://0.0.0.0:XXXX"
```

**Solution:**
1. **Find actual port** from proxy PowerShell window output
2. **Update all automation scripts** to use correct port:
   ```javascript
   const CDP_ENDPOINT = 'http://<windows-host-ip>:8250'; // Match actual port
   ```
3. **Verify connection** before running automation:
   ```bash
   curl http://<windows-host-ip>:8250/json/version
   ```

**Prevention:** Standardize port in all scripts and proxy config (recommend 9224 for consistency)

### Other Pitfalls

- **Port forwarding alone insufficient** — netsh portproxy configured but Chrome binds to localhost only
- **Windows Firewall blocks by default** — Must add explicit allow rules for each port (9222, 9224)
- **Chrome `--remote-debugging-address=0.0.0.0` doesn't work** — Flag ignored, Chrome still binds to localhost
- **WebSocket URLs need rewriting** — Playwright gets `ws://localhost:9222` from Chrome, must rewrite to `ws://<windows-host-ip>:9224` in proxy
- **Proxy must run as Administrator** — Required for binding to 0.0.0.0
- **UAC prompts block unattended automation** — Starting proxy with `Start-Process -Verb RunAs` triggers UAC every time. Use Windows Scheduled Task with SYSTEM principal to bypass UAC for production automation
- **Debugging takes time** — WSL networking + Windows Firewall + WebSocket proxy = complex stack with multiple failure points. User expects CDP to work reliably once setup complete. Prioritize stability and clear diagnostics over quick hacks. **User feedback: "Lu tadi ngapain, lama amat" (2+ hours setup)** — When complex setup takes long, provide progress summary at end explaining what was done and why it took time. Don't apologize mid-process, just execute and summarize results when complete.
- **Proxy must stay running** — Closing PowerShell window kills proxy. Use scheduled task or `Start-Process -WindowStyle Hidden` for background operation
- **PowerShell color codes cause syntax errors** — Use plain Write-Host without -ForegroundColor in older PowerShell versions
- **X DM automation unreliable** — Search results in compose modal don't appear consistently. TypeaheadUser selector times out even with correct username. **Fallback: Manual DM or public tweet mention** — After 2-3 automation attempts fail, offer manual alternative (30 seconds) rather than continuing to debug selectors
- **X passcode prompt blocks DM** — First-time DM requires 4-digit passcode setup. Cannot auto-fill without user setting it first. **Solution: User sets passcode once, then automation works** — Save passcode to credentials if needed for future automation
- **CDP-attached Chrome window invisible to user** — Chrome running with `chrome-agent-profile` and CDP responsive on 9222, all CDP queries succeed (`/json/version` returns normal UA, `/json` lists tabs, `/json/activate/<id>` returns `Target activated`), but user reports "I don't see the browser." Causes: window minimized to taskbar, lost across virtual desktops, Chrome was launched without `--start-maximized --new-window`, OR — the deeper case — **Chrome is running in Windows Session 0** (non-interactive system session, typically from a scheduled task with SYSTEM principal). In Session 0 there's no desktop to render to, so windows are unrenderable regardless of flags, and `taskkill /T /F` returns "Access denied" because the process is SYSTEM-owned. Diagnose by checking `SessionId` on the Chrome process: `Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" | Select ProcessId, SessionId`. If any chrome.exe shows `SessionId 0`, the user must run admin PowerShell themselves to clear it (agent's user-token PowerShell can't terminate SYSTEM processes). When the user can't / won't run admin PowerShell, **pivot to Cookie-Editor manual export** (see `x-cloakbrowser-login` skill) — vastly faster than fighting Windows session isolation. See `references/invisible-cdp-chrome-recovery.md` for the simpler minimize/off-screen case and `references/session0-chrome-escape.md` for the Session 0 case.
- **`tasklist` cannot filter Chrome by commandline** — `tasklist /v /fi "imagename eq chrome.exe"` shows window title in `/v` output, NOT commandline. `findstr "chrome-agent-profile"` against this output silently matches nothing, so any kill loop based on it no-ops. Use PowerShell `Get-CimInstance Win32_Process -Filter "Name = 'chrome.exe'"` and filter on `.CommandLine` property — that's the reliable way to kill ONLY the chrome-agent-profile instance without nuking the user's daily-driver Chrome.
- **WSL-written `.bat` and `.ps1` files default to LF line endings → Windows runs them as broken/empty** — when you `write_file` a `.bat` to `/mnt/c/...`, the file gets Unix line endings. Windows `cmd.exe` parses each line including the CR-less terminator weirdly: typical symptom is **the cmd window pops up and closes instantly with no output, no error**. PowerShell scripts behave similarly inconsistent. ALWAYS post-process Windows scripts written from WSL: `sed -i 's/$/\r/' /mnt/c/path/to/script.bat`. Verify with `xxd file.bat | head -2` — should see `0d0a` (CRLF) at line ends, not bare `0a` (LF). This is invisible from the WSL side because cat/file/most tooling doesn't surface line ending differences.

**Fix:**
```powershell
# Windows: Kill existing Chrome
taskkill /F /IM chrome.exe

# Restart with debugging
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\selenium\ChromeProfile"
```

### 2. WSL Can't Connect to localhost:9222
**Error:** `connect ECONNREFUSED 127.0.0.1:9222`, `curl: (52) Empty reply from server`, or `curl: (28) Connection timed out`

**Root cause:** Chrome binds to `127.0.0.1` only, not accessible from WSL even with firewall rules. WebSocket connections require proxy layer.

**Diagnosis steps:**
```bash
# 1. Check TCP connection (should succeed if firewall allows)
timeout 3 bash -c 'cat < /dev/null > /dev/tcp/<windows-host-ip>/9222' && echo "Port open" || echo "Port closed"

# 2. Test HTTP (may fail even if TCP succeeds)
curl --max-time 10 http://<windows-host-ip>:9222/json/version
# If "Empty reply" → Chrome not listening on 0.0.0.0
# If timeout → firewall issue
# If connection refused → Chrome not running with CDP

# 3. Test from Windows (should ALWAYS work if Chrome CDP enabled)
powershell.exe -Command "Invoke-WebRequest -Uri 'http://localhost:9222/json/version' -UseBasicParsing"
# If this fails → Chrome not running with --remote-debugging-port=9222
```

**Fix sequence:**

**Step 1: Firewall rule (requires Windows admin)**
```powershell
# Option 1: GUI (2 minutes)
# Win + R → wf.msc → Inbound Rules → New Rule
# Port → TCP → 9222 → Allow → All profiles → Name: "WSL Chrome CDP"

# Option 2: PowerShell (run as Administrator)
New-NetFirewallRule -DisplayName "WSL Chrome CDP" -Direction Inbound -LocalPort 9222 -Protocol TCP -Action Allow
```

**Step 2: Verify Chrome listening address**
```powershell
# Windows: Check if Chrome bound to 0.0.0.0
Get-NetTCPConnection -LocalPort 9222 | Select-Object LocalAddress, State
# Should show 0.0.0.0 or :: (all interfaces)
# If only 127.0.0.1 → Chrome ignoring --remote-debugging-address flag
```

**Step 3: Test from Windows first**
```powershell
# This should ALWAYS work
Invoke-WebRequest -Uri 'http://localhost:9222/json/version' -UseBasicParsing
# If this fails → Chrome not running with CDP enabled
```

**Known issue: `--remote-debugging-address=0.0.0.0` doesn't work reliably**

Chrome often ignores this flag and binds to 127.0.0.1 only. **Solution: Use proxy layer (Node.js or PowerShell).**

**Critical pitfall: Playwright CDP requires WebSocket support**
- ❌ PowerShell HttpListener: HTTP only, WebSocket fails
- ❌ netsh portproxy: TCP forwarding only, no WebSocket protocol support
- ✅ Node.js http-proxy: Full HTTP + WebSocket support
- **Symptom if WebSocket missing:** `browserType.connectOverCDP: WebSocket error: connect ECONNREFUSED ::1:9222` even though HTTP endpoint works

**Recommended setup: Node.js proxy on port 9224** (see Option A above)

**Option A: Node.js HTTP + WebSocket Proxy (RECOMMENDED - most reliable)**

**Why Node.js over PowerShell:**
- ✅ Handles WebSocket connections (required for Playwright CDP)
- ✅ Automatic URL rewriting for WebSocket endpoints
- ✅ More stable than PowerShell HttpListener
- ❌ PowerShell proxy: HTTP only, WebSocket fails with "connect ECONNREFUSED"

**CRITICAL: Must add firewall rule for port 9224 (proxy port)**
```powershell
# Run as Administrator - add firewall rule
New-NetFirewallRule -DisplayName "WSL CDP WebSocket" -Direction Inbound -LocalPort 9224 -Protocol TCP -Action Allow
```

**Setup script** (save as `C:\Users\Public\cdp-proxy-node.js`):
```javascript
const http = require('http');
const httpProxy = require('http-proxy');

// Create proxy server
const proxy = httpProxy.createProxyServer({
  target: 'http://localhost:9222',
  ws: true,
  changeOrigin: true,
  selfHandleResponse: true
});

// HTTP server
const server = http.createServer((req, res) => {
  proxy.web(req, res);
});

// WebSocket upgrade
server.on('upgrade', (req, socket, head) => {
  console.log('[WS] Upgrade:', req.url);
  proxy.ws(req, socket, head);
});

// Modify responses to rewrite WebSocket URLs
proxy.on('proxyRes', (proxyRes, req, res) => {
  let body = [];
  
  proxyRes.on('data', (chunk) => {
    body.push(chunk);
  });
  
  proxyRes.on('end', () => {
    body = Buffer.concat(body).toString();
    
    // Rewrite WebSocket URLs from localhost to WSL-accessible IP
    body = body.replace(/ws:\/\/localhost:9222/g, 'ws://<windows-host-ip>:9224');
    body = body.replace(/"localhost:9222"/g, '"<windows-host-ip>:9224"');
    
    res.writeHead(proxyRes.statusCode, proxyRes.headers);
    res.end(body);
    
    console.log(`[HTTP] ${req.method} ${req.url} -> ${proxyRes.statusCode}`);
  });
});

proxy.on('error', (err, req, res) => {
  console.error('[ERROR]', err.message);
  if (res.writeHead) {
    res.writeHead(502);
    res.end('Proxy error');
  }
});

server.listen(9224, '0.0.0.0', () => {
  console.log('🔥 CDP Proxy (HTTP + WebSocket) ready!');
  console.log('   Listening: 0.0.0.0:9224');
  console.log('   Target: http://localhost:9222');
  console.log('   WebSocket URLs rewritten to: ws://<windows-host-ip>:9224');
  console.log('\nPress Ctrl+C to stop\n');
});
```

**Install dependencies** (Windows PowerShell):
```powershell
cd C:\Users\Public
npm install http-proxy
```
2. **Install dependencies on Windows**
```powershell
cd C:\Users\Public
npm install http-proxy
```

3. **Start Node.js proxy on Windows**
```powershell
# In PowerShell as Administrator
cd C:\Users\Public
node cdp-proxy-node.js
# Should show: "🔥 CDP Proxy (HTTP + WebSocket) ready!"
```

**Or start from WSL:**
```bash
powershell.exe -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoExit -Command cd C:\Users\Public; node cdp-proxy-node.js'"
```

**Connect from WSL to port 9224:**
```javascript
const browser = await chromium.connectOverCDP('http://<windows-host-ip>:9224');
```

**Verify setup:**
```bash
# 1. Check proxy listening
curl http://<windows-host-ip>:9224/json/version
# Should return Chrome version with webSocketDebuggerUrl: ws://<windows-host-ip>:9224/...

# 2. Test full connection
node test-cdp-connection.js
```

**Option B: PowerShell HTTP Proxy (HTTP only, no WebSocket)**

**⚠️ LIMITATION: This only works for HTTP requests, NOT WebSocket connections. Playwright CDP will fail with "connect ECONNREFUSED" because it needs WebSocket support.**

Use this ONLY if you're doing simple HTTP API calls to Chrome DevTools, not full Playwright automation.

**CRITICAL: Must add firewall rule for BOTH ports (9222 AND 9223)**
```powershell
# Run as Administrator - add firewall rules
New-NetFirewallRule -DisplayName "WSL Chrome CDP" -Direction Inbound -LocalPort 9222 -Protocol TCP -Action Allow
New-NetFirewallRule -DisplayName "WSL Chrome CDP Proxy" -Direction Inbound -LocalPort 9223 -Protocol TCP -Action Allow
```

**PowerShell proxy script** (save as `C:\\Users\\Public\\cdp-setup-minimal.ps1`):
```powershell
# Minimal CDP Proxy - No colors, just works
# Run as Administrator: powershell -ExecutionPolicy Bypass -File cdp-setup-minimal.ps1

Write-Host "Starting CDP Proxy..."

# Start Chrome if not running
$chrome = Get-Process chrome -ErrorAction SilentlyContinue
if (-not $chrome) {
    Start-Process "C:\Program Files\Google\Chrome\Application\chrome.exe" -ArgumentList "--remote-debugging-port=9222","--user-data-dir=C:\chrome-agent-profile"
    Start-Sleep -Seconds 3
}

# Test Chrome CDP
try {
    Invoke-WebRequest -Uri "http://localhost:9222/json/version" -UseBasicParsing -TimeoutSec 2 | Out-Null
    Write-Host "Chrome CDP OK"
} catch {
    Write-Host "ERROR: Chrome not responding"
    exit 1
}

# Start proxy
$listener = New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://+:9223/")

try {
    $listener.Start()
    Write-Host "Proxy listening on 0.0.0.0:9223"
    Write-Host "Press Ctrl+C to stop"
    Write-Host ""
    
    while ($listener.IsListening) {
        $context = $listener.GetContext()
        $request = $context.Request
        $response = $context.Response
        
        $targetUrl = "http://localhost:9222" + $request.Url.PathAndQuery
        
        try {
            $webClient = New-Object System.Net.WebClient
            $content = $webClient.DownloadString($targetUrl)
            
            $buffer = [System.Text.Encoding]::UTF8.GetBytes($content)
            $response.ContentType = "application/json"
            $response.ContentLength64 = $buffer.Length
            $response.StatusCode = 200
            $response.OutputStream.Write($buffer, 0, $buffer.Length)
            
            $timestamp = Get-Date -Format "HH:mm:ss"
            Write-Host "[$timestamp] $($request.HttpMethod) $($request.Url.PathAndQuery)"
        }
        catch {
            $errorMsg = '{"error": "proxy error"}'
            $buffer = [System.Text.Encoding]::UTF8.GetBytes($errorMsg)
            $response.StatusCode = 502
            $response.OutputStream.Write($buffer, 0, $buffer.Length)
            Write-Host "ERROR: $_"
        }
        
        $response.Close()
    }
}
catch {
    Write-Host "Failed to start proxy: $_"
    Write-Host "Run as Administrator and check firewall"
}
finally {
    if ($listener.IsListening) {
        $listener.Stop()
    }
    Write-Host "Proxy stopped"
}
```

**Run from WSL:**
```bash
powershell.exe -Command "Start-Process powershell -Verb RunAs -ArgumentList '-ExecutionPolicy Bypass -NoExit -File C:\Users\Public\cdp-setup-minimal.ps1'"
```

**Verify proxy is listening:**
```powershell
# Should show port 9223 in Listen state
Get-NetTCPConnection -LocalPort 9223 | Select-Object LocalAddress, LocalPort, State
```

**Common failure: Proxy listening but WSL can't connect**
- **Symptom:** `Get-NetTCPConnection` shows `:: 9223 Listen` but `curl http://<windows-host-ip>:9223` times out
- **Root cause:** Firewall rule missing for port 9223 (even if rule exists for 9222)
- **Fix:** Add separate firewall rule for 9223 (see above)
- **Verify:** `Get-NetFirewallRule -DisplayName '*CDP*' | Get-NetFirewallPortFilter` should show BOTH 9222 and 9223

Connect from WSL to port **9223** instead of 9222:
```javascript
const browser = await chromium.connectOverCDP('http://<windows-host-ip>:9223');
```

**Option C: netsh portproxy (NOT RECOMMENDED - doesn't work for WebSocket)**
```powershell
# Run as Administrator
netsh interface portproxy add v4tov4 listenport=9223 listenaddress=0.0.0.0 connectport=9222 connectaddress=127.0.0.1

# Add firewall rule for 9223
New-NetFirewallRule -DisplayName "WSL CDP Proxy" -Direction Inbound -LocalPort 9223 -Protocol TCP -Action Allow
```

**⚠️ This does NOT work for Playwright CDP** — netsh only forwards TCP, not WebSocket protocol. Use Node.js proxy instead.

**Option D: VPS/Docker (production-grade)**
If WSL networking issues persist, run automation on Linux VPS or Docker container — no Windows networking complexity.

**Get WSL gateway IP:**
```bash
ip route | grep default | awk '{print $3}'
# Typically 172.x.x.1
```

### 3. Selectors Changed (X/Twitter updates UI)
**Symptom:** `Timeout waiting for selector`

**Fix:**
- Inspect element, get new `data-testid`
- Use fallback: `page.locator('text=Tweet').click()`
- Screenshot debug: `await page.screenshot({ path: 'debug.png' })`

### 4. Google OAuth Blocking (High Priority)
**Symptom:** "This browser or app may not be secure" when trying Google sign-in

**Root cause:**
- Google detects automation browser fingerprints (Browserbase, Playwright headless)
- Stricter than X/Twitter OAuth
- Requires residential proxies or real browser session

**Fix (in order of reliability):**
1. **Use CDP with real Windows browser** (recommended):
   ```bash
   # Windows: Start Chrome with debugging
   chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\selenium\ChromeProfile"
   
   # WSL: Connect via CDP
   const browser = await chromium.connectOverCDP('http://localhost:9222');
   ```
   Real browser = already logged in Google = no OAuth challenge

2. **Use X/Twitter OAuth instead** — less strict, works with automation browsers

3. **Manual registration fallback** — 2 minutes, then automate the rest

**Never:** Retry Google OAuth in Browserbase/headless without proxies — wastes time

### 5. Rate Limiting
**Symptom:** Action succeeds but no effect (shadowban)

**Fix:**
- Add random delays: `await page.waitForTimeout(Math.random() * 3000 + 2000)`
- Limit actions: max 10 tweets/hour, 50 follows/day
- Use human-like typing: `await page.type(selector, text, { delay: 100 })`

## Verification Steps

After automation:
1. **Visual check:** Open Windows browser, verify action completed
2. **Screenshot:** `await page.screenshot({ path: 'proof.png' })`
3. **URL check:** Verify redirect to success page
4. **Manual fallback:** If validation fails, log details for manual completion

**Quick connection test:**
```bash
# Run verification script
bash ~/.hermes/skills/automation/wsl-cdp-browser-automation/scripts/verify-cdp-connection.sh 9223
```

This script checks:
- TCP port open
- HTTP response from Chrome/proxy
- Playwright CDP connection
- Provides specific fix suggestions if any step fails

## Example: campaign-a Whitelist (5 Tasks)
```javascript
// 1. Follow @KyzenProtocol
await page.goto('https://x.com/KyzenProtocol');
await page.click('[data-testid="follow"]');

// 2. Retweet pinned tweet
await page.click('[data-testid="retweet"]');
await page.click('[data-testid="retweetConfirm"]');

// 3. Quote tweet with #campaign-a
await page.click('[data-testid="retweet"]');
await page.click('[data-testid="quote"]');
await page.fill('[data-testid="tweetTextarea_0"]', 'Excited for @KyzenProtocol! #campaign-a #DeFi');
await page.click('[data-testid="tweetButton"]');

// 4. Submit form
await page.goto('https://campaign-a.io/whitelist');
await page.fill('input[name="wallet"]', '0x4b82...a313');
await page.fill('input[name="twitter"]', 'https://x.com/your-handle/status/...');
await page.click('button[type="submit"]');

// 5. Verify
await page.waitForSelector('.success', { timeout: 5000 });
```

## When to Use Manual Fallback

If automation fails after 2 attempts:
1. **Log details:** What failed, error message, screenshot
2. **Provide manual steps:** "Paste this URL: ..., click Submit"
3. **Estimate time:** "30 seconds manual work"
4. **Don't retry blindly:** 3+ failures = different approach needed

## Related Skills
- `x-twitter-automation` - Advanced X patterns
- `nft-whitelist-automation` - NFT-specific workflows
- `credential-management` - Secure credential handling

## Support Files
- `scripts/verify-cdp-connection.sh` - Diagnostic script to test WSL→Windows CDP connection (TCP, HTTP, Playwright)
- `references/uac-bypass-scheduled-task.md` - Windows Scheduled Task setup to bypass UAC prompts for unattended automation
- `references/port-management-troubleshooting.md` - Diagnostic sequence for CDP connection timeouts, port conflicts, firewall rules, and Chrome CDP verification (session <date>)
- `references/scheduled-task-autostart-<date>.md` - Complete auto-start setup with Scheduled Task (no UAC): PowerShell script, WSL helpers, pitfalls (emoji encoding, && operator, port conflicts), user requirement for full automation
- `references/gmail-oauth-automation.md` - Gmail OAuth Desktop app setup for email verification code extraction
- `scripts/cdp-proxy-node.js` - Node.js HTTP + WebSocket proxy for WSL→Windows Chrome CDP (production-ready, copy to `C:\\\\\\\\\\\\\\\\Users\\\\\\\\\\\\\\\\Public\\\\\\\\\\\\\\\\`)
- `scripts/test-cdp-connection.js` - Playwright CDP connection test script (verifies full setup including WebSocket)
- `scripts/start-cdp.sh` - Auto-start Chrome + Proxy (opens 2 PowerShell windows, requires UAC approval)
- `scripts/check-cdp.sh` - Check status of Chrome CDP, proxy, and Gmail OAuth token
- `references/wsl-cdp-troubleshooting-<date>.md` - Detailed troubleshooting session: Chrome binding issues, firewall rules, proxy setup, diagnostic commands
- `references/gmail-oauth-desktop-app.md` - Gmail OAuth Desktop app setup for email verification automation (solves Web app 401 errors)
- `references/gmail-oauth-automation-<date>.md` - Complete Gmail OAuth + email verification integration guide: Desktop app setup, code extraction patterns, CDP integration, pitfalls
- `references/x-dm-automation-pitfalls-<date>.md` - X DM automation failures: TypeaheadUser timeout, passcode prompt blocking, search results not rendering, manual fallback recommendations
- `references/captcha-solver-integration-<date>.md` - CAPTCHA solver integration (SCTG.xyz): API patterns, cost estimates, reCAPTCHA/hCaptcha/image solving, integration with AirdropAutomation class
- `scripts/captcha-solver.js` - CAPTCHA solver helper class (SCTG.xyz API client, supports reCAPTCHA v2, hCaptcha, image CAPTCHA)
- `references/cdp-port-mismatch-<date>.md` - Port mismatch troubleshooting: scripts hardcoded 9224 but proxy ran on 8250, diagnosis steps, prevention patterns
- `references/cloakbrowser-engine.md` - CloakBrowser as native-WSL alternative engine: install, identity-based profile convention, Playwright→CloakBrowser migration pattern, anti-bot capabilities (Turnstile/FingerprintJS/reCAPTCHA), pitfalls
- `references/invisible-cdp-chrome-recovery.md` - Diagnose and recover from "CDP responsive but Chrome window invisible" (minimize, SYSTEM-session, no `--new-window`); commandline-filtered process kill via `Get-CimInstance` instead of `tasklist /v`
- `references/session0-chrome-escape.md` - Deeper case: Chrome stuck in Windows Session 0 (non-interactive system session), `taskkill` returns Access denied because process is SYSTEM-owned. Diagnosis via `SessionId` check, fix requires user-run admin PowerShell, and pivot-to-Cookie-Editor escape hatch when user can't elevate.
- `scripts/restart-chrome-karen-visible.ps1` - PowerShell script: kill chrome-agent-profile only (CIM-filtered), clean lockfiles, relaunch with `--start-maximized --new-window`, verify CDP — use when user can't see the Chrome window for manual login
