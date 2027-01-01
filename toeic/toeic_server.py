#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
toeic_server.py — TOEIC 语音备考（FemaleReader 集成版）

放在 E:\\SD_OpenVINO\\FemaleReader\\toeic\\ 下运行，不改 FemaleReader 现有文件。
- 英文段：浏览器原生美音 TTS（男女双声），练听力不能用中文克隆音色读英文。
- 中文讲解段：复用 ../female_reader.py 的 synth_one，克隆女声（9881 引擎，
  没启动会自动拉起）。合成结果走 female_reader 自带缓存，重复听不重合成。
- 同步字幕：每段独立播放，播到哪段高亮哪段（段级精确同步）。

用法: python toeic_server.py [--port 9883]
电脑浏览器打开 http://127.0.0.1:9883 ，手机同 WiFi 打开 http://<电脑IP>:9883
内容包: 同目录 pack_sample.json（格式见 README.md，MobileVoiceReader 以后读同一格式）
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR.parent))  # FemaleReader 目录
import female_reader as fr  # noqa: E402

_synth_lock = threading.Lock()  # CPU 合成串行，避免和 mobile_server 抢引擎时互相拖慢


class Handler(BaseHTTPRequestHandler):
    server_version = "ToeicStudy/1.0"

    def log_message(self, fmt, *args):
        print(f"{self.client_address[0]} {fmt % args}")

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, b"", "text/plain")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            f = APP_DIR / "player.html"
            self._send(200, f.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/pack.json":
            # 多个 pack_*.json 时合并 items，方便按天加题包
            items, title = [], ""
            for p in sorted(APP_DIR.glob("pack_*.json")):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                except Exception as e:
                    print(f"[warn] 跳过损坏题包 {p.name}: {e}")
                    continue            

                title = title or data.get("title", "")
                items += data.get("items", [])
            body = json.dumps({"title": title, "items": items},
                              ensure_ascii=False).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        elif self.path.startswith("/images/"):
            name = Path(self.path).name  # 只取文件名，防目录穿越
            f = APP_DIR / "images" / name
            if f.exists() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                ctype = "image/png" if f.suffix.lower() == ".png" else "image/jpeg"
                self._send(200, f.read_bytes(), ctype)
            else:
                self._send(404, b"no image", "text/plain")
        elif self.path == "/health":
            body = json.dumps({"ok": True, "api_ready": fr.api_ready(timeout=2)},
                              ensure_ascii=False).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if self.path != "/zh_tts":
            return self._send(404, b"not found", "text/plain")
        try:
            length = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(length) or b"{}")
            text = (data.get("text") or "").strip()
            if not text:
                raise ValueError("text 为空")
            if not fr.ensure_api(print):
                raise RuntimeError("9881 语音引擎没起来，看 FemaleReader 日志")
            with _synth_lock:
                with tempfile.TemporaryDirectory(prefix="toeic_") as td:
                    out = Path(td) / "seg.wav"
                    if not fr.synth_one(text, 1.0, out):
                        raise RuntimeError("女声合成失败，看 female_reader.log")
                    body = out.read_bytes()
            self._send(200, body, "audio/wav")
        except Exception as e:
            print(f"/zh_tts 失败: {e}")
            self._send(500, str(e).encode("utf-8"), "text/plain; charset=utf-8")


def lan_ips() -> list[str]:
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


def main() -> int:
    ap = argparse.ArgumentParser(description="TOEIC 语音备考服务（局域网）")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=9883)
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"TOEIC 备考已启动: http://127.0.0.1:{args.port}")
    for ip in lan_ips():
        print(f"  手机浏览器打开 http://{ip}:{args.port}（英文用手机浏览器 TTS，讲解走电脑女声）")
    print("Ctrl+C 停止。仅局域网使用。")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
