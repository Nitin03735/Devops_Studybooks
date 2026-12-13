# Module 8 — SRE, Observability, Prometheus & Grafana

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Structure: Fast-Track Runbook → Real-World Code Snippets → Tiered Scenario-Based Q&A.

---

## Table of Contents

1. [Fast-Track Runbook](#1-fast-track-runbook-cheat-sheet)
   - SRE concepts (SLI / SLO / SLA / Error Budget / Toil)
   - Observability pillars (metrics, logs, traces)
   - Prometheus architecture + scraping model
   - PromQL essentials
   - Alerting (multi-window multi-burn-rate)
   - Grafana essentials
   - Exporters you must know
   - Distributed tracing (OpenTelemetry → Tempo/Jaeger)
   - Long-term storage (Thanos / Mimir)
2. [Real-World Code Snippets](#2-real-world-code-snippets)
   - Prometheus config with Kubernetes SD + relabeling
   - Recording rules (RED/USE)
   - Multi-window multi-burn-rate SLO alerts
   - Alertmanager routing + inhibition
   - kube-prometheus-stack values
   - OpenTelemetry Collector pipeline
   - Sloth SLO spec + Grafana JSON snippet
3. [Tiered Scenario-Based Q&A](#3-tiered-scenario-based-interview-qa) (20 / 20 / 20)

---

## 1. Fast-Track Runbook (Cheat Sheet)

### 1.1 SRE core concepts (Google's definitions)

- **SLI (Indicator)** — a measurement: *the ratio of successful requests to total requests over 5m*.
- **SLO (Objective)** — a target for that SLI: *99.9% success over 30 days*.
- **SLA (Agreement)** — a contract with customers; breaching it has business consequences (credits). Always **looser** than the SLO.
- **Error Budget** = `1 − SLO`. For 99.9% over 30 days → 43.2 minutes of allowed bad minutes. When burned, **feature work pauses**; reliability work prioritized.
- **Toil** — manual, repetitive, automatable operational work. Cap at ~50% of SRE time or you'll never ship reliability improvements.
- **Blameless post-mortems** — focus on systemic contributors, not individuals. Action items have owners + deadlines.

### 1.2 The 4 Golden Signals (Google SRE Book) — minimum for any service

| Signal | What |
|---|---|
| **Latency** | time to serve a request (distinguish successful vs failed) |
| **Traffic** | demand (RPS, qps, messages/sec) |
| **Errors** | failed requests (5xx, exceptions) |
| **Saturation** | how full the system is (CPU, memory, queue depth) |

### 1.3 RED vs USE methods

- **RED** (for services): **R**equest rate, **E**rror rate, **D**uration. Request-centric.
- **USE** (for resources): **U**tilization, **S**aturation, **E**rrors. Resource-centric (CPU, disk, NIC).

Use both: USE on nodes/disks/NICs, RED on every service endpoint.

### 1.4 Observability pillars

| Pillar | What | Tools |
|---|---|---|
| **Metrics** | time-series numbers (cheap, aggregatable) | Prometheus, Mimir, Thanos, Datadog |
| **Logs** | discrete events, text | Loki, OpenSearch/ELK, Splunk |
| **Traces** | causal span tree across services | Tempo, Jaeger, Honeycomb |
| **Profiles** (new) | continuous CPU/mem samples | Pyroscope, Parca |

Correlate across pillars via **TraceID / SpanID / exemplars** — every log line and metric sample ideally carries the trace context of the request.

### 1.5 Prometheus architecture

```
  Targets                                     ┌──────────────────────┐
  (/metrics endpoints) ◄── scrape every Ns ── │  Prometheus server   │
                                              │  ├─ TSDB (local)     │
  Service Discovery (K8s, EC2, Consul) ──────►│  ├─ Rule engine      │
                                              │  │   • recording     │
                                              │  │   • alerting      │
                                              │  └─ HTTP API (PromQL)│
                                              └─────────┬────────────┘
                                                        │ alerts
                                              ┌─────────▼────────────┐
                                              │  Alertmanager        │ ──► PD / Slack / email
                                              │  (routing, dedup,    │
                                              │   silences, inhibit) │
                                              └──────────────────────┘
```

- **Pull model** — server scrapes `/metrics` from targets (containers, nodes, exporters).
- **Service discovery** — Kubernetes, EC2, Azure, Consul, DNS, file SD. Relabeling rewrites discovered targets.
- **Local TSDB** — 15d default. For HA + long-term: **Thanos / Cortex / Mimir** (S3/GCS object storage + global query).
- **Pushgateway** — only for batch jobs that can't be scraped (short-lived). Avoid for everything else; it loses the pull semantics.

### 1.6 Metric types

| Type | Meaning | Example |
|---|---|---|
| **Counter** | monotonic, only ↑ (reset on restart) | `http_requests_total` |
| **Gauge** | arbitrary up/down value | `node_memory_MemAvailable_bytes` |
| **Histogram** | bucketed distribution (+ sum + count) | `http_request_duration_seconds_bucket` |
| **Summary** | pre-computed quantiles (client-side) | `rpc_duration_seconds{quantile="0.99"}` |

Prefer **Histograms** over Summaries — quantiles can be re-aggregated across instances; Summaries cannot.

### 1.7 PromQL — the essentials

```promql
# INSTANT VECTOR (one sample per series, at now())
http_requests_total{job="api",code="200"}

# RANGE VECTOR (samples over a time window — input to rate/increase)
http_requests_total{job="api"}[5m]

# rate = per-second average over the window (always on counters)
rate(http_requests_total{job="api",code=~"5.."}[5m])

# error ratio (per service)
sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by (service) (rate(http_requests_total[5m]))

# p99 latency from a histogram
histogram_quantile(0.99,
  sum by (le, service) (rate(http_request_duration_seconds_bucket[5m])))

# topk / bottomk
topk(5, sum by (pod) (container_memory_working_set_bytes))

# predict a counter's value in 1 hour (linear extrapolation)
predict_linear(node_filesystem_avail_bytes{mountpoint="/"}[6h], 3600) < 0

# join metrics (group_left to add labels from the right-hand side)
sum by (namespace) (rate(container_cpu_usage_seconds_total[5m]))
* on (namespace) group_left(team)
  kube_namespace_labels

# subqueries (range-vector built from an instant expression)
max_over_time( rate(errors_total[5m])[1h:1m] )
```

Key rules:
- **Never** aggregate quantiles via `avg()` — use `histogram_quantile(...)` on summed buckets.
- `rate` and `increase` **require a counter and a range vector**. `rate` is per-second, `increase` is absolute.
- Use `irate` only for graphing fast-moving signals; `rate` for alerts (smoother).
- Always **label-match carefully** — forgetting `by (service)` collapses everything into one number.

### 1.8 Alerting — multi-window multi-burn-rate (the Google SRE pattern)

Objective: 99.9% over 30 days. Alert **when burn rate predicts budget exhaustion**.

| Severity | Short window | Long window | Burn rate | Budget consumed in |
|---|---|---|---|---|
| Page  | 5m   | 1h  | 14.4 | 2% in 1h |
| Page  | 30m  | 6h  | 6    | 5% in 6h |
| Ticket| 2h   | 1d  | 3    | 10% in 1d |
| Ticket| 6h   | 3d  | 1    | 10% in 3d |

Each tier fires only if **both windows** exceed the burn rate — eliminates false positives from brief spikes and false negatives from slow burns.

### 1.9 Alertmanager essentials

- **Routing tree** — route alerts by labels (`severity: page` → PagerDuty, `severity: ticket` → Jira).
- **Grouping** — bundle related alerts into one notification (`group_by: [alertname, cluster, namespace]`).
- **Silences** — mute alerts for a time window (maintenance).
- **Inhibition** — a firing alert suppresses others (e.g., `NodeDown` inhibits all pod-level alerts on that node).
- **Deduplication** — repeated alerts from HA Prometheus pairs merge.

### 1.10 Grafana essentials

- **Datasources**: Prometheus, Loki, Tempo, CloudWatch, Azure Monitor, PostgreSQL.
- **Dashboard variables**: `$cluster`, `$namespace`, `$service` → re-use one dashboard across environments.
- **Template functions**: `label_values(metric, label)`, `query_result(...)`.
- **Alerting** (Grafana Unified Alerting) — alongside Prometheus Alertmanager.
- **Annotations** — plot deploy markers (CI → Grafana annotation API) on top of graphs.
- Dashboards-as-code: JSON in Git; sync via Grafana provisioning (`/etc/grafana/provisioning/dashboards`) or terraform-provider-grafana.

### 1.11 Exporters you must know

| Exporter | Scrapes |
|---|---|
| **node_exporter** | Linux host metrics (CPU, mem, disk, net) |
| **kube-state-metrics** | K8s object state (pods, deployments, PVCs, HPAs) |
| **cAdvisor** (built into kubelet) | container-level CPU/mem/net/IO |
| **blackbox_exporter** | HTTP/HTTPS/TCP/ICMP probes (synthetic monitoring) |
| **postgres_exporter / mysqld_exporter / redis_exporter** | DB internals |
| **cloudwatch_exporter / azure_metrics_exporter** | pull cloud-native metrics into Prometheus |
| **snmp_exporter** | network gear |

Pattern: every service exposes `/metrics` (via client library); supporting infrastructure is covered by dedicated exporters.

### 1.12 Distributed tracing with OpenTelemetry

```
App ──(OTLP)──► OTel Collector ──► Tempo / Jaeger / Honeycomb / X-Ray
                     │
                     ├── sampling (tail-based: keep errors + slow)
                     ├── batching + compression
                     └── export to multiple backends
```

- **OpenTelemetry** = vendor-neutral spec + SDKs + Collector. Instrument once, ship anywhere.
- **Context propagation** via W3C `traceparent` header → every service adds a span to the same trace.
- **Sampling**: head-based (decide upfront, cheap) vs **tail-based** (decide after full trace seen — keep errors/slow, drop boring).
- **Exemplars** in Prometheus histograms carry a traceID → click from a latency spike straight to the slow trace.

### 1.13 Long-term, HA Prometheus storage

- **Thanos** — sidecar uploads blocks to object storage; `thanos-query` fans out to multiple Prometheus + object store for global view; deduplication across HA replicas.
- **Grafana Mimir / Cortex** — multi-tenant time-series DB; writes via remote-write; horizontally scalable; S3/GCS/Azure Blob backed.
- **VictoriaMetrics** — alternative, high-performance, lower resource footprint.

Pattern: in-cluster Prometheus retains 2h locally (fast query + alerts) → remote-writes to Mimir/Thanos for long-term global queries.

### 1.14 Must-Know CLI

```bash
# Prometheus
promtool check config  prometheus.yml
promtool check rules   rules/*.yml
promtool test rules    tests/*.yml          # unit tests for alerts
promtool query instant http://prom:9090 'up'
promtool query range   http://prom:9090 'rate(http_requests_total[5m])' --start=... --end=...

# Alertmanager
amtool check-config alertmanager.yml
amtool silence add alertname="DiskFull" instance=~"web.*" --duration 1h --comment "maintenance"
amtool alert query

# Grafana
grafana-cli admin reset-admin-password newpass
curl -s -H "Authorization: Bearer $GRAFANA_TOKEN" /api/dashboards/uid/<uid>

# Loki / LogCLI
logcli query '{namespace="orders"} |= "ERROR"' --since=15m

# OpenTelemetry Collector
otelcol validate --config=otel-config.yaml
```

---

## 2. Real-World Code Snippets

### 2.1 Production `prometheus.yml` (Kubernetes SD + relabeling)

```yaml
global:
  scrape_interval:     30s
  scrape_timeout:      10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-us-east-1        # critical — differentiates HA pairs in remote storage
    replica: ${POD_NAME:-prom-0}

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs: [ { targets: [ alertmanager:9093 ] } ]

remote_write:
  - url: https://mimir.monitoring.svc:9009/api/v1/push
    queue_config: { capacity: 10000, max_shards: 50 }
    write_relabel_configs:              # drop high-cardinality series from being shipped
      - source_labels: [__name__]
        regex: 'go_gc_.*|go_memstats_.*'
        action: drop

scrape_configs:
  # --- Kubernetes pods that opt-in via annotation ---
  - job_name: 'kubernetes-pods'
    kubernetes_sd_configs: [ { role: pod } ]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_port]
        target_label: __address__
        regex: (\d+)
        replacement: ${1}
        action: replace
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
        target_label: __metrics_path__
        regex: (.+)
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

  # --- Node exporter (DaemonSet on every node) ---
  - job_name: 'node'
    kubernetes_sd_configs: [ { role: node } ]
    relabel_configs:
      - source_labels: [__address__]
        regex: '(.+):(.+)'
        target_label: __address__
        replacement: '$1:9100'

  # --- kube-state-metrics ---
  - job_name: 'kube-state-metrics'
    static_configs: [ { targets: [ kube-state-metrics.kube-system.svc:8080 ] } ]

  # --- Blackbox probes (HTTP SLI for every public endpoint) ---
  - job_name: 'blackbox'
    metrics_path: /probe
    params: { module: [http_2xx] }
    static_configs: [ { targets: [ https://api.example.com/healthz, https://www.example.com ] } ]
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
```

### 2.2 Recording rules (RED pattern)

```yaml
# rules/red.yml
groups:
  - name: red-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr:   sum by (service, code) (rate(http_requests_total[5m]))

      - record: service:http_errors:ratio5m
        expr: |
          sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
          /
          sum by (service) (rate(http_requests_total[5m]))

      - record: service:http_latency_p99:5m
        expr: |
          histogram_quantile(0.99,
            sum by (le, service) (rate(http_request_duration_seconds_bucket[5m])))

      - record: service:http_latency_p50:5m
        expr: |
          histogram_quantile(0.50,
            sum by (le, service) (rate(http_request_duration_seconds_bucket[5m])))
```

Recording rules precompute expensive queries so dashboards and alerts are fast. Naming convention: `level:metric:operation`.

### 2.3 Multi-window multi-burn-rate SLO alerts (99.9% monthly SLO)

```yaml
groups:
  - name: slo-api-availability
    rules:
      # Burn-rate recordings
      - record: slo:api_errors:ratio_rate5m
        expr: service:http_errors:ratio5m{service="api"}
      - record: slo:api_errors:ratio_rate1h
        expr: |
          sum (rate(http_requests_total{service="api",code=~"5.."}[1h]))
          / sum (rate(http_requests_total{service="api"}[1h]))
      - record: slo:api_errors:ratio_rate6h
        expr: |
          sum (rate(http_requests_total{service="api",code=~"5.."}[6h]))
          / sum (rate(http_requests_total{service="api"}[6h]))

      # PAGE: fast-burn, 2% of monthly budget in 1h
      - alert: ApiBudgetBurnFast
        expr: |
          slo:api_errors:ratio_rate5m > (14.4 * 0.001)
          and
          slo:api_errors:ratio_rate1h > (14.4 * 0.001)
        for: 2m
        labels:   { severity: page, service: api, slo: availability }
        annotations:
          summary: "API error budget burning 14.4x — pages on-call"
          runbook: "https://runbooks.example.com/api/high-error-rate"

      # PAGE: 6x burn over 6h window
      - alert: ApiBudgetBurnMedium
        expr: |
          slo:api_errors:ratio_rate1h > (6 * 0.001)
          and
          slo:api_errors:ratio_rate6h > (6 * 0.001)
        for: 15m
        labels:   { severity: page, service: api }

      # TICKET: 3x burn over 1d (slow burn, not page-worthy)
      - alert: ApiBudgetBurnSlow
        expr: |
          avg_over_time(slo:api_errors:ratio_rate1h[6h]) > (3 * 0.001)
          and
          avg_over_time(slo:api_errors:ratio_rate6h[24h]) > (3 * 0.001)
        for: 1h
        labels:   { severity: ticket, service: api }
```

Runbook URL in `annotations` is required — on-call shouldn't be guessing at 03:00.

### 2.4 Alertmanager — routing, grouping, inhibition

```yaml
route:
  receiver: default-slack
  group_by:        [alertname, cluster, service]
  group_wait:      30s          # wait to collect related alerts before firing
  group_interval:  5m           # new alerts on an existing group
  repeat_interval: 4h           # re-notify for unresolved
  routes:
    - matchers: [ severity="page" ]
      receiver: pagerduty
      continue: true            # also send to slack
    - matchers: [ severity="page" ]
      receiver: slack-paging
    - matchers: [ severity="ticket" ]
      receiver: jira
    - matchers: [ alertname=~"(DeadMansSwitch|Watchdog)" ]
      receiver: healthcheck     # heartbeat to external monitor

receivers:
  - name: pagerduty
    pagerduty_configs:
      - routing_key: ${PD_ROUTING_KEY}
        severity: critical
  - name: slack-paging
    slack_configs:
      - channel: '#incidents'
        send_resolved: true
        title: '{{ .GroupLabels.alertname }} on {{ .GroupLabels.service }}'
        text: |
          {{ range .Alerts }}
          *{{ .Labels.severity }}* — {{ .Annotations.summary }}
          <{{ .Annotations.runbook }}|runbook>
          {{ end }}
  - name: jira
    webhook_configs: [ { url: http://jira-webhook.ops.svc/create } ]
  - name: default-slack
    slack_configs: [ { channel: '#monitoring', send_resolved: true } ]
  - name: healthcheck
    webhook_configs: [ { url: https://hc-ping.com/${HC_UUID} } ]

inhibit_rules:
  # Node down → suppress all pod-level alerts on that node
  - source_matchers: [ alertname="NodeDown" ]
    target_matchers: [ severity=~"page|ticket" ]
    equal: [ instance ]
  # Cluster-wide upstream-down → suppress dependent service alerts
  - source_matchers: [ alertname="DatabaseDown" ]
    target_matchers: [ dependency="database" ]
    equal: [ cluster ]
```

### 2.5 kube-prometheus-stack (Helm values excerpt)

```yaml
# helm install prom prometheus-community/kube-prometheus-stack -n monitoring -f values.yaml
fullnameOverride: prom

defaultRules: { create: true }

prometheus:
  prometheusSpec:
    replicas: 2                 # HA pair; dedup at Thanos/Mimir
    retention: 2h               # short — real storage is remote
    retentionSize: "30GB"
    resources:
      requests: { cpu: "500m", memory: "2Gi" }
      limits:   { memory: "4Gi" }
    externalLabels:
      cluster: prod-us-east-1
    remoteWrite:
      - url: https://mimir.monitoring.svc:9009/api/v1/push
        writeRelabelConfigs:
          - sourceLabels: [__name__]
            regex: 'apiserver_request_duration_seconds_bucket' # heavy — only for apiserver dashboards
            action: keep
    storageSpec:
      volumeClaimTemplate:
        spec:
          storageClassName: gp3
          resources: { requests: { storage: 50Gi } }
    serviceMonitorSelectorNilUsesHelmValues: false   # discover ALL ServiceMonitors in the cluster

alertmanager:
  alertmanagerSpec:
    replicas: 3                 # odd for Raft-like gossip majorities
    externalUrl: https://alertmanager.example.com
  config:
    # (see 2.4)

grafana:
  adminPassword: ''             # SSO only — remove admin
  grafana.ini:
    auth:            { disable_login_form: true }
    auth.generic_oauth:
      enabled: true
      name: Okta
      client_id: $__env{OKTA_CID}
      client_secret: $__env{OKTA_SECRET}
      allow_sign_up: true
      role_attribute_path: "contains(groups[*], 'grafana-admin') && 'Admin' || 'Editor'"
  dashboardProviders:
    dashboardproviders.yaml:
      apiVersion: 1
      providers:
        - name: 'ops'
          folder: 'Ops'
          type: file
          options: { path: /var/lib/grafana/dashboards/ops }
  dashboardsConfigMaps:
    ops: ops-dashboards        # ConfigMap of dashboard JSON (managed in Git)
```

### 2.6 OpenTelemetry Collector pipeline (sidecar or DaemonSet)

```yaml
receivers:
  otlp:
    protocols: { grpc: { endpoint: 0.0.0.0:4317 }, http: { endpoint: 0.0.0.0:4318 } }
  prometheus:
    config:
      scrape_configs:
        - job_name: otelcol
          static_configs: [ { targets: [ localhost:8888 ] } ]  # self-metrics

processors:
  batch: { send_batch_size: 8192, timeout: 5s }
  memory_limiter: { check_interval: 1s, limit_mib: 512 }
  resource:
    attributes:
      - { key: deployment.environment, value: prod, action: insert }
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    policies:
      - { name: errors,  type: status_code, status_code: { status_codes: [ERROR] } }
      - { name: slow,    type: latency, latency: { threshold_ms: 1000 } }
      - { name: probabilistic, type: probabilistic, probabilistic: { sampling_percentage: 2 } }

exporters:
  otlphttp/tempo:
    endpoint: https://tempo.observability.svc:4318
  prometheusremotewrite:
    endpoint: https://mimir.monitoring.svc:9009/api/v1/push
  loki:
    endpoint: https://loki.observability.svc/loki/api/v1/push

service:
  pipelines:
    traces:
      receivers:  [otlp]
      processors: [memory_limiter, resource, tail_sampling, batch]
      exporters:  [otlphttp/tempo]
    metrics:
      receivers:  [otlp, prometheus]
      processors: [memory_limiter, batch]
      exporters:  [prometheusremotewrite]
    logs:
      receivers:  [otlp]
      processors: [memory_limiter, batch]
      exporters:  [loki]
```

### 2.7 Sloth SLO spec (generates rules + alerts automatically)

```yaml
# sloth.yml
version: prometheus/v1
service: api
labels:
  team: platform
slos:
  - name: availability
    objective: 99.9           # 99.9% monthly
    description: "Successful HTTP responses for /api/*"
    sli:
      events:
        error_query:  sum(rate(http_requests_total{service="api",code=~"5.."}[{{.window}}]))
        total_query:  sum(rate(http_requests_total{service="api"}[{{.window}}]))
    alerting:
      page_alert:   { labels: { severity: page } }
      ticket_alert: { labels: { severity: ticket } }
```

`sloth generate -i sloth.yml -o rules.yml` emits the full set of recording + multi-burn-rate alerting rules — codified SLOs, no copy-paste drift.

---

## 3. Tiered Scenario-Based Interview Q&A

### Basic — Foundational (20 Questions)

**Q1. What is SRE?**
Site Reliability Engineering — applying software-engineering practices to operations. Measurable reliability targets (SLOs), error budgets, automation to eliminate toil, blameless post-mortems.

**Q2. Define SLI, SLO, SLA.**
SLI = a measurement (e.g., success ratio). SLO = internal target (99.9% monthly). SLA = external contract with consequences; always looser than SLO.

**Q3. What is an error budget?**
`1 − SLO`. The allowable "bad" portion of time. When exhausted, teams prioritize reliability work over features.

**Q4. What are the 4 Golden Signals?**
Latency, Traffic, Errors, Saturation — the minimum for any service.

**Q5. RED vs USE methods?**
RED is service-centric (Rate, Errors, Duration). USE is resource-centric (Utilization, Saturation, Errors). Use both at different layers.

**Q6. What is Prometheus?**
An open-source time-series database and monitoring system. Pull-based: scrapes `/metrics` endpoints, stores locally, exposes PromQL, pushes alerts to Alertmanager.

**Q7. What is a Prometheus exporter?**
A process that exposes metrics about a system Prometheus can't scrape directly — `node_exporter` (host), `kube-state-metrics` (K8s objects), `blackbox_exporter` (probes), DB exporters, etc.

**Q8. Difference between a counter and a gauge?**
Counter only increases (resets on restart) — `http_requests_total`. Gauge can go up/down — `queue_depth`, `node_memory_available`. Use `rate()` on counters, not gauges.

**Q9. What is a histogram?**
A metric that distributes observations into buckets + a sum + a count. Enables `histogram_quantile(0.99, rate(..._bucket[5m]))` for percentiles.

**Q10. What is PromQL?**
Prometheus Query Language — selectors, functions (`rate`, `sum`, `avg`, `histogram_quantile`), aggregations by labels.

**Q11. What is an Alertmanager?**
A component that receives alerts from Prometheus, deduplicates/groups/routes them to receivers (PagerDuty, Slack, email), handles silences and inhibitions.

**Q12. What is Grafana?**
A visualization and alerting platform supporting many datasources (Prometheus, Loki, Tempo, CloudWatch, SQL). Dashboards are JSON and can be managed as code.

**Q13. What is Loki?**
Grafana's log aggregation system — indexes labels only (not content), cheap and scalable; queries with LogQL.

**Q14. What is distributed tracing?**
Correlating spans across services via a shared trace context, visualizing request flow and latency contributions.

**Q15. What is OpenTelemetry?**
A vendor-neutral standard + SDKs + Collector for traces, metrics, and logs. Replaces OpenTracing + OpenCensus.

**Q16. Difference between pull and push metrics?**
Prometheus pulls (scrapes) at intervals; StatsD/DogStatsD and Pushgateway are push-based. Pull enables health detection (missing scrape = alert); push is useful for short-lived jobs.

**Q17. What is a service discovery in Prometheus?**
Mechanism that dynamically updates scrape targets. Supports Kubernetes, EC2, Azure, Consul, DNS, file SD.

**Q18. What is a readiness probe vs health check in observability terms?**
Readiness is **K8s-level** — removes pod from Service. Health check is more general — the signal your monitoring uses (Prometheus `up`, blackbox `probe_success`).

**Q19. What is a post-mortem?**
A written review after an incident: timeline, root cause, contributing factors, action items — blameless, shared broadly.

**Q20. What is toil?**
Manual, repetitive, automatable operational work. Cap it, measure it, eliminate it.

---

### Intermediate — Implementation, Security & Optimization (20 Questions)

**Q1. How do you decide a good SLO target?**
Start from user experience: what % of requests must succeed in some time window for users to be happy? Benchmark current performance (don't promise what you can't deliver). 99.9% is a common web SLO (~43 min/month); 99.99% requires serious investment. Review quarterly.

**Q2. Why prefer histograms over summaries?**
Histogram buckets are additive: you can `sum(rate(..._bucket[5m])) by (le, service)` across instances and compute any quantile. Summary quantiles are **pre-computed per instance** and cannot be combined — multi-instance percentiles are mathematically wrong.

**Q3. What's the right scrape interval?**
Default 15–30s is fine for most services. Very high-cardinality or low-traffic services may use 60s. Faster scraping = higher storage cost + more load on targets; rarely needed for alerting (burn-rate alerts work on 5m rates).

**Q4. How do you handle high-cardinality metrics?**
- Drop at scrape with `metric_relabel_configs: action: drop`.
- Drop labels you don't query (`labeldrop`).
- Avoid user IDs, request IDs, raw paths as labels — move them to **logs/traces**.
- Use **recording rules** for common aggregations.
- Monitor `prometheus_tsdb_symbol_table_size_bytes`, `scrape_samples_scraped` to catch runaway cardinality.

**Q5. What are recording rules and when do you use them?**
Pre-computed PromQL that writes a new series. Use for: expensive dashboards, repeated sub-queries, SLO numerators/denominators. Keeps dashboards fast and alerts cheap.

**Q6. Explain multi-window multi-burn-rate alerting.**
Alert when the error rate exceeds a multiple of the SLO over **two** windows (short + long). Fast burn (14.4×, 5m/1h): page. Slow burn (3×, 2h/1d): ticket. Prevents false positives (short spikes) and false negatives (slow leaks).

**Q7. How do you make Prometheus HA?**
Run two **identical** Prometheus replicas scraping the same targets. Alertmanager deduplicates alerts across them. For global query, send both to **Thanos** (sidecar) or **Mimir** via remote-write; both deduplicate by `external_labels`.

**Q8. How do you store years of metrics?**
Local TSDB is not for long-term. Use **Thanos** (object-storage blocks + querier + compactor + ruler) or **Grafana Mimir / VictoriaMetrics** (remote-write target). Define a downsampling policy: raw 15d, 5m-aggregated 90d, 1h-aggregated 2y.

**Q9. How do you secure Prometheus?**
- Private ingress; mTLS with Thanos/Mimir.
- Read-only web.console disabled; UI behind SSO (oauth2-proxy).
- RBAC on the serviceaccount: `get, list, watch` only what you scrape.
- Scrape targets via HTTPS with `tls_config`.
- Scrape secrets stored in K8s Secret / Vault; never in `prometheus.yml` plaintext.
- Enforce `admin_api: disabled` in production (prevents snapshot/delete operations).

**Q10. How do you alert on a service that stops reporting (silent failure)?**
`up == 0` or `absent(...)`:

```promql
absent(up{job="api"})
```

Combine with a 5m `for:` to avoid flapping. Essential: without this, a crashed exporter = no alerts = silent outage.

**Q11. What is a DeadMansSwitch / Watchdog alert?**
A perpetually firing alert that goes to an **external** health-check service (`healthchecks.io`, `cronitor`). If your Alertmanager → external path breaks, the heartbeat stops arriving and the external monitor pages you. Proves "monitoring itself is working".

**Q12. How do you integrate deploy markers into Grafana?**
Call the Grafana annotation API from CI at deploy time:

```bash
curl -X POST -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -d '{"time":'$(date +%s%3N)',"tags":["deploy","api","prod"],"text":"Deploy '$SHA'"}' \
  $GRAFANA/api/annotations
```

Annotations render as vertical lines on any dashboard matching the tags — correlating anomalies to releases becomes trivial.

**Q13. How do you implement synthetic monitoring?**
`blackbox_exporter` probes HTTP/TCP/ICMP from Prometheus. For geographic coverage, run probers in multiple regions and label by region. Commercial: Datadog Synthetics, Pingdom, Checkly.

**Q14. Head-based vs tail-based sampling in tracing — tradeoffs.**
Head: decide at trace start (random 1%); cheap, scalable; may miss rare errors. Tail: see entire trace, then decide (keep errors + slow); more memory + buffering; catches the interesting cases. Tail typical for prod; head for massive scale.

**Q15. How do you correlate logs, metrics, and traces?**
Propagate **traceID** everywhere. Metrics: use **exemplars** (Prometheus histograms attach traceID per bucket). Logs: include `trace_id`/`span_id` in every log line (OpenTelemetry SDK does this). Grafana clicks: metric → exemplar → trace → related logs.

**Q16. What is PromQL's "instant vector" vs "range vector"?**
Instant: one sample per series at the query time (`http_requests_total`). Range: a list of samples over a window (`http_requests_total[5m]`). Only range vectors feed `rate()`, `increase()`, `*_over_time()`.

**Q17. How do you prevent alert fatigue?**
- Only page on **symptoms users feel**, not every metric.
- Use multi-window burn-rate alerts (fewer, actionable).
- Tier severity: page (now), ticket (business hours), info (dashboard only).
- Inhibition rules so one root cause = one page, not twenty.
- Weekly on-call review: silence or remove noisy alerts.
- Every alert must have a runbook URL in annotations.

**Q18. How do you monitor Prometheus itself?**
Second (meta) Prometheus scrapes the first. Alerts: `prometheus_tsdb_wal_corruptions_total`, `prometheus_remote_storage_failed_samples_total`, `up{job="prometheus"}==0`, `rate(prometheus_rule_evaluation_failures_total[5m])>0`, cardinality (`prometheus_tsdb_symbol_table_size_bytes`), scrape duration vs interval.

**Q19. Difference between `rate()` and `irate()`?**
`rate` averages over the whole window — smooth, best for alerts. `irate` uses the last two samples — jumpy, best for fast-moving graphs. Never use `irate` in alerts (you'll get flapping).

**Q20. How do you use `for:` in an alert rule?**
`for: 5m` requires the condition to be true for 5 consecutive minutes before firing. Reduces noise from brief spikes. Tune per severity: pages have shorter `for` (minutes); tickets longer (15m+).

---

### Advanced — Troubleshooting & Architecture (20 Questions)

**Q1. Prometheus memory exploded after a deploy. How do you diagnose and fix?**
Cardinality explosion — some label now has thousands of unique values (user ID in a label, dynamic URL paths).
- `curl http://prom/api/v1/status/tsdb` → top 10 label-value counts.
- `prometheus_tsdb_symbol_table_size_bytes` trending up.
- `scrape_samples_scraped{job=...}` jumped for the offending target.
Fix: drop the label at scrape (`metric_relabel_configs: labeldrop`), or at source (don't use high-cardinality values as labels — move to logs/traces). Add a cardinality CI check on new instrumentation.

**Q2. Alerts "resolved" immediately after firing with HA Prometheus pairs. Why?**
Two Prometheus replicas scrape independently; their timing differs slightly. One sees condition true, fires; the other sees false at the same moment, "resolves" the dedup'd alert in Alertmanager. Fix:
- Set `repeat_interval` low enough, raise `group_wait` to collect both.
- Ensure both replicas have identical `external_labels` except for the `replica` label; Alertmanager dedup across replicas requires the right configuration.
- Switch to **Mimir ruler** or **Thanos ruler** so rules are evaluated once against deduped data.

**Q3. You see p99 latency at 2 s but p50 at 50 ms. Interpretation and action.**
A small fraction of requests is dramatically slower — the tail. Causes: GC pauses, DB connection pool exhaustion under load, slow dependency, noisy neighbor, cold cache, cross-AZ hops. Investigate:
- Correlate p99 spikes with traces (`exemplars` → Tempo).
- Look for pod-level p99 vs cluster p99 — one pod bad?
- Check downstream services' p99.
- APM traces for the slow requests' span tree.
Fix depends on cause: raise DB pool, add caching, pin to AZ, tune GC, fix slow code path.

**Q4. On-call keeps getting paged for an alert that resolves itself. Options?**
If the condition is transient and auto-recovers, it's not page-worthy. Options:
- Raise `for:` so the condition must persist longer.
- Switch to burn-rate alerts (multi-window) which require sustained bad behavior.
- Demote to "ticket" severity.
- Fix the root cause (e.g., a flapping probe → add retries, longer timeouts).
Classify at the next weekly on-call review; never ignore — either fix it or remove it.

**Q5. SLO shows "healthy" but customers complain. Why?**
- SLI doesn't measure what users actually feel (you measure HTTP 200 success, but 200s include empty/degraded responses).
- SLO is **across all requests** but a subset (specific endpoint, specific tenant) is broken.
- Measurement at wrong vantage point (server-side success, but TLS handshakes/CDN fail before hitting your server).
Fix: refine SLIs per critical user journey; measure from the edge (CDN/synthetic probes); add per-tenant SLOs for enterprise customers.

**Q6. Design SLOs for a multi-tenant API serving 1 M requests/min.**
- **Availability SLI**: `rate(http_requests_total{code!~"5..",status!="timeout"}[5m]) / rate(http_requests_total[5m])` → target 99.95% (monthly).
- **Latency SLI**: `histogram_quantile(0.99, rate(..._bucket[5m])) < 500ms` → target 99% of 5-min windows satisfy.
- **Per-endpoint SLIs** for critical endpoints (login, checkout).
- **Per-tier SLOs** for premium vs free tenants.
- **Error budget policy**: if >50% burned in week 1, freeze non-SLO features; if >100% burned, ice feature work and launch reliability sprint.
- Dashboards show budget remaining; reviewed in sprint planning.

**Q7. Prometheus is dropping scrapes with `sample limit exceeded`. Interpretation?**
A target is exposing more samples than the per-target cap (`sample_limit`). Likely unbounded cardinality (e.g., labeled by request path). Fix:
- Enforce `sample_limit: 50000` per scrape to prevent kill.
- Open ticket to the service team to cap labels.
- Temporary: drop the offending metric at scrape.

**Q8. Alertmanager isn't paging though Prometheus shows alerts firing. Where do you look?**
1. `/alertmanager/#/alerts` — does Alertmanager see the alert?
2. Routing tree — does it match? (`amtool alert config` to simulate).
3. Receiver secrets — PagerDuty routing key correct, Slack webhook valid?
4. Alertmanager logs for delivery errors (`level=error`).
5. Clock skew between Prometheus and Alertmanager (TLS fails for cert validity windows).
6. Inhibition — another alert suppressing this one?
7. Silence — check for accidental long silences.

**Q9. Design observability for a 200-microservice platform.**
- Instrumentation standard: every service emits RED metrics on `/metrics` (client lib), OTel traces on OTLP, structured JSON logs with `trace_id`.
- **Collection**: Prometheus (pods + DaemonSets) → remote-write to Mimir; OTel Collector sidecars/DaemonSets → Tempo + Loki + Mimir; Fluent Bit/Vector tails container logs → Loki.
- **Storage**: Mimir (metrics, 1y), Tempo (traces, 30d), Loki (logs, 30d), S3-backed.
- **Query**: Grafana as single pane; dashboards per team provisioned from Git; shared RED dashboard template.
- **Alerting**: Alertmanager (or Mimir ruler), multi-burn-rate SLO alerts per service, `DeadMansSwitch`.
- **SLOs as code**: Sloth/Pyrra generate rules from YAML specs.
- **On-call**: PagerDuty; runbooks in Git linked in alert annotations; blameless post-mortems in Confluence/Notion.

**Q10. A trace shows a 500ms gap with no spans. Interpretation?**
Un-instrumented work between spans — a library/framework hop, a message queue wait, a thread-pool queue, or a network RTT. Fix:
- Instrument the missing layer (OTel auto-instrumentation libraries cover most frameworks).
- Add span attributes for queue wait time.
- Correlate with host metrics (CPU throttling? GC pause?).

**Q11. Prometheus WAL corruption after a node crash. Recovery?**
`prometheus_tsdb_wal_corruptions_total > 0` or startup logs `truncated WAL`. Prometheus auto-repairs, dropping corrupt sections. Expect some data loss. Mitigations:
- Remote-write to long-term storage (data not lost there).
- HA pair: the other replica retains the gap.
- Use PVCs on fast SSD with low fsync latency.
- Never run on `emptyDir` in prod — any restart wipes state.

**Q12. You want tenant-aware metrics but shared infra. Approach?**
- Label every metric with `tenant_id` at the source (bounded cardinality — number of tenants ≤ thousands).
- Use **Mimir** or **Cortex** multi-tenancy (`X-Scope-OrgID` header isolates writes/reads per tenant).
- Per-tenant dashboards via Grafana datasource variables.
- Alerts can be per-tenant via label selectors, or global with tenant in the alert label.

**Q13. Grafana dashboards drift from Git. How do you enforce "dashboards are code"?**
- Store JSON in Git; provision via sidecar ConfigMaps or `grafana-dashboards-operator` or `terraform-provider-grafana`.
- Disable UI editing on provisioned dashboards (`allowUiUpdates: false`), or mark folders read-only.
- CI check: UI-edited dashboards get exported nightly and diffed vs Git → open a PR or revert.

**Q14. Logs cost explodes after a deploy. Options?**
- Identify top log-emitting services (`sum by (app) (rate({...}[5m]))` in Loki).
- Reduce log verbosity for a known-chatty logger (log level per module).
- Drop at ingestion (Vector/Fluent Bit `filter`: drop `DEBUG`, drop known noisy messages).
- Sample less-important events (keep 1%).
- For dev/stage, lower retention.
- Move high-volume event streams (access logs, audit) to a cheaper store (S3 + Athena).

**Q15. Traces are sampled at 1% — how do you ensure you catch errors?**
**Tail-based sampling** in the OTel Collector: keep every trace with any ERROR span and every trace over N ms, plus 1% baseline. Memory cost is bounded by `num_traces` in the sampler buffer.

**Q16. Design an alert policy that respects business hours.**
- Severity `page`: 24/7.
- Severity `ticket`: route to Jira, not paging.
- Severity `business-hours-page`: route via `active_time_intervals` in Alertmanager (`active: workdays`); outside business hours, suppressed or routed to ticket queue.
- Document explicitly in runbooks what "wake someone up" means.

**Q17. Prometheus `scrape_duration_seconds` is spiking near scrape interval. Risk and fix?**
Risk: next scrape will be delayed or skipped → gaps in data. Causes: too many metrics per target, slow exporter. Fix:
- Reduce metrics per scrape (drop at source or `metric_relabel_configs`).
- Longer `scrape_interval` for that target.
- Vertical scale the exporter.
- Shard scrapes across multiple Prometheus (team or namespace-based).

**Q18. How do you implement progressive delivery with observability-driven rollback?**
Argo Rollouts / Flagger with `AnalysisTemplate` querying Prometheus:
- Success rate `> 99.5%` and p99 latency `< 500 ms` for the new version over 5 min.
- If analysis fails N times, abort canary → auto-rollback.
- Add a human escape hatch: anyone in the on-call group can `kubectl argo rollouts abort <ro>` and ticket for RCA.

**Q19. Incident: payments API p99 jumped 5× and error budget burned 80% in 1h. On-call playbook.**
1. **Stop the bleeding** — if a recent deploy correlates, roll back (`kubectl rollout undo` or Argo Rollouts `abort`). This is the single highest-leverage action.
2. Open an **incident channel** (Slack) + start a Google doc timeline.
3. Check golden signals dashboard per service dependency; identify where latency enters the chain.
4. Inspect traces for the slow requests (Tempo link from exemplar).
5. If upstream dep (payment processor), fail over to secondary; add a circuit breaker.
6. Communicate to stakeholders at agreed cadence (every 15m).
7. After mitigation: **blameless post-mortem** within 5 business days; action items with owners/dates; track to closure.

**Q20. Design DR and audit for observability data for compliance (SOX/HIPAA).**
- **Retention**: metrics 13 months, logs 1–7 years per class (audit logs on separate retention), traces 30–90 days.
- **Immutability**: S3 Object Lock / blob immutability policies on audit log tier.
- **Encryption**: SSE-KMS or CMK; keys rotated.
- **Access**: separate IAM/RBAC for "read audit logs" (small group) from general observability (dev-wide); all access logged to a different tenant.
- **DR**: cross-region replication for the observability storage; test restore quarterly.
- **Tamper evidence**: hash chain or append-only store (e.g., CloudTrail Lake); signed exports to satisfy auditors.
- **Change control**: alert rule changes via PR; audit log of silences (who silenced what, when).

---

**End of Module 8.** Reply **"Next"** to continue with Module 9 — 5 End-to-End Real-World Capstone Projects.
