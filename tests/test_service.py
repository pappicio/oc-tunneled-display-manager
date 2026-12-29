"""The service and the commands by hand, against a simulated API Server of the printer."""
import http.server, json, os, subprocess, sys, tempfile, threading, time

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "display_manager.py")
P = {"mode": "tunneled", "screen": "happy", "on": True, "refuse": "", "old": False, "asked": [], "busy": 0}
fails = []


class Api(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, d, code=200):
        b = json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.out({"mode": P["mode"], "screen": P["screen"]})
    def do_POST(self):
        what = self.rfile.read(int(self.headers["Content-Length"])).decode()
        if P["old"]: return self.out({"error": "Command not found"}, 404)
        P["asked"].append(what); say = "ok"
        if what == "address": say = "checking" if P["on"] else "not here"
        if what == "on":
            if P["refuse"]: return self.out({"success": False, "stdout": "", "stderr": P["refuse"]})
            P["on"] = True
        if what == "get": say = "downloading"; P["busy"] = 2
        if what == "status": P["busy"] -= 1; say = json.dumps({"busy": P["busy"] > 0, "last": "downloading HelixScreen" if P["busy"] > 0 else "all the screens are there"})
        if what in ("happy", "grumpy", "helix") and P["refuse"]: P["screen"] = "happy"; return self.out({"success": False, "stdout": "", "stderr": P["refuse"]})
        self.out({"success": True, "stdout": say + "\n", "stderr": ""})


def check(name, good, extra=""):
    print(("PASS " if good else "FAIL ") + name + ("" if good else "   " + str(extra)))
    if not good: fails.append(name)


def wait(ok, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if ok(): return True
        time.sleep(0.05)
    return False


def serve(port=0):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), Api); threading.Thread(target=s.serve_forever, daemon=True).start(); return s


server = serve(); port = server.server_port
config = tempfile.mktemp()
with open(config, "w") as f: json.dump({"creator_ip": "127.0.0.1"}, f)
ENV = dict(os.environ, OC_PRINTER_API_PORT=str(port), OC_CONFIG_FILE=config, OC_DM_EVERY="0.1", PYTHONDONTWRITEBYTECODE="1")


def hand(*a):
    r = subprocess.run([sys.executable, "-I", APP, *a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=ENV, timeout=60); return r.returncode, r.stdout.strip()


logfile = tempfile.TemporaryFile("w+")
p = subprocess.Popen([sys.executable, "-I", APP], stdout=logfile, stderr=subprocess.STDOUT, env=ENV)
try:
    check("start: address, then the screen", wait(lambda: P["asked"] == ["address", "happy"]), P["asked"])
    time.sleep(0.5); check("nothing changed: nothing asked", len(P["asked"]) == 2, P["asked"])
    P["screen"] = "helix"; check("the file changes: switched once", wait(lambda: P["asked"][2:] == ["helix"])); time.sleep(0.4); check("once only", len(P["asked"]) == 3)
    P["mode"] = "soc"; check("change of mode: address", wait(lambda: P["asked"][3:] == ["address"]), P["asked"])
    P["asked"].clear(); P["refuse"] = "a print is running"; P["screen"] = "grumpy"
    check("refused", wait(lambda: "grumpy" in P["asked"])); time.sleep(0.5); check("refused: not insisted", P["asked"].count("grumpy") == 1 and len(P["asked"]) <= 2, P["asked"]); P["refuse"] = ""
    server.shutdown(); server.server_close(); time.sleep(0.6); P["on"] = False; P["refuse"] = "the printer has its own"; P["asked"].clear(); server = serve(port)
    check("back, not set up: tries", wait(lambda: P["asked"].count("on") > 2), P["asked"]); P["refuse"] = ""
    check("then done, with the missing screens", wait(lambda: P["on"] and "get" in P["asked"]), P["asked"])
    P["old"] = True; P["screen"] = "happy"; time.sleep(0.5); P["old"] = False; P["asked"].clear(); P["screen"] = "helix"; time.sleep(0.3); P["screen"] = "happy"
    check("an API Server that was updated", wait(lambda: "happy" in P["asked"]), P["asked"])
    P["on"] = True
    code, said = hand("get"); check("get by hand", code == 0 and said.endswith("all the screens are there") and "HelixScreen" in said, (code, said))
    P["refuse"] = "a print is running"; check("refused by hand", hand("helix") == (1, "The printer says: a print is running")); P["refuse"] = ""
    P["old"] = True; check("old by hand", hand("on")[0] == 3); P["old"] = False
    check("nonsense by hand", hand("x")[0] == 2)
    ENV["OC_PRINTER_API_PORT"] = "9"; t = time.time(); check("no printer by hand", hand("status")[0] == 4 and time.time() - t < 20)
    p.terminate(); check("stops", p.wait(5) == 0)
    logfile.seek(0); lines = logfile.read(); check("short log", lines.count("\n") < 20 and "Traceback" not in lines, lines)
finally:
    p.kill(); os.unlink(config)
print("%d FAILURES" % len(fails) if fails else "ALL OK"); sys.exit(bool(fails))
