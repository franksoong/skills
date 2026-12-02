# 运行数据

- `profile.yaml`：可编辑的默认画像。重要变更应由用户确认并保留旧版本。
- `ledger.csv`：线索台账，缺少时从 `assets/ledger-template.csv` 初始化；按 `entity_id` 去重，不静默删除记录。
- `feedback_log.csv`：人工反馈日志，缺少时从 `assets/feedback-log-template.csv` 初始化。

台账、反馈及其他运行数据由 `state/.gitignore` 排除在版本控制之外。仓库中只保留空白表头模板，不含真实线索。写入真实客户/联系人数据前，应确认组织授权、存储位置、访问权限及保留期限。Skill 不会自动抓取或定时更新这些文件。
