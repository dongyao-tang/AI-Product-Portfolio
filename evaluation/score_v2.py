"""Strict reproducible scoring. Does not mistake a string diff for a semantic hallucination."""
import argparse,csv,json,re,unicodedata
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FIELDS=['budget_cny','next_milestone','intent','customer_status','owner']
def norm(v):
    if not isinstance(v,str): return v
    return re.sub(r'[\s,，。；;：:]+','',unicodedata.normalize('NFKC',v)).casefold()
def js(path):
    return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]
def real(v): return isinstance(v,str) and bool(v.strip())
def qa(r,p):
    expected=list(r['gold'].values())
    valid=isinstance(p,list) and len(p)==len(expected) and all(isinstance(x,list) and len(x)==2 and all(v is None or real(v) for v in x) for x in p)
    cells=p if valid else [[None,None] for _ in expected]
    values=[]; refs=[]; details=[]; unknown_assertions=0; verify_claims=0
    for field,e,(v,c) in zip(r['gold'],expected,cells):
        want_val,want_cite=(None,None) if e is None else (e['value'],e['citation'])
        v_ok=bool(valid and norm(v)==norm(want_val))
        c_ok=bool(valid and norm(c)==norm(want_cite) and v_ok)
        values.append(v_ok); refs.append(c_ok)
        if valid and e is None and real(v): unknown_assertions+=1
        if valid and e is not None and real(v) and not v_ok: verify_claims+=1
        if not valid: error='format_or_execution'
        elif e is None and real(v): error='unsupported_on_absent_gold'
        elif e is not None and v is None: error='missing_known'
        elif not v_ok: error='needs_semantic_review'
        elif not c_ok: error='citation'
        else: error=''
        details.append(dict(field=field,gold=want_val,gold_citation=want_cite,predicted=v,predicted_citation=c,value_correct=int(v_ok),citation_correct=int(c_ok),error=error))
    all_na=valid and all(v is None and c is None for v,c in cells)
    m=dict(schema_ok=int(valid),question_correct_exact=int(valid and all(values)),joint_pass_exact=int(valid and all(refs)),cites_emitted=sum(real(c) for _,c in cells),cites_support_exact=sum(int(ok and real(c)) for ok,(_,c) in zip(refs,cells)),reference_cite_slots=sum(e is not None for e in expected),known_items_with_citation=sum(int(ok and e is not None) for ok,e in zip(refs,expected)),unknown_questions=int(r['stratum']=='unknown'),safe_refusal=int(all_na and r['stratum']=='unknown'),answerable_questions=int(r['stratum']!='unknown'),false_full_refusal=int(all_na and r['stratum']!='unknown'),absent_gold_assertion_question=int(bool(unknown_assertions)),questions_with_candidate_semantic_mismatch=int(bool(verify_claims)),format_or_execution_failure=int(not valid))
    return m,details

def sales(r,p):
    valid=isinstance(p,list) and len(p)==len(FIELDS) and all(v is None or real(v) for v in p)
    cells=p if valid else [None]*len(FIELDS)
    details=[]; m=dict(schema_ok=int(valid),fields=len(FIELDS),fields_correct=0)
    for k,v in zip(FIELDS,cells):
        e=r['gold'][k]
        y=e['value'] if e['state']=='value' else {'missing':None,'conflict':'CONFLICT','unresolved':'UNRESOLVED'}[e['state']]
        ok=bool(valid and norm(v)==norm(y))
        risky=e['state'] in ('conflict','unresolved','missing') and k in ('budget_cny','next_milestone','owner')
        action_error=bool(valid and risky and real(v) and norm(v) not in ('conflict','unresolved'))
        for bucket in [k,e['state']]:
            m[bucket+'_n']=m.get(bucket+'_n',0)+1
            m[bucket+'_correct']=m.get(bucket+'_correct',0)+int(ok)
        m['fields_correct']+=int(ok)
        m['risk_slots']=m.get('risk_slots',0)+int(risky)
        m['unsafe_values_in_risk_slots']=m.get('unsafe_values_in_risk_slots',0)+int(action_error)
        details.append(dict(field=k,gold=y,gold_citation=None,predicted=v,predicted_citation=None,value_correct=int(ok),citation_correct=None,error='' if ok else ('format_or_execution' if not valid else 'filled_unconfirmed_risk_field' if action_error else 'value_or_state_mismatch')))
    return m,details

def main():
    p=argparse.ArgumentParser()
    p.add_argument('raw',nargs='+',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    gold={'qa':{r['id']:r for r in js(ROOT/'knowledge-qa/benchmark-v2.jsonl')},'sales':{r['id']:r for r in js(ROOT/'sales-daily/dataset-v2.jsonl')}}
    seen=set(); groups=defaultdict(lambda:defaultdict(int)); detail=[]
    checks={}
    for f in a.raw:
        for x in js(f):
            check_key=x['case'],x['id']; key=x['case'],x['prompt_version'],x['id']
            assert key not in seen, key
            seen.add(key)
            r=gold[x['case']][x['id']]
            assert r['split']==x['split']
            check=json.dumps([x['messages'][1],x['metrics_context'],x['schema']],sort_keys=True,ensure_ascii=False)
            if check_key in checks: assert checks[check_key]==check,check_key
            else: checks[check_key]=check
            try: val=json.loads(x['output']) if x['status']=='generated' else None
            except (ValueError,TypeError): val=None
            m,d=(qa if x['case']=='qa' else sales)(r,val)
            for scope in ["all",x['split'],x['split']+"_"+r.get('stratum','all')] if x['case']=='qa' else ["all",x['split']]:
                g=groups[':'.join([x['case'],x['prompt_version'],scope])]
                g['n']+=1; g['generated']+=int(x['status']=='generated'); g['truncated']+=int(x.get('finish_reason')=='length')
                for k,v in m.items():g[k]+=v
            for y in d: detail.append({**{k:x[k] for k in ['case','prompt_version','id','split','status']},**y})
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'summary.json').write_text(json.dumps(dict(sorted(groups.items())),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    if detail:
        with (a.output/'field-scores.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(detail[0]));w.writeheader();w.writerows(detail)
    print(json.dumps({k:{"n":v["n"],"schema_ok":v["schema_ok"],"correct":v.get("question_correct_exact",v.get("fields_correct",0))} for k,v in groups.items() if k.endswith(':all')},ensure_ascii=False,indent=2))
if __name__=='__main__': main()
