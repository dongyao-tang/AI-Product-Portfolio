"""Frozen paired inference: no network access, no external data, never passes gold to model."""
from __future__ import annotations
import argparse, hashlib, json, importlib.metadata, time
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SETTINGS=dict(temperature=0, seed=42, max_tokens=128)
SALES_FIELDS=['budget_cny','next_milestone','intent','customer_status','owner']
BASE_QA='按条款答题。按给定字段顺序输出 JSON：每项为 [简短中文答案,条款编号]；无法作答用 [null,null]。'
BASE_SALES='从记录提取五项，按顺序输出 JSON 数组，每项是文本或 null：人民币预算数字、下次节点日期、采购意向（positive/neutral/negative）、客户状态（new/evaluating/pilot/on_hold/closed）、负责人代号。没有信息填 null；冲突用 CONFLICT；有提及但不可确定用 UNRESOLVED。日期写 YYYY-MM-DD / YYYY-Wnn / YYYY-MM / YYYY-Qn。'
P2={
 'qa':'逐字段核对同一适用范围的条款：不能把国内套用于海外，不能把响应时间当恢复时间。仅引用能直接支持该字段结论的条款。缺证据是 [null,null]；其余有证据的项仍逐项回答。不得补写公司制度。',
 'sales':'预算不是卖方报价，换算 1万或1w=10000 元且不换汇。按最新的已核实客户证据判断金额和日期；无法判断的同口径多值标 CONFLICT。意向、阶段分开。负责人仅指明确行动责任人，不是拜访人、记录人或客户联系人。已核实的当前分配优先，无证据区分冲突时交人核对。日期相对基准是记录日期。'
}

def rows(case):
    path=ROOT/('knowledge-qa/model-input-v2.jsonl' if case=='qa' else 'sales-daily/dataset-v2.jsonl')
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip(): continue
        rec=json.loads(line)
        if case=='qa':
            section='\n'.join(f'{v["citation"]} {k}：{v["value"]}' for k,v in rec['context'].items())
            source=f'条款：\n{section}\n问题：{rec["question"]}\n目标字段：'+ '；'.join(rec['fields'])
            schema={'type':'array','items':{'type':'array','items':{'anyOf':[{'type':'string'},{'type':'null'}]},'minItems':2,'maxItems':2},'minItems':len(rec['fields']),'maxItems':len(rec['fields'])}
        else:
            source='记录日期 '+rec.get('record_date','2026-09-17')+'。目标顺序：预算、下一节点、采购意向、状态、负责人。\n拜访笔记：'+rec['note']+'\n结构化记录：'+json.dumps(rec['structured'],ensure_ascii=False,separators=(',',':'))
            schema={'type':'array','items':{'anyOf':[{'type':'string'},{'type':'null'}]},'minItems':5,'maxItems':5}
        yield rec,source,schema

def main():
    p=argparse.ArgumentParser()
    p.add_argument('weights',type=Path)
    p.add_argument('--case',required=True,choices=['qa','sales'])
    p.add_argument('--prompt',required=True,choices=['p1','p2'])
    p.add_argument('--threads',type=int,default=3)
    p.add_argument('--shard',choices=['all','dev','holdout'],default='all')
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--resume',action='store_true')
    a=p.parse_args()
    if a.out.exists() and not a.resume: p.error('Output already exists; use --resume to skip completed IDs.')
    from llama_cpp import Llama,LlamaGrammar
    with a.weights.open('rb') as f: weights_hash=hashlib.file_digest(f,'sha256').hexdigest()
    previous=[json.loads(l) for l in a.out.read_text().splitlines()] if a.out.exists() else []
    for row in previous:
        assert row['metrics_context']['weights_sha256']==weights_hash and row['prompt_version']==a.prompt
    done={row['id'] for row in previous}
    assert len(done)==len(previous)
    data=[(r,i,s) for r,i,s in rows(a.case) if (a.shard=='all' or r['split']==a.shard) and r['id'] not in done]
    if not data:
        print('No missing IDs');return
    # Paired tests: same weights, grammar and settings. Only the instructions differ.
    engine=Llama(model_path=str(a.weights),chat_format='chatml',n_ctx=1536,n_threads=a.threads,verbose=False,seed=SETTINGS['seed'])
    system=BASE_QA if a.case=='qa' else BASE_SALES
    if a.prompt=='p2': system+='\n'+P2[a.case]
    with a.out.open('a' if previous else 'x',encoding='utf-8') as f:
        for r,source,schema in data:
            messages=[{'role':'system','content':system},{'role':'user','content':source}]
            grammar=LlamaGrammar.from_json_schema(json.dumps(schema),verbose=False)
            log={'id':r['id'],'case':a.case,'split':r['split'],'dataset_version':r.get('dataset_version','SALES2.0'),'prompt_version':a.prompt,'started_utc':datetime.now(timezone.utc).isoformat(),'messages':messages,'schema':schema,'metrics_context':{'model':'Qwen2.5-0.5B-Instruct GGUF Q5_K_M','weights_sha256':weights_hash,'runtime':importlib.metadata.version('llama-cpp-python'),'chat_format':'chatml',**SETTINGS}}
            start=time.monotonic()
            try:
                result=engine.create_chat_completion(messages=messages,grammar=grammar,**SETTINGS)
                log.update(output=result["choices"][0]["message"]["content"],finish_reason=result["choices"][0]["finish_reason"],usage=result.get('usage'),status='generated')
            except Exception as e:
                log.update(output=None,status='inference_error',exception_type=type(e).__name__)
            log['duration_s']=round(time.monotonic()-start,3)
            f.write(json.dumps(log,ensure_ascii=False)+'\n');f.flush()
            print(r['id'],log['status'],log['duration_s'],flush=True)
if __name__=='__main__': main()
