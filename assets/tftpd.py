#!/usr/bin/env python3
"""Minimal TFTP server (RFC 1350 + blksize/tsize) for Netcraze NC-1012 recovery.

Everything is served from port 69 on a single socket: that works with u-boot and with
any client, and avoids TID/NAT problems. Concurrent transfers are not supported, which
is fine for flashing.

    python tftpd.py serve <dir> [--port 69] [--only FILE] [--log FILE]
    python tftpd.py client <host> <port> <filename> <outfile>
"""
import os
import socket
import struct
import sys
import time

OP_RRQ, OP_WRQ, OP_DATA, OP_ACK, OP_ERROR, OP_OACK = 1, 2, 3, 4, 5, 6
BLOCK_DEFAULT = 512

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass


def log(msg, path=None, quiet=False):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    if not quiet:
        print(line, flush=True)
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def parse_request(data):
    parts = data[2:].split(b"\x00")
    if len(parts) < 2:
        return None
    filename = parts[0].decode("utf-8", "replace")
    mode = parts[1].decode("ascii", "replace").lower()
    opts = {}
    rest = parts[2:]
    for i in range(0, len(rest) - 1, 2):
        k = rest[i].decode("ascii", "replace").lower()
        v = rest[i + 1].decode("ascii", "replace")
        if k:
            opts[k] = v
    return filename, mode, opts


def wait_ack(sock, client, expect_block, logpath, retries=6, timeout=2.0):
    """Wait for the ACK of expect_block, ignoring packets from other peers."""
    for _ in range(retries):
        try:
            pkt, addr = sock.recvfrom(2048)
        except socket.timeout:
            return False
        if addr[0] != client[0]:
            continue
        op = struct.unpack("!H", pkt[:2])[0]
        if op == OP_ERROR:
            raise IOError("client returned ERROR: " + pkt[4:].decode("utf-8", "replace"))
        if op == OP_ACK and struct.unpack("!H", pkt[2:4])[0] == (expect_block & 0xFFFF):
            return True
    return False


def serve_file(sock, client, filename, opts, root, logpath):
    path = os.path.join(root, filename)
    size = os.path.getsize(path)
    blksize = BLOCK_DEFAULT
    if "blksize" in opts:
        try:
            blksize = max(8, min(int(opts["blksize"]), 65464))
        except ValueError:
            pass
    log(f"RRQ {filename} ({size} bytes) blksize={blksize} opts={opts}", logpath)

    if opts and ("blksize" in opts or "tsize" in opts):
        parts = []
        if "blksize" in opts:
            parts += [b"blksize", str(blksize).encode()]
        if "tsize" in opts:
            parts += [b"tsize", str(size).encode()]
        oack = struct.pack("!H", OP_OACK) + b"\x00".join(parts) + b"\x00"
        for _ in range(5):
            sock.sendto(oack, client)
            if wait_ack(sock, client, 0, logpath, retries=1, timeout=2.0):
                break
        else:
            log("no ACK for OACK - aborting", logpath)
            return

    sent = 0
    block = 1
    t0 = time.time()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(blksize)
            pkt = struct.pack("!HH", OP_DATA, block & 0xFFFF) + chunk
            ok = False
            for _ in range(6):
                sock.sendto(pkt, client)
                if wait_ack(sock, client, block, logpath):
                    ok = True
                    break
            if not ok:
                log(f"no ACK for block {block} - aborting", logpath)
                return
            sent += len(chunk)
            if block % 500 == 0 or len(chunk) < blksize:
                pct = sent * 100 // max(size, 1)
                log(f"  {sent}/{size} ({pct}%)", logpath)
            block += 1
            if len(chunk) < blksize:
                break
    dt = time.time() - t0
    log(f"DONE {filename}: {sent} bytes in {dt:.1f}s ({sent / 1024 / max(dt, .01):.0f} KB/s)", logpath)


def run_server(root, port, only, logpath, bind_addr="0.0.0.0"):
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((bind_addr, port))
    srv.settimeout(None)
    log(f"TFTP listening on {bind_addr}:{port} | root: {root} | expecting: {only or '*'}", logpath)
    while True:
        data, client = srv.recvfrom(2048)
        if len(data) < 4:
            continue
        op = struct.unpack("!H", data[:2])[0]
        if op != OP_RRQ:
            continue
        parsed = parse_request(data)
        if not parsed:
            continue
        filename, _mode, opts = parsed
        log(f"request from {client[0]}:{client[1]} -> {filename}", logpath)
        if only and filename != only:
            srv.sendto(struct.pack("!HH", OP_ERROR, 1) + b"File not found\x00", client)
            log(f"  refused: expected {only}", logpath)
            continue
        if not os.path.isfile(os.path.join(root, filename)):
            srv.sendto(struct.pack("!HH", OP_ERROR, 1) + b"File not found\x00", client)
            log("  refused: file not found", logpath)
            continue
        try:
            sock_timeout = srv.gettimeout()
            srv.settimeout(2.0)
            serve_file(srv, client, filename, opts, root, logpath)
            srv.settimeout(sock_timeout)
        except Exception as e:  # noqa: BLE001
            log(f"  ERROR: {e}", logpath)


def run_client(host, port, filename, outfile):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(3.0)
    req = struct.pack("!H", OP_RRQ) + filename.encode() + b"\x00octet\x00blksize\x001024\x00tsize\x000\x00"
    s.sendto(req, (host, port))
    block = 1
    total = 0
    blksize = 1024
    with open(outfile, "wb") as f:
        while True:
            data, addr = s.recvfrom(70000)
            if block == 1 and not globals().get("_printed"):
                print(f"client: server replies from {addr[0]}:{addr[1]}")
                globals()["_printed"] = True
            op = struct.unpack("!H", data[:2])[0]
            if op == OP_ERROR:
                raise IOError(data[4:].decode("utf-8", "replace"))
            if op == OP_OACK:
                s.sendto(struct.pack("!HH", OP_ACK, 0), addr)
                continue
            if op == OP_DATA:
                b = struct.unpack("!H", data[2:4])[0]
                if b != block:
                    continue
                f.write(data[4:])
                total += len(data) - 4
                s.sendto(struct.pack("!HH", OP_ACK, b & 0xFFFF), addr)
                if len(data) - 4 < blksize:
                    break
                block += 1
    print(f"client: received {total} bytes -> {outfile}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    if sys.argv[1] == "client":
        run_client(sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5])
    else:
        root = sys.argv[2] if len(sys.argv) > 2 else "."
        port, only, logpath, bind_addr = 69, None, None, "0.0.0.0"
        args = sys.argv[3:]
        for i, a in enumerate(args):
            if a == "--port":
                port = int(args[i + 1])
            elif a == "--only":
                only = args[i + 1]
            elif a == "--log":
                logpath = args[i + 1]
            elif a == "--bind":
                bind_addr = args[i + 1]
        run_server(root, port, only, logpath, bind_addr)
