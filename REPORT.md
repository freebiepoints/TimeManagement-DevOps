# DevOps and CI/CD Project Report

## Application and Architecture

The Adaptive Task & Triage Tracker is a two-tier application for managing
tasks, schedules, and triage logs. In the future, this could be part of a
larger time management and goal tracker application where an AI agent finds
space in the schedule for new tasks or reschedules missed tasks and goals.
A calendar UI element was added as a visual aid.The current application 
does not include an AI agent.

I used FastAPI for the browser interface and API, and PostgreSQL for storing
the records. I deployed the application to a single-node Minikube cluster
using the Docker driver and Kubernetes v1.37.0.

```text
Browser on host
    |
kubectl port-forward
    |
ClusterIP Service
    |
FastAPI Deployment (2 replicas) <-- ConfigMap + Secret
    |
PostgreSQL StatefulSet (1 replica)
    |
PersistentVolumeClaim (1 GiB, standard)
```

The initialization job to creates the database tables before starting the
application deployment. A ConfigMap holds the non-sensitive database settings,
and a locally generated Kubernetes Secret holds the database password. The
application uses `/healthz` to check if it is running and `/ready` to check
the database connection. The app pods also have CPU and memory requests and
limits.
Screenshots [09](evidence/09-cluster-ready.png),
[10](evidence/10-k8s-running.png), [11](evidence/11-config-secret.png), and
[12](evidence/12-probes-resources.png) show the cluster, running pods,
configuration, probes, and resource settings.

## Build, Security, and Delivery

I used a multi-stage Dockerfile with the Python 3.14.11 slim image. It installs
the runtime dependencies in a virtual environment and runs the final container
as user ID 10001 instead of root. The build and non-root process are shown
in [03](evidence/03-image-build.png) and [04](evidence/04-nonroot.png).
The local application and test run are shown in
[01](evidence/01-local-app.png) and [02](evidence/02-tests-pass.png). All 10
tests passed, with one deprecation warning. The unit tests use SQLite, so I
also checked the deployed application with PostgreSQL.

I set up GitHub Actions to run Ruff and pytest on pull requests to `main` and
pushes to `main`. If those checks pass, the workflow builds the image and scans
it with Trivy. A critical vulnerability blocks the image job and prevents it
from being published. When a push to `main` passes, the scanned image is
published to GitHub Container Registry (GHCR). Only the publishing job has
package-write permission.

Screenshots [05](evidence/05-ci-pass.png), [06](evidence/06-ci-fail-gate.png),
[07](evidence/07-security-scan.png), and [08](evidence/08-registry-image.png)
show a passing run, an intentionally failed test, the security scan, and the
published package. The failed test caused the later jobs to be skipped.

The captured Trivy summary for the Debian image shows zero critical findings,
but it also shows 48 high-severity findings out of 200 findings across all
listed severities. The workflow only blocks critical findings, so the high
findings still need to be reviewed and fixed when possible. Scan results can
change as the vulnerability database is updated. GHCR tags use the source
commit SHA, but a tag can be overwritten. For that reason, the Kubernetes
manifests use an image digest to identify the image.

## Failure, Recovery, and Operations

I ran two app replicas behind a ClusterIP Service. To test recovery, I deleted
one app pod while sending readiness requests through the Service. The captured
requests returned HTTP 200, and Kubernetes brought the Deployment back to two
Ready replicas
([14](evidence/14-zero-downtime.png), [15](evidence/15-self-healing.png)).
In another test, 160 readiness checks at about 0.25-second intervals also
showed no failures. This does not prove that there was no interruption between
the checks.

I also read task 1 through the application, deleted the PostgreSQL pod, and
waited for the StatefulSet to replace it. The replacement had a different pod
UID, the PVC was still Bound, and I could read the same task again
([13](evidence/13-pvc-bound.png), [16](evidence/16-data-persistence.png)).
This showed that the data survived a pod replacement. It did not test losing
the Minikube node or its storage. Because there is only one PostgreSQL replica,
database-backed readiness can fail briefly while the database is restarting.

The operational screenshot shows application logs, Deployment details, and
Events ([17](evidence/17-operations.png)). It includes readiness warnings
after the database replacement and successful readiness responses. The Metrics
API was unavailable when I checked, so I could not demonstrate `kubectl top`.

## Troubleshooting and Trade-offs

One issue I ran into was a failed GHCR image push. The workflow login succeeded,
but the registry denied the push. The job had `packages: write`, and a retry
published successfully. I did not determine the reason for the first denial.
There was also a Docker credential-storage warning, which was separate from the
push failure.

For this class project, I chose a small local setup rather than a 
production-ready cluster. The two app replicas can recover from one app pod 
failing, but there are still failure points with the single Minikube node, single
PostgreSQL replica, and local storage. The Secret creation script keeps the
password out of the repository, but base64 encoding does not encrypt a Kubernetes
Secret.

The Python base image uses a version tag, and the direct dependencies are
pinned. The base tag and transitive dependencies can still change, so more
pinning would be needed for fully reproducible builds. I verified a clean clone
on another device.
