<div align="center">

**🌐 [English](README.md) · [简体中文](README_zh-CN.md)**

# RecSys Reality Check

### 不要只交付 AUC，交付可上线的证据。

**面向工业推荐系统的零运行时依赖上线前审计工具。**

[![CI](https://github.com/wanglizhi-817/recsys-reality-check/actions/workflows/ci.yml/badge.svg)](https://github.com/wanglizhi-817/recsys-reality-check/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![零运行时依赖](https://img.shields.io/badge/运行时依赖-0-0b927d)](pyproject.toml)

[工业评测协议](docs/industrial-protocol.md) · [架构说明](docs/architecture.md) · [项目路线图](ROADMAP.md) · [更新记录](CHANGELOG.md)

</div>

---

候选模型离线 NDCG 提升 2.7%，应该上线吗？

这个提升可能来自时间穿越；可能只覆盖历史行为超过 200 条的重度用户；可能让冷物料召回下降 18%；也可能让 P99 延迟翻倍。**单一离线指标无法回答生产问题。**

RecSys Reality Check 将曝光级 CSV 变成一份可审计的发布证据：

```text
候选模型 + 线上基线 + 请求上下文
                  │
                  ▼
 排序质量 · 统计置信度 · 冷启动 · 长序列用户切片
 数据穿越 · 热门集中 · OPE 支持度 · 延迟与成本
                  │
                  ▼
      PASS / HOLD / BLOCKED + HTML + JSON + 评审卡
```

![Demo 报告给出 HOLD 结论](docs/assets/demo-report.png)

## 为什么需要它

多数开源推荐项目帮助你再训练一个模型。这个项目回答资深算法工程师在每次上线前真正面对的问题：

> **离线收益是否可信？收益由哪些用户或物料买单？线上系统是否承受得住？**

项目与模型框架无关：RecBole、TorchRec、Merlin、XGBoost、内部排序模型、长序列 Transformer 或生成式召回都可以使用。只需导出基线和候选分数，执行相同的发布 Gate。

## 60 秒运行

```bash
git clone https://github.com/wanglizhi-817/recsys-reality-check.git
cd recsys-reality-check
python -m venv .venv && source .venv/bin/activate
python -m pip install -e .

recsys-check demo --out artifacts/demo.csv
recsys-check audit artifacts/demo.csv --out-dir artifacts/report
open artifacts/report/report.html   # Linux 使用 xdg-open
```

预期结果：

```text
Decision: HOLD
  PASS  Data integrity: 0
  PASS  Overall ranking: ...
  FAIL  Recall safety: ...
  FAIL  Cold-item safety: ...
  FAIL  Serving latency: ...
```

Demo 故意还原一种常见事故：候选模型 NDCG 和长历史用户指标提升，但整体 Recall、冷物料和 P99 延迟恶化。普通离线排行榜可能建议上线，本工具给出 `HOLD`。

## 它检查什么

| 层级 | 检查项 | 工业价值 |
|---|---|---|
| 证据 | 用户聚类 Bootstrap、95% CI、改善概率 | 避免把噪声点估计当成上线收益 |
| 排序 | NDCG、Recall、Hit Rate、MRR、覆盖率 | 与真正要替换的线上基线比较 |
| 供给 | 冷物料召回、显式热门度对应的头部曝光 | 发现靠牺牲新品和长尾换来的总体提升 |
| 用户 | `0-9`、`10-49`、`50-199`、`200+` 历史长度切片 | 判断长序列复杂度到底覆盖多少用户 |
| 数据 | 缺失、重复、非法分数、时间穿越、切分重叠 | 在讨论模型指标前阻断无效实验 |
| 策略 | 对明确 logged action 计算 IPS、SNIPS、DR、ESS | 防止把候选行误当成独立决策样本 |
| 系统 | 请求级 P50/P99 延迟和单位成本 | 把长尾延迟和成本当成产品指标 |
| 发布 | 可版本化 Promotion Gate | 为模型评审、CI 和回滚提供稳定证据 |

## 输入契约

一行表示一次请求中的一个候选物料。

必需字段：

```csv
request_id,user_id,item_id,event_time,label,baseline_score,candidate_score
```

推荐的生产字段：

```csv
feature_time,user_history_length,item_age_hours,item_popularity,
baseline_latency_ms,candidate_latency_ms,candidate_cost_micros
```

可选的反事实评估字段：

```csv
logged_action,reward,logging_propensity,candidate_probability,reward_model_prediction
```

OPE 只使用每个请求中唯一、显式标记的 `logged_action`。没有该字段时不会偷偷把候选行当成观测决策。

完整字段语义见[工业评测协议](docs/industrial-protocol.md#logging-contract)。

## 在 CI 中使用

```bash
recsys-check audit nightly/export.csv \
  --out-dir artifacts/release-candidate \
  --config examples/strict-gates.json \
  --bootstrap 2000 \
  --bootstrap-unit user \
  --fail-on-hold
```

每次模型发布应归档：

- `report.html`：人工评审；
- `report.json`：自动化和看板；
- `decision_card.md`：PR 或模型卡摘要。

`BLOCKED` 返回退出码 2；启用 `--fail-on-hold` 后，`HOLD` 返回退出码 3。

## 证据边界：这不是“离线 A/B”

默认模式是 **logged-slate replay**：仅在已导出、具有观测标签的候选集合内部，比较基线与候选模型的重排结果。

因此它：

- 能发现已判定候选集合内部的排序退化；
- 不能知道未曝光物料的真实结果；
- 不能自动消除旧策略带来的曝光与位置偏差；
- 只有满足 OPE 假设时才能使用反事实估计；
- 不能替代随机化线上实验。

如果一个工具用任意历史日志承诺“离线证明线上收益”，它本身就是需要 Reality Check 的对象。

v0.x 本地执行器会把 CSV 载入内存，定位是“受控的模型发布评审数据集”，不是直接扫描十亿级数仓。超大流量应在上游按请求/用户做有记录的代表性抽样，并保留抽样协议；数仓与分布式适配器属于 v0.3。明确规模边界，比假装单机工具可以解决全部工业数据更可信。

## 设计原则

1. **相对线上基线，而不是只刷排行榜。** 生产决策比较的是候选模型与被替换系统。
2. **按部署单元聚类。** 默认以用户为 Bootstrap 单元，保留同一用户的全部请求以及请求内候选相关性。
3. **总体收益必须展开切片。** 新用户、冷物料和重度用户可能向相反方向变化。
4. **拒绝回答是能力。** 数据质量、重叠或 OPE 支持不足时，正确结论是 `BLOCKED` 或 `HOLD`。
5. **离线评测只是 Gate。** 随机线上实验仍是发布决策的金标准。
6. **本地优先。** 无运行时依赖、无遥测、不上传日志，方便企业内部使用。

## 它不是什么

- 不是另一个模型动物园；
- 不是把任意历史日志包装成“离线 A/B”；
- 不是线上随机实验的替代品；
- 不是把全部假设藏在一个绿色分数后的 Dashboard。

## 路线图

当前核心保持小而可审计，后续重点包括：

- 训练/服务偏差的 PSI 与分布指纹；
- 作者/类目集中、列表多样性、重复和疲劳；
- Semantic ID 码本利用率、碰撞、漂移与受限解码合法性；
- 长序列收益相对延迟/成本的价值曲线；
- RecBole、TorchRec 与常见数仓导出适配器；
- 带签名的 Gate 豁免与 GitHub PR 注释；
- “离线赢、线上输”的公开脱敏失败案例库。

详见 [ROADMAP.md](ROADMAP.md)。大型模块开发前请先发起设计讨论。

## 参与贡献

最有价值的贡献不是再加一个指标，而是真实失败模式。如果某个模型离线通过、线上失败，请提交：

1. 一个脱敏或合成的最小复现 fixture；
2. 能稳定复现错误决策的测试；
3. 本应捕获它的检查或 Gate；
4. 对统计假设和潜在误报的说明。

贡献规范见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## License

MIT，详见 [LICENSE](LICENSE)。

如果这个工具能帮团队避免一次错误 A/B，请给仓库一个 Star，并告诉我们下一个应该捕获的工业失败模式。
