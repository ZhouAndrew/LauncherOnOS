#!/usr/bin/env python3
"""Repeatable native rule and Lua mock validation for a locally built UN wrapper."""
import argparse, pathlib, subprocess, sys, json
P=pathlib.Path
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wrapper',type=P,help='output directory created by build_preview.py')
    p.add_argument('original_zip',type=P,help='unchanged Dec 18 CA archive for AI non-regression')
    p.add_argument('--log-dir',type=P,required=True,help='new folder for fresh validation logs')
    p.add_argument('--all-maps',action='store_true',help='also run full native global/map lint; may take many minutes')
    p.add_argument('--skip-lua',action='store_true',help='explicitly skip Lua mocks if Lua5.4 shared lib unavailable')
    a=p.parse_args(); root=a.wrapper.resolve(); engine=root/'usr/lib/openra'; mod=engine/'mods/ca'
    zipfile=a.original_zip.resolve(); logs=a.log_dir.resolve(); tests=P(__file__).resolve().parent/'tests'
    if not (engine/'OpenRA.Utility').is_file() or not (mod/'rules/un.yaml').is_file() or not zipfile.is_file():
        p.error('Expected a generated wrapper and original input ZIP')
    if logs.exists():p.error('Log directory must not yet exist')
    logs.mkdir(parents=True); results=[]
    def run(name,cmd,cwd=None):
        print('Checking:',name,flush=True)
        proc=subprocess.run([str(x) for x in cmd],cwd=cwd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (logs/(name+'.log')).write_text(proc.stdout)
        success=not proc.returncode and not ('--check-yaml' in cmd and 'Error:' in proc.stdout)
        results.append({'name':name,'result':'PASS' if success else 'FAIL','exit':proc.returncode})
        print('PASS' if success else 'FAIL',name,flush=True)
        return success
    commands=[
        ('structural','test_generated.py',[mod]),
        ('strategic-gates','test_strategic_gates.py',[mod]),
        ('ai','test_ai_integration.py',[mod,zipfile]),
        ('resolved-rc3','test_resolved_rc3.py',[engine]),
        ('resolved-release','test_resolved_release.py',[engine]),
        ('resolved-naval','test_resolved_naval.py',[engine]),
    ]
    if not a.skip_lua:
        commands += [('shelter','test_shelter_runtime.py',[]),('gate-runtime','test_gate_runtime.py',[]),('support-runtime','test_support_runtime.py',[]),
                     ('airlift','test_airlift_runtime.py',[mod]),('combined','test_combined_scheduler.py',[mod]),('bot-airlift','test_bot_airlift_runtime.py',[mod]),('militia','test_militia_runtime.py',[mod])]
    else:results.append({'name':'Lua mock suite','result':'SKIPPED (user requested)'})
    good=True
    for name,script,args in commands:good=run(name,[sys.executable,tests/script,*args]) and good
    for mapname in ('frostblight-5v5','tib-split','quadramatic'):
        good=run(mapname,[engine/'OpenRA.Utility','ca','--check-yaml',mod/'maps'/f'{mapname}.oramap'],engine) and good
    if a.all_maps:good=run('global-all-maps',[engine/'OpenRA.Utility','ca','--check-yaml'],engine) and good
    report={'configuration_checks_passed':good,'live_match_verified':False,'all_maps_requested':a.all_maps,'lua_skipped':a.skip_lua,'checks':results}
    (logs/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Report:',logs/'summary.json')
    print('This validates configuration and script models, not a real match.')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
