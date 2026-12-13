"""
dada_net.py - lets several Dada Sonifiers talk to each other over the network.

Works over Wi-Fi or an Ethernet/Thunderbolt cable (same code), stdlib only.

How it works
- Every sonifier broadcasts a small "hello" every few seconds on UDP port
  47474, so computers find each other automatically (no IP addresses to type).
  It uses the real broadcast address of every network it is on (home Wi-Fi,
  phone hotspot, cable ...) and checks again every 10 s, so switching networks
  while it runs is fine. Once a computer is known, it is also sent to directly.
- A reply is passed to ONE other computer: the next one in a ring sorted by
  name. That computer answers and passes it on, so a single conversation
  travels around the room instead of everyone answering everyone.
- The next speaker is picked at random among the other computers.
- Conversations go on forever (DADA_NET_HOPS=0) or stop after that many turns.
- A computer with the network switched off is skipped by the others.

Settings (environment variables)
  DADA_NAME        name shown to the others (default: the Mac's host name)
  DADA_NET_PORT    UDP port (default 47474) - all computers must use the same
  DADA_NET_PEERS   extra addresses or names to send to, e.g. "172.20.10.4,m4-1.local"
                   (only needed if a network blocks broadcasts)
  DADA_NET_HOPS    turns per conversation before it stops (default 0 = endless)
"""

import json
import os
import random
import re
import socket
import subprocess
import threading
import time
import uuid

PORT = int(os.environ.get("DADA_NET_PORT", "47474"))
MAX_HOPS = int(os.environ.get("DADA_NET_HOPS", "0"))   # 0 = endless
HELLO_EVERY = 3.0      # seconds between "I'm here" messages
PEER_TIMEOUT = 10.0    # a peer not heard from for this long is gone


REFRESH_EVERY = 10.0   # seconds between checks of our own network addresses


def _interfaces():
    """[(ip, broadcast)] of every active IPv4 network (Wi-Fi, hotspot, cable).
    Read from ifconfig, so a phone hotspot's small subnet gets the right broadcast."""
    try:
        out = subprocess.run(["ifconfig"], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for m in re.finditer(r"inet (?:addr:)?(\d+\.\d+\.\d+\.\d+)[^\n]*?(?:broadcast|Bcast:)\s*(\d+\.\d+\.\d+\.\d+)", out):
        if not m.group(1).startswith("127."):
            found.append((m.group(1), m.group(2)))
    return found


def _local_ip():
    """The address this computer uses on the network (no packet is sent)."""
    for probe in ("8.8.8.8", "192.168.1.1", "172.20.10.1", "10.0.0.1"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect((probe, 9))
            ip = s.getsockname()[0]
            s.close()
            if not ip.startswith("0."):
                return ip
        except OSError:
            pass
    ifs = _interfaces()
    return ifs[0][0] if ifs else "127.0.0.1"


class DadaNet:
    def __init__(self, on_turn, name=None, model="", log=print):
        """on_turn(text, sender_name, sender_model, hop, direct) is called when it is our turn.
        direct=True: someone pinged us with a typed phrase (not a reply in the ring)."""
        self.on_turn = on_turn
        self.log = log
        self.id = uuid.uuid4().hex[:12]
        self.name = name or os.environ.get("DADA_NAME") or socket.gethostname().split(".")[0]
        self.model = model
        self.enabled = False
        self.peers = {}                 # id -> {name, model, ip, seen, on}
        self.last_from = ""             # for the UI
        self._seen_msgs = []            # recent message ids (a broadcast can arrive twice)
        self._lock = threading.Lock()
        self.send_error = ""            # e.g. macOS "Local Network" access not allowed yet
        self.extra = [p.strip() for p in os.environ.get("DADA_NET_PEERS", "").split(",") if p.strip()]
        self.ip, self.targets = "127.0.0.1", ["255.255.255.255"]
        self._refresh_targets(first=True)

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.bind(("", PORT))
        threading.Thread(target=self._listen, daemon=True).start()
        threading.Thread(target=self._hello_loop, daemon=True).start()
        self.log(f"[NET] ready as '{self.name}' ({self.ip}), UDP port {PORT}, network OFF")

    # ---- sending -----------------------------------------------------------
    def _refresh_targets(self, first=False):
        """Find our address and broadcast addresses again (the network may have changed)."""
        ifs = _interfaces()
        ip = _local_ip()
        targets = ["255.255.255.255"] + [b for _, b in ifs]
        if not ifs and ip.count(".") == 3 and not ip.startswith("127."):
            targets.append(ip.rsplit(".", 1)[0] + ".255")              # fallback guess (/24)
        for p in self.extra:                                           # names like m4-1.local
            try:
                targets.append(socket.gethostbyname(p))
            except OSError:
                pass
        targets = list(dict.fromkeys(targets))                         # no duplicates
        if not first and ip != self.ip:
            self.log(f"[NET] network changed: now {ip} (was {self.ip})")
        self.ip, self.targets = ip, targets

    def _send(self, msg):
        data = json.dumps(msg).encode("utf-8")
        ok, err = False, ""
        with self._lock:                       # known computers also get it directly
            direct = [p["ip"] for p in self.peers.values()]
        for t in list(dict.fromkeys(self.targets + direct)):
            try:
                self.sock.sendto(data, (t, PORT))
                ok = True
            except OSError as e:
                err = e.strerror or str(e)
        if not ok and err != self.send_error:
            hint = ("no network right now (switching Wi-Fi?)" if "unreachable" in err.lower()
                    else "on macOS allow 'Local Network' for this app in System Settings > "
                         "Privacy & Security > Local Network")
            self.log(f"[NET] cannot send ({err}) - {hint}")
        if ok and self.send_error:
            self.log("[NET] sending works again")
        self.send_error = "" if ok else err

    def _hello_loop(self):
        last_refresh = time.time()
        while True:
            if time.time() - last_refresh > REFRESH_EVERY:
                self._refresh_targets()
                last_refresh = time.time()
            self._send({"type": "hello", "id": self.id, "name": self.name,
                        "model": self.model, "on": self.enabled})
            time.sleep(HELLO_EVERY)

    def set_enabled(self, on):
        self.enabled = bool(on)
        self._send({"type": "hello", "id": self.id, "name": self.name,
                    "model": self.model, "on": self.enabled})
        self.log(f"[NET] network {'ON' if self.enabled else 'OFF'}")

    def active_peers(self):
        now = time.time()
        with self._lock:
            return {pid: p for pid, p in self.peers.items()
                    if p["on"] and now - p["seen"] < PEER_TIMEOUT}

    def all_peers(self):
        """Every computer heard from recently (network on or off), sorted by name."""
        now = time.time()
        with self._lock:
            items = [(pid, dict(p)) for pid, p in self.peers.items() if now - p["seen"] < PEER_TIMEOUT]
        return sorted(items, key=lambda kv: kv[1]["name"].lower())

    def send_to(self, peer_id, text):
        """Send a phrase directly to one computer (a 'ping'). It answers and, if its
        network is on, passes its reply on around the ring."""
        if not text.strip():
            return None
        self._send({"type": "turn", "id": self.id, "name": self.name, "model": self.model,
                    "to": peer_id, "text": text[:600], "hop": 0, "direct": True,
                    "msg": uuid.uuid4().hex[:12]})
        name = self.peers.get(peer_id, {}).get("name", "?")
        self.log(f"[NET] ping -> {name}: {text[:60]}")
        return name

    def next_peer(self):
        """Who speaks next: one of the other computers, chosen at random."""
        peers = self.active_peers()
        if not peers:
            return None
        return random.choice(sorted(peers))

    def pass_turn(self, text, hop):
        """Send our reply to the next computer. Returns its name, or None."""
        ended = MAX_HOPS > 0 and hop >= MAX_HOPS
        if not self.enabled or ended or not text.strip():
            if self.enabled and ended:
                self.log(f"[NET] conversation ended after {hop} turns")
            return None
        to = self.next_peer()
        if not to:
            return None
        msg_id = uuid.uuid4().hex[:12]
        self._send({"type": "turn", "id": self.id, "name": self.name, "model": self.model,
                    "to": to, "text": text[:600], "hop": hop + 1, "msg": msg_id})
        name = self.peers.get(to, {}).get("name", "?")
        self.log(f"[NET] -> {name} (turn {hop + 1}{'/' + str(MAX_HOPS) if MAX_HOPS else ''}): {text[:60]}")
        return name

    # ---- receiving ---------------------------------------------------------
    def _listen(self):
        while True:
            try:
                data, (ip, _) = self.sock.recvfrom(65536)
                msg = json.loads(data.decode("utf-8"))
            except (OSError, ValueError):
                continue
            sender = msg.get("id")
            if not sender or sender == self.id:
                continue
            with self._lock:
                # a computer that restarted comes back with a new id: forget its old entry
                for pid in [pid for pid, p in self.peers.items()
                            if pid != sender and p["name"] == msg.get("name") and p["ip"] == ip]:
                    del self.peers[pid]
                self.peers[sender] = {"name": msg.get("name", "?"), "model": msg.get("model", ""),
                                      "ip": ip, "seen": time.time(),
                                      "on": msg.get("on", True) if msg.get("type") == "hello"
                                      else True}
            if msg.get("type") != "turn" or msg.get("to") != self.id:
                continue
            if msg.get("msg") in self._seen_msgs:          # same message via two broadcasts
                continue
            self._seen_msgs = (self._seen_msgs + [msg.get("msg")])[-50:]
            if not self.enabled:
                continue
            self.last_from = msg.get("name", "?")
            direct = bool(msg.get("direct"))
            self.log(f"[NET] <- {self.last_from} ({'ping' if direct else 'turn ' + str(msg.get('hop'))}): "
                     f"{msg.get('text', '')[:60]}")
            try:
                self.on_turn(msg.get("text", ""), self.last_from, msg.get("model", ""),
                             int(msg.get("hop", 1)), direct)
            except Exception as e:
                self.log(f"[NET] turn handler failed: {e}")

    def status(self):
        if self.send_error:
            return f"Network: cannot send ({self.send_error}) - allow Local Network access"
        n = len(self.active_peers())
        if not self.enabled:
            return f"Network OFF  ({n} peer{'s' if n != 1 else ''} on)"
        s = f"Network ON · me {self.ip} · {n} peer{'s' if n != 1 else ''}"
        return s + (f" · last from {self.last_from}" if self.last_from else "")
