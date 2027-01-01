#!/usr/bin/env python3
"""OC Tunneled Display Manager: the touchscreen of the printer, managed from the SBC. Python, standard library.

The work on the screens is done on the printer by a command of its API Server (bridge/cmd/oc-screen, 1.31.0 or later), that ends as
soon as it has finished. This service
  - looks every 10 s at the screen that is asked for on the printer (its file "screen"), and has it switched on
  - has the screen read Moonraker of the right machine when the printer comes back, changes mode, or the address of the SBC changes

usage: display_manager.py                                the service
       display_manager.py happy | grumpy | helix         switch
       display_manager.py status | address | get | on | off"""
import ipaddress
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oc_net  # noqa: E402

PORT = int(os.environ.get("OC_PRINTER_API_PORT") or 8765)
CONFIG = os.environ.get("OC_CONFIG_FILE") or os.path.expanduser("~/printer_data/config/config.json")
NAME = "opencreatorsoc.local"
EVERY = float(os.environ.get("OC_DM_EVERY") or 10)
AGAIN = 60                       # rounds: the address is checked again anyway, every 10 minutes
SCREENS = ("happy", "grumpy", "helix")
STOP = threading.Event()


class Refused(Exception):
    """The printer answered, and said no."""


class TooOld(Exception):
    """Its API Server does not know the command."""


def log(text):
    print(time.strftime("%Y-%m-%d %H:%M:%S ") + text, flush=True)


# ---------------------------------------------------------------- the printer
def resolve(host):
    """IPv4 of a name, or None."""
    try:
        return str(ipaddress.IPv4Address(host))
    except ValueError:
        pass
    ip = oc_net.known(host)
    if ip:
        return ip
    for command in (["avahi-resolve-host-name", "-4", host], ["resolvectl", "query", "-4", "--legend=no", host]):
        if not shutil.which(command[0]):
            continue
        try:
            out = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True, timeout=6).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        found = re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", out)
        if found:
            return found.group(0)
    try:
        return socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
    except OSError:
        return None


class Printer:
    """By IP, that is quicker. The name is asked again only when the address does not answer."""

    def __init__(self):
        self.ip = None

    def find(self):
        try:
            with open(CONFIG, encoding="utf-8") as f:
                saved = str(json.load(f).get("creator_ip") or "").strip()      # of the Mode Monitor
        except (OSError, ValueError, AttributeError):
            saved = ""
        for host in dict.fromkeys(h for h in (oc_net.linked() or "", saved, NAME) if re.fullmatch(r"[A-Za-z0-9.-]+", h)):
            ip = resolve(host)
            if ip:
                return ip
        return None

    def request(self, path, body=None, timeout=5):
        for again in (False, True):
            if again or not self.ip:
                old, self.ip = self.ip, self.find()
                if not self.ip or (again and self.ip == old):
                    raise OSError("the printer does not answer")
            try:
                r = urllib.request.Request("http://%s:%d%s" % (self.ip, PORT, path), body,
                                           {"Content-Type": "text/plain"} if body is not None else {})
                with oc_net.send(r, timeout=timeout) as answer:
                    return json.load(answer)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise TooOld() from None
                raise OSError("API Server of the printer: %s" % e) from None
            except OSError as e:
                if again:
                    raise OSError("the printer does not answer: %s" % e) from None
        raise OSError("the printer does not answer")

    def screen(self, what):
        answer = self.request("/api/cmd/oc-screen", what.encode(), 40)
        if answer.get("success") is not True:
            raise Refused(str(answer.get("stderr") or answer.get("stdout") or "no answer").strip())
        return str(answer.get("stdout") or "").strip()

    def my_ip(self):
        """The address of this SBC, as the printer sees it."""
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((self.ip, PORT))
            return s.getsockname()[0]


# ---------------------------------------------------------------- the service
class Manager:
    def __init__(self, printer):
        self.printer = printer
        self.there = None        # does it answer?
        self.asked = None        # the screen of its file, as last seen
        self.place = None        # (mode, address of this SBC) of the last check
        self.rounds = 0
        self.old = False
        self.no = ""             # the last refusal

    def round(self):
        try:
            now = self.printer.request("/api/status")
            mode, screen, me = now.get("mode"), now.get("screen"), self.printer.my_ip()
        except (OSError, ValueError, TooOld) as e:
            if self.there is not False:
                log(str(e) or "the API Server of the printer does not answer as expected")
            self.there, self.place = False, None
            return
        if not self.there:
            log("printer: %s, %s mode, screen %s" % (self.printer.ip, mode, screen))
        self.there = True
        self.rounds += 1
        try:
            if (mode, me) != self.place or self.rounds >= AGAIN:
                self.rounds = 0
                if self.printer.screen("address") == "not here":
                    self.printer.screen("on")           # not done by the installer: the printer was off, or its API Server too old
                    log("the macros SCREEN_ are on the printer")
                    self.printer.screen("get")          # and the screens that are missing
                self.place = (mode, me)
                self.no = ""
            if screen in SCREENS and screen != self.asked:
                said = self.printer.screen(screen)
                if "already on" not in said:
                    log(said)
                self.asked = screen
            self.old = False
        except Refused as e:
            if str(e) != self.no:
                log("the printer says: %s" % e)
            self.no = str(e)
            if self.place == (mode, me):        # a switch: not asked twice. What is before it is tried again
                self.asked = screen
        except TooOld:
            if not self.old:
                log("the API Server of the printer is too old: update it (1.31.0 or later)")
            self.old = True
        except (OSError, ValueError) as e:
            log(str(e))

    def run(self):
        while not STOP.is_set():
            self.round()
            STOP.wait(EVERY)


# ---------------------------------------------------------------- by hand, and from the scripts
def want_helix(printer):
    """A printer with 256 MB of memory: HelixScreen only if the user wants it all the same. Asked once, on a terminal."""
    now = json.loads(printer.screen("status"))          # an API Server before 1.39.0 says nothing of this
    if now.get("small_memory") is not True or "helix" in now.get("installed", []) or now.get("no_helix") is not False:
        return False
    try:
        with open("/dev/tty", "r+b", buffering=0) as tty:
            tty.write(b"The printer has only 256 MB of memory. HelixScreen is not recommended: it can run the printer out of memory.\n"
                      b"Install HelixScreen anyway? [y/N]: ")
            answer = tty.readline().strip().lower()
    except OSError:
        return False
    if answer in (b"y", b"yes"):
        return True
    printer.screen("no-helix")
    return False


def get(printer):
    """The screens that are missing are downloaded by the printer: how it goes is said here."""
    said = printer.screen("get-helix" if want_helix(printer) else "get")
    if said != "downloading":
        return said
    before, end = "", time.monotonic() + 600
    while time.monotonic() < end:
        time.sleep(2)
        now = json.loads(printer.screen("status"))
        if not now["busy"]:
            return now["last"]
        if now["last"] != before:
            before = now["last"]
            print(before, flush=True)
    return "it takes long: it goes on by itself on the printer"


def main(args):
    printer = Printer()
    if not args:
        for s in (signal.SIGTERM, signal.SIGINT):
            signal.signal(s, lambda *_: STOP.set())
        log("OC Tunneled Display Manager")
        Manager(printer).run()
        return 0
    if len(args) != 1 or args[0] not in SCREENS + ("status", "address", "get", "on", "off"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        print(get(printer) if args[0] == "get" else printer.screen(args[0]))
        return 0
    except Refused as e:
        print("The printer says: %s" % e, file=sys.stderr)
        return 1
    except TooOld:
        print("The API Server of the printer is too old: update it (oc-plugin update api-server on the printer), 1.31.0 or later.", file=sys.stderr)
        return 3
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
