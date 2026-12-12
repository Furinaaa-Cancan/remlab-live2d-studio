// All input, IK and cuff pivots use the drawing coordinates of dance.js.
const HandDrag=(()=>{
  const {atan2,cos,sin,hypot,PI}=Math;
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
  const wrap=a=>atan2(sin(a),cos(a));

  function reachable(h,x,y){
    const dx=x-h.ax,dy=y-h.ay,k=Math.min(1,h.reach/Math.max(1,hypot(dx,dy)));
    return [h.ax+dx*k,h.ay+dy*k];
  }

  // In the projection the upper arm keeps its measured length. The forearm
  // can point towards the camera. Its two limiting lengths bound an arc
  // of possible elbows on the upper arm circle (the cosine rule).
  function solve(h,wx,wy){
    const {ax,ay,upper,short,long,initial,base,q}=h;
    [wx,wy]=reachable(h,wx,wy);
    const d=hypot(wx-ax,wy-ay),bearing=atan2(wy-ay,wx-ax);
    // Near a fully folded projection acos has an infinite derivative.
    // Ease into the angular limit before the hard length cap, fading this
    // margin in from zero to preserve the captured pose exactly.
    const margin=Math.min(1,hypot(wx-base[2],wy-base[3])/64)**2;
    const ease=(v,k)=>v>=k?v:v<=-k?0:(v+k)*(v+k)/(4*k);
    const bend=(q,z)=>Math.acos(clamp((upper*upper+z*z-q*q)/(2*upper*z),-1,1));
    const near=ease(short-Math.abs(d-upper),clamp(q-short,32*margin,32));
    const far=ease(d-(long-upper),clamp(long-q,40*margin,40));
    const lo=near>0?bend(short,upper+Math.sign(d-upper)*(short-near)):0;
    const hi=far>0?bend(long,long-upper+far):PI;

    // The pole follows a fraction of the wrist's tangential displacement.
    // Stay on the branch that contains the previous elbow. In particular a
    // pass through the shoulder must not flip the arm by half a turn.
    const tangent=cos(initial)*(wy-base[3])-sin(initial)*(wx-base[2]);
    const goal=initial+atan2(.45*tangent,upper);
    const step=hypot(wx-h.pose[2],wy-h.pose[3])/90;
    let a=wrap(h.angle-bearing),min=-hi,max=hi;
    if(lo>0 && hi===PI){
      if(a<0)a+=2*PI;
      min=lo;max=2*PI-lo;
    }else if(lo>0){
      if(a<0)max=-lo;
      else min=lo;
    }
    const angle=bearing+clamp(a+clamp(wrap(goal-h.angle),-step,step),min,max);
    return [angle,[ax+upper*cos(angle),ay+upper*sin(angle),wx,wy,base[4],base[5]]];
  }

  // Blend each bone in polar coordinates, never interpolating a wrist
  // straight through its elbow or an elbow through its shoulder.
  function restore(h,end,t){
    const k=t*t*(3-2*t);
    const a=h.angle+k*wrap(atan2(end[1]-h.ay,end[0]-h.ax)-h.angle);
    const ex=h.ax+h.upper*cos(a),ey=h.ay+h.upper*sin(a);
    const [x,y,u,v]=h.released;
    const start=atan2(v-y,u-x);
    const swing=wrap(atan2(end[3]-end[1],end[2]-end[0])-start);
    const b=start+k*swing;
    const q=(1-k)*hypot(v-y,u-x)+k*hypot(end[3]-end[1],end[2]-end[0]);
    h.pose=[ex,ey,...reachable(h,ex+q*cos(b),ey+q*sin(b)),end[4],end[5]];
    // Unwind the wrist relative to the returning forearm. Independent
    // shortest arcs can send palm and sleeve in opposite directions.
    h.turn=h.releaseTurn+k*(swing-wrap(h.releaseTurn+swing));
  }

  function create({canvas,model,hit}){
    const slots=[null,null];
    let n=-1,crop,root,latest=-1;
    const reset=()=>{slots.fill(null);latest=-1};
    const holding=h=>!!h&&!h.released&&!h.fixed;
    function front(){
      if(latest<0)return -1;
      return holding(slots[latest])||!holding(slots[1-latest])?latest:1-latest;
    }
    function frame(index,view,matrix,now=performance.now()){
      if(index!==n)reset();
      n=index;crop=view;root=matrix;
      const arms=model.arms[n];
      if(latest<0)return arms;
      return arms.map((pose,s)=>{
        const h=slots[s];
        if(!h)return pose;
        if(h.released){
          const t=clamp((now-h.time)/300,0,1);
          if(t===1){
            slots[s]=null;
            latest=slots[1-s]?1-s:-1;
            return pose;
          }
          if(t>0)restore(h,pose,t);
        }
        return h.pose;
      });
    }
    function point(e){
      const r=canvas.getBoundingClientRect();
      const x=crop[0]+(e.clientX-r.left)*crop[2]/r.width-root[6];
      const y=crop[1]+(e.clientY-r.top)*crop[3]/r.height-root[7];
      const det=root[0]*root[4]-root[1]*root[3];
      const pad=(e.pointerType==='touch'?11:4)*crop[2]/(r.width*Math.sqrt(Math.abs(det)));
      return [(root[4]*x-root[3]*y)/det,(root[0]*y-root[1]*x)/det,Math.min(42,pad)];
    }
    function pick([x,y,pad]){
      const arms=model.arms[n];
      const top=latest<0?Number(arms[0][5]>=arms[1][5]):front();
      // Prefer visible ink over the other glove's enlarged touch target.
      for(const extra of [0,pad])for(const s of [top,1-top]){
        const h=slots[s];
        if(holding(h))continue;
        const [,,wx,wy,k]=h?h.pose:arms[s];
        const dx=x-wx,dy=y-wy,a=h?h.turn:0,c=cos(a),b=sin(a);
        if(hit(s,n,(c*dx+b*dy)/k,(c*dy-b*dx)/k,extra/k))return s;
        if(extra&&hypot(dx,dy)<20*k+extra)return s;
      }
      return -1;
    }
    function down(e){
      if(n<0||e.button>0)return false;
      const p=point(e),s=pick(p);
      if(s<0)return false;
      const old=slots[s],base=old?old.pose:model.arms[n][s],turn=old?old.turn:0;
      const [ax,ay]=model.anchors[s][0],[ex,ey,wx,wy]=base;
      const initial=atan2(ey-ay,ex-ax),upper=hypot(ex-ax,ey-ay),q=hypot(wx-ex,wy-ey);
      // Same working limits as the retargeted sleeves. Preserve the rare
      // source frame already outside a limit, including a mid-return grab.
      const short=Math.min(96,q),long=Math.max(365,q);
      const reach=Math.max(hypot(wx-ax,wy-ay),Math.min(593,upper+long-4));
      const forearm=atan2(wy-ey,wx-ex),palm=model.palmAngles?.[n][s]??forearm;
      const bend=wrap(palm+turn-forearm);
      latest=s;
      slots[s]={id:e.pointerId,ax,ay,initial,angle:initial,upper,short,long,q,reach,
        base,pose:base,turn,startTurn:turn,bend,palm,px:p[0],py:p[1],gx:p[0]-wx,gy:p[1]-wy};
      return true;
    }
    function owner(e){return slots.find(h=>holding(h)&&h.id===e.pointerId)}
    function move(e){
      const h=owner(e);
      if(!h)return false;
      const [x,y]=point(e);
      // Integrate on a one-unit grid along the drag, independent of event rate.
      // Draw the fractional tail immediately, then resume at the last full step.
      if(h.sample)Object.assign(h,h.sample);
      const {px,py}=h,d=hypot(x-px,y-py);
      const step=Math.max(1,d/1920); // Bound work for jumps far outside the canvas.
      const count=Math.floor(d/step);
      for(let i=1;i<=count;i++){
        const k=i*step/d;
        advance(h,px+(x-px)*k,py+(y-py)*k);
      }
      h.sample={px:h.px,py:h.py,pose:h.pose,turn:h.turn,angle:h.angle};
      if(d>count*step+1e-7)advance(h,x,y);
      return true;
    }
    function advance(h,x,y){
      const [,,wx,wy]=h.base;
      // Retain the exact caught pose, easing the original projected bend
      // into a small flexion as the hand is pulled away.
      const travel=hypot(x-wx-h.gx,y-wy-h.gy);
      const t=Math.min(1,travel/230),k=t*t*(3-2*t);
      const bend=h.bend*(1-k)+.22*sin(h.bend)*k;

      // Turning about a fingertip moves the wrist, which changes the IK
      // direction again. Iterate from the last accepted pose, never feeding
      // speculative elbows back into the branch selection.
      const distance=hypot(x-h.px,y-h.py);
      const grip=hypot(h.gx,h.gy),d=hypot(x-h.ax,y-h.ay);
      // Limit both per-step rotation and net rotation away from the caught
      // pose. Long fingertip grips amplify even a small wrist rotation.
      let limit=distance/Math.max(42,.38*grip);
      const maxTurn=travel/Math.max(64,.4*grip);
      const origin=wrap(h.startTurn-h.turn);
      // Intersect the circle about the caught point with the shoulder's
      // workspace. The valid rotations of the grip form a single arc.
      const center=wrap(atan2(y-h.ay,x-h.ax)-atan2(h.gy,h.gx)+origin);
      const width=grip<1e-6||d+grip<=h.reach ? PI :
        Math.acos(clamp((d*d+grip*grip-h.reach*h.reach)/(2*d*grip),-1,1));
      function bound(step){
        if(maxTurn<PI)step=clamp(step,origin-maxTurn,origin+maxTurn);
        if(width<PI)step=clamp(step,center-width,center+width);
        return clamp(step,-limit,limit);
      }
      let step=bound(0),chosen;
      for(let j=0;j<8;j++){
        const turn=h.turn+step;
        const c=cos(turn-h.startTurn),b=sin(turn-h.startTurn);
        const u=c*h.gx-b*h.gy,v=b*h.gx+c*h.gy;
        const [angle,pose]=solve(h,x-u,y-v);
        // A long grip can lever a folded elbow through a large arc.
        if(step&&j<7&&Math.abs(wrap(angle-h.angle))*h.upper>6*distance){
          step*=.5;limit=Math.abs(step);
          continue;
        }
        chosen={angle,pose,turn};
        const dx=pose[2]-pose[0],dy=pose[3]-pose[1],q2=dx*dx+dy*dy;
        const error=wrap(atan2(dy,dx)+bend-h.palm-turn);
        // Scale by the ratio of elbow→wrist to projected elbow→grip.
        const next=bound(step+error*q2/(q2+Math.max(0,dx*u+dy*v)));
        if(Math.abs(next-step)<1e-4)break;
        step=next;
      }
      Object.assign(h,chosen,{px:x,py:y});
    }
    function release(h){
      h.fixed=false;
      h.released=h.pose;h.releaseTurn=h.turn;h.time=performance.now();
    }
    function unpin(){
      for(const h of slots)if(h&&h.fixed)release(h);
    }
    function up(e,pin=false){
      const h=owner(e);
      if(!h)return false;
      if(pin)h.fixed=true;
      else release(h);
      return true;
    }
    function gloveRoot(s){
      const h=slots[s];
      if(!h||!h.turn)return root;
      const [,,x,y]=h.pose,c=cos(h.turn),b=sin(h.turn);
      const a=root[0]*c+root[3]*b,d=root[1]*c+root[4]*b;
      const u=root[3]*c-root[0]*b,v=root[4]*c-root[1]*b;
      return [a,d,0,u,v,0,root[6]+(root[0]-a)*x+(root[3]-u)*y,
                          root[7]+(root[1]-d)*x+(root[4]-v)*y,1];
    }
    return {frame,gloveRoot,down,move,up,reset,unpin,turn:s=>slots[s]?.turn??0,
            hover:e=>n<0?-1:pick(point(e)),
            get fixed(){return slots.some(h=>h?.fixed)},get held(){return slots.some(holding)},get active(){return latest>=0},get front(){return front()}};
  }
  return {create};
})();
