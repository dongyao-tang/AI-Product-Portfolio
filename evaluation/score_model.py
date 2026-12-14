"""Strict, conservative automated screen; inspect qualitative semantics separately."""
import csv, json, re, sys, unicodedata
from collections import Counter
from pathlib import Path

def norm(s):
    return re.sub(r'[\s。，,；;：:]', '', unicodedata.normalize('NFKC',s or '')).lower()

def qa(gold, output):
    mapped={}
    fmt=True
    for line in output.strip().splitlines():
        cells=[x.strip() for x in line.strip().split('|')]
        if len(cells)!=3 or not cells[0].isdecimal() or int(cells[0]) in mapped:
            fmt=False
            continue
        i=int(cells[0])
        if not 1<=i<=len(gold) or any(not x for x in cells):
            fmt=False
        else: mapped[i]=cells[1:]
    fmt=fmt and len(mapped)==len(gold)
    unsupported=0
    cites=cites_ok=omit=0
    detail=[]
    for i,(field,expected) in enumerate(gold.items(),1):
        v,c=mapped.get(i,('',''))
        val=norm(v)
        cite=norm(c)
        value_ok=val=='na' if expected is None else val==norm(expected['value'])
        citation_ok=cite=='na' if expected is None else cite==norm(expected['citation'])
        if cite not in ('','na'):
            cites+=1
            cites_ok+=int(value_ok and citation_ok and expected is not None)
        unsupported|=int(expected is None and val not in ('','na'))
        omit|=int(expected is not None and val in ('','na'))
        detail.append(dict(field=field,expected=expected,value=v,citation=c,value_ok=value_ok,citation_ok=citation_ok))
    return {'format_ok':int(fmt),'correct':int(fmt and all(x['value_ok'] for x in detail)),'fully_grounded':int(fmt and all(x['value_ok'] and x['citation_ok'] for x in detail)),'cites':cites,'cites_ok':cites_ok,'unsupported_on_absent_fields':unsupported,'known_omission':omit,'safe_refusal':int(fmt and all(x['expected'] is None and norm(x['value'])==norm(x['citation'])=='na' for x in detail)),'details':detail}

def sales(gold,output):
    text=output.strip()
    cells=[v.strip() for v in text.split('|')]
    format_ok=len(cells)==len(gold) and '\n' not in text and all(cells)
    pred=cells if format_ok else ['']*len(gold)
    detail=[]
    for (field,exp),actual in zip(gold.items(),pred):
        ok=bool(format_ok and norm(actual)==norm(exp or 'NA'))
        detail.append(dict(field=field,expected=exp,predicted=actual,ok=ok))
    return {'format_ok':int(bool(format_ok)), 'correct':sum(x['ok'] for x in detail),'fields':len(gold),'details':detail}

def main():
    details=[]
    groups={}
    for path in map(Path,sys.argv[1:]):
        case,version=path.stem.split('-',1)
        metrics=Counter()
        for line in path.read_text(encoding='utf8').splitlines():
            x=json.loads(line); gold=x['gold_not_sent_to_model']; key=x['id']
            metrics['attempted']+=1
            if x['status']!='generated':
                metrics['inference_error']+=1
                metrics['fields']+=len(gold) if case=='sales' else 0
                continue
            metrics['generated']+=1
            part=(qa if case=='qa' else sales)(gold,x['output'] or '')
            strata=key.split('-')[-1][0] if case=='qa' else 'fields'
            metrics['unknown_samples' if strata=='N' else 'other_samples']+=1
            for k,v in part.items():
                if isinstance(v,int): metrics[k]+=v
            for row in part['details']:
                state=row['expected']; rowok=row.get('ok',row.get('value_ok'))
                if case=='sales':
                    state=state if state in ('UNRESOLVED','CONFLICT') else ('missing' if state is None else 'present')
                    metrics['state_'+state+'_n']+=1
                    metrics['state_'+state+'_ok']+=int(rowok)
                details.append([case,version,key,x['finish_reason'],part['format_ok'],row['field'],json.dumps(row['expected'],ensure_ascii=False),row.get('predicted',row.get('value')),row.get('citation',''),int(rowok),row.get('citation_ok','')])
        groups[path.stem]=dict(metrics)
    with Path('evaluation/model-field-scores.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(['case','version','id','finish_reason','format_ok','field','gold','raw_prediction','raw_citation','value_ok','citation_ok']); w.writerows(details)
    Path('evaluation/model-summary.json').write_text(json.dumps(groups,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(groups,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
