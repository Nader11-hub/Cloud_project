# Stage 4: Hybrid Cloud Architecture Guide (Week 12 Checkpoint)

**Goal:** Run the **Login Monitor** web application as **2 Replicas on Kubernetes (Minikube)** while isolating the **PostgreSQL database on the Virtual Machine (`cloud-vm`)**. Data read and written by Kubernetes Pods persists on the VM even when all Kubernetes Pods are deleted.

---

## 1. Architecture
```
Host Browser ──> Minikube NodePort (:30081)
                        │
          [login-monitor-hybrid-service]
                        │
        ┌───────────────┴───────────────┐
        ▼                               ▼
  K8s Pod 1 (Flask)               K8s Pod 2 (Flask)
        └───────────────┬───────────────┘
                        │  DATABASE_URL -> host.minikube.internal:5432
                        ▼
        [VirtualBox NAT Port Forward :5432 -> :5432]
                        │
                        ▼
       [cloud-vm (Ubuntu 24.04) — PostgreSQL 16]
            (UFW allows 22, 80, 5432)
```

---

## 2. Files (`k8s/hybrid/`)
- `k8s/hybrid/secret.yaml.example` — Template for `login-monitor-hybrid-secret` pointing `DATABASE_URL` to the VM database (`postgresql://loginmon:<DB_PASS>@host.minikube.internal:5432/loginmon`).
- `k8s/hybrid/deployment.yaml` — Runs `replicas: 2` of `login-monitor:latest` with `/healthz` (liveness) and `/readyz` (readiness against the VM PostgreSQL).
- `k8s/hybrid/service.yaml` — Exposes the Hybrid app on `NodePort: 30081`.

---

## 3. Setup & Deployment Steps

1. **Ensure `cloud-vm` has PostgreSQL running and port `5432` forwarded:**
   ```bash
   VBoxManage modifyvm "cloud-vm" --natpf1 "postgres,tcp,,5432,,5432"
   VBoxManage startvm "cloud-vm" --type headless
   ```

2. **Create the Hybrid Kubernetes Secret (never commit real passwords):**
   ```bash
   kubectl create secret generic login-monitor-hybrid-secret \
     --from-literal=SECRET_KEY="$(openssl rand -hex 32)" \
     --from-literal=ADMIN_USER=admin \
     --from-literal=ADMIN_PASS=cloud \
     --from-literal=ANALYST_USER=analyst \
     --from-literal=ANALYST_PASS=view123 \
     --from-literal=DATABASE_URL="postgresql://loginmon:cloudsec@host.minikube.internal:5432/loginmon"
   ```

3. **Apply Hybrid Kubernetes manifests:**
   ```bash
   kubectl apply -f k8s/hybrid/
   kubectl rollout status deployment/login-monitor-hybrid
   ```

4. **Verify Readiness & Connectivity to VM:**
   ```bash
   curl -s http://$(minikube ip):30081/readyz
   # {"db":"postgres","service":"login-monitor","status":"ready"}
   ```

---

## 4. Week 12 Checkpoint Demo (Data Survives Pod Deletion)

1. **Send a login request through the Kubernetes Hybrid Service (`:30081`):**
   * Open `http://192.168.49.2:30081` (or `minikube service login-monitor-hybrid-service --url`) and sign in.
2. **Verify the row was written to PostgreSQL inside `cloud-vm`:**
   ```bash
   ssh -p 2222 ubuntu@127.0.0.1 "PGPASSWORD=cloudsec psql -h 127.0.0.1 -U loginmon -d loginmon -c 'SELECT id, username, ip_address, status FROM login_logs ORDER BY id DESC LIMIT 5;'"
   ```
3. **Delete ALL Hybrid Kubernetes Pods:**
   ```bash
   kubectl delete pod -l app=login-monitor-hybrid
   kubectl wait --for=condition=Ready pod -l app=login-monitor-hybrid --timeout=60s
   ```
4. **Verify data is still intact:**
   * Refresh `http://192.168.49.2:30081` or re-run the `psql` query on `cloud-vm` — every record survives because state lives on the VM, not inside the Pods.

---

## 5. Checkpoint Questions & Answers
- **Why is the database on a virtual machine?**
  > Stateful databases benefit from stable, isolated VM storage, backups, and dedicated resource allocation, while stateless application Pods on Kubernetes can scale up/down or be replaced freely without risking database corruption or data loss.
- **How does the application find it?**
  > Through the `DATABASE_URL` environment variable injected from `login-monitor-hybrid-secret`, pointing to `host.minikube.internal:5432` (routed via VirtualBox NAT port forwarding `5432→5432` to PostgreSQL inside `cloud-vm`).
