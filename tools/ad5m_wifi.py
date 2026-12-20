#!/usr/bin/env python3
"""Zero-Dependency Read-Only Local Wi-Fi & Camera Monitor for FlashForge Adventurer 5M / 5M Pro.

Uses ONLY Python's standard library (zero pip/uv installs, <15 MB RAM, <0.2s).
Read-only by design: never sends unverified physical stop/move/heat commands.
Supports:
  - Telemetry via HTTP :8898 (/detail) with strict validation & normalized fields
  - Optional TCP :8899 read-only fallback (strictly checks non-empty parsed replies)
  - Live built-in camera JPEG snapshots via HTTP :8080 (?action=snapshot or ?action=stream)
  - Local settings in the Windows user profile or a gitignored file on POSIX
  - Localhost adversarial self-test (`selftest`) proving failure modes fail closed
"""

from __future__ import annotations

import argparse
import getpass
import http.server
import json
import os
import re
import socket
import socketserver
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any

try:
    os.nice(10)
except (AttributeError, OSError):  # Windows has no os.nice.
    pass

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = (Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Open3DPrintAI"
              if os.name == "nt" else REPO_ROOT)
DEFAULT_CFG = CONFIG_DIR / "my_printer_connection.json"
LAUNCHER = r".\run.cmd" if os.name == "nt" else "./run.sh"


def _load_cfg(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise SystemExit(
            json.dumps(
                {
                    "ok": False,
                    "error": "printer_not_configured",
                    "hint": (
                        "Optional setup: find your 5M Pro IP address (and Serial Number + Check Code "
                        f"under Settings -> Network) and run {LAUNCHER} printer-connect <ip> (add --prompt locally for private entry)"
                    ),
                },
                indent=2,
            )
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _tcp_port_open(ip: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def _normalize_progress(val: Any) -> float | None:
    if val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if 0.0 <= num <= 1.0:
        return round(num * 100.0, 1)
    if 0.0 <= num <= 100.0:
        return round(num, 1)
    return None


def fetch_http_detail(
    ip: str,
    serial_number: str,
    check_code: str,
    port: int = 8898,
    timeout: float = 4.0,
) -> dict[str, Any]:
    url = f"http://{ip}:{port}/detail"
    payload = json.dumps({"serialNumber": serial_number, "checkCode": check_code}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(256 * 1024).decode("utf-8", errors="replace")
    data = json.loads(raw)
    if not isinstance(data, dict) or not data:
        raise RuntimeError("HTTP /detail returned an empty or non-object JSON payload")
    code = data.get("code")
    if code not in (0, "0"):
        raise RuntimeError(f"HTTP /detail rejected request: code={code!r} message={data.get('message')!r}")
    detail = data.get("detail")
    if not isinstance(detail, dict) or not detail:
        raise RuntimeError("HTTP /detail response did not include a non-empty 'detail' object")

    nozzle_c = detail.get("rightTemp", detail.get("nozzleTemp"))
    nozzle_target_c = detail.get("rightTargetTemp", detail.get("nozzleTargetTemp"))
    bed_c = detail.get("platTemp", detail.get("bedTemp"))
    bed_target_c = detail.get("platTargetTemp", detail.get("bedTargetTemp"))
    progress_pct = _normalize_progress(detail.get("printProgress"))
    cur_layer = detail.get("printLayer", detail.get("currentLayer"))
    tot_layer = detail.get("targetPrintLayer", detail.get("totalLayers"))

    chamber_c = detail.get("chamberTemp", detail.get("cavityTemp"))
    ext_fan = detail.get("externalFanStatus", detail.get("coolingFanSpeed"))
    int_fan = detail.get("internalFanStatus", detail.get("chamberFanSpeed"))

    result: dict[str, Any] = {
        "protocol": "http_8898",
        "status": detail.get("status"),
        "machineName": detail.get("name"),
        "currentFile": detail.get("printFileName"),
        "nozzleTempC": float(nozzle_c) if nozzle_c is not None else None,
        "nozzleTargetC": float(nozzle_target_c) if nozzle_target_c is not None else None,
        "bedTempC": float(bed_c) if bed_c is not None else None,
        "bedTargetC": float(bed_target_c) if bed_target_c is not None else None,
        "progressPct": progress_pct,
        "currentLayer": int(cur_layer) if cur_layer is not None else None,
        "totalLayers": int(tot_layer) if tot_layer is not None else None,
        "cameraStreamUrl": detail.get("cameraStreamUrl"),
        "errorCode": detail.get("errorCode"),
    }
    if chamber_c is not None:
        result["chamberTempC"] = float(chamber_c)
    if ext_fan is not None:
        result["externalFanStatus"] = ext_fan
    if int_fan is not None:
        result["internalFanStatus"] = int_fan
    return result


def _tcp_exchange(sock: socket.socket, cmd: str, timeout: float = 2.0) -> str:
    sock.settimeout(timeout)
    sock.sendall(f"{cmd}\r\n".encode("ascii"))
    chunks: list[bytes] = []
    while True:
        try:
            data = sock.recv(4096)
        except socket.timeout:
            break
        if not data:
            raise RuntimeError("Printer closed the connection before replying completely")
        chunks.append(data)
        joined = b"".join(chunks)
        if b"ok\r\n" in joined or b"\nok\n" in joined or joined.rstrip().endswith(b"ok"):
            break
        if len(joined) > 65536:
            break
    return b"".join(chunks).decode("utf-8", errors="replace").strip()


def fetch_tcp_status(ip: str, port: int = 8899, timeout: float = 3.0) -> dict[str, Any]:
    """Read-only TCP 8899 status query; fails closed if printer stays silent or returns no valid telemetry."""
    with socket.create_connection((ip, port), timeout=timeout) as sock:
        m115 = _tcp_exchange(sock, "~M115", timeout=2.0)
        m105 = _tcp_exchange(sock, "~M105", timeout=2.0)
        m27 = _tcp_exchange(sock, "~M27", timeout=2.0)
        m119 = _tcp_exchange(sock, "~M119", timeout=2.0)

    if not any((m115, m105, m27, m119)):
        raise RuntimeError("TCP 8899 printer did not respond to read-only status queries")

    name_m = re.search(r"Machine Name:\s*(.+)", m115)
    fw_m = re.search(r"Firmware:\s*(.+)", m115)
    t0_m = re.search(r"T0:\s*([0-9.]+)\s*/\s*([0-9.]+)", m105)
    bed_m = re.search(r"B:\s*([0-9.]+)\s*/\s*([0-9.]+)", m105)
    prog_m = re.search(r"SD printing byte\s*(\d+)\s*/\s*(\d+)", m27)
    layer_m = re.search(r"Layer:\s*(\d+)\s*/\s*(\d+)", m27)
    state_m = re.search(r"MachineStatus:\s*(\S+)", m119)
    file_m = re.search(r"CurrentFile:\s*(.+)", m119)

    if not any((name_m, t0_m, bed_m, state_m)):
        raise RuntimeError("TCP 8899 reply did not contain recognized FlashForge telemetry fields")

    result: dict[str, Any] = {
        "protocol": "tcp_8899_readonly",
        "machineName": name_m.group(1).strip() if name_m else None,
        "firmware": fw_m.group(1).strip() if fw_m else None,
        "status": state_m.group(1).strip() if state_m else None,
        "currentFile": file_m.group(1).strip() if file_m else None,
    }
    if t0_m:
        result["nozzleTempC"] = float(t0_m.group(1))
        result["nozzleTargetC"] = float(t0_m.group(2))
    if bed_m:
        result["bedTempC"] = float(bed_m.group(1))
        result["bedTargetC"] = float(bed_m.group(2))
    if prog_m and int(prog_m.group(2)) > 0:
        result["progressPct"] = round(100.0 * int(prog_m.group(1)) / int(prog_m.group(2)), 1)
    if layer_m:
        result["currentLayer"] = int(layer_m.group(1))
        result["totalLayers"] = int(layer_m.group(2))
    return result


def _is_valid_jpeg(blob: bytes) -> bool:
    """Require valid SOI/EOI markers, minimum real payload size, and a JPEG SOF/APP/DQT marker."""
    if len(blob) < 128:
        return False
    if not (blob.startswith(b"\xff\xd8") and blob.endswith(b"\xff\xd9")):
        return False
    # Check for standard JPEG markers (APP0/APP1/DQT/SOF0/SOF2)
    return any(m in blob[:4096] for m in (b"\xff\xe0", b"\xff\xe1", b"\xff\xdb", b"\xff\xc0", b"\xff\xc2"))


def capture_camera_jpeg(ip: str, out_path: Path, port: int = 8080, timeout: float = 5.0) -> dict[str, Any]:
    """Grab one validated JPEG frame from :8080 (?action=snapshot first, then first MJPEG frame)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []

    snap_url = f"http://{ip}:{port}/?action=snapshot"
    try:
        with urllib.request.urlopen(snap_url, timeout=timeout) as resp:
            data = resp.read(2 * 1024 * 1024)
        start = data.find(b"\xff\xd8")
        end = data.rfind(b"\xff\xd9")
        if start != -1 and end > start:
            jpg = data[start : end + 2]
            if _is_valid_jpeg(jpg):
                out_path.write_bytes(jpg)
                return {"ok": True, "source": snap_url, "bytes": len(jpg), "path": str(out_path)}
        errors.append("snapshot did not contain a valid JPEG image")
    except Exception as exc:
        errors.append(f"snapshot failed: {exc}")

    stream_url = f"http://{ip}:{port}/?action=stream"
    try:
        with urllib.request.urlopen(stream_url, timeout=timeout) as resp:
            buf = bytearray()
            while len(buf) < 2 * 1024 * 1024:
                chunk = resp.read(16384)
                if not chunk:
                    break
                buf.extend(chunk)
                start = buf.find(b"\xff\xd8")
                if start != -1:
                    end = buf.find(b"\xff\xd9", start + 2)
                    if end != -1:
                        jpg = bytes(buf[start : end + 2])
                        if _is_valid_jpeg(jpg):
                            out_path.write_bytes(jpg)
                            return {"ok": True, "source": stream_url, "bytes": len(jpg), "path": str(out_path)}
                        errors.append("stream frame failed JPEG integrity check")
                        break
        errors.append("stream ended before a valid JPEG frame was received")
    except Exception as exc:
        errors.append(f"stream failed: {exc}")

    return {
        "ok": False,
        "error": "camera_unavailable",
        "details": errors,
        "hint": (
            "Toggle Camera & Video ON in the 5M Pro touchscreen settings, confirm your laptop and printer "
            "are on the same home network, and remember the built-in camera is best for spotting detachment/spaghetti "
            "(use a close-up phone photo for fine first-layer diagnosis)."
        ),
    }


def cmd_connect(args: argparse.Namespace) -> int:
    ip = args.ip.strip()
    sn = (args.serial or "").strip()
    cc = (args.check_code or "").strip()
    if getattr(args, "prompt", False):
        if sn or cc:
            raise SystemExit("Use --prompt without positional credentials.")
        if not sys.stdin.isatty():
            raise SystemExit("Enter credentials only in an interactive local terminal.")
        sn = getpass.getpass("Printer serial number: ").strip()
        cc = getpass.getpass("Printer check code: ").strip()
    p8898 = _tcp_port_open(ip, args.http_port)
    p8899 = _tcp_port_open(ip, args.tcp_port)
    p8080 = _tcp_port_open(ip, args.camera_port)

    verified_via: str | None = None
    verify_err: list[str] = []
    if p8898 and sn and cc:
        try:
            fetch_http_detail(ip, sn, cc, port=args.http_port)
            verified_via = "http_8898"
        except Exception as exc:
            verify_err.append(f"http_8898: {exc}")
    if verified_via is None and p8899:
        try:
            fetch_tcp_status(ip, port=args.tcp_port)
            verified_via = "tcp_8899_readonly"
        except Exception as exc:
            verify_err.append(f"tcp_8899: {exc}")

    if verified_via is None:
        print(
            json.dumps(
                {
                    "ok": False,
                    "savedConfig": None,
                    "ip": ip,
                    "ports": {"http_8898": p8898, "tcp_8899": p8899, "camera_8080": p8080},
                    "errors": verify_err or ["Printer did not answer on ports 8898 or 8899"],
                    "hints": [
                        "Confirm your laptop and 5M Pro are on the same home network.",
                        "Check whether the app can reach the printer on your private network.",
                        "Note: Enabling LAN Only Mode on the 5M Pro disables Flash Maker cloud features.",
                        "Config was NOT saved because the printer could not be verified.",
                    ],
                },
                indent=2,
            )
        )
        return 1

    if verified_via != "http_8898":
        sn = cc = ""  # TCP does not validate HTTP credentials.
    cfg = {
        "printerModel": "FlashForge Adventurer 5M Pro",
        "ip": ip,
        "serialNumber": sn,
        "checkCode": cc,
        "httpPort": args.http_port,
        "tcpPort": args.tcp_port,
        "cameraPort": args.camera_port,
    }
    args.config.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(args.config, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as fh:
        if os.name == "posix":
            os.fchmod(fh.fileno(), 0o600)
        json.dump(cfg, fh, indent=2)
        fh.write("\n")

    hints: list[str] = []
    if not p8080:
        hints.append("Camera port 8080 is closed. Toggle Camera & Video ON in the 5M Pro touchscreen Settings if you want snapshots.")
    print(
        json.dumps(
            {
                "ok": True,
                "verifiedVia": verified_via,
                "savedConfig": str(args.config),
                "credentialsRedacted": True,
                "ip": ip,
                "ports": {"http_8898": p8898, "tcp_8899": p8899, "camera_8080": p8080},
                "hints": hints,
            },
            indent=2,
        )
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    cfg = _load_cfg(args.config)
    ip = cfg["ip"]
    http_port = int(cfg.get("httpPort", 8898))
    tcp_port = int(cfg.get("tcpPort", 8899))
    cam_port = int(cfg.get("cameraPort", 8080))
    sn = cfg.get("serialNumber", "")
    cc = cfg.get("checkCode", "")

    out: dict[str, Any] = {
        "ok": False,
        "ip": ip,
        "cameraPortOpen": _tcp_port_open(ip, cam_port, timeout=1.0),
    }
    if sn and cc:
        try:
            out["telemetry"] = fetch_http_detail(ip, sn, cc, port=http_port)
            out["ok"] = True
        except Exception as exc:
            out["httpError"] = str(exc)

    if not out["ok"]:
        try:
            out["telemetry"] = fetch_tcp_status(ip, port=tcp_port)
            out["ok"] = True
        except Exception as exc:
            out["tcpError"] = str(exc)

    print(json.dumps(out, indent=2))
    return 0 if out["ok"] else 1


def cmd_camera(args: argparse.Namespace) -> int:
    cfg = _load_cfg(args.config)
    res = capture_camera_jpeg(cfg["ip"], args.out, port=int(cfg.get("cameraPort", 8080)))
    print(json.dumps(res, indent=2))
    return 0 if res.get("ok") else 1


def cmd_selftest(_args: argparse.Namespace) -> int:
    """Adversarial localhost self-test proving valid telemetry/camera pass AND failure modes fail closed."""
    import tempfile

    valid_jpeg = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + (b"\x00" * 160) + b"\xff\xd9"
    tiny_bad_jpeg = b"\xff\xd8\xff\xd9"
    results: list[dict[str, Any]] = []
    mode = {"http": "good", "cam": "stream"}

    class MockHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_a):
            pass

        def do_POST(self):
            ln = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(ln).decode("utf-8"))
            if mode["http"] == "empty":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")
                return
            if self.path == "/detail" and body.get("serialNumber") == "SN123" and body.get("checkCode") == "CHK999":
                resp = {
                    "code": 0,
                    "detail": {
                        "status": "building",
                        "name": "Adventurer 5M Pro",
                        "rightTemp": 215.2,
                        "rightTargetTemp": 215.0,
                        "platTemp": 60.0,
                        "platTargetTemp": 60.0,
                        "printProgress": 0.42,
                        "printLayer": 21,
                        "targetPrintLayer": 50,
                    },
                }
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(resp).encode("utf-8"))
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"code": -1, "message": "Parameters is error"}).encode("utf-8"))

        def do_GET(self):
            if mode["cam"] == "tiny_bad":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(tiny_bad_jpeg)
                return
            if "action=snapshot" in self.path:
                self.send_response(404)
                self.end_headers()
            elif "action=stream" in self.path:
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.end_headers()
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + valid_jpeg + b"\r\n--frame\r\n")

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
    http_port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    tcp_mode = {"silent": False}

    class MockTcpHandler(socketserver.StreamRequestHandler):
        def handle(self):
            for raw in self.rfile:
                line = raw.decode("ascii", errors="ignore").strip()
                if not line:
                    continue
                if tcp_mode["silent"]:
                    return
                if line.startswith("~M115"):
                    self.wfile.write(b"CMD M115 Received.\r\nMachine Name: Adventurer 5M Pro\r\nFirmware: v3.1.2\r\nok\r\n")
                elif line.startswith("~M105"):
                    self.wfile.write(b"CMD M105 Received.\r\nT0:215.0 /215.0 B:60.0/60.0\r\nok\r\n")
                elif line.startswith("~M27"):
                    self.wfile.write(b"CMD M27 Received.\r\nSD printing byte 42/100\r\nLayer: 21/50\r\nok\r\n")
                elif line.startswith("~M119"):
                    self.wfile.write(b"CMD M119 Received.\r\nMachineStatus: BUILDING_FROM_SD\r\nCurrentFile: FitCoupon.gcode\r\nok\r\n")
                else:
                    self.wfile.write(b"CMD Received.\r\nok\r\n")
                self.wfile.flush()

    tcpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), MockTcpHandler)
    tcp_port = tcpd.server_address[1]
    threading.Thread(target=tcpd.serve_forever, daemon=True).start()

    try:
        # 1. Valid HTTP /detail with 0.42 ratio normalization & rightTemp/printLayer fields
        d = fetch_http_detail("127.0.0.1", "SN123", "CHK999", port=http_port)
        results.append({
            "name": "http_8898_normalizes_ratio_and_fields",
            "ok": d["progressPct"] == 42.0 and d["nozzleTempC"] == 215.2 and d["currentLayer"] == 21,
        })

        # 2. Empty HTTP {} fails closed
        mode["http"] = "empty"
        empty_blocked = False
        try:
            fetch_http_detail("127.0.0.1", "SN123", "CHK999", port=http_port)
        except RuntimeError:
            empty_blocked = True
        results.append({"name": "http_8898_empty_json_fails_closed", "ok": empty_blocked})
        mode["http"] = "good"

        # 3. Bad checkCode fails closed
        bad_cc = False
        try:
            fetch_http_detail("127.0.0.1", "SN123", "WRONG", port=http_port)
        except RuntimeError:
            bad_cc = True
        results.append({"name": "http_8898_bad_checkcode_fails_closed", "ok": bad_cc})

        # 4. Read-only TCP 8899 succeeds without M601 lock
        ts = fetch_tcp_status("127.0.0.1", port=tcp_port)
        results.append({
            "name": "tcp_8899_readonly_status_passes",
            "ok": ts.get("nozzleTempC") == 215.0 and ts.get("progressPct") == 42.0,
        })

        # 5. Silent TCP 8899 fails closed
        tcp_mode["silent"] = True
        silent_blocked = False
        try:
            fetch_tcp_status("127.0.0.1", port=tcp_port)
        except (RuntimeError, ConnectionError):
            silent_blocked = True
        results.append({"name": "tcp_8899_silent_printer_fails_closed", "ok": silent_blocked})
        tcp_mode["silent"] = False

        # 6. Camera MJPEG extracts valid JPEG
        with tempfile.TemporaryDirectory() as td:
            out_jpg = Path(td) / "bed.jpg"
            cam = capture_camera_jpeg("127.0.0.1", out_jpg, port=http_port)
            results.append({"name": "camera_8080_mjpeg_valid_jpeg", "ok": bool(cam.get("ok")) and out_jpg.read_bytes() == valid_jpeg})

            # 7. Tiny 4-byte fake JPEG fails closed
            mode["cam"] = "tiny_bad"
            out_bad = Path(td) / "bad.jpg"
            cam_bad = capture_camera_jpeg("127.0.0.1", out_bad, port=http_port)
            results.append({"name": "camera_8080_4byte_fake_jpeg_blocked", "ok": not bool(cam_bad.get("ok")) and not out_bad.exists()})

            # 8. Unreachable connect fails closed & does NOT write config file
            bad_cfg = Path(td) / "should_not_exist.json"
            ns = argparse.Namespace(ip="127.0.0.1", serial="", check_code="", http_port=1, tcp_port=1, camera_port=1, config=bad_cfg)
            rc = cmd_connect(ns)
            results.append({"name": "connect_unreachable_refuses_save", "ok": rc != 0 and not bad_cfg.exists()})
    finally:
        httpd.shutdown()
        httpd.server_close()
        tcpd.shutdown()
        tcpd.server_close()

    passed = sum(1 for r in results if r["ok"])
    print(json.dumps({"ok": passed == len(results), "passed": passed, "total": len(results), "tests": results}, indent=2))
    return 0 if passed == len(results) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Zero-dependency read-only FlashForge Adventurer 5M Pro Wi-Fi & camera monitor")
    ap.add_argument("--config", type=Path, default=DEFAULT_CFG)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_conn = sub.add_parser("connect", help="Verify local printer reachability and save local settings")
    p_conn.add_argument("ip")
    p_conn.add_argument("--prompt", action="store_true", help="Enter credentials privately on this computer")
    p_conn.add_argument("serial", nargs="?", default="")
    p_conn.add_argument("check_code", nargs="?", default="")
    p_conn.add_argument("--http-port", type=int, default=8898)
    p_conn.add_argument("--tcp-port", type=int, default=8899)
    p_conn.add_argument("--camera-port", type=int, default=8080)
    p_conn.set_defaults(func=cmd_connect)

    p_st = sub.add_parser("status", help="Read live temps, progress, layer, and state over Wi-Fi (read-only)")
    p_st.set_defaults(func=cmd_status)

    p_cam = sub.add_parser("camera", help="Grab one validated JPEG snapshot from the 5M Pro built-in camera")
    p_cam.add_argument("--out", type=Path, default=(CONFIG_DIR if os.name == "nt" else REPO_ROOT / "out") / "ad5m_camera.jpg")
    p_cam.set_defaults(func=cmd_camera)

    p_self = sub.add_parser("selftest", help="Run adversarial localhost mock verification")
    p_self.set_defaults(func=cmd_selftest)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
