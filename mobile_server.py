#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mobile_server.py — FemaleReader 手机壳的电脑端服务

手机 APK / 手机浏览器连这个服务(局域网 9882),它再调用本机
GPT-SoVITS api_v2(127.0.0.1:9881)合成,保留原女声音色:
参考音频、语气变调、分段合成、合并 mp3 全部复用 female_reader.py。

用法(电脑上):
  cd /d E:\\SD_OpenVINO\\FemaleReader
  python mobile_server.py            # 默认 0.0.0.0:9882
  python mobile_server.py --port 9882

手机和电脑连同一 WiFi,APK 里填电脑局域网 IP(ipconfig 查 IPv4)。
首次运行 Windows 防火墙弹窗要允许专用网络。
只用标准库。注意:仅局域网使用,不要把 9882 映射到公网。
"""
from __future__ import annotations

import argparse
import json
import socket
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import female_reader as fr

APP_DIR = Path(__file__).resolve().parent
WEB_HTML = APP_DIR / "mobile_web.html"
_synth_lock = threading.Lock()  # CPU 合成一次只跑一个,后面的排队


def synthesize_mp3(text: str, tone: str, speed: float) -> Path:
    """分段合成 -> 合并 mp3,返回文件路径(无 ffmpeg 时为 wav)。"""
    if tone not in fr.TONES:
        tone = fr.DEFAULT_TONE
    speed = max(0.5, min(1.6, float(speed or 1.0)))
    spoken = fr.clean_for_speech(text or "")
    pieces = fr.split_text(spoken)
    if not pieces:
        raise ValueError("没有可朗读的文字")
    if not fr.ensure_api(print):
        raise RuntimeError("api_v2 没启动,看电脑端日志")
    with _synth_lock:
        tmp_dir = Path(tempfile.mkdtemp(prefix="fr_mobile_"))
        segs: list[Path] = []
        for i, piece in enumerate(pieces):
            seg = tmp_dir / f"seg_{i:03d}.wav"
            if fr.synth_one(piece, speed, seg, tone=tone):
                segs.append(seg)
            else:
                print(f"段 {i + 1}/{len(pieces)} 合成失败,跳过: {piece[:40]!r}")
        if not segs:
            raise RuntimeError("全部段落合成失败,看电脑端 female_reader.log")
        merged = fr.merge_segments_to_mp3(segs)
        if merged is None:
            raise RuntimeError("合并音频失败,看电脑端日志")
        return merged


class Handler(BaseHTTPRequestHandler):
    server_version = "FemaleReaderMobile/1.0"

    def log_message(self, fmt, *args):  # 精简日志
        print(f"{self.client_address[0]} {fmt % args}")

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Expose-Headers", "Content-Disposition")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: dict):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_OPTIONS(self):
        self._send(204, b"", "text/plain")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            if WEB_HTML.exists():
                self._send(200, WEB_HTML.read_bytes(), "text/html; charset=utf-8")
            else:
                self._send(200, "FemaleReader mobile server OK".encode(), "text/plain")
        elif self.path == "/health":
            self._json(200, {"ok": True, "api_ready": fr.api_ready(timeout=2),
                             "tones": list(fr.TONES)})
        else:
            self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path != "/tts":
            self._json(404, {"ok": False, "error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(length) or b"{}")
            out = synthesize_mp3(data.get("text", ""), data.get("tone", "正常"),
                                 data.get("speed", 1.0))
            body = out.read_bytes()
            ctype = "audio/mpeg" if out.suffix.lower() == ".mp3" else "audio/wav"
            self._send(200, body, ctype,
                       {"Content-Disposition": f'attachment; filename="{out.name}"'})
        except Exception as e:
            print(f"/tts 失败: {e}")
            self._json(500, {"ok": False, "error": str(e)})


def lan_ips() -> list[str]:
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


def main() -> int:
    ap = argparse.ArgumentParser(description="FemaleReader 手机端服务(局域网)")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=9882)
    args = ap.parse_args()
    # 后台预热 api_v2,手机第一次朗读不用等模型加载
    threading.Thread(target=lambda: fr.ensure_api(print), daemon=True).start()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"FemaleReader 手机服务已启动: http://{args.host}:{args.port}")
    for ip in lan_ips():
        print(f"  手机浏览器打开 http://{ip}:{args.port}  /  APK 里填 IP {ip}")
    print("Ctrl+C 停止。仅局域网使用,不要映射到公网。")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
