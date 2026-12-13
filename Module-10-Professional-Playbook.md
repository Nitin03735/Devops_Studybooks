# Module 10 — The DevOps Professional Playbook

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Final module — the human + process side. What a DevOps/SRE engineer *actually does* day to day, how they work in cross-functional teams, run incidents, and present themselves in behavioral interviews.

---

## Table of Contents

1. [Day-to-Day Operational Activities](#1-day-to-day-operational-activities)
2. [Agile Ceremonies — a DevOps Lens](#2-agile-ceremonies--a-devops-lens)
3. [Cross-Functional Team Structure](#3-cross-functional-team-structure)
4. [Incident Management — Roles, Comms, Severity](#4-incident-management--roles-comms-severity)
5. [Post-Mortems & Root Cause Analysis](#5-post-mortems--root-cause-analysis)
6. [Change Management](#6-change-management)
7. [On-Call Hygiene](#7-on-call-hygiene)
8. [Metrics That Matter (DORA + SLOs)](#8-metrics-that-matter-dora--slos)
9. [Behavioral Interview Playbook (STAR + 25 Scenarios)](#9-behavioral-interview-playbook-star--25-scenarios)
10. [Leveling & Growth Guide](#10-leveling--growth-guide)

---

## 1. Day-to-Day Operational Activities

### 1.1 Morning Ritual (first 30 min)

A high-performing DevOps engineer **does not** start the day in their inbox. Open in this order:

1. **Status dashboards** — SLO burn, error rate, latency, deploy markers from last night.
2. **Alerts queue** — anything active? Anything auto-resolved but worth investigating?
3. **PagerDuty / on-call handoff notes** — what the overnight on-call saw and did.
4. **PR queue** — reviews owed (your 2-hour SLA to teammates is a trust-builder).
5. **Change calendar** — what's deploying today; any freeze window; any CAB meeting.
6. **Jira board** — ticket priorities, blockers; **then** stand-up.

### 1.2 Daily flow (example, 8h)

| Block | Activity |
|---|---|
| 09:00–09:30 | Morning ritual (above) |
| 09:30–09:45 | Stand-up |
| 09:45–11:30 | Deep work: current sprint ticket (code, IaC, pipeline) |
| 11:30–12:00 | Code / IaC reviews for teammates |
| 13:00–14:30 | Deep work continued |
| 14:30–15:30 | Cross-team sync (platform roadmap / incident follow-up / arch review) |
| 15:30–16:30 | Ops rotation: tickets, cost audit, documentation, runbook updates |
| 16:30–17:00 | Shutdown: close PRs, write EOD note, rotate on-call context |

**Rule:** protect 2 contiguous deep-work blocks per day. Context switching is the #1 killer of ticket throughput.

### 1.3 Weekly Cadence

| Day | Focus |
|---|---|
| Mon | Sprint planning + prioritization; review last week's incident actions |
| Tue–Thu | Deep work + reviews |
| Fri | Retrospective (if end of sprint); game-days / chaos drills; documentation day |
| Weekly | 30 min cost-review; 30 min security-posture review (IAM Access Analyzer, CVE queue) |
| Monthly | DR failover drill (rotate across teams); runbook audit; on-call post-mortem; SLO review |
| Quarterly | Access review (who has prod?); vendor review; backlog grooming; career-growth 1:1 |

### 1.4 Typical ticket categories (log them — this is your proof of impact)

- **Reliability work** (toil reduction, automation, SLO improvement)
- **Feature-enabling** (pipeline, infra for new service)
- **Security** (CVE remediation, IAM hardening, policy)
- **Cost** (right-sizing, shutdown of unused)
- **Observability** (new dashboards, alerts, SLOs)
- **Developer experience** (self-service tooling, docs)
- **Incident response** (reactive)

Healthy mix: ≥50% proactive (reliability + feature-enabling + DX); ≤30% reactive (incidents + toil); ~20% innovation (platform improvements). If reactive >50%, you're drowning — escalate.

---

## 2. Agile Ceremonies — a DevOps Lens

### 2.1 Sprint cadence (2-week default)

```
Sprint Planning  →  Daily Stand-ups × 10  →  Mid-sprint Grooming  →  Sprint Review (demo)  →  Retrospective
```

### 2.2 Ceremonies — what good looks like

| Ceremony | Purpose | DevOps engineer's job |
|---|---|---|
| **Sprint Planning** (2h) | Commit to the next 2 weeks' work | Bring capacity (incl. on-call burden); size tickets with acceptance criteria; raise cross-team dependencies |
| **Stand-up** (≤15 min) | Sync, unblock | 3 answers: yesterday / today / blockers. Not status theater |
| **Grooming / Refinement** (1h, mid-sprint) | Prepare the next sprint's backlog | Add acceptance + "Definition of Ready" items (runbook, SLI, on-call doc) |
| **Sprint Review** (1h) | Demo done work | Show pipeline/dashboard/IaC diff; measurable impact |
| **Retrospective** (1h) | Continuous improvement | One concrete action item per retro, owned & dated — track it |

### 2.3 Definition of Ready (DoR) — DevOps additions

A ticket is **ready to pull** only if:
- Acceptance criteria written
- Impacted services identified
- **SLO impact assessed** (does this risk the error budget?)
- **Rollback plan** stated
- Test plan (incl. canary strategy)
- Runbook stub created or linked

### 2.4 Definition of Done (DoD) — DevOps additions

A ticket is **done** only when:
- Code merged + CI green
- IaC applied; drift check clean
- Dashboards + alerts updated
- Runbook updated (if behavior changed)
- Documentation updated
- Deployed to stage; soak clean; prod deploy scheduled
- Metrics post-deploy confirm expected behavior

### 2.5 Story points and velocity — use with care

Velocity is an **internal planning aid**, not a performance metric. If leaders start tracking velocity as productivity, teams will inflate estimates. Prefer **cycle time** (idea → prod) and **DORA metrics** for improvement.

---

## 3. Cross-Functional Team Structure

### 3.1 Team Topologies (Skelton & Pais) — the modern model

```
┌────────────────────────────────────────────────────────────┐
│  Stream-aligned teams                                      │
│   (own a product/service end-to-end: dev + test + deploy)  │
└──────────┬────────────────┬────────────────┬───────────────┘
           │ interacts via  │                │
           │ X-as-a-Service │                │
           ▼                ▼                ▼
┌───────────────┐  ┌──────────────┐  ┌──────────────────────┐
│ Platform team │  │ Enabling team│  │ Complicated-subsystem│
│ (self-service │  │ (coaches,    │  │ team (DB internals,  │
│  infra/CI/CD) │  │  short-term) │  │  ML models, mesh)    │
└───────────────┘  └──────────────┘  └──────────────────────┘
```

- **Stream-aligned team** — a feature team that fully owns one product stream. "You build it, you run it."
- **Platform team** — provides *self-service* infra, pipelines, observability. **Not** a ticket queue. Treats the platform as a product; stream teams are customers.
- **Enabling team** — short-lived, upskills stream teams (e.g., "introduce observability to all services in Q3").
- **Complicated-subsystem team** — deep expertise required (ML, DBs, security).

Interaction modes: **Collaboration** (brief), **X-as-a-Service**, **Facilitating** (coaching). Explicit modes reduce friction.

### 3.2 Roles you will work with

| Role | What they care about | How to work with them |
|---|---|---|
| **Software Engineer** | Shipping features, developer velocity | Give them self-service, not tickets; invest in DX |
| **QA / Test Engineer** | Quality, test coverage, flake rate | Bring them into pipeline design; shift-left tests |
| **Security (SecOps/AppSec)** | CVEs, policy, audit, incidents | Partner, don't police. Automate their policies as code |
| **Product Manager** | Customer outcomes, roadmap | Translate reliability into business value (uptime → revenue retained) |
| **Engineering Manager** | Team throughput, growth | Weekly 1:1; raise cross-team blockers early |
| **SRE** | SLOs, error budget, toil | Shared language. Collaborate on PMs. |
| **Data Engineer / ML Platform** | Pipelines, feature stores | They'll want elastic compute; help them cost-manage |

### 3.3 DevOps / SRE / Platform Engineer — what's the difference?

| Role | Focus | Typical day |
|---|---|---|
| **DevOps Engineer** | CI/CD, IaC, cloud, deployments, tooling across teams | Build pipelines, shepherd releases, triage incidents |
| **SRE** | Reliability of specific services, SLOs, error budgets, on-call | Investigate latency, write runbooks, chair incidents |
| **Platform Engineer** | Internal developer platform as product | Build self-service portals, golden paths, SDKs |

In small orgs these roles blur. In large orgs they're distinct teams. Know which hat you're wearing on any given project.

### 3.4 RACI — put this on every initiative

| Task | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| Design the CI pipeline | DevOps eng | EM | Dev, SecOps | Product |
| Approve prod deploy | Release eng | Eng Lead | SRE | PM, Support |
| Root-cause on incident | Incident Commander | EM | SRE, SMEs | Leadership |
| Rotate a secret | SRE | SecOps | Service owner | Audit |

Clear RACI avoids the two classic failure modes: *nobody owns it* and *everyone says yes but nobody acts*.

---

## 4. Incident Management — Roles, Comms, Severity

### 4.1 Severity levels (adjust to your org — be consistent)

| Sev | Definition | Response |
|---|---|---|
| **Sev 1** | Full outage or data loss; user-visible | Page on-call; incident channel; exec notified; 15-min comms cadence |
| **Sev 2** | Degraded for many users; SLO burning fast | Page on-call; incident channel; 30-min cadence |
| **Sev 3** | Degraded for few users or non-critical system | Ticket; business-hours response |
| **Sev 4** | Internal only / cosmetic | Ticket; next sprint |

### 4.2 Incident roles (assign immediately)

```
  Incident Commander (IC) ─── decides, keeps timeline, runs the room
         │
         ├── Operations Lead  — executes mitigation (runs the kubectl)
         ├── Communications Lead — internal/external updates on cadence
         ├── Scribe — keeps the running doc timeline
         └── Subject Matter Experts (SME) — pulled in as needed
```

**Rule 1:** the IC does **not** fix the problem — they coordinate. Separate the brain from the hands.
**Rule 2:** if roles aren't assigned in the first 5 minutes, the incident becomes a mob.

### 4.3 War-room protocol (first 15 minutes)

```
  T+0:00  Alert fires / report arrives
  T+0:02  On-call acknowledges, opens incident channel, pings IC role
  T+0:05  IC declares severity, assigns roles, starts timeline doc
  T+0:10  First mitigation attempt (rollback if recent deploy correlates)
  T+0:15  First comms update to stakeholders (template below)
```

### 4.4 Comms template (every 15–30 min)

```
[SEV1 — PAYMENTS OUTAGE] T+0:15
Status:   Investigating / Mitigating / Monitoring / Resolved
Impact:   ~40% of checkout attempts failing since 09:02 UTC
Current:  Rolled back deploy c3d4e5 at 09:12; monitoring recovery
Next:     Confirm error rate <1% for 10 min, then declare resolved
IC:       @jsmith   Ops: @bpark   Comms: @klee
Next update: T+0:30
```

### 4.5 Stop the bleeding before investigating

Order of operations in a Sev 1:
1. **Rollback** if a recent deploy correlates (highest leverage; always try first).
2. **Failover** to healthy region/AZ if applicable.
3. **Throttle** / **shed load** to protect critical paths.
4. **Then** investigate root cause.

Don't root-cause on fire. Mitigate, then diagnose.

### 4.6 When to declare resolved

- Error rate back to baseline for a sustained window (≥15 min).
- SLO burn stopped.
- Monitoring returns to green.
- Users / support confirm no new reports.
- **Document** before closing the channel — memory fades fast.

---

## 5. Post-Mortems & Root Cause Analysis

### 5.1 Core principle: blameless

Focus on **systems and conditions**, not individuals. "Alice pushed a bad config" is useless. "Our pipeline allowed a config with no schema validation to reach prod; the deploy had no canary; the rollback path required manual intervention" — those are actionable.

### 5.2 Post-mortem template

```
Title:               <short, descriptive>
Incident ID:         INC-2026-11-14-01
Date:                2026-11-14
Severity:            Sev 1
Duration:            43 min (09:02–09:45 UTC)
Author:              <name>
Reviewers:           <IC + Eng Lead + SRE + Product>

Summary (3–5 sentences):
  What happened, impact, how it was resolved.

Impact:
  - Users affected: ~120k (65% of checkout traffic)
  - Revenue impact: $42k (per finance calc)
  - SLO: payments availability burned 85% of monthly budget
  - Internal: 4 engineers on incident for 1h

Timeline (UTC):
  09:02  Deploy c3d4e5 to prod (payments-api)
  09:04  Error rate on /checkout 2% → 48%
  09:05  PagerDuty alert; on-call @jsmith acks
  09:07  Incident channel opened; IC @jsmith; Ops @bpark
  09:12  Rollback to c3d4e4 initiated
  09:18  Error rate back to 0.3%
  09:45  Declared resolved after 15-min stable soak

Root Cause (5-Whys):
  1. Why did /checkout fail?  → NullPointerException on new field `tax_breakdown`.
  2. Why was `tax_breakdown` null?  → Upstream service wasn't deployed with the new schema yet.
  3. Why were they out of sync?  → No contract test between payments and tax services.
  4. Why no contract test?  → Dev team added the field without updating consumer tests.
  5. Why did CI pass?  → Pipeline doesn't run cross-service integration tests on payments changes.

Contributing Factors:
  - Deploy to 100% in one shot (no canary).
  - Alert fired at T+3 but auto-rollback not wired.
  - Runbook for /checkout 500s was 8 months stale.

What Went Well:
  - On-call acked within 2 min.
  - IC roles assigned immediately.
  - Rollback took 6 min.

What Went Poorly:
  - Deployed without canary on a payments service.
  - No contract test caught the schema drift.
  - Stakeholder comms were late (first update at T+16 min, target is T+5).

Action Items:
  | #  | Action                                                           | Owner  | Due   | Jira    |
  | 1  | Add consumer-driven contract tests payments↔tax                   | @chen  | 11-28 | REL-321 |
  | 2  | Enable Argo Rollouts canary on payments-api                      | @jsmith| 12-05 | REL-322 |
  | 3  | Wire CloudWatch alarm → CodeDeploy auto-rollback                 | @bpark | 12-10 | REL-323 |
  | 4  | Review and update /checkout runbook                              | @klee  | 11-20 | REL-324 |
  | 5  | Add "first comms by T+5" to incident training                    | EM     | ongoing| REL-325|

Lessons Learned:
  Short-term tactical lessons + 1–2 systemic ones that change how we work.
```

### 5.3 Classification: human error, latent bug, systemic?

- **Human error** is a symptom, not a cause. The system should make the "right thing" the easy thing.
- **Latent bug** — the bug existed for a long time; a trigger finally exposed it. Action items should include preventing *the class* of bug, not just this one.
- **Systemic** — pipelines, processes, tooling. The highest-leverage fixes come from here.

### 5.4 Follow-through is the actual value

Post-mortems without closed action items destroy trust. Track every AI in Jira, tag with `incident-followup`, review in the monthly incident review. If an AI slips twice, escalate to EM.

### 5.5 Share widely

Post-mortems are learning artifacts — publish to the whole engineering org. Many great teams send a weekly "learnings from incidents" email. Normalizing openness reduces fear and improves reliability.

---

## 6. Change Management

### 6.1 Change types

| Type | When | Approval |
|---|---|---|
| **Standard** | Pre-approved low-risk patterns (repeated, documented) | None at execution time (pre-approved as a class) |
| **Normal** | Any change outside the standard set | Peer review + CAB (depending on risk) |
| **Emergency** | Fixing an incident | Fast-track approval; retroactive CAB review |

### 6.2 Risk scoring (lightweight)

Score each change on:
- **Blast radius** (one service / tenant / all users)
- **Reversibility** (instant rollback / data change / irreversible)
- **Novelty** (standard pattern / new mechanism)
- **Timing** (business hours / off-hours / peak)

High score → requires canary + extra reviewer + change window.

### 6.3 Change calendar + freeze windows

- Published calendar visible to all teams (ical / Confluence).
- **Freeze windows** before major events (Black Friday, product launch, exec demos). Only emergency changes allowed.
- Exceptions require VP sign-off; auto-log in CR system.

---

## 7. On-Call Hygiene

### 7.1 Healthy on-call shape

- **Rotation size** ≥ 6 people → ≤1 primary week in 6.
- **Primary + Secondary** → secondary covers if primary unresponsive 10 min.
- **Follow-the-sun** across regions if possible → no 3 a.m. pages.
- **Pages per week per engineer** target: ≤ 2. If routinely higher, it's a reliability problem, not a staffing problem.
- **Compensation** — time back (next day off), overtime, or stipend. Burnout erodes the whole team.

### 7.2 Handoff protocol (end of shift)

Daily (or weekly) write-up:
```
Active incidents: none
Follow-ups: #INC-14 awaiting rollback PR; SLO burn on orders at 40% MTD
Noisy alerts this week: NodeDiskPressure x12 (ticket REL-301 to tune threshold)
Risky deploys ahead: payments v2.4 Thursday
```

Verbal / Slack handoff to oncoming on-call. No surprises.

### 7.3 Pager hygiene rules

- Every page must be **actionable**. If you can't do anything about it, delete or demote it.
- Every page must have a **runbook URL** in annotations.
- Weekly on-call review: silence/fix/delete noisy alerts.
- Track **Mean Time To Acknowledge (MTTA)** and **Mean Time To Resolution (MTTR)** per severity.

---

## 8. Metrics That Matter (DORA + SLOs)

### 8.1 DORA Four

| Metric | Elite | High | Medium | Low |
|---|---|---|---|---|
| **Deployment Frequency** | On demand (many/day) | Daily–weekly | Weekly–monthly | Monthly+ |
| **Lead Time for Changes** | <1 hour | 1 day–1 week | 1 week–1 month | 1+ month |
| **Change Failure Rate** | 0–15% | 16–30% | 16–30% | 46–60% |
| **MTTR** | <1 hour | <1 day | <1 week | 1 week–1 month |

Measure them. Share them. Improve them in that order.

### 8.2 SLO review cadence

- **Weekly**: are we burning budget? Why?
- **Monthly**: did we burn monthly budget? Trigger reliability work if close.
- **Quarterly**: are these SLOs still right? Are users still happy / unhappy? Recalibrate.

### 8.3 Platform success metrics (if you're a platform team)

- **Developer satisfaction** (NPS / surveys)
- **Lead time per team** (median)
- **Self-service adoption** (% of workflows done without platform-team tickets)
- **Toil hours spent by platform team** (goal: declining)
- **Golden-path adoption** (% of services on the paved road)

---

## 9. Behavioral Interview Playbook (STAR + 25 Scenarios)

### 9.1 STAR format

- **S**ituation — brief context (1–2 sentences).
- **T**ask — your specific responsibility.
- **A**ction — what *you* did (not "we"). Technical detail welcome.
- **R**esult — outcome, measurable. Lessons learned.

Keep each story to ~2 minutes. Interviewers lose attention after 3.

### 9.2 Prepare 6–8 stories that cover these themes

1. A production incident you led.
2. A conflict with another engineer/team you resolved.
3. A time you disagreed with a technical decision and how you handled it.
4. A time you failed and what you learned.
5. A time you simplified a complex system.
6. A time you mentored someone or improved a team's practice.
7. A time you had to push back on a stakeholder.
8. A time you shipped something with imperfect information.

Each story should hit multiple themes — you don't need 25 stories, you need 6–8 rich ones.

### 9.3 25 Behavioral scenarios with model answers

**Q1. Tell me about the most serious production incident you've handled.**
STAR: payments outage at 09:02 (S); on-call primary (T); declared Sev 1, assigned IC immediately, correlated to deploy c3d4e5, triggered rollback, coordinated comms (A); recovered in 43 min, $42k revenue impact bounded, led the post-mortem driving 5 action items including canary + contract tests (R). **Lesson:** stop the bleeding first, root-cause second; the best mitigation is often the last thing you deployed.

**Q2. Tell me about a time you disagreed with your manager's technical decision.**
S: proposed Kubernetes for a project my EM wanted on raw EC2. T: lead engineer, but the call was theirs. A: wrote a two-column trade-off doc (cost, ops, hiring, velocity), met 1:1 to walk through, acknowledged their concerns, offered a compromise (start on ECS Fargate, migrate to EKS at $X scale). R: EM agreed to ECS; we migrated 18 months later with zero rework. **Lesson:** disagree in writing with evidence; always leave room for your boss to change their mind without losing face.

**Q3. Describe a time you had to make a decision with incomplete information.**
S: evening production latency spike, no clear cause, Black Friday eve. T: on-call primary. A: rolled back the last deploy despite thin evidence (a known-recent change is the highest-prior hypothesis), monitored, prepared a second rollback target. Latency recovered. R: later confirmed root cause was the deploy (connection-pool regression). **Lesson:** bias toward reversible action during incidents.

**Q4. Tell me about a time you failed.**
S: shipped a config change that took production down for 12 min. T: owning the change. A: didn't use a canary because "it's just a config"; detected via user reports, not alerts (coverage gap). R: 12-min outage; led post-mortem, added config-change canary gating, improved alerting. **Lesson:** "it's just config" is where incidents come from. Treat config changes with the same gates as code.

**Q5. How do you deal with ambiguity?**
A: Clarify the goal in writing with the stakeholder; decompose into small reversible steps; ship the simplest useful thing in week 1 to force information. **Example:** when asked to "make our deploys faster" I measured cycle time per stage, identified the longest stage, fixed it, repeated. 50% reduction in 6 weeks.

**Q6. Tell me about a cross-team project you led.**
S: rolling SSO out to 15 teams' tooling. A: ran a kickoff explaining *why* (security + DX), published a per-team migration guide, offered office hours, tracked progress on a public dashboard, celebrated wins in all-hands. R: 13 of 15 migrated in Q2; the last 2 had legit blockers I escalated to leadership. **Lesson:** transparency + help > mandates.

**Q7. Describe a time you had to push back on a product manager.**
S: PM wanted a feature in prod Friday afternoon before a holiday weekend. A: explained the asymmetric risk, offered Tue as alternative with full canary + on-call support, agreed to a Monday morning launch if an urgent fix was needed. R: shipped Tuesday without incident; built trust that "no" comes with a "here's how we can".

**Q8. How do you handle being wrong in a code review?**
A: thank the reviewer explicitly, change the code, note the pattern in my own checklist so I don't repeat. Being right is cheap; being correctable is a career asset.

**Q9. Describe your approach to on-call.**
A: I treat every page as a signal about the system. Weekly review: silence/fix/delete noisy alerts; convert one top toil into automation per month; keep runbook URLs in annotations fresh. Measure MTTA/MTTR per service.

**Q10. Tell me about a time you automated something painful.**
S: our deploy runbook was a 23-step Confluence page. A: codified every step into a `deploy.sh`, added dry-run, added CI linting, promoted it to a reusable GitHub Action. R: deploys went from 45 min manual to 6 min automated; new engineers productive in days; zero manual steps now in prod.

**Q11. How do you learn a new technology quickly?**
A: build the smallest working example (`hello world → something real`), read the architecture docs, find a production horror story to study, teach it to someone. Timebox: one week to usable, four weeks to opinionated.

**Q12. Describe a time you mentored someone.**
S: new grad joined the SRE team. A: paired for first week on a real ticket (not a toy); set up 1:1 with 3 goals per 30/60/90 days; introduced them to incident shadowing before primary on-call. R: they led an incident in month 4 and are now a senior engineer.

**Q13. How do you balance reliability work vs feature work?**
A: Error budget. When burning fast, feature work pauses and reliability projects get prioritized. When budget is healthy, we spend it on bold feature velocity. The point of SLOs is to make that tradeoff explicit and data-driven.

**Q14. Tell me about a time you worked with a difficult teammate.**
S: senior engineer blocked PRs with pedantic comments. A: 1:1 conversation framed around shared goal (quality), proposed we split review focus (I: code, them: architecture), agreed on turnaround SLA. R: review cycle time dropped 60%; relationship improved. **Lesson:** most "difficult" people are frustrated about something fixable; start with curiosity.

**Q15. Describe a time you convinced leadership to invest in reliability.**
S: on-call burnout was rising, no slack for feature work. A: built a dashboard tying PagerDuty volume → engineer hours → revenue cost of incidents; proposed a reliability sprint with specific ROI. R: EM funded 3 sprints; incidents dropped 40%; on-call hours halved.

**Q16. How do you decide when a service is "production-ready"?**
A: checklist — SLOs defined, dashboards + alerts live, runbook written, on-call rotation set, DR plan tested, security review done, cost tagged, documentation published. No checklist, no production. Cutting corners here always costs 10× later.

**Q17. Tell me about a time you had to deliver bad news.**
S: discovered a pipeline misconfiguration leaked internal data to a partner for 3 days. A: alerted security + legal in 15 min, documented scope and timeline, drafted customer notification with legal, led the technical remediation in parallel. R: notified partners within 24 h; no data was retained improperly; built a classification scanner into the pipeline so it can't happen again. **Lesson:** bad news doesn't improve with time.

**Q18. How do you decide what to automate?**
A: anything I've done 3 times, or that I would do more than quarterly, or that is risky to do manually. Compute `(frequency × time × error-rate) > (automation cost + maintenance)`. Prefer **self-service for others** over **tools for me**.

**Q19. How do you measure your own impact?**
A: DORA metrics for the team; SLO improvement per service I own; toil hours reduced; developer NPS for platform work; incidents prevented (counter-factual, but defensible via trend data). Not lines of code, not ticket count.

**Q20. Tell me about a time you changed your mind on something you felt strongly about.**
S: argued hard for self-hosted Jenkins over GitHub Actions. A: ran a 3-month pilot of GH Actions on a real team, measured maintenance hours + security findings. R: data showed GH Actions won; wrote the migration plan and led it. **Lesson:** run the experiment that could prove you wrong.

**Q21. What's your biggest weakness?**
A: I tend to want to automate things earlier than the business case justifies. I've mitigated by writing a one-page cost/benefit before starting any automation project; if it doesn't pass, I defer. (Honest, demonstrates awareness and action; avoid clichés like "I work too hard".)

**Q22. How do you handle an aggressive deadline you don't think is achievable?**
A: break the ask into must-have vs nice-to-have in writing; show what fits in the window + what gets cut; offer tradeoffs (quality, scope, people). If leadership still wants the full scope by the deadline, I document the risks and get written acknowledgment. Either way, no surprises later.

**Q23. Describe a complex technical problem you solved.**
S: intermittent 502s during Kubernetes rollouts that no team could pin down. A: packet-captured on the LB during rollout, correlated with endpoint updates, hypothesized race between pod SIGTERM and endpoint deregistration, tested fix (preStop sleep + grace period), confirmed with before/after SLI. R: 502s dropped 98%; wrote internal blog post; pattern adopted cluster-wide.

**Q24. How do you stay current in a fast-moving field?**
A: curated (not firehose) — newsletter list (TLDR DevOps, SRE Weekly), Thursday deep-dive on one topic for 2 h, quarterly hands-on project with a new tool, conference talks on x1.5. Teaching others (lightning talks) forces me to actually understand.

**Q25. Why DevOps / SRE?**
A: I like problems at the intersection of code, people, and systems. The feedback loop — change in production, measurable impact in minutes — is addictive. And the leverage is enormous: a single good pipeline helps every engineer in the company.

### 9.4 Questions to ask THEM (last 10 minutes of interview)

Signal intelligence by asking good questions:
- How do you measure engineering success here? (DORA? SLOs? Something else?)
- Walk me through the last Sev 1. What systemic fixes shipped afterwards?
- What does on-call look like? Hours per week? Pages per shift?
- What's the team's biggest technical debt and current plan for it?
- How are decisions made when engineering and product disagree?
- What would success look like for someone in this role at 6 months? 12?
- What's one thing you'd change about how the team works today?

---

## 10. Leveling & Growth Guide

### 10.1 What distinguishes levels

| Level | Scope | Behavior |
|---|---|---|
| **Junior (L3)** | Owns tasks | Delivers tickets with guidance; learns the stack; shadows on-call |
| **Mid (L4)** | Owns features | Ships without guidance; participates in incident response; writes docs |
| **Senior (L5)** | Owns services | Leads incident response; mentors juniors; makes architectural decisions |
| **Staff (L6)** | Owns platforms / cross-team | Sets technical direction; influences outside own team; drives large projects |
| **Principal (L7+)** | Owns strategy | Multi-year vision; coaches staff engineers; influences org |

Promotions come from **scope + impact + influence**, not tenure.

### 10.2 Deliberate practice for growth

- **Rotate** across teams/domains every 18–24 months (prevents stagnation).
- **Teach** — write, present, pair. Teaching 10× your learning rate.
- **Document decisions** with ADRs (Architecture Decision Records) — forces clarity, creates artifacts of your thinking.
- **Shadow then lead incidents** before primary on-call for a new service.
- **Read code outside your stack** — a senior engineer should be able to context-switch to unfamiliar code and make sense of it.
- **Keep a brag doc** — monthly wins + metrics. Promotion conversations live or die on evidence.

### 10.3 Red flags in your own trajectory

- You're the only person who understands a critical system — ***build a bus factor of 2 immediately***.
- Weeks pass where you don't learn anything new.
- You dread on-call for the same reasons month over month (you own the fix — do it).
- You're the bottleneck on reviews / approvals — delegate or document.
- You can't articulate in one sentence what you shipped this quarter.

### 10.4 Reading list (short, high-signal)

- *Site Reliability Engineering* — Google
- *The SRE Workbook* — Google (practical companion)
- *Accelerate* — Forsgren, Humble, Kim (DORA research)
- *Team Topologies* — Skelton & Pais
- *The Phoenix Project* / *The Unicorn Project* — Gene Kim (story form)
- *Designing Data-Intensive Applications* — Kleppmann (the "DDIA" book)
- *Observability Engineering* — Majors, Fong-Jones, Miranda

### 10.5 The final rule

Reliability is a **feature**, not a cost center. The DevOps engineer who can explain that to a VP in one sentence — and prove it with data — never lacks for opportunity.

---

## End of Study Book

You now have the full ten-module **DevOps Interview Study Book & Fast-Track Runbook**:

1. Linux & Networking for DevOps
2. Shell Scripting (Bash)
3. Version Control & CI/CD (Git, GitHub Actions, Jenkins)
4. Containers & Orchestration (Docker, Compose, Kubernetes)
5. Infrastructure as Code & Config Management (Terraform & Ansible)
6. Cloud Platforms (AWS & Azure + Azure DevOps)
7. GitOps (ArgoCD with EKS & AKS)
8. SRE, Observability, Prometheus & Grafana
9. 5 End-to-End Capstone Projects
10. The DevOps Professional Playbook

**Study plan suggestion:** 1 module per weekday for two weeks. Day 11 = mock interview over Modules 1–4. Day 12 = mock over 5–8. Day 13 = capstone whiteboard. Day 14 = behavioral + questions-to-ask-them rehearsal.

Good luck.
