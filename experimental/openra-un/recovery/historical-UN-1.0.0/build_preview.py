#!/usr/bin/env python3
"""Build a separate runnable AppImage extraction from the user's existing files."""
import argparse, pathlib, shutil, tempfile, subprocess, zipfile, sys
from install_un import generate
P=pathlib.Path
def archive_into(z, root, prefix):
    root=root.resolve()
    with zipfile.ZipFile(z) as f:
        for i in f.infolist():
            if not i.filename.startswith(prefix): continue
            rel=P(i.filename[len(prefix):])
            if rel.is_absolute() or '..' in rel.parts: raise ValueError('Unsafe archive entry')
            dst=(root/rel).resolve()
            if root!=dst and root not in dst.parents:raise ValueError('Unsafe archive target')
            if i.is_dir():dst.mkdir(parents=True,exist_ok=True);continue
            dst.parent.mkdir(parents=True,exist_ok=True)
            with f.open(i) as a,dst.open('wb') as b:shutil.copyfileobj(a,b)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('appimage',type=P);p.add_argument('output',type=P)
    g=p.add_mutually_exclusive_group();g.add_argument('--latest',type=P,help='Full Dec 18 zip containing ca/');g.add_argument('--rules',type=P,help='Rules-only archive; Nov 22 has a known missing weapon on this engine')
    a=p.parse_args(); dst=a.output.resolve(); src=a.appimage.resolve()
    if dst.exists():p.error('Output already exists; use a new folder')
    if not src.is_file():p.error('AppImage not found')
    dst.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='un-build-',dir=dst.parent) as folder:
        temp=P(folder); app=temp/'original.AppImage';shutil.copy2(src,app);app.chmod(app.stat().st_mode|0o100)
        subprocess.run([str(app),'--appimage-extract'],cwd=temp,check=True,stdout=subprocess.DEVNULL)
        tree=temp/'squashfs-root';engine=tree/'usr/lib/openra';mod=engine/'mods/ca'
        if not (mod/'mod.yaml').is_file():raise RuntimeError('CA mod not found')
        if a.latest:
            # archive is user's own mod; replace only the temporary extraction.
            new=temp/'latest-ca';new.mkdir();archive_into(a.latest,new,'ca/')
            if not (new/'mod.yaml').is_file():raise RuntimeError('Archive does not contain ca/mod.yaml')
            shutil.rmtree(mod);shutil.move(str(new),str(mod))
        if a.rules:archive_into(a.rules,mod/'rules','rules/')
        import json
        inventory=generate(mod)
        (mod/'UN-implementation.json').write_text(json.dumps(inventory,indent=2))
        check=P(__file__).resolve().parent/'tests'/'test_generated.py'
        if check.is_file():subprocess.run([sys.executable,str(check),str(mod)],check=True)
        sample=mod/'maps/frostblight-5v5.oramap'
        if not sample.exists():sample=next((mod/'maps').glob('*.oramap'),None)
        if sample is None:raise RuntimeError('No skirmish map for verification')
        result=subprocess.run([str(engine/'OpenRA.Utility'),'ca','--check-yaml',str(sample)],cwd=engine,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (tree/'UN-validation.log').write_text(result.stdout)
        if result.returncode or 'Error:' in result.stdout:
            print(result.stdout,file=sys.stderr);raise RuntimeError('Rules check failed; original files remain unchanged')
        tree.rename(dst)
    print('Built:',dst)
    print('Launch:',dst/'AppRun')
    print('Validation:',dst/'UN-validation.log')
if __name__=='__main__':main()
