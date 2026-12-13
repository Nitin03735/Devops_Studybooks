# Module 5 — Infrastructure as Code & Config Management (Terraform & Ansible)

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Structure: Fast-Track Runbook → Real-World Code Snippets → Tiered Scenario-Based Q&A.

---

## Table of Contents

1. [Fast-Track Runbook](#1-fast-track-runbook-cheat-sheet)
   - Terraform: providers, resources, state, modules, workspaces, drift, lifecycle
   - Terraform vs Terragrunt vs OpenTofu
   - Ansible: inventory, playbooks, roles, handlers, Jinja2, Vault
   - When to use IaC vs CM (and how they combine)
2. [Real-World Code Snippets](#2-real-world-code-snippets)
   - S3 + DynamoDB remote backend (with lock)
   - Production Terraform module (VPC with sensible defaults)
   - Root module calling the VPC module across environments
   - Terraform CI pipeline (fmt → validate → tflint → tfsec → plan → apply)
   - Ansible role layout + hardening playbook
   - AWS dynamic inventory (`aws_ec2` plugin)
   - Vault-protected secrets + templated config
3. [Tiered Scenario-Based Q&A](#3-tiered-scenario-based-interview-qa) (20 / 20 / 20)

---

## 1. Fast-Track Runbook (Cheat Sheet)

### 1.1 Terraform in 60 seconds

```
HCL (.tf files) → terraform init (downloads providers + backend)
                → terraform plan (reads state + queries cloud → diff)
                → terraform apply (converges reality to desired)
                → terraform state (source of truth, stored remotely)
```

- **Provider** — plugin that talks to a cloud/API (`aws`, `azurerm`, `kubernetes`, `helm`, `github`).
- **Resource** — a managed object (`aws_instance.web`).
- **Data source** — a **read-only** lookup (`data "aws_ami" "al2023"`).
- **Variable / Output** — inputs / return values of modules.
- **Locals** — computed values, DRY expressions.
- **Expressions** — `for`, `for_each`, `count`, splat (`aws_instance.web[*].id`), `try`, `coalesce`, `templatefile`.

### 1.2 State — the most important concept

- State maps your HCL to real-world object IDs. Lose state → Terraform "forgets" what it owns.
- **ALWAYS use a remote backend** with locking:
  - **AWS**: S3 bucket (versioned + encrypted + bucket policy) + DynamoDB table (lock).
  - **Azure**: Storage Account + blob lease for lock.
  - **GCS**: bucket with object versioning (native locking).
  - **Terraform Cloud / HCP** or **Spacelift** / **env0** — hosted, safer, with RBAC and policy-as-code.
- `terraform.tfstate` can contain **secrets in plaintext** (RDS password, private keys). Never commit; bucket must be encrypted + versioned; access limited by IAM.
- **Locking** prevents concurrent `apply` from corrupting state. S3 natively (via conditional writes) in newer TF, DynamoDB historically.

### 1.3 Modules

- **Root module** = the directory you `terraform apply` in.
- **Child module** = reusable block (`module "vpc" { source = "..." }`).
- Sources: local path, Git (`source = "git::...//modules/vpc?ref=v1.4.0"`), registry (`terraform-aws-modules/vpc/aws`).
- **Always pin a version** (`version = "~> 5.1"` or a git tag). Never `?ref=main`.
- Keep modules small (10–20 resources), opinionated, and composed from the outside (dependency injection via variables/outputs).

### 1.4 Workspaces vs Directories

- **Workspaces** (`terraform workspace new prod`) share the same backend path, differentiated by `terraform.workspace`. Simple, same code → different envs. Risk: easy to apply to the wrong env; same backend path = same blast radius.
- **Directories per environment** (`envs/dev`, `envs/stage`, `envs/prod` each with its own backend) — stricter isolation, separate state files, separate credentials. **Preferred for prod**.

### 1.5 Drift Detection

- Drift = reality diverges from state (someone clicked in the console, auto-scaling, lifecycle hooks).
- Detect with `terraform plan -refresh-only` (updates state from real world without changes) or `terraform plan` (shows diff).
- CI: run `plan` on a schedule; alert if plan is non-empty; auto-open PR with the changes or auto-revert if policy demands immutability.

### 1.6 Lifecycle and Rescue Commands

```hcl
resource "aws_rds_cluster" "db" {
  # ...
  lifecycle {
    prevent_destroy       = true         # block `apply` / `destroy` from removing it
    create_before_destroy = true         # new resource up before old down (zero-downtime)
    ignore_changes        = [ password ] # ignore drift on specific attributes
    replace_triggered_by  = [ aws_kms_key.app.id ]
  }
}
```

```bash
# plan / apply
terraform init -upgrade -backend-config=bucket=my-tfstate
terraform plan -out=tfplan -var-file=envs/prod.tfvars
terraform apply tfplan                    # ONLY apply the exact plan you reviewed
terraform apply -auto-approve             # avoid in prod; require review

# state ops (use with care; always backup state first)
terraform state list
terraform state show aws_s3_bucket.logs
terraform state mv module.old.aws_s3_bucket.x module.new.aws_s3_bucket.x
terraform state rm aws_s3_bucket.gone     # drop from state (resource remains in cloud!)
terraform import aws_s3_bucket.logs my-logs-bucket    # adopt existing resource

# modern refactors (prefer over state mv)
moved   { from = aws_s3_bucket.x        to = module.logging.aws_s3_bucket.x }
removed { from = aws_iam_role.legacy    lifecycle { destroy = false } }    # delete from state w/o destroying

# workspaces
terraform workspace list / new / select / delete

# validate / clean
terraform fmt -recursive
terraform validate
terraform providers lock -platform=linux_amd64 -platform=darwin_arm64
terraform force-unlock <LOCK_ID>          # break a stuck lock (last resort)
```

### 1.7 Terraform vs Terragrunt vs OpenTofu

- **Terragrunt** — wrapper that eliminates backend boilerplate, enables DRY env hierarchies, and runs multiple modules in a dependency graph. Useful at scale.
- **OpenTofu** — open-source fork of Terraform (post BSL license change). Drop-in CLI replacement (`tofu init/plan/apply`). Many orgs are migrating to avoid vendor lock-in.

### 1.8 Ansible in 60 seconds

```
Inventory (hosts, groups, vars) → Playbook (YAML, list of plays)
    → Play (hosts: + tasks:)
         → Task (uses a Module, e.g., apt, copy, template, service)
         → Handler (triggered by `notify`, runs once at end of play)
```

- **Agentless**: pushes over SSH (Linux) or WinRM (Windows). No agent to patch.
- **Idempotent modules** — same play twice = same end state, no double-apply.
- **Facts** — gathered automatically per host (`ansible_distribution`, `ansible_memtotal_mb`).
- **Jinja2 templates** — dynamic config files (`template:`) and inline expressions (`{{ var }}`).
- **Roles** = reusable units (`roles/<name>/tasks|handlers|templates|vars|defaults|meta`).
- **Vault** — encrypts sensitive files (`ansible-vault encrypt vars/secret.yml`), unlocked with a password or script.

### 1.9 Inventory — static vs dynamic

- **Static**: INI/YAML file listing hosts. Fine for small fleets, bastion-managed infra.
- **Dynamic**: plugins that query a source of truth (AWS EC2, Azure RM, GCP, Nautobot, NetBox). Hosts are grouped automatically by tags/regions.

```ini
# inventory/hosts.ini
[web]
web01 ansible_host=10.0.1.10
web02 ansible_host=10.0.1.11

[web:vars]
ansible_user=deploy
ansible_ssh_private_key_file=~/.ssh/id_ed25519
```

### 1.10 Must-Know Ansible CLI

```bash
ansible -i inv all -m ping                       # connectivity
ansible -i inv web -m setup                      # dump facts
ansible-inventory -i inv --graph                 # verify groups
ansible-playbook -i inv site.yml --check --diff  # dry-run + show diffs
ansible-playbook -i inv site.yml --tags patching --limit prod
ansible-playbook -i inv site.yml --start-at-task "install nginx"
ansible-vault encrypt vars/secret.yml
ansible-vault view vars/secret.yml
ansible-lint playbooks/ roles/                   # linting; run in CI
molecule test -s default                         # role-level tests in containers/VMs
```

### 1.11 When to use Terraform vs Ansible (and how to combine)

| Need | Pick | Why |
|---|---|---|
| Provision cloud resources (VPC, VMs, DB) | **Terraform** | Declarative, state-tracked, cloud-native |
| Install packages, configure OS/app on existing hosts | **Ansible** | Imperative-style tasks over SSH, handlers |
| Immutable images (AMI, container) | **Packer** + Ansible provisioner | Build once, ship immutable |
| Kubernetes resources | **Terraform** (helm/kubernetes providers) **or** Argo CD GitOps | Consistent apply/drift |

Typical pattern: **Terraform** builds infra → outputs feed **Ansible dynamic inventory** → Ansible configures hosts → Packer bakes AMIs for immutable fleets.

---

## 2. Real-World Code Snippets

### 2.1 S3 + DynamoDB remote backend (per environment)

```hcl
# backend.tf
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.50" }
  }
  backend "s3" {
    bucket         = "acme-tfstate-prod"            # versioned + SSE-KMS
    key            = "network/vpc/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "acme-tf-locks"                 # lock table
    encrypt        = true
    kms_key_id     = "alias/tfstate"
  }
}

provider "aws" {
  region = "us-east-1"
  default_tags {
    tags = {
      Env        = "prod"
      ManagedBy  = "terraform"
      Owner      = "platform"
      CostCenter = "cc-1234"
    }
  }
}
```

Bootstrap once (chicken-and-egg): create the bucket + table via a separate `bootstrap/` dir with local state, then **turn on versioning and MFA delete** on the bucket and lock it down with a bucket policy allowing only the TF role. IAM policy for the backend should grant `s3:GetObject,PutObject,DeleteObject` on the state key and `dynamodb:GetItem,PutItem,DeleteItem` on the lock table — nothing more.

### 2.2 Production Terraform module — VPC with sensible defaults

`modules/vpc/variables.tf`:

```hcl
variable "name"       { type = string }
variable "cidr"       { type = string }
variable "az_count"   { type = number  default = 3 }
variable "enable_nat" { type = bool    default = true }
variable "single_nat" { type = bool    default = false }    # dev: save money
variable "tags"       { type = map(string) default = {} }

locals {
  azs             = slice(data.aws_availability_zones.available.names, 0, var.az_count)
  public_subnets  = [ for i in range(var.az_count) : cidrsubnet(var.cidr, 4, i) ]
  private_subnets = [ for i in range(var.az_count) : cidrsubnet(var.cidr, 4, i + 8) ]
}
```

`modules/vpc/main.tf`:

```hcl
data "aws_availability_zones" "available" { state = "available" }

resource "aws_vpc" "this" {
  cidr_block           = var.cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = merge(var.tags, { Name = var.name })
}

resource "aws_subnet" "public" {
  for_each                = { for i, az in local.azs : az => local.public_subnets[i] }
  vpc_id                  = aws_vpc.this.id
  availability_zone       = each.key
  cidr_block              = each.value
  map_public_ip_on_launch = false   # NEVER true in prod — use explicit EIPs
  tags = merge(var.tags, {
    Name                                 = "${var.name}-public-${each.key}"
    "kubernetes.io/role/elb"             = "1"      # for EKS ALB discovery
  })
}

resource "aws_subnet" "private" {
  for_each          = { for i, az in local.azs : az => local.private_subnets[i] }
  vpc_id            = aws_vpc.this.id
  availability_zone = each.key
  cidr_block        = each.value
  tags = merge(var.tags, {
    Name                                 = "${var.name}-private-${each.key}"
    "kubernetes.io/role/internal-elb"    = "1"
  })
}

resource "aws_internet_gateway" "igw" {
  vpc_id = aws_vpc.this.id
  tags   = merge(var.tags, { Name = var.name })
}

resource "aws_eip" "nat" {
  for_each = var.enable_nat ? (var.single_nat ? toset(["single"]) : toset(local.azs)) : toset([])
  domain   = "vpc"
}

resource "aws_nat_gateway" "ngw" {
  for_each      = aws_eip.nat
  allocation_id = each.value.id
  subnet_id     = var.single_nat ? values(aws_subnet.public)[0].id : aws_subnet.public[each.key].id
  depends_on    = [aws_internet_gateway.igw]
}

# Flow logs to CloudWatch — required for most compliance frameworks
resource "aws_flow_log" "this" {
  vpc_id                   = aws_vpc.this.id
  traffic_type             = "ALL"
  log_destination_type     = "cloud-watch-logs"
  log_destination          = aws_cloudwatch_log_group.flow.arn
  iam_role_arn             = aws_iam_role.flow.arn
  max_aggregation_interval = 60
}
# ... (CW log group + IAM role omitted for brevity)
```

`modules/vpc/outputs.tf`:

```hcl
output "vpc_id"           { value = aws_vpc.this.id }
output "public_subnets"   { value = [ for s in aws_subnet.public  : s.id ] }
output "private_subnets"  { value = [ for s in aws_subnet.private : s.id ] }
```

### 2.3 Root module per environment

`envs/prod/main.tf`:

```hcl
module "vpc" {
  source  = "git::ssh://git@github.com/acme/tf-modules.git//vpc?ref=v1.4.0"   # PINNED
  name    = "prod"
  cidr    = "10.10.0.0/16"
  az_count   = 3
  enable_nat = true
  single_nat = false                         # one NAT per AZ in prod
  tags       = { Env = "prod", Owner = "platform" }
}

module "eks" {
  source          = "git::ssh://git@github.com/acme/tf-modules.git//eks?ref=v2.1.0"
  cluster_name    = "prod"
  cluster_version = "1.30"
  vpc_id          = module.vpc.vpc_id
  subnet_ids      = module.vpc.private_subnets
}
```

### 2.4 Terraform CI pipeline (GitHub Actions)

```yaml
name: tf
on:
  pull_request:
    paths: ['envs/**', 'modules/**']
  push:
    branches: [main]

permissions: { id-token: write, contents: read, pull-requests: write }

jobs:
  plan:
    runs-on: ubuntu-latest
    strategy: { matrix: { env: [dev, stage, prod] } }
    defaults: { run: { working-directory: envs/${{ matrix.env }} } }
    env:
      TF_IN_AUTOMATION: "true"
      TF_INPUT: "0"
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with: { terraform_version: 1.8.5 }

      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::...:role/gha-tf-${{ matrix.env }}
          aws-region: us-east-1

      - run: terraform fmt -check -recursive
      - run: terraform init -backend-config=backend.hcl -lockfile=readonly
      - run: terraform validate

      - name: tflint
        run: |
          curl -sSL https://raw.githubusercontent.com/terraform-linters/tflint/master/install_linux.sh | bash
          tflint --init && tflint -f compact

      - name: tfsec (security)
        uses: aquasecurity/tfsec-action@v1

      - name: terraform plan
        run: terraform plan -out=tfplan -no-color | tee plan.txt
      - uses: actions/upload-artifact@v4
        with: { name: tfplan-${{ matrix.env }}, path: envs/${{ matrix.env }}/tfplan }

      - name: Comment plan on PR
        if: github.event_name == 'pull_request'
        uses: marocchino/sticky-pull-request-comment@v2
        with: { header: tf-${{ matrix.env }}, path: envs/${{ matrix.env }}/plan.txt }

  apply:
    needs: plan
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: prod                       # required reviewers
    defaults: { run: { working-directory: envs/prod } }
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with: { terraform_version: 1.8.5 }
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::...:role/gha-tf-prod
          aws-region: us-east-1
      - uses: actions/download-artifact@v4
        with: { name: tfplan-prod, path: envs/prod }
      - run: terraform init -backend-config=backend.hcl
      - run: terraform apply -auto-approve tfplan      # apply the EXACT plan reviewed
```

Why this pipeline is safe:
- **`-lockfile=readonly`** — fails CI if someone bumped provider versions without committing the lockfile.
- **Plan artifact is the thing applied** — zero drift between review and apply.
- **OIDC roles per env** — least privilege per blast radius.
- **`environment: prod`** — human review gate before apply to prod.
- **Matrix plan** — all envs planned every PR so you can't ship a change that would fail in another env.

### 2.5 Ansible role layout (hardening)

```
roles/baseline/
  defaults/main.yml      # safe defaults (overridable)
  vars/main.yml          # internal constants (not overridable)
  tasks/main.yml         # task entrypoint
  handlers/main.yml      # restart handlers
  templates/sshd_config.j2
  files/audit.rules
  meta/main.yml          # dependencies on other roles
  molecule/              # role tests (molecule + docker/vagrant)
```

`roles/baseline/tasks/main.yml`:

```yaml
- name: Install security tooling
  ansible.builtin.package:
    name: "{{ item }}"
    state: present
  loop: [auditd, fail2ban, chrony, unattended-upgrades]

- name: Disable password auth and root SSH
  ansible.builtin.template:
    src: sshd_config.j2
    dest: /etc/ssh/sshd_config
    owner: root
    group: root
    mode: "0600"
    validate: /usr/sbin/sshd -t -f %s        # test config before replacing
  notify: Restart sshd                        # handler runs ONCE at end of play

- name: Enforce audit rules
  ansible.builtin.copy:
    src: audit.rules
    dest: /etc/audit/rules.d/hardening.rules
    owner: root
    mode: "0640"
  notify: Restart auditd

- name: Ensure chrony is enabled
  ansible.builtin.service:
    name: chrony
    state: started
    enabled: true

- name: Kernel hardening (sysctl)
  ansible.posix.sysctl:
    name: "{{ item.name }}"
    value: "{{ item.value }}"
    state: present
    sysctl_set: true
    reload: true
  loop:
    - { name: 'net.ipv4.conf.all.rp_filter',          value: '1' }
    - { name: 'net.ipv4.conf.all.accept_redirects',   value: '0' }
    - { name: 'net.ipv4.tcp_syncookies',              value: '1' }
    - { name: 'kernel.kptr_restrict',                 value: '2' }
```

`roles/baseline/handlers/main.yml`:

```yaml
- name: Restart sshd
  ansible.builtin.service: { name: sshd, state: restarted }
- name: Restart auditd
  ansible.builtin.service: { name: auditd, state: restarted }
```

Why these choices:
- `validate:` on the sshd template means a bad config never replaces the working one — no self-locked-out hosts.
- `notify:` → handlers bundle service restarts; if the file didn't change, the service doesn't restart.
- `ansible.builtin.*` fully-qualified names guard against role/collection shadowing.
- Loops use `ansible.posix.sysctl` which persists across reboots (writes `/etc/sysctl.d/`).

### 2.6 Dynamic inventory — AWS EC2 plugin

`inventory/aws.yml`:

```yaml
plugin: amazon.aws.aws_ec2
regions: [us-east-1, us-west-2]
filters:
  tag:Env: prod
  instance-state-name: running
keyed_groups:
  - prefix: role
    key: tags.Role                      # groups like role_web, role_db
  - prefix: az
    key: placement.availability_zone
compose:
  ansible_host: private_ip_address      # SSM/VPN assumed; never public IP
hostnames:
  - tag:Name
  - private-dns-name
```

Use: `ansible-inventory -i inventory/aws.yml --graph`, then `ansible-playbook -i inventory/aws.yml site.yml --limit role_web`.

### 2.7 Vault-protected secrets + templated config

```yaml
# group_vars/all/vault.yml   (encrypted with ansible-vault)
vault_db_password: "s3cret-ChangeMe"

# group_vars/all/main.yml
app_db_password: "{{ vault_db_password }}"
```

`templates/app.env.j2`:

```ini
DB_HOST={{ hostvars[groups['db'][0]]['ansible_host'] }}
DB_USER=app
DB_PASSWORD={{ app_db_password }}
LOG_LEVEL={{ app_log_level | default('info') }}
```

Run: `ansible-playbook -i inv site.yml --vault-password-file ~/.vault_pass`.

---

## 3. Tiered Scenario-Based Interview Q&A

### Basic — Foundational (20 Questions)

**Q1. What is Infrastructure as Code (IaC)?**
Managing infrastructure through declarative code (versioned, reviewed, tested) instead of manual console clicks. Benefits: reproducibility, auditability, peer review, rollback.

**Q2. What is Terraform?**
An open-source IaC tool using HCL to provision resources across hundreds of providers. Declarative; converges to desired state tracked in a state file.

**Q3. Difference between `terraform init`, `plan`, `apply`?**
`init` downloads providers and sets up the backend. `plan` computes the diff between code and state. `apply` executes the plan to converge reality.

**Q4. What is a Terraform provider?**
A plugin that implements CRUD for a vendor's API (`aws`, `azurerm`, `google`, `kubernetes`). Downloaded on `init`, pinned via `required_providers`.

**Q5. What's the difference between a resource and a data source?**
Resource = Terraform manages it (create/update/delete). Data source = read-only lookup (`data "aws_ami" "al2023"`).

**Q6. What is the Terraform state file?**
A JSON file mapping resources in code to real-world object IDs. The single source of truth of what Terraform owns.

**Q7. Why use a remote backend?**
Shared state across team members and CI, locking to prevent concurrent apply, encryption at rest, versioning for recovery.

**Q8. What is a module in Terraform?**
A reusable grouping of resources called via `module "x" { source = "..." }`. Every root directory is itself a module.

**Q9. Difference between `count` and `for_each`?**
`count = N` creates N instances indexed numerically. `for_each` iterates over a map/set — each resource is keyed by a stable value. Prefer `for_each` to avoid index-shift destruction when the input changes.

**Q10. What does `terraform fmt` do?**
Formats HCL files to canonical style. Enforce in CI (`terraform fmt -check -recursive`).

**Q11. What is Ansible?**
An agentless configuration management tool that runs playbooks (YAML) over SSH/WinRM to configure systems idempotently.

**Q12. What is a playbook?**
A YAML file with one or more plays; each play targets hosts and runs an ordered list of tasks.

**Q13. What is a task?**
A single unit of work using an Ansible module (e.g., `ansible.builtin.copy`, `service`, `apt`).

**Q14. What is idempotency?**
Running a task multiple times produces the same end state as running it once — no duplicates, no harm. Ansible modules are designed to be idempotent.

**Q15. What's a role in Ansible?**
A packaged, reusable unit with `tasks/`, `handlers/`, `templates/`, `files/`, `vars/`, `defaults/`, `meta/`. Imported into playbooks for composition.

**Q16. What is a handler?**
A task triggered by `notify:` that runs **once** at the end of the play — typically to restart a service after config changed.

**Q17. What is Ansible Vault?**
Encryption for sensitive files (`ansible-vault encrypt`). Decrypted at runtime with a password or script.

**Q18. Difference between static and dynamic inventory?**
Static = file listing hosts. Dynamic = plugin querying a source (AWS, Azure, NetBox) at runtime so new hosts show up automatically.

**Q19. What is `--check` in Ansible?**
Dry-run mode: shows what would change without applying. Combine with `--diff` to see content diffs for templates/files.

**Q20. When would you use Ansible over Terraform?**
Terraform for **provisioning** cloud resources (VPC, VMs, DBs). Ansible for **configuring** existing systems (OS tuning, packages, deploying apps). They complement each other.

---

### Intermediate — Implementation, Security & Optimization (20 Questions)

**Q1. How do you prevent concurrent `terraform apply` from corrupting state?**
Use a remote backend with locking: S3 + DynamoDB (or the native S3 locking in newer TF), Azure blob lease, GCS object locks, or Terraform Cloud. The lock is auto-acquired at apply and released at exit. Force-unlock only after confirming no other apply is running.

**Q2. How do you structure code for multiple environments?**
**Preferred**: one directory per env (`envs/dev`, `envs/prod`), each with its own backend config and `*.tfvars`, calling the same versioned modules. Avoid workspaces for prod — they share a backend key and make blast-radius mistakes easy.

**Q3. Why pin provider and module versions?**
Unpinned versions silently upgrade → surprise destroys/replacements. Pin with `~> 5.50` (patch floats) or exact `= 5.52.1`, lock `.terraform.lock.hcl`, require `-lockfile=readonly` in CI.

**Q4. What is `lifecycle { create_before_destroy = true }` for?**
Terraform's default is destroy-then-create (downtime). This flag inverts: create the replacement, update references, destroy the old — essential for things like launch templates feeding ASGs, or Route53 records.

**Q5. How do you import an existing resource?**
`terraform import aws_s3_bucket.logs my-logs-bucket` adds it to state. Then write matching HCL and run `plan` to ensure no diff. Modern replacement: `import { to = aws_s3_bucket.logs, id = "my-logs-bucket" }` block (TF 1.5+) — reviewable in PR.

**Q6. How do you refactor module paths without destroying resources?**
Use `moved {}` blocks (TF 1.1+): `moved { from = aws_s3_bucket.x to = module.logging.aws_s3_bucket.x }`. Terraform updates state in place on next apply. Preferred over `terraform state mv`.

**Q7. How do you handle secrets in Terraform?**
Never commit `.tfvars` with secrets. Pull at runtime from AWS Secrets Manager / Azure Key Vault / HashiCorp Vault via data sources. Treat state as secret (encrypted + access-controlled). Use `sensitive = true` on variables/outputs to redact from plan output.

**Q8. What's the difference between `depends_on` and implicit dependencies?**
Terraform infers dependencies from attribute references (`aws_instance.web` referring to `aws_subnet.a.id`). Use explicit `depends_on` only when the dependency isn't expressible via attributes (e.g., IAM policy must exist before a Lambda that uses it at **runtime**).

**Q9. How do you run Terraform in CI safely?**
- OIDC role per env (no stored creds).
- `plan` on every PR, posted as a comment; artifact saved.
- `apply` only on main, on the exact saved plan (`apply tfplan`).
- `environment: prod` reviewer gate.
- `-lockfile=readonly`, `fmt -check`, `validate`, `tflint`, `tfsec`/`checkov` in the pipeline.
- Separate state per env; separate IAM roles per env.

**Q10. How do you detect drift?**
Scheduled `terraform plan` (or `-refresh-only`). Any non-empty diff = drift. Options: alert and let humans decide, auto-reconcile (reapply code), or in strict shops, auto-revert external changes. Tools: Spacelift, env0, driftctl.

**Q11. What's the tradeoff between many small modules vs one big module?**
Small modules: high reusability, clear contracts, slow due to many state locks. Big modules: faster, but duplicated logic across envs, larger blast radius. Rule: group by **lifecycle** — things that change together go together.

**Q12. How do you make an Ansible task idempotent when running a shell command?**
Prefer a native module. If you must `command`/`shell`, add a guard:

```yaml
- name: Enable repo
  ansible.builtin.command: dnf config-manager --set-enabled crb
  args:
    creates: /etc/yum.repos.d/.crb-enabled    # skip if file exists
  changed_when: false                          # or compute from stdout/rc
```

`creates:` / `removes:` give idempotency for arbitrary commands.

**Q13. How do you share variables across plays and roles?**
Precedence (low → high): `defaults/main.yml` (role) → `group_vars/all` → `group_vars/<group>` → `host_vars/<host>` → `vars/` → `-e` (extra-vars, highest). Keep sensitive values in `vault_*` vars and reference via indirection.

**Q14. How do you parallelize Ansible across hundreds of hosts?**
`forks: 50` (or more) in `ansible.cfg`. Use `strategy: free` to let hosts proceed independently (non-synchronized plays). `serial: 10%` for rolling updates to a fleet (batch size for blue/green-style rollouts).

**Q15. What's the difference between `ansible.builtin.copy` and `template`?**
`copy` transfers a static file. `template` renders a Jinja2 template on the controller before transfer. Use `template` whenever the file depends on variables/facts.

**Q16. How do you encrypt and rotate Vault secrets?**
`ansible-vault rekey vars/secret.yml --new-vault-password-file new.txt`. For hands-off: use **Vault IDs** so different files use different keys (`--vault-id prod@~/.pass`); integrate with HashiCorp Vault via the `community.hashi_vault` collection to avoid storing secrets in Git at all.

**Q17. How do you make a playbook safer to re-run?**
- `--check --diff` first.
- Use handlers for restarts (so only real changes restart services).
- `validate:` on `template:`/`copy:` for config files (sshd, nginx).
- `serial:` + health checks between batches.
- Tag tasks (`tags: ['patching']`) so you can run a subset.

**Q18. What's the difference between `import_role` / `include_role` / `roles:`?**
- `roles:` at play level — included statically at parse time.
- `import_role` (static) — evaluated once, inherits tags.
- `include_role` (dynamic) — evaluated at task time; allows loops and conditional role inclusion; tags work differently.

**Q19. How do you test a role?**
**Molecule**: spins up a container/VM, converges the role, runs `verify` (Testinfra / Ansible asserts), destroys. Add idempotence check (second run must report 0 changed). Wire into CI.

**Q20. How do you decide between a Packer+baked AMI approach vs configuring at boot with Ansible?**
Baked AMI = immutable, instant boot, deterministic — better for autoscaling, large fleets, prod. Boot-time Ansible = flexible, no bake pipeline, fine for small/dev. Hybrid: bake a "golden base" AMI, use Ansible/cloud-init for last-mile per-instance config.

---

### Advanced — Troubleshooting & Architecture (20 Questions)

**Q1. `terraform apply` destroyed your production RDS. Walk through how and how to prevent it.**
Likely cause: an attribute change (e.g., `engine_version` downgrade, `name` change, or `allocated_storage` conflict) forced a replace; Terraform's default is destroy-then-create.
Prevent:
- `lifecycle { prevent_destroy = true }` on critical resources.
- `create_before_destroy = true` where replace is unavoidable.
- `plan` output review — never auto-approve prod.
- Protect with service-level backups (automated snapshots + cross-region).
- Use `terraform plan -detailed-exitcode` in CI; `-replace=` to be explicit when a replace is intended.

**Q2. State file was accidentally deleted. Recovery plan?**
If the bucket has **versioning** → restore the last `terraform.tfstate` version. If DynamoDB lock table is intact but state is truly gone: rebuild via `terraform import` for every resource (long). Mitigations: S3 versioning + MFA delete + cross-region replication for the state bucket; hourly snapshot via backup job. Never rely on the local `.tfstate.backup`.

**Q3. Two teams applied conflicting changes simultaneously. How did it happen with locking?**
Possibilities: lock table doesn't exist (locking silently disabled — CHECK `DynamoDB` entry at apply start), the backend wasn't configured with `dynamodb_table`, or someone ran `terraform force-unlock` while another apply was in flight. Fix: audit all state backends for `dynamodb_table`, enable CloudTrail on the lock table, review who can `force-unlock` (restrict IAM), add pre-apply check that verifies lock is held.

**Q4. A `terraform plan` output in CI is enormous and reviewers can't spot issues. How do you improve signal?**
- Split modules so each PR touches one domain.
- Use `-target` only in exceptional cases (don't make it a habit — causes state drift).
- Policy-as-code (**OPA/Conftest, Sentinel, Checkov, tfsec**) to assert invariants and block risky diffs.
- Post structured plan summaries (`terraform-plan-summary`, Atlantis, Spacelift) instead of raw text.
- Separate "additive" changes (safe) from "destroy" changes (dangerous) in review.

**Q5. A module version bump caused unplanned changes across 30 envs. Prevention?**
- Pin exact module version per env (`?ref=v1.4.2`).
- Promote module versions through a release train: bump in `dev` → `stage` → `prod` across days, not simultaneously.
- Publish release notes with breaking changes highlighted.
- CI test harness that applies the new module version against a throwaway sandbox before promotion.

**Q6. Terraform shows a perpetual diff on a resource even though you haven't changed anything. Why?**
Common causes:
- Provider bug / out-of-band mutation (auto-scaling changed `desired_capacity`).
- Tag computed by cloud (e.g., `aws:autoscaling:groupName`).
- Sorted vs unsorted lists (Terraform sees order changes as diff).
Fixes: `lifecycle { ignore_changes = [tags["X"], desired_capacity] }`; convert list → set; file a provider issue; use `sort()` in locals.

**Q7. Backend migration (local → S3) — safe procedure?**
1. Add the `backend "s3"` block.
2. `terraform init` — TF detects local state, prompts to migrate; confirm.
3. Verify by running `terraform plan` and expecting no changes.
4. Enable bucket versioning before migration (so you can roll back).
5. Remove the local `terraform.tfstate` only after successful plan on the remote state.

**Q8. Design a safe cross-account module for provisioning IAM roles.**
- Module takes `trusted_account_id`, `permissions_boundary_arn`, list of `attached_policy_arns`.
- Enforce `permissions_boundary` on every role so delegated users can't escalate beyond it.
- Require `max_session_duration` to be reasonable.
- Validate inputs with `validation` blocks (`condition = can(regex("^arn:aws:iam::...", var.boundary))`).
- Output role ARN only (no secrets).
- Add tfsec/checkov rules to block `Principal = "*"` trust policies.
- Guard against destroy of SSO/break-glass roles via `prevent_destroy`.

**Q9. How do you handle Terraform for Kubernetes vs GitOps?**
Use Terraform to provision the **cluster + cluster-scoped infra** (nodegroups, IRSA/Workload Identity, cert-manager via helm, Argo CD install). Use **GitOps (Argo CD / Flux)** for in-cluster applications. Boundary = "things created with the cluster" vs "things deployed to the cluster." Don't let Terraform own both — reconciliation fights.

**Q10. Terragrunt or vanilla Terraform at scale?**
Terragrunt earns its complexity when you have many envs × many stacks and want DRY backends + dependency orchestration (`terragrunt run-all apply` respects `dependency { config_path = ... }` outputs). For <10 envs and <5 stacks, vanilla Terraform with per-env dirs is simpler. Many teams migrate to Spacelift/env0/Terraform Cloud rather than Terragrunt in 2024+.

**Q11. OpenTofu vs Terraform — when to migrate?**
OpenTofu is the Linux Foundation fork post-BSL. CLI drop-in (`tofu` instead of `terraform`), same HCL, same providers. Migrate when: license concerns, you want open governance, or you need features OpenTofu has first (state encryption at rest, `-exclude` flag). Keep an eye on provider parity.

**Q12. Your Ansible playbook works sequentially but fails under `strategy: free`. Why?**
Free strategy lets hosts progress independently — tasks that implicitly depend on another host completing (e.g., "add node to cluster" only works after "cluster bootstrapped on host0") will race. Fix: pin cluster-wide setup to a `run_once: true` task on a designated host, keep `strategy: linear` for the coordination play, switch to `free` only for independent configuration plays.

**Q13. An Ansible playbook is slow on 500 hosts. Where do you optimize first?**
- `forks: 100` and `ansible_pipelining=true` (reduces SSH round trips).
- Enable **fact caching** (Redis/JSON) and `gather_facts: false` where not needed.
- Minimize `with_items` loops over slow modules (e.g., `apt` per package → one `apt` with a list).
- Use `async:`/`poll:` for long-running tasks.
- Push heavy logic to `template:` once instead of many `lineinfile:` edits.
- Molecule/profile with `callback: profile_tasks` to find the slowest tasks.

**Q14. An Ansible role deploys fine against RHEL 8 but breaks on Ubuntu 22. Root-cause and architectural fix?**
Likely package names, service names, or paths differ. Use `ansible_facts['os_family']` conditionals or **per-distro vars files**:

```yaml
- include_vars: "{{ ansible_facts['distribution'] }}.yml"
```

Keep distro-specific truth in `vars/Debian.yml`, `vars/RedHat.yml`. Prefer the more portable modules (`package` dispatches to `apt`/`dnf` automatically). Test with Molecule matrix (multiple images).

**Q15. How do you integrate Terraform outputs with Ansible?**
Preferred: **dynamic inventory** that reads AWS/Azure tags set by Terraform (so hosts appear automatically). Alternative: `terraform output -json > inventory/tf.json` and a custom inventory script, or Ansible's `community.general.terraform` module to read state. Avoid hand-copying outputs.

**Q16. Team wants to disable Terraform state locking "because it's slow". Response?**
Don't. The "slow" is milliseconds; what locking prevents is concurrent-apply state corruption that can take days to untangle. If applies are actually slow, the issue is big state files or network latency — split modules, use `-parallelism`, or move to Terraform Cloud/Spacelift with incremental state.

**Q17. Architect an IaC supply chain with policy-as-code.**
- Code in Git; PR triggers CI.
- `fmt`/`validate`/`tflint` for style and syntax.
- **`tfsec`/`checkov`** security rules (no public S3, encrypted EBS/RDS, no IAM `*`).
- **OPA/Conftest** or **Sentinel** for business policies (cost thresholds, region allow-list, mandatory tags).
- `terraform plan` → JSON → policy engine; block on `deny`.
- Provider version pinning + lockfile checked in CI.
- Signed modules (module registry + checksums).
- Audit: all applies via CI, no local apply allowed to prod (IAM enforced); CloudTrail on state bucket and lock table.

**Q18. Your prod Terraform apply timed out mid-flight, lock held. Recovery?**
1. Check CloudTrail / provider logs — did resources actually create?
2. If apply is truly dead (no in-flight API calls), release the lock: `terraform force-unlock <ID>` (only after verifying).
3. Run `terraform plan` to see what's left; if partial resources exist, you may need `terraform import` or `state rm` to reconcile.
4. Rerun `apply`.
5. Root-cause: the timeout came from a slow provider API or a long-running resource (EKS cluster create: 10–20 min). Raise CI timeout, or split that into its own apply.

**Q19. A junior deleted a resource via the cloud console; Terraform now wants to recreate it (which would wipe data). Options?**
- `terraform import` the recreated resource if possible (re-adopt).
- If not recreatable: `terraform state rm` the original and add a `removed {}` block (lifecycle `destroy = false`) to stop managing it; rebuild data from backups.
- Policy prevention: console write access removed; IAM denies non-SA principals from mutating tagged-TF resources (`aws:ResourceTag/ManagedBy=terraform`).

**Q20. Design DR for IaC itself (Git, state, secrets, CI).**
- Git mirrored to a second provider (GitHub + self-hosted GitLab) and to S3 (`git bundle`).
- State bucket: versioning + MFA delete + cross-region replication; DynamoDB lock table also cross-region or regenerable.
- Secrets in HashiCorp Vault / cloud KMS with cross-region replication; backup unseal keys offline.
- CI pipelines defined as code (`.github/workflows/*`, `Jenkinsfile`) — recoverable from Git.
- Documented DR runbook: provision CI runners in DR region, re-bootstrap backend, re-apply from Git tag. Drill quarterly.

---

**End of Module 5.** Reply **"Next"** to continue with Module 6 — Cloud Platforms (AWS & Azure + Azure DevOps).
