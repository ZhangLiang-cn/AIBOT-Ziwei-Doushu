#!/usr/bin/env python3
"""紫微斗数 WorkBuddy 执行入口：标准输入接收资料，标准输出返回实际命盘，不创建测算文档。"""
import argparse, datetime as dt, json, os, re, subprocess, sys
from setup import UPSTREAM, status

def parse_date(x):
    if isinstance(x,(list,tuple)) and len(x)==3:
        y,m,d=map(int,x)
    else:
        m0=re.search(r'(\d{4})\D+(\d{1,2})\D+(\d{1,2})',str(x))
        if not m0:
            raise ValueError('出生日期格式错误，请使用 YYYY-MM-DD')
        y,m,d=map(int,m0.groups())
    if not (1900<=y<=2100 and 1<=m<=12 and 1<=d<=31):
        raise ValueError('出生年月日超出支持范围')
    return y,m,d

def parse_time(value):
    if isinstance(value,dict):
        h,mi=int(value['hour']),int(value.get('minute',0))
    else:
        s=str(value or '').strip()
        m=re.search(r'(\d{1,2})\s*[:点时]\s*(\d{1,2})?',s)
        if not m:
            raise ValueError('出生时间格式错误，请使用 HH:mm，例如 08:35')
        h,mi=int(m.group(1)),int(m.group(2) or 0)
        if any(w in s for w in ('下午','傍晚','晚上')) and h<12:h+=12
        if any(w in s for w in ('上午','早上','凌晨')) and h==12:h=0
    if not (0<=h<=23 and 0<=mi<=59):
        raise ValueError('出生时间超出 24 小时制范围')
    return h,mi

def norm_birth(p):
    y,m,d=parse_date(p.get('date',(p.get('year'),p.get('month'),p.get('day'))))
    sex=str(p.get('gender','')).strip().lower()
    if sex in ('男','male','m'):sex='male'
    elif sex in ('女','female','f'):sex='female'
    else:raise ValueError('完整排盘需要选择男或女的排盘口径')
    h,mi=parse_time(p.get('time',{'hour':p.get('clockHour',-1),'minute':p.get('clockMinute',0)}))
    calendar=str(p.get('calendar','solar')).strip().lower()
    if calendar in ('农历','阴历','lunar'):calendar='lunar'
    elif calendar in ('公历','阳历','solar','gregorian'):calendar='solar'
    else:raise ValueError('历法只允许选择公历或农历')
    if calendar=='solar':dt.date(y,m,d)
    if calendar=='lunar' and not (1900<=y<=2050):
        raise ValueError('农历转换支持范围为 1900–2050 年')
    leap=p.get('leapMonth',False)
    if isinstance(leap,str):leap=leap.strip().lower() in ('true','1','yes','是','闰','闰月')
    result={'year':y,'month':m,'day':d,'gender':sex,'clockHour':h,'clockMinute':mi,'calendar':calendar,'leapMonth':bool(leap)}
    for k in ('province','city','longitude','utcOffsetMinutes'):
        if p.get(k) not in ('',None):result[k]=p[k]
    return result

def norm(raw):
    action=raw.get('action','chart')
    if action=='classics':
        q=str(raw.get('query','')).strip()
        if not q:raise ValueError('古籍查询需要关键词')
        return {'action':'classics','query':q,'limit':max(1,min(50,int(raw.get('limit',15))))}
    if action not in ('chart','heming'):
        raise ValueError('操作类型只允许 chart、heming 或 classics')
    result={'action':action,'birth':norm_birth(raw.get('birth') or {})}
    if action=='heming':
        result['partner']=norm_birth(raw.get('partner') or {})
    if 'school' in raw:result['school']=raw['school']
    if 'year' in raw:result['year']=int(raw['year'])
    return result

def process(raw):
    state=status()
    if not state['ready']:
        raise RuntimeError('紫微斗数计算依赖尚未就绪。请先在 WorkBuddy 中确认一键安装，并完成真实十二宫排盘自检。')
    profile=norm(raw)
    tsx=UPSTREAM/'node_modules'/'.bin'/('tsx.cmd' if os.name=='nt' else 'tsx')
    bridge=UPSTREAM/'.workbuddy_bridge.ts'
    command=[str(tsx),str(bridge)]
    use_shell=os.name=='nt' and str(tsx).lower().endswith(('.cmd','.bat'))
    if use_shell:
        command=subprocess.list2cmdline(command)
    result=subprocess.run(command,cwd=UPSTREAM,input=json.dumps(profile,ensure_ascii=False),
        capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=150,shell=use_shell)
    if result.returncode:
        try: detail=json.loads(result.stderr).get('error',result.stderr)
        except Exception: detail=result.stderr or result.stdout
        raise RuntimeError('紫微斗数排盘失败：'+str(detail)[-900:])
    try: obj=json.loads(result.stdout)
    except Exception as exc: raise RuntimeError('计算核心未返回有效命盘数据：'+result.stdout[-500:]) from exc
    if action_is_chart(profile):
        palaces=obj.get('chart',{}).get('palaces',[])
        if len(palaces)!=12:
            raise RuntimeError(f'命盘完整性检查失败：应有十二宫，实际返回 {len(palaces)} 宫。')
    return obj

def action_is_chart(profile):
    return profile.get('action','chart') in ('chart','heming')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description='紫微斗数当前对话排盘执行')
    ap.add_argument('--check',action='store_true',help='仅检查计算依赖，不读取出生资料')
    opts=ap.parse_args()
    try:
        if opts.check:
            print(json.dumps(status(),ensure_ascii=False))
        else:
            raw=json.load(sys.stdin)
            obj=process(raw)
            print(json.dumps({'ok':True,'data':obj},ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({'ok':False,'error':str(exc)},ensure_ascii=False))
        raise SystemExit(2)
