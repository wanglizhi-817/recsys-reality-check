<div align="center">

# RecSys Reality Check

### 不要只交付 AUC，交付可上线的证据。

**面向工业推荐系统的零依赖上线前审计工具。**

</div>

## 它解决什么问题

候选模型离线 NDCG 提升 2.7%，是否应该上线？

这个提升可能来自时间穿越，可能只覆盖历史行为超过 200 条的重度用户，可能让冷物料召回下降 18%，也可能让 P99 延迟翻倍。单一离线指标无法回答生产问题。

RecSys Reality Check 读取候选与基线的曝光级 CSV，自动生成：

- 请求级 bootstrap 置信区间；
- NDCG、Recall、MRR、Hit Rate 与覆盖率；
- 冷物料召回、热门曝光和历史长度分层；
- 缺失、重复、非法分数、特征时间穿越与时间切分重叠；
- 可选 IPS、SNIPS、Doubly Robust、ESS 等反事实诊断；
- P50/P99 延迟与单位成本；
- `PASS / HOLD / BLOCKED` 发布结论；
- 可归档的 HTML、JSON 和 Markdown 评审卡。

## 一分钟运行

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -e .

recsys-check demo --out artifacts/demo.csv
recsys-check audit artifacts/demo.csv --out-dir artifacts/report
```

打开 `artifacts/report/report.html`。Demo 特意构造了一个常见事故：候选模型整体排序变好，但冷物料和 P99 延迟显著变差，因此结论是 `HOLD`。

## 为什么对资深工程师有价值

项目不负责再训练一个模型，而是把大厂技术评审中隐性的经验沉淀为可执行协议：

1. 以当前线上基线为参照，而不是只看学术 leaderboard；
2. 以请求为统计独立单元，避免把候选行错误地当成独立样本；
3. 所有总体收益必须同时报告用户、物料和系统切片；
4. 数据不支持反事实问题时明确拒绝给结论；
5. 离线评测是上线门槛，不替代真实随机实验；
6. 本地执行，不上传日志，便于企业内使用。

详细字段协议、指标口径和上线评审流程见 [工业评测协议](docs/industrial-protocol.md)。

## 参与贡献

最有价值的贡献不是再加一个指标，而是提交真实失败模式：如果某个模型离线通过、线上失败，请提供脱敏 fixture、回归测试，以及本应捕获它的 gate。详见 [CONTRIBUTING.md](CONTRIBUTING.md)。
