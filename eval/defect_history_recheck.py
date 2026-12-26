"""Second look at defect_history.py, with the labels computed by separate code.

Adds two questions: does the result survive without bulk commits (more than ten functions changed), and does risk say
anything beyond length? For the second, each later-fixed function is compared only with unfixed ones of similar length (0.8 to 1.25).

    python eval/defect_history_recheck.py CLONES_WITH_FULL_HISTORY...
"""
import ast,re,subprocess,sys,json,statistics as st
from uda import ingest,extract,docs,score
from uda.callgraph import CallGraph
import tempfile
from pathlib import Path
FIX=re.compile(r"\b(fix(e[sd])?|bug|regression|incorrect|wrong|broken|crash|leak|race)\b",re.I)
NOT=re.compile(r"\b(typo|docs?|readme|ci|lint|flake|mypy|typing|type|test|tests|spelling|format|release|pre-commit|workflow)\b",re.I)
git=lambda r,*a:subprocess.run(["git","-C",r,*a],capture_output=True,text=True,errors="replace").stdout
def spans(src):
    try: t=ast.parse(src)
    except Exception: return []
    out=[]
    def v(b,p):
        for n in ast.iter_child_nodes(b):
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
                out.append((p+n.name,n.lineno,n.end_lineno)); v(n,p+n.name+".<locals>.")
            elif isinstance(n,ast.ClassDef): v(n,p+n.name+".")
            else: v(n,p)
    v(t,""); return out
def auc(s,pos,ks):
    p=[s[k] for k in ks if k in pos]; n=[s[k] for k in ks if k not in pos]
    return sum((a>b)+.5*(a==b) for a in p for b in n)/(len(p)*len(n)) if p and n else None
def matched(s,L,pos,ks):
    w=t=0
    for a in ks:
        if a in pos:
            for b in ks:
                if b not in pos and .8<=L[a]/L[b]<=1.25: t+=1; w+=(s[a]>s[b])+.5*(s[a]==s[b])
    return (w/t,t) if t else (None,0)
rows=[]
for R in sys.argv[1:]:
  R=str(Path(R).resolve()); repo=Path(R).name; log=[l.split("\t",1) for l in git(R,"log","--first-parent","--no-merges","--reverse","--format=%H\t%s").splitlines()]
  per=[]
  for i,(h,s) in enumerate(log):
    if i<len(log)//2 or not FIX.search(s) or NOT.search(s): continue
    hit=set(); f=None
    for ln in git(R,"diff","-U0","--no-ext-diff",h+"^",h,"--","*.py").splitlines():
        if ln.startswith("--- "): f=None if "/dev/null" in ln else ln[6:].split("\t")[0]; sp=spans(git(R,"show",f"{h}^:{f}")) if f else []
        m=re.match(r"@@ -(\d+)(?:,(\d+))? ",ln)
        if m and f:
            a=int(m[1]); c=int(m[2] or 1)
            hit|={(f.split("/")[-1],q) for q,x,y in sp if c and x<=a+c-1 and a<=y}
    per.append((i,hit))
  for fr in (.5,.7):
    cut=int(len(log)*fr)
    with tempfile.TemporaryDirectory() as d:
      git(R,"worktree","prune"); subprocess.run(["git","clone","-q","--shared","--no-checkout",R,d+"/r"]); git(d+"/r","checkout","-q","--detach",log[cut][0])
      art=ingest.load(d+"/r"); g=CallGraph(art); ds=extract.extract(art,g); docs.attach_rationale(art,ds); score.attach_reach(ds,g,art.tests); score.score(ds,g,draws=1)
      F={k:(f.file.split("/")[-1],f.qualname) for k,f in g.funcs.items()}; L={k:f.node.end_lineno-f.node.lineno+1 for k,f in g.funcs.items()}
      risk=dict.fromkeys(F,0.); cnt=dict.fromkeys(F,0)
      for x in ds:
        a=[k for k,f in g.funcs.items() if f.file==x.loc.file and f.node.lineno<=x.loc.line<=f.node.end_lineno]
        if a: k=max(a,key=lambda k:g.funcs[k].node.lineno); risk[k]=max(risk[k],x.risk["score"]); cnt[k]+=1
    ks=list(F)
    for lab,cap in (("all",10**9),("no bulk commits",10)):
      hit=set().union(*[h for i,h in per if i>cut and len(h)<=cap]) if per else set(); pos={k for k in ks if F[k] in hit}
      withd=[k for k in ks if cnt[k]]
      m,n=matched(risk,L,pos,ks)
      rows.append(dict(p=repo,fr=fr,lab=lab,n=len(ks),pos=len(pos),risk=auc(risk,pos,ks),length=auc(L,pos,ks),risk_only_with_decision=auc(risk,pos,withd),len_only_with_decision=auc(L,pos,withd),risk_len_matched=m,pairs=n))
      print({k:round(v,3) if isinstance(v,float) else v for k,v in rows[-1].items()},flush=True)
summary={}
for lab in ("all","no bulk commits"):
  r=[x for x in rows if x["lab"]==lab]; summary[lab]={k:round(st.mean(x[k] for x in r if x[k] is not None),3) for k in ("risk","length","risk_only_with_decision","len_only_with_decision","risk_len_matched")}; print(lab,summary[lab])
  by={}
  for x in r: by.setdefault(x["p"],[]).append(x["length"]-x["risk"])
  print("  length minus risk by project",{p:round(st.mean(v),3) for p,v in by.items()})
Path(__file__).with_name("results_defects_recheck.json").write_text(json.dumps({"mean":summary,"snapshots":[{k:round(v,3) if isinstance(v,float) else v for k,v in x.items()} for x in rows]},indent=1))
