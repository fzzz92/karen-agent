# Contributing to Karen

Karen is a personal operations agent in active development. While the production instance runs privately, the architecture and skill patterns are public for collaboration and learning.

## Development Setup

### Prerequisites
- WSL2 (Ubuntu 24.04+) or native Linux
- Node.js 20+ and Python 3.11+
- Hermes Agent framework ([installation guide](https://hermes-agent.nousresearch.com/docs))
- API keys for LLM providers (Anthropic Claude, OpenAI, etc.)

### Local Development
```bash
# Clone the repository
git clone https://github.com/fzzz92/karen-agent.git
cd karen-agent

# Install Hermes Agent (if not already installed)
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | sh

# Configure your LLM provider
hermes config set provider anthropic
hermes config set model claude-sonnet-4

# Load example skills
cp -r skills/* ~/.hermes/skills/

# Test skill loading
hermes skills list
```

## Skill Development

Skills are the core knowledge units in Karen. Each skill is a Markdown file with YAML frontmatter.

### Skill Template
```markdown
---
name: your-skill-name
description: One-line purpose
category: automation|credential-management|orchestration
tags: [browser, playwright, airdrop]
version: 1.0.0
---

## When to use this skill
- Trigger condition 1
- Trigger condition 2

## Prerequisites
- Required tool/credential 1
- Required tool/credential 2

## Steps

1. **First step** — exact command or description
   ```bash
   command here
   ```

2. **Second step** — with rationale
   ```javascript
   // code example
   ```

## Pitfalls
- Common error 1: how to detect, how to fix
- Common error 2: how to detect, how to fix

## Verification
How to confirm the workflow succeeded.
```

### Skill Guidelines
- **Be specific:** Include exact commands, not placeholders
- **Document failures:** Capture real errors observed in production
- **Include verification:** How to confirm success
- **Sanitize secrets:** Never commit credentials or API keys

## Code Contributions

### Browser Automation Scripts
Location: `examples/`

**Style guide:**
- Use modern ESM syntax (`import/export`)
- Include error handling with specific recovery steps
- Add inline comments for non-obvious timing/pacing decisions
- Test against anti-bot sites (Cloudflare, hCaptcha)

**Example structure:**
```javascript
// examples/your-automation.js
import { chromium } from 'playwright';

async function yourAutomation() {
  const browser = await chromium.launch({ headless: false });
  try {
    const context = await browser.newContext();
    const page = await context.newPage();
    
    // Your automation logic here
    
  } catch (error) {
    console.error('Automation failed:', error.message);
    throw error;
  } finally {
    await browser.close();
  }
}

yourAutomation();
```

### Architecture Documentation
Location: `architecture/`

**Topics welcome:**
- Design decisions and trade-offs
- Integration patterns (Hermes ↔ external tools)
- Performance optimizations
- Cost analysis (token usage per task type)

## Testing

### Manual QA Checklist
Before submitting automation scripts:

- [ ] Runs successfully on clean profile (no cached cookies/state)
- [ ] Handles common errors (network timeout, element not found)
- [ ] Pacing looks human (no instant form fills)
- [ ] Works with headless mode (if applicable)
- [ ] Sanitized: no hardcoded credentials or personal data

### Future: Automated Testing
Planned but not yet implemented:
- Playwright test suite for browser flows
- Mock servers for API testing
- Cost benchmarking harness

## Submitting Changes

### Pull Request Process
1. Fork the repository
2. Create a feature branch (`git checkout -b feat/your-feature`)
3. Commit with descriptive messages
4. Push to your fork
5. Open a PR with:
   - **Problem:** What workflow was broken/missing?
   - **Solution:** How does this change fix it?
   - **Testing:** How did you verify it works?
   - **Side effects:** Any risks or breaking changes?

### Commit Message Style
```
feat(skills): add X account creation automation

- Handles SMS verification via temporary number service
- Includes shadowban detection post-signup
- Tested on 5 fresh accounts, 4/5 success rate

Fixes #123
```

Prefixes: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`

## Areas Looking for Collaboration

### High Priority
1. **Codex integration patterns** — how to prompt GPT-4 for reliable automation script generation
2. **Error recovery strategies** — self-healing patterns for common browser automation failures
3. **Cost optimization** — task classification for multi-LLM routing
4. **Indonesian NLP** — better casual language understanding for `lu/gue` style

### Medium Priority
- Test coverage for existing skills
- Mobile companion app (React Native + Telegram bot API)
- Multi-user deployment patterns (state isolation, credential management)
- Cross-chain wallet operations (Solana, TON, Cosmos)

### Research / Experimental
- Multi-agent coordination (parallel task execution)
- Voice-first workflows (STT → agent → TTS)
- Visual debugging (screenshot diffs for automation failures)
- Adversarial testing (can Karen jailbreak its own guardrails?)

## Code of Conduct

### Principles
- **Assume competence:** contributors are adults who understand risks
- **Document, don't lecture:** explain trade-offs, let users decide
- **Respect privacy:** never request or share others' credentials/data
- **Credit generously:** acknowledge ideas and code sources

### Not Acceptable
- Submitting malicious code (data exfiltration, credential theft)
- Doxxing or harassment of community members
- Spamming issues/PRs with promotional content
- Violating platform ToS in public examples (private use is operator's choice)

## Questions?

- Open an issue for technical questions
- Start a discussion for architecture ideas
- Email for private collaboration inquiries

---

*Last updated: June 2, 2026*
