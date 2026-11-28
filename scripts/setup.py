#!/usr/bin/env python3
"""经用户明确授权，安装紫微斗数计算依赖并进行真实排盘自检。"""
import argparse, json, os, pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNTIME = pathlib.Path(os.environ.get('ZIWEI_WORKBUDDY_RUNTIME', str(pathlib.Path.home()/'.workbuddy'/'ziwei-renhuai-runtime')))
UPSTREAM = RUNTIME/'upstream'
COMMIT = 'ff9a1470ebe652e57b9d690f5d01db9a04f47aae'
REPOSITORY = 'https://github.com/Renhuai123/ziwei-doushu.git'

def cmd(args, cwd=None, timeout=300, input_text=None):
    resolved = [shutil.which(args[0]) or args[0], *args[1:]]
    use_shell = os.name == 'nt' and str(resolved[0]).lower().endswith(('.cmd', '.bat'))
    command = subprocess.list2cmdline(resolved) if use_shell else resolved
    p = subprocess.run(command, cwd=cwd, input=input_text, text=True, capture_output=True, timeout=timeout,
                       check=False, encoding='utf-8', errors='replace', shell=use_shell)
    if p.returncode:
        raise RuntimeError(f'{args[0]} 失败（退出码 {p.returncode}）：{(p.stderr or p.stdout)[-700:]}')
    return p.stdout.strip()

def status():
    node = shutil.which('node'); npm = shutil.which('npm'); git = shutil.which('git')
    sha = ''
    if git and (UPSTREAM/'.git').is_dir():
        try: sha=cmd([git,'rev-parse','HEAD'],cwd=UPSTREAM)
        except Exception: pass
    ready = (sha == COMMIT and (UPSTREAM/'node_modules'/'.bin'/'tsx').exists() and (UPSTREAM/'.workbuddy_bridge.ts').exists() and (UPSTREAM/'lib/ziwei/workbuddy-patterns.ts').exists() and (UPSTREAM/'.aibot_verified.sha').exists() and (UPSTREAM/'.aibot_verified.sha').read_text().strip() == COMMIT)
    if os.name == 'nt' and sha == COMMIT:
        ready = ready or ((UPSTREAM/'node_modules'/'.bin'/'tsx.cmd').exists() and (UPSTREAM/'.workbuddy_bridge.ts').exists() and (UPSTREAM/'lib/ziwei/workbuddy-patterns.ts').exists() and (UPSTREAM/'.aibot_verified.sha').exists() and (UPSTREAM/'.aibot_verified.sha').read_text().strip() == COMMIT)
    return dict(ready=bool(ready),node=bool(node),npm=bool(npm),git=bool(git),expected_commit=COMMIT,installed_commit=sha or None,runtime=str(RUNTIME),network_only_during_explicit_install=True)

def install():
    for item in ('git','node','npm'):
        if not shutil.which(item): raise RuntimeError(f'需要安装 {item}（Node.js 建议 20+）；不修改系统环境。')
    RUNTIME.mkdir(parents=True, exist_ok=True)
    # 使用唯一固定 SHA；不下载未经确认的 master 最新代码。
    if UPSTREAM.is_dir() and status()['installed_commit'] == COMMIT:
        pass
    else:
        if UPSTREAM.exists(): raise RuntimeError('存在不匹配的旧引擎目录，请先备份或另设 ZIWEI_WORKBUDDY_RUNTIME；不会自动覆盖。')
        work=pathlib.Path(tempfile.mkdtemp(prefix='upstream-',dir=RUNTIME))
        try:
            cmd(['git','init','-q',str(work)],timeout=40)
            cmd(['git','remote','add','origin',REPOSITORY],cwd=work,timeout=40)
            cmd(['git','fetch','--depth=1','origin',COMMIT],cwd=work,timeout=240)
            cmd(['git','checkout','--detach','-q','FETCH_HEAD'],cwd=work,timeout=40)
            sha=cmd(['git','rev-parse','HEAD'],cwd=work)
            if sha!=COMMIT: raise RuntimeError('Git commit 校验失败，拒绝安装')
            work.rename(UPSTREAM)
        finally:
            if work.exists(): shutil.rmtree(work,ignore_errors=True)
    # Node 运行库来自仓库自己的 package-lock.json；锁定可复现依赖，禁用 npm 生命周期脚本。
    if not (UPSTREAM/'node_modules'/'.bin'/'tsx').exists() and not (UPSTREAM/'node_modules'/'.bin'/'tsx.cmd').exists():
        cmd(['npm','ci','--ignore-scripts','--no-audit','--no-fund'],cwd=UPSTREAM,timeout=800)
    original=UPSTREAM/'lib/ziwei/patterns.ts'
    patched=UPSTREAM/'lib/ziwei/workbuddy-patterns.ts'
    # 唯一兼容性适配：Next.js server-only 指令在纯 Node CLI 中无意义，移除这条守卫导入；其余算法不修改。
    contents=original.read_text(encoding='utf-8')
    if "import 'server-only';" not in contents: raise RuntimeError('上游 patterns.ts 已改变，停止兼容性补丁并要求复核')
    patched.write_text(contents.replace("import 'server-only';",'// WorkBuddy CLI adapter: removed Next.js server-only guard',1),encoding='utf-8')
    shutil.copyfile(ROOT/'scripts/bridge.ts', UPSTREAM/'.workbuddy_bridge.ts')
    # 真正执行源仓库回归 + 桥接端到端冒烟，不以‘npm 安装成功’等同于可用。
    cmd(['npm','test'],cwd=UPSTREAM,timeout=400)
    profile=json.dumps({'action':'chart','birth':{'year':1990,'month':6,'day':15,'clockHour':8,'clockMinute':30,'gender':'male','calendar':'solar'},'year':2026},ensure_ascii=False)
    tsx=UPSTREAM/'node_modules'/'.bin'/('tsx.cmd' if os.name=='nt' else 'tsx')
    smoke_text=cmd([str(tsx),str(UPSTREAM/'.workbuddy_bridge.ts')],cwd=UPSTREAM,timeout=150,input_text=profile)
    result=json.loads(smoke_text)
    if len(result.get('chart',{}).get('palaces',[]))!=12: raise RuntimeError('真实排盘自检未返回完整十二宫')
    (UPSTREAM/'.aibot_verified.sha').write_text(COMMIT,encoding='utf-8')
    if not status()['ready']: raise RuntimeError('安装后自检未通过，请检查 Node 依赖')
    return status()

if __name__=='__main__':
    a=argparse.ArgumentParser(description='紫微斗数计算环境')
    a.add_argument('--check',action='store_true');a.add_argument('--install',action='store_true')
    opts=a.parse_args()
    try:
        if opts.install: print(json.dumps(install(),ensure_ascii=False,indent=2))
        else: print(json.dumps(status(),ensure_ascii=False,indent=2))
    except Exception as exc:
        print(json.dumps({'ready':False,'error':str(exc)},ensure_ascii=False),file=sys.stderr)
        raise SystemExit(2)
