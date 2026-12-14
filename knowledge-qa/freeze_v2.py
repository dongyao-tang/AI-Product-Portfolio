"""Freeze V2 benchmark before model runs; does not run any evaluated system."""
import hashlib,json
from collections import Counter
from pathlib import Path
from run_eval import docs
old=[json.loads(s) for s in Path('dataset.jsonl').read_text().splitlines()]
remove={c['id'] for t,n in [('answer',7),('partial',3),('unknown',2)] for c in [x for x in old if x['stratum']==t][-n:]}
hold=[
('answer','TRAVEL','我返程后要报账，酒店订单和发票选一个就好吗？顺便确认提交时间。','住宿费用凭证|国内差旅报销期限'),
('answer','ACCESS','给同事开生产只读访问，谁拍板？她七天后还要继续用，怎么延？','生产只读权限审批人|权限延长方式'),
('answer','EXPENSE','办公室买东西准备花 350 元，标准上限和超过标准的批准人分别是什么？','办公用品费用单笔限额|办公用品超限审批人'),
('answer','SUPPORT','严重度从 P2 调整到 P1 时，两级首次响应要求各是多久？','P2 初次响应时限|P1 初次响应时限'),
('answer','ASSET','外借设备退回来，验收除了对编号还要看什么？万一发现磕伤多久要上报？','归还检查项目|损坏报告时限'),
('answer','EXPENSE','费用冲销的追溯信息和到账退款登记期限是什么？我不想把工单入口当关联号。','费用冲销关联信息|费用退款登记时限'),
('answer','SUPPORT','系统恢复后，我既要交复盘也要归档工单，前者多久、后者要哪些内容？','事故复盘提交时限|工单归档必填信息'),
('partial','ACCESS','人离岗了什么时候回收权限？如果员工休假是不是也按同一个时点回收？','权限回收触发条件|休假权限回收时点'),
('partial','ASSET','交接单填哪些内容？对方发来电子签，制度承认吗？','资产交接必填信息|电子签名是否有效'),
('partial','TRAVEL','改签要带哪份凭证？如果航司不提供，截图能替代吗？','改签费凭证|航司截图能否替代改签凭证'),
('unknown','EXPENSE','同事说夜间异地加班能报 150 元，这条制度里写的补贴定额是多少？','异地加班补贴定额'),
('unknown','SUPPORT','工单很紧急，多久必须恢复？我问的是恢复，不是首次响应。','P1 恢复时限'),
]
rows=[]
for n,c in enumerate((x for x in old if x['id'] not in remove),1):
    rows.append({**c,'id':f'KB2-D{n:02}','split':'dev','dataset_version':'KB2.0'})
for n,(level,scope,q,s) in enumerate(hold,1):
    fields=s.split('|')
    rows.append(dict(id=f'KB2-H{n:02}',split='holdout',dataset_version='KB2.0',stratum=level,scope=scope,question=q,fields=fields,gold={k:docs[scope].get(k) for k in fields}))
assert len(rows)==len({x['question'] for x in rows})==60
assert Counter((x['split'],x['stratum']) for x in rows)=={('dev','answer'):28,('dev','partial'):12,('dev','unknown'):8,('holdout','answer'):7,('holdout','partial'):3,('holdout','unknown'):2}
def save(name,data):
    p=Path(name)
    p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    return f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {name}'
hashes=[save('benchmark-v2.jsonl',rows),save('model-input-v2.jsonl',[{k:r[k] for k in ('id','split','dataset_version','question','fields')}|{'context':docs[r['scope']]} for r in rows])]
Path('benchmark-v2.sha256').write_text('\n'.join(hashes)+'\n')
