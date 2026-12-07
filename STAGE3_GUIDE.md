# Stage 3: Kubernetes Deployment Guide (Week 11 Checkpoint)

**Goal:** Deploy the Login Monitor service on a local Kubernetes cluster (**Minikube**) with **2 Replicas** sharing a **central PostgreSQL database** (backed by a PersistentVolumeClaim) behind a **NodePort Service**, demonstrating **Self-Healing**, **Horizontal Scaling**, and **Shared-State Consistency**.

---

## 1. Architecture
```
Host Browser / curl ──> Minikube NodePort (:30080)
                              │
                    [login-monitor-service] (Load Balancer)
                              │
            ┌─────────────────┴─────────────────┐
            ▼                                   ▼
   Pod 1 (login-monitor)               Pod 2 (login-monitor)
   Flask + Gunicorn :5000              Flask + Gunicorn :5000
            └─────────────────┬─────────────────┘
                              ▼
                    [postgres-service :5432]
                              │
                     [postgres Pod + PVC]
                  (Shared Persistent Storage)
```

---

## 2. Manifests (`k8s/`)
- `k8s/secret.yaml` — Stores `SECRET_KEY`, `ADMIN_USER`/`ADMIN_PASS`, `ANALYST_USER`/`ANALYST_PASS`, and `DATABASE_URL` in a Kubernetes Secret.
- `k8s/postgres.yaml` — Deploys a shared PostgreSQL 16 instance backed by `postgres-pvc` (1Gi PVC) and exposed internally via `postgres-service:5432`.
- `k8s/deployment.yaml` — Runs `replicas: 2` of `login-monitor:latest` with `/healthz` readiness/liveness probes and `envFrom: login-monitor-secret`.
- `k8s/service.yaml` — Exposes the app via `NodePort: 30080` (`externalTrafficPolicy: Local`).

---

## 3. Deployment Steps

1. **Start Minikube:**
   ```bash
   minikube start --driver=docker
   ```

2. **Build and load the local Docker image into Minikube:**
   *(Re-run `minikube image load` and `kubectl rollout restart` after every `Dockerfile` or `app.py` rebuild so Pods don't keep running a stale cached image.)*
   ```bash
   docker build -t login-monitor:latest .
   minikube image load login-monitor:latest
   ```

3. **Apply all Kubernetes manifests:**
   ```bash
   kubectl apply -f k8s/
   ```

4. **Wait for rollout and verify:**
   ```bash
   kubectl rollout status deployment/postgres
   kubectl rollout status deployment/login-monitor
   kubectl get pods,svc,pvc
   ```

5. **Access the Service:**
   ```bash
   minikube service login-monitor-service --url
   ```
   *(Or check health directly: `curl -s http://$(minikube ip):30080/healthz`)*

---

## 4. Week 11 Checkpoint Demos

### A) Self-Healing Demo (Delete a Pod — Data Survives)
1. List running pods:
   ```bash
   kubectl get pods -l app=login-monitor
   ```
2. Delete one pod:
   ```bash
   kubectl delete pod <pod-name>
   ```
3. Immediately check pods again — the **ReplicaSet** controller automatically creates a replacement pod to maintain `replicas: 2`, and all audit logs remain intact in PostgreSQL (`postgres-pvc`):
   ```bash
   kubectl get pods -l app=login-monitor
   ```

### B) Scaling Demo (2 → 4 Replicas)
```bash
kubectl scale deployment/login-monitor --replicas=4
kubectl get pods -l app=login-monitor
# Scale back to 2:
kubectl scale deployment/login-monitor --replicas=2
```

---

## 5. Checkpoint Questions & Answers
- **What replaced the deleted Pod?**
  > The **ReplicaSet** controller (managed by the Deployment) continuously compares the actual number of running Pods against `replicas: 2` and immediately creates a replacement Pod when one is deleted.
- **What does the Service do?**
  > The **Service** provides a stable virtual IP and port (`NodePort: 30080`) for ephemeral Pods and load-balances incoming traffic across all healthy Pod endpoints.
- **Why use a shared PostgreSQL Service instead of per-Pod SQLite?**
  > With per-Pod SQLite, alternating requests across 2+ replicas hit separate databases (splitting brute-force counts and losing logs when a Pod is deleted). A shared `postgres-service` ensures consistent brute-force detection and data persistence across all replicas.
