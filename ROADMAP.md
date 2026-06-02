# Karen Development Roadmap

> Active development goals for Q2-Q3 2026

## Current Phase: Multi-LLM Routing & Cost Optimization

### Completed (May 2026)
- ✅ Core Hermes Agent integration with Telegram gateway
- ✅ Browser automation dual-engine (CloakBrowser + CDP)
- ✅ EVM + Solana wallet operations
- ✅ Airdrop automation pipeline (5+ campaigns completed)
- ✅ Credential management layer (secure disk-only pattern)
- ✅ Skill system with 9+ production skills

### In Progress (June 2026)
- 🔄 **GPT Pro / Codex integration** for autonomous code generation
  - Self-healing script generation for browser automation
  - Skill file authoring from natural language workflows
  - On-the-fly form parser generation from HTML snapshots
- 🔄 **Cost-routing layer** for multi-LLM orchestration
  - Task classification (reasoning-heavy vs mechanical)
  - Provider fallback chain (Claude → MiMo → DeepSeek → local)
  - Per-task cost tracking and optimization

### Planned (Q3 2026)

#### Phase 1: Advanced Code Generation (July)
**Why GPT Pro / Codex:**
- Current bottleneck: writing one-off automation scripts manually
- Target: agent generates browser scripts from task description alone
- Use case: "automate Project-X airdrop" → agent writes full Playwright script
- Enables 10x faster iteration on new campaigns

**Deliverables:**
- [ ] `code-gen` skill: prompt engineering patterns for Codex
- [ ] Self-testing harness: generated scripts run in sandbox, auto-fix on error
- [ ] Skill compiler: convert successful automation runs into reusable skills

#### Phase 2: Autonomous Debugging (August)
**Why GPT Pro:**
- Current: agent hits error → operator manually debugs → agent retries
- Target: agent reads error trace, generates fix, applies patch autonomously
- Critical for unmanned 24/7 operation

**Deliverables:**
- [ ] Error log ingestion + stack trace parsing
- [ ] Automated fix generation via GPT-4 Turbo with vision (for UI errors)
- [ ] Test-then-deploy pattern (verify fix before applying to production flow)

#### Phase 3: Multi-Agent Orchestration (September)
**Why GPT Pro:**
- Spawn specialized sub-agents for parallel task execution
- Example: while Agent-A handles airdrop-1, Agent-B monitors whitelist-2
- Requires strong reasoning to coordinate state + avoid conflicts

**Deliverables:**
- [ ] Task decomposition layer (parent agent → child workers)
- [ ] Shared state management (Redis-backed session store)
- [ ] Cost profiling per agent (which sub-task is token-heavy?)

---

## Technical Debt & Quality Gates

### High Priority
- [ ] Test coverage: browser automation flows (currently manual QA only)
- [ ] Error recovery: auto-restart on crash (systemd unit file)
- [ ] Monitoring: Prometheus metrics export for uptime tracking

### Medium Priority
- [ ] Skill versioning: track which skill version handled which campaign
- [ ] Credential rotation: automated OAuth refresh for Gmail/X
- [ ] Multi-profile airdrop: 5-account sybil-resistant coordination

---

## GPT Pro Integration Strategy

### Primary Use Cases (ranked by impact)

1. **Autonomous script generation** (browser automation)
   - Input: HTML snapshot + task description
   - Output: working Playwright/Puppeteer script
   - Value: 10x faster new-campaign onboarding

2. **Self-healing code** (error recovery)
   - Input: error trace + failing script
   - Output: patched script with fix explanation
   - Value: unmanned 24/7 operation feasibility

3. **Skill authoring** (procedural memory)
   - Input: conversation transcript of successful workflow
   - Output: structured SKILL.md with steps + pitfalls
   - Value: knowledge crystallization without manual documentation

4. **Natural language → SQL/API** (data layer)
   - Input: "show me airdrops ending this week"
   - Output: SQLite query against tracking DB
   - Value: operator queries state without schema knowledge

### Why Karen is ideal for GPT Pro evaluation

- **High tool-use complexity:** 15+ tools (browser, wallet, API, file I/O) with multi-step coordination
- **Real production load:** daily active use, not a toy demo
- **Cost sensitivity:** operator is self-funded; routing optimization is critical
- **Measurable impact:** can A/B test Codex vs manual scripting on campaign completion rate

---

## Long-Term Vision (2027+)

- **Community skill marketplace:** operators share sanitized skills (Reddit r/airdropalpha style)
- **Multi-user deployment:** Telegram bot serves 10+ operators with isolated state
- **Mobile companion app:** iOS/Android with push notifications + voice control
- **Cross-chain DeFi:** automated yield farming, LP rebalancing, MEV monitoring

---

*Roadmap last updated: June 2, 2026*
