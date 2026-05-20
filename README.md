# Karen — Multi-Agent Personal Operations Stack

> An autonomous agent for personal task execution: airdrop hunting, browser automation, X/social orchestration, credential management, and multi-LLM workflow routing — all through natural-language instructions over Telegram.

## What is Karen

Karen is a long-running personal AI agent built on top of [Hermes Agent](https://hermes-agent.nousresearch.com/docs) and the [OpenClaw](https://github.com/openclaw) framework. It runs continuously on a WSL-based home server and is operated remotely through a Telegram gateway, allowing the operator to delegate complex multi-step workflows from any device.

The agent is purpose-built around three principles:

1. **Execute first, explain after** — every reply is immediately actionable, not theoretical advice.
2. **Persistent context** — long-term memory of the operator's preferences, environment, tools, and ongoing projects survives across sessions.
3. **Skill-based composition** — recurring procedures are crystallized into reusable skill files that the agent loads on demand.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Telegram Gateway                         │
│              (mobile-first, voice + text)                    │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│                       Hermes Agent                           │
│   Tool router · Memory store · Skill registry · Cron        │
└────────────────────────────┬────────────────────────────────┘
                             │
            ┌────────────────┼────────────────┐
            │                │                │
┌───────────▼─────────┐  ┌───▼─────┐  ┌──────▼───────────┐
│   LLM Providers     │  │ Skills  │  │  Tool Surface    │
│ ───────────────     │  │ ─────── │  │ ───────────────  │
│ • Claude Sonnet 4.7 │  │ 9+      │  │ • Terminal       │
│ • OpenClaw routing  │  │ skills  │  │ • Browser (CDP)  │
│ • Local fallbacks   │  │ on disk │  │ • CloakBrowser   │
└─────────────────────┘  └─────────┘  │ • Web search     │
                                       │ • File I/O       │
                                       │ • Wallet (EVM+   │
                                       │    Solana RPC)   │
                                       │ • X/Twitter API  │
                                       │ • Gmail OAuth    │
                                       └──────────────────┘
```

## Capabilities

### Browser automation
Two complementary engines, chosen per task:

- **CloakBrowser stealth Chromium** — for sites with anti-bot detection (Cloudflare Turnstile, fingerprint checks). Handles humanized typing, behavioral pacing, identity-based persistent profiles.
- **Real Chrome via CDP** — connects to user's host Chrome over DevTools Protocol when behavioral fingerprinting can't be defeated by stealth alone (e.g. account-level X login). WSL → Windows host bridge.

### Wallet operations
Direct on-chain control across EVM and Solana:
- Token swaps, bridges, mints, transfers
- x402 recurring payment authorization (with whitelist + per-merchant confirmation)
- Multi-RPC redundancy (Alchemy + public fallbacks)

### X/Twitter orchestration
Cookie-based session reuse, post + verification (against shadowban), like/RT/follow, reply detection. Includes auto-recovery flow for cookie expiry.

### Email infrastructure
- Gmail OAuth Desktop app for code extraction (verification emails auto-parsed)
- addy.io catch-all alias for one-time signups (no need to pre-create aliases)
- Automated verification-code submission to in-flight forms

### Airdrop / waitlist automation
End-to-end pipeline: discovery → form recon → field analysis → captcha handling → submission → on-page verification → state tracking.

## Skill library

Karen's procedural memory lives in `skills/` as Markdown files with YAML frontmatter. Each skill captures: trigger conditions, prerequisites, numbered steps with exact commands, pitfalls observed in production, and verification recipes.

Currently published (sanitized) skills:

| Category | Skill | Purpose |
|---|---|---|
| automation | `airdrop-waitlist-flow` | End-to-end airdrop submission via stealth Chromium |
| automation | `cloakbrowser-stealth-automation` | Browser automation patterns for anti-bot sites |
| automation | `wsl-cdp-browser-automation` | WSL → Windows Chrome bridge over DevTools Protocol |
| automation | `x-cloakbrowser-login` | X/Twitter login with humanized behavioral patterns + shadowban detection |
| automation | `account-creation-automation` | New account signup with fallback to guided manual flow |
| automation | `google-account-automation` | Google account creation with Playwright |
| credential-management | `credential-management` | Secure credential referencing pattern (no inline secrets) |

Skills are loaded on-demand based on user intent — not preloaded — to keep context windows small and focused.

## Tech stack

- **Runtime:** WSL (Ubuntu 24.04) on a Windows 11 host laptop
- **Agent framework:** Hermes Agent (custom configuration via OpenClaw persona)
- **Primary LLM:** Claude Sonnet 4.7 (Anthropic)
- **Fallback / cost-routing:** Planned MiMo-V2.5-Pro + DeepSeek + GPT-4-class
- **Browser engines:** CloakBrowser (stealth Chromium fork), Playwright over CDP
- **Languages:** Node.js (browser scripts, ESM), Python 3.11+ (Hermes core, signing flows)
- **Auth & secrets:** Disk-only credential files at `~/.agent/credentials/*.{env,json}` chmod 600 — no env-vars, no inline strings, never committed

## Multi-LLM routing strategy

Karen routes tasks to the most cost-effective model that meets the quality bar:

| Task type | Model preference | Why |
|---|---|---|
| Long reasoning + code | Claude Sonnet 4.7 | Highest quality on complex multi-step tasks |
| Indonesian conversation + tone | MiMo-V2.5-Pro (planned) | Native CN-bilingual base, strong Asian language polish |
| Skill writing + docs | MiMo-V2.5-Pro (planned) | Long-form structured output |
| Simple lookups / classification | Local + cheaper providers | Cost optimization for high-volume routine tasks |
| Airdrop pipeline orchestration | Claude (decision) + cheaper exec | Hybrid — strategic vs mechanical |

This is an active area where a Token Plan grant would directly extend Karen's reach: routine routing (form parsing, content classification, status summaries) is currently bottlenecked on cost rather than capability.

## Production usage

Karen is in active daily use by the operator for:

- **Airdrop hunting** — multiple completed campaigns including Project-A, Project-B (whitelist secured), Project-C, Project-D
- **Whitelist tracking** — persistent state file tracks active campaigns, deadlines, action requirements
- **Telegram-first remote ops** — operator instructs from mobile, Karen executes on home server
- **Voice mode** — TTS reply for hands-free workflows
- **Cron jobs** — scheduled monitoring (Gmail polling, airdrop tracker refresh, notification routing)

## Why I'm applying for Xiaomi MiMo Token Plan

Two concrete asks:

1. **Cost-routing layer** — Karen's secondary tasks (form field classification, airdrop site recon parsing, daily activity summaries, content variants) currently route to Claude Sonnet because the routing layer is single-provider. A Token Plan would let me wire MiMo-V2.5-Pro as the cheap-tier executor while keeping Claude for the hard reasoning. This unlocks 5-10x more routine workflow per dollar.

2. **Indonesian-language polish** — Karen's primary operator (and target user community) is Indonesian. Claude's Indonesian is competent but stiff for casual `lu/gue` conversation. MiMo-V2.5 is a serious candidate for handling the Indonesian conversational layer because of its bilingual training base. I want to A/B test it for the conversational + content-generation paths.

Concrete deliverables planned within 30 days of grant:

- New routing skill `mimo-routing` documenting which task classes go to MiMo vs Claude vs DeepSeek with measured cost-per-task
- Public benchmark of MiMo-V2.5 on Indonesian conversational quality (vs Claude Sonnet baseline)
- Integration of MiMo as a configurable fallback model in the OpenClaw persona, contributed back to the framework

## Repository layout

```
.
├── README.md                  # this file
├── LICENSE                    # MIT
├── architecture/              # diagrams + design notes
│   └── overview.md
├── skills/                    # sanitized SKILL.md files
│   ├── automation/
│   │   ├── airdrop-waitlist-flow/
│   │   ├── cloakbrowser-stealth-automation/
│   │   ├── wsl-cdp-browser-automation/
│   │   ├── x-cloakbrowser-login/
│   │   ├── account-creation-automation/
│   │   └── google-account-automation/
│   └── credential-management/
└── examples/                  # selected scripts (sanitized)
    ├── cdp-show-window.js     # WSL → Windows Chrome window control
    ├── cookie-extractor.js    # X/Twitter cookie harvesting via CDP
    └── airdrop-flow-template.js  # generic waitlist submission skeleton
```

## Status

This repository is a public showcase of Karen's architecture and skill library. The actual operating instance runs privately on the operator's home server with full credentials and is not distributed.

For collaboration, integration ideas, or grant evaluator review: contact via the email associated with this submission.

---
*Last updated: May 2026*
