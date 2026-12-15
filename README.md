# Adaptive Task & Triage Tracker

## Prerequisites and cluster

These instructions use Windows PowerShell and were tested with:

| Tool | Version |
| --- | --- |
| Git | 2.56.0.windows.1 |
| Python | 3.14.11 |
| Docker client and server | 29.10.2 |
| Minikube | 1.39.0 |
| kubectl | 1.36.1 |

The target cluster is a single-node Minikube cluster using the Docker driver,
containerd, and Kubernetes **v1.37.0**. Its default `standard` StorageClass is
provided by `k8s.io/minikube-hostpath`. Docker must be running, and internet
access is required to pull the application and PostgreSQL images.

Clone this repository and run the remaining commands from its root:

```powershell
git clone https://github.com/freebiepoints/TimeManagement-DevOps.git
Set-Location TimeManagement-DevOps
minikube start --profile minikube --driver=docker --kubernetes-version=v1.37.0
kubectl config use-context minikube
kubectl get nodes
kubectl get storageclass
```

Confirm the node is Ready at v1.37.0 and `standard` is the default StorageClass
before proceeding. Use a dedicated Minikube profile; the cleanup command below
deletes the entire `minikube` profile and all workloads in it.

## Obtain the published image

The application Deployment and database initialization Job reference this
published GHCR image by immutable digest:

```powershell
docker pull ghcr.io/freebiepoints/timemanagement-devops@sha256:5c0d9e67ae2f2c08a2d3ff58fa59dd3921c8b34ec95cb2ff411de9758930eec7
```

The image is publicly pullable. Minikube uses its own container runtime, so it
pulls the referenced image independently of the host Docker pull. If package
visibility changes, configure an image pull Secret without committing
credentials. Update the image digest in both `k8s\app.yaml` and
`k8s\init-db.yaml` when deploying a different release.

## Create the Secret and deploy

For a first deployment, create the namespace and non-sensitive configuration,
then generate the PostgreSQL Secret locally:

```powershell
kubectl apply -f k8s\namespace.yaml
kubectl apply -f k8s\configmap.yaml
.\k8s\create-secret.ps1
```

The script generates a random password in memory and sends it to Kubernetes
without printing it or writing it to a local file. It does not replace an
existing Secret. `k8s\secret.yaml.example` contains placeholders only; never
commit real values. Kubernetes Secrets are not encrypted merely by being
base64 encoded. Keep the existing Secret with its PVC: changing the Secret
alone does not change the password stored in PostgreSQL.

Deploy PostgreSQL, wait for it, initialize the schema, and then deploy the
application. Run these commands in order and stop if any command fails:

```powershell
kubectl apply -f k8s\postgres.yaml
kubectl -n timemanager rollout status statefulset/postgres --timeout=180s
kubectl apply -f k8s\init-db.yaml
kubectl -n timemanager wait --for=condition=complete job/timemanager-init-db --timeout=180s
kubectl apply -f k8s\app.yaml
kubectl -n timemanager rollout status deployment/timemanager --timeout=180s
```

The initialization Job must finish before the application starts. On later
deployments, reuse the existing Secret rather than running the creation script
again. For a new release requiring initialization, run a new Job with the
matching image before updating the Deployment.

## Verify the deployment

```powershell
kubectl -n timemanager get pods,services,pvc
kubectl -n timemanager get job timemanager-init-db
kubectl -n timemanager rollout status statefulset/postgres --timeout=180s
kubectl -n timemanager rollout status deployment/timemanager --timeout=180s
```

Expect two Ready application pods, one Ready PostgreSQL pod, a completed
initialization Job, Services, and a Bound PostgreSQL PVC.

## Access from the host

Keep this command running in a terminal:

```powershell
kubectl -n timemanager port-forward service/timemanager 18080:8000
```

Open `http://127.0.0.1:18080/`. Check readiness at
`http://127.0.0.1:18080/ready`; it returns 503 when the database is
unavailable. Stop port forwarding with Ctrl+C.

## Run tests

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

The tests use SQLite and do not require a running PostgreSQL server.

## Cleanup

To remove the application and PostgreSQL workloads while retaining the
database PVC and Secret:

```powershell
kubectl delete -f k8s\app.yaml
kubectl delete -f k8s\init-db.yaml
kubectl delete -f k8s\postgres.yaml
```

To delete the whole cluster, only after it is no longer needed:

```powershell
minikube delete --profile minikube
```

**Warning:** deleting the profile removes all its workloads and local persistent
data, including the PostgreSQL database, not just this application. Deleting the
namespace or PVC also destroys the database data.
