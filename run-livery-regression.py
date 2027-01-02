"""Run host and editor review tests in a fresh configuration. Blender required for handoff test."""
import os, subprocess, sys, tempfile, pathlib
root=pathlib.Path(__file__).resolve().parent
editor=root/'livery-creator';(root/'review').mkdir(exist_ok=True)
npm='npm.cmd' if os.name=='nt' else 'npm'
subprocess.run([sys.executable,'-m','unittest','discover','-s','tests'],cwd=root,check=True)
subprocess.run([npm,'test'],cwd=editor,check=True)
with tempfile.TemporaryDirectory(prefix='livery-review-') as folder:
    env=dict(os.environ,CARMAKER_CONFIG=str(pathlib.Path(folder)/'config'),MM_PROJECTS=str(pathlib.Path(folder)/'projects'))
    proc=subprocess.Popen([sys.executable,'car-mod-maker.py','--no-window'],cwd=root,env=env,stdout=subprocess.PIPE,text=True)
    try:
        line=proc.stdout.readline()
        if 'http://' not in line:
            raise RuntimeError('Could not start Mod Maker: '+line)
        env['MM_URL']=line.split('http://',1)[1].strip().split()[0]
        env['MM_URL']='http://'+env['MM_URL']
        for script in ('v03-integrated.mjs','v03-touch.mjs','v03-handoff.mjs'):
            subprocess.run(['node','tests/'+script],cwd=editor,env=env,check=True)
    finally:
        proc.terminate()
        proc.wait(timeout=15)
