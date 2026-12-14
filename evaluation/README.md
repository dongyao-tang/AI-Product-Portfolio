# V2 可复现评测（与实习历史独立）

真实经历确认不等于恢复历史档案。这里仅使用新合成输入、冻结的参考答案和真实生成日志，不能通过本次实验反推历史指标。旧版规则对照与模型试跑保留在 [V1 记录](V1-REFERENCE.md)，不能合并到 V2。

| 项目 | 开发集（可查错） | 保留集（先冻结，再执行；不调参） |
|---|---|---|
| 知识库 | 48 条：明确 28、部分 12、无 8 | 新编 12 条：明确 7、部分 3、无 2 |
| 日报 | 40 条 × 金额、时间、意向、状态、负责人 5 字段 | 新编 10 条 × 5 字段；覆盖结构化与文本冲突、过期来源、负责人误识别 |

模型同一权重、上下文、固定 JSON 输出约束、生成条件和评分；仅改变提示词。先冻结两套提示及金标，再运行。知识库只给定范围和待答字段，不测真实检索；日报输入不含金标，也不做生成后正式发送。历史样本和当前样本完全独立。两版均已跑完；严格评分可复算，语义结论仅限注明的逐条语义复核范围，不外推到真实业务。

- p1：基础任务和输出合同。p2：增强证据约束/单位和来源规则。不是更换模型或改样本与金标。
- 日报准确率按实际尝试的字段实例；格式失败保留，候选值、冲突、缺失与不确定分开，另列高风险字段错误。知识库严格计数与人工语义复核分开，使用[评分 Rubric](../knowledge-qa/RUBRIC.md)。未解析或有语义歧义时，不把它报成「无幻觉」。正确性、引用准确率、覆盖率、拒答和综合结果不合成一个模糊指标。
- 保留集预先冻结，用来检查前后变化和退化；题型与语料仍为小型合成集，不用来承诺真实流量表现。

## 复现

运行命令从仓库根目录执行。用 Python 3.11+（runner 使用标准库的 hashlib.file_digest），准备本地 [Qwen 官方 Q5_K_M GGUF 权重](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/blob/main/qwen2.5-0.5b-instruct-q5_k_m.gguf)。权重 SHA-256 与逐条日志一致：`041474553fcabfc2a2d67903f9d2c2e50bd92528e670da4f33b5d0ce6e59fd55`。CPU 推理使用 llama-cpp-python 0.3.16，无需 API Key；不同平台可能需编译工具链，也不保证重新生成逐字相同。

**只复算已留存的结果（不下载权重、不调用模型）**：

~~~bash
python evaluation/score_v2.py evaluation/v2-runs/qa-p1.jsonl evaluation/v2-runs/qa-p2.jsonl evaluation/v2-runs/sales-p1.jsonl evaluation/v2-runs/sales-p2.jsonl --output ./score-output
~~~

将生成的 summary.json 和 field-scores.csv 与 [已归档结果说明](V2-EVIDENCE.md)核对。若在 Linux/macOS 检查知识库冻结文件的完整性，从仓库根目录进入 knowledge-qa，再执行 `sha256sum -c benchmark-v2.sha256`（macOS 可用 `shasum -a 256 -c benchmark-v2.sha256`）。**若自行重跑推理**，再使用以下命令，输出存到新文件，不覆盖已归档记录。

~~~bash
python -m pip install llama-cpp-python==0.3.16
python evaluation/run_v2.py /path/to/model.gguf --case qa --prompt p1 --out ./qa-p1.jsonl
python evaluation/run_v2.py /path/to/model.gguf --case qa --prompt p2 --out ./qa-p2.jsonl
python evaluation/run_v2.py /path/to/model.gguf --case sales --prompt p1 --out ./sales-p1.jsonl
python evaluation/run_v2.py /path/to/model.gguf --case sales --prompt p2 --out ./sales-p2.jsonl
python evaluation/score_v2.py qa-p1.jsonl qa-p2.jsonl sales-p1.jsonl sales-p2.jsonl --output ./rerun-scores
~~~

可用 --shard dev 或 --shard holdout 分开运行；续跑用 --resume 跳过已记录的 ID。同一机器可从脚本生成严格评分的计数与 CSV；语义判断仍需打开真实输出、条款和每项金标复核，记录判定。参考答案不得进入 Prompt；保留集不能作为提示示例，不按已经看到的保留题结果修改当前两版。

[查看全量实测结果与 BadCase](V2-EVIDENCE.md)。
