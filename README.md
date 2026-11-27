# CloudAid DevOps Engineer: take-home challenge

Thanks for applying. This is a short, practical exercise that looks like the work
you would do with us: someone hands you a small service whose delivery setup
"mostly works", and you make it production-ready.

- **Time box:** 3 to 4 hours. Please don't spend more. Unfinished parts are fine
  if you explain them in `NOTES.md`.
- **Deadline:** 5 calendar days from the email that sent you here.
- **Cost:** nothing. Everything runs locally and on free GitHub Actions. You do
  not need a cloud account.

## The service

`pingboard` is a tiny Flask API.

| Endpoint          | Behaviour                                                                 |
| ----------------- | ------------------------------------------------------------------------- |
| `GET /`           | Service name, version (`APP_VERSION`), environment (`APP_ENV`)            |
| `GET /healthz`    | Liveness. `200 {"status":"ok"}` whenever the process is up                |
| `GET /readyz`     | Readiness. `503` for the first `STARTUP_DELAY_SECONDS` seconds, then `200` |
| `GET /api/checks` | Needs `Authorization: Bearer <API_TOKEN>`. `200` with data, otherwise **`401`** |

Configuration is by environment variable: `PORT` (default `8080`), `APP_ENV`,
`APP_VERSION`, `STARTUP_DELAY_SECONDS`, `API_TOKEN`.

This table is the spec. Where the code and the table disagree, the table wins.

Run it locally:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
API_TOKEN=dev python app/main.py
pytest
```

## Your task

The `Dockerfile`, the CI workflow and the Kubernetes manifests in this repo all
have deliberate problems. Some stop things from working at all, some only show
up when you actually run them, and some "work" but would not survive a
production review. **Finding them is part of the task, so we don't list them.**

### Part 1: Container

Make the image something you would be comfortable running in production.

Done when: `docker build` succeeds, `docker run` serves `/healthz` on port
`8080`, and neither the image nor the git history you add contains a secret.

### Part 2: CI

Make `.github/workflows/ci.yml` a pipeline you would trust.

Done when: it runs on pushes and pull requests in **your fork**, it goes red
when a test or lint check fails, it goes green on your final commit, and it
builds the image. (Enable Actions in your fork's *Actions* tab first.)

### Part 3: Kubernetes

Make the manifests in `k8s/` deploy cleanly to a fresh local cluster
([kind](https://kind.sigs.k8s.io/) or minikube).

Done when, on a fresh cluster:

```bash
kubectl apply -f k8s/
kubectl rollout status deploy/pingboard
kubectl port-forward svc/pingboard 8080:80
curl localhost:8080/healthz
curl -H "Authorization: Bearer <token>" localhost:8080/api/checks
```

all work, pods become Ready and stay at 0 restarts, and the manifests are what
you would accept in a production review. If your setup needs extra steps
(loading the image into kind, creating a Secret), document the exact commands.

### Part 4: NOTES.md

Fill in `NOTES.md`. We read this first. Keep it short and specific.

### Optional stretch (pick at most one)

Only if you have time left inside the time box: autoscaling, Kustomize or Helm
packaging, image scanning or signing in CI, or a `/metrics` endpoint with a
scrape config. One done well beats three half done.

## Rules

1. **Fork** this repo to your own GitHub account. Work on a branch named
   `solution`.
2. Commit as you go with meaningful messages. We read the history, so please
   don't squash it into one commit.
3. **Do not open a pull request against this repository.** Your fork is your
   submission.
4. Any tools are allowed, including AI assistants. Say what you used in
   `NOTES.md`. In the next interview we will ask you to walk through your
   changes and extend them live, so only submit what you understand.
5. Don't change the API behaviour described in the table above.

## Submitting

Reply to the email that sent you here with:

1. The link to your fork, branch `solution`.
2. A link to a green Actions run on that branch.
3. Roughly how long you spent.

We will reply within 5 working days either way.

---

# Solution Implementation Guide

## Overview

The solution provides a hardened Flask API running on Gunicorn,
a reproducible Docker image, automated CI validation, and a
secure Kubernetes deployment.

## Prerequisites

- Python 3.11
- Docker
- kind
- kubectl
- Git
- GitHub CLI (optional, for checking CI runs)

## Architecture

    Client
      |
      v
    Kubernetes Service (ClusterIP, port 80)
      |
      +------------------------+
      |                        |
      v                        v
    Pingboard Pod 1          Pingboard Pod 2
    Gunicorn :8080           Gunicorn :8080
      |                        |
    Flask API                Flask API

Both replicas receive the API token through a Kubernetes Secret.
Readiness probes prevent traffic from reaching applications
before they are ready.

## 1. Local Development

Create and activate a virtual environment:

    python3.11 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

Run linting and unit tests:

    flake8 app tests
    pytest -v

Generate a local runtime token:

    export PINGBOARD_TOKEN="$(openssl rand -hex 24)"

Start the application:

    API_TOKEN="$PINGBOARD_TOKEN" \
    APP_ENV=development \
    APP_VERSION=1.0.0 \
    STARTUP_DELAY_SECONDS=10 \
    python app/main.py

The application listens on port 8080 by default.

Stop the local application before starting Docker or
Kubernetes port-forwarding on the same port.

## 2. Docker Build and Run

Build the image:

    docker build -t pingboard:local .

Generate a runtime token if one is not already configured:

    export PINGBOARD_TOKEN="$(openssl rand -hex 24)"

Run the container:

    docker run -d \
      --name pingboard \
      -p 127.0.0.1:8080:8080 \
      --read-only \
      --tmpfs /tmp:rw,nosuid,nodev,size=64m \
      --cap-drop ALL \
      --security-opt no-new-privileges:true \
      -e API_TOKEN="$PINGBOARD_TOKEN" \
      -e APP_ENV=production \
      -e APP_VERSION=1.0.0 \
      -e STARTUP_DELAY_SECONDS=10 \
      pingboard:local

Inspect the container:

    docker ps
    docker logs pingboard
    docker exec pingboard id

Check application health:

    curl -i http://localhost:8080/healthz

Check readiness:

    curl -i http://localhost:8080/readyz

Readiness initially returns HTTP 503 and transitions to
HTTP 200 after the configured startup delay.

Check authenticated access:

    curl -i \
      -H "Authorization: Bearer $PINGBOARD_TOKEN" \
      http://localhost:8080/api/checks

Remove the standalone container before Kubernetes testing:

    docker rm -f pingboard

### Container Security

- Python slim base image.
- Explicitly versioned direct dependencies.
- Separate production and development dependencies.
- Gunicorn instead of the Flask development server.
- Non-root runtime using UID and GID 10001.
- Docker health check.
- Read-only filesystem support.
- Runtime secret injection.
- Restricted Linux capabilities.
- Writable temporary storage under /tmp.
- Docker build context excludes unnecessary files.

## 3. Kubernetes Deployment

Create a fresh local cluster:

    kind create cluster --name pingboard

Confirm the Kubernetes context:

    kubectl config current-context

Expected context: kind-pingboard.

Build the image if not already built:

    docker build -t pingboard:local .

Load the image into kind:

    kind load docker-image pingboard:local --name pingboard

The deployment uses imagePullPolicy: Never because the image
is loaded directly into the local cluster.

Generate a runtime API token:

    export PINGBOARD_TOKEN="$(openssl rand -hex 24)"

Create the Kubernetes Secret:

    kubectl create secret generic pingboard-secret \
      --from-literal=API_TOKEN="$PINGBOARD_TOKEN" \
      --dry-run=client -o yaml | kubectl apply -f -

Validate the manifests:

    kubectl apply --dry-run=server -f k8s/

Deploy the application:

    kubectl apply -f k8s/

Wait for the rollout:

    kubectl rollout status deployment/pingboard --timeout=180s

Inspect the deployment:

    kubectl get deployments
    kubectl get pods -l app=pingboard
    kubectl get svc
    kubectl get endpointslices \
      -l kubernetes.io/service-name=pingboard

Expected state:

- Two available and ready replicas.
- Zero container restarts.
- ClusterIP Service listening on port 80.
- Application containers listening on port 8080.
- Two application endpoints.

### Kubernetes Probes

| Probe | Endpoint | Purpose |
|-------|----------|---------|
| Startup | /healthz | Allow the application process to initialize |
| Liveness | /healthz | Detect an unhealthy application process |
| Readiness | /readyz | Prevent traffic before application readiness |

### Kubernetes Security

- Non-root execution.
- Read-only root filesystem.
- Privilege escalation disabled.
- All Linux capabilities dropped.
- RuntimeDefault seccomp profile.
- Service account token automount disabled.
- CPU and memory requests and limits.
- Kubernetes Secret references for API authentication.
- Bounded temporary storage using emptyDir.

## 4. Kubernetes API Verification

In terminal 1, start port-forwarding:

    kubectl port-forward svc/pingboard 8080:80

Keep this terminal running throughout the tests.

In terminal 2, retrieve the token without printing it.

On macOS:

    export PINGBOARD_TOKEN="$(kubectl get secret pingboard-secret \
      -o jsonpath='{.data.API_TOKEN}' | base64 -D)"

On Linux:

    export PINGBOARD_TOKEN="$(kubectl get secret pingboard-secret \
      -o jsonpath='{.data.API_TOKEN}' | base64 -d)"

Run the endpoint tests:

    curl -i http://localhost:8080/

    curl -i http://localhost:8080/healthz

    curl -i http://localhost:8080/readyz

    curl -i http://localhost:8080/api/checks

    curl -i \
      -H "Authorization: Bearer invalid-token" \
      http://localhost:8080/api/checks

    curl -i \
      -H "Authorization: Bearer $PINGBOARD_TOKEN" \
      http://localhost:8080/api/checks

Expected results:

| Endpoint | Authentication | HTTP status |
|----------|----------------|-------------|
| / | None | 200 |
| /healthz | None | 200 |
| /readyz | None, after startup | 200 |
| /api/checks | Missing | 401 |
| /api/checks | Invalid | 401 |
| /api/checks | Valid | 200 |

### Runtime Security Verification

Verify non-root execution:

    kubectl exec deployment/pingboard -- id

Expected UID and GID: 10001.

Verify the root filesystem is read-only:

    kubectl exec deployment/pingboard -- touch /app/security-test

This command is expected to fail with a read-only filesystem error.

Verify writable temporary storage:

    kubectl exec deployment/pingboard -- sh -c \
      'touch /tmp/security-test && rm /tmp/security-test'

## 5. Continuous Integration

The GitHub Actions workflow runs on pushes and pull requests.

The pipeline contains two dependent jobs:

1. Lint and unit tests.
2. Docker build and runtime smoke tests.

The Docker job runs only after linting and unit tests succeed.

The pipeline verifies:

- Python linting.
- Application unit tests.
- Docker image build.
- Readiness transition from HTTP 503 to HTTP 200.
- Liveness during the startup delay.
- Missing and invalid authentication returning HTTP 401.
- Valid authentication returning HTTP 200.
- Non-root container execution.
- Read-only container filesystem configuration.
- Absence of API_TOKEN in image environment configuration.
- Docker health status.

CI generates an ephemeral token at runtime and masks it in logs.
Container logs are collected and containers are removed after
execution, including failed runs.

The workflow uses read-only repository permissions, job timeouts,
dependency caching and concurrency controls.

View CI results:

    gh run list --branch solution
    gh run watch --exit-status

## 6. Configuration Reference

| Variable | Purpose |
|----------|---------|
| PORT | Application port, default 8080 |
| APP_ENV | Application environment |
| APP_VERSION | Application version |
| STARTUP_DELAY_SECONDS | Simulated readiness delay |
| API_TOKEN | Runtime authentication secret |

Do not commit actual API tokens or embed them in Docker images.

## 7. Cleanup

Stop port-forwarding with Ctrl+C in the forwarding terminal.

Remove Kubernetes resources:

    kubectl delete -f k8s/
    kubectl delete secret pingboard-secret

Delete the local cluster if no longer required:

    kind delete cluster --name pingboard

Remove the token from the current shell:

    unset PINGBOARD_TOKEN

## Production Considerations

This solution targets the local challenge environment.

For a production deployment, additional considerations include
an authenticated image registry, immutable image references,
external secret management, TLS, centralized observability,
network policies, vulnerability management and resource tuning
based on measured application performance.

Two replicas on a single-node kind cluster provide application
replication but not node-level high availability.

