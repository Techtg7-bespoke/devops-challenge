# Notes

## Problems I found

### Application

- Unauthorized API requests returned HTTP 403 instead of the
  required HTTP 401.
- Authentication needed to fail closed when the configured
  API token was missing.
- Application code contained lint violations.
- Test coverage did not sufficiently cover authentication edge
  cases, environment configuration and readiness transitions.

### Dockerfile

- The original container setup needed runtime and security
  hardening.
- Production and development dependencies were not separated.
- Dependency versions needed explicit control.
- During container validation, Gunicorn encountered a control
  socket permission issue under the non-root user.

### CI

- The repository did not contain a working GitHub Actions workflow.
- There was no automated quality gate covering linting, unit
  tests, Docker builds and container runtime behavior.

### Kubernetes

- Deployment selectors did not match Pod labels.
- The Service selector did not match the application Pods.
- Container and Service target ports were inconsistent with
  the application port.
- The liveness probe used an incorrect endpoint and port.
- Readiness and startup probes were missing.
- The API token was hardcoded in the Deployment manifest.
- The image pull configuration was unsuitable for a locally
  built image in kind.
- Resource controls and container security settings were missing.

## What I changed and why

### Application

- Corrected authentication failures to return HTTP 401,
  preserving the documented API contract.
- Used constant-time comparison for token validation.
- Made authentication fail closed when no token is configured.
- Used monotonic time for readiness calculations.
- Extended unit tests to cover authentication, configuration,
  liveness and readiness behavior.

### Container

- Used a Python 3.11 slim image to reduce unnecessary packages.
- Separated production dependencies from development tooling.
- Pinned direct dependency versions for more consistent builds.
- Used Gunicorn as the production WSGI server.
- Configured a dedicated non-root user with UID/GID 10001.
- Added a Docker health check and restricted build context.
- Configured /tmp as writable runtime storage to support
  Gunicorn with a read-only root filesystem.
- Injected authentication secrets at runtime.

### CI

- Added GitHub Actions triggers for pushes and pull requests.
- Separated lint/test validation from Docker build and smoke tests.
- Made the Docker job depend on successful linting and tests.
- Added runtime checks for readiness, authentication, container
  security configuration and Docker health.
- Used generated, masked CI tokens instead of committed secrets.
- Added timeouts, concurrency controls and read-only permissions.
- Updated GitHub Actions dependencies to Node.js 24-compatible
  versions after observing deprecation annotations.

### Kubernetes

- Aligned Deployment selectors, Pod labels and Service selectors.
- Standardized application traffic on container port 8080.
- Used a ClusterIP Service on port 80.
- Added independent startup, liveness and readiness probes.
- Replaced the hardcoded token with a Kubernetes Secret reference.
- Configured two replicas and a rolling update strategy.
- Added resource requests and limits.
- Applied non-root execution, read-only filesystem, seccomp,
  dropped capabilities and disabled privilege escalation.
- Disabled unnecessary service account token mounting.
- Used bounded emptyDir storage for temporary runtime files.
- Selected local image loading to avoid registry dependencies
  and cloud costs for this exercise.

## How I verified it

### Application

    flake8 app tests
    pytest -v

Results:

- Linting passed.
- All 15 unit tests passed.

### Docker

    docker build -t pingboard:local .
    docker image ls pingboard:local
    docker logs pingboard
    docker exec pingboard id

Observed results:

- Docker image built successfully.
- Image content size: approximately 49.7 MB.
- Docker-reported disk usage: approximately 232 MB.
- Gunicorn listened on port 8080.
- Container health status became healthy.
- Runtime UID/GID: 10001.
- Read-only filesystem configuration verified.
- API_TOKEN was absent from image environment configuration.
- Readiness transitioned from HTTP 503 to HTTP 200.
- Liveness and authenticated API requests succeeded.

### CI

    gh run list --branch solution
    gh run watch --exit-status

A successful CI execution verified both the lint/unit-test
job and the Docker build/smoke-test job.

The initial successful implementation run was:

https://github.com/Techtg7-bespoke/devops-challenge/actions/runs/45987977725

The submission email will reference the successful run
corresponding to the final solution commit.

### Kubernetes

    kind load docker-image pingboard:local --name pingboard

    kubectl apply --dry-run=server -f k8s/
    kubectl apply -f k8s/
    kubectl rollout status deployment/pingboard --timeout=180s
    kubectl get deployments
    kubectl get pods -l app=pingboard
    kubectl get endpointslices \
      -l kubernetes.io/service-name=pingboard

Observed deployment output:

    NAME        READY   UP-TO-DATE   AVAILABLE
    pingboard   2/2     2            2

Observed Pod output:

    NAME                         READY   STATUS    RESTARTS
    pingboard-6d4fc6f6cf-t46h4   1/1     Running   0
    pingboard-6d4fc6f6cf-w7m8z   1/1     Running   0

Both Pods became ready within approximately 14 seconds.
Both remained ready with zero restarts after nearly six minutes.
The Service discovered two application endpoints on port 8080.

Runtime security verification:

    kubectl exec deployment/pingboard -- id
    kubectl exec deployment/pingboard -- touch /app/security-test
    kubectl exec deployment/pingboard -- sh -c \
      'touch /tmp/security-test && rm /tmp/security-test'

Results:

- Non-root UID/GID 10001 confirmed.
- Writing to /app failed with a read-only filesystem error.
- Writing to /tmp succeeded.

### API integration

Using:

    kubectl port-forward svc/pingboard 8080:80

Verified all six endpoint scenarios:

| Endpoint | Authentication | Observed |
|----------|----------------|----------|
| / | None | 200 |
| /healthz | None | 200 |
| /readyz | None, after startup | 200 |
| /api/checks | Missing | 401 |
| /api/checks | Invalid | 401 |
| /api/checks | Valid | 200 |

Application metadata and authenticated check data were returned
successfully.

Exact reproduction commands are provided in README.md.

## What I left out, and what I would do next

- Publish images to an authenticated registry and deploy using
  immutable image digests.
- Introduce automated dependency and container vulnerability
  scanning.
- Use external secret management and automated secret rotation.
- Add TLS, ingress and environment-specific network policies.
- Introduce centralized logs, metrics and alerting.
- Tune CPU and memory limits using measured workload behavior.
- Use multiple Kubernetes nodes and appropriate scheduling
  constraints for infrastructure-level availability.
- Consider a PodDisruptionBudget for production maintenance.
- Add automated Kubernetes integration tests to CI.
- Further strengthen dependency reproducibility using a
  fully resolved dependency lock file with hashes.

The local image loading strategy is intentional for this
exercise. Kubernetes Secrets are not a replacement for a
production secret management platform.

No optional stretch feature has been implemented. The focus
was on completing and validating the mandatory requirements.

## Tools and time

Tools used:

- Python 3.11
- Flask and Gunicorn
- pytest and flake8
- Docker
- kind and kubectl
- Git and GitHub CLI
- GitHub Actions
- VS Code and macOS terminal
- ChatGPT

AI assistance:

ChatGPT was used extensively to help analyze the initial
implementation, propose application fixes, generate and refine
unit tests, Docker configuration, GitHub Actions workflows,
Kubernetes manifests, troubleshooting commands and documentation.

The commands were executed locally and the implementation was
validated using actual test results, container logs, Kubernetes
rollout output and HTTP responses.

Time spent: Approximately 3 hours and 30 minutes

