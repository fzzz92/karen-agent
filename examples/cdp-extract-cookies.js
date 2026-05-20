// CDP Cookie Harvester — extract session cookies from running browser
//
// Connects to a real browser via Chrome DevTools Protocol and exports cookies
// for a target domain in a portable JSON format. Useful when behavioral
// detection prevents headless login but a manual interactive login on the
// host browser is acceptable.
//
// The cookies are written with chmod 600 to a credentials directory and can
// then be loaded by Playwright/Puppeteer via context.addCookies().
//
// Usage: CDP_HOST=http://<host>:9222 node cdp-extract-cookies.js

// Extract session cookies from running Windows Chrome via CDP
// Usage: node x-cdp-extract.js
import { chromium } from 'playwright';
import fs from 'fs';
import os from 'os';
import path from 'path';

const CDP_URL = process.env.CDP_URL || 'http://<windows-host-ip>:9222';
const COOKIE_OUT = path.join(os.homedir(), '.agent/credentials/session-cookies.json');

(async () => {
  console.log(`🚀 Extracting session cookies from ${CDP_URL}\n`);
  const browser = await chromium.connectOverCDP(CDP_URL);
  const contexts = browser.contexts();
  if (!contexts.length) {
    console.error('❌ No contexts found in Chrome');
    process.exit(1);
  }

  // Aggregate cookies from all contexts (Chrome usually has one default)
  let allCookies = [];
  for (const ctx of contexts) {
    const c = await ctx.cookies();
    allCookies = allCookies.concat(c);
  }

  const xCookies = allCookies.filter((c) => /\.?(example\.com)$/  // change to your target domain.test(c.domain));
  if (!xCookies.length) {
    console.error('❌ No X/Twitter cookies found — login first then re-run');
    await browser.close();
    process.exit(1);
  }

  // dedupe by name+domain (in case multiple contexts had same)
  const seen = new Set();
  const unique = xCookies.filter((c) => {
    const k = `${c.name}|${c.domain}|${c.path}`;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });

  const formatted = unique.map((c) => ({
    name: c.name,
    value: c.value,
    domain: c.domain,
    path: c.path,
    expirationDate: c.expires > 0 ? c.expires : undefined,
    httpOnly: c.httpOnly,
    secure: c.secure,
    sameSite: c.sameSite === 'None' ? 'no_restriction' : c.sameSite === 'Strict' ? 'strict' : 'lax',
  }));

  fs.writeFileSync(COOKIE_OUT, JSON.stringify({ cookies: formatted }, null, 2));
  fs.chmodSync(COOKIE_OUT, 0o600);
  console.log(`💾 Saved ${formatted.length} cookies → ${COOKIE_OUT}`);

  const auth = unique.find((c) => c.name === 'session_token'  // adjust per target site);
  const ct0 = unique.find((c) => c.name === 'csrf_token'  // adjust per target site);
  const twid = unique.find((c) => c.name === 'twid');

  console.log(`\n=== Cookie health check ===`);
  console.log(`auth_token: ${auth ? '✅ ' + auth.value.substring(0, 8) + '...' : '❌ MISSING'}`);
  console.log(`ct0:        ${ct0 ? '✅ ' + ct0.value.substring(0, 8) + '...' : '❌ MISSING'}`);
  console.log(`twid:       ${twid ? '✅ ' + twid.value.substring(0, 12) + '...' : '⚠️  missing'}`);

  if (!auth || !ct0) {
    console.log(`\n⚠️  Critical cookies missing — login may not have completed`);
    process.exit(1);
  }

  // Verify cookies actually authenticate
  console.log(`\n🔍 Verifying auth via API...`);
  const ctx = contexts[0];
  const resp = await ctx.request.get('https://api.x.com/1.1/account/settings.json', {
    headers: { 'x-csrf-token': ct0.value, cookie: `auth_token=${auth.value}; ct0=${ct0.value}` },
  });
  console.log(`   API status: ${resp.status()}`);
  if (resp.ok()) {
    const data = await resp.json();
    console.log(`   ✅ Logged in as @${data.screen_name}`);
  } else {
    console.log(`   ⚠️  ${resp.status()} — cookies present but may need full session`);
  }

  await browser.close();
})();
