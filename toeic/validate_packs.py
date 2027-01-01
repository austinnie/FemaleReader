#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate_packs.py — 校验 toeic 目录下全部 pack_*.json

扩展题库时：新题包命名 pack_xxx.json 放进 toeic 目录即可，
服务自动合并、播放器自动出现新范围、gen_part1_images.py 自动补缺图。
提交前跑本脚本，检查 id 唯一、字段齐全、答案分布、讲解段完整。

用法: python validate_packs.py
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
QUESTIONS = {0: 0, 1: 1, 2: 1, 3: 3, 4: 3, 5: 1, 6: 4, 7: 4}


def main() -> int:
    errors: list[str] = []
    seen: dict[str, str] = {}
    by_day: collections.Counter = collections.Counter()
    by_part: collections.Counter = collections.Counter()
    answers: collections.Counter = collections.Counter()

    for pack_file in sorted(APP_DIR.glob("pack_*.json")):
        try:
            items = json.loads(pack_file.read_text(encoding="utf-8"))["items"]
        except Exception as e:
            errors.append(f"{pack_file.name}: 读取失败 {e}")
            continue
        for it in items:
            iid = it.get("id", "?")
            if iid in seen:
                errors.append(f"{iid}: id 与 {seen[iid]} 重复")
            seen[iid] = pack_file.name
            for field in ("id", "day", "part", "title", "options", "answer", "segments"):
                if field not in it:
                    errors.append(f"{iid}: 缺字段 {field}")
            segs = it.get("segments") or []
            if not segs or segs[-1].get("speaker") != "zh_f":
                errors.append(f"{iid}: 末段不是 zh_f 讲解")
            if it.get("part") == 1 and not it.get("scene_zh"):
                errors.append(f"{iid}: Part1 缺 scene_zh")
            by_day[it.get("day")] += QUESTIONS.get(it.get("part"), 0)
            by_part[it.get("part")] += QUESTIONS.get(it.get("part"), 0)
            if it.get("part") in (1, 2, 5):
                answers[it.get("answer")] += 1

    print(f"题包文件: {len(list(APP_DIR.glob('pack_*.json')))} 个，练习项 {len(seen)} 个")
    print("按范围题量:", dict(sorted((k, v) for k, v in by_day.items() if k)))
    print("按 Part 题量:", dict(sorted(by_part.items())))
    print("单选题答案分布:", dict(sorted(answers.items())))
    # Part1 图片覆盖
    img_dir = APP_DIR / "images"
    have = len(list(img_dir.glob("*.jpg"))) if img_dir.exists() else 0
    print(f"Part1 图片: 已生成 {have} 张（缺图跑 gen_part1_images.py 补）")
    if errors:
        print(f"\n发现 {len(errors)} 个问题:")
        for e in errors[:30]:
            print(" -", e)
        return 1
    print("\n校验通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
