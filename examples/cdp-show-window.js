// CDP Window Control — bring a Chrome tab to front from WSL
//
// Demonstrates WSL → Windows host Chrome bridge over DevTools Protocol.
// Use case: Karen runs in WSL but operator's Chrome is on Windows host.
// Karen can then drive the real (non-stealth) Chrome instance for tasks
// that require a fully-trusted browser fingerprint.
//
// Prerequisites:
//   - Windows Chrome started with: --remote-debugging-port=9222
//   - WSL2 networking allows reaching host IP (auto on modern WSL)
//
// Usage: CDP_HOST=http://<windows-host-ip>:9222 node cdp-show-window.js

// Force-show Chrome window via CDP Browser domain
import WebSocket from 'ws';

const CDP_HOST = 'http://<windows-host-ip>:9222';

async function fetchJson(url) {
  const r = await fetch(url);
  return r.json();
}

(async () => {
  const ver = await fetchJson(`${CDP_HOST}/json/version`);
  console.log(`Browser: ${ver.Browser}`);

  // Find login tab
  const tabs = await fetchJson(`${CDP_HOST}/json`);
  const loginTab = tabs.find(t => t.type === 'page' && t.url.includes('flow/login'));
  if (!loginTab) {
    console.error('❌ no login tab found');
    process.exit(1);
  }
  console.log(`login tab: ${loginTab.id}`);

  // Connect to browser-level WS
  const ws = new WebSocket(ver.webSocketDebuggerUrl);
  let id = 0;
  const pending = new Map();

  ws.on('message', (data) => {
    const msg = JSON.parse(data.toString());
    if (msg.id && pending.has(msg.id)) {
      pending.get(msg.id)(msg);
      pending.delete(msg.id);
    }
  });

  await new Promise((r) => ws.once('open', r));

  function send(method, params = {}) {
    return new Promise((resolve) => {
      const reqId = ++id;
      pending.set(reqId, resolve);
      ws.send(JSON.stringify({ id: reqId, method, params }));
    });
  }

  // Get window for target
  const win = await send('Browser.getWindowForTarget', { targetId: loginTab.id });
  console.log('window info:', JSON.stringify(win.result || win.error, null, 2));

  if (win.error) { ws.close(); return; }

  const winId = win.result.windowId;

  // Force minimize → normal → maximized (sometimes the toggle helps)
  console.log('\n→ Setting window to maximized...');
  const r1 = await send('Browser.setWindowBounds', {
    windowId: winId,
    bounds: { windowState: 'normal' }
  });
  console.log('  normal:', r1.error ? r1.error : 'ok');

  await new Promise(r => setTimeout(r, 500));

  const r2 = await send('Browser.setWindowBounds', {
    windowId: winId,
    bounds: { windowState: 'maximized' }
  });
  console.log('  maximized:', r2.error ? r2.error : 'ok');

  // Activate target (bring tab to front)
  const r3 = await fetch(`${CDP_HOST}/json/activate/${loginTab.id}`, { method: 'POST' });
  console.log(`  activate: ${r3.status} ${await r3.text()}`);

  // Re-check bounds
  const win2 = await send('Browser.getWindowForTarget', { targetId: loginTab.id });
  console.log('\nfinal state:', JSON.stringify(win2.result, null, 2));

  ws.close();
})();
