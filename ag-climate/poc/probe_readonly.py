#!/usr/bin/env python3
"""
AG CLIMATE - read-only local probe for Mitsubishi Wi-Fi adapters.

SAFETY CONTRACT (by design, not by option):
  * Sends NO control commands. No POST requests at all.
  * HTTP: only GET requests to "/" and "/unitinfo".
  * ECHONET Lite: only ESV=0x62 (Get) for read-only properties.
  * Does not touch MELCloud, does not need any credentials.
  * Writes results to ./results/ (git-ignored). Do not commit them.

Usage (on the Mac that is on the same Wi-Fi as the air conditioners):
  python3 probe_readonly.py discover            # passive: ARP table + ECHONET multicast
  python3 probe_readonly.py probe 192.168.1.50  # read-only probe of ONE adapter

Python 3.9+ standard library only. Nothing to install.
"""
import json, os, re, socket, struct, subprocess, sys, time, urllib.request
from datetime import datetime

ECHONET_PORT = 3610
ECHONET_MCAST = "224.0.23.0"
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")

# ECHONET Lite read-only properties
EPC_NAMES = {
    0x80: "operation_status (0x30=ON, 0x31=OFF)",
    0x82: "standard_version",
    0x83: "identification_number",
    0x8A: "manufacturer_code (0x000006 = Mitsubishi Electric)",
    0x8C: "product_code",
    0x8D: "serial_number",
    0x9F: "get_property_map",
    0xB0: "operation_mode (0x41 auto,0x42 cool,0x43 heat,0x44 dry,0x45 fan)",
    0xB3: "set_temperature_C",
    0xBB: "room_temperature_C",
    0xBE: "outdoor_temperature_C",
    0xA0: "fan_speed",
}
NODE_PROFILE = (0x0E, 0xF0, 0x01)
AIRCON = (0x01, 0x30, 0x01)
CONTROLLER = (0x05, 0xFF, 0x01)


def save(name, data):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    path = os.path.join(RESULTS_DIR, f"{name}-{datetime.now():%Y%m%d-%H%M%S}.json")
    with open(path, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"\n[saved] {path}  (local only, do not commit)")


def el_get_frame(tid, deoj, epcs):
    body = bytes(CONTROLLER) + bytes(deoj) + bytes([0x62, len(epcs)])
    for epc in epcs:
        body += bytes([epc, 0x00])
    return bytes([0x10, 0x81]) + struct.pack(">H", tid) + body


def el_parse(data):
    if len(data) < 12 or data[0:2] != b"\x10\x81":
        return None
    out = {"seoj": data[4:7].hex(), "esv": hex(data[10]), "props": {}}
    opc, i = data[11], 12
    for _ in range(opc):
        if i + 2 > len(data):
            break
        epc, pdc = data[i], data[i + 1]
        edt = data[i + 2:i + 2 + pdc]
        out["props"][hex(epc)] = {"name": EPC_NAMES.get(epc, "?"), "raw": edt.hex(),
                                  "value": decode(epc, edt)}
        i += 2 + pdc
    return out


def decode(epc, edt):
    if not edt:
        return None
    if epc == 0x80:
        return {0x30: "ON", 0x31: "OFF"}.get(edt[0], edt.hex())
    if epc == 0xB0:
        return {0x41: "auto", 0x42: "cool", 0x43: "heat", 0x44: "dry", 0x45: "fan",
                0x40: "other"}.get(edt[0], edt.hex())
    if epc in (0xB3, 0xBB, 0xBE):
        v = struct.unpack("b", edt[:1])[0]
        return None if v in (126, 127, -128) else v
    if epc == 0x8A:
        return "Mitsubishi Electric" if edt.hex() == "000006" else edt.hex()
    if epc in (0x8C, 0x8D):
        return edt.decode("ascii", "replace").strip("\x00 ")
    return edt.hex()


def el_request(ip, deoj, epcs, timeout=3.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(("", ECHONET_PORT))
    except OSError:
        s.bind(("", 0))  # responses may not arrive if 3610 is busy
    s.settimeout(timeout)
    s.sendto(el_get_frame(1, deoj, epcs), (ip, ECHONET_PORT))
    try:
        while True:
            data, addr = s.recvfrom(2048)
            if addr[0] == ip:
                return el_parse(data)
    except socket.timeout:
        return None
    finally:
        s.close()


def http_get(ip, path, timeout=4):
    try:
        req = urllib.request.Request(f"http://{ip}{path}", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(4000)
            return {"status": r.status, "headers": dict(r.headers),
                    "body_preview": body.decode("utf-8", "replace")[:1500]}
    except Exception as e:  # noqa: BLE001
        status = getattr(e, "code", None)
        return {"status": status, "error": f"{type(e).__name__}: {e}"}


def tcp_open(ip, port, timeout=1.5):
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def discover():
    print("== 1. ARP table (passive, devices this Mac already talked to)")
    arp = subprocess.run(["arp", "-a"], capture_output=True, text=True).stdout
    entries = re.findall(r"\(([\d.]+)\) at ([0-9a-f:]+)", arp)
    for ip, mac in entries:
        print(f"   {ip:16} {mac}")
    print("   Tip: compare MAC addresses with the label on each adapter / router DHCP list.")

    print("\n== 2. ECHONET Lite multicast discovery (read-only Get, 5 s)")
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("", ECHONET_PORT))
    except OSError as e:
        print(f"   cannot bind UDP 3610 ({e}); multicast replies may be missed")
        s.bind(("", 0))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    s.sendto(el_get_frame(2, NODE_PROFILE, [0xD6, 0x8A]), (ECHONET_MCAST, ECHONET_PORT))
    s.settimeout(1.0)
    found, end = {}, time.time() + 5
    while time.time() < end:
        try:
            data, addr = s.recvfrom(2048)
        except socket.timeout:
            continue
        p = el_parse(data)
        if p and addr[0] not in found:
            found[addr[0]] = p
            print(f"   ECHONET reply from {addr[0]}: {json.dumps(p['props'])}")
    s.close()
    if not found:
        print("   No ECHONET Lite replies. Expected for MAC-567IF-E (see report).")

    print("\n== 3. Quick port check on ARP hosts (TCP 80 only, connect + close)")
    web = []
    for ip, _ in entries:
        if tcp_open(ip, 80, 0.6):
            web.append(ip)
            print(f"   {ip} has port 80 open")
    save("discover", {"arp": entries, "echonet": found, "port80": web})


def probe(ip):
    print(f"== Read-only probe of {ip}")
    res = {"ip_last_octet": ip.split(".")[-1], "time": datetime.now().isoformat()}
    res["tcp"] = {p: tcp_open(ip, p) for p in (80, 443, 8080)}
    print(f"   TCP ports: {res['tcp']}")
    if res["tcp"][80]:
        for path in ("/", "/unitinfo"):
            r = http_get(ip, path)
            res[f"http_get{path}"] = r
            print(f"   GET {path} -> {r.get('status')} {r.get('error','')}")
            if r.get("body_preview"):
                print("      " + r["body_preview"][:400].replace("\n", " "))
    print("   ECHONET Lite Get (node profile) ...")
    res["echonet_node"] = el_request(ip, NODE_PROFILE, [0x8A, 0xD6, 0x83])
    print(f"      {res['echonet_node']}")
    print("   ECHONET Lite Get (air conditioner object) ...")
    res["echonet_aircon"] = el_request(
        ip, AIRCON, [0x80, 0xB0, 0xB3, 0xBB, 0xBE, 0xA0, 0x8A, 0x8C, 0x9F])
    print(f"      {json.dumps(res['echonet_aircon'], indent=2) if res['echonet_aircon'] else None}")
    verdict = []
    if res["echonet_aircon"]:
        verdict.append("ECHONET Lite local read: WORKS")
    if res.get("http_get/unitinfo", {}).get("status") == 200:
        verdict.append("HTTP /unitinfo local read: WORKS")
    res["verdict"] = verdict or ["No local read-only interface answered"]
    print("\n== VERDICT: " + "; ".join(res["verdict"]))
    save("probe", res)


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "discover":
        discover()
    elif len(sys.argv) >= 3 and sys.argv[1] == "probe":
        probe(sys.argv[2])
    else:
        print(__doc__)
