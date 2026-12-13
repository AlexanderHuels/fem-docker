#!/usr/bin/env python3
"""Run the local FEM Docker smoke matrix; no external Python packages needed."""
import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
REPO = HOME / 'fem-docker'
QA = HOME / 'fem-runs/upstream/OpenCourant'
SOURCE = QA / 'qa-tests/miniqa/SMOKE_TEST/data'
COMMIT = 'cb760c206e346eff12161a2268b134ef9d48a4ef'
IMAGES = {
    'calculix': 'ale10tech/calculix-core:ccx2.23-spoolesmt-ubuntu24.04',
    'openradioss': 'ale10tech/openradioss-core:ubuntu24.04',
    'opencourant': 'ale10tech/opencourant-core:latest-20261011',
}
CONFIGS = [(1,1),(2,1),(4,1),(8,1),(1,2),(1,4),(1,8),(2,2),(2,4),(4,2)]
REF = [0.019960, 1.1910e-6, 0.0, 4.3760e-3, 1.2400e-3, 1.1970e-4, 5.7370e-3, 0.0]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(cmd, cwd, log, env=None):
    with log.open('wb') as f:
        p = subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, env=env)
    if p.returncode:
        raise RuntimeError(f'Exit {p.returncode}: {log}')
    return log.read_text(errors='replace')


def ccx_check(text):
    sections = {}
    current = None
    for line in text.splitlines():
        match = re.match(r'\s*(displacements|forces|stresses|strains)\s*\(', line)
        if match:
            current = match[1]
            sections[current] = []
        elif current and re.match(r'\s*\d+\s+[-+\d.]', line):
            sections[current].append([float(x) for x in line.split()])
    u, f, s, e = (sections[x] for x in ('displacements','forces','stresses','strains'))
    require({int(r[0]) for r in u} == {2,3,6,7} and len(u)==4, 'Missing displacement nodes')
    require({int(r[0]) for r in f} == {1,4,5,8} and len(f)==4, 'Missing reaction nodes')
    require(all(len(r)==8 and r[0]==1 for r in s+e), 'Unexpected integration point output')
    for arr in (s,e):
        require(len(arr)==8 and {int(r[1]) for r in arr}==set(range(1,9)), 'Missing Gauss points')
    def close(x,y,a=1e-10):
        return math.isclose(x,y,rel_tol=1e-4,abs_tol=a)
    ux=100/210000
    for row in u:
        _,x,y,z=row
        require(close(x,ux) and close(y,-.3*ux if row[0] in (3,7) else 0) and close(z,-.3*ux if row[0] in (6,7) else 0), 'Displacement mismatch')
    require(close(sum(r[1] for r in f),-100) and all(close(r[1],-25) and all(close(x,0) for x in r[2:]) for r in f), 'Reaction mismatch')
    for row in s:
        require(close(row[2],100) and all(close(x,0,1e-8) for x in row[3:]), 'Stress mismatch')
    for row in e:
        require(all(close(x,y) for x,y in zip(row[2:],[ux,-.3*ux,-.3*ux,0,0,0])), 'Strain mismatch')
    return {'ux_mm':u[0][1],'sxx_mpa':s[0][2],'reaction_x_n':sum(r[1] for r in f)}


def explicit_check(text):
    rows = [line.split() for line in text.splitlines() if re.match(r'^\s*16750\s+',line)]
    require(bool(rows), 'Reference cycle 16750 absent; review time-aligned results')
    r=rows[-1]
    require(len(r)>=11 and r[4]=='65', 'Reference critical element differs')
    actual=[float(r[i].rstrip('%')) for i in (1,2,5,6,7,8,9,10)]
    for idx,(a,b) in enumerate(zip(actual,REF)):
        # 0.1% relative tolerance for nonzero quantities; absolute tolerances for error and mass error.
        tol={2:0.1,7:1e-6}.get(idx,1e-12)
        require(math.isclose(a,b,rel_tol=1e-3,abs_tol=tol),f'TWISBEAM reference field {idx}: {a} != {b}')
    return dict(zip(('time','dt','energy_error_pct','internal_energy','kinetic_translation','kinetic_rotation','external_work','mass_error'),actual))


def convert(solver,work):
    import os
    commands=('anim_to_vtk','th_to_csv') if solver=='opencourant' else ('anim_to_vtk_linux64_gf','th_to_csv_linux64_gf')
    prefix=['docker','run','--rm','--user',f'{os.getuid()}:{os.getgid()}','-v',f'{work}:/work','-w','/work',IMAGES[solver]]
    anim=sorted(p for p in work.glob('TWISBEAMA*') if re.fullmatch(r'TWISBEAMA\d+',p.name))
    require(len(anim)>=3,'Expected at least 3 animation files')
    for p in anim:
        out=work/(p.name+'.vtk')
        with out.open('wb') as f, (work/(p.name+'.convert.log')).open('wb') as err:
            subprocess.run(prefix+[commands[0],p.name],stdout=f,stderr=err,check=True)
        require(out.read_bytes()[:64].lstrip().lower().startswith(b'# vtk datafile'),f'Invalid VTK header: {out}')
    require((work/'TWISBEAMT01').is_file(),'Missing time history')
    stdout=work/'time-history.stdout'
    with stdout.open('wb') as f, (work/'th-convert.log').open('wb') as err:
        subprocess.run(prefix+[commands[1],'TWISBEAMT01'],stdout=f,stderr=err,check=True)
    # Some builds write a CSV file; others emit CSV to stdout.
    candidates=sorted(work.glob('*.csv'))+[stdout]
    for p in candidates:
        lines=p.read_text(errors='replace').splitlines()
        for sep in (',',';','\t'):
            rows=list(csv.reader(lines,delimiter=sep))
            for i,row in enumerate(rows[:-1]):
                if len(row)<2 or len(rows[i+1])!=len(row): continue
                try:
                    vals=[float(v.strip()) for v in rows[i+1]]
                    if not all(math.isfinite(v) for v in vals): continue
                    if not any(re.search('[A-Za-z]',v) for v in row): continue
                except ValueError:
                    continue
                if p==stdout:
                    p=work/'time-history.csv'; shutil.copyfile(stdout,p)
                return {'vtk_files':len(anim),'csv':p.name,'check':'VTK header and CSV header/numeric row only'}
    raise ValueError('No recognizable CSV output; inspect time-history.stdout and th-convert.log')


def main():
    import os
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--solver',choices=['all',*IMAGES],default='all')
    parser.add_argument('--quick',action='store_true',help='Only 1/2/4-thread SMP, 2-rank MPI and 2x2 hybrid')
    args=parser.parse_args()
    root=HOME/'fem-runs/verification'; root.mkdir(parents=True,exist_ok=True)
    batch=Path(tempfile.mkdtemp(prefix='matrix-',dir=root)); print(f'Run directory: {batch}',flush=True)
    cpus=len(os.sched_getaffinity(0)); results=[]
    solvers=list(IMAGES) if args.solver=='all' else [args.solver]
    if any(s!='calculix' for s in solvers):
        require(subprocess.check_output(['git','-C',str(QA),'rev-parse','HEAD'],text=True).strip()==COMMIT,'Unexpected QA source commit')
    metadata={'logical_cpus':cpus,'qa_commit':COMMIT,'results':results,'images':{}}
    for solver in solvers:
        metadata['images'][solver]=json.loads(subprocess.check_output(['docker','image','inspect',IMAGES[solver],'--format','{{json .Id}}'],text=True))
        configs=[(1,1),(2,1),(4,1),(8,1)] if solver=='calculix' else CONFIGS
        for nt,np in configs:
            if args.quick and (nt*np>4 or (nt,np)==(1,4)): continue
            if nt*np>cpus:
                results.append(dict(solver=solver,threads=nt,ranks=np,status='SKIP_CPU')); continue
            work=batch/f'{solver}-t{nt}-p{np}'; work.mkdir()
            row=dict(solver=solver,threads=nt,ranks=np,directory=str(work),execution='NOT_RUN',numeric='NOT_RUN',postprocessing='NOT_RUN')
            results.append(row)
            try:
                env=os.environ.copy(); env['OMP_NUM_THREADS']=str(nt)
                if solver=='calculix':
                    shutil.copyfile(REPO/'tests/calculix/cube/cube.inp',work/'cube.inp')
                    env['CCX_IMAGE']=IMAGES[solver]
                    log=run(['bash',str(REPO/'scripts/run_ccx.sh'),'cube'],work,work/'solver.log',env)
                    require('Job finished' in log,'Missing Job finished')
                    row['execution']='PASS'
                    row['values']=ccx_check((work/'cube.dat').read_text()); row['numeric']='PASS'
                    row['parallel_evidence']=[x.strip() for x in log.splitlines() if 'cpu(s)' in x]
                    row['parallel_request_reported']=bool(re.search(rf'Using up to {nt} cpu\(s\) for spooles',log,re.I))
                else:
                    shutil.copytree(SOURCE,work,dirs_exist_ok=True)
                    env['OPENCOURANT_IMAGE' if solver=='opencourant' else 'OPENRADIOSS_IMAGE']=IMAGES[solver]
                    log=run(['bash',str(REPO/'scripts/run_explicit.sh'),solver,'TWISBEAM',str(nt),str(np)],work,work/'solver.log',env)
                    listing=(work/'TWISBEAM_0001.out').read_text(errors='replace')
                    require('NORMAL TERMINATION' in listing,'Missing normal termination')
                    row['execution']='PASS'
                    row['values']=explicit_check(listing); row['numeric']='PASS'
                    row['parallel_evidence']=[x.strip() for x in log.splitlines() if re.search(r'thread|process|spmd|hmpp',x,re.I)][:40]
                    row['parallel_request_reported']='REVIEW_LOG'
                    if (nt,np)==(1,1):
                        row['converter']=convert(solver,work); row['postprocessing']='FORMAT_SMOKE_PASS'
                row['status']='PASS_NUMERIC' # parallel and converter content still limited as described
            except (OSError,ValueError,RuntimeError,KeyError,IndexError,subprocess.CalledProcessError) as exc:
                row['status']='REVIEW_OR_FAIL'; row['error']=str(exc)
            print(f'{solver:12} T={nt} P={np} {row["status"]} {row.get("error", "")}',flush=True)
            (batch/'summary.json').write_text(json.dumps(metadata,indent=2)+'\n')
    (batch/'summary.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(f'Summary: {batch}/summary.json',flush=True)
    return int(any(r['status']=='REVIEW_OR_FAIL' for r in results))

if __name__=='__main__':
    sys.exit(main())
