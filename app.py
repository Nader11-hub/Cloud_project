import os
import time
import hashlib
import secrets
import sqlite3
from flask import Flask, request, jsonify, render_template_string, redirect, url_for, session, flash, get_flashed_messages

try:
    import psycopg2
except ImportError:
    psycopg2 = None

app = Flask(__name__)

SECRET_KEY = os.environ.get('SECRET_KEY', '').strip()
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY environment variable is required")
app.secret_key = SECRET_KEY
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

ADMIN_USER = os.environ.get('ADMIN_USER', 'admin')
ADMIN_PASS = os.environ.get('ADMIN_PASS', '').strip()
ANALYST_USER = os.environ.get('ANALYST_USER', 'analyst')
ANALYST_PASS = os.environ.get('ANALYST_PASS', '').strip()
if not ADMIN_PASS or not ANALYST_PASS:
    raise RuntimeError("ADMIN_PASS and ANALYST_PASS environment variables are required")

TRUST_PROXY = os.environ.get('TRUST_PROXY', 'false').lower() == 'true'
TRUST_CLOUDFLARE = os.environ.get('TRUST_CLOUDFLARE', 'false').lower() == 'true'

DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()
USE_POSTGRES = DATABASE_URL.startswith('postgres')

DATA_DIR = os.environ.get('DATA_DIR', '/app/data' if os.path.exists('/app') else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'))
if not USE_POSTGRES:
    os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, 'logins.db')

PH = '%s' if USE_POSTGRES else '?'
WINDOW_EXPR = "NOW() - INTERVAL '5 minutes'" if USE_POSTGRES else "datetime('now', '-5 minutes')"


def get_db():
    if USE_POSTGRES:
        if psycopg2 is None:
            raise RuntimeError("psycopg2 is required when DATABASE_URL is PostgreSQL")
        return psycopg2.connect(DATABASE_URL)
    return sqlite3.connect(DB_PATH)


def init_db():
    last_err = None
    for _ in range(10):
        try:
            conn = get_db()
            cursor = conn.cursor()
            if USE_POSTGRES:
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS login_logs (
                        id SERIAL PRIMARY KEY,
                        username TEXT NOT NULL,
                        ip_address TEXT NOT NULL,
                        user_agent TEXT,
                        device_fp TEXT,
                        status TEXT NOT NULL,
                        cleared INTEGER DEFAULT 0,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                cursor.execute('ALTER TABLE login_logs ADD COLUMN IF NOT EXISTS device_fp TEXT')
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS blocked_ips (
                        ip_address TEXT PRIMARY KEY,
                        reason TEXT,
                        blocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
            else:
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS login_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL,
                        ip_address TEXT NOT NULL,
                        user_agent TEXT,
                        device_fp TEXT,
                        status TEXT NOT NULL,
                        cleared INTEGER DEFAULT 0,
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                cursor.execute("PRAGMA table_info(login_logs)")
                cols = [row[1] for row in cursor.fetchall()]
                if 'cleared' not in cols:
                    cursor.execute('ALTER TABLE login_logs ADD COLUMN cleared INTEGER DEFAULT 0')
                if 'device_fp' not in cols:
                    cursor.execute('ALTER TABLE login_logs ADD COLUMN device_fp TEXT')
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS blocked_ips (
                        ip_address TEXT PRIMARY KEY,
                        reason TEXT,
                        blocked_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
            conn.commit()
            conn.close()
            return
        except Exception as exc:
            last_err = exc
            time.sleep(2)
    raise last_err


init_db()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    {% if logged_in %}<meta http-equiv="refresh" content="30">{% endif %}
    <title>Login Monitor | SOC Dashboard</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.0/font/bootstrap-icons.css" rel="stylesheet">
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Public+Sans:wght@400;500;600;700&family=Vollkorn:wght@600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --srf-bg: #f3f1eb;
            --srf-surface: #fcfbf8;
            --srf-raised: #ffffff;
            --srf-well: #ece9e0;
            --srf-hover: #f6f4ee;
            --srf-line: #dedace;
            --srf-line-strong: #c3beaf;
            --srf-ink: #1f1c17;
            --srf-ink-2: #575246;
            --srf-ink-3: #6e685b;
            --srf-accent: #2b4e9b;
            --srf-good: #2e6b3f;
            --srf-bad: #a8392b;
            --srf-warn: #8a6a0f;
            --srf-gold: #b0851a;
            --srf-cat-1: #2e6b3f;
            --srf-cat-2: #a8392b;
            --srf-cat-3: #c0921d;
            --srf-display: "Vollkorn", Georgia, "Times New Roman", serif;
            --srf-sans: "Public Sans", ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
            --srf-mono: "JetBrains Mono", ui-monospace, monospace;
        }
        html[data-theme="dark"] {
            --srf-bg: #141310;
            --srf-surface: #1b1915;
            --srf-raised: #22201b;
            --srf-well: #292620;
            --srf-hover: #25221c;
            --srf-line: #343028;
            --srf-line-strong: #4a4438;
            --srf-ink: #ebe7de;
            --srf-ink-2: #b9b2a4;
            --srf-ink-3: #8a8375;
            --srf-accent: #6893eb;
            --srf-good: #52b76e;
            --srf-bad: #e36555;
            --srf-warn: #dfb037;
            --srf-gold: #d6a42b;
            --srf-cat-1: #52b76e;
            --srf-cat-2: #e36555;
            --srf-cat-3: #dfb037;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            background: var(--srf-bg);
            color: var(--srf-ink);
            font-family: var(--srf-sans);
            font-size: 14px;
            line-height: 1.5;
            min-height: 100vh;
            transition: background-color 0.25s ease, color 0.25s ease;
        }
        @keyframes srf-rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
        .srf-reveal { animation: srf-rise 0.35s ease both; }
        .srf-top {
            position: sticky; top: 0; z-index: 40;
            background: color-mix(in srgb, var(--srf-surface) 92%, transparent);
            backdrop-filter: blur(10px);
            border-bottom: 1px solid var(--srf-line);
        }
        .srf-top-in {
            max-width: 1220px; margin: 0 auto; padding: 12px 20px;
            display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
        }
        .srf-brand { display: flex; align-items: center; gap: 10px; }
        .srf-logo {
            width: 30px; height: 30px; border-radius: 8px;
            background: var(--srf-accent); color: #fff;
            display: grid; place-items: center; font-size: 15px;
        }
        .srf-name { font-family: var(--srf-display); font-size: 20px; font-weight: 700; letter-spacing: -0.01em; }
        .srf-vr { width: 1px; height: 18px; background: var(--srf-line-strong); }
        .srf-tag { color: var(--srf-ink-3); font-size: 12.5px; }
        .srf-top-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .srf-pill {
            display: inline-flex; align-items: center; gap: 6px;
            padding: 4px 10px; border-radius: 999px;
            background: var(--srf-well); border: 1px solid var(--srf-line);
            color: var(--srf-ink-2); font-family: var(--srf-mono); font-size: 11.5px; text-decoration: none;
        }
        .srf-pill.good { color: var(--srf-good); border-color: color-mix(in srgb, var(--srf-good) 35%, var(--srf-line)); }
        .srf-pill.warn { color: var(--srf-warn); border-color: color-mix(in srgb, var(--srf-warn) 35%, var(--srf-line)); }
        .srf-pill.bad  { color: var(--srf-bad);  border-color: color-mix(in srgb, var(--srf-bad) 35%, var(--srf-line)); }
        .srf-pill.bad:hover { background: color-mix(in srgb, var(--srf-bad) 12%, var(--srf-well)); }
        .srf-dot-live { width: 7px; height: 7px; border-radius: 50%; background: var(--srf-good); display: inline-block; }
        .srf-seg {
            display: inline-flex; background: var(--srf-well); border: 1px solid var(--srf-line);
            border-radius: 9px; padding: 2px; gap: 2px;
        }
        .srf-seg button {
            border: 0; background: transparent; color: var(--srf-ink-2);
            padding: 4px 10px; border-radius: 7px; font-size: 12px; font-weight: 600;
            cursor: pointer; display: inline-flex; align-items: center; gap: 5px;
            transition: background 0.15s, color 0.15s;
        }
        .srf-seg button.active, .srf-seg button[aria-pressed="true"] {
            background: var(--srf-raised); color: var(--srf-ink);
            box-shadow: 0 1px 2px rgb(0 0 0 / 0.08);
        }
        .srf-main { max-width: 1220px; margin: 0 auto; padding: 24px 20px 44px; display: flex; flex-direction: column; gap: 18px; }
        .srf-eyebrow { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--srf-ink-3); font-family: var(--srf-mono); }
        .srf-h1 { font-family: var(--srf-display); font-size: clamp(26px, 3.2vw, 34px); font-weight: 700; letter-spacing: -0.02em; margin: 2px 0 6px; }
        .srf-lede { color: var(--srf-ink-2); font-size: 14.5px; max-width: 78ch; }
        .srf-card {
            background: var(--srf-surface); border: 1px solid var(--srf-line);
            border-radius: 14px; transition: border-color 0.2s;
        }
        .srf-pad { padding: 18px 20px; }
        .srf-chead { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; }
        .srf-ctitle { font-family: var(--srf-display); font-size: 17px; font-weight: 700; }
        .srf-csub { color: var(--srf-ink-3); font-size: 12.5px; margin-top: 2px; }
        .srf-kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
        @media (max-width: 900px) { .srf-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
        @media (max-width: 520px) { .srf-kpis { grid-template-columns: 1fr; } }
        .srf-kpi {
            text-align: left; background: var(--srf-surface); border: 1px solid var(--srf-line);
            border-radius: 14px; padding: 14px 16px 12px; cursor: pointer;
            display: flex; flex-direction: column; gap: 6px; transition: border-color 0.2s, transform 0.15s;
        }
        .srf-kpi:hover { border-color: var(--srf-line-strong); transform: translateY(-1px); }
        .srf-kpi.on { border-color: var(--srf-accent); background: var(--srf-raised); }
        .srf-kpi-top { display: flex; align-items: center; justify-content: space-between; }
        .srf-kpi-label { font-size: 12.5px; font-weight: 600; color: var(--srf-ink-2); }
        .srf-kpi-radio { width: 14px; height: 14px; border-radius: 50%; border: 1.5px solid var(--srf-line-strong); display: grid; place-items: center; }
        .srf-kpi-radio.on { border-color: var(--srf-accent); }
        .srf-kpi-radio-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--srf-accent); opacity: 0; }
        .srf-kpi-radio.on .srf-kpi-radio-dot { opacity: 1; }
        .srf-kpi-value { font-family: var(--srf-display); font-size: 30px; font-weight: 700; line-height: 1.05; font-variant-numeric: tabular-nums; }
        .srf-kpi-foot { font-size: 12px; color: var(--srf-ink-3); display: flex; justify-content: space-between; }
        .srf-spark { width: 100%; height: 28px; display: block; margin-top: 2px; }
        .srf-spark-line { fill: none; stroke: var(--srf-line-strong); stroke-width: 1.8; }
        .srf-spark-fill { fill: color-mix(in srgb, var(--srf-line-strong) 20%, transparent); }
        .srf-kpi.on .srf-spark-line { stroke: var(--srf-accent); }
        .srf-kpi.on .srf-spark-fill { fill: color-mix(in srgb, var(--srf-accent) 18%, transparent); }
        .srf-grid-2 { display: grid; grid-template-columns: 350px 1fr; gap: 16px; align-items: start; }
        .srf-cards3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
        @media (max-width: 980px) { .srf-grid-2, .srf-cards3 { grid-template-columns: 1fr; } }
        .srf-stack { display: flex; flex-direction: column; gap: 14px; }
        .srf-input {
            width: 100%; padding: 9px 11px; border-radius: 9px;
            border: 1px solid var(--srf-line-strong); background: var(--srf-raised);
            color: var(--srf-ink); font-family: var(--srf-sans); font-size: 13.5px; outline: none;
        }
        .srf-input:focus { border-color: var(--srf-accent); box-shadow: 0 0 0 3px color-mix(in srgb, var(--srf-accent) 16%, transparent); }
        .srf-label { display: block; font-size: 12px; font-weight: 600; color: var(--srf-ink-2); margin-bottom: 5px; }
        .srf-btn {
            border: 1px solid transparent; border-radius: 9px; padding: 8px 14px;
            font-family: var(--srf-sans); font-size: 13px; font-weight: 600; cursor: pointer;
            display: inline-flex; align-items: center; justify-content: center; gap: 6px;
            transition: opacity 0.15s, transform 0.1s;
        }
        .srf-btn:hover { opacity: 0.92; }
        .srf-btn:active { transform: translateY(1px); }
        .srf-btn-primary { background: var(--srf-accent); color: #fff; width: 100%; }
        .srf-btn-bad { background: color-mix(in srgb, var(--srf-bad) 12%, var(--srf-surface)); border-color: color-mix(in srgb, var(--srf-bad) 40%, transparent); color: var(--srf-bad); }
        .srf-btn-warn { background: color-mix(in srgb, var(--srf-warn) 14%, var(--srf-surface)); border-color: color-mix(in srgb, var(--srf-warn) 40%, transparent); color: var(--srf-warn); }
        .srf-btn-clear { width: 100%; background: var(--srf-well); border-color: var(--srf-line); color: var(--srf-ink-2); }
        .srf-btn-clear:hover { color: var(--srf-bad); border-color: color-mix(in srgb, var(--srf-bad) 35%, transparent); }
        .srf-alert {
            padding: 10px 12px; border-radius: 9px; font-size: 13px; border: 1px solid var(--srf-line);
            background: var(--srf-well); color: var(--srf-ink);
        }
        .srf-alert.success { background: color-mix(in srgb, var(--srf-good) 12%, var(--srf-surface)); border-color: color-mix(in srgb, var(--srf-good) 35%, transparent); color: var(--srf-good); }
        .srf-alert.danger  { background: color-mix(in srgb, var(--srf-bad) 12%, var(--srf-surface));  border-color: color-mix(in srgb, var(--srf-bad) 35%, transparent);  color: var(--srf-bad); }
        .srf-alert.info    { background: color-mix(in srgb, var(--srf-accent) 10%, var(--srf-surface)); border-color: color-mix(in srgb, var(--srf-accent) 30%, transparent); color: var(--srf-accent); }
        .srf-threat-row {
            display: flex; align-items: center; justify-content: space-between; gap: 10px;
            padding: 8px 10px; border-radius: 9px; background: var(--srf-well); border-left: 3px solid var(--srf-bad);
        }
        .srf-ip { font-family: var(--srf-mono); font-size: 12.5px; font-weight: 600; color: var(--srf-ink); }
        .srf-reason { font-size: 11.5px; color: var(--srf-bad); }
        .srf-t-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 18px 20px 12px; flex-wrap: wrap; }
        .srf-t-tools { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
        .srf-search {
            display: flex; align-items: center; gap: 6px; padding: 5px 10px;
            border: 1px solid var(--srf-line-strong); border-radius: 9px; background: var(--srf-raised);
        }
        .srf-search input { border: 0; outline: none; background: transparent; color: var(--srf-ink); font-size: 13px; width: 170px; }
        .srf-t-wrap { overflow-x: auto; }
        .srf-table { width: 100%; border-collapse: collapse; font-size: 13px; }
        .srf-table th {
            text-align: left; padding: 9px 14px; font-size: 11.5px; text-transform: uppercase;
            letter-spacing: 0.06em; color: var(--srf-ink-3); border-top: 1px solid var(--srf-line);
            border-bottom: 1px solid var(--srf-line); background: var(--srf-well); cursor: pointer; user-select: none;
        }
        .srf-table td { padding: 10px 14px; border-bottom: 1px solid var(--srf-line); vertical-align: middle; }
        .srf-table tbody tr:hover { background: var(--srf-hover); }
        .srf-stand { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; font-family: var(--srf-mono); }
        .srf-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
        .srf-dot.ok { background: var(--srf-good); }
        .srf-dot.bad { background: var(--srf-bad); }
        .srf-dot.warn { background: var(--srf-warn); }
        .srf-t-foot {
            display: flex; align-items: center; justify-content: space-between; padding: 12px 20px;
            font-size: 12.5px; color: var(--srf-ink-3); flex-wrap: wrap; gap: 10px;
        }
        .srf-pager {
            border: 1px solid var(--srf-line-strong); background: var(--srf-raised); color: var(--srf-ink);
            border-radius: 7px; padding: 4px 10px; font-size: 12px; font-weight: 600; cursor: pointer;
        }
        .srf-pager:disabled { opacity: 0.4; cursor: default; }
        .srf-donut-wrap { display: flex; align-items: center; gap: 18px; flex-wrap: wrap; justify-content: center; }
        .srf-legend { list-style: none; display: flex; flex-direction: column; gap: 6px; flex: 1; min-width: 150px; }
        .srf-legend li { display: flex; align-items: center; justify-content: space-between; font-size: 12.5px; padding: 4px 8px; border-radius: 7px; }
        .srf-legend li:hover { background: var(--srf-hover); }
        .srf-sw { width: 10px; height: 10px; border-radius: 3px; display: inline-block; margin-right: 7px; }
        .srf-bars { list-style: none; display: flex; flex-direction: column; gap: 9px; }
        .srf-bar-row { display: grid; grid-template-columns: 95px 1fr 38px; align-items: center; gap: 10px; font-size: 12.5px; }
        .srf-bar-track { height: 8px; border-radius: 999px; background: var(--srf-well); overflow: hidden; }
        .srf-bar-fill { height: 100%; border-radius: 999px; background: var(--srf-accent); }
        .srf-lock-box { text-align: center; padding: 36px 24px; display: flex; flex-direction: column; align-items: center; justify-content: center; }
        .srf-note { color: var(--srf-ink-3); font-size: 12px; text-align: center; padding-top: 8px; border-top: 1px solid var(--srf-line); }
        .srf-refresh-bar { height: 2px; background: var(--srf-accent); animation: countdown 30s linear forwards; position: fixed; top: 0; left: 0; z-index: 9999; }
        @keyframes countdown { from { width: 100%; } to { width: 0%; } }
        /* Sentinel Core CyberneticEye */
        .eye-container { position: relative; width: 184px; height: 112px; margin: 0 auto 20px; display: flex; align-items: center; justify-content: center; }
        .eyeball {
            position: relative; width: 164px; height: 92px; border-radius: 50%;
            background: radial-gradient(circle at 50% 45%, #1e293b 0%, #090d16 78%);
            border: 2.5px solid #58a6ff;
            box-shadow: inset 0 0 22px rgba(0,0,0,0.9), 0 0 28px rgba(88, 166, 255, 0.45);
            overflow: hidden;
        }
        .iris {
            position: absolute; top: 50%; left: 50%; width: 54px; height: 54px;
            transform: translate(-50%, -50%); border-radius: 50%;
            background: radial-gradient(circle, #93c5fd 0%, #3b82f6 48%, #1e3a8a 100%);
            box-shadow: inset 0 0 12px rgba(0,0,0,0.75), 0 0 22px rgba(88, 166, 255, 0.85);
            transition: transform 0.05s linear;
        }
        .pupil {
            position: absolute; top: 50%; left: 50%; width: 22px; height: 22px;
            transform: translate(-50%, -50%); border-radius: 50%; background: #020617;
            box-shadow: 0 0 6px rgba(0,0,0,0.9); overflow: hidden;
        }
        .scan-line {
            position: absolute; left: 0; right: 0; top: 50%; height: 3px;
            background: #e0f2fe; box-shadow: 0 0 10px #60a5fa;
            animation: scan 2.2s ease-in-out infinite;
        }
        .eyelid {
            position: absolute; left: 50%; width: 170px; height: 48px;
            background: var(--srf-surface); z-index: 3; pointer-events: none;
            animation: blink 5s infinite;
        }
        .eyelid.top { top: 4px; transform-origin: top center; border-bottom: 2px solid #58a6ff; border-radius: 50% 50% 0 0; }
        .eyelid.bottom { bottom: 4px; transform-origin: bottom center; border-top: 2px solid #58a6ff; border-radius: 0 0 50% 50%; }
        @keyframes scan {
            0%, 100% { transform: translateY(-10px); opacity: 0.2; }
            50% { transform: translateY(10px); opacity: 1; }
        }
        @keyframes blink {
            0%, 94%, 100% { transform: translateX(-50%) scaleY(0); }
            97% { transform: translateX(-50%) scaleY(1); }
        }
    </style>
    <script>
      (function () {
        try {
          var t = localStorage.getItem('soc-theme') || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
          document.documentElement.dataset.theme = t;
        } catch (e) {}
      })();
    </script>
</head>
<body>
{% if logged_in %}<div class="srf-refresh-bar"></div>{% endif %}

<header class="srf-top">
    <div class="srf-top-in">
        <div class="srf-brand">
            <span class="srf-logo"><i class="bi bi-shield-lock-fill"></i></span>
            <span class="srf-name">LoginMonitor</span>
            <span class="srf-vr" aria-hidden="true"></span>
            <span class="srf-tag">SOC Security Account</span>
        </div>
        <div class="srf-top-right">
            <span class="srf-pill good"><span class="srf-dot-live"></span>LIVE</span>
            <span class="srf-pill"><i class="bi bi-hdd-stack"></i>{{ hostname }}</span>
            <span class="srf-pill"><i class="bi bi-database"></i>{{ db_engine }}</span>
            {% if is_admin %}
            <span class="srf-pill good"><i class="bi bi-shield-fill-check"></i>ADMIN</span>
            <a href="/logout" class="srf-pill bad"><i class="bi bi-box-arrow-right"></i>Logout</a>
            {% elif logged_in %}
            <span class="srf-pill warn"><i class="bi bi-eye"></i>SOC ANALYST</span>
            <a href="/logout" class="srf-pill bad"><i class="bi bi-box-arrow-right"></i>Logout</a>
            {% endif %}
            <div class="srf-seg" role="group" aria-label="Theme">
                <button type="button" id="theme-light" onclick="setTheme('light')"><i class="bi bi-sun"></i>Day</button>
                <button type="button" id="theme-dark" onclick="setTheme('dark')"><i class="bi bi-moon"></i>Night</button>
            </div>
        </div>
    </div>
</header>

<main class="srf-main">
    <div class="srf-reveal">
        <p class="srf-eyebrow">Account as of LIVE · CET 322 Cloud Cybersecurity</p>
        <h1 class="srf-h1">SOC Authentication Ledger</h1>
    </div>

    {% if logged_in %}
    <!-- 4 Interactive KPI Cards -->
    <section class="srf-kpis srf-reveal" aria-label="Key figures">
        <button type="button" class="srf-kpi on" id="kpi-all" onclick="selectMetric('all')">
            <span class="srf-kpi-top"><span class="srf-kpi-label">Total Attempts</span><span class="srf-kpi-radio on"><span class="srf-kpi-radio-dot"></span></span></span>
            <span class="srf-kpi-value" style="color:var(--srf-accent)">{{ stats.total }}</span>
            <span class="srf-kpi-foot"><span>All recorded events</span><span>Node: {{ hostname[:12] }}</span></span>
            <svg viewBox="0 0 100 28" preserveAspectRatio="none" class="srf-spark"><path id="sp-all-fill" class="srf-spark-fill"/><path id="sp-all-line" class="srf-spark-line" vector-effect="non-scaling-stroke"/></svg>
        </button>
        <button type="button" class="srf-kpi" id="kpi-FAILED" onclick="selectMetric('FAILED')">
            <span class="srf-kpi-top"><span class="srf-kpi-label">Failed Logins</span><span class="srf-kpi-radio"><span class="srf-kpi-radio-dot"></span></span></span>
            <span class="srf-kpi-value" style="color:var(--srf-bad)">{{ stats.failed }}</span>
            <span class="srf-kpi-foot"><span>Invalid credentials</span><span>5-min window</span></span>
            <svg viewBox="0 0 100 28" preserveAspectRatio="none" class="srf-spark"><path id="sp-fail-fill" class="srf-spark-fill"/><path id="sp-fail-line" class="srf-spark-line" vector-effect="non-scaling-stroke"/></svg>
        </button>
        <button type="button" class="srf-kpi" id="kpi-SUCCESS" onclick="selectMetric('SUCCESS')">
            <span class="srf-kpi-top"><span class="srf-kpi-label">Successful</span><span class="srf-kpi-radio"><span class="srf-kpi-radio-dot"></span></span></span>
            <span class="srf-kpi-value" style="color:var(--srf-good)">{{ stats.success }}</span>
            <span class="srf-kpi-foot"><span>Verified sessions</span><span>RBAC enforced</span></span>
            <svg viewBox="0 0 100 28" preserveAspectRatio="none" class="srf-spark"><path id="sp-ok-fill" class="srf-spark-fill"/><path id="sp-ok-line" class="srf-spark-line" vector-effect="non-scaling-stroke"/></svg>
        </button>
        <button type="button" class="srf-kpi" id="kpi-BLOCKED" onclick="selectMetric('BLOCKED')">
            <span class="srf-kpi-top"><span class="srf-kpi-label">Active Threats</span><span class="srf-kpi-radio"><span class="srf-kpi-radio-dot"></span></span></span>
            <span class="srf-kpi-value" style="color:var(--srf-warn)">{{ flagged_ips|length }}</span>
            <span class="srf-kpi-foot"><span>Blocked attempts: {{ stats.blocked }}</span><span>Threshold ≥ 3</span></span>
            <svg viewBox="0 0 100 28" preserveAspectRatio="none" class="srf-spark"><path id="sp-blk-fill" class="srf-spark-fill"/><path id="sp-blk-line" class="srf-spark-line" vector-effect="non-scaling-stroke"/></svg>
        </button>
    </section>

    <!-- Trend Chart -->
    <section class="srf-card srf-pad srf-reveal">
        <div class="srf-chead">
            <div>
                <h2 class="srf-ctitle" id="trend-title">Authentication Activity — Recent Buckets</h2>
                <p class="srf-csub">Grouped across the latest 50 audit entries. Click any KPI card above to filter both chart and ledger.</p>
            </div>
        </div>
        <div style="width:100%;overflow:hidden;">
            <svg id="trend-svg" viewBox="0 0 800 180" style="width:100%;height:180px;display:block;"></svg>
        </div>
    </section>

    <!-- 3 Editorial Breakdown Cards -->
    <div class="srf-cards3 srf-reveal">
        <!-- Card 1: Status Donut -->
        <section class="srf-card srf-pad">
            <div class="srf-chead">
                <div>
                    <h2 class="srf-ctitle">Outcomes by Status</h2>
                    <p class="srf-csub">Share of successful, failed, and blocked attempts.</p>
                </div>
            </div>
            <div class="srf-donut-wrap">
                <svg id="donut-svg" width="150" height="150" viewBox="0 0 150 150"></svg>
                <ul class="srf-legend">
                    <li><span><span class="srf-sw" style="background:var(--srf-cat-1)"></span>Success</span><b style="font-family:var(--srf-mono)">{{ stats.success }}</b></li>
                    <li><span><span class="srf-sw" style="background:var(--srf-cat-2)"></span>Failed</span><b style="font-family:var(--srf-mono)">{{ stats.failed }}</b></li>
                    <li><span><span class="srf-sw" style="background:var(--srf-cat-3)"></span>Blocked</span><b style="font-family:var(--srf-mono)">{{ stats.blocked }}</b></li>
                </ul>
            </div>
        </section>

        <!-- Card 2: Top Targeted Usernames -->
        <section class="srf-card srf-pad">
            <div class="srf-chead">
                <div>
                    <h2 class="srf-ctitle">Top Targeted Accounts</h2>
                    <p class="srf-csub">Most frequent usernames in recent attempts.</p>
                </div>
            </div>
            <ul class="srf-bars" id="top-users-bars"></ul>
        </section>

        <!-- Card 3: IP Mitigation & Active Threats -->
        <section class="srf-card srf-pad srf-stack">
            <div class="srf-chead" style="margin-bottom:0">
                <div>
                    <h2 class="srf-ctitle">Threat Detection &amp; Mitigation</h2>
                    <p class="srf-csub">5-minute sliding window · Admin controls</p>
                </div>
            </div>
            {% if message %}
            <div class="srf-alert {{ alert_type }}" data-auto-dismiss><i class="bi bi-info-circle"></i>&nbsp;{{ message }}</div>
            {% endif %}
            {% if is_admin %}
            <form method="POST" class="srf-stack" style="gap:8px;">
                <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                <input type="text" name="ip" class="srf-input" placeholder="Enter IP (e.g. 192.168.1.10)" required>
                <div style="display:flex;gap:8px;">
                    <button type="submit" formaction="/block" class="srf-btn srf-btn-bad" style="flex:1"><i class="bi bi-slash-circle"></i>Block IP</button>
                    <button type="submit" formaction="/unblock" class="srf-btn srf-btn-warn" style="flex:1"><i class="bi bi-unlock-fill"></i>Unblock IP</button>
                </div>
            </form>
            {% else %}
            <div class="srf-alert"><i class="bi bi-lock"></i>&nbsp;Read-Only Analyst Mode — Admin required for IP mitigation.</div>
            {% endif %}

            {% if flagged_ips %}
            <div class="srf-stack" style="gap:6px;">
                {% for ip, reason in flagged_ips %}
                <div class="srf-threat-row">
                    <div><div class="srf-ip">{{ ip }}</div><div class="srf-reason">{{ reason }}</div></div>
                    {% if is_admin %}
                    <form action="/unblock" method="POST">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                        <input type="hidden" name="ip" value="{{ ip }}">
                        <button type="submit" class="srf-btn srf-btn-warn" style="padding:4px 10px;font-size:11.5px;">Unblock</button>
                    </form>
                    {% else %}
                    <span style="font-size:11px;font-family:var(--srf-mono);color:var(--srf-ink-3)">READ-ONLY</span>
                    {% endif %}
                </div>
                {% endfor %}
            </div>
            {% else %}
            <p style="font-size:12.5px;color:var(--srf-good);"><i class="bi bi-shield-check"></i>&nbsp;No active threats detected.</p>
            {% endif %}

            {% if is_admin %}
            <form action="/clear-logs" method="POST" onsubmit="return confirm('Clear ALL audit logs?');">
                <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                <button type="submit" class="srf-btn srf-btn-clear"><i class="bi bi-trash3"></i>Clear All Logs</button>
            </form>
            {% endif %}
        </section>
    </div>

    <!-- Searchable, Sortable, Paginated Audit Ledger -->
    <section class="srf-card srf-reveal">
        <div class="srf-t-toolbar">
            <div>
                <h2 class="srf-ctitle">Security Audit Log</h2>
                <p class="srf-csub">Click column headings to sort, or filter by username, IP, or status.</p>
            </div>
            <div class="srf-t-tools">
                <label class="srf-search">
                    <i class="bi bi-search" style="color:var(--srf-ink-3)"></i>
                    <input type="search" id="log-search" placeholder="Find user or IP..." oninput="renderTable(0)">
                </label>
                <div class="srf-seg" role="group" aria-label="Status filter">
                    <button type="button" id="btn-all" class="active" onclick="selectMetric('all')">All ({{ stats.total }})</button>
                    <button type="button" id="btn-FAILED" onclick="selectMetric('FAILED')">Failed ({{ stats.failed }})</button>
                    <button type="button" id="btn-SUCCESS" onclick="selectMetric('SUCCESS')">Success ({{ stats.success }})</button>
                    <button type="button" id="btn-BLOCKED" onclick="selectMetric('BLOCKED')">Blocked ({{ stats.blocked }})</button>
                </div>
            </div>
        </div>
        <div class="srf-t-wrap">
            <table class="srf-table">
                <thead>
                    <tr>
                        <th onclick="sortBy('timestamp')">Timestamp</th>
                        <th onclick="sortBy('username')">Username</th>
                        <th onclick="sortBy('ip')">IP Address</th>
                        <th onclick="sortBy('status')">Standing</th>
                    </tr>
                </thead>
                <tbody id="logsTableBody"></tbody>
            </table>
        </div>
        <div class="srf-t-foot">
            <span id="table-count">Showing 0 events</span>
            <div style="display:flex;align-items:center;gap:8px;">
                <span id="table-page">Page 1 of 1</span>
                <button type="button" class="srf-pager" id="btn-prev" onclick="changePage(-1)">Previous</button>
                <button type="button" class="srf-pager" id="btn-next" onclick="changePage(1)">Next</button>
            </div>
        </div>
    </section>

    {% else %}
    <!-- Zero-Trust Pre-Login View -->
    <div class="srf-grid-2 srf-reveal">
        <section class="srf-card srf-pad">
            <div class="srf-chead">
                <div>
                    <h2 class="srf-ctitle">Authentication Terminal</h2>
                    <p class="srf-csub">Sign in with SOC credentials to unlock telemetry.</p>
                </div>
            </div>
            {% if message %}
            <div class="srf-alert {{ alert_type }}" style="margin-bottom:12px;" data-auto-dismiss><i class="bi bi-info-circle"></i>&nbsp;{{ message }}</div>
            {% endif %}
            <form action="/login" method="POST" class="srf-stack">
                <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
                <div>
                    <label class="srf-label">Username</label>
                    <input type="text" name="username" class="srf-input" placeholder="enter username" required>
                </div>
                <div>
                    <label class="srf-label">Password</label>
                    <input type="password" name="password" class="srf-input" placeholder="••••••••" required>
                </div>
                <button type="submit" class="srf-btn srf-btn-primary"><i class="bi bi-shield-lock"></i>Authenticate</button>
            </form>
        </section>

        <section class="srf-card srf-lock-box">
            <div class="eye-container" aria-hidden="true">
                <div class="eyelid top"></div>
                <div class="eyeball">
                    <div class="iris" id="sentinel-iris">
                        <div class="pupil"><div class="scan-line"></div></div>
                    </div>
                </div>
                <div class="eyelid bottom"></div>
            </div>
            <h2 class="srf-ctitle" style="font-size:20px;">AUTHENTICATION REQUIRED</h2>
            <p class="srf-csub" style="max-width:400px;margin:8px auto 14px;">
                Security metrics, threat detections, and audit logs are protected under Zero-Trust policy. Authenticate via the terminal to view live activity.
            </p>
            <span class="srf-pill"><i class="bi bi-key"></i>Restricted Access</span>
        </section>
    </div>
    {% endif %}

    <footer class="srf-note">
        Login Monitor SOC · CET 322 Cloud Computing (VM · Docker · Kubernetes · Hybrid) · Node: {{ hostname }}
    </footer>
</main>

<script>
function setTheme(t) {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem('soc-theme', t); } catch (e) {}
    syncThemeButtons();
}
function syncThemeButtons() {
    var t = document.documentElement.dataset.theme || 'light';
    var l = document.getElementById('theme-light');
    var d = document.getElementById('theme-dark');
    if (l && d) {
        l.setAttribute('aria-pressed', t === 'light' ? 'true' : 'false');
        d.setAttribute('aria-pressed', t === 'dark' ? 'true' : 'false');
    }
}
document.addEventListener('DOMContentLoaded', function() {
    syncThemeButtons();
    var alertEl = document.querySelector('[data-auto-dismiss]');
    if (alertEl) {
        setTimeout(function() {
            alertEl.style.transition = 'opacity 0.5s';
            alertEl.style.opacity = '0';
            setTimeout(function() { alertEl.remove(); }, 500);
        }, 3500);
    }
    var iris = document.getElementById('sentinel-iris');
    if (iris) {
        window.addEventListener('mousemove', function(event) {
            var eyeball = iris.parentElement;
            if (!eyeball) return;
            var rect = eyeball.getBoundingClientRect();
            var eyeX = rect.left + rect.width / 2;
            var eyeY = rect.top + rect.height / 2;
            var deltaX = event.clientX - eyeX;
            var deltaY = event.clientY - eyeY;
            var maxTravel = rect.width / 4;
            var angle = Math.atan2(deltaY, deltaX);
            var distance = Math.min(Math.sqrt(deltaX * deltaX + deltaY * deltaY), maxTravel);
            var moveX = Math.cos(angle) * distance;
            var moveY = Math.sin(angle) * distance;
            iris.style.transform = 'translate(calc(-50% + ' + moveX + 'px), calc(-50% + ' + moveY + 'px))';
        });
    }
});

{% if logged_in %}
const LOGS = {{ logs_json | tojson }};
let activeStatus = 'all';
let sortKey = 'timestamp';
let sortDir = -1;
let currentPage = 0;
const PAGE_SIZE = 10;

function selectMetric(status) {
    activeStatus = status;
    currentPage = 0;
    document.querySelectorAll('.srf-kpi').forEach(k => k.classList.remove('on'));
    document.querySelectorAll('.srf-kpi-radio').forEach(r => r.classList.remove('on'));
    const kpi = document.getElementById('kpi-' + status);
    if (kpi) {
        kpi.classList.add('on');
        const radio = kpi.querySelector('.srf-kpi-radio');
        if (radio) radio.classList.add('on');
    }
    ['all', 'FAILED', 'SUCCESS', 'BLOCKED'].forEach(s => {
        const b = document.getElementById('btn-' + s);
        if (b) b.classList.toggle('active', s === status);
    });
    renderTrend(status);
    renderTable(0);
}

function sortBy(key) {
    if (sortKey === key) sortDir *= -1;
    else { sortKey = key; sortDir = key === 'timestamp' ? -1 : 1; }
    renderTable(0);
}

function changePage(delta) {
    renderTable(currentPage + delta);
}

function esc(s) {
    return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function renderTable(page) {
    const q = (document.getElementById('log-search')?.value || '').trim().toLowerCase();
    let rows = LOGS.filter(r => {
        if (activeStatus !== 'all' && r.status !== activeStatus) return false;
        if (q && !(`${r.username} ${r.ip} ${r.status}`).toLowerCase().includes(q)) return false;
        return true;
    });
    rows.sort((a, b) => String(a[sortKey]).localeCompare(String(b[sortKey])) * sortDir);
    const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
    currentPage = Math.max(0, Math.min(page, pages - 1));
    const slice = rows.slice(currentPage * PAGE_SIZE, (currentPage + 1) * PAGE_SIZE);
    const tbody = document.getElementById('logsTableBody');
    if (slice.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;padding:28px;color:var(--srf-ink-3)">No matching audit records.</td></tr>';
    } else {
        tbody.innerHTML = slice.map(r => {
            const tone = r.status === 'SUCCESS' ? 'ok' : (r.status === 'BLOCKED' ? 'warn' : 'bad');
            const color = r.status === 'SUCCESS' ? 'var(--srf-good)' : (r.status === 'BLOCKED' ? 'var(--srf-warn)' : 'var(--srf-bad)');
            return `<tr>
                <td style="font-family:var(--srf-mono);font-size:12px;color:var(--srf-ink-3)">${esc(r.timestamp)}</td>
                <td style="font-weight:600">${esc(r.username)}</td>
                <td style="font-family:var(--srf-mono);color:var(--srf-accent)">${esc(r.ip)}</td>
                <td><span class="srf-stand" style="color:${color}"><span class="srf-dot ${tone}"></span>${esc(r.status)}</span></td>
            </tr>`;
        }).join('');
    }
    document.getElementById('table-count').textContent = rows.length ? `${currentPage * PAGE_SIZE + 1}–${currentPage * PAGE_SIZE + slice.length} of ${rows.length} events` : '0 events';
    document.getElementById('table-page').textContent = `Page ${currentPage + 1} of ${pages}`;
    document.getElementById('btn-prev').disabled = currentPage === 0;
    document.getElementById('btn-next').disabled = currentPage >= pages - 1;
}

function buildBuckets(status) {
    const ordered = [...LOGS].reverse();
    const n = 10;
    const buckets = new Array(n).fill(0);
    if (!ordered.length) return buckets;
    ordered.forEach((r, idx) => {
        if (status === 'all' || r.status === status) {
            const b = Math.min(n - 1, Math.floor((idx / ordered.length) * n));
            buckets[b]++;
        }
    });
    return buckets;
}

function renderSpark(prefix, status) {
    const vals = buildBuckets(status);
    const peak = Math.max(1, ...vals);
    const pts = vals.map((v, i) => [ (i / (vals.length - 1)) * 100, 26 - (v / peak) * 22 ]);
    const d = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join('');
    const f = document.getElementById(prefix + '-fill');
    const l = document.getElementById(prefix + '-line');
    if (l) l.setAttribute('d', d);
    if (f) f.setAttribute('d', d + 'L100,28L0,28Z');
}

function renderTrend(status) {
    const labels = { all: 'All Attempts', FAILED: 'Failed Logins', SUCCESS: 'Successful Logins', BLOCKED: 'Blocked Attempts' };
    document.getElementById('trend-title').textContent = `${labels[status] || 'Activity'} — Recent Buckets`;
    const vals = buildBuckets(status);
    const peak = Math.max(1, ...vals);
    const w = 800, h = 180, padL = 36, padR = 14, padT = 16, padB = 26;
    const iw = w - padL - padR, ih = h - padT - padB;
    const pts = vals.map((v, i) => [ padL + (i / (vals.length - 1)) * iw, padT + ih - (v / peak) * ih ]);
    const line = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join('');
    const area = line + `L${padL + iw},${padT + ih}L${padL},${padT + ih}Z`;
    const svg = document.getElementById('trend-svg');
    svg.innerHTML = `
        <line x1="${padL}" y1="${padT + ih}" x2="${padL + iw}" y2="${padT + ih}" stroke="var(--srf-line-strong)" />
        <line x1="${padL}" y1="${padT}" x2="${padL + iw}" y2="${padT}" stroke="var(--srf-line)" stroke-dasharray="3 3" />
        <text x="${padL - 6}" y="${padT + 4}" text-anchor="end" font-size="11" fill="var(--srf-ink-3)" font-family="var(--srf-mono)">${peak}</text>
        <text x="${padL - 6}" y="${padT + ih}" text-anchor="end" font-size="11" fill="var(--srf-ink-3)" font-family="var(--srf-mono)">0</text>
        <path d="${area}" fill="color-mix(in srgb, var(--srf-accent) 16%, transparent)" />
        <path d="${line}" fill="none" stroke="var(--srf-accent)" stroke-width="2.4" stroke-linejoin="round" />
        ${pts.map((p, i) => `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.5" fill="var(--srf-raised)" stroke="var(--srf-accent)" stroke-width="2" />`).join('')}
        <text x="${padL}" y="${h - 6}" font-size="11" fill="var(--srf-ink-3)" font-family="var(--srf-mono)">Oldest</text>
        <text x="${padL + iw}" y="${h - 6}" text-anchor="end" font-size="11" fill="var(--srf-ink-3)" font-family="var(--srf-mono)">Latest</text>
    `;
}

function renderDonut() {
    const counts = [{{ stats.success }}, {{ stats.failed }}, {{ stats.blocked }}];
    const colors = ['var(--srf-cat-1)', 'var(--srf-cat-2)', 'var(--srf-cat-3)'];
    const total = counts.reduce((a, b) => a + b, 0);
    const svg = document.getElementById('donut-svg');
    const c = 75, r = 54, circ = 2 * Math.PI * r;
    if (!total) {
        svg.innerHTML = `<circle cx="${c}" cy="${c}" r="${r}" fill="none" stroke="var(--srf-well)" stroke-width="18" />`;
        return;
    }
    let offset = 0;
    let segs = counts.map((v, i) => {
        const len = (v / total) * circ;
        const dash = `${len} ${circ - len}`;
        const el = `<circle cx="${c}" cy="${c}" r="${r}" fill="none" stroke="${colors[i]}" stroke-width="18" stroke-dasharray="${dash}" stroke-dashoffset="${-offset}" transform="rotate(-90 ${c} ${c})" />`;
        offset += len;
        return el;
    }).join('');
    svg.innerHTML = segs + `<text x="${c}" y="${c + 5}" text-anchor="middle" font-family="var(--srf-display)" font-size="22" font-weight="700" fill="var(--srf-ink)">${total}</text>`;
}

function renderTopUsers() {
    const map = {};
    LOGS.forEach(r => { map[r.username] = (map[r.username] || 0) + 1; });
    const top = Object.entries(map).sort((a, b) => b[1] - a[1]).slice(0, 5);
    const peak = Math.max(1, ...top.map(x => x[1]));
    const ul = document.getElementById('top-users-bars');
    if (!top.length) {
        ul.innerHTML = '<li style="color:var(--srf-ink-3);font-size:12.5px;">No attempts recorded yet.</li>';
        return;
    }
    ul.innerHTML = top.map(([u, cnt]) => `<li class="srf-bar-row">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600">${esc(u)}</span>
        <span class="srf-bar-track"><span class="srf-bar-fill" style="width:${(cnt / peak) * 100}%"></span></span>
        <span style="text-align:right;font-family:var(--srf-mono);font-weight:600">${cnt}</span>
    </li>`).join('');
}

renderSpark('sp-all', 'all');
renderSpark('sp-fail', 'FAILED');
renderSpark('sp-ok', 'SUCCESS');
renderSpark('sp-blk', 'BLOCKED');
renderTrend('all');
renderDonut();
renderTopUsers();
renderTable(0);
{% endif %}
</script>
</body>
</html>
"""

def get_csrf_token():
    """Return per-session CSRF token, creating one if absent."""
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(16)
    return session['csrf_token']


def verify_csrf():
    """Validate CSRF token submitted in POST form against session."""
    expected = session.get('csrf_token', '')
    provided = request.form.get('csrf_token', '')
    return bool(expected and secrets.compare_digest(expected, provided))


def get_client_ip():
    """Extract client IP from trusted proxy/tunnel headers or direct socket."""
    if TRUST_CLOUDFLARE:
        cf_ip = request.headers.get('CF-Connecting-IP')
        if cf_ip:
            return cf_ip.strip()
    if TRUST_PROXY:
        x_real = request.headers.get('X-Real-IP')
        if x_real:
            return x_real.strip()
    return request.remote_addr or '0.0.0.0'


def get_device_fingerprint(user_agent):
    """Build a per-browser fingerprint from signed session device_id + User-Agent (catches VPN IP hopping)."""
    if 'device_id' not in session:
        session['device_id'] = secrets.token_hex(12)
    raw = f"{session['device_id']}|{user_agent or ''}".encode('utf-8')
    return hashlib.sha256(raw).hexdigest()[:16]


def get_flagged_ips(cursor):
    """Return list of (ip_or_fp, label) for active brute-force (IP+user or Device+user) and manually blocked IPs."""
    cursor.execute(f'''
        SELECT ip_address, username, count(*)
        FROM login_logs
        WHERE status = 'FAILED'
          AND cleared = 0
          AND timestamp >= {WINDOW_EXPR}
        GROUP BY ip_address, username
        HAVING count(*) >= 3
    ''')
    auto_flagged = {}
    for ip, user, cnt in cursor.fetchall():
        auto_flagged[ip] = f"{cnt} failed attempts ({user})"

    cursor.execute(f'''
        SELECT device_fp, username, count(*)
        FROM login_logs
        WHERE status = 'FAILED'
          AND cleared = 0
          AND device_fp IS NOT NULL
          AND timestamp >= {WINDOW_EXPR}
        GROUP BY device_fp, username
        HAVING count(*) >= 3
    ''')
    for fp, user, cnt in cursor.fetchall():
        key = f"fp:{fp}"
        if key not in auto_flagged:
            auto_flagged[key] = f"{cnt} failed attempts via VPN/Device ({user})"

    cursor.execute('SELECT ip_address, reason FROM blocked_ips')
    for ip, reason in cursor.fetchall():
        auto_flagged[ip] = reason or "Manually blocked by Admin"

    return sorted(auto_flagged.items(), key=lambda item: item[0])


def is_ip_or_user_blocked(cursor, ip_address, username, device_fp):
    """Return True if IP is manually blocked or (IP+user) or (device_fp+user) has >= 3 failures in 5 min."""
    cursor.execute(f'SELECT 1 FROM blocked_ips WHERE ip_address = {PH}', (ip_address,))
    if cursor.fetchone():
        return True
    cursor.execute(f'''
        SELECT count(*) FROM login_logs
        WHERE ip_address = {PH} AND username = {PH} AND status = 'FAILED'
          AND cleared = 0
          AND timestamp >= {WINDOW_EXPR}
    ''', (ip_address, username))
    if cursor.fetchone()[0] >= 3:
        return True
    cursor.execute(f'''
        SELECT count(*) FROM login_logs
        WHERE device_fp = {PH} AND username = {PH} AND status = 'FAILED'
          AND cleared = 0
          AND timestamp >= {WINDOW_EXPR}
    ''', (device_fp, username))
    return cursor.fetchone()[0] >= 3


@app.route('/')
def index():
    import socket
    hostname = socket.gethostname()
    flashed = get_flashed_messages(with_categories=True)
    alert_type, message = flashed[-1] if flashed else ('info', None)

    role = session.get('role')
    is_admin = (role == 'admin')
    logged_in = (role in ('admin', 'analyst'))
    csrf_token = get_csrf_token()
    get_device_fingerprint(request.headers.get('User-Agent', ''))

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT id, username, ip_address, user_agent, status, timestamp FROM login_logs ORDER BY id DESC LIMIT 50')
    logs = cursor.fetchall()

    cursor.execute('SELECT COUNT(*) FROM login_logs')
    total = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM login_logs WHERE status='FAILED'")
    failed = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM login_logs WHERE status='SUCCESS'")
    success = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM login_logs WHERE status='BLOCKED'")
    blocked = cursor.fetchone()[0]

    flagged_ips = get_flagged_ips(cursor)
    conn.close()

    stats = {'total': total, 'failed': failed, 'success': success, 'blocked': blocked}
    logs_json = [
        {'id': r[0], 'username': r[1], 'ip': r[2], 'status': r[4], 'timestamp': str(r[5])[:19]}
        for r in logs
    ] if logged_in else []

    return render_template_string(
        HTML_TEMPLATE,
        logs=logs,
        logs_json=logs_json,
        flagged_ips=flagged_ips,
        hostname=hostname,
        db_engine='PostgreSQL' if USE_POSTGRES else 'SQLite',
        message=message,
        alert_type=alert_type,
        stats=stats,
        is_admin=is_admin,
        logged_in=logged_in,
        csrf_token=csrf_token
    )


@app.route('/login', methods=['POST'])
def login():
    if not verify_csrf():
        flash('Invalid or missing CSRF token. Please refresh and try again.', 'danger')
        return redirect(url_for('index'))

    username = request.form.get('username', '').strip()
    password = request.form.get('password', '').strip()
    ip_address = get_client_ip()
    user_agent = request.headers.get('User-Agent', '')
    device_fp = get_device_fingerprint(user_agent)

    conn = get_db()
    cursor = conn.cursor()
    blocked = is_ip_or_user_blocked(cursor, ip_address, username, device_fp)

    if blocked:
        cursor.execute(
            f'INSERT INTO login_logs (username, ip_address, user_agent, device_fp, status) VALUES ({PH}, {PH}, {PH}, {PH}, {PH})',
            (username, ip_address, user_agent, device_fp, 'BLOCKED')
        )
        conn.commit()
        conn.close()
        flash(f'Access Denied: {username}@{ip_address} is BLOCKED by SOC security policy.', 'danger')
        return redirect(url_for('index'))

    if username == ADMIN_USER and password == ADMIN_PASS:
        status, message, alert_type = 'SUCCESS', 'Login successful! Welcome, Admin.', 'success'
        session['role'] = 'admin'
    elif username == ANALYST_USER and password == ANALYST_PASS:
        status, message, alert_type = 'SUCCESS', 'Logged in as SOC Analyst (Read-Only access).', 'success'
        session['role'] = 'analyst'
    else:
        status, message, alert_type = 'FAILED', 'Invalid credentials. Attempt flagged.', 'danger'

    cursor.execute(
        f'INSERT INTO login_logs (username, ip_address, user_agent, device_fp, status) VALUES ({PH}, {PH}, {PH}, {PH}, {PH})',
        (username, ip_address, user_agent, device_fp, status)
    )
    conn.commit()
    conn.close()

    flash(message, alert_type)
    return redirect(url_for('index'))


@app.route('/logout')
def logout():
    session.pop('role', None)
    flash('Logged out successfully.', 'info')
    return redirect(url_for('index'))


@app.route('/block', methods=['POST'])
def block():
    if not verify_csrf() or session.get('role') != 'admin':
        flash('Permission denied - Admin role and valid CSRF token required.', 'danger')
        return redirect(url_for('index'))
    target_ip = request.form.get('ip', '').strip()
    if target_ip:
        conn = get_db()
        cursor = conn.cursor()
        if USE_POSTGRES:
            cursor.execute(
                'INSERT INTO blocked_ips (ip_address, reason) VALUES (%s, %s) ON CONFLICT (ip_address) DO NOTHING',
                (target_ip, 'Manually blocked by Admin')
            )
        else:
            cursor.execute(
                'INSERT OR IGNORE INTO blocked_ips (ip_address, reason) VALUES (?, ?)',
                (target_ip, 'Manually blocked by Admin')
            )
        conn.commit()
        conn.close()
        flash(f'IP {target_ip} manually BLOCKED and added to Active Threats.', 'danger')
    else:
        flash('No IP specified.', 'info')
    return redirect(url_for('index'))


@app.route('/unblock', methods=['POST'])
def unblock():
    if not verify_csrf() or session.get('role') != 'admin':
        flash('Permission denied - Admin role and valid CSRF token required.', 'danger')
        return redirect(url_for('index'))
    target_ip = request.form.get('ip', '').strip()
    if target_ip:
        conn = get_db()
        cursor = conn.cursor()
        if target_ip.startswith('fp:'):
            cursor.execute(f"UPDATE login_logs SET cleared = 1 WHERE device_fp = {PH} AND status = 'FAILED'", (target_ip[3:],))
        else:
            cursor.execute(f'DELETE FROM blocked_ips WHERE ip_address = {PH}', (target_ip,))
            cursor.execute(f"UPDATE login_logs SET cleared = 1 WHERE ip_address = {PH} AND status = 'FAILED'", (target_ip,))
        conn.commit()
        conn.close()
        flash(f'{target_ip} unblocked (audit trail preserved).', 'info')
    else:
        flash('No IP specified.', 'info')
    return redirect(url_for('index'))


@app.route('/clear-logs', methods=['POST'])
def clear_logs():
    if not verify_csrf() or session.get('role') != 'admin':
        flash('Permission denied - Admin role and valid CSRF token required.', 'danger')
        return redirect(url_for('index'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM login_logs')
    conn.commit()
    conn.close()
    flash('All audit logs cleared.', 'info')
    return redirect(url_for('index'))


@app.route('/api/logs')
def api_logs():
    role = session.get('role')
    if role not in ('admin', 'analyst'):
        return jsonify({'error': 'Unauthorized - login required'}), 401
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, ip_address, status, timestamp FROM login_logs ORDER BY id DESC LIMIT 50')
    rows = cursor.fetchall()
    conn.close()
    return jsonify([
        {'id': r[0], 'username': r[1], 'ip_address': r[2], 'status': r[3], 'timestamp': str(r[4])}
        for r in rows
    ])


@app.route('/healthz')
def healthz():
    """Lightweight liveness probe (process health only)."""
    return jsonify({'status': 'alive', 'service': 'login-monitor'}), 200


@app.route('/readyz')
def readyz():
    """Readiness probe (verifies database connectivity)."""
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT 1')
        cursor.fetchone()
        conn.close()
        return jsonify({'status': 'ready', 'service': 'login-monitor', 'db': 'postgres' if USE_POSTGRES else 'sqlite'}), 200
    except Exception as exc:
        return jsonify({'status': 'not_ready', 'error': str(exc)}), 503

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
