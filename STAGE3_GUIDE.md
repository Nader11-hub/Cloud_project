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
- `k8s/secret.yaml.example` — Template for `login-monitor-secret` (real secrets are created out-of-band via `kubectl create secret` and never committed to Git; `.example` extension prevents `kubectl apply -f k8s/` from overwriting it).
- `k8s/postgres.yaml` — Deploys a shared PostgreSQL 16 instance (`strategy: Recreate`, `PGDATA=/var/lib/postgresql/data/pgdata`) backed by `postgres-pvc` (1Gi PVC) and exposed internally via `postgres-service:5432`.
- `k8s/deployment.yaml` — Runs `replicas: 2` of `login-monitor:latest` with `/healthz` liveness probe (process only), `/readyz` readiness probe (DB check), and `envFrom: login-monitor-secret`.
- `k8s/service.yaml` — Exposes the app via `NodePort: 30080`.

---

## 3. Deployment Steps

1. **Start Minikube:**
   ```bash
   minikube start --driver=docker
   ```

2. **Create the Kubernetes Secret (never commit real credentials):**
   ```bash
   kubectl create secret generic login-monitor-secret \
     --from-literal=SECRET_KEY="$(openssl rand -hex 32)" \
     --from-literal=ADMIN_USER=admin \
     --from-literal=ADMIN_PASS=cloud \
     --from-literal=ANALYST_USER=analyst \
     --from-literal=ANALYST_PASS=view123 \
     --from-literal=POSTGRES_USER=loginmon \
     --from-literal=POSTGRES_PASSWORD=cloudsec \
     --from-literal=POSTGRES_DB=loginmon \
     --from-literal=DATABASE_URL="postgresql://loginmon:cloudsec@postgres-service:5432/loginmon"
   ```

3. **Build and load the local Docker image into Minikube:**
   *(Re-run `minikube image load` and `kubectl rollout restart` after every `Dockerfile` or `app.py` rebuild so Pods don't keep running a stale cached image.)*
   ```bash
   docker build -t login-monitor:latest .
   minikube image load login-monitor:latest
   ```

4. **Apply all Kubernetes manifests:**
   ```bash
   kubectl apply -f k8s/
   ```

5. **Wait for rollout and verify:**
   ```bash
   kubectl rollout status deployment/postgres
   kubectl rollout status deployment/login-monitor
   kubectl get pods,svc,pvc
   ```

6. **Access & Verify Readiness:**
   ```bash
   minikube service login-monitor-service --url
   curl -s http://$(minikube ip):30080/readyz
   # {"db":"postgres","service":"login-monitor","status":"ready"}
   ```

### Recovery Command (If You Block Your Own IP During Demo)
```bash
kubectl exec deployment/postgres -- psql -U loginmon -d loginmon -c "DELETE FROM blocked_ips; UPDATE login_logs SET cleared=1 WHERE status='FAILED';"
```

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
