# Module 4 — Containers & Orchestration (Docker, Docker Compose, Kubernetes)

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Structure: Fast-Track Runbook → Real-World Code Snippets → Tiered Scenario-Based Q&A.

---

## Table of Contents

1. [Fast-Track Runbook](#1-fast-track-runbook-cheat-sheet)
   - Docker architecture (daemon, containerd, runc, OCI)
   - Image layers, cache, BuildKit, multi-stage
   - Container networking, volumes vs bind mounts
   - Docker Compose fundamentals
   - Kubernetes architecture (control plane + node)
   - Workload types & services
   - RBAC, Ingress, HPA, autoscaling
   - Pod troubleshooting cheat sheet
2. [Real-World Code Snippets](#2-real-world-code-snippets)
   - Multi-stage Dockerfile (Node + Go variants)
   - Production `docker-compose.yml`
   - K8s Deployment + Service + HPA + PDB + NetworkPolicy
   - StatefulSet + headless Service
   - Ingress with TLS + Cert-Manager
   - RBAC manifests (least-privilege service account)
3. [Tiered Scenario-Based Q&A](#3-tiered-scenario-based-interview-qa) (20 / 20 / 20)

---

## 1. Fast-Track Runbook (Cheat Sheet)

### 1.1 Docker — the actual stack

```
docker CLI ──┐
             ▼
      dockerd (daemon)
             │  gRPC
             ▼
       containerd      (CRI-compatible, used by K8s directly)
             │
             ▼
           runc        (OCI runtime, spawns containers via namespaces + cgroups)
```

- A container = **process(es)** in isolated namespaces (`pid`, `net`, `mnt`, `uts`, `ipc`, `user`) + **cgroup** limits.
- **OCI** = open spec for image format + runtime (every tool interoperates).
- Images are **read-only layers** (tar + metadata). Running container = image + top writable layer (copy-on-write).

### 1.2 Images, Layers, Cache, BuildKit

- Each `RUN`, `COPY`, `ADD` creates a new layer. Layers are cached by the hash of the previous layer + the command + the referenced files.
- **Cache invalidation rule:** once a layer changes, all subsequent layers rebuild. **Order matters** — put rarely-changing steps first.

```dockerfile
# GOOD — copy lockfile first, install deps (cached), then source
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .

# BAD — source change invalidates dependency install
COPY . .
RUN npm ci --omit=dev
```

- **BuildKit** (enabled by default in modern Docker): parallel stages, better caching, cache mounts, secrets mounts, remote cache.

```bash
DOCKER_BUILDKIT=1 docker build \
  --cache-from=type=registry,ref=ghcr.io/acme/api:buildcache \
  --cache-to=type=registry,ref=ghcr.io/acme/api:buildcache,mode=max \
  -t ghcr.io/acme/api:$(git rev-parse --short HEAD) .
```

### 1.3 Multi-stage builds — the production default

```
[builder stage] full SDK, compile → produces artifact
       │
       ▼
[runtime stage] minimal base (distroless/alpine), COPY --from=builder
```

Benefits: tiny final image, no toolchain in prod (smaller attack surface), fast pulls.

### 1.4 Container Networking

| Driver | Scope | Use case |
|---|---|---|
| `bridge` (default) | Single host | Dev; each container gets an IP on `docker0`. |
| `host` | Single host | Container shares host net namespace — no isolation, lowest latency. |
| `none` | Single host | No networking (batch jobs with no net access). |
| `overlay` | Multi-host (Swarm) | Cross-host container-to-container via VXLAN. |
| `macvlan` | Single host | Container appears as its own MAC on the LAN. |

Published ports: `-p 8080:80` maps host:container. Internal traffic uses the container IP on the user-defined bridge network (embedded DNS allows `curl api:8080`).

### 1.5 Volumes vs Bind Mounts vs tmpfs

| Type | Managed by | Lifecycle | Use |
|---|---|---|---|
| **Named volume** | Docker (`/var/lib/docker/volumes/...`) | Independent of container | DB data, persistent app state |
| **Bind mount** | You (host path) | Host file system | Dev (live code), config injection |
| **tmpfs** | RAM | Container lifetime | Secrets/tmp that must not hit disk |

Rule: in prod, **named volumes** for state; **bind mounts** for config pulled in at start.

### 1.6 Essential Docker CLI

```bash
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
docker logs -f --tail=200 <ctr>
docker exec -it <ctr> sh
docker inspect <ctr> --format '{{json .State}}' | jq
docker stats                                  # live cpu/mem/net
docker image ls --format 'table {{.Repository}}:{{.Tag}}\t{{.Size}}'
docker image prune -a --filter "until=168h"   # prune older than 7d
docker system df                              # disk by object type
docker network ls / inspect
docker volume ls / inspect
docker save img | gzip > img.tgz              # export; load with `docker load`
```

### 1.7 Docker Compose — fundamentals

- Single-host multi-container orchestration. One `docker-compose.yml` → `docker compose up -d`.
- Services on the same compose project join a default network → reach each other by **service name** (`db`, `api`).
- Use `profiles:` to toggle optional services (`dev-tools`, `monitoring`) without separate files.
- Override patterns: `docker-compose.yml` + `docker-compose.override.yml` (auto-merged in dev).

### 1.8 Kubernetes — architecture in one picture

```
Control Plane (master)
┌─────────────────────────────────────────────────────┐
│  kube-apiserver  ◄── all state via REST, only writer to etcd
│  etcd            (consistent key-value store; the brain)
│  kube-scheduler  (assigns Pods to Nodes based on resources, taints, affinity)
│  kube-controller-manager (reconciles: Deployments, Nodes, Endpoints, etc.)
│  cloud-controller-manager (LB, EBS, routes — cloud integrations)
└─────────────────────────────────────────────────────┘

Each Node
┌─────────────────────────────────────────────────────┐
│  kubelet         (talks to apiserver, runs Pods via CRI)
│  container runtime  (containerd / CRI-O)
│  kube-proxy      (implements Services via iptables/IPVS/eBPF)
│  CNI plugin      (pod networking: Calico, Cilium, AWS VPC CNI)
└─────────────────────────────────────────────────────┘
```

All reconciliation is **declarative** — you write desired state, controllers converge actual state.

### 1.9 Workload Resources

| Resource | Use |
|---|---|
| **Pod** | Smallest unit; 1+ co-located containers sharing net+storage. Rarely created directly. |
| **ReplicaSet** | Owns N identical pod replicas. Managed by Deployments. |
| **Deployment** | Rolling updates for stateless apps. Default choice. |
| **StatefulSet** | Stable pod IDs (`web-0`, `web-1`), stable PVCs, ordered rollout. For DBs/Kafka/etc. |
| **DaemonSet** | One pod per node (log shippers, CNI, monitoring agents). |
| **Job / CronJob** | Run-to-completion / scheduled batch. |

### 1.10 Services & Ingress

```
Client → Ingress (L7, host/path routing) → Service → Pod(s)
                                   │
                                   ├── ClusterIP (internal VIP; default)
                                   ├── NodePort (same + opens port on every node)
                                   ├── LoadBalancer (cloud LB → Service)
                                   └── Headless (clusterIP: None → DNS returns pod IPs)
```

- Services are stable virtual IPs/DNS fronted by `kube-proxy` iptables/IPVS rules routing to Pod IPs.
- Pods are mortal; **never dial Pod IPs directly** — use Service DNS (`api.default.svc.cluster.local`).
- `Headless Service` (clusterIP: None) returns A records for each ready pod — used by StatefulSets.

### 1.11 ConfigMap, Secret, Projected Volumes

- `ConfigMap` → non-sensitive config, mounted as env vars or files.
- `Secret` → base64 encoded (not encrypted at rest unless you enable **KMS envelope encryption** on etcd).
- Prefer **external secrets** (External Secrets Operator pulling from Vault/AWS SM/Azure KV) over committed Secret manifests.
- Mount as **files** (projected volume) rather than env vars — env vars leak into crash dumps and child processes.

### 1.12 RBAC (least privilege by default)

```
Subject (User/Group/ServiceAccount)
    │ bound via
    ▼
RoleBinding (namespace-scoped) or ClusterRoleBinding (cluster-wide)
    │ grants
    ▼
Role / ClusterRole (verbs on resources)
```

- Verbs: `get list watch create update patch delete deletecollection`
- Minimum rule: one ServiceAccount per workload; one Role listing only what that workload needs; no wildcard `*`.

### 1.13 Autoscaling

| Autoscaler | What it scales | How |
|---|---|---|
| **HPA** | Pod replicas | Based on CPU/mem/custom metrics (Prometheus Adapter). |
| **VPA** | Pod CPU/mem **requests** | Recomputes resource requests; often `recommender`-only in prod. |
| **Cluster Autoscaler / Karpenter** | Nodes | Adds nodes when pods are `Pending`, removes empty nodes. |
| **KEDA** | Event-driven | Scales from 0 based on queue depth, Kafka lag, cron, etc. |

Never run HPA + VPA on CPU/mem simultaneously (fight each other) unless VPA is in `Off` mode (recommend only).

### 1.14 Pod Troubleshooting Cheat Sheet

| Symptom | Likely cause | First commands |
|---|---|---|
| `ImagePullBackOff` | Wrong tag, private registry auth missing | `kubectl describe pod` → check `Events`; verify `imagePullSecrets` |
| `ErrImagePull` | Registry unreachable, bad name | `kubectl describe pod`; try `crictl pull <image>` on node |
| `CrashLoopBackOff` | App crashes on start | `kubectl logs --previous`; `kubectl describe` → exit code; add `terminationMessagePath` |
| `OOMKilled` (exit 137) | Memory limit too low or leak | `kubectl top pod`; raise limit or profile heap |
| `Pending` | No node fits (resources, taints, affinity, PVC) | `kubectl describe pod` → `FailedScheduling` reason |
| `CreateContainerConfigError` | Missing ConfigMap/Secret | `describe` → confirm the referenced object exists in the namespace |
| `0/N nodes available: insufficient cpu` | Requests too high or cluster too small | Lower requests, add capacity, or trigger CA |
| Readiness never passes | Probe wrong path/port/delay | `kubectl describe` shows probe result; `kubectl exec curl /healthz` |

### 1.15 Must-Know `kubectl`

```bash
kubectl get pods -A -o wide --show-labels
kubectl describe pod <p> -n <ns>
kubectl logs -f <p> -c <ctr> --previous
kubectl exec -it <p> -c <ctr> -- sh
kubectl top pod / top node
kubectl rollout status deploy/api
kubectl rollout undo deploy/api
kubectl rollout history deploy/api --revision=3
kubectl get events -A --sort-by=.lastTimestamp | tail -30
kubectl explain deployment.spec.strategy        # inline API docs
kubectl auth can-i delete pods --as=svc:app     # impersonate for RBAC audit
kubectl debug node/ip-10-0-0-5 -it --image=busybox   # node shell
kubectl port-forward svc/db 5432:5432
kubectl apply -f . --server-side --field-manager=platform    # SSA for shared ownership
```

---

## 2. Real-World Code Snippets

### 2.1 Production multi-stage `Dockerfile` — Node

```dockerfile
# ---------- builder ----------
FROM node:20-bookworm-slim AS builder
WORKDIR /app

# deps first, for layer cache
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --no-audit --no-fund

COPY . .
RUN npm run build            # outputs ./dist

# ---------- runtime ----------
FROM gcr.io/distroless/nodejs20-debian12:nonroot AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/dist         ./dist
COPY --from=builder /app/package.json ./package.json

USER nonroot                 # distroless 'nonroot' = uid 65532
EXPOSE 8080
# PID 1 as a real process = signals delivered → graceful shutdown works
CMD ["dist/server.js"]
```

Why:
- **Distroless**: no shell, no package manager → ~90 MB smaller, far less attack surface.
- **`USER nonroot`**: avoid root inside the container even if the host escapes namespaces.
- **Cache mount** on `/root/.npm` reuses npm cache across builds without baking it into the image.
- **`CMD ["dist/server.js"]`** (exec form) — Node receives SIGTERM directly; no shell wrapper.

### 2.2 Production multi-stage `Dockerfile` — Go (static, scratch base)

```dockerfile
FROM golang:1.22 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
# static, stripped, no CGO
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/app ./cmd/app

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/app /app
USER nonroot
EXPOSE 8080
ENTRYPOINT ["/app"]
```

Result: single ~15 MB static binary image. No libc, no shell.

### 2.3 Production `docker-compose.yml`

```yaml
services:
  api:
    image: ghcr.io/acme/api:${API_TAG:?API_TAG required}
    restart: unless-stopped                 # not 'always' — allows manual stop
    read_only: true                         # root fs immutable
    tmpfs: [ /tmp ]                         # writable scratch in RAM
    cap_drop: [ ALL ]
    cap_add: [ NET_BIND_SERVICE ]           # only what's needed
    security_opt: [ "no-new-privileges:true" ]
    user: "10001:10001"
    environment:
      DB_HOST: db
      DB_USER: app
    env_file: .env.secret                   # chmod 600 on host
    depends_on:
      db: { condition: service_healthy }    # wait for healthcheck, not just 'started'
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1:8080/readyz"]
      interval: 10s
      timeout: 2s
      retries: 3
      start_period: 15s                     # warmup grace
    deploy:
      resources:
        limits: { cpus: '1.0', memory: 512M }
    logging:
      driver: json-file
      options: { max-size: "20m", max-file: "5" }    # cap log disk usage
    networks: [ app ]

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/pg_pw   # file, not env
    secrets: [ pg_pw ]
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
    networks: [ app ]

volumes: { pgdata: {} }
networks: { app: {} }
secrets:
  pg_pw: { file: ./secrets/pg_pw.txt }      # file managed outside git
```

### 2.4 Kubernetes — Deployment + Service + HPA + PDB + NetworkPolicy (one app)

```yaml
# namespace + SA (least privilege)
apiVersion: v1
kind: Namespace
metadata: { name: orders, labels: { istio-injection: enabled } }
---
apiVersion: v1
kind: ServiceAccount
metadata: { name: orders-api, namespace: orders }
automountServiceAccountToken: false      # no token mounted unless needed
---
# Deployment
apiVersion: apps/v1
kind: Deployment
metadata: { name: api, namespace: orders, labels: { app: api } }
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate: { maxSurge: 25%, maxUnavailable: 0 }   # zero-downtime
  selector: { matchLabels: { app: api } }
  template:
    metadata:
      labels: { app: api }
      annotations: { prometheus.io/scrape: "true", prometheus.io/port: "9090" }
    spec:
      serviceAccountName: orders-api
      terminationGracePeriodSeconds: 45     # > preStop + app drain time
      topologySpreadConstraints:            # spread across AZs
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector: { matchLabels: { app: api } }
      containers:
        - name: api
          image: ghcr.io/acme/orders-api@sha256:<digest>   # pin by digest
          imagePullPolicy: IfNotPresent
          ports:
            - { name: http, containerPort: 8080 }
            - { name: metrics, containerPort: 9090 }
          resources:
            requests: { cpu: "100m", memory: "256Mi" }     # scheduler uses requests
            limits:   { cpu: "1000m", memory: "512Mi" }    # cgroup cap
          env:
            - name: DB_URL
              valueFrom: { secretKeyRef: { name: db, key: url } }
          startupProbe:                     # protects slow boots from liveness kills
            httpGet: { path: /livez, port: 8080 }
            failureThreshold: 30
            periodSeconds: 5
          readinessProbe:
            httpGet: { path: /readyz, port: 8080 }
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet: { path: /livez, port: 8080 }
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:                        # drain: let LB deregister BEFORE process dies
              exec: { command: ["/bin/sh","-c","sleep 15"] }
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities: { drop: [ "ALL" ] }
            seccompProfile: { type: RuntimeDefault }
          volumeMounts:
            - { name: tmp, mountPath: /tmp }
      volumes:
        - name: tmp
          emptyDir: { medium: Memory, sizeLimit: 64Mi }
---
# Service
apiVersion: v1
kind: Service
metadata: { name: api, namespace: orders }
spec:
  selector: { app: api }
  ports: [ { name: http, port: 80, targetPort: http } ]
---
# PDB — protect availability during voluntary disruptions (drain, upgrade)
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata: { name: api, namespace: orders }
spec:
  minAvailable: 2
  selector: { matchLabels: { app: api } }
---
# HPA on CPU + custom RPS metric
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata: { name: api, namespace: orders }
spec:
  scaleTargetRef: { apiVersion: apps/v1, kind: Deployment, name: api }
  minReplicas: 3
  maxReplicas: 30
  behavior:
    scaleDown: { stabilizationWindowSeconds: 300 }   # anti-flap
  metrics:
    - type: Resource
      resource: { name: cpu, target: { type: Utilization, averageUtilization: 70 } }
    - type: Pods
      pods:
        metric: { name: http_requests_per_second }
        target: { type: AverageValue, averageValue: "100" }
---
# NetworkPolicy — default deny + explicit allows
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: { name: api, namespace: orders }
spec:
  podSelector: { matchLabels: { app: api } }
  policyTypes: [ Ingress, Egress ]
  ingress:
    - from:
        - namespaceSelector: { matchLabels: { name: ingress-nginx } }
      ports: [ { port: 8080, protocol: TCP } ]
  egress:
    - to: [ { namespaceSelector: { matchLabels: { name: kube-system } }, podSelector: { matchLabels: { k8s-app: kube-dns } } } ]
      ports: [ { port: 53, protocol: UDP }, { port: 53, protocol: TCP } ]
    - to: [ { podSelector: { matchLabels: { app: postgres } } } ]
      ports: [ { port: 5432, protocol: TCP } ]
```

### 2.5 StatefulSet — PostgreSQL with stable storage + headless service

```yaml
apiVersion: v1
kind: Service
metadata: { name: pg, namespace: data }
spec:
  clusterIP: None                            # headless → DNS returns pod IPs
  selector: { app: pg }
  ports: [ { port: 5432 } ]
---
apiVersion: apps/v1
kind: StatefulSet
metadata: { name: pg, namespace: data }
spec:
  serviceName: pg
  replicas: 3
  podManagementPolicy: OrderedReady          # pg-0 ready before pg-1 starts
  selector: { matchLabels: { app: pg } }
  template:
    metadata: { labels: { app: pg } }
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: pg
          image: postgres:16
          env:
            - name: POD_NAME
              valueFrom: { fieldRef: { fieldPath: metadata.name } }
          volumeMounts: [ { name: data, mountPath: /var/lib/postgresql/data } ]
          readinessProbe: { exec: { command: ["pg_isready","-U","postgres"] }, periodSeconds: 5 }
  volumeClaimTemplates:
    - metadata: { name: data }
      spec:
        accessModes: [ ReadWriteOnce ]
        storageClassName: gp3-retain          # StorageClass with reclaimPolicy: Retain
        resources: { requests: { storage: 100Gi } }
```

### 2.6 Ingress with TLS via Cert-Manager + rate-limit annotation

```yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata: { name: letsencrypt }
spec:
  acme:
    server: https://acme-v02.api.letsencrypt.org/directory
    email: platform@acme.io
    privateKeySecretRef: { name: le-key }
    solvers: [ { http01: { ingress: { class: nginx } } } ]
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api
  namespace: orders
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt
    nginx.ingress.kubernetes.io/limit-rps: "50"
    nginx.ingress.kubernetes.io/proxy-body-size: "2m"
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
spec:
  ingressClassName: nginx
  tls: [ { hosts: [ api.example.com ], secretName: api-tls } ]
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend: { service: { name: api, port: { number: 80 } } }
```

### 2.7 RBAC — least-privilege ServiceAccount for a controller

```yaml
apiVersion: v1
kind: ServiceAccount
metadata: { name: queue-worker, namespace: jobs }
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: { name: queue-worker, namespace: jobs }
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["worker-config"]         # scope to the specific object
    verbs: ["get","watch"]
  - apiGroups: ["batch"]
    resources: ["jobs"]
    verbs: ["create","get","list","watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: { name: queue-worker, namespace: jobs }
subjects: [ { kind: ServiceAccount, name: queue-worker, namespace: jobs } ]
roleRef: { kind: Role, name: queue-worker, apiGroup: rbac.authorization.k8s.io }
```

---

## 3. Tiered Scenario-Based Interview Q&A

### Basic — Foundational (20 Questions)

**Q1. What is a container?**
A process (or process tree) isolated with Linux namespaces + cgroups, running a packaged image. Not a VM — same host kernel, no hypervisor.

**Q2. Difference between a VM and a container?**
VM virtualizes hardware, boots its own kernel (minutes). Container shares the host kernel, starts in milliseconds, 10–100× denser. VMs provide stronger isolation; containers are faster and lighter.

**Q3. What is an image?**
A read-only, layered filesystem bundle plus metadata (entrypoint, env, labels). Defined by a Dockerfile and tagged (e.g. `nginx:1.25`).

**Q4. What is a Dockerfile `ENTRYPOINT` vs `CMD`?**
`ENTRYPOINT` sets the command that always runs; `CMD` supplies default args to it. `docker run image foo` replaces `CMD`, not `ENTRYPOINT`.

**Q5. What does `docker ps` show?**
Running containers. `docker ps -a` includes stopped. `docker ps --format` customizes output.

**Q6. Difference between `docker stop` and `docker kill`?**
`stop` sends `SIGTERM`, waits (default 10 s), then `SIGKILL`. `kill` sends `SIGKILL` immediately.

**Q7. How do you reduce an image's size?**
Multi-stage build, minimal base (alpine / distroless / scratch), `--no-install-recommends`, combine `RUN` layers, `.dockerignore` to exclude build junk, remove caches in the same layer.

**Q8. What is a Kubernetes Pod?**
The smallest deployable unit: one or more containers sharing network namespace (same IP/ports) and storage. All containers in a pod run on the same node.

**Q9. What is a Deployment?**
A controller that manages a ReplicaSet to maintain N identical pods and performs **rolling updates** when the template changes.

**Q10. Difference between Deployment and StatefulSet?**
Deployments are for **stateless** workloads — pods are interchangeable. StatefulSets give **stable identity** (`web-0`), **stable storage** (per-pod PVC), and **ordered** rollout — for DBs, Kafka, Elasticsearch.

**Q11. What is a Service?**
A stable virtual IP/DNS fronting a set of pods selected by labels. Clients call the Service; `kube-proxy` load-balances to healthy pods.

**Q12. ClusterIP vs NodePort vs LoadBalancer?**
`ClusterIP` — internal only (default). `NodePort` — opens a port on every node that forwards to the service. `LoadBalancer` — provisions a cloud LB that targets the NodePort (or pod IPs via LB Controllers).

**Q13. What is an Ingress?**
An L7 HTTP(S) router that terminates TLS and routes by host/path to Services. Needs an Ingress Controller (Nginx, Traefik, AWS LB Controller) to actually process rules.

**Q14. What is a ConfigMap?**
A key-value object for non-sensitive config. Mounted as env vars or files into pods.

**Q15. What is a Secret?**
Like a ConfigMap but for sensitive data. Stored base64-encoded in etcd; enable KMS envelope encryption to encrypt at rest.

**Q16. What are requests and limits?**
`requests` = resources the scheduler reserves for the pod. `limits` = hard cap enforced by the kernel (OOMKill if memory exceeded; throttle if CPU exceeded).

**Q17. What is `kubectl apply` vs `create`?**
`create` fails if the object exists. `apply` is declarative — creates or updates to match the manifest, tracking "last applied config" annotation. `apply --server-side` is the modern alternative (shared ownership via field managers).

**Q18. What is a namespace?**
A logical partition of a cluster for scoping names, RBAC, quotas, and NetworkPolicies. Not a security boundary on its own.

**Q19. What is RBAC in Kubernetes?**
Role-Based Access Control: `Role`/`ClusterRole` define permissions (verbs on resources), `RoleBinding`/`ClusterRoleBinding` grant them to subjects (Users, Groups, ServiceAccounts).

**Q20. What is `kubectl logs`?**
Fetches stdout/stderr of a container. `-f` follows, `--previous` reads the last terminated instance (crucial for `CrashLoopBackOff`).

---

### Intermediate — Implementation, Security & Optimization (20 Questions)

**Q1. Why pin images by digest (`image@sha256:...`) instead of tag?**
Tags are mutable — `nginx:1.25` can be re-pushed. Digests are content-addressable → every pull is bit-identical. Prevents "it deployed yesterday but today the same manifest gives a different binary" bugs. Rebuild/re-tag flow owns the promotion; deploys should reference digest.

**Q2. How do you achieve zero-downtime rolling updates?**
Deployment strategy `RollingUpdate` with `maxUnavailable: 0`, readiness probe backed by a real `/readyz`, `preStop` sleep ≥ 10 s to let Service endpoints drain before SIGTERM, `terminationGracePeriodSeconds > preStop + in-flight request time`, and app that handles SIGTERM by stopping accept() and finishing in-flight requests.

**Q3. Difference between liveness, readiness, and startup probes?**
- **Startup**: gates liveness/readiness until the app has booted (protects slow starts).
- **Readiness**: removes pod from Service endpoints when failing. Don't exit the pod.
- **Liveness**: restarts the pod when failing. Use sparingly — don't tie to external deps or you'll kill pods during a DB blip.

**Q4. How do you enforce "no root containers" cluster-wide?**
Use **Pod Security Admission** at `restricted` level on the namespace label (`pod-security.kubernetes.io/enforce: restricted`), or Gatekeeper/Kyverno policies. In the pod: `securityContext.runAsNonRoot: true`, `runAsUser: 10001`, `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, `readOnlyRootFilesystem: true`.

**Q5. How do you give a pod AWS/Azure cloud permissions securely?**
AWS: **IRSA** (IAM Roles for Service Accounts) or **Pod Identity** — OIDC-federated role assumption; pod SA → trust policy → role → short-lived STS. Azure: **Workload Identity** (federated between AAD app and K8s SA). Never mount static access keys.

**Q6. What does `imagePullPolicy` do and what's the default?**
Controls when the kubelet pulls. `Always` pulls every start; `IfNotPresent` uses local if present; `Never` requires local. Default = `IfNotPresent` unless tag is `latest` (then `Always`). Prod should pin digest with `IfNotPresent`.

**Q7. How does `kube-proxy` implement a Service?**
Watches the API for Endpoints, programs **iptables** (default) or **IPVS** rules on each node that DNAT the service ClusterIP to a pod IP. eBPF CNIs (Cilium) can replace kube-proxy entirely.

**Q8. Explain CoreDNS in the cluster.**
A Deployment (usually 2+ replicas) exposing a ClusterIP (`10.96.0.10`) injected into every pod's `/etc/resolv.conf`. Resolves `svc.cluster.local`, forwards everything else to the upstream resolver. Common issue: `ndots: 5` causing excessive lookups on external domains — fix with `dnsConfig` or FQDNs.

**Q9. Difference between Volume types `emptyDir`, `hostPath`, `PVC`?**
- `emptyDir` — ephemeral scratch, lost on pod delete; can live in RAM (`medium: Memory`).
- `hostPath` — mounts a host directory. Breaks scheduling portability and is a big security risk; use only for node agents.
- `PVC` (PersistentVolumeClaim) — persistent cloud/CSI storage, outlives pod.

**Q10. How do you keep a StatefulSet's PVC after deleting the StatefulSet?**
PVCs created by `volumeClaimTemplates` are **not deleted** when the StatefulSet is removed (by design). The underlying PV honors the StorageClass `reclaimPolicy` (`Retain` or `Delete`). Use `Retain` for anything irreplaceable.

**Q11. How does HPA compute desired replicas?**
`desired = ceil(current * (currentMetric / targetMetric))`. Averaged across ready pods, with scale-up/-down stabilization windows to avoid flapping.

**Q12. How do you prevent a noisy neighbor from starving others?**
Set realistic `requests` (scheduler reservation) and `limits` (hard cap). Create `ResourceQuota` per namespace (`requests.cpu`, `limits.memory`, `count/pods`) and `LimitRange` to force defaults. For storage, use PVC quotas.

**Q13. What is a PodDisruptionBudget and when does it apply?**
Caps **voluntary** disruptions (drains, upgrades): `minAvailable: 2` means `kubectl drain` blocks if it would drop below. It does **not** protect against node crashes (involuntary). Essential for stateful workloads and critical services.

**Q14. How do you handle secrets rotation without pod restart?**
Mount Secret as a file (projected volume) — kubelet updates the file within ~1 min and the app can watch/reload. Env-var secrets require pod restart. For external secrets, use the External Secrets Operator with `refreshInterval` + a sidecar that triggers reload (or SIGHUP the app).

**Q15. What is a NetworkPolicy and what does it require?**
A firewall rule on pod ingress/egress scoped by labels. Requires a **CNI that supports NetworkPolicy** (Calico, Cilium, Weave — the AWS VPC CNI needs Calico or Cilium for enforcement). Default-deny pattern: apply an empty policy per namespace, then explicit allow policies.

**Q16. Rolling vs blue/green vs canary in Kubernetes — how to implement?**
- Rolling = default Deployment strategy.
- Blue/green = two Deployments, switch Service selector label.
- Canary with Argo Rollouts / Flagger — progressive weights (5 → 25 → 50 → 100) with metric analysis between steps, auto-rollback on regression.

**Q17. How do you expose a pod temporarily for debugging?**
`kubectl port-forward pod/<p> 8080:8080` (direct, no Service needed). For TLS termination to a Service, `kubectl debug` with `--target`, or `ephemeral containers` (`kubectl debug -it <p> --image=busybox --target=<ctr>`).

**Q18. Why is `latest` tag dangerous in prod?**
It's a moving target: every deploy may pull a different image; rollback becomes undefined. kubelet with `imagePullPolicy: Always` adds registry dependency on every restart. Always tag by immutable version/SHA and ideally pin digest.

**Q19. What is a Pod Security Standard / Admission?**
Replaces PodSecurityPolicy (removed in 1.25). Three levels: `privileged`, `baseline`, `restricted`. Apply as a label on the namespace: `pod-security.kubernetes.io/enforce: restricted` → kubelet rejects non-compliant pods.

**Q20. Difference between `kubectl apply` and `kubectl apply --server-side`?**
Client-side merges based on a "last-applied" annotation (limited size, conflicts with controllers). **Server-side Apply (SSA)** tracks ownership of each field per `field-manager`, enabling multiple actors (controllers + humans + GitOps) to own different fields of the same object without fighting. SSA is recommended for anything non-trivial.

---

### Advanced — Troubleshooting & Architecture (20 Questions)

**Q1. A Pod is stuck in `Pending` for 10 min. Walk through the diagnosis.**
1. `kubectl describe pod` → `Events`. Typical messages:
   - `0/N nodes are available: insufficient cpu/memory` → scheduler can't fit requests.
   - `node(s) had untolerated taint` → missing toleration or wrong `nodeSelector`.
   - `node(s) didn't match pod affinity rules` → affinity constraint unmet.
   - `pod has unbound immediate PersistentVolumeClaims` → storage class provisioner broken or wrong zone.
2. `kubectl get nodes -o wide` and `kubectl describe node` — check capacity, allocatable, conditions (`DiskPressure`, `MemoryPressure`).
3. If using Cluster Autoscaler/Karpenter, check its logs: did it attempt to add a node? Did the node fail to join?
4. Fix: lower requests, add toleration, add capacity, or fix PVC/StorageClass.

**Q2. `CrashLoopBackOff` with no useful logs. Approach?**
- `kubectl logs --previous` — logs from the crashed instance (current is restarting).
- `kubectl describe pod` → container `Last State` with exit code (137 OOM, 139 SIGSEGV, 1/2 app error).
- Check `terminationMessagePath` for a crash note.
- Launch an **ephemeral debug container** attached to the pod: `kubectl debug <pod> -it --image=busybox --target=<ctr>`.
- Re-run the image with a shell entrypoint locally: `docker run --rm -it --entrypoint sh image`.
- Validate config maps/secrets are mounted correctly — missing env var crash on start is classic.

**Q3. Deployment rolls out but half the pods never become `Ready`. Root cause?**
Readiness probe failing. Common causes:
- Probe path wrong (deployed `/healthz` but app serves `/health`).
- `initialDelaySeconds` too short for app startup; replace with `startupProbe`.
- App listens on `127.0.0.1` not `0.0.0.0` inside the container.
- Downstream dep unavailable and readiness checks it (correct behavior → fix the dep).
- Resources throttled; `kubectl top pod` shows CPU pegged → raise requests.

**Q4. Pod is `OOMKilled` repeatedly but `kubectl top pod` shows memory below the limit. How?**
`top pod` averages over a short window from metrics-server. OOM happens at peak RSS, which can spike above the limit instantly (e.g., JVM GC, image decode). Check `kubectl describe pod` for `Reason: OOMKilled` and `Last State`. Fix: raise `limits.memory`, set JVM `-Xmx` below limit (90%), add **memory requests = limits** (Guaranteed QoS) so the kernel's OOM killer deprioritizes you.

**Q5. 502s spike during a Deployment rollout. Why and how to fix?**
Pod is removed from the Service endpoints only **after** the preStop hook starts and the pod enters `Terminating`. But iptables rules are updated asynchronously; in-flight connections may hit a pod whose process already got SIGTERM and closed the socket → 502. Fixes:
- Add `preStop: sleep 15` to delay app termination while endpoints propagate.
- `terminationGracePeriodSeconds: 45` (> preStop + drain).
- App handles SIGTERM: stop accepting new conns, finish in-flight.
- On upstream LB (Nginx/Envoy): enable retries on `connection reset`.
- Longer term: service mesh / Cilium with endpoint-ready signaling.

**Q6. `kubectl exec` fails with `Error from server: error dialing backend: dial tcp ... i/o timeout`. What's broken?**
API server → kubelet connection problem. Diagnose:
- Can the apiserver reach the kubelet at port `10250`? Check SG/firewall between control plane and node subnets.
- Kubelet TLS cert valid? (`kubectl get csr`, `journalctl -u kubelet`).
- Node in `NotReady`? kubelet crashed?
- Managed clusters (EKS/AKS/GKE): check cluster endpoint access (public/private) and nodegroup SG rules.

**Q7. Cluster Autoscaler is not scaling up though pods are Pending. Debug.**
- Pods must have **requests** — CA only reacts to resource-based Pending. No requests → no scale-up.
- Pods with `nodeSelector`/`affinity` that no ASG/node pool satisfies → CA can't know to scale.
- IAM/permissions: CA's role missing `autoscaling:SetDesiredCapacity` etc.
- ASG at max. Logs: `kubectl -n kube-system logs deploy/cluster-autoscaler`.
- Karpenter alternative: more flexible provisioning without ASGs.

**Q8. etcd latency alerts firing. What's the impact and the playbook?**
etcd is the single source of truth; high latency → apiserver slow → kubelet watches lag → stale endpoints → cascading failures.
- Check disk IOPS/latency (etcd is write-heavy; needs fast SSD, low fsync).
- Check etcd size (default limit 2 GiB, hard limit 8 GiB) — compact + defrag:
  `etcdctl compact $(etcdctl endpoint status --write-out='json' | jq ... )` then `etcdctl defrag`.
- Reduce load: trim Events TTL, prune CRDs with large status, cap Secrets growth.
- Horizontal: not supported (etcd is 3/5-node Raft); vertical scale instead (CPU/mem/disk).

**Q9. One namespace is consuming the entire LoadBalancer budget / node CPU. Enforcement?**
Apply `ResourceQuota` (CPU/mem requests + limits + object counts) and `LimitRange` (default per-pod). For LB cost, restrict `Service type=LoadBalancer` via Admission (Kyverno/Gatekeeper) — require platform-team approval, force use of a shared Ingress Controller.

**Q10. DNS resolution intermittently fails inside pods. Debug and fix.**
- Check CoreDNS pod count and health: `kubectl -n kube-system get pods -l k8s-app=kube-dns`.
- CoreDNS metrics: cache hit ratio, forward errors, response code `SERVFAIL`.
- Node-level conntrack full (`nf_conntrack: table full`) → raise `nf_conntrack_max`.
- `ndots: 5` causing excessive search-domain expansion → set `dnsConfig.options: [{name: ndots, value: "1"}]` or use FQDNs with trailing dot.
- Deploy **NodeLocal DNSCache** (DaemonSet) to eliminate inter-node DNS hops and cache per node.

**Q11. Design a secure multi-tenant K8s cluster for 20 teams.**
- Namespace per team + **network isolation** (default-deny NetworkPolicy, allow only explicit flows).
- **RBAC**: team members get edit in their namespace; no cluster-wide verbs; no privileged SAs.
- **ResourceQuota** + **LimitRange** per namespace; priority classes for platform vs app.
- **Pod Security Admission: restricted** on all tenant namespaces.
- **Image policy** (Kyverno/OPA): registry allow-list, signed images only (cosign verify), no `:latest`.
- **Workload Identity** (IRSA / Azure WI) instead of shared cloud creds.
- **GitOps** (Argo CD / Flux) as the only writer; disable direct `kubectl apply` for tenants.
- Audit logs streamed to SIEM; `kubectl auth can-i` as part of onboarding checks.

**Q12. StatefulSet pod `pg-0` won't become Ready; `pg-1` and `pg-2` stay `Pending`. Why?**
`OrderedReady` policy: the next replica only starts after the previous is Ready. Fix `pg-0` first:
- `kubectl logs pg-0`, `kubectl describe`.
- PVC bound? StorageClass available in that AZ? (StatefulSet pods are AZ-pinned by PV.)
- If you deliberately need parallel startup, use `podManagementPolicy: Parallel` — common for Kafka, Elasticsearch where the app handles ordering.

**Q13. You need to debug a running production pod without changing the image. Best tools?**
- `kubectl debug -it <pod> --image=nicolaka/netshoot --target=<ctr>` — attaches an ephemeral container sharing process namespace.
- `kubectl cp` to pull files out.
- `kubectl exec` if a shell exists in the image.
- For profiling: `kubectl debug node/<node> -it --image=busybox` → gives a privileged pod on the node; run `perf`, `bpftrace`, `strace` against the target PID.
- Avoid rebuilds; distroless + debug sidecar is the modern pattern.

**Q14. Cost audit: EKS cluster costs 3× what you'd expect. First checks?**
- Over-requesting: `kubectl top pods vs requests` — if requests ≫ usage, pack density is wasted. Use VPA recommender.
- Idle Load Balancers (one per `Service type=LoadBalancer`) — consolidate behind one Ingress Controller (one ALB/NLB fronting many Services).
- EBS churn from frequent PVC create/delete; use dynamic provisioning with gp3 defaults.
- Spot/Graviton adoption; Karpenter can mix instance types/AZs more efficiently than ASG-based CA.
- Storage: old PVs (`reclaimPolicy: Retain`) accumulating → audit.
- Data transfer: cross-AZ Service traffic is expensive → topology-aware routing.

**Q15. A critical app survives individual pod failures but goes fully down on a node crash. Why?**
Likely all replicas are on the same node (co-scheduled) due to missing anti-affinity. Fix:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: DoNotSchedule
    labelSelector: { matchLabels: { app: api } }
```

Add zone-level spread (`topology.kubernetes.io/zone`) for AZ failures. Add a PDB. Confirm with `kubectl get pods -o wide` that replicas are spread.

**Q16. Deploying a CRD + Operator — rollout fails because the operator isn't ready when CRs are applied. GitOps approach?**
Argo CD sync waves: CRD and operator in **wave 0**, CRs in **wave 1**. Also mark the CRD with `argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true`. In Flux, use `dependsOn` between Kustomizations.

**Q17. A pod is compromised; attacker pivots to other pods. What defenses would have blocked it?**
- Default-deny `NetworkPolicy` per namespace (east-west cut).
- `runAsNonRoot`, `readOnlyRootFilesystem`, drop ALL capabilities (limits what the shell can do).
- Service mesh mTLS (Istio/Linkerd) — unauthenticated traffic rejected.
- No shared service account across workloads; per-workload SA with least privilege.
- Image signing + admission; **Falco** runtime detection alerting on `shell in container`, `sensitive mount`.
- Egress restrictions: NetworkPolicy + egress gateway (so pod can't exfil to C2).

**Q18. You have a cluster upgrade from 1.28 → 1.30. Design a safe path.**
- Read the deprecation notes for every API your manifests use (`pluto detect-files`).
- Upgrade one minor at a time (1.28 → 1.29 → 1.30). Managed clusters enforce this.
- Order: control plane first, then node groups (surge-replace: add new nodes, cordon+drain old).
- Validate add-ons compatibility (CNI, CSI, metrics-server, ingress controller, cert-manager).
- Pre-flight: run upgrade in dev/stage with production-like workload. Snapshot etcd (self-managed).
- Roll one node group at a time; PDBs protect availability. `kubectl drain --ignore-daemonsets --delete-emptydir-data`.
- Monitor: apiserver error rate, node readiness, pod restarts during roll.
- Rollback: for managed, create a new nodegroup pinned to old version; swap traffic if needed.

**Q19. Ingress controller is returning 504 only for one upstream service. Where to look?**
- `kubectl describe ing` → is the backend correctly resolved? (missing svc/endpoints = 503 not 504; 504 means **timeout** reaching the backend).
- `kubectl get endpointslice -n <ns>` for the service: are there ready pods?
- Pod reachable from the ingress namespace? NetworkPolicy may block ingress→app.
- App slow? Check pod CPU throttling, DB latency, downstream deps.
- Check `proxy_read_timeout` annotation vs the app's real response time; raise if legitimate, else fix the app.

**Q20. Design a disaster recovery plan for a stateful Kubernetes application (e.g., Postgres on StatefulSet).**
- Backups: logical (`pg_dump` to S3) + physical (Velero for volumes using CSI snapshots + encrypted S3 bucket in different region, cross-region replication).
- Test restores regularly (restore-to-dev every week via automation).
- RPO/RTO documented; backup frequency matches RPO; restore drills measure RTO.
- Multi-region: active/passive with log shipping (pgBackRest, WAL-G to S3), promoted on failover; or managed Aurora Global DB for critical systems.
- Cluster DR: GitOps (Argo CD) means cluster is reproducible from git in minutes; Velero restores state; DNS flip (Route53/Front Door) to the standby region.
- Game-day exercises quarterly; document runbooks with exact commands; post-exercise RCA + action items.

---

**End of Module 4.** Reply **"Next"** to continue with Module 5 — Infrastructure as Code & Config Management (Terraform & Ansible).
