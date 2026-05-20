---
name: airdrop-waitlist-automation
description: End-to-end workflow for airdrop/whitelist waitlist campaigns that require a "follow on X + post tweet + submit form" pattern (campaign-c, campaign-b, campaign-a, Galxe-style quests, generic Tally/Typeform forms with social proof gates). Covers recon-first form scanning, honeypot detection, tweet content randomization, sequential step ordering, X tweet URL capture, and persistent tracker logging. Use this on top of cloakbrowser-stealth-automation when the campaign needs anti-bot stealth.
---

# Airdrop Waitlist Automation

The recurring shape: a project gates its waitlist behind ~3 social-proof tasks chained together — follow our X, post a tweet about us, drop the tweet URL into our form along with your wallet. Each campaign has one or two unique twists (a "secret code" field, a honeypot input, a custom hashtag set), but the spine is identical. This skill encodes that spine so a future session reproduces the working flow without rediscovering the gotchas.

This is the workflow layer. Browser/stealth concerns belong in `cloakbrowser-stealth-automation`. Cookie/login concerns belong in `x-cloakbrowser-login`. Credentials live under `credential-management`.

## When to use

- Campaign requires X follow + quote/post tweet + form submission with wallet
- Form sits behind Cloudflare or has anti-bot signals (honeypot fields, behavioral checks)
- User wants a persistent log of "what was submitted, when, and where to check the result"
- Multi-step social-proof gate: not just a wallet drop, not just a Galxe-style quest with on-chain verification

When NOT to use:
- Pure on-chain claim (no UI form) — direct contract interaction is simpler
- Galxe-style quest with only on-chain verification — `cloakbrowser-stealth-automation` + a quest runner is enough
- Site that only asks for wallet, no X social proof — skip the X steps entirely

## Mandatory step order

The order matters. Out-of-order submissions get rejected silently or trigger anti-bot.

1. **Recon the form first.** Never write the submission script before scanning what the form actually wants. Selectors, field names, hidden honeypots, target X handle, glam/secret code — all derived from a recon pass.
2. **Follow the project on X** before posting the tweet. Many campaigns scrape your follow list at submission time; if the follow happens after the tweet they sometimes reject "tweet posted by non-follower."
3. **Post the tweet.** Use a randomized variant from a pool; never a verbatim copy of the project's `intent/tweet?text=` template.
4. **Capture the tweet URL** from the actual posted result, not the prefilled compose URL. Skip pinned tweets when scanning the profile feed.
5. **Submit the form** with: X handle, wallet, captured tweet URL, glam/secret code if present. Skip honeypots.
6. **Verify success** via final URL query param (`?sent=1`, `?success=true`, etc) or visible confirmation text — do not trust HTTP 200 alone.
7. **Update the tracker** at `~/.hermes/airdrop-tracker.md`. This is persistent state across sessions.

Reordering 2↔3 or skipping 1 is the most common failure mode.

## Recon-first pattern

Always run a standalone recon pass before writing the submission script. The recon dumps every form input, every visible button, all X/Twitter outbound links, and a full HTML snapshot for offline inspection.

```bash
node ~/airdrop-cloak/campaign-c-recon.js   # see scripts/recon-template.js
```

What to extract from the recon output:

| Find | Why |
|------|-----|
| All `<input>` and `<textarea>` with `name`, `id`, `placeholder`, `aria-label`, surrounding label text | Selectors for the fill step |
| Inputs whose label looks normal but `name` is suspicious (`homepage`, `website`, `url` on a non-website form, `email` on a wallet form) | Honeypot candidates — confirm before filling |
| Submit button text and `type` | Selector for the submit step |
| All `a[href*="x.com"]` / `a[href*="twitter.com"]` | Target X handle, intent tweet template |
| `intent/tweet?text=...` URL decoded | Project's preferred tweet text — use as inspiration, NEVER verbatim |

The recon script template lives at `scripts/recon-template.js`. Copy and modify per campaign.

## Honeypot detection

Bot-trap fields: hidden in CSS but `offsetParent !== null` is sometimes still true (server-side rendering, dynamic CSS). Heuristics that flag a honeypot:

- Field `name` doesn't match any visible label, OR matches a label that's semantically wrong for the form (`name="homepage"` with label "Website" on a waitlist form for an NFT)
- Field is the FIRST input in the form (above legitimate fields)
- Field has `autocomplete="off"` or no autocomplete hint
- No client-side validation attached
- Recon log shows `visible: true` but a screenshot taken of the form doesn't actually show the field

**Rule:** if a recon-discovered field doesn't match the user-facing labels you see in the screenshot, do NOT fill it. Bots blindly fill all `<input>`. Humans only fill the visible-and-labeled ones.

campaign-c case (concrete reference): `input[name="homepage"]` with label "Website", first field in DOM, doesn't appear in the rendered form. Filling it = instant rejection.

## Tweet variant randomization

Never post the project's verbatim `intent/tweet?text=` template — they fingerprint identical tweets to detect bot farms. Always:

1. Keep the required hashtags and `@mention` (campaign requirement)
2. Replace the prose with one of 3-5 hand-written variants
3. Pick randomly per submission

```js
const TWEET_VARIANTS = [
  `glow doesn't ask permission. minted on <airdrop-site>.example\n\n#campaign-c #lumi #glamour @aqualumi_eth`,
  `lumi vibes hit different. shine on <airdrop-site>.example\n\n#campaign-c #lumi #glamour @aqualumi_eth`,
  `glamorous must shine ✨ <airdrop-site>.example\n\n#campaign-c #lumi #glamour @aqualumi_eth`,
];
const TWEET_TEXT = TWEET_VARIANTS[Math.floor(Math.random() * TWEET_VARIANTS.length)];
```

Variants should: stay on theme, vary opening word, vary punctuation/emoji, keep the hashtag block identical (most campaigns regex-check for `#campaign-c` + `@aqualumi_eth` etc).

## Tweet URL capture

After posting via `https://x.com/compose/post`, X redirects unpredictably (sometimes home, sometimes the tweet permalink, sometimes profile). Don't depend on the redirect URL. Instead navigate to your own profile and pick the newest non-pinned tweet:

```js
await page.goto(`https://x.com/${USERNAME}`, { waitUntil: 'domcontentloaded' });
await delay(rand(4000, 6000));

const tweetUrl = await page.evaluate(() => {
  const articles = document.querySelectorAll('article[data-testid="tweet"]');
  for (const art of articles) {
    // Skip pinned tweet — first article in feed if user has one pinned
    const pinned = art.querySelector('[data-testid="socialContext"]');
    if (pinned && pinned.textContent.toLowerCase().includes('pinned')) continue;
    const link = art.querySelector('a[href*="/status/"]');
    if (link) return link.href;
  }
  return null;
});
```

The pinned-tweet skip is mandatory — without it, a profile with a pinned tweet from months ago will return that ancient URL and the campaign will reject "tweet too old."

## Form fill (skip honeypots, humanized typing)

Use the same humanized typing pattern from `cloakbrowser-stealth-automation` (per-character delays, click-then-pause-then-type-then-pause). Honeypot fields stay UNTOUCHED — do not even click them.

```js
// Real fields (visible-and-labeled)
await page.locator('#twitter').click();
await delay(rand(500, 900));
await humanType(page, USERNAME);
await delay(rand(800, 1200));

await page.locator('#wallet').click();
await delay(rand(500, 900));
await humanType(page, WALLET);
// ... etc

// Honeypot #homepage — DO NOT touch

await page.locator('button[type="submit"]').click();
await delay(rand(5000, 8000));
```

## Success verification

HTTP 200 means nothing. Verify with multiple signals:

1. **Final URL query param** — many forms redirect to `?sent=1`, `?success=1`, `/thank-you`, `/submitted`. Check `page.url()` matches expected pattern.
2. **Body text regex** — `/success|thank|received|added|guestlist/i` matches AND `/error|invalid|failed/i` does NOT match. The negative check matters because some forms render both success-template-text and a hidden error.
3. **Screenshot** — always snap the post-submit page even on success. Manual review later catches edge cases the regex missed.

```js
const finalUrl = page.url();
const bodyText = await page.evaluate(() => document.body.innerText.substring(0, 1500));
const success = /success|thank|received|added|guestlist/i.test(bodyText)
              && !/error|invalid|failed/i.test(bodyText);
```

## Tracker update (persistent, cross-session)

Append to `~/.hermes/airdrop-tracker.md`. This file is the SINGLE SOURCE OF TRUTH for "what airdrops did Karen submit" across sessions. Do not duplicate this state into memory — the tracker is the durable record.

Format:

```markdown
## <Campaign Name> (<asset/NFT type>)
- **Date:** YYYY-MM-DD HH:MM WIB
- **Site:** <domain>/<path>
- **Status:** ✅ Submitted (<success-signal-evidence>)
- **X:** @<my-handle> followed @<target-handle>
- **Tweet:** https://x.com/<handle>/status/<id>
- **Wallet:** 0x... (chain)
- **Glam/secret code:** <if any>
- **Tracker:** <where to check for whitelist confirmation, e.g. email, X DM, project Discord>
```

## Result log per campaign

Save a JSON log next to the script for machine-readable history:

```js
const log = {
  timestamp: new Date().toISOString(),
  site: '<airdrop-site>.example',
  x_handle: USERNAME,
  wallet: WALLET,
  tweet_url: tweetUrl,
  tweet_text: TWEET_TEXT,
  target_followed: TARGET_X,
  success,
  final_url: finalUrl,
};
fs.writeFileSync(`~/airdrop-cloak/${CAMPAIGN}-result.json`, JSON.stringify(log, null, 2));
```

## Pitfalls

- **Skipping recon** — leads to filling honeypots, missing required fields, or hardcoding selectors that don't exist. Always recon first, even if "the form looks identical to the last one."
- **Posting verbatim project tweet** — hash-matched and silently rejected. Always use a variant pool.
- **Following AFTER tweeting** — some campaigns scrape follow status at submission time; tweets posted by non-followers get flagged as drive-by spam.
- **Trusting `page.url()` redirect after compose** — X's compose flow returns to wildly different URLs. Re-navigate to profile and pick newest non-pinned tweet.
- **Forgetting the pinned-tweet skip** — returns an ancient URL and the campaign rejects.
- **HTTP 200 = success** — wrong. Always verify with URL param + body text regex + screenshot.
- **Not updating the tracker** — next session has no idea this campaign was submitted, risking duplicate submission (some campaigns ban for that).
- **Updating memory with submission state** — memory is for stable facts ("user prefers X"), tracker file is for transactional state. Don't conflate.
- **Reusing tweet text across campaigns** — even varied within one campaign, posting the same hashtags/structure to two different projects within an hour fingerprints across them.

## Existing converted scripts (this user)

`~/airdrop-cloak/`:
- `campaign-c-recon.js` + `campaign-c-flow.js` + `campaign-c-result.json` — campaign-c waitlist (canonical example)
- `campaign-a-cloak.js` — campaign-a registration (no X step, just CAPTCHA + form)
- `campaign-b-cloak.js` — campaign-b GTD (X follow + quote tweet + form)
- `galxe-quest-cloak.js` — generic Galxe-style quest runner

When adding a new airdrop campaign script, copy the closest existing one and modify selectors/hashtags only. The flow scaffold stays identical.

## Linked files

- `scripts/recon-template.js` — drop-in recon script: dumps all form inputs, buttons, X links, full HTML, screenshot. Modify only the `URL` constant.
- `templates/waitlist-flow-template.js` — drop-in submission script: humanized typing, follow-tweet-capture-fill-verify-log sequence. Modify selectors, tweet variants, target X handle per campaign.
- `references/campaign-c-case-study.md` — concrete walkthrough of the campaign-c <date> submission, including honeypot field analysis and result.

## Related skills

- `cloakbrowser-stealth-automation` — the underlying browser/stealth layer. Required for any waitlist behind Cloudflare or behavioral anti-bot.
- `x-cloakbrowser-login` — refresh X cookies when they bounce 401 mid-flow. The tweet-posting step depends on a logged-in X session.
- `credential-management` — wallet address, X account credentials live in `~/.agent/credentials/`.
