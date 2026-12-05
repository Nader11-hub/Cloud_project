# Stage 3: Kubernetes Deployment Guide (Week 11 Checkpoint)

**Goal:** Deploy the Login Monitor service on a local Kubernetes cluster (**Minikube**) with **2 Replicas**, expose it via a **Kubernetes Service (`NodePort`)**, and demonstrate **Self-Healing** and **Horizontal Scaling**.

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
```

---

## 2. Files
- `k8s/deployment.yaml` — Defines the `login-monitor` Deployment with `replicas: 2`, `/healthz` readiness/liveness probes, and `imagePullPolicy: IfNotPresent`.
- `k8s/service.yaml` — Exposes the Deployment as a `NodePort` Service on port `30080` (`targetPort: 5000`).

---

## 3. Deployment Steps

1. **Start Minikube:**
   ```bash
   minikube start --driver=docker
   ```

2. **Load the local Docker image into Minikube:**
   ```bash
   minikube image load login-monitor:latest
   ```

3. **Apply Kubernetes manifests:**
   ```bash
   kubectl apply -f k8s/deployment.yaml
   kubectl apply -f k8s/service.yaml
   ```

4. **Verify Pods & Service:**
   ```bash
   kubectl get pods,svc,deployment
   ```

5. **Access the Service:**
   ```bash
   minikube service login-monitor-service --url
   ```
   *(Or via `curl $(minikube ip):30080/healthz`)*

---

## 4. Week 11 Checkpoint Demos

### A) Self-Healing Demo (Delete a Pod)
1. List running pods:
   ```bash
   kubectl get pods -l app=login-monitor
   ```
2. Delete one pod:
   ```bash
   kubectl delete pod <pod-name>
   ```
3. Immediately check pods again — the **ReplicaSet** controller automatically creates a replacement pod to maintain `replicas: 2`:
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
  > The **ReplicaSet** controller (managed by the Deployment) continuously monitors the actual number of running Pods against the desired state (`replicas: 2`) and immediately creates a new Pod when one is deleted.
- **What does the Service do?**
  > The **Service** provides a stable virtual IP and port (`NodePort: 30080`) for the ephemeral Pods and load-balances incoming traffic across all healthy Pod endpoints.
