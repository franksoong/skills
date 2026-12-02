#!/usr/bin/env python3
"""Validate evidence and render a big-tech-toddler job brief as Markdown.

Usage: python render_brief.py data.json [-o output.md]
Standard library only.
"""

import argparse
import json
import re
import sys
from pathlib import Path

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def fmt_evidence(ev, warn, label="证据"):
    """Return evidence line; mark unverified when url/date missing."""
    if not isinstance(ev, dict):
        warn.append(f"{label}: 证据格式非法")
        return f"- {label}：未核实（证据格式非法）"
    claim = ev.get("claim", "") or "（无声明）"
    url = ev.get("url", "") or ""
    date = ev.get("date", "") or ""
    publisher = ev.get("publisher", "") or "未知来源"
    if not url or not date or not DATE_RE.match(str(date)):
        warn.append(f"{label}: 缺少有效 URL 或日期 → {claim}")
        return f"- {label}：{claim}｜未核实（缺 URL 或有效日期，来源：{publisher}）"
    return f"- {label}：{claim}｜来源：{publisher}，{date}｜[原文]({url})"


def score_rows(rows):
    lines = ["| 维度 | 得分 | 证据 |", "|---|---:|---|"]
    for row in rows or []:
        item = row.get("item", "未命名")
        score = row.get("score", "?")
        max_score = row.get("max", "?")
        lines.append(f"| {item} | {score}/{max_score} | {row.get('evidence_id', '—')} |")
    if len(lines) == 2:
        lines.append("| — | — | 未提供评分明细 |")
    return "\n".join(lines)


def job_table(jobs, warn):
    lines = ["| 岗位 | 经验门槛 | 地点 | 发布日期 | 期权说明 | 来源 |", "|---|---|---|---|---|---|"]
    for idx, job in enumerate(jobs or [], 1):
        def cell(key):
            return str(job.get(key, "") or "—").replace("|", "/")
        posted = str(job.get("posted", "") or "")
        if posted and not DATE_RE.match(posted):
            warn.append(f"岗位 {job.get('title', '?')}: 发布日期格式非法 → {posted}")
        src = job.get("source") or {}
        url = src.get("url", "") or job.get("url", "") or ""
        date = src.get("date", "") or posted
        publisher = src.get("publisher", "") or "招聘平台"
        if not url or not date or not DATE_RE.match(str(date)):
            warn.append(f"岗位 {job.get('title', '?')}: 岗位来源缺 URL 或日期")
            source_cell = "未核实"
        else:
            source_cell = f"[{publisher} {date}]({url})"
        lines.append(
            f"| {cell('title')} | {cell('experience')} | {cell('location')} | "
            f"{posted or '—'} | {cell('option_note')} | {source_cell} |"
        )
    if len(lines) == 2:
        lines.append("| — | — | — | — | — | 暂无可核实岗位 |")
    return "\n".join(lines)


HORIZON_LABEL = {"H1": "H1 放量期", "H2": "H2 兑现期", "H3": "H3 前沿试点"}


def render_horizons(horizons, warn):
    lines = [
        "| 赛道 | 地平线（判断） | 事实信号 | 判断依据 | 缺口 / 反证 |",
        "|---|---|---|---|---|",
    ]
    if not horizons:
        lines.append("| — | — | 本轮未扫描 | — | — |")
        return "\n".join(lines)
    for h in horizons:
        if not isinstance(h, dict):
            warn.append("前瞻赛道: 格式非法")
            continue
        def cell(key):
            return str(h.get(key, "") or "—").replace("|", "/").replace("\n", " ")
        facts = []
        for f in (h.get("facts") or []):
            if not isinstance(f, dict):
                warn.append("前瞻信号: 格式非法")
                continue
            ev = dict(f)
            ev["claim"] = f"{f.get('type', '?')}｜{f.get('claim', '')}"
            facts.append(fmt_evidence(ev, warn, "前瞻信号").lstrip("- "))
        lines.append(
            f"| {cell('track')} | {HORIZON_LABEL.get(h.get('horizon'), cell('horizon'))} | "
            f"{'<br>'.join(facts) if facts else '未核实'} | {cell('judgment')} | "
            f"{'；'.join(str(g) for g in (h.get('gaps') or [])) or '无'} |"
        )
    return "\n".join(lines)


def render(data, warn):
    generated = data.get("generated_at", "") or "未标注"
    window = data.get("window", "") or "未标注"
    tracks = "、".join(data.get("tracks", []) or []) or "未限定"
    out = [
        "# 大厂幼年体机会简报",
        "",
        f"> 生成日期：{generated}　|　检索窗口：{window}　|　赛道：{tracks}",
        "",
        "## 速览要点",
        "",
    ]

    companies = data.get("companies", []) or []
    top = [c for c in companies if isinstance(c, dict) and (c.get("score") or 0) >= 70]
    if not top:
        out.append("- 本轮无证据完整且评分 ≥70 的候选；详见缺口与未核实项。")
    for c in top[:5]:
        name = c.get("name", "未命名")
        summary = c.get("summary", "") or "暂无一句话定位"
        ev = fmt_evidence(c.get("summary_evidence"), warn, f"速览·{name}")
        date_part = ""
        m = re.search(r"\d{4}-\d{2}-\d{2}", ev)
        if m:
            date_part = f"（来源日期 {m.group(0)}）"
        out.append(f"- **{name}**（{c.get('score')} 分 / {c.get('track', '赛道未标')}）：{summary}{date_part}。")

    out += ["", "## 候选公司", ""]
    if not companies:
        out.append("_本轮未发现可进入正文的候选公司。_")
    for c in companies:
        if not isinstance(c, dict):
            continue
        out += [f"### {c.get('name', '未命名')}", ""]
        out.append(f"- 赛道：{c.get('track', '未标注')}　|　地点：{c.get('location', '未标注')}　|　评分：{c.get('score', '?')}（{c.get('rating', '未评级')}）")
        out.append(f"- 定位：{c.get('summary', '未提供')}")
        if c.get("summary_evidence"):
            out.append(fmt_evidence(c["summary_evidence"], warn, "定位证据"))
        out += ["", "**画像评分**", "", score_rows(c.get("profile_scores")), "", "**证据链**", ""]
        evidence = c.get("evidence", []) or []
        id_map = {}
        for e in evidence:
            if isinstance(e, dict) and e.get("id"):
                id_map[e["id"]] = e
            line = fmt_evidence(e, warn, "证据")
            if isinstance(e, dict) and e.get("id"):
                line = line.replace("- 证据：", f"- [{e['id']}] ", 1)
            out.append(line)
        if not evidence:
            out.append("- 无证据，全部维度按未核实处理。")
        out += ["", "**在招岗位**", "", job_table(c.get("jobs"), warn), ""]
        out.append(f"- 期权与晋升判断（分析判断，非公司披露）：{c.get('option_view', '未提供')}")
        risks = c.get("risks", []) or []
        gaps = c.get("gaps", []) or []
        out.append(f"- 风险：{'；'.join(str(r) for r in risks) if risks else '未披露'}")
        out.append(f"- 缺口：{'；'.join(str(g) for g in gaps) if gaps else '无'}")
        out.append("")

    out += ["## 赛道前瞻（事实 / 判断分栏）", "", render_horizons(data.get("horizons"), warn), ""]

    out += ["## 趋势归纳", ""]
    for t in data.get("trends", []) or []:
        if not isinstance(t, dict):
            continue
        out.append(f"- {t.get('claim', '未提供趋势结论')}")
        if t.get("evidence"):
            out.append("  " + fmt_evidence(t["evidence"], warn, "依据").lstrip("- "))

    out += ["", "## 缺口与未核实项", ""]
    gaps_global = data.get("gaps_global", []) or []
    if gaps_global:
        out += [f"- {g}" for g in gaps_global]
    else:
        out.append("- 未记录全局缺口。")
    if warn:
        out += ["", "### 自动校验发现的证据问题", ""] + [f"- {w}" for w in warn]

    out += ["", "## 行动建议", ""]
    actions = data.get("actions", []) or []
    out += [f"{i}. {a}" for i, a in enumerate(actions, 1)] if actions else ["1. 暂无行动建议。"]
    out.append("")
    return "\n".join(out), warn


def main():
    ap = argparse.ArgumentParser(description="Validate evidence and render a Markdown brief.")
    ap.add_argument("input", help="Path to JSON data file")
    ap.add_argument("-o", "--output", help="Output Markdown path (default: stdout)")
    args = ap.parse_args()

    warn = []
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"输入 JSON 读取失败：{exc}", file=sys.stderr)
        sys.exit(1)
    if not isinstance(data, dict):
        print("输入 JSON 顶层必须是对象", file=sys.stderr)
        sys.exit(1)

    text, warn = render(data, warn)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"已生成：{args.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    if warn:
        print(f"证据校验警告：{len(warn)} 条（含未核实标注）", file=sys.stderr)
    sys.exit(0)


if __name__ == "__main__":
    main()
