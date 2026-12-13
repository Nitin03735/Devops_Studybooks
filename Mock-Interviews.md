# DevOps Mock Interview Sets — Timed Rubrics

> Use as self-study or paired with a mock interviewer. Each module has an **8-question set, ~45 minutes total**. Every question has:
> **⏱ Time budget · ✅ What a strong answer covers · 🟢 Mid-level answer · 🟡 Junior answer · 🔴 Red flags**.
> **Scoring:** 2 points per question answered at Senior level (all ✅ bullets hit), 1 at Mid, 0 at Junior or below. Total ≥ 12/16 = ready for senior loops.

---

## How to run a mock

1. **Set a hard timer** per question. Interviewers talk if you pause; don't.
2. **Think out loud** — assumptions, tradeoffs, what you'd clarify.
3. **Say the word "it depends" only if you follow it with the variables that change the answer.**
4. **Finish with a reflection**: "If I had 5 more minutes I'd also address…". Shows depth awareness.
5. **Record yourself** — listen back. Filler words, rambling, unfinished thoughts show up on tape.

---

## Module 1 — Linux & Networking (45 min)

### M1-Q1 ⏱ 4 min — "A pod in EKS can hit the internet but not an internal service at `api.default.svc`. Walk through diagnosis."
- ✅ CoreDNS health (`kubectl -n kube-system get pods -l k8s-app=kube-dns`); CoreDNS logs for SERVFAIL; `cat /etc/resolv.conf` inside pod; `nslookup api.default.svc.cluster.local`; NetworkPolicy allowing DNS; conntrack-full check; NodeLocal DNSCache remediation.
- 🟢 Mentions CoreDNS + resolv.conf + checks policy.
- 🟡 "Restart the pod" or "it's a DNS problem" with no next step.
- 🔴 Says "restart CoreDNS" immediately with no evidence.

### M1-Q2 ⏱ 3 min — "`CLOSE_WAIT` sockets are piling up on a web node. Kernel or app?"
- ✅ **App** — remote sent FIN, local never called `close()`. Fix by code audit for unclosed sockets / pool leaks. Kernel tuning won't help. (Contrast with `TIME_WAIT` which is the local-side 2·MSL window and IS tunable.)
- 🟢 Says "app bug, unclosed sockets".
- 🟡 Suggests sysctl tuning for CLOSE_WAIT.
- 🔴 Confuses with TIME_WAIT.

### M1-Q3 ⏱ 4 min — "Explain the AWS SG vs NACL tradeoff and a scenario where only one works."
- ✅ SG = stateful, per-ENI, allow-only. NACL = stateless, per-subnet, allow+deny, numbered. Scenario: block a hostile `/24` CIDR from reaching ANY instance → NACL deny rule (SG has no deny). Scenario: open port 22 to an on-call user's IP for their session → SG rule, no renumbering needed.
- 🟢 Correct stateful/stateless + one example.
- 🟡 Can define both but not when to prefer.
- 🔴 Says "they're the same".

### M1-Q4 ⏱ 5 min — "Production alert: Nginx 502 spike. Pods are 'healthy'. Root-cause plan."
- ✅ Deploy-race-with-LB-keepalive hypothesis first. `kubectl describe pod` for restarts/OOM; check endpoints vs pods; `terminationGracePeriodSeconds` vs `preStop sleep` vs upstream `keepalive_timeout`; tcpdump for RST vs timeout; enable `proxy_next_upstream` retries. Fix with grace period + preStop + SIGTERM-aware app.
- 🟢 Mentions preStop + grace period.
- 🟡 "Restart Nginx" or "scale up".
- 🔴 Blames the LB with no evidence.

### M1-Q5 ⏱ 3 min — "You have `172.16.0.0/12` and need 20 subnets, 1000 hosts each. Split it."
- ✅ `/22` gives 1022 usable hosts; 20× `/22` fits in `/17` (2^(22-17)=32 subnets). Example: `172.16.0.0/17` carved into `/22` subnets `172.16.0.0/22, 172.16.4.0/22, …, 172.16.76.0/22`. Reserve spare blocks.
- 🟢 Correct mask + partial allocation.
- 🟡 Mask correct but no address math.
- 🔴 Picks a mask without checking host count.

### M1-Q6 ⏱ 4 min — "Users in Asia report slow API. Ping is fine. How do you diagnose?"
- ✅ `curl -w` timing split (DNS/conn/TLS/TTFB) from Asia; TTFB high but conn low → backend latency; conn high → `mtr --tcp -P 443` for lossy hop; TLS high → missing intermediate cert / no OCSP stapling / cold session; CDN cache hit rate for region; correlate with deploy marker.
- 🟢 Asks for curl timing; mentions traceroute.
- 🟡 "It's the ISP."
- 🔴 Suggests scaling the backend without data.

### M1-Q7 ⏱ 4 min — "What is `net.core.somaxconn`, when do you raise it, and what else must you change?"
- ✅ Ceiling on the kernel accept() queue. Default 128–4096 is tiny for Nginx/Redis. Raise to 65535 BUT also raise the **app's listen backlog** — actual queue is `min(app_backlog, somaxconn)`. Pair with `tcp_max_syn_backlog` for inbound half-opens.
- 🟢 Raises somaxconn + mentions app backlog.
- 🟡 Only raises somaxconn.
- 🔴 Doesn't know what it is.

### M1-Q8 ⏱ 4 min — "How would you give an app the ability to bind to port 80 without running as root?"
- ✅ Three options with tradeoffs: (1) reverse proxy on :80 → app on :8080 (preferred cloud pattern); (2) `setcap cap_net_bind_service=+ep /path/to/binary` on the host; (3) in systemd `AmbientCapabilities=CAP_NET_BIND_SERVICE` + `NoNewPrivileges=true`. In K8s: `securityContext.capabilities.add: [NET_BIND_SERVICE]` + `runAsNonRoot: true`.
- 🟢 Any two options + why not root.
- 🟡 One option.
- 🔴 "Just run as root."

---

## Module 2 — Shell Scripting (Bash) (45 min)

### M2-Q1 ⏱ 3 min — "Why is `set -e` alone insufficient, and what's the right prelude?"
- ✅ `set -e` is suppressed in pipelines (without `pipefail`), in `if/while` conditions, after `!`. Prelude: `set -Eeuo pipefail; IFS=$'\n\t'; umask 027`. Add `trap 'err ...' ERR` for logging.
- 🟢 Mentions `pipefail` and `-u`.
- 🟡 Only `set -e`.
- 🔴 Doesn't know pipefail.

### M2-Q2 ⏱ 4 min — "Write (in your head) a safe single-instance lock using `flock`."
- ✅ `exec 9>/var/lock/x.lock; flock -n 9 || { echo already running; exit 0; }`. Lock auto-released at script exit (fd close). Safer than PID file (which doesn't survive crashes). Mentions `-x` for exclusive, `-s` for shared.
- 🟢 Uses flock, correct fd semantics.
- 🟡 Describes PID-file locking (less robust).
- 🔴 "Check if already running with grep ps".

### M2-Q3 ⏱ 5 min — "I need to call a flaky REST API. Design the retry + error handling."
- ✅ Exponential backoff (`sleep $((2**i))`), max N attempts, **don't retry 4xx** (client error, not transient), DO retry 5xx + network/timeout; store body in temp file for parsing; use `--max-time`; emit final status code. Payload via `jq -nc --arg x "$v"` not shell string concat.
- 🟢 Exponential backoff + 4xx/5xx distinction.
- 🟡 Linear retry.
- 🔴 No distinction between client/server errors.

### M2-Q4 ⏱ 4 min — "`while read` from a command works but variables reset. Why and how to fix?"
- ✅ Right side of pipe runs in a subshell; variables set there die when the subshell ends. Fix with process substitution: `while read -r line; do …; done < <(cmd)` — loop runs in the parent shell.
- 🟢 Mentions subshell + uses process substitution.
- 🟡 Notices variables don't persist but doesn't know why.
- 🔴 "That's a bash bug."

### M2-Q5 ⏱ 4 min — "Rotate a log file without losing in-flight writes."
- ✅ `mv app.log app-$(date).log` (inode preserved; app keeps writing to old inode); `kill -HUP $PID` → app reopens; now it writes to a fresh app.log. Alternative: logrotate `copytruncate` is lossy and only for apps that can't SIGHUP.
- 🟢 Mentions mv + SIGHUP.
- 🟡 "Use logrotate" without explaining the trap.
- 🔴 `cp` then `> file` (classic data-loss pattern).

### M2-Q6 ⏱ 3 min — "Cron job works manually but fails under cron. Causes?"
- ✅ Minimal PATH (set in crontab or script), `.bashrc` not sourced, no TTY (interactive-only tools fail), cwd is `$HOME` (use absolute paths), env vars missing (source env file), output discarded (append `>>log 2>&1`), locale differences.
- 🟢 Mentions PATH + absolute paths + log capture.
- 🟡 "PATH probably."
- 🔴 Blames cron.

### M2-Q7 ⏱ 4 min — "You get `$'\r': command not found`. Diagnose and prevent."
- ✅ Script has CRLF line endings (Windows). Fix: `sed -i 's/\r$//' script.sh` or `dos2unix`. Prevent: `.gitattributes` `*.sh text eol=lf`; add a pre-commit hook for line endings.
- 🟢 CRLF + sed fix + prevention.
- 🟡 Knows CRLF but no prevention.
- 🔴 Doesn't recognize it.

### M2-Q8 ⏱ 4 min — "Sketch a trap setup that cleans up a tempdir on ANY exit (normal, signal, error)."
- ✅ `tmp=$(mktemp -d); trap 'rc=$?; rm -rf "$tmp"; exit $rc' EXIT; trap 'exit 130' INT; trap 'exit 143' TERM`. EXIT fires on every path (normal, err with `-e`, after signals that call exit). Explain why not to trap each signal individually for cleanup.
- 🟢 Uses EXIT trap + mktemp.
- 🟡 Traps individual signals (works but redundant).
- 🔴 Skips cleanup altogether.

---

## Module 3 — Git & CI/CD (45 min)

### M3-Q1 ⏱ 4 min — "A teammate force-pushed over your commits. Recover."
- ✅ `git reflog` on local still has pre-push HEAD; `git reset --hard <sha>`; coordinate before `--force-with-lease`. Check CI runner caches for the old commit. Long-term: branch protection disallowing force-push to `main`.
- 🟢 Mentions reflog + prevention.
- 🟡 "Clone again."
- 🔴 "Commits are lost."

### M3-Q2 ⏱ 4 min — "A secret leaked to a public repo 2 days ago. Response plan."
- ✅ **Rotate the secret FIRST** — nothing else matters because forks and clones still have it. Then `git filter-repo` / BFG to rewrite history, force-push, open GitHub support ticket for cache purge. Audit CloudTrail/audit log for unauthorized use. Add gitleaks pre-commit + repo secret scanning to prevent recurrence.
- 🟢 Rotation first + mentions scanning.
- 🟡 Starts with history rewrite.
- 🔴 "Just delete the commit."

### M3-Q3 ⏱ 5 min — "Design an OIDC flow from GitHub Actions to AWS, no stored keys."
- ✅ IAM OIDC provider for `token.actions.githubusercontent.com`; role with trust policy restricting `sub` to `repo:acme/api:environment:prod` (and `aud: sts.amazonaws.com`); workflow `permissions: { id-token: write, contents: read }`; `aws-actions/configure-aws-credentials@v4` with `role-to-assume`. Result: short-lived STS per job, scoped by repo+branch+env.
- 🟢 Mentions OIDC + role trust + permissions block.
- 🟡 "Use secrets with an access key" — wrong, question explicitly forbids.
- 🔴 Suggests storing keys in secrets.

### M3-Q4 ⏱ 4 min — "A reusable workflow was updated and broke all 20 callers. Prevent."
- ✅ **Pin callers to tag/SHA** (`uses: owner/repo/.github/workflows/x.yml@v3.4.1` or @abc123), NEVER `@main`. In the shared repo, release via semver tags; `main` is unstable. Add consumer-side CI validation before promotion.
- 🟢 Pin to tag + versioning discipline.
- 🟡 "Add tests to shared repo" but still floating ref.
- 🔴 "Revert the shared repo."

### M3-Q5 ⏱ 4 min — "Multiple PRs each pass CI but together break `main`. Fix."
- ✅ Semantic merge conflict. Fix: require up-to-date branches before merge; use **merge queue** (GitHub `merge_group` event) — serializes and re-tests PRs as a batch against latest `main`. Jenkins analog: gatekeeper job that rebases + re-tests.
- 🟢 Mentions merge queue / semantic conflict.
- 🟡 "Require rebase before merge" (partial).
- 🔴 Doesn't recognize the failure mode.

### M3-Q6 ⏱ 4 min — "Jenkinsfile is 1500 lines. Refactor plan."
- ✅ Move logic to Shared Library (`vars/` callable steps + `src/` classes); keep Jenkinsfile as orchestration only (stages, params, decisions); introduce Declarative structure; add Groovy unit tests (Spock / JenkinsPipelineUnit); pin library version per Jenkinsfile.
- 🟢 Shared Library + Declarative + pinning.
- 🟡 "Split it into stages."
- 🔴 Suggests rewriting without a strategy.

### M3-Q7 ⏱ 5 min — "Design a pipeline that supports two prod regions with staggered rollout and auto-rollback."
- ✅ Build once (pinned by SHA); deploy region A canary (5→25→100%) via Flagger/Argo Rollouts with Prometheus analysis; soak timer; then region B same pattern; fail at any step → auto `kubectl rollout undo` or Rollouts `abort`; store provenance + SBOM + cosign; audit trail tying commit→approver→ticket.
- 🟢 Canary + metric gates + auto-rollback.
- 🟡 "Deploy to A then B."
- 🔴 Deploys to both regions simultaneously with no gating.

### M3-Q8 ⏱ 3 min — "Post-mortem: a Shared Library update deployed wrong IAM to prod. Controls?"
- ✅ Pin library version in Jenkinsfile (not `@main`); library CI with unit tests + lint; required SRE review on library PRs; policy admission (OPA/Conftest) validating manifests before apply; prod deploy requires approved change ticket; post-mortem action items tracked to closure.
- 🟢 Pinning + policy admission + review.
- 🟡 "Add a code review step."
- 🔴 "Train the junior engineer better."

---

## Module 4 — Containers & Kubernetes (45 min)

### M4-Q1 ⏱ 4 min — "Pod stuck `Pending` for 10 min. Diagnose."
- ✅ `kubectl describe pod` → Events. Causes: insufficient CPU/memory, untolerated taint, affinity unmet, unbound PVC (wrong zone/StorageClass broken). `kubectl get nodes` for capacity/conditions. If Karpenter/CAS, check their logs for provisioning attempts. Fix: lower requests, add toleration, add capacity, fix PVC.
- 🟢 describe + events + 3+ causes.
- 🟡 "Scale cluster."
- 🔴 Deletes the pod.

### M4-Q2 ⏱ 5 min — "502s during rolling deploys. Walk through the fix."
- ✅ LB keeps connection to pod; pod gets SIGTERM, closes socket while LB still routes a request. Fix: `preStop: sleep 15` to let endpoints propagate; `terminationGracePeriodSeconds: 45` > preStop + drain; app traps SIGTERM to stop accept() and finish in-flight; enable `proxy_next_upstream` retry on 502. Bonus: mesh/Cilium for endpoint-ready signaling.
- 🟢 preStop + grace + SIGTERM handler.
- 🟡 "Increase replicas."
- 🔴 Switches to recreate strategy.

### M4-Q3 ⏱ 4 min — "`OOMKilled` (137) but `kubectl top` shows memory below limit. How?"
- ✅ `top` averages via metrics-server; OOM happens at **peak RSS**, which spikes above limit instantly (GC, image decode). Fix: raise `limits.memory`; set `requests == limits` (Guaranteed QoS → OOM killer deprioritizes); set JVM `-Xmx` ≈ 90% of limit; profile heap.
- 🟢 Explains peak vs average + Guaranteed QoS.
- 🟡 "Raise the limit."
- 🔴 "Metrics-server is lying."

### M4-Q4 ⏱ 4 min — "How do you give an EKS pod permission to read an S3 bucket, with no static keys?"
- ✅ **IRSA**: IAM OIDC provider for cluster → IAM role with trust policy restricting `sub` to `system:serviceaccount:ns:sa` → attach S3 read policy → annotate SA `eks.amazonaws.com/role-arn: ...` → SDK auto-exchanges projected token for STS creds. Alternative: **EKS Pod Identity** (newer, agent-based, no OIDC).
- 🟢 IRSA end-to-end.
- 🟡 "Instance profile" (wrong — too broad).
- 🔴 Suggests storing keys in a Secret.

### M4-Q5 ⏱ 4 min — "Explain requests vs limits, and why OOM behavior differs by QoS class."
- ✅ requests = scheduler reservation; limits = cgroup hard cap. QoS classes: **Guaranteed** (requests == limits, OOM-killed last), **Burstable** (requests < limits), **BestEffort** (neither — killed first). Set memory requests == limits for critical workloads. CPU has no OOM — throttles instead.
- 🟢 QoS classes + behavior.
- 🟡 Defines but no QoS.
- 🔴 Confuses CPU and memory behavior.

### M4-Q6 ⏱ 4 min — "The cluster survives pod failures but goes down with one node loss. Why?"
- ✅ All replicas scheduled to the same node (no spread). Fix: `topologySpreadConstraints` with `topologyKey: kubernetes.io/hostname` and `topology.kubernetes.io/zone`; add PDB `minAvailable: 2`. Verify with `kubectl get pods -o wide`. (Legacy: pod anti-affinity.)
- 🟢 Spread + PDB.
- 🟡 Only anti-affinity.
- 🔴 "Add more replicas on the same node."

### M4-Q7 ⏱ 5 min — "Design secure multi-tenant K8s for 20 teams."
- ✅ Namespace per team + NetworkPolicy default-deny; RBAC namespace-scoped, no cluster-wide verbs; ResourceQuota + LimitRange; **Pod Security Admission: restricted**; Kyverno/OPA policies (signed images, no `:latest`, labels required); Workload Identity per workload; GitOps as only writer (Argo CD); audit logs → SIEM; `kubectl auth can-i` as part of onboarding.
- 🟢 Hits 5+ controls across net/RBAC/admission/identity.
- 🟡 Mentions namespaces + RBAC only.
- 🔴 "Give everyone cluster-admin and trust them."

### M4-Q8 ⏱ 3 min — "Latest in prod — why not?"
- ✅ Mutable tag; a deploy may pull different content on different nodes/at different times; rollback is undefined; `imagePullPolicy: Always` adds registry dependency on every restart. Pin by SHA or digest (`image@sha256:…`); only use `latest` in dev.
- 🟢 Mutability + rollback concerns.
- 🟡 "Latest can change."
- 🔴 "No problem, saves tagging work."

---

## Module 5 — Terraform & Ansible (45 min)

### M5-Q1 ⏱ 3 min — "Why remote backend with locking?"
- ✅ Shared state across team + CI; prevent concurrent apply corruption; encryption at rest; versioning for disaster recovery. S3 + DynamoDB (or Azure blob lease, GCS native). Lose state = Terraform forgets what it owns.
- 🟢 Concurrency + recovery + encryption.
- 🟡 "Sharing."
- 🔴 "For backup."

### M5-Q2 ⏱ 4 min — "Workspaces vs directory-per-env — pick and defend."
- ✅ **Directory-per-env in prod**. Separate backend keys, separate credentials, smaller blast radius; harder to accidentally apply to prod when the dev dir only has dev creds. Workspaces share a backend path → "whoops, wrong workspace" is one command away.
- 🟢 Blast radius + separate creds.
- 🟡 Picks but can't articulate why.
- 🔴 "Workspaces because they're simpler" with no risk assessment.

### M5-Q3 ⏱ 4 min — "A module version bump caused unplanned changes across 30 envs. Prevention?"
- ✅ Pin exact module version per env (`?ref=v1.4.2`); promote through dev→stage→prod release train over days; release notes on breaking changes; CI test harness applies new version to a sandbox before promotion; semver discipline.
- 🟢 Pinning + promotion train.
- 🟡 "Test the module."
- 🔴 Keeps `@main`.

### M5-Q4 ⏱ 5 min — "Someone deleted a resource via the console; TF wants to recreate (which would wipe data). Options?"
- ✅ `terraform import` to re-adopt the recreated resource; OR `terraform state rm` + add `removed { lifecycle { destroy = false } }` to stop managing it and rebuild from backups; OR `moved {}` if a different TF resource now owns it. Prevention: IAM denies non-SA principals from mutating `ManagedBy=terraform`-tagged resources; console write access removed.
- 🟢 Import/state rm/removed block + IAM prevention.
- 🟡 "Import it" only.
- 🔴 Blindly runs `apply`.

### M5-Q5 ⏱ 4 min — "An Ansible role works on RHEL but breaks on Ubuntu. Fix architecturally."
- ✅ Per-distro vars files (`vars/Debian.yml`, `vars/RedHat.yml`) + `include_vars: "{{ ansible_facts['distribution'] }}.yml"`; prefer portable modules (`package` dispatches to apt/dnf); test with Molecule across image matrix. Avoid hardcoded package names / paths.
- 🟢 Per-distro vars + Molecule.
- 🟡 Conditional in task (works, doesn't scale).
- 🔴 "Only support RHEL."

### M5-Q6 ⏱ 4 min — "500-host Ansible playbook is slow. Optimize."
- ✅ `forks: 100`, `ansible_pipelining=true`; `strategy: free` for independent plays; **fact caching** (Redis/JSON) + `gather_facts: false` where safe; one `apt` with a list vs looped `apt`; `async:/poll:` for long tasks; `template:` once vs many `lineinfile:`.
- 🟢 forks + pipelining + caching.
- 🟡 Only forks.
- 🔴 "Add more hosts to the controller."

### M5-Q7 ⏱ 4 min — "Team wants to disable TF state locking 'because it's slow'. Response?"
- ✅ Don't. Locking adds milliseconds; what it prevents (concurrent-apply state corruption) takes days to untangle. If applies are truly slow, address root cause: split modules, `-parallelism`, move to Terraform Cloud/Spacelift. Document the risk in writing for the person asking.
- 🟢 Firm no + diagnose real cause.
- 🟡 "Let them, with monitoring."
- 🔴 "OK, disable it."

### M5-Q8 ⏱ 4 min — "Design a secure IaC supply chain with policy-as-code."
- ✅ PR triggers CI → `fmt`/`validate`/`tflint` → **tfsec/checkov** security → **OPA/Conftest or Sentinel** business policies (cost, region allow-list, mandatory tags) → `plan` JSON fed to policy engine → block on deny. Pinned providers + lockfile in CI. Modules signed. Apply only via CI (IAM denies local apply to prod). Audit: CloudTrail on state bucket + lock table.
- 🟢 Multi-stage policy + CI-only apply.
- 🟡 "Add Checkov."
- 🔴 No policy layer, trusts PR review alone.

---

## Module 6 — Cloud (AWS & Azure) (45 min)

### M6-Q1 ⏱ 4 min — "How does IAM policy evaluation work when SCP, Permissions Boundary, and identity policies are all present?"
- ✅ Request allowed only if **all** of SCP + Resource policy + Identity policy + Session policy + Permissions Boundary allow, AND no explicit Deny matches. Implicit deny is the default. Explicit Deny always wins.
- 🟢 All layers + Deny precedence.
- 🟡 Identity + resource only.
- 🔴 "SCP overrides everything."

### M6-Q2 ⏱ 4 min — "Lambda cold starts spiked after a code update. Causes?"
- ✅ Larger package / new heavy dep (SDK v2→v3 tree-shake miss); added VPC config (ENI init); larger container image (image-based cold start grows with size); more imports at init. Fix: Provisioned Concurrency on critical path; smaller image; lazy imports; SnapStart (Java).
- 🟢 3+ causes + Provisioned Concurrency.
- 🟡 One cause.
- 🔴 "Lambda is just slow."

### M6-Q3 ⏱ 5 min — "Design hub-and-spoke for 50 AWS accounts with centralized egress and inspection."
- ✅ AWS Organizations + OUs by env; shared services account; **Transit Gateway** hub; workload VPCs attach to TGW; centralized **egress VPC** with NAT GW + Network Firewall / NVA; `0.0.0.0/0` from workloads routes via TGW to egress VPC; centralized ingress VPC with ALBs; Route 53 Resolver endpoints for hybrid DNS; CloudTrail org trail → central S3; IAM Identity Center (SSO).
- 🟢 TGW + egress VPC + central logging + SSO.
- 🟡 VPC peering (won't scale).
- 🔴 "One flat VPC per account, no peering."

### M6-Q4 ⏱ 4 min — "AWS LB Controller fails to create an ALB for an Ingress. Checklist."
- ✅ IRSA role has the LBC reference policy; subnets tagged `kubernetes.io/role/elb=1` (public) and `internal-elb=1` (private); ≥2 AZs; `IngressClassName: alb`; account ELB quota not exhausted; `alb.ingress.kubernetes.io/scheme` set correctly; controller pod logs for error.
- 🟢 IRSA + subnet tags + logs.
- 🟡 Checks logs only.
- 🔴 "Reinstall the controller."

### M6-Q5 ⏱ 3 min — "What is Azure Workload Identity and when to prefer it?"
- ✅ Federated OIDC trust between Entra ID and K8s ServiceAccount — pods get short-lived Entra tokens via projected token exchange. No client secrets stored. Prefer over the older AAD Pod Identity (deprecated), and over storing AKV client secret in a K8s Secret. Equivalent to IRSA on AWS.
- 🟢 Federation + shortlived + AWS analogy.
- 🟡 "AKS identity for pods."
- 🔴 Suggests storing a client secret.

### M6-Q6 ⏱ 4 min — "An AKS pod can't reach Azure SQL via Private Endpoint. Debug."
- ✅ DNS: does `*.privatelink.database.windows.net` resolve to a private IP? VNet linked to the Private DNS Zone? AKS subnet routed to PE subnet (peering)? NSG on PE subnet allows 1433 from AKS? SQL "deny public" + no VNet rule needed (PE bypasses). `nslookup` + `nc -zv server 1433` inside pod to isolate.
- 🟢 DNS → routing → NSG tree.
- 🟡 "Open the firewall."
- 🔴 "Make the endpoint public."

### M6-Q7 ⏱ 4 min — "Multi-region active/passive in AWS — architecture."
- ✅ Data: **Aurora Global Database** (sub-sec cross-region), DynamoDB global tables, S3 CRR with RTC, Secrets Manager replica secrets, KMS multi-region keys. Traffic: Route 53 health-check failover records. Compute: standby EKS at 10% warm, scale via Karpenter on failover. Observability: out-of-region (Grafana Cloud/Datadog). **Monthly FIS drill**.
- 🟢 Data + traffic + compute + drills.
- 🟡 "RDS with read replica."
- 🔴 "Snapshot every hour."

### M6-Q8 ⏱ 4 min — "IAM policy change broke prod for 40 min. Controls?"
- ✅ IAM changes gated by PR + 2 reviewers; `iam simulate-principal-policy` for critical actions in CI; canary via test account first; `iam:PassRole` restricted by resource; Permissions Boundaries on workload roles; EventBridge alerts on IAM changes → PagerDuty; pre-approved rollback SOP; change freeze during peaks.
- 🟢 Review + simulate + alerts + rollback SOP.
- 🟡 "More reviewers."
- 🔴 Blames the person.

---

## Module 7 — GitOps (ArgoCD) (45 min)

### M7-Q1 ⏱ 3 min — "Push vs Pull deployment — which is GitOps and why does it matter?"
- ✅ Pull. Controller in cluster pulls Git + reconciles. No external credentials stored in CI; continuous drift detection + healing; bidirectional (Git ↔ cluster) observability; clusters are rebuildable. Push (CI runs kubectl) is one-way and requires prod creds in CI.
- 🟢 Pull + 2+ advantages.
- 🟡 "Pull."
- 🔴 "Push."

### M7-Q2 ⏱ 4 min — "`selfHeal=true` is reverting a legitimate change from another controller. Fix without disabling selfHeal."
- ✅ `ignoreDifferences` for the fields owned elsewhere (e.g., HPA-managed `spec.replicas`); enable `syncOptions: RespectIgnoreDifferences=true` + **Server-Side Apply** so Argo and the other controller own different fields on the same object. Last resort: `SkipDryRunOnMissingResource=true` for CRDs.
- 🟢 ignoreDifferences + SSA.
- 🟡 Disables selfHeal (loses healing).
- 🔴 Deletes the other controller.

### M7-Q3 ⏱ 4 min — "Deploy 15 clusters with per-cluster overrides. Architecture."
- ✅ ApplicationSet with `clusters:` or `git:` generator → template references `{{name}}/values.yaml` for per-cluster overrides. New cluster: add label → auto-deploy. Pair with AppProjects per tenant to restrict.
- 🟢 ApplicationSet + per-cluster values.
- 🟡 15 separate Applications by hand.
- 🔴 "Script kubectl across clusters."

### M7-Q4 ⏱ 4 min — "Argo CD app stuck in `Progressing` forever. Debug."
- ✅ `argocd app get` → operation state; UI last-sync for per-resource error; controller logs for sync-failed trace; `kubectl describe` on failing resource (admission webhook denying?); check `syncOptions: Replace=true` for immutable fields; for CRDs, custom health check may be stuck reporting `Progressing` forever.
- 🟢 App events → controller logs → resource events.
- 🟡 "Delete and resync."
- 🔴 Only looks at UI.

### M7-Q5 ⏱ 4 min — "Secret leaked into Git despite using Sealed Secrets. How?"
- ✅ Dev committed the plaintext intermediate before `kubeseal`. **Rotate immediately** — history rewrites don't scrub forks/clones. Prevent: gitleaks pre-commit hook + GitHub secret scanning; migrate to External Secrets Operator so plaintext never touches a dev laptop.
- 🟢 Rotation + prevention.
- 🟡 "Rewrite history."
- 🔴 "Delete the branch."

### M7-Q6 ⏱ 5 min — "Design GitOps for a regulated bank: production needs 2 approvers + change ticket."
- ✅ Manifests repo: branch protection, 2 reviewers, required status checks (lint, validate, OPA/Conftest), signed commits (`signatureKeys` in AppProject), linear history; PR title regex for ticket ID; CI calls ServiceNow to validate ticket is Approved; Argo CD AppProject restricts sources to this repo; Entra PIM for Argo CD admin; audit trail in Git + Argo events + SIEM.
- 🟢 PR + policy + ticket + signed + PIM.
- 🟡 "Add reviewers."
- 🔴 "Give the compliance team kubectl."

### M7-Q7 ⏱ 4 min — "50 clusters across AWS and Azure — one Argo CD or per-cluster?"
- ✅ **It depends on blast radius and compliance**. Options: central hub (easiest, highest risk), **regional hub per tier** (good balance — most common), per-cluster (strict isolation, high ops burden). Argo CD bootstraps itself via Git so re-creation is scripted either way.
- 🟢 All three options + decision factors.
- 🟡 "One for all" with no caveats.
- 🔴 "Per-cluster always."

### M7-Q8 ⏱ 3 min — "An ApplicationSet created 500 bad Applications. Recovery."
- ✅ Delete the ApplicationSet (owner-ref cleans up children). If in Git + selfHeal recreates: pause root app (`--sync-policy none`), fix in Git, resume. Prevent: pre-merge CI validates with `argocd appset generate --dry-run`; alert on `count(argocd_app_info)` sudden spike.
- 🟢 Delete + prevent in CI.
- 🟡 Deletes by hand one-by-one.
- 🔴 Reinstalls Argo CD.

---

## Module 8 — SRE, Prometheus, Grafana (45 min)

### M8-Q1 ⏱ 3 min — "Why histograms over summaries?"
- ✅ Histogram buckets are **additive** — `sum by (le, service)(rate(..._bucket[5m]))` across instances enables `histogram_quantile(...)` for correct multi-instance percentiles. Summaries pre-compute quantiles **per instance** and cannot be combined — averaging quantiles is mathematically wrong.
- 🟢 Additive buckets + avg-of-quantiles pitfall.
- 🟡 "Histograms are more flexible."
- 🔴 Picks summaries.

### M8-Q2 ⏱ 5 min — "Design a multi-window multi-burn-rate SLO alert for a 99.9% service."
- ✅ 4 tiers:
  - **Page** 14.4× burn over 5m **AND** 1h (budget: 2% in 1h)
  - **Page** 6× burn over 30m **AND** 6h (5% in 6h)
  - **Ticket** 3× over 2h **AND** 1d
  - **Ticket** 1× over 6h **AND** 3d
  Both windows must exceed to fire. Recording rules precompute per-window error ratios. Each alert has `runbook` annotation.
- 🟢 4 tiers + both-windows rule + runbook.
- 🟡 Single-window threshold alert.
- 🔴 "Fire when errors > 0."

### M8-Q3 ⏱ 4 min — "Prometheus memory exploded after a deploy. Diagnose."
- ✅ Cardinality explosion. Check `/api/v1/status/tsdb` for top label-value counts; `prometheus_tsdb_symbol_table_size_bytes` trend; `scrape_samples_scraped{job=...}` per target. Common cause: user IDs / dynamic paths used as labels. Fix: `metric_relabel_configs: labeldrop` at scrape; fix source instrumentation; move high-cardinality values to logs/traces.
- 🟢 Cardinality + diagnostic path + fix.
- 🟡 "Scale up Prometheus."
- 🔴 Deletes TSDB.

### M8-Q4 ⏱ 4 min — "HA Prometheus pair causes alert flapping. Why?"
- ✅ Two replicas scrape independently; timing differs slightly; one sees condition true, the other false → dedup in Alertmanager resolves immediately. Fix: identical `external_labels` except `replica`; configure Alertmanager HA cluster correctly; or run **Thanos ruler / Mimir ruler** so alerts evaluate once against deduped data.
- 🟢 Timing + ruler offload.
- 🟡 "Add more replicas."
- 🔴 Disables HA.

### M8-Q5 ⏱ 4 min — "p99 latency at 2s, p50 at 50ms. Interpret and investigate."
- ✅ Tail-latency problem — small fraction of requests dramatically slower. Causes: GC pauses, DB pool exhaustion, slow dep, noisy neighbor, cold cache, cross-AZ. Investigate: Prometheus exemplars → Tempo for slow traces; per-pod p99 (one bad pod?); downstream p99; APM span tree. Fix per cause (pool, cache, pin to AZ).
- 🟢 Tail concept + 3+ causes + exemplar workflow.
- 🟡 "Scale the service."
- 🔴 Only looks at average.

### M8-Q6 ⏱ 4 min — "Silent-failure alerting — what and how."
- ✅ Monitor for ABSENCE: `absent(up{job="api"})` or `up == 0 for 5m`. Without this, a crashed exporter = no metrics = no alerts = silent outage. Add **DeadMansSwitch / Watchdog** — perpetual alert routed to external heartbeat monitor (healthchecks.io); heartbeat stops → external pager fires → proves monitoring itself works.
- 🟢 absent/up==0 + DeadMansSwitch.
- 🟡 Only talks about threshold alerts.
- 🔴 "We'd see it on the dashboard."

### M8-Q7 ⏱ 5 min — "Design observability for 200 microservices."
- ✅ Standard: every service emits RED metrics + OTel traces + JSON logs with `trace_id`. **Collection**: Prometheus → remote-write to Mimir; OTel Collector → Tempo (tail-sampling: errors + slow + 2%); Fluent Bit → Loki. **Storage**: 13-mo metrics, 30d traces/logs, S3-backed. **Query**: Grafana single pane. **Alerts**: multi-burn-rate per service via Sloth/Pyrra. **On-call**: PagerDuty; runbooks in Git linked in alert annotations.
- 🟢 Full stack + sampling + SLO-as-code.
- 🟡 Mentions Prom + Grafana only.
- 🔴 Buys an all-in-one SaaS with no justification.

### M8-Q8 ⏱ 4 min — "SLO healthy but customers complain. Why and fix?"
- ✅ Possible causes: SLI doesn't reflect real UX (counts 200s that return empty bodies); SLO is cluster-wide but a specific endpoint/tenant is broken; measurement point is wrong (server-side success but TLS handshakes fail at CDN). Fix: refine SLIs per critical user journey; measure from the edge (synthetic probes, RUM); per-tenant SLOs; add dashboards per journey.
- 🟢 3 hypotheses + journey-level SLIs + edge measurement.
- 🟡 "Add more metrics."
- 🔴 "Our SLO says we're fine."

---

## Module 9 — Capstone whiteboard (open-ended, 60 min)

Pick **one** of the five capstones from Module 9 as your whiteboard. Expected deliverables within the hour:

### Scoring rubric (Senior = all items present, discussed with tradeoffs)

- [ ] **Business context stated** in your own words (2 min)
- [ ] **Diagram drawn** with L7/L4/data/control planes labeled (10 min)
- [ ] **Tech stack table** with 1-line justification per choice (10 min)
- [ ] **Top 5 design decisions** with "why not alternative X" for each (10 min)
- [ ] **CI/CD flow** with specific gates (SAST, scans, approvals, canary) (8 min)
- [ ] **Observability**: SLIs/SLOs per service, exemplars, alerting (5 min)
- [ ] **Security**: identity federation, policy-as-code, secret management, admission (5 min)
- [ ] **DR / failover** story with RTO/RPO numbers (5 min)
- [ ] **Cost optimizations** with rough magnitudes (3 min)
- [ ] **3 pitfalls** and how this architecture avoids them (2 min)

**Senior signal**: you discuss **tradeoffs**, not just picks. "I chose X because Y, but at scale Z we'd switch to A because of B."

---

## Module 10 — Behavioral mock (45 min, 6 questions × 7 min)

Use STAR. Each answer ~2–3 min; interviewer follow-ups ~2 min.

### B-Q1 ⏱ 7 min — "Walk me through the worst production incident you've handled."
- ✅ Specific incident; your role (not team's); the diagnostic path; the mitigation (rollback-first bias); the follow-up action items you drove to closure; measurable outcome.
- 🟢 STAR + metrics + 1 lesson.
- 🟡 Describes incident but not your role.
- 🔴 "We had an outage but I wasn't really involved."

### B-Q2 ⏱ 7 min — "Tell me about a time you disagreed with a technical decision."
- ✅ Framing (shared goal), written tradeoffs, offered a compromise, accepted the outcome, moved on without resentment, and the final result (good or bad) with your takeaway.
- 🟢 Disagreed respectfully + evidence + outcome.
- 🟡 Makes it about who was right.
- 🔴 Describes arguing until they won.

### B-Q3 ⏱ 7 min — "Tell me about a time you failed."
- ✅ Real failure (not disguised success); specific action that was wrong; immediate response (own it, communicate, mitigate); systemic fix that prevents recurrence; evidence you've applied the lesson since.
- 🟢 Real failure + systemic fix + re-application.
- 🟡 "My weakness is perfectionism" tier.
- 🔴 Blames others or the system.

### B-Q4 ⏱ 7 min — "How do you balance reliability work vs feature work?"
- ✅ Error budget framing; show the explicit tradeoff is **data-driven** not political; example of when you paused feature work; example of when you shipped bold features because budget was healthy; how you communicated the tradeoff to product.
- 🟢 Error budget + concrete examples both ways + product comms.
- 🟡 "We prioritize reliability" (vague).
- 🔴 "Features always win" or "reliability always wins."

### B-Q5 ⏱ 7 min — "Describe a time you had to influence without authority."
- ✅ Cross-team initiative; your approach (make it easy, show benefit, get early wins, make the hard-to-say-yes path obvious); specific metric for adoption; how you handled the holdouts (escalation only after genuine help).
- 🟢 Approach + adoption metric + handling holdouts.
- 🟡 "I convinced them."
- 🔴 Describes mandates / authority borrowing without consent.

### B-Q6 ⏱ 7 min — "What would success look like for you in this role at 6 months?"
- ✅ Specific, measurable, tied to their business (you've researched the company); mix of delivery (shipping a platform improvement) + relationships (trust with 3 named stakeholder roles) + learning (mastering a part of their stack); humble about ramp-up.
- 🟢 Specific + measurable + humble.
- 🟡 Generic ("be a good team member").
- 🔴 "Promoted to senior" (self-centered).

---

## Scoring summary

- **Per module (8 questions × 2 pts):** ≥12/16 Senior · 8–11 Mid · <8 keep practicing.
- **Capstone whiteboard:** 8/10 items hit with tradeoff discussion = Senior.
- **Behavioral:** all 6 STAR-formatted, ≤3 min each, zero blame = Senior signal.

Aggregate across 8 technical modules + capstone + behavioral and you have a reliable self-assessment of your current interview level.

---

## Daily practice schedule (2 weeks)

| Day | Focus |
|---|---|
| 1 | M1 mock; reread Module 1 weak spots |
| 2 | M2 mock; reread Module 2 weak spots |
| 3 | M3 mock; reread Module 3 weak spots |
| 4 | M4 mock; reread Module 4 weak spots |
| 5 | M5 mock; reread Module 5 weak spots |
| 6 | M6 mock; reread Module 6 weak spots |
| 7 | Rest / re-do weakest module |
| 8 | M7 mock |
| 9 | M8 mock |
| 10 | Capstone whiteboard (do all five, 60 min each over 2–3 days) |
| 11 | Capstone continued |
| 12 | Behavioral mock (record yourself) |
| 13 | Full mixed mock: 20 min technical + 20 min system design + 20 min behavioral |
| 14 | Rest + "questions to ask them" rehearsal |

Good luck — you've got this.
