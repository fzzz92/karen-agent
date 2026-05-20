# Architecture Overview

This document describes Karen's runtime architecture, design decisions, and how the major components interact.

## Runtime topology

Karen runs as a long-lived Hermes Agent process inside a WSL2 (Ubuntu 24.04) instance on a Windows 11 host laptop. The agent itself is headless — operators interact through messaging gateways.

```
┌─────────────────── Operator devices ───────────────────┐
│                                                          │
│   📱 Telegram mobile        💻 Telegram desktop          │
│         │                          │                     │
└─────────┼──────────────────────────┼─────────────────────┘
          │                          │
          └────────────┬─────────────┘
                       │ (text + voice)
              ┌────────▼─────────┐
              │  Telegram Bot    │
              │  Gateway         │
              │  (Hermes plugin) │
              └────────┬─────────┘
                       │
        ┌──────────────▼──────────────┐
        │      Hermes Agent Core       │
        │ ┌──────────────────────────┐ │
        │ │ Tool router              │ │
        │ │ Memory manager           │ │
        │ │ Skill registry + loader  │ │
        │ │ Cron scheduler           │ │
        │ │ LLM provider router      │ │
        │ └──────────────────────────┘ │
        └────┬───────┬─────────┬───────┘
             │       │         │
   ┌─────────▼──┐ ┌──▼──────┐ ┌▼──────────────┐
   │ Persistent │ │ Skills  │ │ External tools │
   │  storage   │ │ on disk │ │   (see below)  │
   └────────────┘ └─────────┘ └────────────────┘
```

## Major components

### 1. Hermes Agent core
The orchestration layer. Receives natural-language instructions from the gateway, decides which tools to call, manages memory, and produces structured replies. Built on a configurable persona system (OpenClaw) that defines tone, decision policies, and routing rules.

### 2. Memory store
Two-tier persistent memory:
- **User profile** — who the operator is, their preferences, communication style. Auto-injected into every turn.
- **Agent notes** — environment facts, tool quirks, lessons learned. Also auto-injected.

Total memory budget is bounded (~7KB) to keep context windows tight. Long-form conversation history lives in a separate session search index that can be queried on demand.

### 3. Skill registry
Skills are reusable procedural knowledge stored as Markdown files with YAML frontmatter under `skills/`. Each skill has:
- Trigger conditions (when to load it)
- Prerequisites (commands, files, credentials)
- Numbered steps with exact commands
- Pitfalls observed in production
- Verification recipes

The agent loads skills on demand based on intent matching. Skills that are loaded but found to be outdated or wrong are patched immediately by the agent itself, keeping them current.

### 4. LLM provider router
Currently Claude Sonnet 4.7 is the primary reasoning model. The router is designed to support multiple providers with per-task routing — this is where MiMo-V2.5 is targeted to slot in for cost-optimized routine tasks (form parsing, content classification, daily summaries) while Claude handles strategic/multi-step reasoning.

### 5. External tool surface
Each tool is a discrete capability the agent can invoke:

| Tool | Purpose |
|---|---|
| Terminal | Execute shell commands in WSL |
| File I/O | Read/write/search files (preferred over `cat`/`grep`/`find`) |
| Web search | DuckDuckGo / SerpAPI for live information |
| Web extract | Fetch + markdown-convert URLs (incl. PDFs) |
| Browser (CDP) | Drive real Windows Chrome via DevTools Protocol |
| CloakBrowser | Stealth Chromium fork for anti-bot sites |
| Wallet | EVM + Solana on-chain operations |
| X/Twitter | Cookie-based session API access |
| Gmail OAuth | Auto-extract verification codes from email |
| Cron | Scheduled task runner |
| TTS | Voice replies for hands-free workflows |

### 6. Credential vault
All secrets live in `~/.agent/credentials/*.{env,json}` with chmod 600. Never inline in code, never in environment variables, never committed. Skills reference them by file path, not value. See `skills/credential-management/` for the pattern.

## Cross-platform bridge: WSL ↔ Windows

The agent runs in WSL but the operator's Chrome lives on Windows. Two bridging strategies:

### Strategy 1: WSLg + CloakBrowser (default)
For most browser tasks, Karen launches a headed CloakBrowser instance directly inside WSL using WSLg (built-in display server). The browser is invisible to the operator unless explicitly headed. Works well for sites that accept stealth Chromium fingerprints.

### Strategy 2: CDP to host Chrome (for hard sites)
Some sites (notably X/Twitter login) detect even well-tuned stealth fingerprints. For these, Karen connects to a real Chrome instance running on Windows over Chrome DevTools Protocol:

```
WSL Karen process
       │
       ▼
fetch http://<windows-host-ip>:9222/json
       │
       ▼
ws://<windows-host-ip>:9222/devtools/...
       │
       ▼
Real Windows Chrome (operator's browser fingerprint)
```

The operator manually performs the first login interactively, then Karen extracts the resulting cookies via CDP and persists them for headless reuse. Cookies last ~1 year barring logout.

See `examples/cdp-show-window.js` and `examples/cdp-extract-cookies.js` for working snippets.

## Workflow example: airdrop submission

A typical end-to-end pipeline:

1. **Discovery** — operator forwards a Telegram airdrop tip to Karen
2. **Recon** — Karen loads `airdrop-waitlist-flow` skill, fetches the campaign page, identifies form fields, captcha presence, social verification requirements
3. **Plan** — Karen replies with the action plan: which fields to fill, which X account to use, captcha handling strategy. Operator approves.
4. **Execution** — Karen launches CloakBrowser, fills form with humanized timing, handles Cloudflare Turnstile auto-solve, submits
5. **Verification** — Karen verifies the submission landed (URL change, success message, sometimes API health check)
6. **State update** — Karen appends to the local airdrop tracker file with project name, wallet used, timestamp, and outcome
7. **Notification** — operator gets a Telegram reply summarizing outcome + next-action items (e.g. "wait 7d for whitelist email")

If any step fails, Karen falls back to manual hand-off via Telegram (relay screenshot to operator's mobile, ask for one numeric/decision input, resume).

## Design principles

1. **Execute first, explain after** — operator gets working output immediately, with rationale appended
2. **Local-first credentials** — secrets never leave the host filesystem
3. **Reversibility scaling** — destructive ops require y/n confirmation; reversible ops proceed
4. **Skill mutability** — when a skill is found wrong during use, the agent patches it on the spot
5. **Mobile-first UX** — all flows must work from a phone, including via voice commands

## What this repo does not contain

This is a public showcase. The following are intentionally absent:
- Live credentials (wallet keys, OAuth tokens, cookies)
- Real wallet addresses or social handles
- The operator's `airdrop-tracker.md` with project participation history
- Personal memory contents
- Browser profile data
- Recon screenshots of specific airdrop campaigns

Everything in this repo is sanitized and meant to be illustrative. Running the scripts requires the operator to provide their own credentials following `skills/credential-management/`.
