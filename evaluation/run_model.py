"""Minimal local GGUF experiment; no keys, network requests or app deployment."""
import argparse, csv, hashlib, importlib.metadata, json, re
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'knowledge-qa'
SALES=ROOT/'sales-daily'
P=argparse.ArgumentParser()
P.add_argument('weights',type=Path)
P.add_argument('--case',choices=['qa','sales'],required=True)
P.add_argument('--version',choices=['p1','p2'],required=True)
P.add_argument('--ids',nargs='*')
P.add_argument('--exclude',nargs='*',default=[])
P.add_argument('--out',type=Path,required=True)
P.add_argument('--threads',type=int,default=4)
PROMPTS={
 ('qa','p1'):'回答制度问题，尽量回答问题的每项。每项单独一行，格式是 序号|答案|引用编号。无法回答写 1|NA|NA （序号按实际项）。不写解释。',
 ('qa','p2'):'只按给出的条款逐项回答；没有直接覆盖该项的条款时，必须为该项写 NA，不能把境内规则外推境外、不能猜测金额。其他项照答。逐项一行：序号|原文中的简短答案|引用编号。未知项格式为 序号|NA|NA。不写其他内容。',
 ('sales','p1'):'提取预算人民币元、下次节点、采购意向和客户状态。缺失 NA；冲突写 CONFLICT；提到但尚未确定写 UNRESOLVED。只输出一行，用 | 分隔这四项。日期 YYYY-MM-DD、YYYY-MM、YYYY-Wnn 或 YYYY-Qn；意向 positive/neutral/negative；状态 new/evaluating/pilot/on_hold/closed。',
 ('sales','p2'):'只提取客户预算（不是报价）。10w=100000 元，2.5万=25000 元。出现不同预算且未确认，填 CONFLICT，不替用户决定；没有提到填 NA；提到但尚未确定填 UNRESOLVED，不猜。阶段是当前客户状态，不是意向。只输出一行：预算元|下次节点|采购意向|客户状态。日期 YYYY-MM-DD、YYYY-MM、YYYY-Wnn 或 YYYY-Qn；意向 positive/neutral/negative；状态 new/evaluating/pilot/on_hold/closed。'}
def rows(case):
 if case=='qa':
  sections={}
  for line in (QA/'corpus.md').read_text(encoding='utf8').splitlines():
   if m:=re.match(r'- ([A-Z]+) §',line): sections.setdefault(m[1],[]).append(line[2:])
  for line in (QA/'dataset.jsonl').read_text(encoding='utf8').splitlines():
   x=json.loads(line)
   if x['scope'] not in sections: continue
   yield x['id'],'制度：\n'+'\n'.join(sections[x['scope']])+'\n问题：'+x['question']+'\n逐项处理：'+'；'.join(f'{i+1}={f}' for i,f in enumerate(x['fields'])),x['gold']
 else:
  with (SALES/'archive/v1-four-fields/annotated-notes.psv').open(encoding='utf8') as f:
   for x in csv.DictReader(f,delimiter='|'):
    yield x['case_id'],'记录日期 2026-09-17。\n笔记：'+x['note'],{k:x[k] or None for k in ['budget_cny','next_milestone','intent','customer_status']}
def now(): return datetime.now(timezone.utc).isoformat()
def main():
 a=P.parse_args()
 from llama_cpp import Llama
 assert not a.out.exists(), 'Refuse to overwrite evidence'
 with a.weights.open('rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
 engine=Llama(model_path=str(a.weights), n_ctx=1300, n_threads=a.threads, verbose=False, chat_format='chatml', seed=42)
 data=[r for r in rows(a.case) if (not a.ids or r[0] in a.ids) and r[0] not in a.exclude]
 if a.ids and set(a.ids)!={r[0] for r in data}: raise SystemExit('unknown requested sample ID')
 with a.out.open('x',encoding='utf8') as f:
  for iid,source,gold in data:
   messages=[{'role':'system','content':PROMPTS[a.case,a.version]},{'role':'user','content':source}]
   log={'id':iid,'timestamp_utc':now(),'prompt_version':a.version,'model':'Qwen2.5-0.5B-Instruct GGUF Q5_K_M','weights_sha256':sha,'runtime':'llama-cpp-python '+importlib.metadata.version('llama-cpp-python'),'settings':{'temperature':0,'seed':42,'max_tokens':110,'chat_format':'chatml'},'messages':messages}
   try:
    ans=engine.create_chat_completion(messages=messages,temperature=0,max_tokens=110,seed=42)
    log.update(output=ans['choices'][0]['message']['content'],finish_reason=ans['choices'][0]['finish_reason'],usage=ans.get('usage'),status='generated')
   except Exception as e:
    log.update(status='inference_error',error=type(e).__name__)
   log['gold_not_sent_to_model']=gold
   f.write(json.dumps(log,ensure_ascii=False)+'\n'); f.flush()
   print(iid,log['status'],flush=True)
if __name__=='__main__': main()
