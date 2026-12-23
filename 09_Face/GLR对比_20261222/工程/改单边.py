"""副本实验：脸朝正前方时，笑和撇的读数只约束左右两边的总量，左右差听点的；转头低头时退回原来的做法。正式 live.js 不动。
改单边.py 输出.js 总量权重 转动代价 左右差放大 正脸范围起 止 平滑秒 持续秒"""
import sys;from pathlib import Path
H=Path(__file__).resolve().parent;s=(H.parents[1]/'工程/live.js').read_text()
def rep(a,b):
    global s;assert s.count(a)==1,(s.count(a),a[:60]);s=s.replace(a,b)
C,R,G,A,B,TAU,HOLD=(sys.argv[2:]+['60','40','2','5','12','.2','.3'][len(sys.argv)-2:])[:7]
rep("const l=COST[j]||.6;","const o=TWIN[a],f=info.face||0;if(o!=null&&f>0){const k=%s*Math.min(1,c/20)*f,h=c*(1-f);g+=k*(p+(prior[MOUTH[o]]||[0,0])[1]-x[o])-c*f*p;const v=clip((g-(COST[j]||.6))/(GRAM[a][a]+k+h+RIDGE),0,1.25);move=Math.max(move,Math.abs(v-x[a]));x[a]=v;continue}const l=COST[j]||.6;"%C)
rep("let last=new Array(NV).fill(0);","const TWIN={0:1,1:0,2:3,3:2};let last=new Array(NV).fill(0);")
rep("const v=g/(GRAM[a][a]+.6);","const v=g/(GRAM[a][a]+(a===NM+4?.6+%s*(info.face||0):.6));"%R)
rep("e=d*step(n*doubt,2*n*doubt,Math.abs(d));","e=d*step(n*doubt,2*n*doubt,Math.abs(d))*(k[0]==='嘴'?1+(%s-1)*(info.face||0):1);"%G)
# 左右差要同一个方向持续一小会儿才算，再慢慢跟过去
rep("x[a]=Math.max(0,m+e/2);x[c]=Math.max(0,m-e/2)","const z=k[0]==='嘴'?ema('差'+k,Math.max(0,hold('正'+k,e,%s))-Math.max(0,hold('负'+k,-e,%s)),%s):e;x[a]=Math.max(0,m+z/2);x[c]=Math.max(0,m-z/2)"%(HOLD,HOLD,TAU))
rep("const q0=actions(","info.face=1-step(%s,%s,Math.hypot(a[0],.8*a[1]));const q0=actions("%(A,B))
Path(sys.argv[1]).write_text(s)
