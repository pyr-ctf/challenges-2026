"""Chambre Froide pcap generator: hand-built TCP sessions, deterministic per flag."""
import hashlib
import pathlib
import random
import struct
import sys
from email.utils import format_datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from scapy.layers.inet import IP, TCP  # noqa: E402
from scapy.layers.l2 import Ether  # noqa: E402
from scapy.packet import Raw  # noqa: E402

import scenario as sc  # noqa: E402

MSS = 1448
WINDOW = 64240
REASONS = {200: "OK", 302: "Found", 401: "Unauthorized", 404: "Not Found"}


def encode_chunks(flag):
    """unit id -> 8 big-endian 16-bit register values (flag chunk XOR KEY)."""
    try:
        raw = flag.encode("ascii")
    except UnicodeEncodeError:
        raise ValueError("flag must be ASCII")
    if len(raw) > sc.FLAG_BYTES:
        raise ValueError(f"flag too long ({len(raw)} > {sc.FLAG_BYTES} bytes)")
    if not raw.endswith(b"}") or raw.count(b"}") != 1:
        raise ValueError("flag must contain exactly one '}', at the end")
    prng = random.Random(int.from_bytes(hashlib.sha256(b"pad" + raw).digest()[:8], "big"))
    pad = bytes(prng.choice([b for b in range(256) if b != 0x7D])
                for _ in range(sc.FLAG_BYTES - len(raw)))
    raw += pad
    out = {}
    for i, unit in enumerate(sc.ORDER):
        chunk = raw[i * sc.CHUNK:(i + 1) * sc.CHUNK]
        x = bytes(b ^ sc.KEY[j % len(sc.KEY)] for j, b in enumerate(chunk))
        out[unit] = list(struct.unpack(">8H", x))
    return out


def _us(dt):
    return int(dt.timestamp()) * 1_000_000


class Flow:
    """One TCP session with correct seq/ack; times are integer microseconds."""

    def __init__(self, out, rng, cip, sip, cport, sport, cmac, smac):
        self.out, self.rng = out, rng
        self.cip, self.sip, self.cport, self.sport = cip, sip, cport, sport
        self.cmac, self.smac = cmac, smac
        self.cseq = rng.getrandbits(32)
        self.sseq = rng.getrandbits(32)

    def _emit(self, from_client, flags, payload, t):
        if from_client:
            e = Ether(src=self.cmac, dst=self.smac)
            ip = IP(src=self.cip, dst=self.sip, flags="DF", ttl=64)
            tcp = TCP(sport=self.cport, dport=self.sport, seq=self.cseq,
                      ack=self.sseq if "A" in flags else 0, flags=flags, window=WINDOW)
        else:
            e = Ether(src=self.smac, dst=self.cmac)
            ip = IP(src=self.sip, dst=self.cip, flags="DF", ttl=64)
            tcp = TCP(sport=self.sport, dport=self.cport, seq=self.sseq,
                      ack=self.cseq, flags=flags, window=WINDOW)
        if "S" in flags:
            tcp.options = [("MSS", 1460)]
        pkt = e / ip / tcp
        if payload:
            pkt = pkt / Raw(payload)
        pkt.time = t / 1e6
        self.out.append((t, len(self.out), pkt))
        adv = len(payload) + (1 if ("S" in flags or "F" in flags) else 0)
        if from_client:
            self.cseq = (self.cseq + adv) & 0xFFFFFFFF
        else:
            self.sseq = (self.sseq + adv) & 0xFFFFFFFF

    def _dt(self):
        return self.rng.randint(120, 600)

    def handshake(self, t):
        self._emit(True, "S", b"", t)
        t += self._dt()
        self._emit(False, "SA", b"", t)
        t += self._dt()
        self._emit(True, "A", b"", t)
        return t + self._dt()

    def data(self, from_client, payload, t):
        for i in range(0, len(payload), MSS):
            self._emit(from_client, "PA", payload[i:i + MSS], t)
            t += self._dt()
        return t

    def ack(self, from_client, t):
        self._emit(from_client, "A", b"", t)
        return t + self._dt()

    def close(self, t, server_first=True):
        a = not server_first
        self._emit(a, "FA", b"", t)
        t += self._dt()
        self._emit(not a, "FA", b"", t)
        t += self._dt()
        self._emit(a, "A", b"", t)
        return t + self._dt()


# --- Modbus ------------------------------------------------------------

def adu(tid, unit, pdu):
    return struct.pack(">HHHB", tid, 0, len(pdu) + 1, unit) + pdu


class Gateway:
    """State of the gateway: what a unit answers at a given moment (us)."""

    def __init__(self, written):
        self.written = written  # unit -> dict(reg -> value or list) set by writes

    def label_words(self, unit, t):
        lab = self.written.get(unit, {}).get("label")
        if lab and t >= lab[0]:
            return lab[1]
        b = sc.LABELS[unit].ljust(16).encode()
        return list(struct.unpack(">8H", b))

    def temp(self, unit, t):
        base = sc.BASE_TEMP[unit] + ((unit * 7 + (t // 30_000_000) * 13) % 3) - 1
        ts = _us(sc.SABOTAGE_UNIT_TS[unit])
        if t >= ts:
            base += (t - ts) // (sc.RISE_SECONDS_PER_UNIT * 1_000_000)
        return min(base, sc.TEMP_CAP)

    def setpoint(self, unit, t):
        if unit == sc.OPERATOR_UNIT and t >= _us(sc.OPERATOR_CHANGE_TS):
            return sc.OPERATOR_SETPOINT_AFTER
        return sc.SETPOINT


class ModbusSession:
    def __init__(self, flow, gw, rng):
        self.f, self.gw, self.rng, self.tid = flow, gw, rng, 0

    def _tx(self, unit, req_pdu, resp_pdu, t):
        self.tid += 1
        t = self.f.data(True, adu(self.tid, unit, req_pdu), t) + self.rng.randint(300, 2500)
        t = self.f.data(False, adu(self.tid, unit, resp_pdu), t)
        return self.f.ack(True, t + self.rng.randint(100, 900))

    def read(self, unit, addr, count, t):
        words = []
        for a in range(addr, addr + count):
            if a == sc.REG_TEMP:
                words.append(self.gw.temp(unit, t))
            elif a == sc.REG_SETPOINT:
                words.append(self.gw.setpoint(unit, t))
            elif sc.REG_LABEL <= a < sc.REG_LABEL + sc.LABEL_REGS:
                words.append(self.gw.label_words(unit, t)[a - sc.REG_LABEL])
            else:
                words.append(0)
        pdu_r = struct.pack(">BHH", 3, addr, count)
        pdu_a = struct.pack(">BB", 3, 2 * count) + struct.pack(f">{count}H", *words)
        return self._tx(unit, pdu_r, pdu_a, t)

    def write_single(self, unit, addr, value, t):
        pdu = struct.pack(">BHH", 6, addr, value)
        return self._tx(unit, pdu, pdu, t)

    def write_multi(self, unit, addr, values, t):
        n = len(values)
        pdu_r = struct.pack(">BHHB", 16, addr, n, 2 * n) + struct.pack(f">{n}H", *values)
        pdu_a = struct.pack(">BHH", 16, addr, n)
        return self._tx(unit, pdu_r, pdu_a, t)


# --- HTTP --------------------------------------------------------------

def _http_bytes(r):
    req_path = r["path"] + ("?" + r["query"] if r["query"] else "")
    head = [f"{r['method']} {req_path} HTTP/1.1"]
    h = dict(r["headers"])
    body = r["body"].encode() if r["body"] is not None else b""
    if r["body"] is not None:
        h["Content-Length"] = str(len(body))
    head += [f"{k}: {v}" for k, v in h.items()]
    req = ("\r\n".join(head) + "\r\n\r\n").encode() + body
    rb = r["response_body"].encode()
    rh = [f"HTTP/1.1 {r['status']} {REASONS[r['status']]}",
          "Date: " + format_datetime(r["ts"], usegmt=True),
          f"Server: {sc.SERVER_HEADER}", "Content-Type: text/html",
          f"Content-Length: {len(rb)}", "Connection: close"]
    rh += [f"{k}: {v}" for k, v in r["resp_headers"].items()]
    return req, ("\r\n".join(rh) + "\r\n\r\n").encode() + rb


def _tls_record(rng, ctype, n, ver=b"\x03\x03", hello=None):
    if hello:
        # structurally valid Client/Server Hello, filler in a padding extension
        if hello == 1:
            core = (b"\x03\x03" + rng.randbytes(32) + b"\x00" + b"\x00\x02\x13\x01"
                    + b"\x01\x00")
        else:
            core = b"\x03\x03" + rng.randbytes(32) + b"\x00" + b"\x13\x01" + b"\x00"
        pad = n - 4 - len(core) - 2 - 4
        ext = b"\x00\x15" + pad.to_bytes(2, "big") + rng.randbytes(pad)
        hs = core + len(ext).to_bytes(2, "big") + ext
        body = bytes([hello]) + len(hs).to_bytes(3, "big") + hs
    else:
        body = rng.randbytes(n)
    return bytes([ctype]) + ver + len(body).to_bytes(2, "big") + body


# --- build -------------------------------------------------------------

def build_packets(flag):
    chunks = encode_chunks(flag)
    rng = random.Random(int.from_bytes(hashlib.sha256(flag.encode()).digest()[:8], "big"))
    out = []
    port = [32768 + rng.randint(0, 4000)]

    def nport():
        port[0] += rng.randint(1, 9)
        return port[0]

    mac = sc.MACS
    sv, gwip = sc.SUPERVISOR_IP, sc.GATEWAY_IP
    written = {u: {"label": (_us(sc.SABOTAGE_UNIT_TS[u]) + 1,
                             chunks[u])} for u in sc.UNITS}
    gw = Gateway(written)
    t0 = _us(sc.WINDOW_START)
    tend = _us(sc.WINDOW_END)

    def modbus_flow(cip):
        return Flow(out, rng, cip, gwip, nport(), sc.MODBUS_PORT, mac[cip], mac[gwip])

    # 1. persistent polling session (supervisor -> gateway)
    pf = modbus_flow(sv)
    ps = ModbusSession(pf, gw, rng)
    t = pf.handshake(t0 + 500_000)
    for u in sc.UNITS:
        t = ps.read(u, sc.REG_LABEL, sc.LABEL_REGS, t + 200_000)
    k = 1
    while True:
        base = t0 + 1_000_000 + k * sc.POLL_PERIOD_S * 1_000_000
        if base + 2_000_000 > tend - 2_000_000:
            break
        t = base
        for u in sc.UNITS:
            t = ps.read(u, sc.REG_TEMP, 2, t + rng.randint(150_000, 350_000))
        k += 1
    pf.close(tend - 500_000, server_first=False)

    # 2. legit operator change from the workstation
    of = modbus_flow(sc.WORKSTATION_IP)
    os_ = ModbusSession(of, gw, rng)
    t = of.handshake(_us(sc.OPERATOR_CHANGE_TS))
    t = os_.write_single(sc.OPERATOR_UNIT, sc.REG_SETPOINT, sc.OPERATOR_SETPOINT_AFTER, t)
    of.close(t + 400_000, server_first=False)

    # 3. sabotage session opened by sync.py on the supervisor
    sf = modbus_flow(sv)
    ss = ModbusSession(sf, gw, rng)
    t = sf.handshake(_us(sc.SABOTAGE_START) - 1_500_000)
    for u in sc.ORDER:
        t = _us(sc.SABOTAGE_UNIT_TS[u])
        t = ss.write_multi(u, sc.REG_LABEL, chunks[u], t)
        t = ss.write_single(u, sc.REG_DEFROST_END, sc.DEFROST_END_SABOTAGE, t + 300_000)
        t = ss.write_single(u, sc.REG_DEFROST_INTERVAL, sc.DEFROST_INTERVAL_SABOTAGE,
                            t + 300_000)
    sf.close(t + 500_000, server_first=False)

    # 4. HTTP requests (one connection each, Connection: close)
    for r in sc.HTTP_REQUESTS:
        cip = r["client"]
        cmac = mac.get(cip, sc.ROUTER_MAC)
        f = Flow(out, rng, cip, sv, nport(), sc.HTTP_PORT, cmac, mac[sv])
        req, resp = _http_bytes(r)
        t = f.handshake(_us(r["ts"]))
        t = f.data(True, req, t) + rng.randint(800, 4000)
        t = f.data(False, resp, t)
        f.close(t + rng.randint(200, 900))

    # 5. C2 fetches (opaque TLS-looking bytes, random from the seeded RNG)
    for ts, nreq, nresp in sc.C2_FETCHES:
        f = Flow(out, rng, sv, sc.C2_IP, nport(), sc.C2_PORT, mac[sv], sc.ROUTER_MAC)
        t = f.handshake(_us(ts))
        t = f.data(True, _tls_record(rng, 0x16, 250, b"\x03\x01", hello=0x01), t) + 9000
        t = f.data(False, _tls_record(rng, 0x16, 1200, hello=0x02), t)
        t = f.data(True, _tls_record(rng, 0x14, 6) + _tls_record(rng, 0x17, 45), t + 6000)
        t = f.data(True, _tls_record(rng, 0x17, nreq), t + 300) + 12000
        t = f.data(False, _tls_record(rng, 0x17, nresp), t)
        t = f.ack(True, t)
        f.close(t + 400_000, server_first=False)

    out.sort(key=lambda x: (x[0], x[1]))
    return [p for _, _, p in out]


def _block(btype, body):
    pad = (-len(body)) % 4
    n = 12 + len(body) + pad
    return struct.pack("<II", btype, n) + body + b"\x00" * pad + struct.pack("<I", n)


def write(flag, path):
    pkts = build_packets(flag)
    buf = bytearray()
    buf += _block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    name = b"eth0"
    idb_opts = struct.pack("<HH", 2, len(name)) + name + b"\x00" * (-len(name) % 4)
    idb_opts += struct.pack("<HH", 0, 0)
    buf += _block(1, struct.pack("<HHI", 1, 0, 65535) + idb_opts)
    for p in pkts:
        data = bytes(p)
        us = round(p.time * 1e6)
        body = struct.pack("<IIIII", 0, us >> 32, us & 0xFFFFFFFF, len(data), len(data)) + data
        buf += _block(6, body)
    pathlib.Path(path).write_bytes(bytes(buf))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: pcap_gen.py <flag> <out.pcapng>")
    write(sys.argv[1], sys.argv[2])
