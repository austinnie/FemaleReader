#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_part1_images.py — 批量生成 Part 1 看图照片（复用 ArtForge 的 Agnes 引擎）

设计原则（按真实 TOEIC Part 1 出题逻辑）：
- 主动作 = 正确选项那一句，人物动作占画面中心、清晰可辨
- 干扰选项提到的物品可以出现在背景里，但人物没有在做那个动作（陷阱成立）
- scene_zh 是完整的场景描述，比 options 更精确，必须写进 prompt
- 写实照片、无文字无水印、背景简单、自然光

用法（在 toeic 目录）:
  python gen_part1_images.py                  # 生成全部缺失的图
  python gen_part1_images.py --day 1          # 只生成 Day1
  python gen_part1_images.py --pack bank      # 只生成 pack_bank.json
  python gen_part1_images.py --pack hard1 --pack hard3  # 可多次指定
  python gen_part1_images.py --force          # 已有的也重生成
图片存 toeic/images/{题id}.jpg，播放器自动显示；已生成的跳过，可中断续跑。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ARTFORGE = Path(r"E:\SD_OpenVINO\ArtForge")
IMG_DIR = APP_DIR / "images"


def load_env() -> None:
    """把 ArtForge/.env 读进环境变量（不打印任何值）。"""
    env = ARTFORGE / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def part1_items(day: int | None, packs: list[str] | None) -> list[dict]:
    items = []
    pack_files = sorted(APP_DIR.glob("pack_*.json"))
    if packs:
        # --pack bank 匹配 pack_bank.json；也允许直接写文件名
        wanted = {p if p.endswith(".json") else f"pack_{p}.json" for p in packs}
        pack_files = [p for p in pack_files if p.name in wanted]
    for pack in pack_files:
        try:
            data = json.loads(pack.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[warn] 跳过损坏题包 {pack.name}: {e}")
            continue
        for it in data.get("items", []):
            if it.get("part") == 1 and (day is None or it.get("day") == day):
                items.append(it)
    return items


def build_prompt(it: dict) -> str:
    correct = ""
    distractors = []
    for opt in it.get("options", []):
        letter, _, text = opt.partition(". ")
        if letter.strip() == it.get("answer"):
            correct = text.strip()
        else:
            distractors.append(text.strip())
    scene = (it.get("scene_zh") or "").strip()
    parts = [
        "Photorealistic candid photo for an English listening test.",
    ]
    if scene:
        parts.append(f"Scene: {scene}")
    parts.append(f"Main action, clearly visible in the center: {correct}")
    parts.append(
        "The people are NOT doing these other actions, though related objects "
        f"may appear in the background: {'; '.join(distractors)}."
    )
    parts.append(
        "Natural light, simple uncluttered background, sharp focus on the "
        "people and their action, no text, no watermark, no signs with words."
    )
    return " ".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 Part 1 照片")
    ap.add_argument("--day", type=int, default=None, help="只生成某天（1-9，10=题库，13-15=难题）")
    ap.add_argument("--pack", action="append", default=None,
                    help="只生成指定包，可重复，如 --pack bank --pack hard1")
    ap.add_argument("--force", action="store_true", help="已有的也重生成")
    args = ap.parse_args()

    items = part1_items(args.day, args.pack)
    todo = [it for it in items
            if args.force or not (IMG_DIR / f"{it['id']}.jpg").exists()]
    print(f"Part 1 共 {len(items)} 题，待生成 {len(todo)} 张")
    if not todo:
        return 0

    load_env()
    sys.path.insert(0, str(ARTFORGE))
    from api_engines.agnes import AgnesEngine

    api_key = ""
    for name in ("AGNES_API_KEY", "AGNES_KEY", "AGNES_TOKEN"):
        if os.environ.get(name):
            api_key = os.environ[name]
            break
    if not api_key:
        for name, value in os.environ.items():
            if "AGNES" in name.upper() and "KEY" in name.upper() and value:
                api_key = value
                break
    if not api_key:
        print("没找到 Agnes api_key：检查 E:\\SD_OpenVINO\\ArtForge\\.env 里是否有 AGNES_API_KEY")
        return 1
    engine = AgnesEngine(api_key)
    IMG_DIR.mkdir(exist_ok=True)
    ok = fail = 0
    for i, it in enumerate(todo, 1):
        out = IMG_DIR / f"{it['id']}.jpg"
        try:
            img = engine.generate_single(build_prompt(it), width=1024, height=768)
            img.convert("RGB").save(out, "JPEG", quality=88)
            ok += 1
            print(f"[{i}/{len(todo)}] {it['id']} OK")
        except Exception as e:
            fail += 1
            print(f"[{i}/{len(todo)}] {it['id']} 失败: {e}（重跑本脚本可续）")
    print(f"完成：成功 {ok}，失败 {fail}。图片在 {IMG_DIR}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())