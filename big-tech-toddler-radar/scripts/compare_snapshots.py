#!/usr/bin/env python3
"""Diff two radar snapshots and emit a Markdown or JSON change brief.

Usage: python compare_snapshots.py old.json new.json [-f md|json] [-o out]
Read-only: never modifies the input snapshots.
Standard library only.
"""

import argparse
import json
import re
import sys
from pathlib import Path


def norm_name(name):
    return re.sub(r"[\s\W_]+", "", str(name or "")).lower()


def company_keys(company):
    keys = set()
    for value in [company.get("name"), company.get("legal_name")] + list(company.get("aliases") or []):
        n = norm_name(value)
        if n:
            keys.add(n)
    return keys


def index_companies(data):
    idx = {}
    for c in (data.get("companies") or []):
        if not isinstance(c, dict):
            continue
        keys = company_keys(c)
        if not keys:
            keys = {norm_name(c.get("name", "unknown"))}
        for k in keys:
            idx[k] = c
    return idx


def evidence_key(ev):
    if not isinstance(ev, dict):
        return str(ev)
    return ev.get("url") or (str(ev.get("claim", "")) + "|" + str(ev.get("date", "")))


HORIZON_ORDER = {"H3": 0, "H2": 1, "H1": 2}


def index_horizons(data):
    idx = {}
    for h in (data.get("horizons") or []):
        if not isinstance(h, dict):
            continue
        track = str(h.get("track", "") or "").strip()
        if track:
            idx[track] = h
    return idx


def horizon_evidence(h):
    facts = h.get("facts") or []
    if facts and isinstance(facts[0], dict):
        return facts[0].get("url", ""), facts[0].get("date", "")
    return "", ""


def diff_horizons(old, new):
    changes = []
    oh = index_horizons(old)
    nh = index_horizons(new)
    for track in sorted(set(nh) - set(oh)):
        url, date = horizon_evidence(nh[track])
        changes.append({
            "type": "新增前瞻赛道",
            "company": track,
            "detail": f"地平线 {nh[track].get('horizon', '未标')}",
            "evidence": url,
            "date": date,
        })
    for track in sorted(set(oh) - set(nh)):
        changes.append({
            "type": "退出前瞻赛道",
            "company": track,
            "detail": f"上轮地平线 {oh[track].get('horizon', '未标')}；本轮快照中未出现",
            "evidence": "",
            "date": "",
        })
    for track in sorted(set(oh) & set(nh)):
        old_h = str(oh[track].get("horizon", "未核实") or "未核实")
        new_h = str(nh[track].get("horizon", "未核实") or "未核实")
        if old_h == new_h:
            continue
        ro, rn = HORIZON_ORDER.get(old_h), HORIZON_ORDER.get(new_h)
        if ro is not None and rn is not None:
            kind = "前瞻地平线上调" if rn > ro else "前瞻地平线下调"
        else:
            kind = "前瞻地平线变化"
        url, date = horizon_evidence(nh[track])
        changes.append({
            "type": kind,
            "company": track,
            "detail": f"{old_h} → {new_h}；{nh[track].get('judgment', '')}",
            "evidence": url,
            "date": date,
        })
    return changes


def job_key(job):
    if not isinstance(job, dict):
        return str(job)
    return "|".join(str(job.get(k, "") or "") for k in ("title", "location", "posted"))


def diff(old, new):
    changes = []
    oi = index_companies(old)

    # Match by any stable identity key (name / legal_name / aliases), not by
    # exact key-set overlap. Adding an alias must not create a false "new" company.
    used_old = set()
    pairs = []  # (old_company_or_None, new_company, label)
    added_companies = []
    for nc in (new.get("companies") or []):
        if not isinstance(nc, dict):
            continue
        matched = None
        for k in company_keys(nc):
            if k in oi and k not in used_old:
                matched = k
                break
        if matched is None:
            added_companies.append(nc)
        else:
            used_old.add(matched)
            pairs.append((oi[matched], nc, nc.get("name", matched)))

    for oc in (old.get("companies") or []):
        if not isinstance(oc, dict):
            continue
        if not (company_keys(oc) & used_old):
            changes.append({
                "type": "退出候选",
                "company": oc.get("name", "未命名"),
                "detail": f"上轮评分 {oc.get('score', '?')}；本轮快照中未出现（需核实是否淘汰/停摆）",
                "evidence": "",
                "date": "",
            })

    for c in added_companies:
        changes.append({
            "type": "新增候选",
            "company": c.get("name", "未命名"),
            "detail": f"评分 {c.get('score', '?')}（{c.get('rating', '未评级')}），赛道 {c.get('track', '未标')}",
            "evidence": (c.get("summary_evidence") or {}).get("url", ""),
            "date": (c.get("summary_evidence") or {}).get("date", ""),
        })

    for o, n, name in pairs:
        if o.get("score") != n.get("score") or o.get("rating") != n.get("rating"):
            changes.append({
                "type": "评级变化",
                "company": name,
                "detail": f"{o.get('score', '?')}（{o.get('rating', '?')}）→ {n.get('score', '?')}（{n.get('rating', '?')}）",
                "evidence": "",
                "date": "",
            })

        oe = {evidence_key(e): e for e in (o.get("evidence") or [])}
        ne = {evidence_key(e): e for e in (n.get("evidence") or [])}
        for key in sorted(set(ne) - set(oe)):
            e = ne[key]
            changes.append({
                "type": "新证据/新融资",
                "company": name,
                "detail": str(e.get("claim", "新证据")),
                "evidence": e.get("url", ""),
                "date": e.get("date", ""),
            })

        oj = {job_key(j): j for j in (o.get("jobs") or [])}
        nj = {job_key(j): j for j in (n.get("jobs") or [])}
        for key in sorted(set(nj) - set(oj)):
            j = nj[key]
            changes.append({
                "type": "新增岗位",
                "company": name,
                "detail": f"{j.get('title', '未命名')}｜{j.get('location', '未标')}｜{j.get('posted', '日期未标')}",
                "evidence": (j.get("source") or {}).get("url", "") or j.get("url", ""),
                "date": (j.get("source") or {}).get("date", "") or j.get("posted", ""),
            })
        for key in sorted(set(oj) - set(nj)):
            j = oj[key]
            changes.append({
                "type": "岗位下架",
                "company": name,
                "detail": f"{j.get('title', '未命名')}｜{j.get('location', '未标')}（需核实是否已招满）",
                "evidence": "",
                "date": "",
            })

        orisk = {str(x) for x in (o.get("risks") or [])}
        nrisk = {str(x) for x in (n.get("risks") or [])}
        for risk in sorted(nrisk - orisk):
            changes.append({
                "type": "新增风险",
                "company": name,
                "detail": risk,
                "evidence": "",
                "date": "",
            })

        ogap = {str(x) for x in (o.get("gaps") or [])}
        ngap = {str(x) for x in (n.get("gaps") or [])}
        if ogap != ngap:
            changes.append({
                "type": "缺口变化",
                "company": name,
                "detail": f"新增：{'、'.join(sorted(ogap - ogap)) or '无'}；已补齐：{'、'.join(sorted(ogap - ngap)) or '无'}",
                "evidence": "",
                "date": "",
            })

    changes.extend(diff_horizons(old, new))
    return changes


def render_md(changes, old, new):
    lines = ["# 大厂幼年体机会 · 增量变化简报", ""]
    lines.append(f"> 上次运行：{old.get('last_run_at', '未提供')}　|　本次运行：{new.get('last_run_at', '未提供')}")
    lines.append(f"> 候选池：{len(old.get('companies') or [])} → {len(new.get('companies') or [])}　|　变化项：{len(changes)}")
    lines.append("")
    if not changes:
        lines.append("本轮无实质变化。")
        return "\n".join(lines + [""])
    lines += ["## 速览", ""]
    for c in changes[:10]:
        lines.append(f"- **{c['type']}｜{c['company']}**：{c['detail']}" + (f"（{c['date']}）" if c["date"] else ""))
    lines += ["", "## 变化明细", ""]
    for c in changes:
        source = f"｜[来源]({c['evidence']})" if c["evidence"] else ""
        lines.append(f"- **{c['type']}**｜{c['company']}：{c['detail']}{source}")
    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Diff two radar snapshots.")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("-f", "--format", choices=["md", "json"], default="md")
    ap.add_argument("-o", "--output")
    args = ap.parse_args()

    try:
        old = json.loads(Path(args.old).read_text(encoding="utf-8"))
        new = json.loads(Path(args.new).read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"快照读取失败：{exc}", file=sys.stderr)
        sys.exit(1)
    if not isinstance(old, dict) or not isinstance(new, dict):
        print("快照顶层必须是对象", file=sys.stderr)
        sys.exit(1)

    changes = diff(old, new)
    text = json.dumps(changes, ensure_ascii=False, indent=2) if args.format == "json" else render_md(changes, old, new)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")

    counts = {}
    for c in changes:
        counts[c["type"]] = counts.get(c["type"], 0) + 1
    print("变化统计：" + ("、".join(f"{k} {v}" for k, v in sorted(counts.items())) if counts else "无变化"), file=sys.stderr)
    sys.exit(0)


if __name__ == "__main__":
    main()
