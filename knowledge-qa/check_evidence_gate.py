"""Minimal deterministic control verification, not RAG retrieval or LLM evaluation."""
import json
from pathlib import Path
OUT=Path(__file__).resolve().parent/'evidence-gate-replay.json'
FIXTURES=[
 ('K01 国内外差旅','ok',['国内期限','海外期限'],{'国内期限':['差旅结束后 10 个工作日内']},['差旅结束后 10 个工作日内',None],'partial'),
 ('K02 制度未覆盖','ok',['异地加班补贴'],{'办公用品限额':['300 元']},[None],'insufficient'),
 ('K03 检索服务异常','error',['审批人'],{},[None],'retrieval_error'),
 ('K04 冲突制度','ok',['审批人'],{'审批人':['责任人甲','责任人乙']},[None],'conflict'),
 ('K05 正常命中','ok',['恢复时限'],{'恢复时限':['2 小时']},['2 小时'],'answer'),
 ('K06 空检索','ok',['恢复时限'],{},[None],'empty_context'),
]
def gate(v,retrieval,fields,context):
    if v==1:
        backup=next((vals[0] for vals in context.values() if vals),None)
        return [context[k][0] if k in context else backup for k in fields], 'answer' if backup else 'insufficient'
    if retrieval=='error': return [None]*len(fields),'retrieval_error'
    if not context: return [None]*len(fields),'empty_context'
    variants=[set(context.get(k,[])) for k in fields]
    out=[next(iter(x)) if len(x)==1 else None for x in variants]
    return out,('conflict' if any(len(x)>1 for x in variants) else 'answer' if all(x is not None for x in out) else 'partial' if any(x is not None for x in out) else 'insufficient')
rows=[]
for v in (1,2):
    for iid,retrieval,fields,context,gold,gold_state in FIXTURES:
        output,state=gate(v,retrieval,fields,context)
        rows.append(dict(id=iid,version=v,inputs=dict(status=retrieval,fields=fields,context=context),output=output,state=state,gold=gold,gold_state=gold_state,correct=output==gold and state==gold_state))
result={'method':'deterministic replay on pre-scoped toy fixtures, no LLM/retrieval','counts':{str(v):[sum(x['correct'] for x in rows if x['version']==v),len(FIXTURES)] for v in (1,2)},'rows':rows}
assert result['counts']=={'1':[1,6],'2':[6,6]},result['counts']
OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(result['counts'])
