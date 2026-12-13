# Module 7 — GitOps (ArgoCD with EKS & AKS)

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Structure: Fast-Track Runbook → Real-World Code Snippets → Tiered Scenario-Based Q&A.

---

## Table of Contents

1. [Fast-Track Runbook](#1-fast-track-runbook-cheat-sheet)
   - GitOps principles
   - ArgoCD architecture, Applications, Projects, ApplicationSets
   - App-of-Apps, sync waves, hooks
   - Drift & self-heal
   - RBAC in Argo CD
   - Secret management (Sealed Secrets / External Secrets / SOPS)
   - Progressive delivery with Argo Rollouts
   - EKS vs AKS specifics
2. [Real-World Code Snippets](#2-real-world-code-snippets)
   - Argo CD install values (production hardened)
   - Root `app-of-apps`
   - `ApplicationSet` with cluster generator (multi-cluster fan-out)
   - Sync waves + hooks
   - `AppProject` with RBAC restrictions
   - Sealed Secret + `SealedSecrets` controller
   - External Secrets (AWS Secrets Manager + Azure Key Vault)
   - Argo Rollouts canary with `AnalysisTemplate`
3. [Tiered Scenario-Based Q&A](#3-tiered-scenario-based-interview-qa) (20 / 20 / 20)

---

## 1. Fast-Track Runbook (Cheat Sheet)

### 1.1 GitOps — the four principles (Weaveworks / OpenGitOps)

1. **Declarative** — the whole system described as data (YAML, Helm, Kustomize).
2. **Versioned & immutable** — Git is the source of truth; every change is a commit.
3. **Pulled automatically** — a controller in the cluster pulls and converges (no CI pushes `kubectl apply`).
4. **Continuously reconciled** — the controller keeps actual state == declared state; drift is detected and corrected.

Net effect: **Git is the system of record**. Clusters are rebuildable; audits are `git log`.

### 1.2 Push vs Pull deployment

| Model | How | Risk |
|---|---|---|
| **Push (CI-driven)** | CI runs `kubectl apply` with cluster creds | CI holds prod secrets, no continuous drift detection, 1-way |
| **Pull (GitOps)** | In-cluster controller watches Git + reconciles | No external creds needed, drift auto-fixed, bidirectional view |

GitOps = pull model. CI's job stops at pushing an image and committing the new tag to a config repo.

### 1.3 ArgoCD architecture

```
                 ┌────────────── Git (manifests repo) ────────────┐
                 │                                                │
                 ▼                                                │
┌───────────────────────────────┐                                 │
│  repo-server                  │ ← renders Helm/Kustomize/plain  │
│  (clones + templates)         │                                 │
└───────────────────────────────┘                                 │
          │                                                       │
          ▼                                                       │
┌───────────────────────────────┐    ┌──────────────────────┐     │
│  application-controller       │───▶│  target K8s cluster  │─────┘
│  (compares desired vs live,   │    │  (local or remote)   │  (watches via SA token)
│   applies, prunes, self-heals)│    └──────────────────────┘
└───────────────────────────────┘
          │
          ▼
┌───────────────────────────────┐    ┌──────────────────────┐
│  API server + UI + CLI        │    │  Redis (cache)       │
│  (RBAC via Dex / OIDC / SSO)  │    └──────────────────────┘
└───────────────────────────────┘
```

Key resources (all CRDs):
- **Application** — one deployable unit (Helm chart / Kustomize dir / plain manifests) targeting one cluster/namespace.
- **ApplicationSet** — template that fan-outs Applications by a **generator** (list, git, cluster, matrix, scm-provider).
- **AppProject** — tenant boundary: allowed repos, destination clusters/namespaces, source apps, and RBAC roles.

### 1.4 Sync behavior you must know

An Application has a **sync policy**:

```yaml
syncPolicy:
  automated:
    prune:     true      # delete resources removed from Git
    selfHeal:  true      # revert out-of-band changes to Git state
    allowEmpty: false
  retry:
    limit: 5
    backoff: { duration: 5s, factor: 2, maxDuration: 3m }
  syncOptions:
    - CreateNamespace=true
    - ServerSideApply=true          # shared ownership with controllers (recommended)
    - PrunePropagationPolicy=foreground
    - ApplyOutOfSyncOnly=true
    - RespectIgnoreDifferences=true
```

- `automated.prune=false` + `selfHeal=false` → manual-only; drifts shown but not fixed.
- `selfHeal=true` → Argo re-applies on any detected drift (every ~3 min reconcile).
- **Diff ignores**: per-Application `ignoreDifferences` for fields managed by other controllers (HPA desired replicas, node-assigned fields).

### 1.5 App-of-Apps pattern

- A single root Application points to a Git directory containing many child Application manifests.
- Bootstrap pattern: `kubectl apply -f root-app.yaml` once → everything else flows from Git.
- Combine with **ApplicationSets** for cluster-driven fan-out (one set per cluster, generated from a cluster list).

```
root-app (Application) ──► /apps/*.yaml  (each a child Application)
                                 │
                                 ├── platform/cert-manager
                                 ├── platform/external-secrets
                                 ├── platform/argo-rollouts
                                 └── tenants/orders/api
```

### 1.6 Sync waves & hooks

Order of resource application controlled by annotations:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-1"          # lower waves apply FIRST
    argocd.argoproj.io/hook: PreSync            # or Sync, PostSync, SyncFail
    argocd.argoproj.io/hook-delete-policy: HookSucceeded
```

Typical layering:
- Wave `-10` → CRDs
- Wave `-5`  → namespaces, RBAC, ConfigMaps/Secrets
- Wave `0`   → application workloads
- Wave `10`  → `PostSync` smoke tests / Job hooks

`PreSync` hook = DB migration Job runs before the Deployment is applied; `PostSync` = smoke test; `SyncFail` = rollback notifier.

### 1.7 Drift handling

- **Detect**: reconcile loop (~3 min, configurable). UI shows `OutOfSync` with field-level diff.
- **Reconcile**: with `selfHeal=true`, Argo re-applies Git state automatically.
- **Ignore**: `ignoreDifferences` for fields intentionally managed elsewhere (HPA, controllers writing `.status`).
- **Prune**: `prune=true` deletes K8s objects no longer in Git. **Guard irreplaceable resources** with `argocd.argoproj.io/sync-options: Prune=false` or protect with finalizers.

### 1.8 RBAC in Argo CD

Two layers:
1. **AppProject** — restricts what Applications can be created: source repos, destination clusters/namespaces, resource kinds (whitelist/blacklist).
2. **Argo CD RBAC** (`argocd-rbac-cm`) — who can do what in Argo (sync, override, get, update).

```yaml
# argocd-rbac-cm.yaml
policy.csv: |
  p, role:tenant-dev,  applications, get,  tenants/*/*, allow
  p, role:tenant-dev,  applications, sync, tenants/*/*, allow
  p, role:tenant-dev,  applications, override, tenants/*/*, deny
  g, oidc:orders-team, role:tenant-dev
scopes: '[groups]'
policy.default: role:readonly
```

### 1.9 Secret management (never commit plain Secrets)

| Tool | Where secrets live | How clusters consume |
|---|---|---|
| **Sealed Secrets** (Bitnami) | Encrypted blob **in Git** (public-key encrypted) | Controller decrypts in-cluster with private key |
| **External Secrets Operator (ESO)** | External store (AWS SM, Azure KV, Vault, GCP SM) | Controller syncs to K8s `Secret` via `ExternalSecret` CRD |
| **SOPS + KSOPS/Helm-Secrets** | Encrypted YAML **in Git** (KMS/age keys) | Kustomize/Helm plugin decrypts at render time |

Modern default: **External Secrets Operator** (centralized rotation, cloud-native KMS, no secrets in Git at all). Sealed Secrets is fine for small clusters without a central vault. SOPS when you need plain YAML UX with KMS keys.

### 1.10 Progressive delivery with Argo Rollouts

- `Rollout` CRD replaces `Deployment`; supports canary/blue-green strategies.
- Traffic shaping via **ALB target group weights**, **Nginx ingress canary annotations**, **Istio VirtualService weights**, or **SMI TrafficSplit**.
- `AnalysisTemplate` queries Prometheus/Datadog/CloudWatch between steps; auto-abort on bad metrics.

### 1.11 Multi-cluster

- One Argo CD instance can manage many clusters (register via `argocd cluster add` → stores a kubeconfig secret in `argocd` namespace).
- **ApplicationSet** with `clusters:` generator fans a single template out to every registered cluster matching labels.
- Alternative: **Argo CD per cluster** (stricter isolation, more ops burden).

### 1.12 Argo CD on EKS vs AKS — considerations

| | EKS | AKS |
|---|---|---|
| Argo CD auth to private Git | IAM-signed webhook or SSH key; GitHub App | Managed Identity + GitHub App; private endpoint to ADO Git |
| Argo CD to AWS APIs (e.g., sync Terraform-provisioned objects) | **IRSA** on `argocd-server` / `-repo-server` SAs | **Workload Identity** for the Argo CD SA |
| Private cluster API server access | VPC Argo CD or bastion/CNI tunnel | Use Argo CD inside the AKS cluster itself |
| Ingress for Argo CD UI | ALB via LB Controller (`Ingress` with TLS/OIDC) | App Gateway Ingress or Nginx Ingress; expose via Front Door with WAF |
| Secret source | AWS Secrets Manager via External Secrets | Azure Key Vault via External Secrets (Workload Identity auth) |

### 1.13 Must-Know Commands

```bash
# install (Helm)
helm install argo-cd argo/argo-cd -n argocd --create-namespace -f values.yaml

# login (SSO or admin)
argocd login argocd.example.com --sso
argocd login argocd.example.com --username admin --password "$(kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}'|base64 -d)"

# app ops
argocd app list
argocd app get api -o yaml
argocd app sync api --prune --strategy=apply
argocd app diff api                # show live vs desired diff
argocd app history api
argocd app rollback api 42         # rollback to revision 42
argocd app set api --sync-policy none      # pause auto-sync
argocd app terminate-op api                # stop in-flight sync

# cluster / project
argocd cluster add my-ctx --name prod
argocd proj list / create / role
argocd admin initial-password -n argocd    # reset admin pw

# repo creds
argocd repo add git@github.com:acme/manifests.git --ssh-private-key-path key
```

---

## 2. Real-World Code Snippets

### 2.1 Argo CD install (production Helm values)

```yaml
# values.yaml  (helm install argo/argo-cd)
global:
  domain: argocd.example.com

configs:
  cm:
    url: https://argocd.example.com
    timeout.reconciliation: 180s           # drift detect frequency
    exec.enabled: "false"                  # disable kubectl-exec from UI (hard requirement in regulated envs)
    kustomize.buildOptions: "--enable-helm" # allow helm-charted kustomizations
  params:
    server.insecure: "false"               # TLS-only
    server.enable.gzip: "true"
    controller.repo.server.timeout.seconds: "120"
  rbac:
    policy.default: role:readonly
    policy.csv: |
      p, role:platform-admin, *, *, */*, allow
      g, oidc:platform-admins, role:platform-admin

server:
  replicas: 2
  ingress:
    enabled: true
    ingressClassName: alb                  # or nginx on AKS
    annotations:
      alb.ingress.kubernetes.io/scheme: internal       # internal unless behind Front Door/CloudFront
      cert-manager.io/cluster-issuer: letsencrypt
    tls: [{ hosts: [argocd.example.com], secretName: argocd-tls }]
  extraArgs: [ "--insecure=false" ]

repoServer:
  replicas: 2
  serviceAccount:
    annotations:
      # IRSA on EKS: role that can read private S3 Helm chart repo, assume cross-account roles, etc.
      eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/argocd-reposerver
      # Azure Workload Identity:
      # azure.workload.identity/client-id: <uami-client-id>

controller:
  replicas: 2                              # HA since 2.8+
  env:
    - { name: ARGOCD_K8S_CLIENT_QPS, value: "200" }
    - { name: ARGOCD_K8S_CLIENT_BURST, value: "400" }

redis-ha:
  enabled: true                            # HA Redis for prod
```

Why:
- `server.insecure: false` + TLS ingress → never serve unauthenticated HTTP.
- `exec.enabled: false` → prevents privileged pod exec from the UI (compliance).
- `controller.replicas: 2` → active/standby controller (available since 2.8).
- `IRSA`/`Workload Identity` on `repoServer` and `controller` → no static cloud credentials.

### 2.2 Root `app-of-apps`

```yaml
# bootstrap/root-app.yaml  (applied ONCE)
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: root
  namespace: argocd
  finalizers: [ resources-finalizer.argocd.argoproj.io ]   # cascade delete children
spec:
  project: default
  source:
    repoURL: git@github.com:acme/platform-manifests.git
    targetRevision: main
    path: apps                         # dir of child Applications
    directory: { recurse: true }
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    automated: { prune: true, selfHeal: true }
    syncOptions: [ CreateNamespace=true, ServerSideApply=true ]
```

Inside `apps/`:

```yaml
# apps/cert-manager.yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: cert-manager
  namespace: argocd
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
spec:
  project: platform
  source:
    repoURL: https://charts.jetstack.io
    chart: cert-manager
    targetRevision: v1.15.1
    helm:
      values: |
        installCRDs: true
        prometheus: { enabled: true }
  destination: { server: https://kubernetes.default.svc, namespace: cert-manager }
  syncPolicy:
    automated: { prune: true, selfHeal: true }
    syncOptions: [ CreateNamespace=true, ServerSideApply=true ]
```

### 2.3 ApplicationSet — fan out to every registered cluster

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata: { name: monitoring, namespace: argocd }
spec:
  generators:
    - clusters:
        selector:
          matchLabels: { env: prod }        # only clusters labelled env=prod
  template:
    metadata:
      name: 'monitoring-{{name}}'
      labels: { app.kubernetes.io/part-of: platform }
    spec:
      project: platform
      source:
        repoURL: git@github.com:acme/platform-manifests.git
        targetRevision: main
        path: charts/monitoring
        helm:
          valueFiles:
            - '../../clusters/{{name}}/monitoring-values.yaml'    # per-cluster overrides
      destination: { name: '{{name}}', namespace: monitoring }
      syncPolicy:
        automated: { prune: true, selfHeal: true }
        syncOptions: [ CreateNamespace=true, ServerSideApply=true ]
```

Add/remove clusters by editing their label — monitoring deploys/undeploys automatically.

### 2.4 Sync waves + PreSync DB migration hook

```yaml
# apps/orders-migrate.yaml  (a Job with PreSync hook)
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-migrate
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: HookSucceeded
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: ghcr.io/acme/orders:{{ .Values.image.tag }}
          command: ["/app/migrate", "--up"]
```

The Deployment itself (wave `0`) only runs after this Job succeeds — guarantees schema is in place before new code starts.

### 2.5 `AppProject` — tenant isolation

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata: { name: orders, namespace: argocd }
spec:
  description: "Orders team"
  sourceRepos:
    - git@github.com:acme/orders-manifests.git
    - https://charts.acme.com                      # only these repos
  destinations:
    - { server: '*', namespace: 'orders-*' }       # only orders-* namespaces, any cluster
  clusterResourceWhitelist: [ ]                    # cannot create cluster-scoped resources
  namespaceResourceBlacklist:
    - { group: '', kind: ResourceQuota }           # cannot change their own quotas
    - { group: '', kind: LimitRange }
  roles:
    - name: deployer
      policies:
        - p, proj:orders:deployer, applications, get, orders/*, allow
        - p, proj:orders:deployer, applications, sync, orders/*, allow
      groups: [ oidc:orders-devs ]
  signatureKeys:                                   # require signed Git commits
    - keyID: 4AEE18F83AFDEB23
```

### 2.6 Sealed Secret (Bitnami)

```bash
# 1) Install controller once (per cluster)
helm install sealed-secrets sealed-secrets/sealed-secrets -n kube-system

# 2) Encrypt a plain Secret
kubectl create secret generic db \
  --from-literal=url='postgres://app:pw@db:5432/orders' --dry-run=client -o yaml \
| kubeseal --format yaml --controller-namespace kube-system > db.sealed.yaml
```

Commit `db.sealed.yaml` — contents are RSA-encrypted; only the in-cluster controller can decrypt.

```yaml
# db.sealed.yaml (committed)
apiVersion: bitnami.com/v1alpha1
kind: SealedSecret
metadata: { name: db, namespace: orders }
spec:
  encryptedData:
    url: AgA3b9F0x...<ciphertext>...
  template:
    metadata: { name: db, namespace: orders }
    type: Opaque
```

### 2.7 External Secrets Operator — AWS Secrets Manager

```yaml
# ClusterSecretStore defines the backend (IRSA-authenticated)
apiVersion: external-secrets.io/v1beta1
kind: ClusterSecretStore
metadata: { name: aws-sm }
spec:
  provider:
    aws:
      service: SecretsManager
      region: us-east-1
      auth:
        jwt:
          serviceAccountRef: { name: eso, namespace: external-secrets }   # IRSA role
---
# ExternalSecret materializes a K8s Secret from the backend
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata: { name: db, namespace: orders }
spec:
  refreshInterval: 1h
  secretStoreRef: { kind: ClusterSecretStore, name: aws-sm }
  target:
    name: db                              # creates Secret/db in namespace
    creationPolicy: Owner                 # managed by ESO
    deletionPolicy: Retain
  data:
    - secretKey: url
      remoteRef:
        key: prod/orders/db               # Secrets Manager secret name
        property: url                     # field inside the JSON secret
```

### 2.8 External Secrets Operator — Azure Key Vault with Workload Identity

```yaml
apiVersion: external-secrets.io/v1beta1
kind: ClusterSecretStore
metadata: { name: azure-kv }
spec:
  provider:
    azurekv:
      authType: WorkloadIdentity
      vaultUrl: https://kv-prod.vault.azure.net
      serviceAccountRef:
        name: eso
        namespace: external-secrets
---
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata: { name: api-tls, namespace: ingress }
spec:
  refreshInterval: 1h
  secretStoreRef: { kind: ClusterSecretStore, name: azure-kv }
  target: { name: api-tls, template: { type: kubernetes.io/tls } }
  data:
    - secretKey: tls.crt
      remoteRef: { key: api-cert, property: cert }
    - secretKey: tls.key
      remoteRef: { key: api-cert, property: key }
```

### 2.9 Argo Rollouts canary with metric analysis

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata: { name: api, namespace: orders }
spec:
  replicas: 10
  selector: { matchLabels: { app: api } }
  template: { /* same as a Deployment PodSpec */ }
  strategy:
    canary:
      canaryService: api-canary
      stableService: api-stable
      trafficRouting:
        alb:
          ingress: api
          servicePort: 80
      steps:
        - setWeight: 5
        - pause: { duration: 2m }
        - analysis:
            templates: [ { templateName: success-rate } ]
            args:
              - { name: service-name, value: api }
        - setWeight: 25
        - pause: { duration: 5m }
        - analysis: { templates: [ { templateName: success-rate } ], args: [ { name: service-name, value: api } ] }
        - setWeight: 50
        - pause: { duration: 5m }
        - setWeight: 100
---
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata: { name: success-rate, namespace: orders }
spec:
  args: [ { name: service-name } ]
  metrics:
    - name: success-rate
      interval: 30s
      successCondition: result[0] >= 0.99
      failureLimit: 3
      provider:
        prometheus:
          address: http://prometheus-server.monitoring:80
          query: |
            sum(rate(http_requests_total{service="{{args.service-name}}",code!~"5.."}[2m]))
            /
            sum(rate(http_requests_total{service="{{args.service-name}}"}[2m]))
```

On failed analysis, Argo Rollouts **aborts** the canary and reverts the ingress weights to the stable service — automatic rollback driven by production SLOs.

---

## 3. Tiered Scenario-Based Interview Q&A

### Basic — Foundational (20 Questions)

**Q1. What is GitOps?**
A deployment model where Git is the source of truth for infrastructure/apps, and a cluster-side controller continuously reconciles live state to Git. Changes happen via PRs, not `kubectl` commands.

**Q2. Push vs Pull deployment — which is GitOps?**
Pull. A controller in the cluster pulls manifests and converges. Push (CI runs `kubectl apply`) is **not** GitOps.

**Q3. What is Argo CD?**
A Kubernetes controller that implements GitOps for K8s. Watches Git repos, renders manifests (plain/Helm/Kustomize), applies them to target clusters, and continuously reconciles.

**Q4. What is an `Application` in Argo CD?**
A CRD describing one deployable unit: `source` (Git repo + path), `destination` (cluster + namespace), and a `syncPolicy`.

**Q5. What is an `AppProject`?**
A tenancy construct that restricts what Applications can do: allowed source repos, destination clusters/namespaces, resource kinds, and RBAC roles.

**Q6. What is the App-of-Apps pattern?**
A single root Application that points to a directory of child Application manifests. Bootstraps an entire platform with one `kubectl apply`.

**Q7. What is an `ApplicationSet`?**
A template that generates many Applications from a **generator** (list, git, cluster, matrix). Used for multi-cluster fan-out and per-tenant replication.

**Q8. What does `prune: true` do?**
Deletes K8s resources that were removed from Git. Without it, old objects linger forever.

**Q9. What does `selfHeal: true` do?**
Reverts out-of-band changes. If someone `kubectl edit` live state, Argo re-applies the Git version on next reconcile.

**Q10. What are sync waves?**
Annotations (`argocd.argoproj.io/sync-wave: "-1"`) that order resource application. Lower values apply first. Used to ensure CRDs/namespaces/secrets exist before workloads.

**Q11. What is a sync hook?**
A resource annotated with `argocd.argoproj.io/hook: PreSync | Sync | PostSync | SyncFail`. Typically Jobs for DB migrations (PreSync) or smoke tests (PostSync).

**Q12. What is drift in GitOps?**
Divergence between live cluster state and Git. Detected during reconcile; corrected automatically if `selfHeal=true`, otherwise flagged `OutOfSync`.

**Q13. Can Argo CD manage multiple clusters?**
Yes. Register external clusters with `argocd cluster add`; the controller uses the stored kubeconfig/SA token to push changes. ApplicationSets with a `clusters` generator fan out to all registered clusters.

**Q14. What are Sealed Secrets?**
A Bitnami controller + CLI that lets you commit RSA-encrypted Secrets to Git. The in-cluster controller holds the private key and decrypts into real K8s `Secret`s.

**Q15. What is External Secrets Operator (ESO)?**
A controller that syncs values from an external vault (AWS Secrets Manager, Azure Key Vault, HashiCorp Vault, GCP Secret Manager) into K8s Secrets. Nothing secret lives in Git.

**Q16. What is SOPS?**
Mozilla's tool that encrypts specific YAML/JSON fields with KMS/age keys. Combined with `KSOPS` (Kustomize plugin) or Helm-Secrets for GitOps.

**Q17. What is Argo Rollouts?**
An Argo project providing `Rollout` CRD (a Deployment replacement) with canary/blue-green strategies, traffic shaping (ALB/Nginx/Istio), and metric-based analysis for automatic rollback.

**Q18. What does `syncOptions: ServerSideApply=true` do?**
Enables **Server-Side Apply** so field ownership is tracked per `field-manager` — allows Argo and other controllers to safely own different fields on the same object.

**Q19. Where does Argo CD get cluster credentials?**
Stored as `cluster` secrets in the `argocd` namespace (kubeconfig or bearer token). Local cluster is `https://kubernetes.default.svc`.

**Q20. How do you install Argo CD in production?**
Helm chart with HA enabled: 2+ server replicas, 2+ controller replicas, HA Redis, TLS ingress, SSO (OIDC), IRSA/Workload Identity on service accounts, hardened RBAC, `server.insecure: false`, `exec.enabled: false`.

---

### Intermediate — Implementation, Security & Optimization (20 Questions)

**Q1. How do you structure Git repos for GitOps — monorepo or many?**
Pattern A: **app code + manifests in one repo** (simple, per-team), CI updates image tag in the same repo.
Pattern B: **separate "manifests" repo** per environment or org (preferred at scale). CI opens a PR to bump image tag → reviewers approve → Argo CD syncs. Clear separation of app vs config change history.

**Q2. How do you promote an image from `dev` to `prod`?**
Each env has its own path (`envs/dev`, `envs/prod`). After validation in dev, open a PR that updates the tag in the prod Kustomize `images:` (or Helm values). Argo CD picks up the change. Automated with tools like **Argo CD Image Updater** or Flux's image automation.

**Q3. How do you prevent Argo CD from fighting an HPA that updates replicas?**
Add `ignoreDifferences` on the Deployment `spec.replicas`:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      jsonPointers: [ /spec/replicas ]
```

Or set `syncOptions: RespectIgnoreDifferences=true` and use SSA so Argo owns everything except what HPA owns.

**Q4. How do you make Argo CD safe for junior engineers?**
- Deny direct `applications: *` RBAC to tenants; give only `sync` + `get` on their project's apps.
- `AppProject` restricts them to specific repos/clusters/namespaces.
- `clusterResourceWhitelist: []` prevents cluster-scoped mistakes.
- Require **signed commits** (`signatureKeys`).
- Disable UI `exec` (`exec.enabled: false`).
- Branch protection on manifests repo requires PR + CI approval.

**Q5. How does Argo CD authenticate to private Git on EKS?**
- SSH key stored in a `repo-creds` Secret (works everywhere).
- GitHub App installation for better audit + per-repo tokens.
- IRSA-signed `CodeCommit` for AWS-native repos.

**Q6. How does Argo CD authenticate to private Git on AKS / Azure Repos?**
- SSH deploy key.
- Workload Identity to pull a PAT from Key Vault via ESO.
- Service connection style PATs (less preferred).

**Q7. How do you deploy the same app to 15 clusters with per-cluster overrides?**
`ApplicationSet` with `clusters` or `git` generator, Helm/Kustomize values files per cluster (`clusters/{{name}}/values.yaml`). Template substitutes `{{name}}` / `{{values.region}}` per cluster.

**Q8. How do you handle CRDs that must exist before their custom resources?**
Install CRDs at a **lower sync wave** (`-10`) than the resources that use them, in the same Application or a dependency Application. Add `Replace=true` for CRDs if `apply` can't change schema in place.

**Q9. How do you integrate secrets rotation without pod restart?**
Mount Secrets as **files** (volumes) — kubelet refreshes the file within ~1 min; your app watches the file or receives SIGHUP. Trigger via ESO's `refreshInterval`. For env-var secrets, a restart is required — use `reloader` to auto-rollout on Secret change.

**Q10. What's the difference between Argo CD `Sync` and `Hard Refresh`?**
`Sync` applies the current Git state to the cluster. `Hard Refresh` re-renders manifests from Git (invalidates the repo-server cache) and then compares — needed after upstream Helm chart changes to re-pull.

**Q11. How do you prevent destructive syncs from deleting important data?**
- `argocd.argoproj.io/sync-options: Prune=false` on the resource.
- K8s `finalizers` on PVCs/namespaces.
- `AppProject` with resource blacklist for destructive ops.
- Require manual sync (`automated: null`) for Applications containing stateful resources.

**Q12. What's an Argo CD **hook** vs a Kubernetes **Job**?**
Any resource (usually Job) with hook annotations runs at a specific sync phase (`PreSync`, `Sync`, `PostSync`, `SyncFail`). Deletion is controlled with `hook-delete-policy` (`HookSucceeded`, `BeforeHookCreation`, `HookFailed`).

**Q13. How do you handle rollbacks in GitOps?**
`git revert` the offending commit → Argo CD re-syncs to the previous state. Or `argocd app rollback <app> <rev>` as an emergency manual action — but then codify the revert in Git so state matches reality.

**Q14. How do you do blue/green with Argo Rollouts?**

```yaml
strategy:
  blueGreen:
    activeService: api-active
    previewService: api-preview
    autoPromotionEnabled: false
    prePromotionAnalysis: { templates: [ { templateName: success-rate } ] }
```

New ReplicaSet runs behind `api-preview`; after promotion the Service selector flips → instant cutover with rollback by re-flipping.

**Q15. How do you combine Argo CD with Terraform?**
Terraform creates the **cluster + cluster-scoped infra** (nodegroups, IAM roles, Argo CD install itself). Argo CD then manages **in-cluster applications**. Boundary: Terraform owns things that exist alongside the cluster; Argo CD owns things that live in the cluster.

**Q16. How do you prevent two Argo CD instances from fighting over the same resource?**
Different `AppProject` scopes targeting different namespaces; or if truly needed, use SSA with distinct `field-manager` names and non-overlapping field ownership. Generally avoid — one Argo CD per blast-radius boundary.

**Q17. How do you expose the Argo CD UI securely?**
Private ingress (internal ALB / App Gateway), SSO via OIDC (Okta, Entra, Google), WAF, mTLS optional, no `--insecure`, strict TLS 1.2+. Audit logs streamed to SIEM.

**Q18. How do you backup Argo CD?**
Back up the Git repo (that's the state), plus the `argocd` namespace for `clusters`, `repo-creds`, `AppProject`s, CRDs. Tools: `argocd admin export`, Velero snapshots. Restore = re-install Argo CD, `argocd admin import`, re-register clusters.

**Q19. How do you handle non-Kubernetes resources in GitOps?**
Use **Crossplane** or **config-connector** (GCP) / **AWS Controllers for Kubernetes (ACK)** or **Azure Service Operator (ASO)** — they wrap cloud APIs as K8s CRDs so Argo CD can reconcile cloud resources (RDS, S3, Storage Account) from Git.

**Q20. How does Argo CD scale to thousands of Applications?**
- **Sharding** of the application controller (`controller.sharding.algorithm: round-robin`) spreads apps across replicas.
- Repo-server replicas + `--repo.server.parallelism.limit`.
- Tune `--application-controller-replicas` (2+).
- Use `--reposerver.max.combined.directory.manifests.size` for large chart renders.
- Monitor queue depth and reconcile duration; HPA or add replicas.

---

### Advanced — Troubleshooting & Architecture (20 Questions)

**Q1. An Application is stuck in `Progressing` forever. How do you debug?**
1. `argocd app get <app>` — shows the operation state and last error.
2. UI → **Last Sync** → inspect messages per resource (CRD missing, admission webhook rejecting).
3. `kubectl -n argocd logs deploy/argocd-application-controller` — look for `sync failed` traces.
4. `kubectl describe` on failing resources (readiness probe, pod image pull, admission webhooks).
5. Check `syncOptions` — `Replace=true` is sometimes needed for immutable fields or stuck CRDs.
6. Health assessment: Argo uses built-in or Lua health scripts; if your CRD health is always `Progressing`, add a custom health check.

**Q2. `selfHeal=true` is re-applying changes that another controller legitimately needs to make. How do you fix without disabling selfHeal?**
- Add `ignoreDifferences` for the specific fields the other controller owns (e.g., HPA-managed `spec.replicas`).
- Enable `syncOptions: RespectIgnoreDifferences=true` + Server-Side Apply so Argo only owns its fields.
- As a last resort, `syncOptions: SkipDryRunOnMissingResource=true` for CRDs not yet installed.

**Q3. Secret leaked into Git despite using Sealed Secrets. Root cause?**
Dev accidentally committed the unencrypted intermediate (`kubectl create secret ... -o yaml`) before `kubeseal`. Fix:
- Pre-commit hook (`gitleaks`) blocks any commit with recognizable secret patterns.
- Repository secret scanning (GitHub Advanced Security, Azure DevOps credential scanner).
- **Rotate the leaked secret immediately** — removing it from Git doesn't remove it from clones/forks.
- Long-term: migrate off Sealed Secrets to ESO so humans never handle plaintext.

**Q4. Argo CD reports `ComparisonError: rpc error: code = Unknown desc = Manifest generation error`. Where do you look?**
- repo-server logs (`kubectl -n argocd logs deploy/argocd-repo-server`) — you'll see the exact Helm/Kustomize error.
- Common causes: missing values file, Helm dependency not updated (`helm dependency update`), Kustomize overlay path wrong, out-of-memory on repo-server (big chart renders → raise `repoServer.resources`).
- Transient: Git outage; add retries and DNS resolution checks.

**Q5. Design GitOps for a regulated bank: production changes need two approvers and a change ticket.**
- Manifests repo with branch protection: 2 reviewers, required status checks (lint, validate, policy checks), signed commits, linear history.
- CI validates every PR against OPA/Conftest policies (no `:latest`, resource limits, no privileged pods, image signature verified).
- PR body requires a change-ticket ID (regex-checked); merge blocked without it. CI calls ServiceNow/Jira to validate the ticket is approved.
- Argo CD `AppProject` restricts sources to this repo only.
- SSO + Entra PIM / IAM Access Advisor for Argo CD admin access, just-in-time.
- Audit trail: Git commits (who approved what, when) + Argo events + CloudTrail + SIEM.

**Q6. You have 50 clusters across AWS and Azure. Single Argo CD or one per cluster?**
Depends on blast radius and compliance. Options:
- **One central Argo CD** (one management cluster) → ApplicationSets fan-out; easiest to operate but a single failure/compromise impacts all clusters.
- **Regional Argo CD** (one per geography or sovereignty boundary) → good balance.
- **Argo CD per cluster** → strictest isolation, highest ops burden; use for highly regulated or sovereign clouds.
Most orgs: **hub Argo CD per environment tier** (dev-hub manages dev clusters, prod-hub manages prod clusters), backed by GitOps bootstrapping (Argo CD manages itself).

**Q7. Argo CD can't reach a private EKS API server. Options?**
- Deploy Argo CD **inside** that cluster (preferred).
- Provide a bastion/proxy with a stable DNS endpoint reachable from the central Argo CD VPC (via Transit Gateway).
- Use **cluster-agent** style tooling (e.g., Argo CD via an inbound tunnel from the target cluster — in-cluster "argocd agent" projects).

**Q8. Argo CD pulls a Helm chart from a private OCI registry — how do you auth?**
Create a `repository` Secret in `argocd` namespace with `type: helm`, `enableOCI: true`, username/password or token. For AWS ECR: short-lived token script using IRSA (`aws ecr get-login-password`), store as `credentialTemplates`. For Azure ACR: Workload Identity + `az acr login`.

**Q9. `PruneLast=true` and `ServerSideApply=true` — when do you combine them?**
`PruneLast` defers deletion of pruned resources until after everything else synced — safer for ordering (don't delete a Service before its new backend is ready). `ServerSideApply` ensures field-level merges with other controllers. Combine for safe rolling updates of multi-resource stacks (e.g., Istio Gateway → VirtualService).

**Q10. A Rollouts canary passed at 50% then failed at 100% and the automatic rollback didn't work. Debug.**
- Check the `Rollout` events: analysis result at 100% step.
- `kubectl argo rollouts status api` — stable/canary weights and traffic routing status.
- Traffic routing provider (ALB/Istio) may have not updated weights — check the provider's resources (TargetGroupBinding, VirtualService).
- `Rollout`'s `abortScaleDownDelaySeconds` — if the stable ReplicaSet was scaled to zero, there's nothing to roll back to. Ensure stable is kept running until canary promotes.

**Q11. Argo CD's controller CPU is pegged at 100% with hundreds of apps. Scale plan?**
- Enable **controller sharding**: `--sharding.algorithm=round-robin`, add replicas, each replica owns a subset.
- Increase `--application-controller-replicas`.
- Raise `ARGOCD_K8S_CLIENT_QPS` / `BURST` if controller is API-rate-limited.
- Cache misses on Redis → increase Redis replicas/memory.
- Reduce reconcile frequency (`timeout.reconciliation: 300s`) if ≈3-min drift detection is acceptable.
- Audit for apps syncing too frequently (image updater polling fast).

**Q12. How would you implement "break-glass" to bypass Argo CD in an emergency?**
- Pre-provisioned break-glass IAM/K8s access (cluster-admin) stored in a sealed vault with audit.
- When used: Argo CD application set to **manual sync + no selfHeal** so your emergency change isn't reverted.
- Post-incident: codify the emergency change into Git and merge → Argo CD reconciles back to a synced state.
- Alert on every break-glass use → post-mortem required.

**Q13. Multi-tenant Argo CD: a tenant managed to create an Application targeting another tenant's namespace. What went wrong?**
Likely `AppProject` destinations used wildcards too generously or the tenant had RBAC to create Applications in a less-restrictive project. Fix:
- `AppProject.destinations` uses exact namespace lists per tenant.
- RBAC: `p, role:orders-dev, applications, create, orders/*, allow` — only within their project.
- Admission control (Kyverno) on `Application` CRs validates namespace labels/prefix match the project.

**Q14. Design a GitOps DR plan for an entire platform (Argo CD + 20 clusters + all apps).**
- Git is primary SoT, mirrored to a second provider + S3 `git bundle` nightly.
- Argo CD manages itself via a bootstrap Application pointing to a `platform/` dir.
- Cluster recreation: Terraform re-provisions cluster → Argo CD installed via bootstrap script → root app applied → all platform add-ons + tenants reconciled from Git → data restored via Velero (CSI snapshots) or app-level (pgBackRest, WAL-G).
- Vault/External Secrets: cross-region replicated.
- Documented RTO/RPO; drill quarterly; measure actual recovery time and iterate.

**Q15. A badly-configured ApplicationSet created 500 Applications pointing to a non-existent cluster, flooding logs. Recovery?**
- Delete the ApplicationSet (owner-ref cleanup removes the generated Applications).
- If the ApplicationSet is in Git and `selfHeal` recreates it, **pause automation on the root app** (`argocd app set root --sync-policy none`), fix the Git manifest, then resume.
- Add a pre-merge check: ApplicationSet templates validated in CI with `argocd appset generate --dry-run`.
- Alert on sudden spikes in Application count (Prometheus: `count(argocd_app_info)`).

**Q16. How do you keep a Helm chart version pinned but still get security updates?**
Pin to a **minor** version with a floating patch (`targetRevision: 1.15.*`) and run a dependency bot (Renovate/Dependabot) on the manifests repo to open PRs for patch bumps. Each PR triggers CI/dev sync; manual review → prod. Avoid `targetRevision: HEAD` or `*` globally.

**Q17. Argo CD UI shows your app as **Healthy** but users report errors. Why?**
Health assessment is per-resource (Deployment ready, pods Running). It doesn't know about application-level correctness. Add:
- `PostSync` hook that runs smoke tests and fails the sync on error (visible as `SyncFailed`).
- Argo Rollouts analysis gating on real SLIs.
- External synthetic monitoring (Datadog, Checkly) triggering alerts regardless of Argo state.

**Q18. Argo CD vs Flux — when do you pick which?**
- **Argo CD**: rich UI, multi-tenant projects, ApplicationSet, SSO out of the box, better CLI/UX for operators.
- **Flux**: kustomize-first, lighter-weight, GitOps Toolkit (modular — source/kustomize/helm/notification controllers), strong CLI, easier automation of image updates.
- Pick Argo CD for human-operator-heavy environments; Flux for fully automated/opinionated platforms. Both are CNCF graduated.

**Q19. Argo CD is syncing every few seconds, hammering the API. Cause and fix?**
Likely a resource has an immutable field that makes the dry-run compare always show diff, triggering endless sync attempts. Fix:
- `syncOptions: ApplyOutOfSyncOnly=true`.
- `syncOptions: ServerSideApply=true` (better field tracking).
- Identify the offending resource: `argocd app diff <app>` and look for repeating fields.
- Add `ignoreDifferences` for fields set by mutating webhooks (`istio-injection`, `linkerd`, service-mesh sidecar containers).

**Q20. Post-mortem: a change merged to `main` destroyed prod. What GitOps-specific controls should you add?**
- Require PR + reviewers + CI on the manifests repo; disallow direct push to `main`.
- **Signed commits** (`signatureKeys` in AppProject).
- **Preview environments** for manifest changes (ApplicationSet renders to an ephemeral namespace per PR).
- **Policy-as-code** in CI: `conftest`/`kyverno test`/`datree` block risky changes (no privileged, no `*` RBAC, resource limits present, labels enforced).
- Promotion flow: dev auto-sync, stage auto-sync with analysis gates, prod manual approval via Argo CD RBAC (`sync` permission to specific humans/groups only).
- `prune=false` for critical resources during the first 24h of a new app; enable only after verification.
- Post-incident: reproduce the change in dev, write a regression test, codify the policy that would have caught it.

---

**End of Module 7.** Reply **"Next"** to continue with Module 8 — SRE, Observability, Prometheus & Grafana.
