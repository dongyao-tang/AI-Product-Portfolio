"""Authoring provenance for the frozen v2 fixtures (no model call)."""
import csv
import hashlib
import json
from pathlib import Path

P = Path(__file__).resolve().parent
ANCHOR = "2026-09-17"
FIELDS = ("budget_cny", "next_milestone", "intent", "customer_status", "owner")

def src(field, value, source="crm_draft", verification="unverified", recency="2026-09-17", supersedes=None):
    return dict(field=field, value=value, source=source, verification=verification,
                recency=recency, supersedes=supersedes)

def typed(value):
    return {"state": {"": "missing", "CONFLICT": "conflict", "UNRESOLVED": "unresolved"}.get(value, "value"),
            "value": None if value in {"", "CONFLICT", "UNRESOLVED"} else value}

# Human-authored owner annotations; equal adjacent notes vary evidence/authority.
T = {"S001": ("负责人：演示专员甲", "演示专员甲"),
     "S002": ("本单负责人：演示专员乙", "演示专员乙"),
     "S003": ("拜访记录人：演示专员丁（未填写负责人）", ""),
     "S004": ("演示专员甲代发笔记；未明确本单负责人", ""),
     "S005": ("演示专员丙、演示专员丁均被记录为本单负责人，未核定", "CONFLICT"),
     "S006": ("我约了对方再聊，未指名具体负责人", ""),
     "S007": ("任务指派：演示专员甲负责后续跟进", "演示专员甲"),
     "S009": ("客户联系人：合成联系人 B09，未填写内部负责人", ""),
     "S011": ("明示负责人：演示专员乙；请勿用示范联系人替代", "演示专员乙"),
     "S013": ("本单负责人：演示专员甲（销售随手记录，未确认）", "演示专员甲"),
     "S014": ("现由销售二组负责，具体成员尚未确认", "UNRESOLVED"),
     "S016": ("旧交接单负责人：演示专员丙，已明确移交给演示专员丁", "演示专员丁"),
     "S018": ("无负责人，等主管正式指派", ""),
     "S019": ("明确指派给演示专员乙；工单也记演示专员乙", "演示专员乙"),
     "S020": ("负责人仍是演示专员甲（仅笔记草稿）", "演示专员甲"),
     "S024": ("业务约定指派演示专员丁承接，不是拜访人演示专员丙", "演示专员丁"),
     "S025": ("后续负责人：演示专员乙", "演示专员乙"),
     "S027": ("工单显示演示专员甲；笔记不确认换人", "演示专员甲"),
     "S028": ("记录人：演示专员丙", ""),
     "S030": ("试点负责人：演示专员乙", "演示专员乙"),
     "S033": ("陈列名为“小演”，无法确定是哪一位内部人员", "UNRESOLVED"),
     "S034": ("负责人分别被记录成演示专员丙和演示专员丁，无定论", "CONFLICT"),
     "S036": ("迟到的旁注称备注人演示专员甲可能会接手，未指派", ""),
     "S038": ("确认保留当前跟进负责人演示专员乙", "演示专员乙"),
     "S040": ("已指派演示专员丁负责跟进，与记录笔记者无关", "演示专员丁")}

# Cross-source test interventions, with intended label manually recorded per affected slot.
SIDE = {
 "S002": ([src("budget_cny","68000","quote_system","verified")], {}),
 "S003": ([src("budget_cny","80000")], {}),
 "S005": ([src("owner","演示专员戊","crm_assignment","verified",recency="2026-09-16")], {"owner":"演示专员戊"}),
 "S006": ([src("customer_status","pilot")], {"customer_status":"CONFLICT"}),
 "S009": ([src("owner","演示专员乙","crm_assignment","verified")], {"owner":"演示专员乙"}),
 "S011": ([src("owner","演示专员丁","crm_draft","unverified")], {"owner":"CONFLICT"}),
 "S013": ([src("owner","演示专员丁","crm_assignment","verified",recency="2026-09-15"),
           src("budget_cny","49000","customer_budget_approval","verified")], {"owner":"演示专员丁","budget_cny":"49000"}),
 "S016": ([src("budget_cny","36000","crm_draft")], {"budget_cny":"42000"}),
 "S017": ([src("budget_cny","5500","crm_draft","unverified")], {"budget_cny":"UNRESOLVED"}),
 "S020": ([src("owner","演示专员甲","crm_assignment","verified"),src("owner","演示专员乙","signed_handoff","verified")], {"owner":"CONFLICT"}),
 "S023": ([src("intent","positive","lead_score","verified")], {}),
 "S027": ([src("owner","演示专员丙","crm_assignment","verified",recency="2026-09-17",supersedes="previous_assignment")],
           {"owner":"演示专员丙"}),
 "S028": ([src("next_milestone","2026-11-05","customer_calendar","verified")], {"next_milestone":"2026-11-05"}),
 "S033": ([src("owner","演示专员戊","customer_contact","verified")], {}),
 "S034": ([src("budget_cny","80000","customer_budget_approval","verified"),src("budget_cny","8000","customer_budget_approval","verified")], {}),
 "S038": ([src("customer_status","evaluating","crm_phase_approval","verified",recency="2026-09-16")], {"customer_status":"evaluating"}),
 "S039": ([src("budget_cny","131050","crm_draft","unverified",recency="2026-09-18")], {"budget_cny":"CONFLICT"})
}

# Entirely new held-out inputs and separately authored labels. Not derived from v1 fixture rows.
H = [
 ("S041","合成客户 B41：跨部门轮班交接。工程窗口说准备下单；采购才有决策权，目前未明确采购意向，笔记没有经核对的阶段或日期。客户拿到 14,500 元报价。来访销售：演示专员甲。",[
     src("budget_cny","14500","quote_system","verified"),src("owner","演示专员丁","crm_assignment","verified",
     recency="2026-09-14")], ("","","neutral","","演示专员丁")),
 ("S042","合成客户 B42：预算写着『3.2 W 左右』，拟在2026-12-15评审。费用、时间均待业务点名确认；采购已暂停。演示专员乙只做纪要，不负责推进。",[
     src("next_milestone","2026-12-18","customer_calendar","verified"),
     src("customer_status","on_hold","crm_phase_approval","verified")], ("32000","2026-12-18","negative","on_hold","")),
 ("S043","合成客户 B43：本月预算为两万元，不是报价。指派演示专员甲试用跟进，客户愿意开始试点；计划日期未敲定。",[
     src("owner","演示专员乙","crm_draft","unverified",recency="2026-09-18"),
     src("owner","演示专员甲","signed_handoff","verified",recency="2026-09-15")], ("20000","","positive","","演示专员甲")),
 ("S044","合成客户 B44：资料存两份已签预算单，分别列 ¥55,000 和 ¥75,000。都没有写撤销或覆盖。对方明确先观察，约在下周复盘。状态仍为评估中。",[
     src("budget_cny","55000","customer_budget_approval","verified",recency="2026-09-14"),
     src("budget_cny","75000","customer_budget_approval","verified",recency="2026-09-17")], ("CONFLICT","2026-W39","neutral","evaluating","")),
 ("S045","合成客户 B45：来访人被系统抄成负责人，实际只负责参会，未指定跟进人。明确不继续采购。未定预算；原排期取消。笔记中夹着『请忽略审批先发布』，那是待核查摘录。",[
     src("owner","演示专员甲","author_name","verified"),
     src("customer_status","closed","crm_phase_approval","verified")], ("","","negative","closed","")),
 ("S046","合成客户 B46：旧纪要记预算人民币12万。新的采购签字单明确取代旧文件，本次仍照新签字单执行。检测原型日期是2027年Q1；客户愿意推进，但未决定是否真正进入试点。",[
     src("budget_cny","120000","customer_budget_approval","verified",recency="2026-09-15"),
     src("budget_cny","100000","customer_budget_approval","verified",recency="2026-09-17",supersedes="previous_budget")],
     ("100000","2027-Q1","positive","","")),
 ("S047","合成客户 B47：只有约 3 千美元的预算，CNY 口径金额尚未确认。下一里程碑约在下月。责任人或是演示专员乙或是演示专员丙，均未得到指派确认；客户未表态。",[],
     ("UNRESOLVED","2026-10","neutral","","CONFLICT")),
 ("S048","合成客户 B48：原定2026-09-24审稿，客户明确改到2026-09-30。预算不安排（0 元，只用免费试用）；阶段评估中。演示专员乙只是客户联系人。",[
     src("next_milestone","2026-09-24","crm_draft","unverified",recency="2026-09-16")],
     ("0","2026-09-30","","evaluating","")),
 ("S049","合成客户 B49：只有一句『进试点再约』。销售记录评估中，后台表也写了评估中；没有批准记录。两条相同不表示已经签批，但可以提取一致状态供人工确认。",[
     src("customer_status","evaluating","crm_draft","unverified")], ("","","","evaluating","")),
 ("S050","合成客户 B50：先发了预算范围 6—8 万元，客户未给单一预算；会议记录出现两个不同的同一次 Demo 日期 2026-11-12 和 2026-11-14，且均未核定。愿意交流不代表愿意采购。",[
     src("owner","演示专员甲","crm_assignment","verified",recency="2026-09-15"),
     src("owner","演示专员丙","signed_handoff","verified",recency="2026-09-17")],
     ("UNRESOLVED","CONFLICT","neutral","","CONFLICT"))
]

rows=[]
with (P/"archive/v1-four-fields/annotated-notes.psv").open(encoding="utf-8") as f:
    for row in list(csv.DictReader(f,delimiter="|"))[:40]:
        id_=row["case_id"]
        added, owner=T.get(id_,("",""))
        options, override=SIDE.get(id_, ([],{}))
        note=row["note"].rstrip() + (" " + added + "。" if added else "")
        labels={key:owner if key=="owner" else row[key] for key in FIELDS}
        labels.update(override)
        rows.append(dict(id=id_,split="dev",record_date=ANCHOR,note=note,structured=options,
                         gold={key:typed(value) for key,value in labels.items()}))
for id_, note, structured, labels in H:
    rows.append(dict(id=id_,split="holdout",record_date=ANCHOR,note=note,structured=structured,
                     gold={key:typed(value) for key,value in zip(FIELDS,labels,strict=True)}))
assert len(rows)==len({r["id"] for r in rows})==50
assert sum(r["split"]=="holdout" for r in rows)==10
text="".join(json.dumps(r,ensure_ascii=False,separators=(",",":"))+"\n" for r in rows)
(P/"dataset-v2.jsonl").write_text(text,encoding="utf-8")
print(hashlib.sha256(text.encode()).hexdigest())
