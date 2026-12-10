# 🛡️ Cloud Security: Login Monitor & Brute-Force Detection Service

**CET 322 — Introduction to Cloud Computing | Track D: Cybersecurity**

---

## 1. Introduction

In modern cloud environments, web services and authentication endpoints are primary targets for automated cyberattacks, particularly brute-force and credential-stuffing attacks. Without real-time visibility and automated detection, repeated unauthorized access attempts can go unnoticed until a system is compromised.

This project, **"One Service, Four Ways: Login Monitor & Brute-Force Detection Service,"** addresses this challenge by implementing a lightweight, observable Security Operations Center (SOC) authentication gateway. Built with **Python (Flask)**, **Gunicorn**, **SQLite**, and **Nginx**, the same two-component service is deployed and evaluated across four progressive cloud paradigms: **Virtual Machine (VM)**, **Docker Containers**, **Kubernetes**, and a **Hybrid Cloud** architecture.

---

## 2. Project Scope

### Main Objectives
- **Real-Time Threat Detection:** Automatically monitor all login attempts and detect potential brute-force attacks using a sliding-window threshold mechanism.
- **Access Control & Zero-Trust Visibility:** Protect sensitive security metrics and audit logs behind authenticated sessions with distinct user privilege levels.
- **Cloud Portability & Data Persistence:** Demonstrate how the same cybersecurity service transitions from traditional virtualization (VM) to containerized (Docker) and orchestrated (Kubernetes) environments while ensuring audit data survives restarts and pod deletions.
- **Architectural & Performance Comparison:** Evaluate startup time, resource usage (RAM/disk), and fault recovery across all four deployment stages.

### Planned Functionalities
1. **Authentication & Audit Logging (`/login`):**
   - Logs every login attempt into a structured SQLite database (`logins.db`), capturing username, client IP address, user agent, status (`SUCCESS`, `FAILED`, or `BLOCKED`), and UTC timestamp.
2. **Automated Brute-Force Detection (5-Minute Sliding Window):**
   - Continuously analyzes failed authentication records over the past 5 minutes and automatically flags any IP address with **3 or more failed attempts** as an **Active Threat**.
3. **Active IP Mitigation (Block / Unblock):**
   - Automatically rejects subsequent login attempts from blocked IPs (`BLOCKED` policy).
   - Provides administrators with manual **Block IP** and **Unblock IP** controls to enforce or lift IP restrictions in real time.
4. **Role-Based Access Control (RBAC) & Zero-Trust Dashboard:**
   - **Unauthenticated Users:** Only see the authentication terminal; all statistics, threat panels, and audit logs remain hidden (`AUTHENTICATION REQUIRED`).
   - **SOC Analyst (`analyst` / `view123`):** Read-only access to view live metrics, active threats, and filterable audit logs.
   - **Administrator (`admin` / `cloud`):** Full control, including blocking/unblocking IPs and clearing audit logs.
5. **Observability & Cloud-Native Endpoints:**
   - `/healthz`: Health-check endpoint for Docker and Kubernetes liveness/readiness probes.
   - `/api/logs`: Authenticated JSON endpoint exposing recent security events.
6. **Multi-Stage Cloud Deployment:**
   - **Stage 1 (VM):** Ubuntu Server VM with Nginx reverse proxy, Gunicorn systemd service, and UFW firewall (`http://localhost:8080`).
   - **Stage 2 (Containers):** Containerized Flask/Gunicorn app via `Dockerfile` and `docker-compose.yml` with a persistent Docker named volume (`http://localhost:5050`).
   - **Stage 3 (Kubernetes):** Multi-replica Deployment behind a Kubernetes Service on Minikube demonstrating self-healing and scaling.
   - **Stage 4 (Hybrid):** Application pods running on Kubernetes connected over the network to the isolated database hosted on the VM.

---

## 3. Project Structure
- `app.py` — Flask application, SQLite integration, RBAC, IPS blocking, and SOC Dashboard UI.
- `requirements.txt` — Python dependencies (`Flask`, `Werkzeug`, `gunicorn`).
- `deploy_vm.sh` — Automated Stage 1 deployment script for Ubuntu Server + Nginx + Gunicorn + Systemd.
- `Dockerfile` & `.dockerignore` — Container image build specification with `/healthz` healthcheck.
- `docker-compose.yml` — Stage 2 container orchestration with persistent named volume (`cloud_project_pg_volume`).
- `render.yaml` — Cloud Blueprint configuration.
- `PROJECT_PROPOSAL.md` & `PROJECT_PROPOSAL.pdf` — Week 9 Deliverable (D1).
- `STAGE1_GUIDE.md` — Stage 1 (VM) setup and verification guide.
- `STAGE2_GUIDE.md` — Stage 2 (Docker & Containers) setup and verification guide.
- `k8s/` (`deployment.yaml`, `postgres.yaml`, `service.yaml`, `secret.yaml.example`) & `STAGE3_GUIDE.md` — Stage 3 (Kubernetes / Minikube) manifests and guide.
- `k8s/hybrid/` (`deployment.yaml`, `service.yaml`, `secret.yaml.example`) & `STAGE4_GUIDE.md` — Stage 4 (Hybrid Cloud: K8s Pods + VM PostgreSQL) manifests and guide.

---

## 4. Deployment Stages
- ✅ **Stage 1: Virtual Machine** — See [STAGE1_GUIDE.md](STAGE1_GUIDE.md) (`http://localhost:8080`)
- ✅ **Stage 2: Containers (Docker)** — See [STAGE2_GUIDE.md](STAGE2_GUIDE.md) (`http://localhost:5050`)
- ✅ **Stage 3: Kubernetes (Minikube)** — See [STAGE3_GUIDE.md](STAGE3_GUIDE.md) (`http://192.168.49.2:30080`)
- ✅ **Stage 4: Hybrid Cloud (K8s + VM DB)** — See [STAGE4_GUIDE.md](STAGE4_GUIDE.md) (`http://192.168.49.2:30081`)
