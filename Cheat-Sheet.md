# DevOps Interview — One-Page Fast-Track Cheat Sheet

> Interview-day refresher. Every fact below links back to the detailed module. Read the row, recite the rationale.

---

## 1 · Linux & Networking

**Processes/signals** · `SIGTERM(15)` polite, `SIGKILL(9)` force (can't trap), `SIGHUP(1)` reload · zombie=parent didn't `wait()` · orphan reparented to PID 1.
**Perms** · `rwx=421` · `755` bin · `644` file · `SUID 4xxx` run-as-owner · `SGID` dir→inherit gid · `+t` sticky (/tmp).
**Capabilities** · `setcap cap_net_bind_service=+ep /path` → bind :80 without root.
**TCP states** · `TIME_WAIT` = client side after close (ok); `CLOSE_WAIT` piling up = **app leak** (unclosed sockets), not kernel.
**CIDR** · `/24`=254 hosts, `/16`=65k, `/28`=14 (AWS min). AWS reserves **5 IPs/subnet**.
**RFC1918** · `10/8`, `172.16/12`, `192.168/16`.
**DNS order** · `/etc/hosts` → `/etc/nsswitch.conf` → `/etc/resolv.conf`. Lower TTL = fast failover, higher QPS.
**LB** · L4 (NLB/HAProxy TCP) vs L7 (ALB/Nginx/Envoy) — L7 reads headers. `/livez` ≠ `/readyz` (readiness can fail on dep down; liveness must NOT).
**SG vs NACL** · SG stateful, per-ENI, allow-only. NACL stateless, per-subnet, allow+deny, numbered.
**CLI** · `ss -tulpen`, `ss -s`, `lsof -i :PORT`, `mtr --tcp -P 443`, `curl -w 'dns=%{time_namelookup} tls=%{time_appconnect} ttfb=%{time_starttransfer}\n'`, `journalctl -u svc -f`.
**Sysctl must-know** · `net.core.somaxconn=65535`, `net.ipv4.tcp_tw_reuse=1`, `tcp_syncookies=1`.

---

## 2 · Bash

**Strict mode** · `set -Eeuo pipefail` + `IFS=$'\n\t'` + `umask 027`. `set -e` alone is insufficient (pipelines + conditions suppress).
**Quoting** · always `"$var"` and `"$@"` (not `$*`). Single quotes = literal; double = expansion.
**Parameter expansion** · `${v:-def}` default · `${v:?msg}` abort · `${v##*/}` basename · `${v%.*}` drop ext · `${v//old/new}` all-replace · `${#v}` length.
**Arrays** · `arr=(a b c)`; `"${arr[@]}"`; `${#arr[@]}`; assoc: `declare -A m; m[k]=v`.
**Tests** `[[ ]]` not `[ ]` · `-s` non-empty · `-z/-n` empty/non · `=~` regex.
**Idioms** · tmp+cleanup `t=$(mktemp -d); trap 'rm -rf "$t"' EXIT` · lock `exec 9>/var/lock/x; flock -n 9 || exit 0` · dep check `command -v jq >/dev/null || exit 127`.
**Pitfalls** · `cmd | while read` runs in subshell → vars don't escape; use `while read … done < <(cmd)`. Don't iterate `for f in $(cat)` — use `while IFS= read -r line`. `cp+>file` loses rotator writes — use `mv`+`SIGHUP`.
**Exit codes** · 0 ok, 2 misuse, 126 not exec, 127 not found, 128+N signal (130=INT).
**Retry** · `for i in 1..5; sleep $((2**i))`.

---

## 3 · Git & CI/CD

**Reset vs revert** · `reset` rewrites history (private); `revert` adds inverse commit (public).
**Rebase on shared branch? No.** `--force-with-lease` not `--force`.
**Rescue** · `git reflog`, `git fsck --lost-found`, `git bisect`.
**Branching** · trunk-based + feature flags = modern default; GitFlow for versioned releases only.
**CI invariants** · build once→promote; pin actions/libs by SHA; **OIDC → cloud creds, no stored keys**; `concurrency:{group,cancel-in-progress:true}` on PR runs; `-lockfile=readonly` in CI.
**GitHub Actions perms** · `permissions: { contents: read, id-token: write }` for OIDC.
**Secret safety** · `pull_request` from forks = no secrets (correct); `pull_request_target` runs on base context, careful.
**Jenkins** · Declarative over Scripted; `agent none` + per-stage agent; Shared Library pinned by tag (`@Library('x@v3.4.1')`); `withCredentials` masks; `options { timeout, disableConcurrentBuilds(abortPrevious: true) }`.
**Rollback** · deploy by immutable SHA/digest → revert = redeploy prior tag. Never `:latest` in prod.
**Leaked secret** · **rotate first**, then purge history. Git forks still have it.

---

## 4 · Containers & Kubernetes

**Image cache** · copy lockfile+install deps BEFORE `COPY . .`. Multi-stage = builder→distroless runtime, `USER nonroot`, exec-form CMD for signals.
**Pin image by digest** · `image@sha256:...` in prod — tags mutate.
**Probes** · **startupProbe** gates slow boots; **readiness** removes from Service endpoints (don't kill pod); **liveness** restarts pod — DO NOT tie to external deps.
**Zero-downtime rollout** · `maxUnavailable: 0`, `preStop: sleep 15`, `terminationGracePeriodSeconds: 45`, app traps SIGTERM to finish in-flight; ALB enables retry on 502/504.
**SecurityContext prod** · `runAsNonRoot: true`, `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, `seccompProfile.type: RuntimeDefault`.
**Cloud auth for pods** · EKS **IRSA** / **Pod Identity**; AKS **Workload Identity** — never node-wide keys.
**Spread** · `topologySpreadConstraints` on `topology.kubernetes.io/zone` + PDB `minAvailable: 2`.
**Troubleshooting** · `Pending`→`describe` (requests/taints/PVC); `CrashLoopBackOff`→`logs --previous`; `OOMKilled 137`→raise limits, set requests=limits (Guaranteed QoS); `ImagePullBackOff`→secret/tag.
**HPA formula** · `desired = ceil(current * (currentMetric / target))`.
**NetworkPolicy** needs a CNI that enforces it (Calico/Cilium; VPC-CNI alone doesn't).
**SSA** (`--server-side`) for field-level ownership between controllers.

---

## 5 · Terraform & Ansible

**State** · remote backend MANDATORY: S3+DynamoDB lock (bucket: versioning + MFA delete + KMS). State may contain plaintext secrets.
**Envs** · dir-per-env > workspaces in prod (separate backend keys, blast radius).
**Pin** · providers `~> 5.50`, modules `?ref=v1.4.0`, commit `.terraform.lock.hcl`, CI `-lockfile=readonly`.
**Lifecycle** · `prevent_destroy = true` on prod DBs; `create_before_destroy = true` for zero-downtime replaces; `ignore_changes = [tags["X"], replicas]`.
**Refactor** · `moved {}` + `removed { lifecycle { destroy = false } }` (TF 1.1+/1.7+) — reviewable in PR.
**CI** · plan on PR with reviewer gate, apply the EXACT saved plan on main, OIDC role per env.
**Drift** · scheduled `plan -refresh-only`; alert non-empty.
**Ansible** · agentless SSH, idempotent modules, Jinja2, handlers (`notify:` → runs once at end), Vault (`vault_*` vars + `ansible-vault rekey`). Dynamic inv `amazon.aws.aws_ec2` plugin → group by tags.
**Shell idempotency** · `command:` + `args.creates:` guard.
**Perf** · `forks: 100` + `pipelining=true` + fact caching + `strategy: free`.
**Validate configs** · `template: validate: /usr/sbin/sshd -t -f %s` so bad config never replaces working one.

---

## 6 · Cloud (AWS & Azure)

**AWS ↔ Azure** · VPC↔VNet · IAM↔Entra ID · SG↔NSG(NIC) · NACL↔NSG(subnet) · ALB↔App Gateway · NLB↔Std LB · CloudFront+WAF↔Front Door+WAF · EKS↔AKS · S3↔Blob · RDS↔Azure SQL · Secrets Manager↔Key Vault · CloudTrail↔Activity Log.
**IAM eval** · request allowed only if SCP + Resource + Identity + Session + Boundary ALL allow and NO explicit Deny. Implicit deny default.
**Workload identity** · AWS **IRSA / Pod Identity** (OIDC-federated to IAM); Azure **Workload Identity** (federated UAMI). GitHub→AWS/Azure via WIF — no stored keys.
**EKS specifics** · VPC CNI = real pod IPs (count in subnet sizing). AWS LB Controller target type `ip` (not `instance`) skips kube-proxy. **Karpenter** > Cluster Autoscaler for fast JIT provisioning. **Access Entries** replace `aws-auth`.
**AKS specifics** · System vs user node pools; **Azure CNI + Cilium NP**; private API server; Workload Identity default.
**TGW** for 20+ VPCs (peering non-transitive, 1:1); **Private Endpoint + Private DNS Zone** for Azure PaaS inside VNet.
**Cost** · Savings Plans/RIs, Spot stateless, Graviton/Arm (~20% cheaper), VPC endpoints to cut NAT$$$ bytes, delete idle LBs/EBS, S3 Intelligent-Tiering.
**Azure DevOps** · Prefer WIF service connection; Variable Group linked to Key Vault; Environment approvals; `strategy: canary { increments: [10,50,100] }`.

---

## 7 · GitOps (Argo CD)

**4 principles** · Declarative · Versioned · Pulled · Continuously reconciled. Git = system of record.
**Core CRDs** · Application · ApplicationSet (list/git/cluster/matrix/scm generators) · AppProject (tenant boundary: repos, destinations, resources, RBAC, `signatureKeys`).
**Sync options** · `automated.prune` · `selfHeal` · `ServerSideApply=true` · `ApplyOutOfSyncOnly=true` · `PruneLast=true` · `ignoreDifferences` for HPA-managed fields.
**Sync waves** · -10 CRDs · -5 NS/RBAC/Secrets · 0 workloads · 10 PostSync tests. **PreSync hook = DB migration Job** before Deployment.
**Secrets** · ESO > Sealed Secrets > SOPS. Never plain Secrets in Git. Rotation = external store; file-mounted Secrets refresh in ~1min.
**Rollback** · `git revert` (preferred) or `argocd app rollback` (codify back in Git).
**Progressive delivery** · Argo Rollouts canary with `AnalysisTemplate` querying Prometheus (success rate ≥99.5% + p99<500ms) → auto-abort on fail.
**Multi-cluster** · ApplicationSet `clusters:` generator with per-cluster values.
**Production install** · 2×server, 2×controller (HA since 2.8), 3×Alertmanager, HA Redis, SSO, `server.insecure:false`, `exec.enabled:false`, IRSA/Workload Identity on SAs, controller sharding at scale.

---

## 8 · SRE, Prometheus, Grafana

**Vocab** · SLI (measure) · SLO (target, e.g. 99.9%) · SLA (contract, looser than SLO) · Error budget = `1-SLO` (43.2 min/month at 99.9%) · Toil ≤50% of SRE time.
**Golden signals** · Latency · Traffic · Errors · Saturation. Methods: RED (services), USE (resources).
**Metric types** · Counter (↑ only) · Gauge · **Histogram** (bucketed, re-aggregatable — PREFER) · Summary (per-instance quantiles, DON'T sum).
**PromQL** · `rate(http_requests_total{code=~"5.."}[5m])` for alerts (smooth) · `irate` for graphs only · `histogram_quantile(0.99, sum by (le,service)(rate(..._bucket[5m])))` for p99 · never `avg()` percentiles.
**SLO alerts (multi-window multi-burn-rate)** · page @ 14.4× (5m/1h), page @ 6× (30m/6h), ticket @ 3× (2h/1d), ticket @ 1× (6h/3d). Both windows must breach → kills false pos+neg.
**Silent-failure alert** · `absent(up{job="x"})` or `up==0`. Add **DeadMansSwitch** → external heartbeat monitor.
**HA & long-term** · 2 identical Prom replicas → remote-write → Mimir/Thanos (deduped by `external_labels`). Local retention short (2h), remote long (13 mo).
**Cardinality** · never use user-id / raw-path as a label (→ logs/traces). `metric_relabel_configs: labeldrop`.
**Correlate** · trace_id in logs + Prometheus **exemplars** + OTel traces → Grafana one-click pivot.
**Alertmanager** · routing by severity, `group_by:[alertname,cluster,service]`, `inhibit_rules` (NodeDown → suppress pod alerts on node), silences for maintenance.
**Incident playbook** · 1) rollback if recent deploy correlates 2) failover 3) shed load 4) THEN diagnose.

---

## 9 · Capstone Patterns (reusable across any design)

1. **GitOps everywhere** — one source of truth; recovery = `kubectl apply` of root app.
2. **Signed artifacts + admission policy** — cosign + Kyverno verify at deploy.
3. **SLO-driven alerts with runbook URLs** in annotations.
4. **OIDC/Workload Identity > static keys** — short-lived creds.
5. **IaC + Policy-as-Code** at every gate (tfsec/checkov, OPA/Conftest, Kyverno/Gatekeeper).
6. **Blameless post-mortems with tracked action items**.
7. **Chaos / DR drills** — "unused DR = broken DR" (monthly game day).
**Key tradeoffs** · Lambda when it fits (<15m, <10GB, no GPU, no long-lived conns); containers for the rest. Warm-standby DR hits RTO 15/RPO 60 without active-active complexity.

---

## 10 · Professional Playbook (behavioral essentials)

**STAR** · Situation / Task / Action / Result. ~2 min each. Prepare 6-8 stories hitting: incident led, conflict resolved, disagreed-with-decision, failure, complex-system-simplified, mentored, pushed back, shipped with ambiguity.
**DORA metrics** · Deploy Frequency · Lead Time · Change Failure Rate · MTTR. Elite = many/day, <1h, 0-15%, <1h.
**Incident roles** · IC (decides, coordinates — does NOT fix) · Ops Lead · Comms · Scribe · SMEs. Assign in first 5 min.
**Comms cadence** · Sev 1: every 15 min. Template: Status/Impact/Current/Next/Next-update-at.
**Post-mortem** · Blameless · 5-Whys · action items with owner+date+Jira · publish to all engineering.
**On-call hygiene** · ≤2 pages/week/engineer target; weekly noisy-alert review; runbook URL in every alert; follow-the-sun if possible.
**Growth** · scope + impact + influence > tenure. ADRs for decisions. Brag doc updated monthly. Avoid bus-factor-1 at all costs.
**Reliability is a feature, not a cost center.** Can you say it in one sentence to a VP, with data to back it?

---

## Memorize these numbers

| What | Value |
|---|---|
| 99.9% SLO monthly budget | **43.2 min** |
| 99.99% SLO monthly budget | 4.32 min |
| AWS reserved IPs per subnet | **5** |
| `TIME_WAIT` typical duration | **~60 s (2·MSL)** |
| CoreDNS default ClusterIP | `10.96.0.10` |
| Lambda max exec time / memory | **15 min / 10 GB** |
| K8s version skew tolerance | **N-2** nodes vs control plane |
| Trunk-based PR life ideal | **< 1 day** |
| DORA Elite deploy freq / MTTR | **on-demand / <1 h** |
| Multi-burn-rate PAGE burn (5m/1h) | **14.4×** |

---

## Instant-recall one-liners

- **"How do you do zero-downtime deploys?"** → `maxUnavailable: 0`, `preStop sleep`, `terminationGracePeriodSeconds > preStop + drain`, SIGTERM-aware app, LB retry on 502.
- **"Why GitOps?"** → one source of truth + continuous reconciliation + no prod creds in CI + rebuildable clusters.
- **"How do you alert on SLOs?"** → multi-window multi-burn-rate (14.4× over 5m/1h pages, 3× over 2h/1d tickets).
- **"How do you give a pod cloud permissions?"** → IRSA (EKS) / Workload Identity (AKS); OIDC-federated STS; never static keys.
- **"How do you ship a change through a regulated pipeline?"** → signed commit → signed artifact → OPA policy → Kyverno admission verify → change ticket gate → canary with metric analysis → audit evidence pack.
- **"What's the first thing you do in an incident?"** → assign IC + severity, then STOP THE BLEEDING (rollback / failover / shed) before root-causing.
- **"Biggest lesson from DR work?"** → *Unused DR is broken DR* — drill monthly.
