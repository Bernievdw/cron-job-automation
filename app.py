from flask import Flask, render_template, jsonify
from pathlib import Path
from dateutil import parser
import re

LOG_DIR = Path("/var/log/cron-automation")
BACKUP_LOG = LOG_DIR / "backup.log"
STATS_LOG = LOG_DIR / "system_stats.log"
ROTATE_LOG = LOG_DIR / "log_rotate.log"

app = Flask(__name__, template_folder="templates", static_folder="static")

def tail(path: Path, n=50):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()
    return [l.rstrip("\n") for l in lines[-n:]]

def parse_backup_summary(path: Path, n=100):
    entries = tail(path, n)
    events = []
    ts_pattern = re.compile(r'\[([0-9\-\_:\s]+)\]')
    for line in entries:
        m = ts_pattern.search(line)
        ts = m.group(1) if m else ""
        status = "info"
        if "failed" in line.lower():
            status = "fail"
        elif "completed" in line.lower():
            status = "ok"
        events.append({"ts": ts, "line": line, "status": status})
    return events

def summarize_stats(path: Path, n=500):
    lines = tail(path, n)
    summaries = []
    for i, line in enumerate(lines):
        if line.startswith("=== System Stats at"):
            ts = line.replace("=== System Stats at", "").strip(" =")
            block = []
            j = i + 1
            while j < len(lines) and not lines[j].startswith("=== System Stats at"):
                block.append(lines[j])
                j += 1
            summaries.append({"ts": ts.strip(), "content": "\n".join(block)})
    return summaries

@app.route("/")
def index():
    backup_tail = tail(BACKUP_LOG, 50)
    stats_tail = tail(STATS_LOG, 50)
    rotate_tail = tail(ROTATE_LOG, 50)
    return render_template("index.html",
                           backup_tail=backup_tail,
                           stats_tail=stats_tail,
                           rotate_tail=rotate_tail)

@app.route("/api/backup/events")
def api_backup_events():
    return jsonify(parse_backup_summary(BACKUP_LOG, 500))

@app.route("/api/stats/summary")
def api_stats_summary():
    items = summarize_stats(STATS_LOG, 1000)
    parsed = []
    for it in items:
        ts = it["ts"].strip()
        try:
            dt = parser.parse(ts)
            iso = dt.isoformat()
        except Exception:
            iso = ts
        parsed.append({"ts": iso, "content": it["content"]})
    return jsonify(parsed)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
