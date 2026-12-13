# Module 3 — Version Control & CI/CD (Git, GitHub Actions, Jenkins)

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Structure: Fast-Track Runbook → Real-World Code Snippets → Tiered Scenario-Based Q&A.

---

## Table of Contents

1. [Fast-Track Runbook](#1-fast-track-runbook-cheat-sheet)
   - Git internals (objects, refs, index)
   - Branching strategies
   - Must-know commands + rescue commands
   - GitHub Actions architecture
   - Jenkins architecture (controller/agents, Declarative pipelines, Shared Libraries)
2. [Real-World Code Snippets](#2-real-world-code-snippets)
   - `.gitignore` / `.gitattributes`
   - Pre-commit hooks
   - Production GitHub Actions workflow (matrix + cache + OIDC-to-AWS)
   - Reusable workflow + composite action
   - Production `Jenkinsfile` (Declarative + shared lib)
   - Jenkins Shared Library (Groovy)
3. [Tiered Scenario-Based Q&A](#3-tiered-scenario-based-interview-qa) (20 / 20 / 20)

---

## 1. Fast-Track Runbook (Cheat Sheet)

### 1.1 Git Internals — the mental model

```
Working Tree  →  Index (staging)  →  Local Repo (.git)  →  Remote
     ^                 ^                    ^
     |  git add        |  git commit        |  git push
     +-- git checkout  +-- git reset        +-- git fetch / pull
```

- Git stores **content-addressable objects** in `.git/objects/`:
  - **blob** — file contents
  - **tree** — directory listing (names → blob/tree hashes)
  - **commit** — snapshot (tree + parent(s) + author + message)
  - **tag** — annotated pointer to a commit
- A **branch** is just a file in `.git/refs/heads/<name>` containing a commit SHA. Cheap.
- `HEAD` → current branch (or detached SHA).
- `.git/index` = the staging area (binary, holds next commit's tree).

### 1.2 Branching Strategies (pick one, stick with it)

| Strategy | When to use | Notes |
|---|---|---|
| **Trunk-based** | High-velocity teams, CI-mature | Short-lived branches (<1 day), feature flags for incomplete work. Preferred. |
| **GitHub Flow** | SaaS, continuous deploy | One long `main`, short feature branches, PR + deploy on merge. |
| **GitFlow** | Versioned releases, long support windows | `develop`, `main`, `release/*`, `hotfix/*`. Heavy; avoid for web apps. |
| **Release Flow** | Microsoft-style | Trunk-based + release branches cut per sprint; cherry-pick fixes back. |

### 1.3 Must-Know Commands

```bash
# Inspection
git status -sb                      # short branch + status
git log --oneline --graph --decorate --all
git log -p -- path/to/file          # history with diffs for a path
git log -S'functionName' -- src/    # pickaxe: commits where 'functionName' appeared/disappeared
git blame -L 20,40 file.py          # who touched lines 20–40
git show <sha>                      # commit + diff
git diff --staged                   # what's about to be committed
git shortlog -sn                    # commits per author
git reflog                          # local HEAD history — your undo of last resort

# Branching
git switch -c feature/x             # create & switch (modern; prefer over checkout -b)
git switch main
git branch -vv                      # branches + their tracking refs
git branch -d old                   # safe delete
git branch -D old                   # force delete (lost work possible)

# Staging / undo
git add -p                          # interactive hunk staging
git restore --staged file           # unstage
git restore file                    # discard WT changes (DANGEROUS)
git commit --amend --no-edit        # append staged changes to last commit
git reset --soft HEAD~1             # undo commit, keep changes staged
git reset --mixed HEAD~1            # undo commit, keep changes unstaged (default)
git reset --hard HEAD~1             # DISCARD commit + changes (DANGEROUS)

# Sync with remote
git fetch --prune                   # update refs, delete gone ones
git pull --rebase                   # rebase local on remote instead of merge commit
git push --force-with-lease         # safe force: fails if someone pushed after you

# Rebase / merge
git rebase -i HEAD~5                # squash/edit/reorder last 5 commits
git merge --no-ff feature/x         # keep merge commit (traceable PR merges)
git cherry-pick <sha>               # apply a single commit elsewhere

# Rescue
git reflog                          # find lost commit SHA
git reset --hard <sha>              # restore to it
git fsck --lost-found               # recover dangling objects
git stash push -u -m "wip"          # stash incl. untracked
git stash list / pop / drop
git bisect start / bad / good       # binary search for the commit that broke things
```

### 1.4 `fetch` vs `pull` vs `pull --rebase`

- `fetch` → downloads remote refs, **no** working tree change.
- `pull` → `fetch` + `merge` (creates merge commits — noisy history).
- `pull --rebase` → `fetch` + replay your commits on top of remote. Clean linear history. Set as default:
  ```bash
  git config --global pull.rebase true
  git config --global rebase.autoStash true
  ```

### 1.5 CI/CD Pipeline — the stages everyone has

```
Source → Build → Unit Test → Package → Static Analysis → Security Scan
       → Deploy Dev → Integration Test → Deploy Stage → Smoke Test
       → Approval → Deploy Prod (canary → full) → Post-deploy Verify
```

Key properties:
- **Idempotent**: same commit in = same artifact out (hashable).
- **Immutable artifacts**: build once, promote across envs. Never rebuild for prod.
- **Fast feedback**: PR checks < 10 min; fail loudly on first broken stage.
- **Secret-less runners**: use OIDC-federated tokens, not static creds.

### 1.6 GitHub Actions — architecture in one picture

```
Event (push/PR/schedule/manual) → Workflow (.github/workflows/*.yml)
   └── Job(s) → run on Runner (ubuntu-latest / self-hosted / matrix)
        └── Step(s) → shell commands or `uses: owner/action@sha`
```

- **Jobs** run in parallel by default; use `needs:` for dependencies.
- **Matrix** fan-out (OS × version) with `strategy.matrix`.
- **Environments** gate deploys with required reviewers + secrets.
- **Secrets** scoped per repo / env / org; never echo them (`::add-mask::` for runtime).
- **OIDC** → short-lived cloud creds, no stored keys (recommended).
- **Reusable workflows** (`workflow_call`) share pipelines across repos.
- **Composite actions** package a sequence of steps as a single `uses:`.

### 1.7 Jenkins — architecture in one picture

```
Controller (web UI, scheduler, config)
   └── Agents (static / Docker / Kubernetes-pods) run the actual work
         └── Pipeline (Jenkinsfile, Declarative preferred)
               └── Shared Library (vars/*.groovy, src/*, resources/*)
```

- **Controller** should never run workloads (security + stability).
- **Declarative** pipelines (recommended) use `pipeline { agent { ... } stages { ... } }` blocks.
- **Scripted** pipelines are raw Groovy — more power, more footguns.
- **Shared Library** gives reusable steps (`vars/deploy.groovy` → called as `deploy app:'api'`).
- **Credentials** via Jenkins Credentials store, retrieved with `withCredentials`.
- Pipeline tolerates agent loss via `checkpoint` (CloudBees) / `resume` semantics.

---

## 2. Real-World Code Snippets

### 2.1 `.gitignore` + `.gitattributes` (every repo should have both)

```gitignore
# .gitignore — only what MUST be ignored; keep tight
# build artifacts
dist/
build/
*.pyc
__pycache__/
# deps
node_modules/
.venv/
# editor / OS
.vscode/
.idea/
.DS_Store
Thumbs.db
# secrets / local
.env
.env.*
!.env.example
# tf / k8s state (never commit these)
*.tfstate
*.tfstate.backup
.terraform/
kubeconfig*
```

```gitattributes
# .gitattributes — guarantee line endings + binary diffs
* text=auto eol=lf
*.sh  text eol=lf
*.ps1 text eol=crlf
*.png binary
*.jpg binary
# force consistent diffs for generated files
package-lock.json merge=ours
```

### 2.2 Pre-commit hooks (block bad commits before CI)

`.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.6.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-merge-conflict
      - id: detect-private-key          # blocks AWS keys / RSA keys in commits
      - id: check-added-large-files
        args: [--maxkb=512]
  - repo: https://github.com/koalaman/shellcheck-precommit
    rev: v0.10.0
    hooks: [{ id: shellcheck }]
  - repo: https://github.com/antonbabenko/pre-commit-terraform
    rev: v1.89.0
    hooks:
      - id: terraform_fmt
      - id: terraform_validate
      - id: terraform_tflint
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.18.4
    hooks: [{ id: gitleaks }]           # last line of defense against committed secrets
```

Install once per clone: `pre-commit install`.

### 2.3 Production GitHub Actions workflow — build, test, scan, push, deploy via OIDC

`.github/workflows/ci.yml`:

```yaml
name: ci

on:
  push:
    branches: [main]
  pull_request:

# minimum required permissions — explicit, not default-all
permissions:
  contents: read
  id-token: write          # REQUIRED for OIDC federation to AWS
  packages: write          # push to GHCR

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true  # cancel stale PR runs to save minutes

jobs:
  # -------- 1. test matrix (fan-out) --------
  test:
    strategy:
      fail-fast: false
      matrix:
        node: [18, 20]
        os:   [ubuntu-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }         # full history for change detection / SBOM

      - uses: actions/setup-node@v4
        with:
          node-version: ${{ matrix.node }}
          cache: npm                     # built-in dep cache

      - run: npm ci --no-audit --no-fund
      - run: npm run lint
      - run: npm test -- --coverage
      - uses: actions/upload-artifact@v4
        with: { name: coverage-${{ matrix.node }}, path: coverage/ }

  # -------- 2. security + SBOM (runs in parallel with test) --------
  security:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Trivy FS scan
        uses: aquasecurity/trivy-action@0.24.0
        with: { scan-type: fs, severity: 'HIGH,CRITICAL', exit-code: '1' }
      - name: SBOM (CycloneDX)
        uses: anchore/sbom-action@v0
        with: { format: cyclonedx-json, output-file: sbom.json }
      - uses: actions/upload-artifact@v4
        with: { name: sbom, path: sbom.json }

  # -------- 3. build + push container (only on main) --------
  image:
    needs: [test, security]
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    outputs:
      image: ${{ steps.meta.outputs.tags }}
      digest: ${{ steps.build.outputs.digest }}
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3   # BuildKit for cache + multi-arch
      - name: Login GHCR
        uses: docker/login-action@v3
        with: { registry: ghcr.io, username: ${{ github.actor }}, password: ${{ secrets.GITHUB_TOKEN }} }

      - id: meta
        uses: docker/metadata-action@v5       # SHA + semver tags
        with:
          images: ghcr.io/${{ github.repository }}
          tags: |
            type=sha,prefix=,format=long
            type=semver,pattern={{version}}

      - id: build
        uses: docker/build-push-action@v6
        with:
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          platforms: linux/amd64,linux/arm64
          cache-from: type=gha                # shared cache across runs
          cache-to:   type=gha,mode=max
          provenance: true                    # SLSA attestation
          sbom: true

  # -------- 4. deploy to AWS via OIDC (no static keys!) --------
  deploy:
    needs: image
    runs-on: ubuntu-latest
    environment: production                   # requires reviewer approval
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/github-oidc-deploy
          aws-region: us-east-1
      - name: Update ECS service
        run: |
          aws ecs update-service --cluster prod --service api \
            --force-new-deployment --desired-count 3
          aws ecs wait services-stable --cluster prod --services api
```

Why this is production-grade:
- `concurrency` kills stale PR runs → saves CI minutes and prevents racing deploys.
- `fetch-depth: 0` so tools that diff history (semgrep, release-please) work.
- `id-token: write` + `configure-aws-credentials` with role ARN → **zero stored AWS keys**.
- `environment: production` adds required-reviewer gates.
- Image tagged with **both** SHA and semver → traceable deploys.

### 2.4 Reusable workflow (cross-repo DRY)

`.github/workflows/_reusable-node-ci.yml`:

```yaml
on:
  workflow_call:
    inputs:
      node-version: { type: string, default: '20' }
    secrets:
      NPM_TOKEN: { required: false }

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: ${{ inputs.node-version }}, cache: npm }
      - run: npm ci
      - run: npm test
```

Caller:

```yaml
jobs:
  ci:
    uses: my-org/.github/.github/workflows/_reusable-node-ci.yml@main
    with:  { node-version: '20' }
    secrets: inherit
```

### 2.5 Composite Action (local reusable steps)

`.github/actions/aws-oidc-login/action.yml`:

```yaml
name: AWS OIDC login
description: Assume role via GitHub OIDC
inputs:
  role: { required: true }
  region: { default: us-east-1 }
runs:
  using: composite
  steps:
    - uses: aws-actions/configure-aws-credentials@v4
      with:
        role-to-assume: ${{ inputs.role }}
        aws-region: ${{ inputs.region }}
    - run: aws sts get-caller-identity
      shell: bash
```

Use anywhere: `- uses: ./.github/actions/aws-oidc-login`.

### 2.6 Production `Jenkinsfile` (Declarative)

```groovy
@Library('platform-shared@v3') _     // pinned shared library version

pipeline {
  agent none                          // decide per-stage; prevents idle controller load

  options {
    timeout(time: 45, unit: 'MINUTES')
    buildDiscarder(logRotator(numToKeepStr: '30', artifactNumToKeepStr: '10'))
    disableConcurrentBuilds(abortPrevious: true)   // auto-cancel superseded PRs
    ansiColor('xterm')
    timestamps()
  }

  parameters {
    choice(name: 'ENV',    choices: ['dev','stage','prod'], description: 'Target env')
    booleanParam(name: 'SKIP_TESTS', defaultValue: false)
  }

  environment {
    APP     = 'orders-api'
    IMAGE   = "ghcr.io/acme/${APP}:${env.GIT_COMMIT.take(12)}"
    SONAR   = credentials('sonar-token')   // never echoed; masked in logs
  }

  stages {
    stage('Checkout') {
      agent { label 'linux && docker' }
      steps { checkout scm }
    }

    stage('Build + Unit + SAST (parallel)') {
      parallel {
        stage('Build')  { agent { label 'linux && docker' }
          steps { sh 'make build' ; stash name: 'bin', includes: 'build/**' } }
        stage('Unit')   { agent { label 'linux && docker' }
          when { expression { !params.SKIP_TESTS } }
          steps { sh 'make test' ; junit 'reports/junit*.xml' } }
        stage('SAST')   { agent { label 'linux && docker' }
          steps { sh 'sonar-scanner -Dsonar.login=$SONAR' } }
      }
    }

    stage('Container') {
      agent { label 'linux && docker' }
      steps {
        unstash 'bin'
        sh "docker build -t ${IMAGE} ."
        sh "trivy image --exit-code 1 --severity HIGH,CRITICAL ${IMAGE}"
        withCredentials([usernamePassword(credentialsId: 'ghcr', usernameVariable: 'U', passwordVariable: 'P')]) {
          sh 'echo $P | docker login ghcr.io -u $U --password-stdin'
          sh "docker push ${IMAGE}"
        }
      }
    }

    stage('Deploy') {
      when { expression { params.ENV != 'prod' } }
      agent { label 'linux && kubectl' }
      steps { deployApp env: params.ENV, image: env.IMAGE }   // call shared-lib step
    }

    stage('Approve Prod') {
      when { expression { params.ENV == 'prod' } }
      options { timeout(time: 30, unit: 'MINUTES') }
      steps {
        input message: "Promote ${IMAGE} to prod?", submitter: 'release-managers'
      }
    }

    stage('Prod deploy (canary)') {
      when { expression { params.ENV == 'prod' } }
      agent { label 'linux && kubectl' }
      steps { deployApp env: 'prod', image: env.IMAGE, strategy: 'canary' }
    }
  }

  post {
    success { notifySlack(status: 'ok',   channel: '#deploys') }
    failure { notifySlack(status: 'fail', channel: '#deploys') }
    always  { cleanWs() }               // scrub workspace to avoid cross-build leaks
  }
}
```

### 2.7 Jenkins Shared Library (`vars/deployApp.groovy`)

```groovy
// Usage: deployApp env: 'stage', image: 'ghcr.io/acme/api:abc123', strategy: 'rolling'
def call(Map cfg = [:]) {
  def env      = cfg.env      ?: error('env required')
  def image    = cfg.image    ?: error('image required')
  def strategy = cfg.strategy ?: 'rolling'

  withCredentials([file(credentialsId: "kubeconfig-${env}", variable: 'KCFG')]) {
    sh """
      export KUBECONFIG=\$KCFG
      helm upgrade --install api ./chart \\
        -n app-${env} --create-namespace \\
        --set image=${image} \\
        --set strategy=${strategy} \\
        --atomic --timeout 5m --wait
      kubectl -n app-${env} rollout status deploy/api --timeout=5m
    """
  }
}
```

Project layout (`platform-shared` repo):

```
vars/
  deployApp.groovy           # callable as deployApp(...)
  notifySlack.groovy
src/com/acme/ci/
  Semver.groovy              # classes
resources/
  canary-steps.yaml
```

---

## 3. Tiered Scenario-Based Interview Q&A

### Basic — Foundational (20 Questions)

**Q1. What's the difference between `git fetch` and `git pull`?**
`fetch` downloads remote refs without changing your working tree. `pull` = `fetch` + `merge` (or `rebase` if configured) into the current branch.

**Q2. What does `git add` actually do?**
Copies the file snapshot into the **index** (staging area, `.git/index`). The next `commit` snapshots the index, not the working tree.

**Q3. Difference between `git reset` and `git revert`?**
`reset` rewrites history by moving `HEAD` (and optionally the index/working tree). `revert` creates a **new commit** that undoes a previous one — safe on shared branches.

**Q4. What is `HEAD`?**
A pointer to the currently checked-out commit. Usually points to a branch ref (`refs/heads/main`); can be "detached" when pointing directly to a SHA.

**Q5. What is a fast-forward merge?**
When the target branch has no new commits, Git just moves its pointer forward to the feature branch's tip — no merge commit. Prevent with `--no-ff` to keep an explicit merge record.

**Q6. What does `.gitignore` do, and does it affect already-tracked files?**
Tells Git to ignore matching **untracked** files. Already-tracked files are **unaffected** until you `git rm --cached <file>` and commit.

**Q7. What is a merge conflict and how do you resolve it?**
Two branches changed the same lines. Git marks conflicts with `<<<<<<<`, `=======`, `>>>>>>>`. Edit to the final content, `git add`, then `git commit` (or `git merge --continue`).

**Q8. Difference between `merge` and `rebase`?**
`merge` preserves history and adds a merge commit. `rebase` replays your commits onto the tip of another branch → linear history but rewrites SHAs. Rule: **don't rebase shared branches**.

**Q9. What is a Pull Request (PR)?**
A proposal to merge changes from one branch into another, reviewed and checked by CI before merging.

**Q10. What is a CI pipeline?**
An automated sequence that builds, tests, and validates code on every change. Fast feedback replaces manual verification.

**Q11. What is the difference between CI and CD?**
CI = Continuous Integration (merge + validate frequently). CD = Continuous Delivery (always deployable artifact) or Continuous Deployment (every green commit auto-deploys to prod).

**Q12. What is a build artifact?**
The output of a build (JAR, Docker image, binary, SBOM). Immutable, versioned, promoted across environments — never rebuilt per-env.

**Q13. What does a GitHub Actions `workflow` contain?**
A YAML file in `.github/workflows/` with `on:` triggers, `jobs:` list, each with `steps:` that run commands or `uses:` actions on a runner.

**Q14. What is a matrix build?**
A strategy to run the same job across multiple variable combinations (OS, language version). Defined under `strategy.matrix`.

**Q15. Difference between a self-hosted runner and GitHub-hosted?**
GitHub-hosted = ephemeral, managed VMs with standard tools. Self-hosted = your infrastructure (control over tools, private network access, cost). Self-hosted must be hardened — never run untrusted code from forks.

**Q16. What is an environment in GitHub Actions?**
A protection boundary around deploys: can require reviewers, restrict branches, and scope secrets only to that environment.

**Q17. Jenkins: Scripted vs Declarative pipeline?**
Scripted is raw Groovy with full flexibility and no guardrails. Declarative is a structured DSL (`pipeline { ... }`) that's easier to read, validate, and visualize — the recommended default.

**Q18. What is a Jenkins agent?**
A worker node that executes pipeline steps. Can be static, Docker-based, or Kubernetes pod template (ephemeral). Controller delegates work to agents.

**Q19. What is `Jenkinsfile`?**
A pipeline definition in the repo (Pipeline-as-Code). Jenkins discovers it via Multibranch/Organization Folders and runs a build per branch/PR.

**Q20. Where should secrets live in CI?**
In a secrets manager / CI secrets store (GitHub Secrets, Jenkins Credentials, Vault). **Never** in the repo, never in plain env files, never echoed to logs.

---

### Intermediate — Implementation, Security & Optimization (20 Questions)

**Q1. How do you rewrite the last 3 commits to squash them into one?**
`git rebase -i HEAD~3`, change `pick` to `squash` (or `fixup`) for the two later commits, save; then `git push --force-with-lease` if the branch is already pushed.

**Q2. Why is `--force-with-lease` preferred over `--force`?**
`--force` blindly overwrites the remote — may destroy teammates' commits. `--force-with-lease` fails if the remote ref moved since you last fetched, protecting concurrent pushes.

**Q3. Trunk-based vs GitFlow — when to choose which?**
Trunk-based for SaaS with mature CI and feature flags — enables continuous deployment, minimizes merge conflicts. GitFlow for products with versioned releases and long support (desktop, mobile store builds). Most modern web teams pick trunk.

**Q4. How do you keep a branch up to date with `main` without ugly merge commits?**
`git fetch origin && git rebase origin/main`. Resolve conflicts, `git rebase --continue`, then `git push --force-with-lease`.

**Q5. How do you cherry-pick a hotfix from `main` into a release branch?**
`git switch release/1.4 && git cherry-pick <sha>` (or `-x` to annotate origin). If conflicts, resolve, `git cherry-pick --continue`.

**Q6. How do you use OIDC to deploy to AWS from GitHub Actions without static keys?**
Create an IAM OIDC provider for `token.actions.githubusercontent.com`, a role with trust policy restricting `sub` to specific repo/branch/environment, then in workflow:

```yaml
permissions: { id-token: write, contents: read }
- uses: aws-actions/configure-aws-credentials@v4
  with: { role-to-assume: arn:aws:iam::...:role/gha-deploy, aws-region: us-east-1 }
```

Result: short-lived STS tokens per job run, auditable, no secrets to rotate.

**Q7. How do you cancel outdated runs when a developer pushes rapidly to a PR?**

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

Saves CI minutes and avoids deploying stale artifacts.

**Q8. How do you cache dependencies in GitHub Actions effectively?**
Use the setup actions' built-in cache (`cache: npm|pip|gradle`) or `actions/cache@v4` with a key based on lockfile hash:

```yaml
- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}
    restore-keys: npm-${{ runner.os }}-
```

Cache is immutable per key — never try to update an existing key, create a new one.

**Q9. How do you prevent a PR from a fork from accessing repo secrets?**
`pull_request` event from forks runs with `read-only GITHUB_TOKEN` and **no secrets** — this is default behavior. For trusted external contributors needing deploy, use `pull_request_target` carefully (runs against base), with explicit permission reviews. Prefer separate workflows.

**Q10. What's the difference between `GITHUB_TOKEN` and a PAT?**
`GITHUB_TOKEN` is auto-generated per workflow, scoped by `permissions:`, expires when the job ends — safe. PAT is a long-lived personal token — avoid unless necessary; if used, store as a secret, scope minimally, rotate.

**Q11. How do you structure a monorepo in CI so unaffected projects don't build?**
Use path filters (`on.push.paths`), tools like Nx/Turborepo/Bazel for affected-target detection, or compute the diff in a `paths-filter` action:

```yaml
- uses: dorny/paths-filter@v3
  id: changes
  with: { filters: 'api: api/**\nweb: web/**' }
- if: steps.changes.outputs.api == 'true'
  run: ./build api
```

**Q12. Jenkins: how do you parallelize stages safely?**
`parallel { stage('A') {...} stage('B') {...} }` inside a stage. Pin each parallel branch to its own `agent` or set `failFast true` so a fast failure short-circuits others. Beware of shared workspaces — use `stash`/`unstash`.

**Q13. Jenkins: how do you share code across pipelines?**
**Shared Library**: a Git repo with `vars/*.groovy` (callable steps), `src/` (classes), `resources/` (templates). Load with `@Library('name@tag') _`. Pin to a tag/sha — never `@main`.

**Q14. How do you store and use Jenkins credentials safely in a pipeline?**

```groovy
withCredentials([
  usernamePassword(credentialsId: 'ghcr', usernameVariable: 'U', passwordVariable: 'P'),
  string(credentialsId: 'npm-token', variable: 'NPM_TOKEN'),
  file(credentialsId: 'kubeconfig-prod', variable: 'KCFG')
]) { sh '...' }
```

Credentials are masked in logs. Never interpolate with `${P}` in a Groovy string (not masked) — use shell variable `$P`.

**Q15. What's the right way to tag container images from CI?**
Always include an **immutable** tag (git SHA or build id) and optionally mutable aliases (`latest`, `v1.4`). Deploy by SHA, never by `latest`. Example:
`ghcr.io/acme/api:7f3a9c2` and additionally `ghcr.io/acme/api:v1.4.0`.

**Q16. How do you fail CI on known HIGH/CRITICAL CVEs?**
Run Trivy / Grype on the image or filesystem with `--exit-code 1 --severity HIGH,CRITICAL`. Optionally allow-list specific CVEs with `.trivyignore` with a comment and expiry date.

**Q17. How do you make the pipeline idempotent and reproducible?**
- Lock dependency versions (lockfiles committed).
- Pin action/library versions to SHA.
- Build in clean containers (no leftover caches).
- Produce content-addressed artifacts (SHA256 digests).
- Record provenance (SLSA) + SBOM for every artifact.

**Q18. How do you implement blue/green or canary deploys from CI?**
Blue/green via two target groups and shifting the ALB listener weight. Canary with Argo Rollouts / Flagger: `setWeight 5 → analyze → 25 → 50 → 100` using Prometheus metrics gates. Pipeline step waits on the rollout CRD status.

**Q19. How do you prevent accidental deploys to prod?**
GitHub Environments with required reviewers; branch protection requiring approved PR; Jenkins `input` step with `submitter`; break-glass separate account with hardware MFA; deploys only via pipeline (direct human kubectl denied by RBAC).

**Q20. How do you measure and improve pipeline performance?**
DORA metrics: lead time, deploy frequency, change-failure rate, MTTR. For the pipeline itself: measure per-step duration (`steps.<id>.outputs.time`), cache hit rate, runner queue time. Parallelize, cache, split tests by past durations (`--split-by=timings`), remove flaky tests.

---

### Advanced — Troubleshooting & Architecture (20 Questions)

**Q1. You force-pushed over a teammate's commits. How do you recover?**
The commits aren't gone until GC. Have anyone with the lost refs run `git reflog` (local reflog shows pre-push HEAD) or check CI's checkout (CI runners often still have them). Reset the branch to the recovered SHA, `git push --force-with-lease` (coordinating). Long-term: enable branch protection → disallow force pushes on `main`.

**Q2. `git pull` fails with "fatal: refusing to merge unrelated histories". What happened?**
Two repos were initialized separately and connected as remotes without a common ancestor (typical after `git init` on both local + remote). Use `git pull --allow-unrelated-histories` once and resolve conflicts, or reset one side to the other's history.

**Q3. CI is slow (25 min). How do you systematically cut it down?**
1. Measure per-step time to find top 3 offenders.
2. Cache deps (`npm ci` with lockfile cache can go from 2 min → 10 s).
3. Parallelize test suites (split by past duration, not alphabetically).
4. Use larger runners for big jobs (bigger isn't always more expensive per minute).
5. Build Docker with BuildKit cache mounts + layer cache.
6. Skip unaffected jobs in monorepos via path filters / affected-graph tools.
7. Move slow nightly jobs out of PR path.

**Q4. A secret leaked into a public repo commit 2 days ago. What do you do?**
**First: rotate the secret** (invalidate it immediately). Then purge: `git filter-repo` or BFG to remove the blob, force-push, open a ticket with GitHub Support for secret scanning / cache purge, audit logs for unauthorized use. The old commits remain in forks and clones forever — rotation is the only true remediation.

**Q5. A deploy succeeded in CI but prod is broken. Walk through the investigation.**
1. Compare **deployed artifact SHA** vs the SHA CI claims to have deployed — any drift?
2. Check post-deploy verification step in the pipeline — did it actually run assertions or just `sleep 30`?
3. Env differences: feature flags, config maps, secret versions?
4. Downstream dependencies: DB migration applied? Cache warmed?
5. Observability: deploy marker on dashboards, error-rate change, 4xx vs 5xx.
6. Rollback by re-pointing to previous image SHA (that's why we tag by SHA, not `latest`).

**Q6. A Jenkins build hangs forever on an agent. How do you fix the fleet?**
Add `timeout` option on pipeline (`options { timeout(time: 45, unit: 'MINUTES') }`), reap zombie Java processes with a cleanup script, use **ephemeral** agents (Docker/K8s) so each build gets a fresh pod — no accumulated state. Add Prometheus monitoring on queue length and build duration; alert when outliers deviate.

**Q7. Workflow jobs are racing on shared infra (both deploy to same env). Fix?**
Use `concurrency` keyed by environment:

```yaml
concurrency: { group: deploy-${{ inputs.env }}, cancel-in-progress: false }
```

With `cancel-in-progress: false`, later runs **queue** instead of cancelling — correct for deploys where you don't want to interrupt an in-flight release.

**Q8. Your reusable workflow suddenly broke all callers. Diagnose and prevent.**
Someone pushed to `main` of the shared repo. Fix: always pin to a **tag or SHA** (`uses: owner/repo/.github/workflows/x.yml@v3` or `@abcdef1`). In the shared repo, treat `main` as unstable and publish semver tags for consumers. Add consumer-side CI validation of new library versions before promotion.

**Q9. A Jenkinsfile is 1500 lines. How do you refactor?**
Move logic into a Shared Library (`vars/` + `src/`). Keep the Jenkinsfile as orchestration only — stages, parameters, decisions. Add unit tests for Groovy library classes (Spock, JenkinsPipelineUnit). Introduce Declarative structure if currently Scripted.

**Q10. How do you detect & recover from a broken `main` due to a bad merge?**
Enable branch protection + required status checks so broken code can't reach `main`. If it slipped through: `git revert` the merge commit (`git revert -m 1 <merge-sha>`) and push via PR (revert PRs must pass CI too). Post-mortem on how the check gap existed.

**Q11. Multiple PRs each pass CI but together break `main`. Why, and what's the fix?**
Classic "semantic merge conflict". Each PR tested against an older `main`. Fix:
- Require branches to be up to date before merge (GitHub: "Require branches to be up to date").
- Use **merge queues** (`merge_group` event) — GitHub serializes and re-tests PRs as a batch against latest main.
- Jenkins equivalent: a gatekeeper job that rebases + runs tests before merging.

**Q12. A self-hosted runner is exploited by a malicious fork PR. What went wrong?**
Likely the repo accepted `pull_request_target` triggering workflows that ran untrusted code with repo secrets. Fix: never run checkout of a fork's HEAD in `pull_request_target`; use `pull_request` (no secrets). Ephemeral runners per job; label-scoped (don't pool runners across repos); network-restricted; audit logs centralized.

**Q13. CI builds flaky in Docker-in-Docker. Alternatives?**
Prefer **BuildKit with Buildx** on the host or Kaniko/Buildah for rootless OCI builds. In Kubernetes runners, mount the host's containerd/Buildx socket instead of nested Docker. DinD is legitimate but adds a whole daemon per build — slower and racy.

**Q14. Design a release pipeline that supports two prod regions with staggered rollout and automatic rollback.**
1. Build once → artifact pinned by SHA.
2. Deploy region A → canary 5% → metrics gate (error rate, p99 latency, custom SLO) via Flagger/Argo Rollouts.
3. On pass, go to 25% → 100% in region A.
4. Soak timer (e.g., 30 min). Then start region B same canary pattern.
5. Each gate fail → automatic `kubectl rollout undo` or Argo Rollouts `abort`, PagerDuty page, deploy marker in Grafana.
6. Provenance + SBOM stored in artifact registry; audit log tied to commit SHA + approver identity.

**Q15. Your mono-repo pipeline needs to deploy only the services that changed. Approach?**
Use affected-graph tools (Nx, Turborepo, Bazel, Pants) or custom logic using `git diff --name-only $BASE..HEAD` + a `path → service` map. Compute the set of impacted services, fan out as matrix:

```yaml
jobs:
  diff:
    outputs: { services: ${{ steps.calc.outputs.services }} }
    steps: [ ... compute changed services ... ]
  build:
    needs: diff
    strategy: { matrix: { svc: ${{ fromJSON(needs.diff.outputs.services) }} } }
```

**Q16. A deploy requires DB migration but migrations can't be rolled back. How do you design the pipeline?**
Enforce **expand/contract** schema changes:
1. Deploy new code that works with old AND new schema.
2. Run migration separately (idempotent, forward-only).
3. Deploy code that uses only the new schema.
4. Later, remove old columns in a follow-up expand/contract cycle.

Pipeline: separate "migrate" job between "deploy-old-compatible" and "deploy-new" stages, with its own approval and safety checks (lock timeout, batch size limits).

**Q17. How do you prove supply-chain integrity end-to-end?**
- Pin all third-party actions and dependencies to SHAs.
- Generate SBOM at build (CycloneDX/SPDX) and sign (cosign).
- SLSA Level 3+ provenance from a hardened builder.
- Store signatures and attestations in registry (Sigstore, Rekor).
- Verify at deploy time: `cosign verify` + policy engine (OPA/Kyverno) blocks unsigned images from running.

**Q18. Jenkins controller load is high and restarts kill in-flight builds. Architectural fix?**
- Agent-based: controller only orchestrates; move all work to agents (static, Docker, K8s pods).
- Use Kubernetes plugin for ephemeral pod-per-build — no state on controller.
- Enable Pipeline Resume (default) and CloudBees Checkpoint if available.
- JVM tuning (G1GC, heap sized to peak concurrent builds).
- Job DSL / Configuration-as-Code (JCasC) so disaster recovery = reapply config from Git.

**Q19. You want pre-merge preview environments per PR. Design.**
On PR opened/synchronized: CI builds image, deploys to K8s namespace `pr-<N>`, Helm release with per-PR hostname (`pr-<N>.preview.example.com`) via wildcard DNS + ingress. GitHub comment with URL posted via `peter-evans/create-or-update-comment`. On PR closed: workflow destroys the namespace. Quotas + TTL safeguards prevent runaway cost.

**Q20. Post-mortem: a Jenkins Shared Library update deployed a wrong IAM role to prod. How do you prevent recurrence?**
Controls:
- Pin library version in Jenkinsfile (`@Library('x@v3.4.1')`) — not `@main`.
- Add library CI with unit tests + linting; publish only immutable tags.
- Required review on library PRs by SRE.
- Add a policy step (OPA / Conftest) that validates generated manifests against allow-listed IAM roles before apply.
- Prod deploys gated by change-ticket integration (ServiceNow/Jira) — pipeline refuses without an approved CR.
- Blameless post-mortem published; action items tracked to closure with owners and dates.

---

**End of Module 3.** Reply **"Next"** to continue with Module 4 — Containers & Orchestration (Docker, Compose, Kubernetes).
