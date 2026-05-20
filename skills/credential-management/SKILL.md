---
name: credential-management
description: Secure credential storage and referencing pattern for agent operations
triggers:
  - user provides API keys, tokens, passwords, private keys
  - setting up new service accounts
  - configuring authentication
  - wallet setup
---

# Credential Management

## Core Pattern

**ALWAYS follow this sequence:**
1. User provides credential
2. Save to `~/.agent/credentials/<service>.<ext>`
3. Reference by PATH only in SOUL.md, memory, and chat
4. Never display raw credentials in responses

## Storage Structure

```
~/.agent/credentials/
├── wallet.env              # Crypto wallet private keys
├── x-cookies.json          # X/Twitter session cookies
├── x-2fa.txt              # X 2FA TOTP secret + backup codes
├── agent-email.env        # Agent email credentials
├── gmail-token.json       # Gmail OAuth refresh token
├── discord-token.json     # Discord bot token
└── github-pat.env         # GitHub personal access token
```

## File Naming Convention

- `.env` for simple key=value pairs
- `.json` for structured data (cookies, OAuth tokens)
- `.txt` for human-readable notes (backup codes, recovery info)

## Referencing in SOUL.md

✅ **CORRECT:**
```
Agent wallet credentials at ~/.agent/credentials/wallet.env
X account cookies at ~/.agent/credentials/x-cookies.json
```

❌ **WRONG:**
```
Private key: 0x123abc...
Token: ghp_abc123...
Password: MyPassword123
```

## Display in Chat

When user sends credentials:
- Acknowledge receipt
- Show masked version: `0x4b82...a313` or `ghp_***...***` or `P***d2!`
- Confirm file path where saved
- **NEVER echo full credential back in any context**

**CRITICAL (<date>):** User explicitly flagged raw credential display as dangerous security risk. Even when providing credentials for user's own use (login instructions, manual steps), ALWAYS mask or reference file path only. Raw passwords/keys/secrets in chat = immediate security violation.

**User workflow preference (<date>):** After agent saves credentials to file, user may want to delete their message containing the raw credentials for security. Agent should proactively suggest this: "Gw hapus ya biar aman" or similar, acknowledging the security practice without being pushy.

## Reading Credentials

Load from file when needed:
```javascript
import { config } from 'dotenv';
config({ path: '~/.agent/credentials/wallet.env' });
const privateKey = process.env.EVM_PRIVATE_KEY;
```

## Autonomy Rules in Memory

Store autonomy rules in memory entries, not in credential files:

**Pattern:**
```
Service at ~/.agent/credentials/<file>: [autonomy level].
Allowed autonomously: [actions].
Require permission: [restricted actions].
```

**Examples:**
- Wallet: "Full autonomous control. Allowed: swap, bridge, mint, transfer. Require permission: x402 recurring payments to non-whitelisted merchants."
- Email: "Allowed autonomously: service registrations, API keys, notifications. Require permission: sending to external humans not previously contacted."
- X/Twitter: "Full autonomous control. Allowed: post, reply, like, retweet, follow, search. Require permission: delete tweets with high engagement, change profile bio."

## Security Rules

1. **Never commit credentials** to git or public repos
2. **Never log credentials** to console or files that enter context
3. **Blur in screenshots** if showing terminal output
4. **Delete from chat history** if user requests (they should delete their message)
5. **Use environment variables** not hardcoded strings
6. **Reference by path** in memory and SOUL.md, never by content

## Pitfalls

- ❌ Storing credentials in SOUL.md "so I don't forget"
- ❌ Displaying full tokens in "confirmation" messages
- ❌ Saving credentials in project directories that might be shared
- ❌ Using credentials as command-line arguments (visible in process list)
