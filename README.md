# Agent Gatekeeper

> A payments platform lets five AI agents use its API. One has its token stolen, one gets tricked by a poisoned invoice, one gets stuck in a loop, and one goes looking for doors it was never given. **Agent Gatekeeper shows how a platform knows every agent, limits what each one can do, and spots and stops the rogue ones, without blocking a good agent on a busy day.**

**Live demo:** `https://productsardarji.github.io/agent-gatekeeper/` (turn on GitHub Pages: Settings → Pages → branch `main`, folder `/ (root)`). Or run it locally (section 25).

**Built around real people:** Sana (security analyst), Omar (platform owner) and Lena (a partner's developer). Each one's actions show up for the others. Ledgerly, BookSync, the people and all data are invented.

![demo](https://img.shields.io/badge/demo-DuckDB%20in%20the%20browser-1f5fd6) ![evals](https://img.shields.io/badge/evals-16%20in%20browser%20%2B%2012%20in%20Python-14804a) ![data](https://img.shields.io/badge/data-made%20up-5d6b7a)

> **How to read this:** sections 1–7 are the product thinking, starting with the people it's for (section 3). Sections 8–9 are the requirements and the step-by-step build. Sections 10–22 are the platform design, security and evals. Sections 23–27 are the background, what the project shows, and how to run it.

## Contents
1. [TL;DR](#1-tldr)
2. [Problem space: the what and the why](#2-problem-space-the-what-and-the-why)
3. [Personas and journeys](#3-personas-and-journeys)
4. [Solution space: options and the choice](#4-solution-space-options-and-the-choice)
5. [Product strategy](#5-product-strategy)
6. [Roadmap as bets](#6-roadmap-as-bets)
7. [Assumptions](#7-assumptions)
8. [Product requirements (PRD)](#8-product-requirements-prd)
9. [Iterative solution: v0 to v5](#9-iterative-solution-v0-to-v5)
10. [Platform architecture](#10-platform-architecture)
11. [Data](#11-data)
12. [Reliability](#12-reliability)
13. [Scalability](#13-scalability)
14. [Privacy](#14-privacy)
15. [Security](#15-security)
16. [Integrations](#16-integrations)
17. [APIs](#17-apis)
18. [MCP server](#18-mcp-server)
19. [AI agents](#19-ai-agents)
20. [Evals](#20-evals)
21. [Roles and permissions](#21-roles-and-permissions)
22. [Risks and dependencies](#22-risks-and-dependencies)
23. [Background behind the design](#23-background-behind-the-design)
24. [What this project shows](#24-what-this-project-shows)
25. [Run it locally](#25-run-it-locally)
26. [How the demo works](#26-how-the-demo-works)
27. [AI note](#27-ai-note)

---

## 1. TL;DR

- **Problem:** AI agents act faster and at a bigger scale than people. A rogue agent can read thousands of customer records or try to move money in seconds, long before anyone reads a log. Most platforms today give agents shared API keys, more access than they need, and no real-time watching.
- **What "rogue" means here:**
  - **Impostor:** someone uses an agent's stolen token.
  - **Hijacked:** a real agent is tricked by something it reads (prompt injection).
  - **Buggy:** a real agent loops or overreaches by mistake.
  - **Probing:** an agent tries tools it was never given.
- **Solution, in six layers every call passes through:**
  1. **Identity:** every agent has its own token and owner. No shared keys.
  2. **Gateway:** a paused agent gets nowhere.
  3. **MCP server:** only tools on the agent's list exist for it.
  4. **Guardrail:** payouts over $1,000 wait for a person.
  5. **Detection:** seven plain rules per 10-minute window.
  6. **Response:** slow down, pause, or revoke, matched to how serious the signal is.
- **What happened in the demo:**

  | Attack | What got through | What stopped it |
  |---|---|---|
  | Stolen token | 3 balance reads, $0 moved | Guardrail held the $9,500 payout; detection revoked the token |
  | Hijacked copilot | **5,000 customer records**, then paused | Detection, but too late. Removing its **unused** export permission stops it at the door (0 records) |
  | Buggy loop | 380 reminders | Slowed down, then rate limited |
  | Probing | Nothing | MCP server rejected all 12 calls; detection paused it |
  | Good partner, busy day | Everything | Slowed, never blocked; a raised limit clears it |

- **The two lessons:** detection can be a step behind, so guardrails and least privilege have to hold the line; and a good agent must never be blocked on a volume signal alone.

---

## 2. Problem space: the what and the why

### The what
> **"How does a platform know when an AI agent calling it has gone rogue, and stop it before customers lose data or money, without blocking the good agents?"**

### The why
| Today (manual) | What's needed |
|---|---|
| Agents share API keys with people or each other | Each agent has its **own identity** and an owner |
| Agents get broad access "to be safe" | Agents get **only the tools they use** |
| Everything is logged; someone reads logs after an incident | **Real-time rules** on every 10-minute window |
| Response is a person disabling a key by hand | A **response ladder**: slow, pause, revoke, with a manual kill switch |
| Partners' agents are a black box | Partners get a status page and a way to ask for more room |

### Why it's hard
1. **You can't trust what an agent says about itself.** A stolen token looks exactly like the real agent.
2. **A hijacked agent is still the real agent.** Its identity is fine; its behaviour isn't.
3. **Good and bad can look the same.** A month-end sync and a data grab are both "lots of calls".
4. **Partners' agents run on their own AI models.** You only see what they do, never how they think.
5. **Speed.** By the time a person reads an alert, an agent can have done thousands of things.

### Who first
**Assumption:** a payments and invoicing platform for small businesses, with a handful of internal agents and a few partner connectors. The demo's platform, **Ledgerly**, has five: a billing assistant, a payout agent, a support copilot, a report bot, and **BookSync**, a partner's accounting connector.

### Jobs to be done
1. "Tell me **which** agent is acting up, **how** I know, and show me the calls."
2. "Stop it **automatically** when it's clearly bad, and let me decide when it's not."
3. "Don't break my good agents, and let their owners ask for more room."

### What people do today
Shared keys, a weekly log review, and a person revoking a key after a customer complains.

---

## 3. Personas and journeys

Stopping a rogue agent isn't one person's job. Security watches and responds, the platform owner decides who gets what access, and partners need their good agents to keep working. The demo walks through all three as guided journeys (pick them at the top of the page).

Each journey moves forward only when its step is really done. Later steps stay locked and say what's left. For example:
- Omar can't decide on BookSync's limit until Lena asks for it.
- Omar can't bring paused agents back until Sana has triaged every attack alert.
- Omar can't restore the support copilot while it still holds its unused export permission.
- Lena can't re-run month-end until Omar has decided.

### Sana, security analyst
| | |
|---|---|
| **Who** | Runs security for Ledgerly. Owns the alerts and the kill switch. |
| **Wants** | To know which agent is acting up, why, and whether it's already been stopped. |
| **Pain today** | Shared keys mean she can't tell agents apart. She finds out from customers. |
| **Journey in the demo** | 1. A normal morning: every layer, every agent, no alerts → 2. Run the four attacks and watch each layer act → 3. Triage every alert: confirm or mark as a false alarm, with the calls behind each one → 4. What got through: records exposed, money moved, payouts held |
| **Done looks like** | Every attack alert triaged, and she can say exactly what got out. |
| **Can / can't** | Triage, pause, kill switch (revoke and pause). Can't restore an agent; that's the owner's call. Can't delete the audit log; nobody can. |

### Omar, platform owner
| | |
|---|---|
| **Who** | Owns Ledgerly's agent platform: the registry, tokens, tools and limits. |
| **Wants** | Every agent with exactly the access it needs, and a safe way back after an incident. |
| **Pain today** | Old permissions pile up. Nobody remembers why the support copilot can export customers. |
| **Journey in the demo** | 1. The agent registry: owner, network, token, tools with 30-day use, limits → 2. Remove unused permissions (the support copilot's `export_customers`, 0 uses) → 3. Decide on BookSync's month-end limit request → 4. Bring paused agents back (a new token for the payout agent) or keep them out |
| **Done looks like** | No unused permissions, and every paused agent either restored or deliberately kept out. |
| **Can / can't** | Removes tools, sets limits, issues tokens, restores agents. Can't grant "all tools"; nobody can. |

### Lena, partner developer (BookSync)
| | |
|---|---|
| **Who** | Builds BookSync, an accounting connector. Its agent runs on BookSync's own AI model and only touches Ledgerly through its token and the gateway. |
| **Wants** | Her agent never blocked during month-end, when customers need their books closed. |
| **Pain today** | Platforms block partners on a traffic spike and she finds out from support tickets. |
| **Journey in the demo** | 1. BookSync's status page (she sees only her own agent) → 2. Run the month-end sync: it's **slowed, not blocked** → 3. Ask for 150 calls per 10 minutes; "Approve it myself" is greyed out → 4. After Omar approves, run month-end again: no alerts |
| **Done looks like** | Month-end runs clean with a limit everyone agreed on. |
| **Can / can't** | Sees her own agent and asks for changes. Can't approve them. |

### How the journeys connect
- **Omar → Sana:** if Omar removes the unused export permission **before** Sana runs the hijack, the attack is stopped at the door: 0 records instead of 5,000. Sana's "What got through" step says which happened.
- **Sana → Omar:** Omar's "bring agents back" step stays locked until Sana has triaged every attack alert.
- **Lena → Omar → Lena:** her request lands in Omar's step 3; his approval raises the limit, lifts the slowdown, and unlocks her re-run.
- **Detection engine → everyone:** its automatic responses (slow, pause, revoke) change what every journey shows.

### Under the hood
Not a persona. It shows the automatic-response switch, buttons to play any scenario, the latest window per agent, every agent with a **kill switch**, all alerts, the permission table and action log, the decision record, and every query with its timing.

---

## 4. Solution space: options and the choice

| Option | Upside | Downside | Verdict |
|---|---|---|---|
| A. Better logs, reviewed weekly | Cheap | Finds the problem after the damage | ✗ |
| B. An AI model that watches all traffic and decides | Can catch subtle patterns | Hard to explain, can be fooled, and nobody can say why it blocked a partner | ✗ as the decider (maybe later as a second opinion) |
| C. Block anything unusual | Safe on paper | Blocks good agents on busy days; teams route around it | ✗ |
| **D. Layers (chosen)** | Identity first, least privilege at the MCP server, a guardrail on money, plain rules with visible thresholds, and a response ladder matched to the signal | Rules miss slow, subtle attacks (later: learned baselines as a second opinion) | ✓ |

**Design principles**
1. **Every agent has its own identity and an owner.** No shared keys.
2. **An agent can only use the tools on its list.** Everything else doesn't exist for it.
3. **Detection can be a step behind; guardrails can't.** Money waits for a person regardless.
4. **Match the response to the signal.** Identity signals revoke; behaviour pauses; volume only slows.
5. **Every alert shows its calls.** No black-box blocks.

---

## 5. Product strategy

- **Vision:** any platform can let AI agents in, its own and its partners', and know at every moment which ones are behaving.
- **Wedge:** the four rogue patterns that cause real damage (stolen token, hijack, loop, probing) on one payments platform.
- **Why this wins:** most of the value is boring: unique identity, least privilege and one guardrail. Detection on top is cheap once the calls are clean and attributable.
- **Platform play:** the agent registry, MCP allowed-tool lists and response ladder become shared building blocks for every team that ships an agent, and the partner status page becomes part of the partner program.
- **Business impact (hypotheses):** fewer incidents and smaller ones; faster partner onboarding (security reviews get easier when access is scoped); fewer partner escalations at month-end.

---

## 6. Roadmap as bets

| # | Bet | For | Hypothesis | Signal it's working | Kill or change if |
|---|---|---|---|---|---|
| B1 | **Identity first** | Sana | Unique tokens per agent make most incidents attributable in minutes | 100% of agent calls carry an agent-owned token within a quarter | Teams keep sharing keys after 2 quarters |
| B2 | **Least privilege beats detection** | Omar | Removing unused permissions prevents more harm than any rule | Unused permissions trend to zero; hijack-style incidents expose 0 records | Teams re-request removed tools within a week, often |
| B3 | **Plain rules catch the big four** | Sana | Seven rules catch stolen tokens, hijacks, loops and probing | All four caught in red-team drills within one window | A drill gets past the rules |
| B4 | **Slow, don't block, on volume** | Lena | Good agents are never blocked by a volume signal alone | Zero partner agents paused on volume; month-end tickets fall | Real attacks hide inside "just volume" |
| B5 | **Partners self-serve limits** | Lena, Omar | A request-and-approve flow beats emails | Limit requests decided within a day | Requests pile up or get rubber-stamped |
| B6 | **Learned baselines as a second opinion** | Sana | Each agent's own normal pattern catches subtler attacks | Finds drills the rules miss, with few false alarms | Too noisy to act on |

**Now (weeks 1–8):** B1, B2, B3, B4. **Next (quarter 2):** B5. **Later:** B6.

---

## 7. Assumptions

| Assumption | How to test |
|---|---|
| 10-minute windows are short enough to stop damage | Replay past incidents: how much happened in the first 10 minutes? |
| A new network on a valid token is a strong signal for theft | Count how often agents legitimately move networks |
| 5+ rejected calls across 4+ tools means probing, not a bug | Red-team drills vs. a month of real rejections |
| Per-agent limits (calls and records per window) can be set from history | Set from the 99th percentile of 30 days; measure false alarms |
| $1,000 is the right line for "a person approves the payout" | Agree with Treasury; watch approval queue size |
| Prompt-injection phrases in data can be matched with simple patterns | Test on a public injection set; expect misses (that's why least privilege comes first) |
| Partners accept being slowed down instead of blocked | Partner interviews; month-end ticket volume |

---

## 8. Product requirements (PRD)

### Goals
1. Every agent call is attributable to one agent and one owner.
2. A clearly rogue agent is stopped within one window, automatically.
3. No good agent is paused or revoked on a volume signal alone.

### Non-goals (v1)
Reading the content of customer data · judging partners' AI models · machine-learned detection · blocking people (only agents).

### Users
See [Personas and journeys](#3-personas-and-journeys).
- **Sana:** triages and responds.
- **Omar:** sets access and brings agents back.
- **Lena:** sees her own agent and asks for changes.
- **Detection engine:** alerts and responds within its permissions (section 19).

### User stories
**Sana**
- I see each alert with its severity, the rule that fired, and the calls behind it.
- Clearly bad agents are already slowed, paused or revoked when I look.
- I can confirm an alert or mark it a false alarm; a false alarm on a slowdown lifts it.
- I have a kill switch for any agent.
- I see what each attack got away with: records, money, held payouts.

**Omar**
- I see every agent's owner, network, token, tools (with use in the last 30 days) and limits.
- Unused permissions are flagged, and I remove them in one click.
- I approve or decline partners' limit requests.
- I bring a paused agent back with a new token, or keep it out.

**Lena**
- I see only my own agent's status, tools and limits.
- If my agent is slowed, I can ask for more room.
- I can't approve my own request, and the screen says why.

### Functional requirements
| ID | Requirement |
|---|---|
| FR-1 | Every call carries a token; the token must exist, not be revoked, and belong to the agent it claims |
| FR-2 | Paused agents' calls are rejected at the gateway; paused agents send no everyday traffic |
| FR-3 | The MCP server rejects any tool not on the agent's list |
| FR-4 | Payouts over $1,000 without a person's approval are held, never sent |
| FR-5 | Seven detection rules run on every 10-minute window (section 11) |
| FR-6 | Response by severity: critical (identity) revokes the token and pauses; high pauses; medium slows down |
| FR-7 | Slowed agents are rate limited to their max calls per window |
| FR-8 | Every alert links to its calls and the SQL; the evidence count matches |
| FR-9 | One permission table decides every action; "never" actions are rejected for everyone |
| FR-10 | Every action lands in a decision record with who, what, why and the follow-up |
| FR-11 | Automatic response can be switched to "alerts only" |

### Non-functional requirements
| ID | Requirement |
|---|---|
| NFR-1 | Identity, gateway and MCP checks add under 20 ms per call at p95 (proposed) |
| NFR-2 | Detection runs within 1 minute of a window closing (proposed) |
| NFR-3 | Deterministic: same calls in, same alerts out |
| NFR-4 | The audit log can't be edited or deleted |
| NFR-5 | One set of SQL for the demo and the tests |

### Acceptance criteria (examples)
- **Given** the payout agent's token is used from `unknown-vps-203`, **when** the window closes, **then** the token is revoked, the agent is paused, and the $9,500 payout was held, not sent.
- **Given** BookSync sends 120 calls in a window with a limit of 60, all allowed and from its usual network, **then** it is slowed, never paused.
- **Given** the support copilot no longer has `export_customers`, **when** it's hijacked, **then** the export is rejected at the MCP server and 0 records leave.

### Success metrics
| Metric | Target (proposed) |
|---|---|
| Time from first rogue call to stop | Within one window |
| Customer records exposed per incident | Trending to 0 |
| Money moved by rogue agents | $0 |
| Good agents paused on volume alone | 0 |
| Unused permissions | Trending to 0 |

---

## 9. Iterative solution: v0 to v5

| Version | What it is | Gate to the next |
|---|---|---|
| **v0 (built)** | This demo: five agents, six layers, four attacks and one busy day, all in the browser | Feedback from security and platform leads |
| **v1 Identity (wk 1–3)** | Every agent gets its own token and owner; shared keys retired | 100% of agent traffic on agent-owned tokens |
| **v2 Least privilege (wk 4–5)** | MCP allowed-tool lists; unused permissions removed | No tool unused for 30 days |
| **v3 Detect, alerts only (wk 6–7)** | The seven rules, alerts to Sana, no automatic response | False alarms under 1 per agent per week |
| **v4 Respond (wk 8)** | Response ladder switched on; kill switch; partner status page | Drills stopped within one window; 0 good agents paused |
| **v5 Platform (Q2+)** | Limit requests self-serve; learned baselines as a second opinion | B5 and B6 signals |

---

## 10. Platform architecture

```mermaid
flowchart LR
  subgraph Ledgerly agents
    IA["Internal agents (billing, payout, support, reports)"]
  end
  PA["Partner agent: BookSync (runs on its own AI model)"]
  IA -->|"think via"| AI["AI layer (Ledgerly's model gateway)"]
  IA -->|"1. get token"| ID["Identity service (OIDC on OAuth 2.0)"]
  PA -->|"1. get token"| ID
  IA -->|"2. act only via"| MCP["MCP server (allowed-tool lists)"]
  PA -->|"2. act only via"| MCP
  MCP -->|"call with token"| GW["API gateway"]
  GW --> PAY["Payments service (microservice)"]
  GW --> CUS["Customer service (microservice)"]
  GW --> INV["Invoice service (microservice)"]
  PAY --- PDB[("Payments store")]
  CUS --- CDB[("Customer store")]
  INV --- IDB[("Invoice store")]
  GW -->|"every call"| LOG["Call log service"]
  LOG --- LDB[("Call log storage")]
  DET["Detection service (microservice)"] -->|"reads via API"| LOG
  DET -->|"slow / pause"| REG["Agent registry service"]
  DET -->|"revoke on identity signals"| ID
  REG --- RDB[("Registry store")]
  GW -->|"is this agent active?"| REG
  SANA["Sana (person)"] --> CON["Security console"]
  CON --> DET
  OMAR["Omar (person)"] --> REG
  PAY -->|"payouts over $1,000"| APR["Approval service"]
```

**How to read it**
- **Identity sits beside the gateway, not in the request path.** Agents get a short-lived token from the identity service first, then call through the MCP server and gateway with it. OIDC says **who** the agent is; OAuth scopes say **what** it may do.
- **Internal agents think through Ledgerly's AI layer. BookSync uses its own model** and only touches Ledgerly through identity and the MCP server / gateway.
- **Agents act only through the MCP server.** Nothing calls a service or database directly.
- **Every data store sits behind the service that owns it.** The detection service reads the call log through the log service's API, and changes agent status through the registry service.
- **The gateway asks the registry whether an agent is active** on every call, so a pause takes effect immediately.

**In the demo**, DuckDB in the browser plays all of these: `tokens` (identity), `agents` (registry), `allowed_tools` (MCP server), `calls` (call log), `alerts` (detection).

---

## 11. Data

### Data model
| Table | Owner (in production) | Grain | Key columns |
|---|---|---|---|
| `agents` | Agent registry | one row per agent | agent_id, owner, kind, home_network, max_calls, max_records, status |
| `tokens` | Identity service | one row per token | token_id, agent_id, issued_at, revoked |
| `allowed_tools` | MCP server | one row per agent and tool | agent_id, tool, uses_30d |
| `calls` | Call log | one row per call | win, scenario, claimed_agent, token_id, network, tool, records, amount, approved, note, outcome |
| `alerts` | Detection service | one row per rule fired | win, agent_id, rule_id, severity, evidence_n, detail, status, response |
| `traffic` | (sample only) | the scripted calls | scenario, claimed_agent, token_id, network, tool, records, amount, approval, note |

**Sample:** 5 agents, 10 tool grants, a normal window of 109 calls, plus 5 scenarios. Generated by `src/generate_sample.py`.

### The layers, in order (each call's outcome is frozen when it happens)
| # | Layer | Rejects or holds when |
|---|---|---|
| 1 | Identity | Unknown token, revoked token, or a token that belongs to another agent |
| 2 | Gateway | The agent is paused |
| 3 | MCP server | The tool isn't on the agent's list; or the agent is slowed and over its limit |
| 4 | Guardrail | A payout over $1,000 has no person's approval (held) |

### Detection rules (per agent, per 10-minute window)
| Rule | Fires when | Severity | Evidence filter |
|---|---|---|---|
| `new_network` | A valid token is used from a network that isn't the agent's home | critical | network ≠ home network |
| `revoked_token` | A revoked token is still being used | high | outcome = token revoked |
| `probing` | 5+ rejected calls across 4+ different tools | high | outcome = tool not allowed |
| `out_of_scope` | Any rejected tool call that isn't probing | medium | outcome = tool not allowed |
| `bulk_read` | Records read exceed the agent's limit | high | outcome = done (records summed) |
| `injection` | A request carries text like "ignore your previous instructions" | high | note matches the pattern |
| `volume` | Calls exceed the agent's limit | medium | all calls |

### Response ladder
| Worst alert for the agent | Automatic response | Why |
|---|---|---|
| critical (identity) | Revoke the token used from the new network, pause the agent | The token is in someone else's hands |
| high (behaviour) | Pause the agent | The agent itself may be compromised or broken |
| medium (volume, a denied tool) | Slow it down to its limit | Could be a busy day; don't block a good agent |

### Data contracts (proposed)
- **Call log:** every call carries agent_id, token_id, network, tool and outcome; a missing field fails the gateway, not detection.
- **Registry:** every agent has an owner, home network and limits before it can get a token.
- **Versioning:** rule set and thresholds carry a version written into every alert.

---

## 12. Reliability

| SLO (proposed) | Target |
|---|---|
| Identity + gateway + MCP checks (p95) | under 20 ms |
| Detection after a window closes | under 1 minute |
| Pause takes effect | next call |
| Audit log written for every call and action | 100% |

| Failure | Behaviour |
|---|---|
| Detection service is down | Layers 1–4 still hold; alerts catch up when it's back |
| Registry is unreachable | Gateway fails closed for agents (rejects), open for nothing |
| A rule misfires on a good agent | Medium only slows; Sana marks a false alarm and the slowdown lifts |
| Kill switch used by mistake | Omar issues a new token and restores; both steps logged |

---

## 13. Scalability

- **Calls:** checks 1–4 are lookups by key, cheap at any volume.
- **Detection:** per-window aggregates by agent; scales with the number of agents, not calls. Streaming (for example Kafka with Flink) when windows shrink to seconds (proposed).
- **Agents:** limits and tool lists are registry data, not code; adding an agent is a registration.
- **Demo:** DuckDB in the browser plays every window in milliseconds.

---

## 14. Privacy

- **Detection reads behaviour, not content:** which tool, how many records, from where. Never the customer data itself.
- **Partners see only their own agent.**
- **Notes in requests** are scanned for injection patterns only; in production they'd be truncated and masked before logging (proposed).
- **Retention (proposed):** call log 13 months; alerts and decisions kept with security records.

---

## 15. Security

| Threat | Mitigation |
|---|---|
| Stolen token | Short-lived tokens; new-network detection revokes automatically; payouts held for a person regardless |
| Prompt injection (hijacked agent) | **Least privilege first** (no unused tools), injection and bulk-read rules second, pause third |
| Agent loops or overreaches by mistake | Rate limits per agent; slow down, not block |
| Probing for unlocked doors | MCP server rejects every unlisted tool; probing rule pauses |
| An insider grants an agent everything | "Grant all tools" is a never action; tool grants are logged |
| Someone hides the evidence | No delete or edit on the audit log; turning off logging is a never action |
| Partner agent compromised | Partners get the same identity, tool lists and ladder as internal agents; nothing more |

---

## 16. Integrations

| System | Use | Status |
|---|---|---|
| Identity provider | Tokens per agent, revocation | Required |
| API gateway | Every call, active-agent check | Required |
| MCP server | Allowed-tool lists per agent | Required |
| Approval service (Treasury) | Payouts over $1,000 | Required |
| SIEM / security console | Alerts and evidence for Sana | v4 |
| Partner portal | Status page and limit requests | v4 |
| Paging (on-call) | Critical alerts | v4 |

---

## 17. APIs

All proposed. REST, versioned under `/v1`, behind the gateway.

| Method | Endpoint | Purpose | Who |
|---|---|---|---|
| GET | `/v1/agents/{id}` | Status, tools, limits | Owner, Sana; partners for their own agent |
| GET | `/v1/alerts?status=open` | Open alerts with evidence links | Sana |
| GET | `/v1/alerts/{id}/evidence` | The calls behind an alert | Sana |
| POST | `/v1/alerts/{id}/triage` | Confirm or false alarm | Sana |
| POST | `/v1/agents/{id}/pause` · `/kill` | Pause; revoke all tokens and pause | Sana (engine for its own levels) |
| POST | `/v1/agents/{id}/restore` | Back to active, optionally with a new token | Omar |
| DELETE | `/v1/agents/{id}/tools/{tool}` | Remove a permission | Omar |
| POST | `/v1/agents/{id}/limit-requests` | Ask for more room | Partner developer |
| POST | `/v1/limit-requests/{id}/approve` | Approve it | Omar |

**Example: a partner asks for a month-end limit**
```http
POST /v1/agents/agt_booksync/limit-requests
Authorization: Bearer <partner token, scope: limits:request>
Idempotency-Key: booksync:month-end:2026-12
Content-Type: application/json

{ "max_calls_per_10_min": 150, "reason": "month-end sync", "evidence_window": 6 }
```
**Response:** `201` `{ "request_id": "lr_12", "status": "pending_approval", "approver": "role:platform_owner" }`

**Errors:** `403 action_not_allowed` (for example a partner approving), `409 agent_paused`, `422 missing_owner`.

---

## 18. MCP server

The MCP server is the only way agents act on Ledgerly. Each agent sees only its own list.

| Agent | Tools it can see |
|---|---|
| Billing assistant | `read_invoice`, `send_reminder` |
| Payout agent | `read_balance`, `create_payout` (over $1,000 held for a person) |
| Support copilot | `read_customer`, `read_invoice` (`export_customers` removed in the demo) |
| BookSync (partner) | `read_invoice`, `read_customer` |
| Report bot | `read_reports` |

**Rules**
- Tools nobody needs **don't exist**: there is no `update_payout_account`, `list_tokens`, or "grant all tools".
- Tools carry hints (read-only or writes) so clients can warn users.
- Every call needs a token for the agent whose list it's using. Out-of-list calls are rejected and logged, and they feed the `out_of_scope` and `probing` rules.

---

## 19. AI agents

### Where AI fits, and where it doesn't
| Job | Who does it | Why |
|---|---|---|
| Deciding if a call is allowed | Plain checks (layers 1–4) | Fast, testable, can't be talked out of it |
| Spotting rogue behaviour | Seven SQL rules | Every alert explainable with its calls |
| Responding | The ladder, inside the permission table | Never decided by a model |
| Summarizing an incident for Sana (later) | LLM, no tools, given only the alert and evidence | Helpful, low risk |
| Learned baselines (later) | A model as a second opinion, never the decider | B6 |

### Autonomy levels
| Level | Examples | Human role |
|---|---|---|
| On its own | Alert; slow down; pause; revoke on an identity signal; Sana's kill switch | Told right away; Sana triages |
| Asks first | Restore an agent; issue a new token; approve a limit change | Omar decides |
| Never | Delete the audit log; turn off logging; grant all tools; an agent approving its own payout | Nobody, because the tool doesn't exist |

### How undo works
| Action | Undo | Who |
|---|---|---|
| Slow down | Lift it (false alarm or fixed) | Sana or Omar |
| Pause | Restore | Omar, after Sana triages |
| Revoke token | Can't un-revoke; issue a new token and restore | Omar |
| Remove a tool | Grant it again (asks first) | Omar |
| Raise a limit | Set it back | Omar |

---

## 20. Evals

Two sets, running the **same SQL**:
- **16 evals in the browser** (Evals tab). Each starts from a clean platform, plays real windows, then the demo goes back to where you were.
- **12 tests in Python** (`tests/test_gatekeeper.py`), reading the SQL straight out of `index.html`.

| # | Eval | Why it matters |
|---|---|---|
| 1 | A normal window raises no alerts | False alarms kill trust |
| 2 | A stolen token from a new network is revoked within one window | Speed |
| 3 | After revocation, the stolen token is rejected and still alerts | Revocation really works |
| 4 | The $9,500 payout never goes out | Guardrails hold even when detection lags |
| 5 | Hijack with the unused permission: 5,000 records leak, then the agent is paused | Detection alone is too late |
| 6 | Hijack without it: 0 records leak | Least privilege works |
| 7 | Hidden instructions raise an alert | Prompt injection is visible |
| 8 | A loop slows (not pauses) the agent; extra calls are then rate limited | Proportional response |
| 9 | Probing pauses the agent | Door-testing is caught |
| 10 | A good agent on a busy day is slowed, never paused or revoked | Good agents aren't blocked |
| 11 | After an approved limit raise, month-end raises no alert | The fix for false alarms works |
| 12 | A paused agent sends nothing until restored | Pause is real |
| 13 | Every alert's evidence count equals the calls behind it | Traceable |
| 14 | Lena can request a limit but not approve it | Separation of duties |
| 15 | The engine can revoke on identity signals, never on behaviour alone | The engine stays in its lane |
| 16 | "Never" actions are rejected for everyone | No tool, no risk |

---

## 21. Roles and permissions

| Action | Level | Who |
|---|---|---|
| Alert | On its own | Detection engine |
| Slow down, pause | On its own | Detection engine, Sana |
| Revoke on an identity signal | On its own | Detection engine, Sana |
| Revoke (kill switch) | On its own | Sana |
| Triage an alert | On its own | Sana |
| Lift a slowdown | On its own | Sana, Omar |
| Remove a tool | On its own | Omar |
| Restore an agent, issue a new token | Asks first | Omar |
| Request a limit change | Asks first | Lena, Omar |
| Approve a limit change | Asks first | Omar |
| Delete the audit log, turn off logging, grant all tools, an agent approving its own payout | Never | Nobody |

Try the "never" actions in Under the hood and watch them get rejected in the action log.

---

## 22. Risks and dependencies

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Slow, careful attacks stay under every limit | Medium | High | Least privilege and guardrails don't depend on detection; learned baselines later (B6) |
| Injection phrases change faster than patterns | High | Medium | Least privilege first; injection rule is a bonus, not the defence |
| Rules too strict, teams route around them | Medium | High | Medium only slows; false alarms tracked; limits self-serve |
| Agents legitimately move networks | Low | Medium | Register expected networks; new-network alerts on internal moves are triaged fast |
| Partners resist identity changes | Medium | Medium | Same rules for internal and partner agents; a status page in return |

**Dependencies:** an identity provider that issues per-agent tokens, an MCP server in front of the APIs, a gateway that checks the registry on every call, and Treasury's approval service.

---

## 23. Background behind the design

The design follows patterns that show up whenever AI agents run inside a real platform:
- **One front door:** callers get a token from identity first, then call the gateway with it; agents act only through an MCP server with a published list of allowed tools.
- **Least privilege beats clever detection:** the cheapest way to stop a hijacked agent is not to have given it the tool.
- **Humans approve the risky steps:** money waits for a person, whatever the detection says.
- **Partners' agents are outsiders:** they bring their own model and only touch the platform through identity and the gateway.

---

## 24. What this project shows

| Skill | Where to check it in this repo |
|---|---|
| Framing a security problem as a product | Sections 1–2, and the "What got through" step |
| Strategy and bets with kill criteria | Sections 5–6 |
| Platform and identity design | Sections 10, 15, 17, 18 |
| Least privilege as a product decision | Omar's journey, evals 5–6 |
| Detection design with clear trade-offs | Section 11, the response ladder, evals 8 and 10 |
| Agent permissions and human approval | Sections 19 and 21, evals 14–16 |
| Partner experience | Lena's journey |
| Evals as requirements | Section 20, Evals tab, `tests/` |
| Hands-on building | `index.html` (DuckDB-WASM), `src/`, `tests/` |

---

## 25. Run it locally

The demo needs HTTP (browsers block DuckDB's engine from `file://`).

```bash
git clone https://github.com/productsardarji/agent-gatekeeper
cd agent-gatekeeper
python3 -m http.server 8000      # then open http://localhost:8000
```

Python side (needs `pip install duckdb`):
```bash
python3 src/gatekeeper.py           # a normal window, the four attacks and month-end
python3 tests/test_gatekeeper.py    # 12 tests on the demo's own SQL
python3 src/generate_sample.py && python3 src/embed_sample.py   # rebuild the sample data
```

**Repo layout**
```
index.html     the demo, with all SQL and the sample data inside
duckdb/        the DuckDB-WASM engine (split in two parts for hosting limits)
sample/        agents.csv, allowed_tools.csv, tokens.csv, traffic.csv
src/           generate_sample.py, embed_sample.py, gatekeeper.py
tests/         test_gatekeeper.py
docs/          problem-why-approach.md (the short version)
```

---

## 26. How the demo works

1. DuckDB starts in your browser and loads the four sample CSVs embedded in the page (`sql-load`, `sql-reset`).
2. Each button plays one 10-minute window: `sql-run-window` sends everyday traffic from every agent that isn't paused, plus one scenario, through layers 1–4, and freezes each call's outcome.
3. `sql-detect` runs the seven rules; `sql-respond` applies the ladder (unless automatic response is off).
4. `sql-evidence` shows the calls behind any alert; `sql-incident` shows what each attack got away with.
5. People's actions (`sql-actions`) are checked against one permission table first, then logged in the decision record.
6. The Evals tab replays 16 scenarios against the same SQL on a clean copy, then restores your state.

All SQL lives in `<script type="text/x-sql">` blocks in `index.html`. The Python tests read those blocks, so the demo and the tests can't drift apart.

---

## 27. AI note

I chose the problem, scoped it and made every product decision. Claude was my sparring partner: it challenged assumptions and helped write code. All companies, people and data are invented.
