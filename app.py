from flask import Flask, request, render_template_string, jsonify
import docker
import os
import requests
import shutil
from requests.auth import HTTPBasicAuth

app = Flask(__name__)
client = docker.from_env()

# --- Config ---
SECRET_TOKEN = os.environ.get("ADMIN_TOKEN", "changeme123")
TARGET_CONTAINER = "palworld-server"
BASE_URL = "http://192.168.3.22:8212/v1/api"
AUTH = HTTPBasicAuth("admin", "API_PASS")

# Filesystem Paths
SAVE_PATH = "/saves"
BACKUP_PATH = "/saves/backup/world"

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
        
        .warning-box { background: #420; border: 1px solid #f90; padding: 15px; border-radius: 8px; margin-bottom: 20px; color: #f90; }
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
            <button class="tab-btn" onclick="showTab('settings')">Settings</button>
            {% if is_admin %}
            <button class="tab-btn" onclick="showTab('recovery')">Recovery</button>
            {% endif %}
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
                        <button class="btn-red" onclick="handlePower('restart')">Restart Container</button><br><br>
                        <button class="btn-green" onclick="handleSave()">Save World Now</button>
                        <div id="save-feedback" style="margin-top:10px;"></div>
                    </div>
                    <div>
                        <p><strong>Announcement:</strong></p>
                        <input type="text" id="announceInput" placeholder="Message..." style="width:70%; padding:10px; background:#111; color:#fff; border:1px solid #444; border-radius:6px;">
                        <button class="btn-blue" onclick="handleAnnounce()">Send</button>
                        <div id="announce-feedback" style="margin-top:10px;"></div>
                    </div>
                </div>
            </div>
            {% endif %}
        </div>

        <div id="tab-settings" class="tab-content">
            <div class="card">
                <h3>World Configuration</h3>
                <div id="settings-grid">Loading...</div>
            </div>
        </div>

        {% if is_admin %}
        <div id="tab-recovery" class="tab-content">
            <div class="warning-box">
                <strong>⚠️ RECOVERY MODE</strong><br>
                The server <b>MUST</b> be stopped before restoring. This will overwrite current data.
                An emergency backup will be created in <code>/saves/emergency_backup</code>.
            </div>
            <div class="card">
                <button class="btn-red" onclick="handlePower('stop')">Stop Server</button>
                <button class="btn-green" onclick="handlePower('start')">Start Server</button>
            </div>
            <div class="card">
                <h3>Available Backups</h3>
                <table>
                    <thead><tr><th>Timestamp</th><th>Action</th></tr></thead>
                    <tbody id="backup-list"></tbody>
                </table>
            </div>
        </div>
        {% endif %}
    </div>

    <script>
        const token = "{{ token }}";
        const isAdmin = {{ "true" if is_admin else "false" }};

        function showTab(tabName) {
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.getElementById('tab-' + tabName).classList.add('active');
            event.currentTarget.classList.add('active');
            if(tabName === 'settings') updateSettings();
            if(tabName === 'recovery' && isAdmin) updateBackups();
        }

        async function updateDashboard() {
            try {
                const s = await fetch("/status").then(r => r.json());
                document.getElementById("status-text").innerText = s.status.toUpperCase();
                
                if (s.status === "running") {
                    const [metrics, players] = await Promise.all([
                        fetch("/metrics").then(r => r.json()),
                        fetch("/players").then(r => r.json())
                    ]);
                    document.getElementById("m-fps").innerText = metrics.serverfps || 0;
                    document.getElementById("m-players").innerText = metrics.currentplayernum || 0;
                    document.getElementById("m-time").innerText = (metrics.serverframetime || 0).toFixed(2);
                    document.getElementById("m-uptime").innerText = Math.floor((metrics.uptime || 0) / 60) + "m";

                    const pList = document.getElementById("player-list");
                    pList.innerHTML = (players.players || []).map(p => `
                        <tr><td>${p.name}</td><td>${p.level}</td><td>${Math.round(p.ping)}ms</td>
                        ${isAdmin ? `<td><button class="btn-kick" onclick="handleKick('${p.userId}')">Kick</button></td>` : ''}</tr>
                    `).join('') || '<tr><td colspan="4" style="text-align:center;">No players online</td></tr>';
                }
            } catch (err) {}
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

        async function updateBackups() {
            if(!isAdmin) return;
            const list = document.getElementById("backup-list");
            try {
                const res = await fetch("/list-backups?token="+token);
                const backups = await res.json();
                list.innerHTML = backups.map(b => `
                    <tr><td>${b}</td><td><button class="btn-blue" style="padding:5px 10px; font-size:0.8em;" onclick="handleRestore('${b}')">Restore</button></td></tr>
                `).reverse().join('') || '<tr><td colspan="2">No backups found.</td></tr>';
            } catch (err) { list.innerHTML = '<tr><td>Error loading backups.</td></tr>'; }
        }

        async function handleRestore(folder) {
            if(!isAdmin) return;
            const s = await fetch("/status").then(r => r.json());
            if(s.status === "running") return alert("STOP the server first!");
            if(!confirm(`Restore ${folder}?`)) return;
            const res = await fetch("/restore?token="+token, {
                method:"POST", 
                headers:{'Content-Type':'application/json'},
                body: JSON.stringify({folder: folder})
            });
            const d = await res.json();
            alert(d.message);
        }

        async function handleKick(uId) {
            if(!isAdmin) return;
            const msg = prompt("Reason for kick?");
            if(!msg) return;
            await fetch("/kick?token="+token, {
                method:"POST",
                headers:{'Content-Type':'application/json'},
                body: JSON.stringify({userid: uId, message: msg})
            });
            updateDashboard();
        }

        async function handleAnnounce() {
            if(!isAdmin) return;
            const msg = document.getElementById("announceInput").value;
            await fetch("/announce?token="+token, {
                method:"POST",
                headers:{'Content-Type':'application/x-www-form-urlencoded'},
                body: "message="+encodeURIComponent(msg)
            });
            document.getElementById("announce-feedback").innerText = "✅ Sent";
        }

        async function handleSave() {
            if(!isAdmin) return;
            const res = await fetch("/save?token="+token, {method:"POST"});
            document.getElementById("save-feedback").innerText = res.ok ? "✅ Saved" : "❌ Error";
        }

        async function handlePower(action) {
            if(!isAdmin) return;
            if(confirm(action + " server?")) {
                await fetch(`/power/${action}?token=${token}`, {method:"POST"});
                setTimeout(updateDashboard, 2000);
            }
        }

        setInterval(updateDashboard, 15000);
        updateDashboard();
    </script>
</body>
</html>
"""

# --- Backend Routes ---

@app.route("/")
def index():
    t = request.args.get("token")
    return render_template_string(HTML_PAGE, is_admin=(t == SECRET_TOKEN), token=t)

@app.route("/status")
def status():
    try: return jsonify({"status": client.containers.get(TARGET_CONTAINER).status})
    except: return jsonify({"status": "offline"})

@app.route("/metrics")
def metrics():
    try: return jsonify(requests.get(f"{BASE_URL}/metrics", auth=AUTH, timeout=2).json())
    except: return jsonify({})

@app.route("/players")
def players():
    try: return jsonify(requests.get(f"{BASE_URL}/players", auth=AUTH, timeout=2).json())
    except: return jsonify({})

@app.route("/settings")
def settings():
    try: return jsonify(requests.get(f"{BASE_URL}/settings", auth=AUTH, timeout=2).json())
    except: return jsonify({})

# ADMIN PROTECTED ROUTES Below

@app.route("/list-backups")
def list_backups():
    if request.args.get("token") != SECRET_TOKEN: return jsonify([]), 403
    try:
        return jsonify(sorted([d for d in os.listdir(BACKUP_PATH) if os.path.isdir(os.path.join(BACKUP_PATH, d))]))
    except: return jsonify([])

@app.route("/restore", methods=["POST"])
def restore():
    if request.args.get("token") != SECRET_TOKEN: return "Unauthorized", 403
    if client.containers.get(TARGET_CONTAINER).status == "running":
        return jsonify({"message": "Server must be STOPPED!"}), 400
    
    folder = request.json.get("folder")
    src = os.path.join(BACKUP_PATH, folder)
    emergency = os.path.join(SAVE_PATH, "emergency_backup")

    try:
        if os.path.exists(emergency): shutil.rmtree(emergency)
        os.makedirs(emergency)
        for item in os.listdir(SAVE_PATH):
            if item not in ["backup", "emergency_backup", "backup_crash"]:
                s, d = os.path.join(SAVE_PATH, item), os.path.join(emergency, item)
                if os.path.isdir(s): shutil.copytree(s, d)
                else: shutil.copy2(s, d)

        for item in os.listdir(SAVE_PATH):
            if item not in ["backup", "emergency_backup", "backup_crash"]:
                p = os.path.join(SAVE_PATH, item)
                if os.path.isdir(p): shutil.rmtree(p)
                else: os.remove(p)

        for item in os.listdir(src):
            s, d = os.path.join(src, item), os.path.join(SAVE_PATH, item)
            if os.path.isdir(s): shutil.copytree(s, d)
            else: shutil.copy2(s, d)

        return jsonify({"message": f"Restored {folder}!"})
    except Exception as e:
        return jsonify({"message": str(e)}), 500

@app.route("/power/<action>", methods=["POST"])
def power(action):
    if request.args.get("token") != SECRET_TOKEN: return "Unauthorized", 403
    c = client.containers.get(TARGET_CONTAINER)
    if action == "stop": c.stop()
    elif action == "start": c.start()
    elif action == "restart": c.restart()
    return "OK"

@app.route("/save", methods=["POST"])
def save():
    if request.args.get("token") != SECRET_TOKEN: return "Unauthorized", 403
    requests.post(f"{BASE_URL}/save", auth=AUTH, timeout=5)
    return "OK"

@app.route("/kick", methods=["POST"])
def kick():
    if request.args.get("token") != SECRET_TOKEN: return "Unauthorized", 403
    requests.post(f"{BASE_URL}/kick", auth=AUTH, json=request.json, timeout=5)
    return "OK"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)
