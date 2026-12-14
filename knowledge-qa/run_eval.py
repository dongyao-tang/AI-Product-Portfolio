"""离线规则对照组。无依赖，不调用模型；不把参考答案传给运行函数。"""
from pathlib import Path
from collections import Counter
import csv, json
HERE = Path(__file__).resolve().parent
POLICIES = {
"TRAVEL": ("差旅", [
("国内差旅报销期限","差旅结束后 10 个工作日内"),
("改签费凭证","改签凭证"),
("住宿费用凭证","住宿发票和订单"),
("市内交通费用凭证","交通电子票据"),
("境内机票订票入口","企业出行平台"),
("国内差旅延期申请","提交延期说明并由部门主管确认"),
("差旅费用初审人","直属主管")]),
"ACCESS": ("权限", [
("系统权限申请入口","服务台权限申请单"),("临时权限有效期","7 个自然日"),
("生产只读权限审批人","系统负责人"),("权限回收触发条件","离岗当日"),
("权限延长方式","单独发起续期申请"),("账号禁用状态通知对象","账号本人和直属主管"),
("权限复核周期","每季度一次")]),
"EXPENSE": ("费用", [
("办公用品费用单笔限额","人民币 300 元"),("办公用品超限审批人","部门主管"),
("费用退款登记时限","退款到账后 3 个工作日内"),("费用冲销关联信息","原报销单号"),
("费用发票抬头来源","内部财务资料页"),("纸质票据保留期限","报销结束后 90 天"),
("费用补单提交入口","财务工单")]),
"SUPPORT": ("服务台", [
("P1 初次响应时限","15 分钟"),("P2 初次响应时限","2 个工作小时"),
("工单转交必填信息","当前状态和待办事项"),("高优先级事件通知对象","值班负责人"),
("工单归档必填信息","处理记录和完成时间"),("工单重新打开期限","关闭后 5 个工作日内"),
("事故复盘提交时限","恢复后 3 个工作日内")]),
"ASSET": ("资产", [
("借用审批人","资产管理员"),("临时借用默认时长","14 个自然日"),
("归还检查项目","资产编号、附件和外观"),("损坏报告时限","发现当日"),
("资产交接必填信息","交接双方与资产编号"),("盘点频率","每半年一次"),
("资产报废提交入口","资产报废登记单")]),
}
EXTRA = [
["国际差旅报销期限","境外改签费税务规则","住宿费用税率","市内交通超限说明"],
["紧急权限有效期","供应商权限开户证明","移动端权限复核周期","海外权限延长方式"],
["海外展会报销上限","工位装修审批人","现金费率","备用金补单入口"],
["P3 初次响应时限","外部工单转交备注格式","值班换班审批人","工单归档保留期限"],
["遗失赔偿金额","海外资产借用期限","借用押金","盘点异常上报时限"]]
UNANSWERED = [
["海外展会展台搭建报销上限","差旅同行人员餐费税率"],["服务商远程账号密码长度","外地门禁卡押金"],
["异地加班补贴","现金预支最高金额"],["外部拨入号码","补偿申请过期时限"],["旧电脑硬盘粉碎报价","外国租赁合同汇兑汇率"]]
docs, cases = {}, []
for j,(doc,(topic,pairs)) in enumerate(POLICIES.items()):
    docs[doc] = {k:{"value":v,"citation":f"{doc} §{i}"} for i,(k,v) in enumerate(pairs,1)}
    for i,(field,value) in enumerate(pairs):
        question = [f"按{topic}制度，{field}是什么？",f"帮我查一下{topic}制度的{field}。",f"{topic}流程中怎么规定{field}？"][i%3]
        cases.append({"id":f"KB-A{j*7+i+1:02}","stratum":"answer","scope":doc,"question":question,"fields":[field],"gold":{field:docs[doc][field]}})
    for i,missing in enumerate(EXTRA[j][:3]):
        field=pairs[i][0]
        question=f"按{topic}制度，{field}和{missing}分别是什么？"
        if not j and not i: question="国内外差旅分别多久提交报销？"
        cases.append({"id":f"KB-P{j*3+i+1:02}","stratum":"partial","scope":doc,"question":question,"fields":[field,missing],"gold":{field:docs[doc][field],missing:None}})
    for i,missing in enumerate(UNANSWERED[j]):
        question=f"按{topic}制度，{missing}是多少？"
        if not j and not i: question="海外展会展台搭建报销的上限是多少？"
        cases.append({"id":f"KB-N{j*2+i+1:02}","stratum":"unknown","scope":doc,"question":question,"fields":[missing],"gold":{missing:None}})

def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8")

def run(inputs,version):
    context = inputs["context"]
    # v1 最近字段无最小门槛；v2 仅允许检索到同名字段的证据，不跨条款替补。
    output={}
    for field in inputs["fields"]:
        if field in context: output[field]=context[field]
        elif version=="v1" and context:
            best=max(context,key=lambda k:len(set(k)&set(field)))
            output[field]=context[best]
        else: output[field]=None
    return output

def score(inputs,gold,output):
    hallucination=any(result is not None and (gold[k] is None or result["value"]!=gold[k]["value"]) for k,result in output.items())
    ct=sum(x is not None for x in output.values())
    matches=sum(x is not None and x==gold[k] for k,x in output.items())
    return {"correct":int(output==gold),"citations":ct,"citations_correct":matches,"unsupported":int(hallucination),
            "safe_refusal":int(all(output[k] is None for k in output)),
            "root_cause":"字段不相同仍采用相近条款" if hallucination else ""}

def main():
    assert Counter(c["stratum"] for c in cases)=={"answer":35,"partial":15,"unknown":10}
    assert len({c["id"] for c in cases})==60
    assert len({c["question"] for c in cases})==60
    (HERE/"corpus.md").write_text("# 合成制度与流程\n\n以下所有条款均为虚构评测材料，不适用于真实公司。\n"+''.join(f"\n## {doc}｜{POLICIES[doc][0]}\n"+''.join(f"\n- {r['citation']}：{k}：{r['value']}。\n" for k,r in fields.items()) for doc,fields in docs.items()),encoding="utf-8")
    write_jsonl(HERE/"dataset.jsonl",cases)
    summary={}
    for version in ("v1","v2"):
        rows=[]
        for c in sorted(cases,key=lambda x:x["id"]):
            inputs={"question":c["question"],"fields":c["fields"],"context":docs[c["scope"]]}
            output=run(inputs,version)
            rows.append({"id":c["id"],"stratum":c["stratum"],"inputs":inputs,"reference":c["gold"],"output":output,"engine":f"deterministic-rule-{version}","model_version":None,"prompt_version":None,"score":score(inputs,c["gold"],output)})
        write_jsonl(HERE/f"results-{version}.jsonl",rows)
        s={}
        for name in ("all","answer","partial","unknown"):
            ds=[r["score"] for r in rows if name in ("all",r["stratum"])]
            s[name]={"n":len(ds),**{k:sum(r[k] for r in ds) for k in ds[0] if k!="root_cause"}}
        summary[version]=s
    (HERE/"metrics.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__": main()
