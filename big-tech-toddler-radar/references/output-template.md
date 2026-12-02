# 简报结构与数据 Schema

## 输出简报结构

1. **速览要点**：3-5 条。每条格式：公司名 + 关键结论 + 来源日期。只包含证据完整、评级 ≥A 的候选。
2. **候选公司分节**：按评分降序。每家公司包含：
   - 一句话定位（带来源）
   - 画像评分表（6+4 项，每项分数 + 证据编号）
   - 融资时间线（日期、轮次、金额、投资方、来源）
   - 在招岗位（岗位名、门槛、地点、发布日期、链接、期权说明）
   - 期权与晋升判断（明确标注为分析判断）
   - 风险与缺口（含未核实项）
3. **岗位机会清单**：表格，按投递优先级排序。
4. **赛道前瞻**：赛道地平线表，事实栏 / 判断栏分开；每条信号带 URL + 发布日期 + 发布方，层级判断写明依据与反证。规则见 `foresight-horizons.md`。
5. **趋势归纳**：赛道热度、资本动向、政策方向、人才缺口四个角度，每条带来源日期。
6. **缺口与未核实项**：列出检索不到或冲突的信息。
7. **行动建议**：投递优先级、内推路径、面试前需核实的问题。

语气：直接、结构化、无寒暄。事实与判断分栏。不使用无来源的形容词堆砌。

## JSON Schema（供 render_brief.py 消费）

```json
{
  "generated_at": "2026-12-01",
  "window": "融资近12个月 / 岗位近30天",
  "tracks": ["AI大模型", "具身智能"],
  "companies": [
    {
      "name": "示例公司",
      "track": "具身智能",
      "location": "北京",
      "score": 82,
      "rating": "A",
      "summary": "一句话定位",
      "summary_evidence": {"claim": "...", "url": "...", "date": "2026-10-12", "publisher": "36氪"},
      "profile_scores": [
        {"item": "团队规模", "score": 10, "max": 10, "evidence_id": "E1"}
      ],
      "evidence": [
        {"id": "E1", "claim": "团队约120人", "url": "https://...", "date": "2026-10-12", "publisher": "36氪"}
      ],
      "jobs": [
        {
          "title": "算法工程师",
          "experience": "1-3年",
          "location": "北京",
          "posted": "2026-11-20",
          "url": "https://...",
          "option_note": "JD 明确写期权",
          "source": {"claim": "岗位在招", "url": "https://...", "date": "2026-11-20", "publisher": "Boss直聘"}
        }
      ],
      "option_view": "基于公开信息的分析判断，非公司披露事实",
      "risks": ["未发现严重红旗；团队规模为单源待核"],
      "gaps": ["期权授予比例未披露"]
    }
  ],
  "horizons": [
    {
      "track": "AI 算力基础设施",
      "horizon": "H1",
      "facts": [
        {"type": "P", "claim": "部委文件点名算力基础设施", "url": "https://...", "date": "2026-08-01", "publisher": "中国政府网"},
        {"type": "C", "claim": "近12个月至少3起早期融资", "url": "https://...", "date": "2026-10-12", "publisher": "36氪"}
      ],
      "judgment": "判断：H1。依据：政策+资本+商业化+岗位四类信号中命中至少三类，且有规模化证据。",
      "gaps": ["规模订单金额未披露"]
    }
  ],
  "trends": [
    {"claim": "近12个月具身智能B轮融资密集", "evidence": {"claim": "...", "url": "...", "date": "2026-11-02", "publisher": "IT桔子"}}
  ],
  "gaps_global": ["部分公司估值数据未公开"],
  "actions": ["优先投递评分 S/A 的公司"]
}
```

字段要求：

- `date` 格式 `YYYY-MM-DD`；未知填 `""`。
- 每条 evidence 必须有 `url` 与 `date`，否则脚本标「未核实」。
- `score` / `rating` 由评分卡计算得出，不得随意填写。
- `option_view` 明确为分析判断，不得写成公司披露事实。
- `tracks` 允许重点清单之外的新赛道；新赛道须在 evidence 中写明纳入依据（融资密度 / 政策点名 / 机构入场 / 商业化拐点）。
- `horizons[].horizon` 只允许 `H1` / `H2` / `H3` / `未核实`；`facts[]` 每条必须带 `type`（P/C/M/T/J）、`url`、`date`、`publisher`，缺 URL 或日期的按未核实处理。
- `horizons[].judgment` 属分析判断，必须写明用了哪些信号类型、为何不是更低/更高一层；不得写成公司或政府披露的事实。
- 用户提供的趋势稿只作线索池；未经补证的信号不得进入 `facts[]`。

## 渲染脚本用法

```bash
python scripts/render_brief.py data.json -o output.md
```

脚本行为：
- 校验每条证据的 URL 与日期；缺失时在输出中标注「未核实」并输出警告。
- 速览只收录评分 ≥70 且关键证据完整的公司。
- 打印证据缺口数量到 stderr。

## 快照字段（增量更新）

定时任务使用的快照就是本 schema 的数据对象，额外带：

```json
{
  "last_run_at": "2026-12-01T15:00:00+08:00",
  "run_count": 12,
  "horizons": [ ... ],
  "companies": [
    {
      "name": "示例公司",
      "aliases": ["示例科技", "Example Tech"],
      "legal_name": "示例科技有限公司",
      "score": 82,
      "rating": "A",
      "evidence": [],
      "jobs": [],
      "risks": [],
      "gaps": []
    }
  ]
}
```

- `aliases` / `legal_name` 用于跨快照稳定匹配公司，建议填写。
- `horizons` 以 `track` 为键跨快照匹配；层级漂移由对比脚本按 `foresight-horizons.md` 规则输出。
- 快照路径与 diff 规则见 `references/incremental-tracking.md`；对比脚本 `scripts/compare_snapshots.py`。
