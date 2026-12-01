# Project Proposal (D1)
**Course:** CET 322 — Introduction to Cloud Computing  
**Project Title:** One Service, Four Ways: Login Monitor & Brute-Force Detection System  
**Track:** Track D: Cybersecurity  
**Academic Year:** 2026/2027  
**Submission Date:** Week 9 Checkpoint  

---

## 1. Introduction & Project Scope
* **Introduction:** In modern cloud environments, authentication endpoints are primary targets for automated brute-force and credential-stuffing attacks. This project implements a lightweight, observable Security Operations Center (SOC) authentication gateway (**Login Monitor & Brute-Force Detection Service**) deployed across four progressive cloud paradigms: Virtual Machine, Docker Containers, Kubernetes, and Hybrid Cloud.
* **Problem:** Without real-time visibility and automated detection, repeated unauthorized access attempts go unnoticed until accounts are compromised.
* **Target Users:** Cloud System Administrators, SOC Analysts, and DevOps/SecOps engineers seeking an observable, zero-trust authentication monitoring layer.
* **Main Objectives & Planned Functionalities:**
  * Log every authentication attempt `(username, ip_address, user_agent, status, timestamp)` in SQLite.
  * Automatically flag IPs with **>= 3 failures within a 5-minute sliding window** as Active Threats and block further attempts.
  * Enforce **Role-Based Access Control (RBAC)** (`admin` full control with Block/Unblock/Clear vs. `analyst` read-only) and a **Zero-Trust UI** (metrics and audit logs hidden until login).
  * Expose cloud-native `/healthz` and authenticated `/api/logs` endpoints while guaranteeing data persistence across container restarts and pod deletions.

---

## 2. System Components (Two-Component Model)
The service adheres strictly to the required two-component architecture:

1. **Component 1 (Web Application & API):**
   * Built with **Python (Flask)** served via production WSGI server (**Gunicorn**).
   * Implements the authentication endpoint (`/login`), live SOC Dashboard UI, and REST endpoints (`/api/logs` and `/healthz`).
   * Evaluates authentication thresholds and tags hostile IP addresses in real time.
2. **Component 2 (Data Store):**
   * **SQLite Database** (`logins.db`) storing structured audit logs: `(id, username, ip_address, user_agent, status, timestamp)`.
   * Designed to support persistent volume mounting across Docker, Kubernetes, and Hybrid deployments.

---

## 3. Team Roles and Responsibilities
*(Team size: 5 members as defined in Section 6, Table 4)*

| Role | Team Member Name | Primary Responsibility |
|---|---|---|
| **Team Lead & Cloud Architect** | Nader (Team Lead) | Project planning, architecture design, Git repository management, TA coordination. |
| **Application & Security Developer** | *[Member 2]* | Application logic (`app.py`), database schema, brute-force sliding-window detection, RBAC. |
| **VM & Infrastructure Engineer** | *[Member 3]* | Stage 1 VM setup, Nginx reverse proxy configuration, Systemd service, Stage 4 DB VM. |
| **Container & DevOps Engineer** | *[Member 4]* | Stage 2 containerization, Dockerfile, Docker Compose, volume persistence, Docker networks. |
| **Kubernetes & Hybrid Integration Lead** | *[Member 5]* | Stage 3 Minikube cluster deployment, ReplicaSets, self-healing, Stage 4 hybrid integration, benchmarks. |

---

## 4. Architectural Overview (The Four Deployments)

```
[ Stage 1: Virtual Machine ]
Host Browser (localhost:8080) ──> [ VirtualBox VM (Ubuntu Server) ]
                                    ├── Nginx (Port 80) ── Reverse Proxy ──> Gunicorn:5000 (app.py)
                                    └── Data Store: SQLite (Local Disk)

[ Stage 2: Containers ]
Client Request ──> Docker Bridge Network
                    ├── Container 1: Web App (Gunicorn/Flask)
                    └── Container 2 / Volume: Persistent Database Storage

[ Stage 3: Kubernetes ]
Client Traffic ──> K8s Service (NodePort/ClusterIP)
                    └── K8s Deployment (2 Replicas, Auto-healing & Scaling to 4)

[ Stage 4: Hybrid Architecture ]
Client ──> K8s Cluster (Web App Deployment in Containers)
              └── Network Connection (IP Address) ──> Dedicated Ubuntu VM (Isolated Database)
```

---

## 5. Expected Milestones
* **Week 9:** Proposal submission and approval (Checkpoint D1).
* **Week 10:** Stage 1 (VM + Nginx) and Stage 2 (Docker Container & Volume) completion.
* **Week 11:** Stage 3 (Kubernetes Deployment, 2 replicas, self-healing demonstration).
* **Week 12:** Stage 4 (Hybrid integration) and comparison measurements (Table 7).
* **Week 13:** Technical report submission, backup video recording, and final presentation.
