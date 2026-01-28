from flask import Flask, request, render_template_string, jsonify
import docker
import os
import requests
from requests.auth import HTTPBasicAuth

app = Flask(__name__)
client = docker.from_env()

SECRET_TOKEN = os.environ.get("ADMIN_TOKEN", "changeme123")
TARGET_CONTAINER = "palworld-server"
BASE_URL = "http://192.168.3.22:8212/v1/api"
AUTH = HTTPBasicAuth("admin", "PalworldAdminPassword")

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Palworld Server Admin</title>
    <style>
        body { background: #111; color: #eee; font-family: sans-serif; padding: 20px; }
        .container { max-width: 1000px; margin: 0 auto; }
        .card { background: #222; border: 1px solid #444; border-radius: 12px; padding: 20px; margin-bottom: 20px; box-shadow: 0 4px 15px rgba(0,0,0,0.5); }
        
        /* Tab Styling */
        .tab-bar { display: flex; gap: 10px; margin-bottom: 20px; border-bottom: 1px solid #444; padding-bottom: 10px; }
        .tab-btn { background: #333; color: #aaa; border: none; padding: 10px 20px; border-radius: 6px; cursor: pointer; font-weight: bold; }
        .tab-btn.active { background: #0cf; color: #000; }
        .tab-content { display: none; }
        .tab-content.active { display: block; }

        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin: 20px 0; }
        .metric { background: #333; padding: 15px; border-radius: 8px; border-left: 4px solid #0cf; text-align: left; }
        .metric label { display: block; font-size: 0.8em; color: #aaa; text-transform: uppercase; }
        .metric span { font-size: 1.4em; font-weight: bold; font-family: monospace; }
        
        table { width: 100%; border-collapse: collapse; margin-top: 10px; background: #1a1a1a; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #333; }
        th { color: #0cf; text-transform: uppercase; font-size: 0.8em; }
        
        .admin-section { border: 2px dashed #d32f2f; padding: 20px; margin-top: 20px; border-radius: 12px; }
        .admin-grid { display: grid; grid-template-columns: 1fr 2fr; gap: 20px; }
        
        button { font-size: 1em; padding: 10px 20px; border: none; border-radius: 6px; cursor: pointer; font-weight: bold; }
        .btn-red { background: #d32f2f; color: white; }
        .btn-green { background: #4caf50; color: white; }
        .btn-blue { background: #0cf; color: #000; }
        .btn-kick { background: transparent; color: #f44; border: 1px solid #f44; padding: 4px 8px; font-size: 0.75em; }
        
        #settings-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-family: monospace; font-size: 0.9em; }
        .setting-item { background: #1a1a1a; padding: 8px; border-radius: 4px; display: flex; justify-content: space-between; }
        .setting-key { color: #0cf; }
    </style>
</head>
<body>
    <div class="container">
        <div class="card" style="text-align:center;">
            <h1>Palworld Server Admin</h1>
            <p>Status: <span id="status-text" style="color:#0cf;">---</span></p>
        </div>

        <div class="tab-bar">
            <button class="tab-btn active" onclick="showTab('main')">Dashboard</button>
            <button class="tab-btn" onclick="showTab('settings')">Server Settings</button>
        </div>

        <div id="tab-main" class="tab-content active">
            <div class="grid">
                <div class="metric"><label>FPS</label><span id="m-fps">-</span></div>
                <div class="metric"><label>Players</label><span id="m-players">-</span></div>
                <div class="metric"><label>Frame Time</label><span id="m-time">-</span>ms</div>
                <div class="metric"><label>Uptime</label><span id="m-uptime">-</span></div>
            </div>

            <div class="card">
                <h3>Online Players</h3>
                <table>
                    <thead><tr><th>Name</th><th>Level</th><th>Ping</th>{% if is_admin %}<th>Action</th>{% endif %}</tr></thead>
                    <tbody id="player-list"></tbody>
                </table>
            </div>

            {% if is_admin %}
            <div class="admin-section">
                <h3 style="color: #d32f2f; margin-top: 0;">Admin Controls</h3>
                <div class="admin-grid">
                    <div>
                        <button class="btn-red" onclick="handleRestart()">Restart Container</button><br><br>
                        <button class="btn-green" onclick="handleSave()">Save World Now</button>
                        <div id="save-feedback"></div>
                    </div>
                    <div>
                        <p><strong>Announcement:</strong></p>
                        <input type="text" id="announceInput" placeholder="Message..." style="width:70%; padding:10px; background:#111; color:#fff; border:1px solid #444;">
                        <button class="btn-blue" onclick="handleAnnounce()">Send</button>
                        <div id="announce-feedback"></div>
                    </div>
                </div>
            </div>
            {% endif %}
        </div>

        <div id="tab-settings" class="tab-content">
            <div class="card">
                <h3>World Configuration</h3>
                <div id="settings-grid">Loading settings...</div>
            </div>
        </div>
    </div>

    <script>
        const isAdmin = {{ "true" if is_admin else "false" }};

        function showTab(tabName) {
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.getElementById('tab-' + tabName).classList.add('active');
            event.currentTarget.classList.add('active');
            if(tabName === 'settings') updateSettings();
        }

        async function updateDashboard() {
            try {
                const [status, metrics, players] = await Promise.all([
                    fetch("/status").then(r => r.json()),
                    fetch("/metrics").then(r => r.json()),
                    fetch("/players").then(r => r.json())
                ]);
                document.getElementById("status-text").innerText = status.status;
                document.getElementById("m-fps").innerText = metrics.serverfps || 0;
                document.getElementById("m-players").innerText = metrics.currentplayernum || 0;
                document.getElementById("m-time").innerText = (metrics.serverframetime || 0).toFixed(2);
                document.getElementById("m-uptime").innerText = Math.floor((metrics.uptime || 0) / 60) + "m";

                const pList = document.getElementById("player-list");
                pList.innerHTML = (players.players || []).map(p => `
                    <tr><td>${p.name}</td><td>${p.level}</td><td>${Math.round(p.ping)}ms</td>
                    ${isAdmin ? `<td><button class="btn-kick" onclick="handleKick('${p.userId}', '${p.name}')">Kick</button></td>` : ''}</tr>
                `).join('') || '<tr><td colspan="4">No players online</td></tr>';
            } catch (err) { console.error(err); }
        }

        async function updateSettings() {
            const grid = document.getElementById("settings-grid");
            try {
                const res = await fetch("/settings");
                const data = await res.json();
                grid.innerHTML = Object.entries(data).map(([k, v]) => `
                    <div class="setting-item"><span class="setting-key">${k}</span><span>${v}</span></div>
                `).join('');
            } catch (err) { grid.innerText = "Error loading settings."; }
        }

        async function handleKick(uId, name) {
            const msg = prompt(`Kick ${name}? Reason:`, "Admin Kick");
            if (msg === null) return;
            const res = await fetch("/kick?token={{ token }}", {
                method: "POST",
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ userid: uId, message: msg })
            });
            if (res.ok) updateDashboard();
        }

        async function handleSave() {
            const res = await fetch("/save?token={{ token }}", { method: "POST" });
            document.getElementById("save-feedback").innerText = res.ok ? "✅ Saved" : "❌ Error";
        }

        async function handleAnnounce() {
            const msg = document.getElementById("announceInput").value;
            const res = await fetch("/announce?token={{ token }}", {
                method: "POST",
                headers: {'Content-Type': 'application/x-www-form-urlencoded'},
                body: "message=" + encodeURIComponent(msg)
            });
            if (res.ok) document.getElementById("announce-feedback").innerText = "✅ Sent";
        }

        async function handleRestart() {
            if(confirm("Restart Server?")) fetch("/restart?token={{ token }}", {method:"POST"});
        }

        setInterval(updateDashboard, 30000);
        updateDashboard();
    </script>
</body>
</html>
"""

def fetch_pal_api(endpoint, method="GET", payload=None):
    try:
        url = f"{BASE_URL}/{endpoint}"
        if method == "POST":
            return requests.post(url, auth=AUTH, json=payload, timeout=5)
        return requests.get(url, auth=AUTH, timeout=3)
    except: return None

@app.route("/")
def index():
    token = request.args.get("token")
    return render_template_string(HTML_PAGE, is_admin=(token == SECRET_TOKEN), token=token)

@app.route("/status")
def status():
    try: return jsonify({"status": client.containers.get(TARGET_CONTAINER).status})
    except: return jsonify({"status": "offline"})

@app.route("/metrics")
def metrics():
    r = fetch_pal_api("metrics")
    return jsonify(r.json() if r else {})

@app.route("/players")
def players():
    r = fetch_pal_api("players")
    return jsonify(r.json() if r else {})

@app.route("/settings")
def settings():
    r = fetch_pal_api("settings")
    return jsonify(r.json() if r else {})

@app.route("/kick", methods=["POST"])
def kick_player():
    if request.args.get("token") != SECRET_TOKEN: return "Unauthorized", 403
    r = fetch_pal_api("kick", method="POST", payload=request.json)
    return (r.text, r.status_code) if r else ("API Error", 500)

@app.route("/announce", methods=["POST"])
def announce():
    if request.args.get("token") != SECRET_TOKEN: return "Unauthorized", 403
    msg = request.form.get("message")
    r = fetch_pal_api("announce", method="POST", payload={"message": msg})
    return ("OK", 200) if (r and r.status_code == 200) else ("Error", 500)

@app.route("/save", methods=["POST"])
def save_world():
    if request.args.get("token") != SECRET_TOKEN: return "Unauthorized", 403
    r = fetch_pal_api("save", method="POST")
    return ("OK", 200) if (r and r.status_code == 200) else ("Error", 500)

@app.route("/restart", methods=["POST"])
def restart():
    if request.args.get("token") != SECRET_TOKEN: return "Unauthorized", 403
    try:
        client.containers.get(TARGET_CONTAINER).restart()
        return "OK", 200
    except Exception as e: return str(e), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)
