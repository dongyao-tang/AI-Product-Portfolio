# 阅读索引

| 你想看什么 | 在哪里看 |
|---|---|
| 5 分钟了解作品边界 | [首页](README.md) |
| 问答何时回答、部分回答、拒答；如何区分资料缺失、检索失败、生成无依据 | [知识库案例与评测决策图](knowledge-qa/README.md) |
| 查看制度、问答样本和金标 | [合成制度](knowledge-qa/corpus.md) · [60 条评测样本](knowledge-qa/dataset.jsonl) |
| 验证问答规则迭代、逐条打分和引用 | [汇总](knowledge-qa/metrics.json) · [v1](knowledge-qa/results-v1.jsonl) · [v2](knowledge-qa/results-v2.jsonl) |
| 查看销售、主管、总监各看什么；何时阻断提交、如何回流 | [销售日报案例](sales-daily/README.md) |
| 验证字段和异常的测试记录 | [50 条拜访笔记与金标](sales-daily/annotated-notes.psv) · [逐字段评分表](sales-daily/evidence/offline-field-scores.csv) · [规则结果](sales-daily/evidence/offline-summary.json) |
| 看本地模型试验、复现方式和未验证事项 | [评测记录](evaluation/README.md) |

## 面试讲解顺序

1. 先拿一个风险说明为什么不能全自动：没有海外差旅条款不能套用国内时限；两个预算来源冲突不能任选一个回填。
2. 说清不同角色看到的数据、产品在哪一步收回控制权，再讲指标分母。
3. 打开原始输入、输出、金标和复测，说明改变了哪条规则以及残留问题。不将模拟用户、人工复核规则或模型输出描述成真实企业项目数据。
