# RecSys Reality Check

[English](README.md) | 简体中文 | [评测协议](docs/industrial-protocol.md)

<img src="docs/assets/reality-check-hero.svg" alt="推荐模型发布证据流程" width="100%" />

推荐模型上线前评审工具。输入线上基线和候选模型在同一批请求上的排序结果，输出 `PASS / HOLD / BLOCKED`、失败原因和可归档报告。

## 解决的问题

离线 NDCG 上升不能直接支持上线。发布评审至少要回答四件事：

1. 数据和时间边界是否可信；
2. 收益是否具有统计置信度；
3. 是否牺牲召回、冷物料、覆盖率或部分用户；
4. 延迟和成本是否满足线上约束。

Reality Check 把这些检查固化为版本化 Gate，减少无效 A/B 和上线后回滚。它不训练模型，也不替代线上随机实验。

## 适用条件

- 比较同一候选集合上的基线和候选排序；
- 每行是一次请求中的一个候选物料；
- 标签窗口、候选集合和请求集合必须一致；
- 大规模日志应先在数仓按请求或用户做有记录的代表性抽样。

如果候选模型改变了召回集合，普通 logged-slate replay 无法观察未曝光物料的结果，不能据此声称线上收益。

## 输入合同

必需字段：

```csv
request_id,user_id,item_id,event_time,label,baseline_score,candidate_score
```

建议同时提供：

```csv
feature_time,user_history_length,item_age_hours,item_popularity,
baseline_latency_ms,candidate_latency_ms,candidate_cost_micros
```

只有具备显式 logged action、reward、logging propensity 和完整 candidate probability 分布时才启用 IPS/SNIPS/DR。每个请求的目标策略概率必须覆盖全部候选并加总为 1；DR 的直接项对所有候选 action 的 reward model 求目标策略期望。工具不会把候选行错误地当成独立决策样本。

## 发布 Gate

| Gate | 发布判断 |
|---|---|
| 数据完整性 | 缺列、空数据、非法标签/分数、重复候选、时间穿越直接 `BLOCKED` |
| 总体排序 | 用户级聚类 bootstrap 后，NDCG 增量置信区间下界必须过线 |
| 召回与覆盖 | NDCG 收益不能掩盖 Recall 或 catalog coverage 退化 |
| 冷物料 | 新品召回退化超过阈值时 `HOLD` |
| 系统成本 | 请求级 P99 延迟必须满足发布阈值 |
| OPE 支持度 | ESS 不足时不接受反事实结论 |

输出包括 `report.html`、`report.json` 和 `decision_card.md`，可接模型评审、CI 或发布系统。

## 生产使用

```bash
python -m pip install -e .

recsys-check audit /secure/model_review.csv \
  --out-dir /secure/release_candidate \
  --config examples/strict-gates.json \
  --bootstrap 2000 \
  --bootstrap-unit user \
  --fail-on-hold
```

`BLOCKED` 返回退出码 2；启用 `--fail-on-hold` 后，`HOLD` 返回退出码 3。

## 上线验收

本工具只负责离线发布证据。通过 Gate 后仍需：

1. shadow 验证训练/服务一致性；
2. 小流量 canary 验证延迟、错误率和回滚；
3. 预注册指标与样本量的随机实验；
4. 按新用户、冷物料、供给侧和长期体验复核护栏。

## 当前边界

- 单机执行器面向受控评审样本，不直接扫描十亿级数仓；
- coverage 当前是描述性差异，不提供 bootstrap 区间；
- 离线日志不能自动消除曝光偏差和位置偏差；
- OPE 只有在支持度和 propensity 合法时才有解释意义；
- 仓库内 demo 仅用于回归测试，不是业务收益案例。

项目是否产生价值，应以减少无效实验、提前发现发布风险、缩短问题定位时间衡量，而不是以新增多少离线指标衡量。

## 开发

```bash
make test
```

路线图见 [ROADMAP.md](ROADMAP.md)，许可证为 MIT。
