# Module 6 — Cloud Platforms (AWS & Azure + Azure DevOps)

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Structure: Fast-Track Runbook → Real-World Code Snippets → Tiered Scenario-Based Q&A.

---

## Table of Contents

1. [Fast-Track Runbook](#1-fast-track-runbook-cheat-sheet)
   - AWS vs Azure service map
   - AWS: Compute, Networking, IAM, Storage, EKS
   - Azure: Compute, Networking, Identity, Storage, AKS
   - Azure DevOps: Repos, Pipelines (YAML), Environments, Service Connections
2. [Real-World Code Snippets](#2-real-world-code-snippets)
   - Least-privilege IAM policy with condition keys
   - IRSA (EKS Pod ↔ AWS IAM) end-to-end
   - Cross-account S3 bucket policy
   - EKS node group (managed) via Terraform
   - AKS cluster + Workload Identity (Bicep)
   - Azure DevOps multi-stage YAML pipeline with approvals
3. [Tiered Scenario-Based Q&A](#3-tiered-scenario-based-interview-qa) (20 / 20 / 20)

---

## 1. Fast-Track Runbook (Cheat Sheet)

### 1.1 AWS ↔ Azure service map (memorize this table)

| Concept | AWS | Azure |
|---|---|---|
| Account boundary | AWS Account (in Organizations) | Subscription (in Management Group) |
| Identity (users/groups) | IAM | Microsoft Entra ID (AAD) |
| Workload identity | IAM Roles + STS, **IRSA**, **EKS Pod Identity** | Managed Identity, **Workload Identity Federation** |
| Virtual network | VPC + Subnets | VNet + Subnets |
| Firewall at subnet | NACL | NSG (subnet-bound) |
| Firewall at NIC/instance | Security Group | NSG (NIC-bound) |
| Private connectivity | PrivateLink, VPC Endpoints | Private Endpoint, Private Link |
| Hub & spoke | Transit Gateway | Virtual WAN / VNet Peering |
| L4 load balancer | NLB | Standard Load Balancer |
| L7 load balancer | ALB | Application Gateway / Front Door |
| CDN + WAF | CloudFront + AWS WAF | Azure Front Door + WAF |
| DNS | Route 53 | Azure DNS / Private DNS Zones |
| VMs | EC2 + Auto Scaling Groups (ASG) | VM + VM Scale Sets (VMSS) |
| Serverless functions | Lambda | Functions |
| Containers (serverless) | ECS Fargate / App Runner | Container Apps |
| Managed K8s | EKS | AKS |
| Object storage | S3 | Blob Storage |
| Block storage | EBS | Managed Disks |
| File share | EFS / FSx | Azure Files |
| Secrets | Secrets Manager / SSM Parameter Store | Key Vault |
| Managed SQL | RDS / Aurora | Azure SQL / Flexible Server |
| Managed NoSQL | DynamoDB | Cosmos DB |
| Audit log | CloudTrail | Activity Log + Azure Monitor |
| Resource config/drift | AWS Config | Azure Policy / Defender for Cloud |
| Cost | Cost Explorer + Budgets | Cost Management + Budgets |
| CI/CD (native) | CodePipeline / CodeBuild | Azure Pipelines (Azure DevOps or GitHub) |

### 1.2 AWS — the 20% you use 80% of the time

#### Compute
- **EC2** — virtual machines. Launch via Launch Template, scale via **Auto Scaling Group (ASG)** across AZs. Instance Store = ephemeral; EBS = persistent.
- **Lambda** — serverless functions (ZIP or container). Cold starts matter; provisioned concurrency if you need low latency. 15 min max exec, 10 GB memory, ephemeral `/tmp`.
- **ECS/Fargate** — serverless containers. Task definition + service + capacity provider.
- **EKS** — managed Kubernetes control plane; node groups on EC2/Fargate.

#### Networking (VPC)
- A VPC is a private IP space (`/16` is common). Subnets are **AZ-bound** (`/24` typical).
- **Public subnet** = route table has `0.0.0.0/0` → IGW. **Private subnet** = default route → **NAT Gateway** (per AZ for HA).
- **Security Group** = stateful firewall at ENI (default deny; allow-only rules).
- **NACL** = stateless firewall at subnet (default allow; explicit deny possible; numbered rules).
- **PrivateLink / VPC Endpoints** = reach AWS services (S3, DynamoDB via Gateway endpoint; others via Interface endpoints) **without internet**.
- **Transit Gateway (TGW)** = hub-and-spoke for many VPCs + on-prem; no transitive peering needed.

#### IAM — the single most important AWS concept
- **Principal** (User/Role/Service) + **Policy** (JSON) = permissions.
- **Roles > Users** for workloads. Users → humans + MFA. Roles → services, apps, cross-account.
- **IAM Role** has a **trust policy** (who can assume) + **permissions policy** (what they can do).
- **STS** issues short-lived credentials via `AssumeRole`, `AssumeRoleWithWebIdentity` (OIDC, IRSA), `AssumeRoleWithSAML`.
- **Permissions Boundary** = max-permissions ceiling for a principal; an SCP applied to an OU at Organizations is a ceiling across accounts.
- **Policy evaluation**: explicit **Deny** > explicit **Allow** > implicit deny; SCP + Boundary + Session policy all must allow.

#### Storage
- **S3**: object store, 11 nines durability. Versioning + Lifecycle (transition to IA/Glacier) + Replication (cross-region, cross-account). **Block Public Access** at account level by default now.
- **EBS**: block storage attached to one EC2 (except io2 Multi-Attach). gp3 is the default choice (IOPS + throughput decoupled from size).
- **EFS / FSx**: shared network file systems.
- **Instance Store**: fast local NVMe, lost on stop/terminate.

#### EKS specifics
- Control plane = managed by AWS; you pay $0.10/h + nodegroup cost.
- Nodes: **Managed Node Groups** (EC2, AWS manages lifecycle), **Fargate profiles** (serverless pods), or **Karpenter** (just-in-time node provisioning, replaces ASG).
- Networking: **AWS VPC CNI** assigns real VPC IPs to pods (no overlay), so pod IPs are routable in the VPC — count them in subnet sizing.
- Access: **aws-auth ConfigMap** mapped IAM → K8s users historically; now prefer **EKS Access Entries** (API-based, auditable).
- Workload identity: **IRSA** (older, OIDC-based SA federation) or **EKS Pod Identity** (newer, agent-based, no OIDC).
- LB: **AWS Load Balancer Controller** provisions ALB/NLB for `Ingress`/`Service type=LoadBalancer` targeting pod IPs directly.

### 1.3 Azure — the 20% you use 80% of the time

#### Compute
- **VM** + **VMSS** (Scale Sets) — equivalent to EC2 + ASG.
- **Azure Functions** — serverless (Consumption, Premium, Dedicated plans).
- **Container Apps** — serverless containers on managed K8s (KEDA built-in).
- **AKS** — managed Kubernetes.

#### Networking (VNet)
- VNet with subnets; subnets have **service endpoints** (Microsoft backbone) or **Private Endpoints** (private IP in your VNet for a managed service).
- **NSG** = stateful firewall (confusingly same name as "network security group"); can attach to subnet **and/or** NIC (NIC rule evaluated last; both must allow).
- **Azure Load Balancer** = L4, **Application Gateway** = L7 (+ WAF), **Front Door** = global L7 CDN + WAF.
- **Virtual WAN / VNet Peering** = hub-and-spoke. Peering is **not transitive** — use UDRs + Firewall for chaining.
- **Azure Firewall** — managed stateful L3-L7 firewall (NAT + filtering).

#### Identity (Microsoft Entra ID)
- **Tenant** (directory) → one per org. **Subscriptions** hosted by a tenant.
- **Entra ID** manages users/groups/apps. **App Registrations** = service principal identities.
- **Managed Identity** (system-assigned or user-assigned) = Entra identity attached to Azure resources (VM, Function, AKS) — no secret to rotate.
- **Workload Identity Federation** = federated OIDC trust (GitHub Actions, AKS pods, external IdPs) → short-lived tokens instead of client secrets.
- **RBAC** at scope (Management Group → Subscription → RG → Resource); **Azure Policy** for compliance rules.

#### Storage
- **Storage Account** is the top-level container of **Blob / File / Queue / Table** services.
- **Access tiers** for blobs: Hot, Cool, Cold, Archive. Lifecycle management rules move data automatically.
- **Managed Disks**: Standard HDD/SSD, Premium SSD, Ultra, Premium v2 (gp3-like).
- **Azure Files** (SMB/NFS shares).
- Access via Storage Account **keys** (avoid), **SAS tokens** (scoped + time-limited), or **AAD (Entra) RBAC** (preferred).

#### AKS specifics
- Control plane managed (free tier available; paid for SLA).
- **System node pool** (runs CoreDNS, metrics-server) + **user node pools** (your workloads). Pool SKU change = replace, not resize.
- **Kubenet** vs **Azure CNI** networking — Azure CNI gives pods real VNet IPs (count subnet IPs).
- **Workload Identity** (default now) over the older Pod Identity.
- **Azure Load Balancer** backs `Service type=LoadBalancer`; **Application Gateway Ingress Controller (AGIC)** or **Approuting** for L7.

### 1.4 Azure DevOps — the quick map

```
Organization
  └── Project
        ├── Repos       (Git — like GitHub Repos)
        ├── Pipelines   (YAML in repo preferred over Classic UI)
        │     ├── Agents (Microsoft-hosted or self-hosted pool)
        │     ├── Variable Groups  (shared vars/secrets, link to Key Vault)
        │     ├── Service Connections (to Azure, AWS, GitHub, registries)
        │     └── Environments (Kubernetes/VM targets, approvals, checks)
        ├── Boards      (work items)
        ├── Test Plans
        └── Artifacts   (NuGet/npm/Maven/PyPI feeds)
```

- **YAML pipelines** live in the repo (`azure-pipelines.yml`), use `stages → jobs → steps` or `deployment` jobs targeting Environments.
- **Service connections** carry credentials — scope by project; prefer **Workload Identity Federation** (federated service connection) over client secret.
- **Environments** enable approvals, branch filters, business-hour windows, invoked REST checks — the same gate concept as GitHub Actions environments.

### 1.5 Must-Know AWS CLI

```bash
aws configure list                                 # which profile / creds
aws sts get-caller-identity                        # who am I right now?
aws ec2 describe-instances --filters Name=tag:Env,Values=prod \
   --query 'Reservations[].Instances[].{Id:InstanceId,IP:PrivateIpAddress,State:State.Name}'
aws ec2 describe-security-groups --group-ids sg-abc
aws s3 ls / cp / sync --sse AES256 --exclude '*.tmp'
aws s3api get-bucket-policy --bucket my-bucket
aws logs tail /aws/lambda/myfn --since 10m --follow
aws iam simulate-principal-policy --policy-source-arn arn:... --action-names s3:GetObject --resource-arns arn:aws:s3:::b/*
aws eks update-kubeconfig --name prod --region us-east-1
aws ssm start-session --target i-0123                 # SSH-less shell into EC2
aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventName,AttributeValue=DeleteBucket
```

### 1.6 Must-Know Azure CLI

```bash
az login --use-device-code                         # SSO-friendly
az account set --subscription "<sub-id>"
az account show
az group list -o table
az vm list -g rg-prod -o table
az aks get-credentials -g rg-prod -n aks-prod
az network nsg rule list -g rg --nsg-name nsg-web -o table
az keyvault secret show --vault-name kv-prod --name db-pw
az monitor activity-log list --start-time 2026-01-01 -g rg --max-events 50
az deployment group what-if -g rg -f main.bicep    # dry-run (like `terraform plan`)
```

---

## 2. Real-World Code Snippets

### 2.1 Least-privilege IAM policy with condition keys

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadFromApprovedPrefixOnly",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:::acme-reports",
        "arn:aws:s3:::acme-reports/prod/${aws:PrincipalTag/Team}/*"
      ],
      "Condition": {
        "StringEquals":     { "aws:ResourceAccount": "123456789012" },
        "StringEqualsIfExists": { "aws:PrincipalTag/Env": "prod" },
        "Bool":             { "aws:MultiFactorAuthPresent": "true" },
        "IpAddressIfExists":{ "aws:SourceIp": ["10.0.0.0/8", "203.0.113.0/24"] }
      }
    },
    {
      "Sid": "DenyUnlessTLS",
      "Effect": "Deny",
      "Action": "s3:*",
      "Resource": ["arn:aws:s3:::acme-reports", "arn:aws:s3:::acme-reports/*"],
      "Condition": { "Bool": { "aws:SecureTransport": "false" } }
    }
  ]
}
```

Why this is production-grade:
- Resource ARN uses `${aws:PrincipalTag/Team}` → ABAC: one policy, many teams.
- `aws:ResourceAccount` blocks accidental cross-account reads.
- `aws:MultiFactorAuthPresent` requires MFA for human sessions.
- Explicit `Deny` for non-TLS kills downgrade attacks regardless of overlapping allows.

### 2.2 IRSA — EKS pod → AWS permissions, no stored keys

```hcl
# 1) OIDC provider for the cluster (one per cluster)
data "aws_eks_cluster" "this" { name = "prod" }

resource "aws_iam_openid_connect_provider" "eks" {
  url             = data.aws_eks_cluster.this.identity[0].oidc[0].issuer
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = [data.tls_certificate.oidc.certificates[0].sha1_fingerprint]
}

# 2) Role scoped to a specific namespace + service account
data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals { type = "Federated", identifiers = [aws_iam_openid_connect_provider.eks.arn] }
    condition {
      test     = "StringEquals"
      variable = "${replace(aws_iam_openid_connect_provider.eks.url, "https://", "")}:sub"
      values   = ["system:serviceaccount:orders:api"]    # exactly this SA
    }
    condition {
      test     = "StringEquals"
      variable = "${replace(aws_iam_openid_connect_provider.eks.url, "https://", "")}:aud"
      values   = ["sts.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "api" {
  name               = "orders-api-irsa"
  assume_role_policy = data.aws_iam_policy_document.trust.json
}

resource "aws_iam_role_policy_attachment" "api_s3" {
  role       = aws_iam_role.api.name
  policy_arn = aws_iam_policy.read_reports.arn
}
```

Pod side:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api
  namespace: orders
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/orders-api-irsa
---
spec:
  serviceAccountName: api
  automountServiceAccountToken: true      # IRSA relies on the projected token
```

The SDK automatically exchanges the projected token at `AWS_WEB_IDENTITY_TOKEN_FILE` for STS credentials — short-lived, auto-rotated, no secret stored.

### 2.3 Cross-account S3 bucket policy

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOtherAccountRead",
      "Effect": "Allow",
      "Principal": { "AWS": "arn:aws:iam::222233334444:role/data-reader" },
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:::acme-reports",
        "arn:aws:s3:::acme-reports/exports/*"
      ],
      "Condition": {
        "StringEquals": { "aws:ResourceAccount": "123456789012" }
      }
    }
  ]
}
```

Cross-account access requires **both** sides to allow: bucket policy here, and the other account's IAM role must also grant `s3:GetObject`.

### 2.4 EKS managed node group (Terraform)

```hcl
resource "aws_eks_node_group" "default" {
  cluster_name    = aws_eks_cluster.prod.name
  node_group_name = "default"
  node_role_arn   = aws_iam_role.node.arn
  subnet_ids      = var.private_subnet_ids            # NEVER public subnets

  scaling_config { desired_size = 3, min_size = 3, max_size = 20 }
  update_config  { max_unavailable_percentage = 25 }

  instance_types = ["m6i.large", "m6a.large"]         # fallbacks for capacity
  capacity_type  = "ON_DEMAND"                         # or SPOT
  ami_type       = "AL2023_x86_64_STANDARD"
  disk_size      = 50

  labels = { workload = "general" }
  taints = []                                          # add for dedicated pools (GPU, etc.)

  lifecycle {
    create_before_destroy = true
    ignore_changes        = [scaling_config[0].desired_size]  # let Cluster Autoscaler own it
  }
}
```

### 2.5 AKS with Workload Identity (Bicep)

```bicep
param name string
param location string = resourceGroup().location
param vnetSubnetId string

resource aks 'Microsoft.ContainerService/managedClusters@2024-05-01' = {
  name: name
  location: location
  identity: { type: 'SystemAssigned' }
  sku: { name: 'Base', tier: 'Standard' }           // SLA-backed control plane
  properties: {
    dnsPrefix: name
    kubernetesVersion: '1.30'
    networkProfile: {
      networkPlugin: 'azure'                          // Azure CNI (routable pod IPs)
      networkPolicy: 'cilium'                         // enforcement + eBPF
      loadBalancerSku: 'standard'
    }
    agentPoolProfiles: [
      {
        name: 'system'
        count: 3
        mode: 'System'                                // runs CoreDNS, metrics-server
        vmSize: 'Standard_D4ds_v5'
        osType: 'Linux'
        availabilityZones: ['1','2','3']
        vnetSubnetID: vnetSubnetId
        enableAutoScaling: true
        minCount: 3
        maxCount: 5
      }
      {
        name: 'app'
        count: 3
        mode: 'User'
        vmSize: 'Standard_D8ds_v5'
        availabilityZones: ['1','2','3']
        vnetSubnetID: vnetSubnetId
        enableAutoScaling: true
        minCount: 3
        maxCount: 30
      }
    ]
    oidcIssuerProfile:     { enabled: true }          // required for Workload Identity
    securityProfile: {
      workloadIdentity:    { enabled: true }
      imageCleaner:        { enabled: true, intervalHours: 24 }
      defender:            { securityMonitoring: { enabled: true } }
    }
    apiServerAccessProfile: {
      enablePrivateCluster: true                      // API server private → bastion/jumpbox
      authorizedIPRanges: []
    }
    autoUpgradeProfile: { upgradeChannel: 'patch' }
  }
}
```

Pod binding to a user-assigned managed identity:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api
  namespace: orders
  annotations:
    azure.workload.identity/client-id: <uami-client-id>
---
spec:
  serviceAccountName: api
  # pods automatically get a projected token via the Workload Identity mutating webhook
```

Federation (`az identity federated-credential create`) binds the UAMI to `system:serviceaccount:orders:api` — AKS pods receive short-lived Entra tokens, exactly like IRSA.

### 2.6 Azure DevOps multi-stage YAML pipeline (with environment approvals + WIF)

`azure-pipelines.yml`:

```yaml
trigger:
  branches: { include: [ main ] }
pr:
  branches: { include: [ main ] }

variables:
  - group: common-prod                     # vault-backed variable group
  - name:  imageRepo
    value: acmeacrprod.azurecr.io/orders-api

stages:
# ------------------- CI -------------------
- stage: Build
  jobs:
    - job: ci
      pool: { vmImage: ubuntu-latest }
      steps:
        - checkout: self
          fetchDepth: 0                    # for release-notes / diffs

        - task: Cache@2                    # NPM cache keyed on lockfile
          inputs:
            key: 'npm | "$(Agent.OS)" | package-lock.json'
            path: ~/.npm
            restoreKeys: 'npm | "$(Agent.OS)"'

        - script: npm ci --no-audit --no-fund
        - script: npm test -- --ci

        - task: Docker@2                   # build via BuildKit
          inputs:
            containerRegistry: 'acr-prod-wif'   # WIF service connection (no secret)
            repository: '$(imageRepo)'
            command: buildAndPush
            tags: |
              $(Build.SourceVersion)
              latest
            buildArguments: |
              BUILDKIT_INLINE_CACHE=1

        - task: AzureCLI@2                 # Trivy image scan via Defender for Containers
          inputs:
            azureSubscription: 'az-prod-wif'
            scriptType: bash
            scriptLocation: inlineScript
            inlineScript: |
              trivy image --exit-code 1 --severity HIGH,CRITICAL \
                $(imageRepo):$(Build.SourceVersion)

# ------------------- Deploy Stage -------------------
- stage: DeployStage
  dependsOn: Build
  condition: succeeded()
  jobs:
    - deployment: stage
      pool: { vmImage: ubuntu-latest }
      environment: 'stage'                 # approvals/checks configured in Environment
      strategy:
        runOnce:
          deploy:
            steps:
              - task: AzureCLI@2
                inputs:
                  azureSubscription: 'az-stage-wif'
                  scriptType: bash
                  scriptLocation: inlineScript
                  inlineScript: |
                    az aks get-credentials -g rg-stage -n aks-stage --overwrite-existing
                    helm upgrade --install api ./chart \
                      -n orders --create-namespace \
                      --set image.repository=$(imageRepo) \
                      --set image.tag=$(Build.SourceVersion) \
                      --atomic --wait --timeout 5m

# ------------------- Deploy Prod with approval -------------------
- stage: DeployProd
  dependsOn: DeployStage
  condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
  jobs:
    - deployment: prod
      pool: { vmImage: ubuntu-latest }
      environment: 'prod'                  # has 2-reviewer approval + business-hour check
      strategy:
        canary:
          increments: [10, 50, 100]
          preDeploy:
            steps: [ { script: echo "starting canary" } ]
          deploy:
            steps:
              - task: AzureCLI@2
                inputs:
                  azureSubscription: 'az-prod-wif'
                  scriptType: bash
                  scriptLocation: inlineScript
                  inlineScript: |
                    az aks get-credentials -g rg-prod -n aks-prod --overwrite-existing
                    kubectl -n orders set image deploy/api \
                      api=$(imageRepo):$(Build.SourceVersion)
                    kubectl -n orders rollout status deploy/api --timeout=10m
          postRouteTraffic:
            steps:
              - script: ./scripts/smoke.sh https://api.acme.com
          on:
            failure:
              steps:
                - script: kubectl -n orders rollout undo deploy/api
                - script: ./scripts/notify.sh "Prod canary failed – rolled back"
```

Production notes:
- **WIF service connections** (`az-prod-wif`, `acr-prod-wif`): federated OIDC to Entra ID — no client secret stored in Azure DevOps.
- **Environments** encapsulate approvals; different approver groups per env.
- **Variable groups** backed by **Key Vault** — secrets fetched at pipeline time, not stored in YAML.
- **Canary strategy** block is first-class in Azure DevOps YAML.
- **Rollback on failure** via `rollout undo`.

---

## 3. Tiered Scenario-Based Interview Q&A

### Basic — Foundational (20 Questions)

**Q1. What is a VPC (AWS) / VNet (Azure)?**
An isolated private IP network inside a cloud account, subdivided into subnets. Resources with ENIs/NICs attach to subnets.

**Q2. What is a subnet?**
A CIDR partition of a VPC/VNet bound to a single AZ (AWS) or zone/region (Azure). Public subnets have a default route to the IGW; private subnets route via NAT.

**Q3. What is the difference between a Security Group and a NACL in AWS?**
SG is **stateful** (return traffic auto-allowed), attached to the ENI, allow-only. NACL is **stateless** (must allow both directions), attached to the subnet, allow + deny, evaluated by rule number.

**Q4. What is IAM?**
AWS Identity & Access Management — Users, Groups, Roles, Policies that control who can call which API on which resource under which conditions.

**Q5. What is an IAM role vs IAM user?**
A user is a long-lived identity with credentials. A role is an identity assumed via STS, returning **short-lived** credentials. Services and workloads should use roles.

**Q6. What is S3?**
AWS object storage — flat namespace of buckets containing objects, 11 nines durability, versioning, lifecycle, replication.

**Q7. What is an AWS Availability Zone (AZ)?**
A physically isolated datacenter (or small cluster) within a region. Design for multi-AZ to survive a single-AZ failure.

**Q8. What is Lambda / Azure Functions?**
Serverless compute — run code in response to events (HTTP, queue, cron) without managing servers. Billed per invocation + duration.

**Q9. What is CloudTrail / Activity Log?**
Audit record of control-plane API calls — who did what, when, from where. Essential for security and compliance.

**Q10. What is Route 53 / Azure DNS?**
Managed authoritative DNS. Route 53 also does health-checked failover, weighted, latency-based, and geoproximity routing.

**Q11. What is Microsoft Entra ID (formerly AAD)?**
Azure's identity service — users, groups, apps, conditional access. Equivalent to IAM Identity Center (SSO) on AWS.

**Q12. What is Azure Resource Group?**
A logical grouping of Azure resources sharing lifecycle and permissions. Every Azure resource belongs to exactly one RG.

**Q13. What is a Managed Identity in Azure?**
An Entra identity attached to an Azure resource (VM, Function, AKS). The resource gets tokens automatically — no secret to manage. System-assigned (per resource, auto-deleted) or user-assigned (standalone, reusable).

**Q14. What is a Storage Account in Azure?**
Top-level namespace holding Blob/File/Queue/Table services. Access via keys, SAS tokens, or RBAC — prefer RBAC.

**Q15. What's the difference between Azure Pipelines and GitHub Actions?**
Both are YAML pipeline systems. Azure Pipelines runs in Azure DevOps (strong integration with Boards/Repos/Artifacts), GitHub Actions runs in GitHub. The same team owns both — overlapping, but Azure Pipelines has more enterprise-release features (deployment groups, environments with ServiceNow integration).

**Q16. What is an Azure DevOps Service Connection?**
A stored credential (or federated identity) that pipelines use to authenticate to Azure/AWS/registries/GitHub. Scope to the project; prefer Workload Identity Federation over secret-based.

**Q17. What is an EKS cluster?**
AWS-managed Kubernetes control plane; you add node groups (EC2/Fargate) for compute.

**Q18. What is AKS?**
Azure Kubernetes Service — managed K8s control plane with your choice of system/user node pools.

**Q19. What is a NAT Gateway?**
A managed service that lets instances in **private subnets** reach the internet for outbound only. One per AZ for HA.

**Q20. What is CloudFront / Azure Front Door?**
Global CDN + WAF — caches content at edge POPs close to users, terminates TLS, applies rate limiting and security rules.

---

### Intermediate — Implementation, Security & Optimization (20 Questions)

**Q1. How does IAM policy evaluation work when SCPs, Permissions Boundaries, and identity policies are all present?**
A request is allowed only if **all** of these allow it and none deny: SCP (org level), Resource policy, Identity policy, Session policy, Permissions Boundary. Explicit **Deny** anywhere wins. Implicit deny is the default when no policy allows.

**Q2. What is IRSA and why use it over instance profiles?**
IAM Roles for Service Accounts — each pod's ServiceAccount is annotated with a role ARN; the pod exchanges an OIDC-projected token for STS credentials. Replaces the old "attach broad permissions to the node and every pod inherits them" pattern — per-pod least privilege.

**Q3. Difference between a VPC Interface Endpoint and Gateway Endpoint?**
Gateway endpoints are free, only for S3 and DynamoDB, added to route tables. Interface endpoints are ENIs in your subnets reaching any PrivateLink-enabled service — pay per hour + per GB. Both keep traffic off the public internet.

**Q4. What's the difference between an ALB and a Target Group `IP` vs `instance` target type?**
`instance` routes to EC2 instance IDs → traffic hops through `kube-proxy` on nodes. `ip` targets register pod/ENI IPs directly → one fewer hop, lower latency, preserves client IP for ALB-to-pod traffic in EKS. AWS LB Controller defaults to `ip` for pod targets.

**Q5. When do you use ECS vs EKS?**
ECS for teams without K8s expertise and all-AWS shops — simpler, cheaper, tight AWS integration (Fargate, IAM, CloudWatch). EKS for portability (standard K8s), vast ecosystem, teams already investing in K8s elsewhere.

**Q6. What is Karpenter and why would you pick it over Cluster Autoscaler?**
Karpenter provisions nodes directly from EC2 (not via ASGs) based on pending pod requirements. Faster scale-up (<60s), bin-packs across instance types/sizes/spot, consolidates underused nodes. CA is still fine when you must standardize via ASGs.

**Q7. How do you keep a private EKS cluster but still deploy to it from CI?**
Options: (a) self-hosted runner in the VPC; (b) GitHub Actions runner over **SSM Session Manager** to a bastion that has `kubectl` access; (c) temporarily allow-list CI egress IPs on the API server (poor hygiene); (d) use **EKS Access Entries** + public API server with restricted auth; (e) AWS CodeBuild with VPC configuration.

**Q8. How do you cost-optimize an AWS account?**
- **Savings Plans / Reserved Instances** for steady baseline.
- **Spot** for stateless workloads.
- **Graviton** (Arm) — ~20% cheaper per vCPU.
- **Right-size** via Compute Optimizer / VPA recommender.
- Delete idle Load Balancers, unattached EBS, orphaned snapshots.
- S3: lifecycle to IA/Glacier for cold data; Intelligent-Tiering.
- VPC endpoints to cut NAT GW data processing.
- Tag discipline + Cost Explorer dashboards by team/env.

**Q9. How do you cost-optimize an Azure subscription?**
- **Reservations / Savings Plans** on compute.
- **Spot VMs/Scale Sets** for interruptible work.
- **B-series** burstable VMs for low-CPU workloads.
- Downsize over-provisioned SQL/AKS pools.
- Lifecycle blobs → Cool/Cold/Archive.
- Delete unattached disks (`PremiumSSD` with no owner is a top waste).
- Azure Hybrid Benefit for Windows Server/SQL licenses.
- Cost Management + Budgets with tag-based allocation.

**Q10. How do you federate GitHub Actions to AWS without a long-lived access key?**
Create an IAM OIDC provider for `token.actions.githubusercontent.com`, create a role with a trust policy restricting `sub` to specific `repo:owner/repo:ref` or `:environment:prod`. Workflow uses `aws-actions/configure-aws-credentials@v4` with `role-to-assume`. Short-lived STS creds per job.

**Q11. How do you federate GitHub Actions / Azure DevOps to Azure?**
Create an **App Registration** (or **User-Assigned Managed Identity**) with a **federated credential** pointing to the GitHub repo/branch (or ADO organization + service connection). Assign RBAC roles on the target scope. Pipelines authenticate via the federated service connection — no client secret.

**Q12. What is an AWS Transit Gateway and when to prefer it over VPC peering?**
TGW is a regional router that connects many VPCs + VPNs + Direct Connect. Peering is 1:1 and non-transitive (A↔B, B↔C doesn't mean A↔C). TGW scales to hundreds of attachments with centralized routing — use it for hub-and-spoke designs. Trade-off: cost per attachment + per GB.

**Q13. What's the difference between an Application Gateway and Front Door in Azure?**
App Gateway is **regional** L7 LB + WAF (one per region). Front Door is **global** L7 CDN + WAF (anycast, edge POPs). Pattern: Front Door for global ingress → App Gateway/AKS in region → backends.

**Q14. How do you implement multi-region active/passive in AWS?**
- Data: RDS cross-region read replica or Aurora Global Database (sub-second replication); DynamoDB global tables; S3 cross-region replication.
- Traffic: Route 53 health-checked failover records pointed at regional ALBs.
- Compute: pre-provisioned ASG at minimum capacity in standby region; Terraform/IaC for recreation.
- Secrets/config: replicated (Secrets Manager replica secrets).
- Playbooks tested quarterly (game day).

**Q15. How do you implement multi-region in Azure?**
- Data: Cosmos DB multi-region writes, SQL auto-failover groups, Storage GRS/RA-GRS, Key Vault with geo-redundant backups.
- Traffic: Front Door with priority or weighted routing; Traffic Manager for non-HTTP.
- Compute: paired-region VMSS/AKS; Bicep/Terraform ready to deploy standby.

**Q16. Difference between EKS "aws-auth" and "Access Entries"?**
`aws-auth` ConfigMap historically mapped IAM principals to K8s users/groups — editable by anyone with K8s cluster-admin, no audit trail. **Access Entries** are an EKS API — managed with IAM, auditable in CloudTrail, support typed policies (`AmazonEKSAdminPolicy`). Migrate new clusters to Access Entries.

**Q17. How do you lock down an Azure Storage Account?**
- Disable key access (`allowSharedKeyAccess: false`) and use AAD/RBAC.
- Firewall rules: allow only specific VNet subnets or IPs.
- **Private Endpoint** + disable public network access entirely.
- Enforce minimum TLS 1.2.
- Enable soft delete, versioning, immutable storage for compliance.
- Diagnostic logs → Log Analytics.

**Q18. How are secrets injected into an Azure DevOps pipeline?**
- **Variable Group linked to Key Vault**: secrets pulled at runtime, masked in logs, scoped to the pipeline/project.
- Mark variable as **secret** in the UI (one-way, not visible after save).
- Use **WIF service connection** to access any Azure resource without storing a secret at all.
- Never pass secrets as job inputs in logs; prefer env var injection (`env:` block) so they don't appear in command-line echoes.

**Q19. What's the right way to do blue/green or canary on AWS compute?**
- **Lambda**: aliases + `Canary10Percent5Minutes` deployment preferences, CodeDeploy auto-rollback on CloudWatch alarm.
- **ECS**: CodeDeploy blue/green with two task sets, ALB listener shift.
- **EKS**: Argo Rollouts / Flagger with ALB target group weighting.
- **EC2 ASG**: launch template version + instance refresh with `MinHealthyPercentage`.

**Q20. What's the right way to monitor "my cluster is healthy"?**
- Control plane: apiserver latency/errors (managed by cloud but exposed), etcd (self-managed clusters only), `kube-controller-manager` queue depth.
- Nodes: `kubelet` up, `NodeReady`, `KubeletTooManyPods`, disk/memory pressure, PLEG errors.
- Workloads: pod restarts, OOMKills, pending pods, deployment rollout stalls.
- Business-level SLIs on top (error rate, latency per service).
- Alerts should map to **symptoms users feel**, not every metric.

---

### Advanced — Troubleshooting & Architecture (20 Questions)

**Q1. Your EKS pods can resolve DNS externally but fail on internal `*.svc.cluster.local` intermittently. Root cause flow.**
1. `kubectl -n kube-system get pods -l k8s-app=kube-dns` — CoreDNS healthy, correct replicas?
2. `kubectl -n kube-system logs deploy/coredns` — any `SERVFAIL`, upstream errors?
3. `kubectl exec -ti <pod> -- cat /etc/resolv.conf` — nameserver `10.96.0.10`? `ndots: 5` may explain excessive search-domain lookups.
4. Check node-level conntrack: `cat /proc/sys/net/netfilter/nf_conntrack_count` vs `_max` — table full = drops.
5. Deploy **NodeLocal DNSCache** DaemonSet to eliminate inter-node hops and cache per node.
6. Verify VPC CNI pod ENI addresses are in subnets whose NACLs allow CoreDNS ClusterIP (common after custom NACLs).

**Q2. A cross-account `AssumeRole` is denied with `AccessDenied` — walk through the eight things to check.**
1. Target role's **trust policy** lists the caller's account/role ARN.
2. Caller's **identity policy** allows `sts:AssumeRole` on the target role ARN.
3. **SCPs** on either org don't deny the action.
4. **Permissions Boundary** on the caller permits `sts:AssumeRole`.
5. **Role path/name** mismatch (ARN exact match).
6. **ExternalID** required by trust policy but not supplied.
7. **MFA required** by trust policy but session has no MFA.
8. Region/endpoint — regional STS endpoint restricted by VPC endpoint policies.

**Q3. Your Lambda cold starts spiked from 200 ms to 3 s after a code update. Likely causes?**
- Larger deployment package or new heavy dependency (AWS SDK v2 → v3 tree-shake missed).
- Added VPC configuration (Lambda in VPC used to be slow; Hyperplane fixed most, but ENI init still costs on new accounts/subnets).
- Larger container image (image-based Lambdas pull from ECR; cold start proportional to image size).
Fix: provisioned concurrency for critical paths, layer pre-warming, smaller image, Lambda SnapStart (for Java), reduce init-time imports.

**Q4. CloudFront is returning stale content after a deploy. Options to fix?**
- **Invalidation** (`aws cloudfront create-invalidation --paths '/*'`) — incurs cost at scale; slow for large keyspaces.
- **Versioned asset filenames** (`app.abc123.js`) + long cache TTLs — the industry-standard pattern; new deploy = new URL, old cached copies simply age out.
- **Origin shield** + cache-key-including headers for dynamic content.
- Set `Cache-Control: no-store` on HTML entrypoints (small, few), long cache on hashed assets.

**Q5. Azure AKS node pool stuck in "Updating" for hours. Debug.**
- `az aks show -g rg -n aks` — current provisioningState and failure message.
- Node pool template change (VM size change) triggers **reimage/replace**, not a resize — can be slow if PDBs block drain.
- Pod Disruption Budgets preventing drain → `kubectl get pdb -A`. Temporarily increase `maxUnavailable` or scale PDB-protected deployments up so PDB is satisfiable.
- Underlying node provisioning quota exceeded in the region — check `az vm list-usage`.
- Open Azure support ticket with correlation ID if infrastructure-side.

**Q6. Design a hub-and-spoke AWS network for 50 accounts with centralized egress and inspection.**
- Organizations with OUs by env; CloudFormation StackSets or Terraform per account for baseline (VPC, SG, logging).
- **Shared Services VPC** with **Transit Gateway**; each workload VPC attaches to TGW.
- Centralized **egress VPC**: NAT GW + Network Firewall / inspection appliance. Workload VPCs route `0.0.0.0/0` via TGW to egress VPC.
- Centralized **ingress VPC**: ALBs/NLBs with Route 53 private hosted zones.
- **Resolver endpoints** in shared VPC for hybrid DNS; **Route 53 Resolver rules** shared via RAM.
- CloudTrail org trail → central logging account; AWS Config aggregator.
- IAM: Identity Center (SSO) → permission sets → accounts.

**Q7. Equivalent hub-and-spoke in Azure.**
- Management Group hierarchy; policies at MG level (allowed locations, required tags).
- **Hub VNet** with **Azure Firewall** (or NVAs) + VPN/ExpressRoute gateway + Bastion.
- Spoke VNets peered to hub; UDRs point `0.0.0.0/0` at firewall private IP.
- **Private DNS Zones** linked to all spokes for Private Endpoint resolution.
- Centralized Log Analytics workspace; diagnostic settings pushed via Azure Policy `DeployIfNotExists`.
- Entra PIM for just-in-time privileged access.
- Landing Zones (Azure Landing Zone / CAF Enterprise-Scale) encode this pattern.

**Q8. An AWS Load Balancer Controller fails to create an ALB for an Ingress. Checklist.**
1. Controller pod logs: `kubectl -n kube-system logs deploy/aws-load-balancer-controller`.
2. IRSA role has the required policies (`elasticloadbalancing:*`, `ec2:Describe*`, `wafv2:Associate*` etc. — use AWS's reference policy).
3. Subnets tagged correctly: public → `kubernetes.io/role/elb=1`, private → `kubernetes.io/role/internal-elb=1`.
4. ALB subnets in ≥ 2 AZs.
5. `IngressClassName: alb` set.
6. Account's ELB quota not exhausted.
7. If internal-facing, `alb.ingress.kubernetes.io/scheme: internal` annotation present.

**Q9. Azure AKS pod can't reach an Azure SQL private endpoint. Debug.**
- Pod → DNS: does `server.privatelink.database.windows.net` resolve to a private IP?
  - AKS must use a VNet linked to the **Private DNS Zone** for SQL (`privatelink.database.windows.net`).
- Route from AKS subnet to private endpoint subnet via peering?
- NSG on PE subnet allows TCP/1433 from AKS subnet CIDR?
- SQL server firewall "Deny public network access" ON and no VNet rule for AKS subnet? (Private endpoints bypass firewall; still verify.)
- `kubectl exec -ti <pod> -- nslookup` and `nc -zv server... 1433` to isolate DNS vs reachability.

**Q10. Design IAM for 500 developers across 20 AWS accounts.**
- **IAM Identity Center (SSO)** with upstream IdP (Okta/Entra). SCIM for user lifecycle.
- **Permission Sets** per persona (DevRead, DevDeploy, PlatformAdmin); map to AD/Entra groups.
- Assign permission sets to accounts → short-lived STS creds in CLI (`aws sso login`).
- SCPs enforce guardrails per OU: deny root usage, deny certain regions, require encryption, deny disabling CloudTrail.
- Break-glass IAM user per account with hardware MFA, credentials in a sealed vault.
- Access reviews quarterly; CloudTrail → Athena queries for unused permissions → policy tightening.

**Q11. Equivalent identity architecture in Entra ID across many Azure subscriptions.**
- **Entra ID tenant** with groups synced from HRIS; Conditional Access (MFA, device compliance, named locations).
- **Entra PIM** for role eligibility → just-in-time activation with approval + ticket.
- **RBAC** assignments at Management Group scope for consistency; avoid direct user assignments.
- **Azure Policy** at MG scope: allowed resource types, required tags, enforced TLS versions.
- **Privileged Access Workstation (PAW)** for admins.
- Access reviews via Identity Governance.

**Q12. An AWS Spot interruption killed your critical job mid-run. How do you redesign?**
- **Spot where it's cheap and OK to restart**: stateless workers, batch jobs with checkpointing, dev environments.
- Handle **spot interruption notice** (2-minute warning via instance metadata): drain gracefully, requeue work.
- **Mixed-instance** ASG or **Karpenter** with Spot + On-Demand fallback via `capacity-optimized-prioritized`.
- Critical path never on pure Spot — use On-Demand or Savings Plans with Spot for burst.
- For EKS: pod disruption budgets + node termination handler DaemonSet (AWS Node Termination Handler / Karpenter's native handling).

**Q13. An AKS cluster upgrade failed and left the control plane on a newer version than nodes. Impact and fix.**
Pods still run; scheduling continues. Impact: new API features unavailable to kubelet, potential compatibility drift (K8s supports N-2 node skew).
Fix:
- Re-run `az aks upgrade --control-plane-only` succeeded; now upgrade node pools individually: `az aks nodepool upgrade --cluster-name ... --name system`.
- If a pool fails: cordon old pool, create a new pool at new version, migrate workloads (drain), delete old pool — the "surge replace" pattern.
- Review PDBs; drain respects them and will stall if PDBs are too strict.

**Q14. You need to safely allow a partner account to read specific S3 objects. Design.**
- Dedicated bucket + prefix per partner (blast-radius isolation).
- Bucket policy grants `s3:GetObject` to the **partner's role ARN** with `Condition: aws:PrincipalOrgID` (if they're in an AWS Organization), **`aws:SourceVpce`** if via PrivateLink, or `aws:SourceIp` for restricted egress.
- Partner role must have matching `s3:GetObject` allow.
- SSE-KMS CMK shared via key policy for cryptographic auditability.
- Access Logs + S3 Object Lock if objects are immutable (compliance).
- Pre-signed URLs if the partner is a human user, not an app.

**Q15. Azure DevOps YAML pipelines are becoming unmaintainable. What are the reuse primitives?**
- **Templates** (`- template: build.yml`): parameterize entire jobs/stages; stored in the same or a cross-repo location (`resources.repositories`).
- **Extends templates** (`extends:`) for standardized pipeline shells with approval gates baked in — security teams can enforce them with branch policies.
- **Steps templates** for atomic reusable actions (login, deploy, notify).
- **Variable groups** (library) centralize config; link to Key Vault for secrets.
- Keep per-service pipelines thin: call a central shell template.

**Q16. An AWS Config rule fires: `encrypted-volumes` noncompliant. Root cause flow and remediation.**
Someone created an EBS volume without encryption. Fix:
- **Account-level** `ec2 enable-ebs-encryption-by-default` (one-time, per region) — all new volumes encrypted with default CMK.
- For existing volumes: snapshot → copy snapshot with `--encrypted` → create new volume from encrypted snapshot → swap at next maintenance window (requires stop for root volumes).
- SCP to deny `ec2:CreateVolume` without `aws:RequestTag/Encryption` — stronger guardrail.
- AWS Config auto-remediation runs SSM document to tag and alert.

**Q17. Azure VM behind an internal Standard LB is unreachable. Debug.**
- LB health probes passing? `az network lb probe show`. Probe port must be listening on the VM and in its NSG.
- **Standard LB requires explicit outbound rules** — if NAT/outbound not configured, VM can't call out (e.g., to pull packages). Attach Outbound Rules or use Azure NAT Gateway.
- VM NIC in the same VNet as LB? (Standard LB can only front same-VNet backends; cross-VNet needs Global LB or Peering + special configs.)
- NSG on VM NIC allows traffic from LB probe source (`AzureLoadBalancer` service tag).
- Internal LB can only be reached from within the VNet or peered networks — not public internet.

**Q18. Design an audit-ready deploy trail from code to prod in AWS + Azure.**
- Git commits signed (GPG/sigstore).
- CI pipeline logs retained, link each deployment to commit SHA + approver identity.
- Artifact repository with immutable tags + SBOM + cosign signatures.
- AWS: CloudTrail org trail → central S3 → Athena/OpenSearch; Config snapshots; IAM Access Analyzer; GuardDuty alerts.
- Azure: Activity Log + Resource Logs → central Log Analytics; Defender for Cloud; Microsoft Sentinel for SIEM.
- Policy-as-code (SCP/Azure Policy, OPA/Kyverno in K8s) blocks non-compliant deploys.
- Change tickets (Jira/ServiceNow) linked to pipelines via API; no change without a ticket for prod.

**Q19. An IAM policy using `Resource: "*"` on a role used by prod Lambda functions is flagged. How do you refactor safely?**
- IAM Access Analyzer "Policy generation" produces a least-privilege policy from CloudTrail usage over 30–90 days.
- Replace `*` with explicit resource ARNs; add `Condition` on `aws:ResourceTag` to further scope.
- Test in a canary function with the tightened policy; monitor for `AccessDenied` in CloudTrail; iterate.
- Deploy via CI with a dry-run `aws iam simulate-principal-policy` step validating the function's expected API calls still succeed.

**Q20. Post-mortem: an IAM policy change broke production for 40 minutes. Controls to prevent recurrence.**
- IAM changes gated by PR review with two approvers; CI runs `aws iam simulate-principal-policy` for critical actions in prod.
- Canary IAM changes via test accounts first.
- `iam:PassRole` restricted by resource; permissions boundaries enforced on all workload roles.
- Rollback runbook with pre-approved IAM policy revert SOP.
- Change freeze windows during peak hours; prod IAM changes require a ticket.
- Centralized alerts on IAM policy changes (EventBridge → PagerDuty); any unapproved change is a Sev-2 investigation.

---

**End of Module 6.** Reply **"Next"** to continue with Module 7 — GitOps (ArgoCD with EKS & AKS).
