# Module 9 — 5 End-to-End Real-World Capstone Projects

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Module 9 integrates everything from Modules 1–8 into **five distinct end-to-end architectures**. For each:
> **Business Context → Architecture Diagram → Full Tech Stack → Key Design Decisions → CI/CD → Observability → Security/Compliance → Cost & Scaling → Pitfalls → Interview Talking Points**.

---

## Table of Contents

1. [Capstone 1 — Microservices on EKS with GitOps](#capstone-1--microservices-on-eks-with-gitops)
2. [Capstone 2 — Hybrid Cloud Deployment on AKS](#capstone-2--hybrid-cloud-deployment-on-aks)
3. [Capstone 3 — Serverless + Containerized Hybrid](#capstone-3--serverless--containerized-hybrid)
4. [Capstone 4 — High-Compliance Enterprise Pipeline](#capstone-4--high-compliance-enterprise-pipeline)
5. [Capstone 5 — Disaster Recovery Multi-Region Setup](#capstone-5--disaster-recovery-multi-region-setup)

---

## Capstone 1 — Microservices on EKS with GitOps

### Business Context
Consumer SaaS company. ~40 microservices (Node + Go). 3 engineering teams. Goal: every commit to `main` reaches production in <30 min, zero-downtime, with automatic rollback if SLOs degrade.

### Architecture (ASCII)

```
                        ┌────────────────────┐
  Users ──► Route53 ───►│ CloudFront + WAF   │
                        └─────────┬──────────┘
                                  │
                        ┌─────────▼──────────┐
                        │ Internet-facing ALB│ (per public service)
                        └─────────┬──────────┘
                                  │ (ALB targets pod IPs via LB Controller)
            ┌────────── EKS Cluster (prod, us-east-1, 3 AZs) ──────────┐
            │  Istio Ambient Mesh (mTLS + policy)                       │
            │   ┌────────────┐ ┌────────────┐ ┌────────────┐            │
            │   │ orders-api │ │ users-api  │ │ catalog-api│ ...40 svcs │
            │   └─────┬──────┘ └─────┬──────┘ └─────┬──────┘            │
            │         ▼              ▼              ▼                   │
            │   ┌────────────────────────────────────────┐              │
            │   │ Argo Rollouts (canary w/ Prom analysis)│              │
            │   └────────────────────────────────────────┘              │
            │                                                           │
            │   Karpenter (node JIT) · AWS LB Controller · CoreDNS      │
            │   NodeLocal DNSCache · External Secrets · Cert-Manager    │
            └────────────────────────────┬──────────────────────────────┘
                                         │
      ┌────────────┬──────────┬──────────┼──────────┬──────────┐
      ▼            ▼          ▼          ▼          ▼          ▼
  Aurora       Elasticache    MSK       OpenSearch  S3        Secrets
 PostgreSQL     Redis       Kafka       (logs)              Manager
(Multi-AZ)   (cluster mode)  (3-AZ)     (via Fluent Bit)   (per-svc)

      ┌─────────────────── GitOps / Observability ───────────────────┐
      │ Argo CD (mgmt cluster) → syncs manifests repo → EKS clusters │
      │ Prometheus (2x HA) → remote-write → Grafana Mimir (S3)       │
      │ Tempo (traces) · Loki (logs) · Grafana (UI, SSO)             │
      │ Alertmanager → PagerDuty + Slack                             │
      └──────────────────────────────────────────────────────────────┘
```

### Full Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Cloud | AWS, multi-AZ us-east-1 | Mature EKS/VPC CNI ecosystem |
| Compute | EKS 1.30 + **Karpenter** | Faster node provisioning, Spot + Graviton mix |
| Networking | Istio **Ambient Mesh** | mTLS everywhere, policy, no sidecar overhead |
| Ingress | ALB via AWS LB Controller (`ip` target type) | Pod IP routing, no NodePort hop |
| CI | GitHub Actions (OIDC → AWS) | SHA-pinned actions, matrix, reusable workflows |
| CD | **Argo CD** + **Argo Rollouts** | Pull model, canary with metric gates |
| IaC | Terraform (per-env dirs) + modules pinned by git tag | Env isolation, reviewable PRs |
| State | S3 (versioned + MFA delete + KMS) + DynamoDB locks | Battle-tested backend |
| Secrets | **External Secrets** from AWS Secrets Manager | IRSA auth, rotation centralized |
| Data | Aurora PostgreSQL (Multi-AZ), ElastiCache Redis, MSK Kafka | Managed, cross-AZ |
| Observability | Prometheus → Mimir, Tempo, Loki, Grafana (SSO), PagerDuty | Open stack, multi-tenant |
| Security | Pod Security Admission `restricted`, Kyverno, Falco, cosign | Defense in depth |

### Key Design Decisions

1. **One Argo CD hub cluster → spoke clusters per env.** Prod blast radius isolated; same model regardless of tenant count.
2. **Pin container images by digest** (`image@sha256:...`) — deploys reproducible across time; rollback is "redeploy prior SHA".
3. **Argo Rollouts canary with Prometheus `AnalysisTemplate`** on success rate + p99 → **auto-abort** if SLI regresses during rollout.
4. **Karpenter > Cluster Autoscaler** for 60-sec scale-up, better Spot bin-packing, consolidates underused nodes.
5. **Istio Ambient** (no sidecars) — cut resource overhead ~30% and simplified pod lifecycle vs sidecar mesh.
6. **IRSA** for every pod needing AWS APIs. Zero static keys.
7. **`terminationGracePeriodSeconds: 45` + `preStop sleep 15`** on every workload → no 502s during rollouts.
8. **ApplicationSet with `git` generator** pointing to `services/*` dir → adding a new service is one PR in the manifests repo.

### CI/CD Flow

```
  dev PR  → GitHub Actions
            ├── unit tests (matrix: node 18/20)
            ├── Trivy image scan (HIGH/CRITICAL fail)
            ├── SBOM (CycloneDX) + cosign sign + SLSA provenance
            └── docker build → push to ECR (tag = <sha>)
                       │
  merge main          ▼
  (image-updater) ─► commits new tag to manifests repo
                       │
  Argo CD watches ◄────┘
       │
       └── Rollouts canary: 5% → analysis → 25% → 50% → 100%
              │
              └── fail analysis → auto-abort → notify Slack + PagerDuty
```

### Observability

- Every service exposes `/metrics` (RED pattern via client library) and OTLP traces.
- Prometheus (HA pair) scrapes all pods; remote-writes to Mimir (13-mo retention).
- OTel Collector DaemonSet → Tempo (tail-sampling: keep errors + slow + 2% baseline).
- Fluent Bit → Loki with `trace_id` log labels for cross-pillar correlation.
- **SLO-as-code** via Sloth: one YAML per service → auto-generated recording + multi-burn-rate alerts.
- Grafana dashboards provisioned from Git (`terraform-provider-grafana`).

### Security / Compliance

- OIDC-federated GitHub → AWS (no long-lived keys).
- Pod Security Admission `restricted` on every namespace.
- Kyverno policies: signed images only (cosign verify), no `:latest`, resource limits present, labels enforced.
- Falco for runtime anomaly detection (shell in container, sensitive mounts).
- Default-deny NetworkPolicy per namespace; Istio mTLS STRICT.
- Secrets never in Git; External Secrets with IRSA + Secrets Manager.
- CloudTrail org trail → central S3 → Athena; GuardDuty + Security Hub enabled.

### Cost & Scaling

- Karpenter mixes m6i/m6a/c7g families + 70% Spot for non-critical workloads → ~40% lower EC2 bill.
- Single Ingress ALB per public domain, path-routed to services → avoids per-service LB cost.
- gp3 everywhere (decoupled IOPS); `Retain` reclaimPolicy on stateful PVCs.
- Right-sizing via VPA recommender + quarterly audit.
- S3 Intelligent-Tiering for Loki/Mimir backing buckets.

### Common Pitfalls (and how this architecture avoids them)

| Pitfall | Avoidance |
|---|---|
| Image `:latest` in prod | Admission policy rejects; tags pinned by SHA |
| Argo CD fights HPA on replicas | `ignoreDifferences` on `spec.replicas` + SSA |
| 502s during rollouts | `preStop sleep 15` + grace period + ALB retry |
| Secret in Git | ESO + pre-commit `gitleaks` |
| Cardinality explosion | `write_relabel_configs` drop + ServiceMonitor review |
| Pods survive AZ loss but service dies | `topologySpreadConstraints` on zone; PDB `minAvailable: 2` |

### Interview Talking Points

- **"Why Argo Rollouts over native Deployments?"** → metric-gated progressive delivery with automatic rollback; native rolling updates are blind to SLIs.
- **"Why GitOps instead of CI pushing kubectl?"** → single source of truth + continuous reconciliation + no prod creds in CI.
- **"How do you deploy 40 services without stepping on each other?"** → ApplicationSet generator per service dir, independent sync, per-service AppProject RBAC.
- **"How do you prove a deployment didn't cause a regression?"** → correlate deploy annotation marker on SLO dashboard; error budget burn attributed by time window.

---

## Capstone 2 — Hybrid Cloud Deployment on AKS

### Business Context
Enterprise healthcare SaaS (HIPAA). PHI must stay in on-prem OpenShift (regulatory). Stateless front-end + analytics scale on **AKS**. Needs private connectivity, single identity, unified observability, zero PHI leaving on-prem.

### Architecture

```
                         Users (HTTPS)
                              │
                     ┌────────▼───────────┐
                     │ Azure Front Door   │ (global anycast + WAF)
                     └────────┬───────────┘
                              │
                     ┌────────▼───────────┐
                     │ App Gateway (WAF)  │ (regional ingress)
                     └────────┬───────────┘
                              │
             ┌────────── AKS (prod, eastus2, 3 zones) ──────────┐
             │ Azure CNI · Cilium NetworkPolicy · Workload ID   │
             │  ┌──────────────────────────────────────────┐    │
             │  │ frontend  analytics  jobs (stateless)    │    │
             │  └──────────────────────────────────────────┘    │
             │  Argo CD · External Secrets (Key Vault)          │
             └──────────────────────────┬───────────────────────┘
                                        │
     ExpressRoute (Private Peering) ────┼──── On-prem DC
     +  Private DNS Zone resolution     │
                                        ▼
             ┌─────── OpenShift (on-prem, PHI) ───────┐
             │  patient-records-api (REST+mTLS)       │
             │  Oracle 19c  · Vault (secrets)         │
             │  Prometheus / Fluentd ──► Azure Monitor│
             └────────────────────────────────────────┘

  Identity: Microsoft Entra ID tenant (SSO for AKS, Azure, OpenShift via OIDC/SAML)
  Observability: Azure Monitor (metrics+logs) + Grafana + Tempo
  CI: Azure DevOps (self-hosted agents in on-prem + MS-hosted for public) with WIF
```

### Full Tech Stack

| Layer | On-prem (PHI) | Azure (non-PHI) |
|---|---|---|
| Compute | OpenShift 4.14 | AKS 1.30 |
| DB | Oracle 19c RAC | Cosmos DB (SQL API) for analytics, Azure Cache for Redis |
| Secrets | HashiCorp Vault | Azure Key Vault (ESO) |
| Ingress | OpenShift Route | Front Door → App Gateway |
| Mesh | Red Hat Service Mesh (Istio) | Istio |
| CI/CD | Azure DevOps (self-hosted agent pool in on-prem VNet) | Azure DevOps (MS-hosted + WIF) |
| IaC | Ansible for OpenShift / baremetal | Terraform + Bicep |
| Observability | Prom/Fluentd → Azure Monitor private link | Azure Monitor + Grafana Managed |
| Identity | Entra ID (via OIDC to OpenShift OAuth) | Entra ID + Workload Identity |
| Network | ExpressRoute private peering | VNet peered to hub |

### Key Design Decisions

1. **PHI stays on-prem.** APIs that touch PHI run only in OpenShift; AKS calls them via **mTLS over ExpressRoute** with Istio federation (SPIRE/SPIFFE for identity).
2. **Single identity plane (Entra ID).** OpenShift OAuth federates with Entra → one SSO for dev, cluster admin, and app auth.
3. **Private DNS resolution via DNS forwarders** in the hub VNet → on-prem Infoblox/BIND; split-horizon avoids leaking private names.
4. **Unified GitOps**: Argo CD instance per cluster (two separate blast radii), both syncing from the same central manifests repo (separate paths per cluster).
5. **Unified observability**: on-prem Prometheus remote-writes to **Azure Monitor** via Private Link; Grafana Managed queries both.
6. **Change audit across both clouds**: on-prem Vault audit logs + Azure Activity Log → Microsoft Sentinel SIEM.

### CI/CD Flow

```
Repo (Azure DevOps)
  ├── frontend (AKS)      ─► pipeline uses WIF to Azure, pushes to ACR, updates manifests
  ├── analytics (AKS)     ─► same
  └── patient-records     ─► pipeline runs on SELF-HOSTED agent in on-prem VNet,
                             pushes to on-prem Quay, updates OpenShift manifests
                             (never has outbound internet; secrets from Vault)

Argo CD (per cluster) ─► syncs matching path in manifests repo
                     ─► progressive delivery via OpenShift Argo Rollouts / Flagger
```

### Observability

- **Azure Monitor** as the common sink. On-prem Prometheus remote-writes over Private Link.
- Grafana Managed queries Azure Monitor + Log Analytics + any direct Prometheus.
- Trace propagation (W3C `traceparent`) across the ExpressRoute hop → full span tree even for cross-cloud calls.
- SLO dashboards per user journey; alerting via Alertmanager → PagerDuty.

### Security / Compliance (HIPAA)

- Technical safeguards:
  - Encryption in transit: mTLS enforced via Istio / OpenShift SM; TLS 1.2+ everywhere.
  - Encryption at rest: Oracle TDE on-prem; Azure Disk encryption + CMK (customer-managed key in Key Vault HSM).
  - Access controls: Entra ID + PIM (just-in-time elevation), hardware MFA for privileged roles.
  - Audit logs: OpenShift audit + CloudTrail-equivalent in Azure (Activity + Diagnostic) → Sentinel; 7-year retention on PHI access logs.
- Administrative safeguards: BAA with Microsoft; change management via Jira integrated with pipeline approvals.
- Physical safeguards: on-prem DC SOC-2; Azure regions compliant.
- **No PHI leaves on-prem** — enforced by Istio AuthorizationPolicy + egress gateway allowlists + DLP scanning on cross-boundary API responses.

### Cost & Scaling

- AKS uses auto-scaled user node pools (Spot for batch, On-Demand for user-facing).
- On-prem baseline sized for peak PHI workloads; spill-over analytics push to AKS (Cosmos DB).
- ExpressRoute bandwidth metered — monitor and alert on spike (indicator of accidental large transfer).

### Common Pitfalls

| Pitfall | Avoidance |
|---|---|
| PHI accidentally in Azure logs | Log scrubber + DLP scan; per-app allow-list of fields exported |
| Expensive cross-cloud chatter | Cache reference data in AKS; only authorize/lookup over ExpressRoute |
| Double identity systems | Federate OpenShift to Entra via OIDC; single SSO |
| Divergent manifests between clusters | Same repo, per-cluster path overlays via Kustomize |

### Interview Talking Points

- **"How do you keep PHI on-prem while still enabling cloud-scale analytics?"** → de-identified feed over ExpressRoute; AuthZ Policy + egress gateway hard-stop on identifiers.
- **"How is identity unified?"** → Entra ID as the single IdP; OpenShift OAuth + AKS Workload Identity both federate.
- **"What's the cost of hybrid?"** → ExpressRoute bandwidth, dual ops (on-prem + cloud), skill matrix (OpenShift + AKS). Offset by compliance satisfaction and elastic scale for non-PHI.

---

## Capstone 3 — Serverless + Containerized Hybrid

### Business Context
Event-driven startup. Burst traffic (webhook ingestion, async processing), long-running stateful workers (ML inference). Minimize ops burden and ride-the-line on cost: use **Lambda** where it fits, **EKS + Fargate** where Lambda limits bite.

### Architecture

```
Webhooks / APIs ──► API Gateway (HTTP APIs, JWT authorizer)
                       │
                       ├── /ingest       ─► Lambda (Node, 1 GB, 30s)   ─► SQS ─► ...
                       ├── /events       ─► Lambda ─► EventBridge
                       └── /predict      ─► ALB ───► EKS Fargate (python ML pod, GPU)

Async queues ──► SQS ──► Lambda consumers (batch size 10, concurrency 100)
                      └─► DLQ (3 retries) ─► DLQ Lambda alerts PagerDuty

Workflow orchestration: Step Functions Standard
   ├── step1: Lambda  (enrich)
   ├── step2: Fargate task (long-running transcoder, 15m–1h)
   └── step3: Lambda  (notify)

Data:
  - DynamoDB (single-table design, on-demand)
  - S3 (artifacts, versioning + lifecycle)
  - Aurora Serverless v2 PostgreSQL (metadata)

Observability:
  - CloudWatch Logs + Metrics + X-Ray (traces)
  - Datadog for unified view + SLO tracking
```

### Full Tech Stack

| Workload Type | Where | Why |
|---|---|---|
| HTTP ingestion (short, bursty) | Lambda behind API Gateway | Auto-scale to 0, pay per request, cold start acceptable (<200 ms) |
| Async processors (idempotent) | Lambda + SQS | Built-in retry/DLQ/backoff |
| ML inference (GPU, >15 min) | EKS Fargate / GPU node group | Lambda 15-min + 10 GB mem too small; GPU needed |
| Orchestration (multi-step jobs) | Step Functions Standard | Visual, retry/catch per step, mixes Lambda + ECS/Fargate |
| State | DynamoDB + S3 + Aurora Serverless v2 | Serverless scale-to-zero (Aurora v2 min ACU = 0.5) |
| CI/CD | GitHub Actions + SAM / CDK | Tight Lambda tooling; CDK for TypeScript IaC |
| Observability | CloudWatch + Datadog | Datadog for cross-service correlation + SLOs |

### Key Design Decisions

1. **Start serverless by default; escape to containers only when Lambda hits a limit** (15-min timeout, 10 GB mem, GPU, long-lived connections like WebSockets).
2. **Idempotency keys** on every message handler (DynamoDB conditional writes) — SQS at-least-once delivery.
3. **Provisioned Concurrency** on latency-sensitive Lambdas (`/ingest`) to kill cold starts; cost-controlled with `AutoScaling` on provisioned conc based on utilization.
4. **Step Functions Standard** (not Express) for long workflows — durable, replayable, 1-year retention.
5. **Single-table DynamoDB design** — fewer tables = cheaper scaling + atomic multi-item operations via `TransactWriteItems`.
6. **Fargate for GPU/long-running**, not EC2 nodes — zero node ops.
7. **X-Ray + Datadog APM** — X-Ray native integration gives free span data from Lambda/API GW; Datadog adds dashboards + SLOs.

### CI/CD Flow

```
GH Actions (OIDC → AWS):
  ├── unit tests (Node + Python)
  ├── sam build / cdk synth
  ├── security scan (bandit, npm audit, Trivy for containers)
  ├── sam deploy / cdk deploy --strict  (CloudFormation change-set)
  └── Lambda alias canary:
        AWS CodeDeploy preference 'Canary10Percent5Minutes'
        CloudWatch alarm = auto-rollback
```

- For Fargate services: image in ECR tagged by SHA; CDK updates ECS service → wait for `services-stable`.

### Observability

- Every Lambda has structured JSON logs (CloudWatch Logs) + X-Ray tracing enabled.
- EMF (Embedded Metric Format) for custom metrics → CloudWatch without PutMetricData calls (cheap, high-volume).
- Datadog Forwarder Lambda streams CloudWatch to Datadog; APM auto-correlates traces.
- SLOs in Datadog on per-endpoint error rate + p99; burn-rate alerts to PagerDuty.
- Step Functions execution history is the audit log for long jobs.

### Security

- **Per-function IAM role** (least privilege). No shared Lambda role.
- API Gateway JWT authorizer via Cognito or Entra ID.
- Secrets in Secrets Manager; Lambda reads once per execution, cached in container.
- VPC endpoints for S3/DynamoDB/Secrets Manager → no NAT required for Lambdas in VPC.
- WAF on API Gateway for rate limit + geo-block + common exploit rules.
- GuardDuty + Security Hub + IAM Access Analyzer.

### Cost & Scaling

- Lambda cost scales linearly with traffic; **no idle cost**.
- Provisioned Concurrency only on latency-critical paths (small subset) → predictable low cold-start cost.
- Fargate billed per second per vCPU/GB; use ARM64 (Graviton) Fargate for 20% savings.
- Aurora Serverless v2 scales to 0.5 ACU idle → ~$30/mo baseline.
- Cost Explorer dashboard; budget alerts per team.

### Common Pitfalls

| Pitfall | Avoidance |
|---|---|
| Lambda runaway cost on infinite loop | Reserved concurrency cap per function |
| SQS DLQ silently filling | Alarm on `ApproximateNumberOfMessagesVisible` on DLQ > 0 |
| Cold starts on login endpoints | Provisioned Concurrency + Lambda SnapStart (Java) |
| X-Ray costs > compute cost | Sampling rules; keep errors + 5% baseline |
| DynamoDB hot partition | PK includes date/hash suffix; `AdaptiveCapacity` on |
| Step Functions state too large | Pass by reference (S3 pointer), not by value |

### Interview Talking Points

- **"When would you NOT pick serverless?"** → >15-min work, GPU/large mem, persistent connections (WS/gRPC long-lived), extreme throughput where per-request cost > per-hour EC2, or when cold starts are unacceptable and Provisioned Concurrency cost outweighs EC2.
- **"How do you handle Lambda cold starts for a login API?"** → Provisioned Concurrency sized to p95 traffic + autoscaling; keep deployment package tiny; `init` outside handler; SnapStart on Java.
- **"How do you ensure exactly-once processing from SQS?"** → Idempotency keys stored in DynamoDB with `ConditionExpression` on insert; dedupe window per business rule.

---

## Capstone 4 — High-Compliance Enterprise Pipeline

### Business Context
Global bank. Regulatory: SOX, PCI-DSS, GDPR. Every change to production requires two-reviewer approval tied to a Jira CR; full immutable audit trail; zero direct human access to prod; image + manifest signing; air-gapped artifact repos. Target: pipeline passes auditor review out-of-the-box.

### Architecture

```
┌──────────────── Developers ───────────────┐
│  Push to feature branch                   │
└──────┬────────────────────────────────────┘
       │
   ┌───▼────┐  (signed commits required)
   │ GitHub │   Branch protection + CODEOWNERS + 2 reviewers
   │ Enterprise
   └───┬────┘
       │ PR
┌──────▼──────────── Jenkins (hardened) ────────────────┐
│ 1. Checkout (verify commit signatures)                │
│ 2. SAST (Checkmarx) · SCA (Snyk) · secret scan        │
│ 3. Unit + integration tests                           │
│ 4. Build artifact → sign with cosign (key in HSM)     │
│ 5. SBOM (CycloneDX) → push to central registry        │
│ 6. SLSA Level 3 provenance attestation                │
│ 7. Push image to **internal Artifactory** (air-gapped)│
│ 8. OPA policy check (naming, tags, size, base image)  │
└──────┬────────────────────────────────────────────────┘
       │ (plan uploaded as artifact)
       ▼
┌──────────────── Change Advisory Board gate ───────────┐
│ ServiceNow CR with Jira link, risk score, roll-back   │
│ 2 approvers (dev lead + SRE)                          │
│ Scheduled maintenance window required                 │
└──────┬────────────────────────────────────────────────┘
       │ (approved)
       ▼
┌──────── Argo CD (manages prod K8s) ───────────────────┐
│  AppProject: signatureKeys required                    │
│  Kyverno: verify cosign signature on EVERY image      │
│  Sync only on tag matching 'release/*'                │
└──────┬────────────────────────────────────────────────┘
       │
       ▼
┌──────── Prod K8s (on-prem OpenShift or regulated cloud) ─────┐
│  PSA restricted · default-deny NP · Istio mTLS STRICT        │
│  Encryption at rest (KMS HSM) · PII tokenization vault       │
│  No human kubectl to prod (RBAC denies humans entirely)      │
└──────────────────────────────────────────────────────────────┘

Audit trail → Splunk / Sentinel (7-year retention, WORM)
```

### Full Tech Stack

| Function | Choice | Why |
|---|---|---|
| VCS | GitHub Enterprise with signed commits | Branch protection + CODEOWNERS |
| CI | Jenkins on hardened K8s with ephemeral agents | On-prem, air-gapped, extensible |
| SAST | Checkmarx or SonarQube Enterprise | SOX-grade static analysis |
| SCA | Snyk / Anchore | CVE + license risk |
| Secret scan | Gitleaks + GitHub Advanced Security | Blocks credential leaks |
| Signing | **cosign** with keys in **AWS CloudHSM / Azure Key Vault HSM** | Cryptographic provenance |
| SBOM | CycloneDX + Grafeas | Stored per artifact |
| Artifact | **JFrog Artifactory** (air-gapped mirror of allowed OSS) | No internet pull in prod |
| Policy | OPA Conftest (CI) + Kyverno / OPA Gatekeeper (cluster admission) | Policy-as-code |
| Change control | ServiceNow + Jira integration via REST | Auditor-friendly |
| GitOps | Argo CD with `signatureKeys`, cluster behind bastion | No human access |
| Runtime | OpenShift / regulated cloud K8s | Hardened defaults, FIPS |
| SIEM | Splunk Enterprise or Microsoft Sentinel | WORM retention |
| Secrets | HashiCorp Vault + HSM-backed | Transit encryption, dynamic DB creds |
| Data | Oracle/PostgreSQL with TDE + Vault tokenization for PII | GDPR pseudonymization |

### Key Design Decisions

1. **Signed commits enforced** (`signatureKeys`) end-to-end — Git → artifact → manifest → K8s admission.
2. **Zero-trust pipeline**: Jenkins agents are **ephemeral K8s pods** per build; no persistent credentials; secrets injected via Vault for the exact duration.
3. **Air-gapped Artifactory** proxies allowed registries (Docker Hub, PyPI, npm) with license + CVE policies; prod cluster can **only** pull from Artifactory.
4. **Policy-as-code at every gate**: PR (Conftest), CI (OPA), deploy admission (Kyverno) → impossible to bypass.
5. **Change ticket required**: pipeline step hits ServiceNow API to verify ticket state is "Approved" and in-window; otherwise fail fast.
6. **No human in prod**: RBAC denies all users; ops interact via pre-approved automation; break-glass access gated by PIM + hardware MFA + 2-person rule, auto-revoked in 1h.
7. **7-year WORM audit**: all pipeline, Argo CD, K8s, cloud events → Splunk with retention policy locked at backend level.

### CI/CD Flow (with gates)

```
PR opened
  ├── Signed-commit check → required
  ├── CI mandatory checks:
  │     SAST | SCA | secret scan | tests | OPA policy | license check
  ├── CODEOWNERS review (2 people, including SRE if infra change)
  └── PR merged  →  tag release/X.Y.Z
                     │
                     ▼
Jenkins build-and-sign
  ├── produces: image, SBOM, cosign signature, SLSA provenance
  └── pushes to Artifactory (immutable tag)
                     │
                     ▼
Change ticket created in ServiceNow → CAB approval (2 approvers) → window open
                     │
                     ▼
Argo CD sync (manifests repo referencing new image by digest)
  └── Kyverno admission: verify cosign signature → allow/deny
                     │
                     ▼
Progressive deploy (Argo Rollouts), SLO analysis, canary %
                     │
                     ▼
Automated post-deploy evidence pack:
  commit SHA · signer identity · reviewers · ticket ID · SBOM · policy results
  → attached to audit record in Splunk
```

### Observability + Audit

- All events (CI, CD, cluster, cloud, Vault) → Splunk index with WORM retention.
- Each deploy emits an "evidence pack" that auditors can query by change ticket.
- Metrics: Prometheus → Mimir (behind SSO).
- Alerting: PagerDuty + change-freeze automation (no prod deploys during freeze without exec override).

### Security / Compliance

- PCI-DSS: segregated cardholder data environment (CDE) network; quarterly ASV scans; annual penetration test; vulnerability remediation SLA (7 days for critical).
- SOX: segregation of duties (developer ≠ approver ≠ operator); CI/CD config in Git + tracked changes; quarterly access review.
- GDPR: PII tokenized at ingress; data subject rights playbooks automated; cross-border transfer only via SCCs.
- Encryption: TLS 1.2+ everywhere, mTLS internal, FIPS 140-2 modules; keys in HSM; rotation ≤ 90 days.
- Access: SSO + MFA + PIM/Just-in-Time; no shared accounts.

### Cost & Scaling Considerations

- Compliance adds measurable cost: HSM, Splunk license (per GB/day), Enterprise GitHub/Jenkins, Artifactory HA. Budget it explicitly in platform cost allocation.
- Speed vs safety trade: PR → prod is **hours, not minutes** (CAB gate, maintenance window). Mitigate with **pre-approved standard changes** (low risk, high frequency changes approved as a class).

### Common Pitfalls

| Pitfall | Avoidance |
|---|---|
| "Shadow IT" PRs bypassing gates | Enforce branch protection + required workflows at org level |
| CI secrets leak in Jenkins logs | Mask via Credentials plugin; `withCredentials` wrapper only |
| Pulling images bypassing Artifactory | Admission controller rejects non-Artifactory registries |
| Policy fatigue → false positives block legitimate work | Monthly OPA policy review; developer-facing error messages with "how to fix" |
| Audit log tampering | WORM at storage layer; dual control to delete |

### Interview Talking Points

- **"How do you prove to an auditor that no unauthorized change reached prod?"** → Evidence pack per deploy (signed commit → signed artifact → admission signature verify) + SIEM query by date/change-ticket.
- **"How do you speed up compliant delivery?"** → Pre-approved standard changes, automated low-risk gates, and investment in policy-as-code so compliance is checked in CI (minutes) not in CAB (days).
- **"What's the biggest tradeoff?"** → Developer velocity vs auditor-grade control. Earn velocity back by investing heavily in automation and clear guardrails, not by weakening controls.

---

## Capstone 5 — Disaster Recovery Multi-Region Setup

### Business Context
E-commerce. Global revenue $1B/yr. SLA: **RTO 15 min, RPO 60 sec**. Must survive full region outage (not just AZ) with user-visible impact ≤ failover time. Budget: standby region must be < 40% of primary cost until failover.

### Architecture (active / warm-standby across 2 regions)

```
                      Users (global)
                            │
                ┌───────────▼───────────┐
                │ Route53 Health Checks │  (latency + failover routing)
                └───────┬──────────┬────┘
                        │          │
                        │          │  (switch on primary unhealthy)
                        ▼          ▼
           ┌──── us-east-1 (PRIMARY) ────┐   ┌──── us-west-2 (DR) ────┐
           │ CloudFront + WAF             │   │ CloudFront + WAF       │
           │ ALB → EKS (full scale)       │   │ ALB → EKS (min scale)  │
           │ Aurora Global DB (writer)    │◀──│ Aurora Global DB (reader → promote) │
           │ ElastiCache Redis (primary)  │   │ ElastiCache (replica, async) │
           │ S3 (CRR replication)         │──▶│ S3 (replicated bucket) │
           │ Kafka MSK (MM2 → DR)         │──▶│ Kafka MSK              │
           │ Secrets Manager (replica)    │──▶│ Secrets Manager (replica) │
           └──────────────────────────────┘   └────────────────────────┘

  Observability: Grafana Cloud (global, outside both regions)
  GitOps: Argo CD hub in BOTH regions, same manifests repo
  Chaos: AWS FIS monthly region-failover game day
  State store (Terraform): S3 primary + CRR to DR, DynamoDB global tables for locks
```

### Full Tech Stack

| Component | Primary | DR | Replication |
|---|---|---|---|
| Compute | EKS (3 AZs) | EKS (3 AZs, min node count) | Argo CD syncs same manifests |
| RDBMS | Aurora PostgreSQL writer | Aurora Global reader | sub-second cross-region |
| Cache | ElastiCache Redis cluster | ElastiCache Global Datastore | async |
| Object | S3 bucket | S3 bucket | CRR with RTC (<15 min replication) |
| Queue/Stream | MSK (Kafka) | MSK | Mirror Maker 2.0 |
| DNS | Route53 | Route53 | Health-check failover records |
| CDN | CloudFront | CloudFront | Global by default |
| Secrets | Secrets Manager | Replica secrets | native replication |
| State IaC | S3 + DynamoDB | CRR + Global Table | native |
| Observability | — | Grafana Cloud / Datadog | out of both regions |

### Key Design Decisions

1. **Active-passive (warm standby)** — DR region has: minimal baseline compute (10% of prod) + full data replication. On failover, scale up compute (autoscalers do it in minutes). Chosen over active-active to avoid distributed-write complexity for a monolithic Aurora primary. Could go active-active later with Aurora Global write-forwarding, but not day-one.
2. **Data path owns RPO**:
   - Aurora Global DB: typical lag <1 s → RPO within SLA.
   - S3 CRR with **Replication Time Control** (99.99% objects within 15 min).
   - MSK MM2 for events; consumers idempotent to tolerate replay.
3. **Compute path owns RTC**:
   - Route53 health check on primary ALB; failover record flips in <1 min.
   - DR EKS has all manifests already synced (Argo CD); scaling pre-warmed via Karpenter on failover event.
   - Session state in Redis replicated → users don't lose carts on failover.
4. **Blast radius minimization**: no cross-region same AWS account for IAM blast radius; 2 accounts (prod-east, prod-west) + security account.
5. **Test the failover monthly** with AWS Fault Injection Simulator — the most important practice. "Unused DR = broken DR."
6. **Terraform state is itself DR'd**: S3 CRR + DynamoDB global tables; if us-east-1 is lost, you can `terraform apply` from us-west-2.

### Failover Runbook (drilled monthly)

```
Alert: NoHealthyTargets in us-east-1 ALB for 2 min
  ↓
AWS RUM shows user-visible errors
  ↓
Incident command: declare incident; open comms
  ↓
Step 1: Promote Aurora Global secondary in us-west-2 (~1 min)
Step 2: Update application config: DB endpoint → new writer
Step 3: Scale DR EKS workloads to 100% via Argo CD (Karpenter adds nodes ~2 min)
Step 4: Route53 health check flips → traffic to us-west-2
Step 5: Verify SLO dashboards green
Step 6: Communicate status to users; postmortem later
Total: ~10 minutes, well inside 15-min RTO
```

### Observability

- **Out-of-region** observability (Grafana Cloud or Datadog SaaS) so you can see both regions — and see when one dies.
- Synthetic probes from **3+ external vantage points** → detects user-visible outage faster than internal metrics.
- SLO dashboards per region + global; error budget attributed by region.
- Alertmanager runs in both regions with `DeadMansSwitch` to external monitor.

### Security / Compliance

- IAM roles mirror across regions; no cross-region trust.
- KMS multi-region keys for S3, Aurora, Secrets Manager → encrypted data decryptable in DR without re-encryption.
- Audit logs streamed to a **third region or account** so a regional outage can't take down auditability.
- WAF rules synchronized via Terraform modules.

### Cost & Scaling

- Standby compute at ~10% → ~15% of primary cost (Karpenter scales out on demand).
- Aurora Global DB adds second-region cost; mitigate by using readers in DR for read-only analytics (earns some value in steady state).
- S3 CRR costs = source + destination storage + inter-region egress. Enable Intelligent-Tiering.
- MSK MM2 inter-region data transfer — biggest DR-specific cost line; monitor and alert.

### Common Pitfalls

| Pitfall | Avoidance |
|---|---|
| DR not tested → doesn't work when needed | **Monthly** FIS game day; failover rotated across teams |
| Secrets exist in primary but not DR | Secrets Manager replica secrets; CI applies to both |
| App assumes it's in us-east-1 (hardcoded) | Env-driven config; CI test runs app against both region endpoints |
| IAM roles missing in DR account | Terraform modules identical across accounts; drift alerts |
| DNS TTL too high → failover slow | TTL ≤ 60s on failover records; test with `dig` during drill |
| Session loss on failover | Redis Global Datastore; or stateless session tokens (JWT) |

### Interview Talking Points

- **"RTO 15 min / RPO 60 s — how do you hit it?"** → Aurora Global DB + S3 CRR-RTC + pre-synced Argo CD manifests + Route53 health-check failover + monthly drills.
- **"Why not active-active?"** → Complexity of multi-master writes, conflict resolution, and validation effort outweighs benefit at our scale; warm-standby hits the SLA and is simpler.
- **"What's the hardest DR problem people miss?"** → Testing. "Unused DR is broken DR" — 90% of multi-region designs fail on first real failover because nobody drilled.

---

## Cross-Cutting Reusable Patterns (apply to all five)

1. **GitOps everywhere** — one source of truth; recovery = `kubectl apply` of the root app.
2. **Signed artifacts + admission policy** — defense in depth against supply-chain compromise.
3. **SLO-driven alerts + runbooks** — fewer, actionable pages with runbook links in annotations.
4. **OIDC/Workload Identity > static keys** — short-lived credentials by default.
5. **IaC + Policy-as-Code** — every change reviewable; security/cost guardrails enforced in CI.
6. **Blameless post-mortems** — the biggest reliability lever.
7. **Chaos / DR drills** — "if you haven't tested it, it doesn't work."

---

**End of Module 9.** Reply **"Next"** to continue with Module 10 — The DevOps Professional Playbook (day-to-day activities, sprint ceremonies, team structure, incident management, behavioral scenarios).
