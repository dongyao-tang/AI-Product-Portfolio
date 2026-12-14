"""Offline deterministic comparison. No LLM, CRM, network, or API key."""
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import csv
import json
import re

ROOT = Path(__file__).resolve().parent
FIELDS = ('budget_cny', 'next_milestone', 'intent', 'customer_status')
ANCHOR = date(2026, 9, 17)
CONFLICT = 'CONFLICT'
UNKNOWN = 'UNRESOLVED'
NUMBER = r'[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?'
MONEY = rf'(?P<prefix>人民币|¥|￥)?\s*(?P<number>{NUMBER})\s*(?P<unit>万元|万|[wW]|元)?'
MONEY_UNIT = rf'(?P<prefix>人民币|¥|￥)?\s*(?P<number>{NUMBER})\s*(?P<unit>万元|万|[wW]|元)(?![A-Za-z])'
DATE = re.compile(r'(?<!\d)(20\d{2})(?:[-/年])(\d{1,2})(?:[-/月])(\d{1,2})日?(?!\d)')
QUARTER = re.compile(r'(?:(20\d{2})年?)?Q([1-4])(?!\d)')
CLAUSE = re.compile(r'[。；！？\n]')
BUDGET = re.compile(r'预算\s*(?:金额|约|为|就是|大约|像是|是|约为)?\s*[:：]?\s*')
INTENT = {'有明确采购意向':'positive', '准备下单':'positive', '暂不采购':'negative',
          '不愿本季采购':'negative', '不推进':'negative', '先看看':'neutral',
          '暂未表态':'neutral', '内部先评估':'neutral', '比一比':'neutral', '不确定是否推进':'neutral'}
STATUS = {'初步接触':'new', '评估中':'evaluating', '试点中':'pilot', '搁置':'on_hold', '已关闭':'closed'}


def collapse(items):
    values = list(dict.fromkeys(items))
    if len(values) > 1:
        return CONFLICT
    return values[0] if values else ''


def normalize_cny(match):
    n = Decimal(match['number'].replace(',', ''))
    if match['unit'] in ('万元', '万', 'w', 'W'):
        n *= 10000
    return format(n.normalize(), 'f')


def budget_v1(note):
    """First tagged amount anywhere; naive baseline treats w/W as unrecognized multiplier."""
    naive = re.compile(rf'[¥￥]\s*(?P<n>{NUMBER})|(?P<m>{NUMBER})\s*(?P<u>万元|万|元|[wW])')
    m = naive.search(note)
    if not m:
        return ''
    n = Decimal((m['n'] or m['m']).replace(',', ''))
    if m['u'] in ('万', '万元'):
        n *= 10000
    return format(n.normalize(), 'f')


def budget_v2(note):
    """Restrict to budget context; preserve uncertainty and distinct repeated candidates."""
    candidates = []
    for clause in CLAUSE.split(note):
        markers = list(BUDGET.finditer(clause))
        for i, marker in enumerate(markers):
            end = markers[i + 1].start() if i + 1 < len(markers) else len(clause)
            rest = clause[marker.end():end]
            # Only inspect the immediate content after the budget tag; never
            # absorb the quotation, a future date, or arbitrary trailing numbers.
            if re.match(rf'(?:美元|USD|\$|负数|[-−])\s*{NUMBER}', rest):
                candidates.append(UNKNOWN)
                continue
            if re.match(rf'{NUMBER}\s*(?:到|至|[-~～—])\s*{NUMBER}\s*(?:万元|万|元|[wW])', rest):
                candidates.append(UNKNOWN)
                continue
            first = re.match(MONEY, rest)
            if not first or not (first['prefix'] or first['unit']):
                continue
            candidates.append(normalize_cny(first))
            other = re.match(rf'[，,\s]*(?:或|还是|或者)\s*{MONEY}', rest[first.end():])
            if other and (other['prefix'] or other['unit']):
                candidates.append(normalize_cny(other))
    return collapse(candidates)


def iso(y, m, d):
    try:
        dt = date(int(y), int(m), int(d))
    except ValueError:
        return UNKNOWN
    return dt.isoformat() if dt >= ANCHOR else ''


def next_milestone(note):
    full_dates = list(DATE.finditer(note))
    absolute = [v for m in full_dates if (v := iso(*m.groups()))]
    if absolute:
        if len(set(absolute)) > 1:
            if re.search(r'同一场|尚未定|冲突', note):
                return CONFLICT
            if re.search(r'改到|改为', note):
                return absolute[-1]
            if UNKNOWN in absolute:
                return UNKNOWN
            return min(absolute)
        return absolute[0]
    q = QUARTER.search(note)
    if q:
        return f'{q[1] or ANCHOR.year}-Q{q[2]}'
    for phrase, days in (('两天后', 2), ('明天', 1)):
        if phrase in note:
            return (ANCHOR + timedelta(days=days)).isoformat()
    if '今天先' in note:
        return ANCHOR.isoformat()
    if '下周' in note:
        y, w, _ = (ANCHOR + timedelta(days=7)).isocalendar()
        return f'{y}-W{w:02d}'
    if re.search('下个?月', note):
        y, m = (ANCHOR.year + 1, 1) if ANCHOR.month == 12 else (ANCHOR.year, ANCHOR.month + 1)
        return f'{y}-{m:02d}'
    return ''


def infer(note, version):
    return dict(
        budget_cny=(budget_v1 if version == 'v1' else budget_v2)(note),
        next_milestone=next_milestone(note),
        intent=collapse([canonical for phrase, canonical in INTENT.items() if phrase in note]),
        customer_status=collapse([canonical for phrase, canonical in STATUS.items()
                                  if re.search(rf'采购状态：{phrase}|阶段已转{phrase[:2]}', note)])
    )


def bucket(expected):
    return {'': 'missing', CONFLICT: 'conflict', UNKNOWN: 'unresolved'}.get(expected, 'value')


def root_cause(field, expected, predicted, note):
    if not predicted:
        return '漏提取/弃答'
    if not expected:
        return '缺失字段被填充'
    if expected == CONFLICT:
        return '冲突被掩盖'
    if predicted == CONFLICT:
        return '误报冲突或覆盖关系未识别'
    if expected == UNKNOWN:
        return '无效/超边界输入被填充'
    if field == 'budget_cny' and '报价' in note:
        return '业务实体混淆：报价/预算'
    if field == 'budget_cny' and re.search(r'\d\s*[wW]', note):
        return '单位倍率错误'
    return '值/标签不一致'


def run():
    with (ROOT / 'annotated-notes.psv').open(encoding='utf-8', newline='') as f:
        cases = list(csv.DictReader(f, delimiter='|'))
    assert len(cases) == len({r['case_id'] for r in cases}) == 50
    by_version = {}
    evidence = ROOT / 'evidence'
    evidence.mkdir(exist_ok=True)
    with (evidence / 'offline-field-scores.csv').open('w', encoding='utf-8-sig', newline='') as f_score, \
            (evidence / 'offline-outputs.jsonl').open('w', encoding='utf-8', newline='') as f_raw:
        writer = csv.writer(f_score)
        writer.writerow(['version','case_id','field','gold_state','expected','predicted','ok','root_cause','slice','note'])
        for v in ('v1','v2'):
            counters = Counter()
            for case in cases:
                output = infer(case['note'], v)
                f_raw.write(json.dumps({
                    'engine':'python stdlib rules', 'model_version':None, 'prompt_version':None,
                    'ruleset':v, 'case_id':case['case_id'], 'anchor_date':ANCHOR.isoformat(),
                    'input':case['note'], 'output':output
                }, ensure_ascii=False) + '\n')
                for field in FIELDS:
                    expected, predicted = case[field], output[field]
                    b = bucket(expected)
                    keys = ['all', f'field:{field}', f'state:{b}']
                    for key in keys:
                        counters[key, 'total'] += 1
                        counters[key, 'correct'] += int(expected == predicted)
                    writer.writerow([v, case['case_id'], field, b, expected, predicted, int(expected == predicted),
                                     '' if expected == predicted else root_cause(field, expected, predicted, case['note']),
                                     case['slice'], case['note']])
            by_version[v] = {key: {'correct': counters[key,'correct'], 'total': counters[key,'total']}
                             for key, _ in counters if _ == 'total'}
    payload = {'engine': 'Python standard library, deterministic regex/rules; no model or prompt', 'cases': len(cases),
               'dataset_type': 'synthetic, same development set for both rounds', 'results': by_version}
    (evidence / 'offline-summary.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    run()
