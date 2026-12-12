"""Smoke-test a self-contained portable archive on a matching desktop host."""
import argparse
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import zipfile

from package_studio import sha
from verify_studio_archive import verify_archive


def smoke(archive, android=False):
    archive=Path(archive).resolve()
    expected=archive.with_suffix(archive.suffix+'.sha256').read_text(encoding='ascii').split()[0]
    if sha(archive)!=expected: raise ValueError('archive digest mismatch')
    manifest=verify_archive(archive)
    with tempfile.TemporaryDirectory(prefix='omega portable ') as tmp:
        root=Path(tmp)/'app'; root.mkdir()
        with zipfile.ZipFile(archive) as z: z.extractall(root)
        if android:
            subprocess.run([sys.executable,'-c',
                "from launch import verify; verify(expected='android-arm64')"],cwd=root,check=True,timeout=30)
            print('Android archive integrity verified; runtime not executed')
            return
        subprocess.run([sys.executable,str(root/'launch.py'),'--verify-only'],cwd=tmp,check=True,timeout=30)
        server=subprocess.Popen([sys.executable,'-X','utf8','-u','-c',
            "import faulthandler,runpy,sys; faulthandler.dump_traceback_later(20,repeat=True); sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')",str(root/'launch.py'),'--no-browser','--db',str(Path(tmp)/'user data'/'studio.sqlite3'),'--port','0'],
            cwd=tmp,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
        lines=queue.Queue()
        def reader():
            for line in server.stdout: lines.put(line)
        threading.Thread(target=reader,daemon=True).start()
        try:
            deadline=time.monotonic()+60; url=None
            while time.monotonic()<deadline:
                try: line=lines.get(timeout=.5)
                except queue.Empty:
                    if server.poll() is not None: break
                    continue
                print(line.encode('ascii',errors='backslashreplace').decode('ascii'),end='')
                if line.startswith('OMEGA Studio : http://127.0.0.1:'):
                    url=line.split(' : ',1)[1].strip();break
            if not url:
                while not lines.empty():
                    print(lines.get_nowait().encode('ascii',errors='backslashreplace').decode('ascii'),end='')
                raise RuntimeError('portable server did not start; exit='+str(server.poll()))
            binary=root/'target'/'release'/('cyberforge-omega.exe' if os.name=='nt' else 'cyberforge-omega')
            if subprocess.check_output([str(binary),'--version'],text=True,timeout=10).strip()!=manifest['version']:
                raise RuntimeError('native release version mismatch')
            result=json.loads(subprocess.check_output([str(binary),'stats','1','2','3'],text=True,timeout=10))
            if result['mean']!=2: raise RuntimeError('native statistics incorrect')
            for path in ('/','/workbench','/atelier'):
                with urlopen(url+path,timeout=10) as response:
                    if b'OMEGA' not in response.read(): raise RuntimeError('missing studio page')
            def api(path,body=None):
                req=Request(url+path,data=None if body is None else json.dumps(body).encode(),
                            headers={'Content-Type':'application/json','Origin':url})
                with urlopen(req,timeout=10) as response: return json.load(response)
            if api('/api/status')['version']!=manifest['version']: raise RuntimeError('server release version mismatch')
            if api('/api/live')['schema']!=1: raise RuntimeError('live endpoint invalid')
            plan=[dict(id='native',operation='matrix_product',parameters=dict(left=[[2]],right=[[3]],backend='rust'))]
            report=api('/api/plan',plan)
            if report['report']['results'][0]['status']!='ok': raise RuntimeError('native matrix bridge failed')
            # Validate the unified architecture through the packaged HTTP server, not imports.
            inventory=api('/api/omega/unified/inventory',{})
            if len(inventory['architectures'])!=5 or inventory['full_application_certified']:
                raise RuntimeError('unified inventory incorrect')
            e=api('/api/athena/evaluation/preview',dict(seed=42,rounds=1))
            evaluation=api('/api/athena/evaluation/run',dict(seed=42,rounds=1,approval_sha256=e['approval_sha256'],confirm=True))
            if evaluation['score']['passed']!=8:raise RuntimeError('scientific self-evaluation failed')
            h=dict(title='Portable numerical smoke',hypothesis='Fixed vectors have dot product 11.',
                   assumptions=['Fixed input vectors'],scope='Numerical only',
                   plan=[dict(id='d',operation='dot',parameters=dict(left=[1,2],right=[3,4]))],
                   predictions=[dict(operation_id='d',field='dot',lower=11,upper=11,unit='1',condition='Fixed vectors')])
            text=json.dumps(h)
            hpreview=api('/api/genesis/preview',dict(text=text))
            registered=api('/api/genesis/register',dict(text=text,expected_id=hpreview['id'],confirm=True))
            if not registered['registered']:raise RuntimeError('hypothesis registration failed')
            spec=dict(research=dict(hypothesis_id=hpreview['id'],evaluation=evaluation['id'],
                                    source_checks=[],max_workers=1,preference='conservative'),prediction=None)
            prepared=api('/api/omega/unified/prepare',dict(spec=spec))
            if not prepared['admissible'] or not prepared['ticket']:raise RuntimeError('unified mission not admitted')
            approval=dict(ticket=prepared['ticket'],approval_sha256=prepared['approval_sha256'],confirm=True)
            unified=api('/api/omega/unified/run',approval)
            if (unified['state']!='completed' or unified['research']['assessment']['conclusion']!='numerical_predictions_met'
                    or unified['external_language_model_called'] or unified['model_weights_changed']
                    or unified['scientific_truth_proven'] or len(unified['steps'])!=5):
                raise RuntimeError('unified portable mission failed')
            try:
                api('/api/omega/unified/run',approval)
            except HTTPError as exc:
                if exc.code!=400:raise
                exc.close()
            else:
                raise RuntimeError('unified ticket accepted twice')
            try:
                api('/api/shutdown',{})
            except HTTPError as exc:
                if exc.code!=400: raise
                exc.close()
            else:
                raise RuntimeError('shutdown without confirmation accepted')
            if api('/api/shutdown',{'confirm':True})!={'status':'stopping'}:
                raise RuntimeError('invalid shutdown response')
            if server.wait(timeout=15)!=0: raise RuntimeError('unclean shutdown')
            if not (Path(tmp)/'user data'/'studio.sqlite3').is_file(): raise RuntimeError('user database absent')
            # Corrupt one packaged file: verification must reject it.
            with (root/'studio'/'index.html').open('ab') as f: f.write(b'corrupt')
            rejected=subprocess.run([sys.executable,str(root/'launch.py'),'--verify-only'],cwd=tmp,timeout=15)
            if rejected.returncode==0: raise RuntimeError('tampered package accepted')
            print('Portable studio smoke passed')
        finally:
            if server.poll() is None:
                server.terminate()
                try: server.wait(timeout=10)
                except subprocess.TimeoutExpired: server.kill();server.wait()
            server.stdout.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('--android',action='store_true')
    a=p.parse_args();smoke(a.archive,a.android)
