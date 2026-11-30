#!/usr/bin/env python3
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

OUTPUT_PATH = "/home/r3d_nader/Documents/cloud/Cloud_project/PROJECT_PROPOSAL.pdf"
W, H = A4  # 595.27 x 841.89 pt

c = canvas.Canvas(OUTPUT_PATH, pagesize=A4)
c.setTitle("CET 322 Project Proposal - Login Monitor (Track D: Cybersecurity)")

# Palette
NAVY      = colors.HexColor("#0f172a")
SLATE     = colors.HexColor("#1e293b")
CYAN      = colors.HexColor("#0284c7")
CYAN_LT   = colors.HexColor("#e0f2fe")
INDIGO    = colors.HexColor("#4f46e5")
INDIGO_LT = colors.HexColor("#eef2ff")
EMERALD   = colors.HexColor("#059669")
EMERALD_LT= colors.HexColor("#ecfdf5")
AMBER     = colors.HexColor("#d97706")
AMBER_LT  = colors.HexColor("#fffbeb")
BORDER    = colors.HexColor("#cbd5e1")
BG_LIGHT  = colors.HexColor("#f8fafc")
TEXT_DARK = colors.HexColor("#0f172a")
TEXT_MUTED= colors.HexColor("#475569")

styles = getSampleStyleSheet()

def draw_round_box(x, y, w, h, r=6, fill=colors.white, stroke=BORDER, stroke_w=0.8):
    c.setFillColor(fill)
    if stroke:
        c.setStrokeColor(stroke)
        c.setLineWidth(stroke_w)
    c.roundRect(x, y, w, h, r, stroke=1 if stroke else 0, fill=1 if fill else 0)

def draw_pill(x, y, text, bg, fg, font_size=7.5):
    c.setFont("Helvetica-Bold", font_size)
    tw = c.stringWidth(text, "Helvetica-Bold", font_size)
    pw = tw + 14
    ph = 14
    c.setFillColor(bg)
    c.roundRect(x, y, pw, ph, 7, stroke=0, fill=1)
    c.setFillColor(fg)
    c.drawString(x + 7, y + 4, text)
    return pw

def draw_section_header(x, y, num, title):
    c.setFillColor(CYAN)
    c.circle(x + 7, y + 4, 7, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(x + 7, y + 1.2, str(num))
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(x + 20, y + 1, title)
    c.setStrokeColor(CYAN_LT)
    c.setLineWidth(1.2)
    c.line(x + 20, y - 4, W - 32, y - 4)

# ── 1. HEADER BANNER ───────────────────────────────────────────────────────────
banner_h = 88
c.setFillColor(NAVY)
c.rect(0, H - banner_h, W, banner_h, stroke=0, fill=1)

# Top accent stripe
c.setFillColor(CYAN)
c.rect(0, H - 4, W, 4, stroke=0, fill=1)

c.setFillColor(colors.HexColor("#38bdf8"))
c.setFont("Helvetica-Bold", 8)
c.drawString(32, H - 22, "ELSEWEDY UNIVERSITY OF TECHNOLOGY  •  FACULTY OF ENGINEERING TECHNOLOGY")

c.setFillColor(colors.white)
c.setFont("Helvetica-Bold", 17.5)
c.drawString(32, H - 44, "Login Monitor & Brute-Force Detection Service")

c.setFillColor(colors.HexColor("#94a3b8"))
c.setFont("Helvetica", 9.5)
c.drawString(32, H - 60, "CET 322: Introduction to Cloud Computing  |  Course Project: One Service, Four Ways")

# Right-side badges in header
draw_pill(W - 150, H - 30, "TRACK D: CYBERSECURITY", colors.HexColor("#0ea5e9"), colors.white, 7.5)
draw_pill(W - 150, H - 50, "DELIVERABLE D1  •  WEEK 9", colors.HexColor("#1e293b"), colors.HexColor("#38bdf8"), 7)
c.setFillColor(colors.HexColor("#94a3b8"))
c.setFont("Helvetica", 7.5)
c.drawRightString(W - 32, H - 72, "Academic Year 2026/2027")

# Metadata bar
meta_y = H - banner_h - 22
c.setFillColor(BG_LIGHT)
c.rect(0, meta_y, W, 22, stroke=0, fill=1)
c.setStrokeColor(BORDER)
c.setLineWidth(0.6)
c.line(0, meta_y, W, meta_y)

c.setFont("Helvetica-Bold", 7.5)
c.setFillColor(TEXT_DARK)
c.drawString(32, meta_y + 7, "Repository:")
c.setFont("Helvetica", 7.5)
c.setFillColor(CYAN)
c.drawString(82, meta_y + 7, "https://github.com/Nader11-hub/Cloud_project")

c.setFont("Helvetica-Bold", 7.5)
c.setFillColor(TEXT_DARK)
c.drawString(315, meta_y + 7, "Tech Stack:")
c.setFont("Helvetica", 7.5)
c.setFillColor(TEXT_MUTED)
c.drawString(365, meta_y + 7, "Python Flask, Gunicorn, SQLite, Nginx, Docker, Minikube")

# ── 2. TWO-COLUMN TOP SECTION (Problem/Users + Two Components) ─────────────────
col_y = meta_y - 148
col_w = (W - 64 - 14) / 2  # 258.6 pt each
col_h = 136

# Left Card: Problem & Users
draw_round_box(32, col_y, col_w, col_h, r=8, fill=colors.white, stroke=BORDER)
c.setFillColor(CYAN)
c.roundRect(32, col_y + col_h - 24, col_w, 24, 8, stroke=0, fill=1)
c.rect(32, col_y + col_h - 24, col_w, 10, stroke=0, fill=1)
c.setFillColor(colors.white)
c.setFont("Helvetica-Bold", 9.5)
c.drawString(42, col_y + col_h - 16, "1. Problem Statement & Target Users")

p_style = ParagraphStyle("p1", fontName="Helvetica", fontSize=8, leading=11, textColor=TEXT_DARK)
p1 = Paragraph(
    "<b>Problem:</b> Cloud web services are frequent targets of automated brute-force and credential-stuffing attacks. "
    "Without real-time visibility, repeated failed logins go unnoticed until accounts are compromised.<br/><br/>"
    "<b>Target Users:</b> Cloud System Administrators, SOC Analysts, and SecOps engineers monitoring service access.<br/><br/>"
    "<b>Scope:</b> Log every authentication attempt, automatically flag IPs with <b>&gt;= 3 failures within 5 minutes</b>, "
    "and provide a live SOC dashboard with Unblock/Reset controls.",
    p_style
)
p1.wrapOn(c, col_w - 20, col_h - 32)
p1.drawOn(c, 42, col_y + col_h - 32 - p1.height)

# Right Card: Two Components
rx = 32 + col_w + 14
draw_round_box(rx, col_y, col_w, col_h, r=8, fill=colors.white, stroke=BORDER)
c.setFillColor(SLATE)
c.roundRect(rx, col_y + col_h - 24, col_w, 24, 8, stroke=0, fill=1)
c.rect(rx, col_y + col_h - 24, col_w, 10, stroke=0, fill=1)
c.setFillColor(colors.white)
c.setFont("Helvetica-Bold", 9.5)
c.drawString(rx + 10, col_y + col_h - 16, "2. System Components (Two-Component Model)")

p2 = Paragraph(
    "<b>Component 1 — Web Application &amp; API:</b><br/>"
    "• Built with <b>Python (Flask)</b> &amp; <b>Gunicorn</b> WSGI server.<br/>"
    "• Exposes <code>/login</code>, SOC Dashboard UI, <code>/api/logs</code>, and <code>/healthz</code>.<br/>"
    "• Evaluates sliding-window threat thresholds in real time.<br/><br/>"
    "<b>Component 2 — Persistent Data Store:</b><br/>"
    "• <b>SQLite</b> database (<code>logins.db</code>) storing <i>(id, username, ip_address, user_agent, status, timestamp)</i>.<br/>"
    "• Mounted on persistent volumes (Docker/K8s) and isolated on a dedicated VM in Stage 4 (Hybrid).",
    p_style
)
p2.wrapOn(c, col_w - 20, col_h - 32)
p2.drawOn(c, rx + 10, col_y + col_h - 32 - p2.height)

# ── 3. TEAM ROLES TABLE (5 MEMBERS) ────────────────────────────────────────────
sec3_y = col_y - 20
draw_section_header(32, sec3_y, 3, "Team Organization & Assigned Roles (5 Members)")

roles_data = [
    ["Role", "Assigned Member", "Key Responsibilities"],
    ["Team Lead & Cloud Architect", "Nader (Team Lead)", "Project planning, architecture design, GitHub repository management & TA coordination"],
    ["Application & Security Dev", "[Member 2]", "Flask service (app.py), SQLite schema, brute-force sliding-window detection & RBAC"],
    ["VM & Infrastructure Engineer", "[Member 3]", "Stage 1 Ubuntu VM + Nginx reverse proxy + Systemd service; Stage 4 isolated DB VM"],
    ["Container & DevOps Engineer", "[Member 4]", "Stage 2 Dockerfile, Docker Compose, volume persistence & multi-container bridge network"],
    ["Kubernetes & Hybrid Lead", "[Member 5]", "Stage 3 Minikube cluster (2->4 replicas, self-healing) & Stage 4 hybrid integration"]
]

tbl = Table(roles_data, colWidths=[130, 105, W - 64 - 235])
tbl.setStyle(TableStyle([
    ("BACKGROUND", (0,0), (-1,0), NAVY),
    ("TEXTCOLOR", (0,0), (-1,0), colors.white),
    ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
    ("FONTSIZE", (0,0), (-1,0), 8),
    ("FONTNAME", (0,1), (0,-1), "Helvetica-Bold"),
    ("FONTSIZE", (0,1), (-1,-1), 7.5),
    ("TEXTCOLOR", (0,1), (-1,-1), TEXT_DARK),
    ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, BG_LIGHT]),
    ("GRID", (0,0), (-1,-1), 0.5, BORDER),
    ("TOPPADDING", (0,0), (-1,-1), 3.5),
    ("BOTTOMPADDING", (0,0), (-1,-1), 3.5),
    ("LEFTPADDING", (0,0), (-1,-1), 6),
    ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
]))
tw, th = tbl.wrapOn(c, W - 64, 200)
tbl_y = sec3_y - 10 - th
tbl.drawOn(c, 32, tbl_y)

# ── 4. ARCHITECTURE SKETCH (VECTOR DIAGRAM) ────────────────────────────────────
sec4_y = tbl_y - 20
draw_section_header(32, sec4_y, 4, "Architecture Sketch: Four Deployment Models")

diag_y = sec4_y - 180
diag_h = 170
draw_round_box(32, diag_y, W - 64, diag_h, r=8, fill=BG_LIGHT, stroke=BORDER)

stage_specs = [
    ("STAGE 1: VIRTUAL MACHINE", CYAN, CYAN_LT,
     ["Host Browser (:8080)", "Ubuntu VM (VirtualBox)", "Nginx :80 -> Gunicorn :5000"]),
    ("STAGE 2: CONTAINERS", INDIGO, INDIGO_LT,
     ["Client Request (:5050)", "Docker Bridge Network", "App Container + Volume"]),
    ("STAGE 3: KUBERNETES", EMERALD, EMERALD_LT,
     ["Client -> K8s Service", "Minikube Cluster", "2 Replicas (Self-Healing)"]),
    ("STAGE 4: HYBRID CLOUD", AMBER, AMBER_LT,
     ["Client -> K8s Service", "K8s App Pods", "IP Link -> VM SQLite DB"])
]

row_h = 35
start_ry = diag_y + diag_h - 8 - row_h

def draw_arrow(x1, y1, x2, y2):
    c.setStrokeColor(TEXT_MUTED)
    c.setLineWidth(1)
    c.line(x1, y1, x2, y2)
    c.setFillColor(TEXT_MUTED)
    p = c.beginPath()
    p.moveTo(x2, y2)
    p.lineTo(x2 - 4, y2 + 2.5)
    p.lineTo(x2 - 4, y2 - 2.5)
    p.close()
    c.drawPath(p, stroke=0, fill=1)

for idx, (label, col, col_lt, boxes) in enumerate(stage_specs):
    ry = start_ry - idx * (row_h + 4)
    # Stage label badge
    draw_round_box(42, ry + 4, 120, 26, r=5, fill=col, stroke=None)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(42 + 60, ry + 14.5, label)

    # 3 flow boxes
    bx_start = 172
    box_w = 112
    gap = 16
    for bi, btext in enumerate(boxes):
        bx = bx_start + bi * (box_w + gap)
        draw_round_box(bx, ry + 4, box_w, 26, r=5, fill=col_lt, stroke=col, stroke_w=0.8)
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 7.2)
        c.drawCentredString(bx + box_w / 2, ry + 14.5, btext)
        if bi < 2:
            draw_arrow(bx + box_w + 2, ry + 17, bx + box_w + gap - 2, ry + 17)

# ── 5. FIVE-WEEK DELIVERY TIMELINE ─────────────────────────────────────────────
sec5_y = diag_y - 18
draw_section_header(32, sec5_y, 5, "Five-Week Execution & Checkpoint Timeline")

tl_y = sec5_y - 48
line_y = tl_y + 26
c.setStrokeColor(BORDER)
c.setLineWidth(2)
c.line(65, line_y, W - 65, line_y)

weeks = [
    ("Week 9", "Proposal (D1)", "Team & Repo Setup", CYAN),
    ("Week 10", "Checkpoint 1", "Stage 1 VM & Stage 2 Docker", INDIGO),
    ("Week 11", "Checkpoint 2", "Stage 3 K8s & Self-Healing", EMERALD),
    ("Week 12", "Checkpoint 3", "Stage 4 Hybrid & Benchmarks", AMBER),
    ("Week 13", "Final Demo", "Report (D4) & Video (D6)", NAVY),
]

step_x = (W - 130) / 4
for i, (wk, cp, desc, col) in enumerate(weeks):
    cx = 65 + i * step_x
    c.setFillColor(col)
    c.circle(cx, line_y, 7, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 6.5)
    c.drawCentredString(cx, line_y - 2.2, str(i + 9))

    c.setFillColor(col)
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(cx, line_y + 11, wk)

    c.setFillColor(TEXT_DARK)
    c.setFont("Helvetica-Bold", 7.2)
    c.drawCentredString(cx, line_y - 15, cp)

    c.setFillColor(TEXT_MUTED)
    c.setFont("Helvetica", 6.5)
    c.drawCentredString(cx, line_y - 24, desc)

# ── FOOTER ─────────────────────────────────────────────────────────────────────
c.setStrokeColor(BORDER)
c.setLineWidth(0.5)
c.line(32, 28, W - 32, 28)
c.setFont("Helvetica", 7)
c.setFillColor(TEXT_MUTED)
c.drawString(32, 16, "CET 322 Introduction to Cloud Computing  •  Elsewedy University of Technology  •  Track D: Cybersecurity")
c.drawRightString(W - 32, 16, "Deliverable D1 (Project Proposal)  •  Page 1 of 1")

c.save()
print("Updated PDF generated successfully!")
