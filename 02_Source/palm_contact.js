// Two independently retargeted hands can leave a gap even with touching
// real palms. Preserve the midpoint and all 21 local joint positions.
const PalmContact=(()=>{
  'use strict';
  const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
  const ease=x=>{x=clamp(x,0,1);return x*x*(3-2*x)};
  const dot=(x,y,u,v)=>x*u+y*v;
  const len=Math.hypot;
  const cuts=11;

  // Only the palm and base of the thumb can define palm contact. The
  // opening follows the sleeve and distal phalanges can cross freely.
  function section(rig,skin){
    const edges=[],seen=new Set(),size=rig.axis.length;
    const inside=i=>rig.axis[i]>=.018&&rig.bones[i*4]<=1;
    for(let j=0;j<rig.triangles.length;j+=3){
      if(rig.materials[j/3]!==1)continue;
      for(let k=0;k<3;k++){
        const a=rig.triangles[j+k],b=rig.triangles[j+(k+1)%3];
        if(!inside(a)||!inside(b))continue;
        const id=Math.min(a,b)*size+Math.max(a,b);
        if(!seen.has(id)){edges.push(3*a,3*b);seen.add(id)}
      }
    }
    const widths=new Float32Array(cuts);
    return (q,x,y,sign,start,step)=>{
      const v=skin.deform(q);
      widths.fill(-Infinity);
      for(let i=0;i<edges.length;i+=2){
        const a=edges[i],b=edges[i+1];
        const u=dot(v[a],v[a+1],x,y),w=dot(v[b],v[b+1],x,y);
        if(u===w)continue;
        const first=Math.max(0,Math.ceil((Math.min(u,w)-start)/step));
        const last=Math.min(cuts-1,Math.floor((Math.max(u,w)-start)/step));
        for(let j=first;j<=last;j++){
          const f=(start+j*step-u)/(w-u);
          const px=v[a]+f*(v[b]-v[a]),py=v[a+1]+f*(v[b+1]-v[a+1]);
          widths[j]=Math.max(widths[j],sign*(px*y-py*x));
        }
      }
      return widths;
    };
  }

  // Chord over path length of each finger. On recorded tracking a
  // trusted finger at the tracker's open/closed boundary (curl .56)
  // has a median straightness of about .74.
  function fingersOpen(q){
    const d=(a,b)=>len(b[0]-a[0],b[1]-a[1],b[2]-a[2]);
    let open=0;
    for(let r=5;r<=17;r+=4){
      const path=d(q[r],q[r+1])+d(q[r+1],q[r+2])+d(q[r+2],q[r+3]);
      if(path>0&&d(q[r],q[r+3])>=.74*path)open++;
    }
    return open;
  }

  function measure(h,g,s,aspect){
    if(!h||!g||h.small||h.held||h.inferred||g.behindHead||g.inferred||g.contact?.weight>.45||
       !h.points||!g.joints)return null;
    const q=g.joints,p=h.points,[a,b,c]=q[9],length=len(a,b);
    if(!(length>0&&length>=.60*len(a,b,c)))return null;
    // Judge open fingers on the estimated pose, not the tracker's trust
    // flags: pressed palms hide each other's fingers, which the tracker
    // then distrusts although the mapping still estimates them.
    if(fingersOpen(q)<3)return null;
    // The two mirrored rigs have opposite landmark winding.
    const [u,v,w]=q[5].map((z,j)=>z-q[17][j]);
    const nx=b*w-c*v,ny=c*u-a*w,nz=a*v-b*u;
    const sign=(s?-1:1)/len(nx,ny,nz);
    const span=len(p[9].x-p[0].x,(p[9].y-p[0].y)/aspect);
    const wrist=h.body?.[5-s];
    const depth=wrist?.visibility>.6&&!(h.bodyAge>100)&&
      len(wrist.x-p[0].x,(wrist.y-p[0].y)/aspect)<span*.65?wrist.world?.z:undefined;
    return {x:-p[0].x,y:p[0].y/aspect,span,depth,length,dx:a/length,dy:b/length,
      nx:nx*sign,ny:ny*sign,nz:nz*sign};
  }

  // A side-on glove is thicker at the heel than at the fingertips.
  // Match the observed separation at the index and middle fingers with
  // a small wrist rotation in the image plane. Leave every bone intact.
  function closeAngle(hands,goals,nx,ny,x,y,size,aspect,span){
    let skew=0,weight=0;
    for(const j of [8,12]){
      const f=j/4-1;
      if(hands.some(h=>!h.fingers[f].reliable||h.fingers[f].curl>.32))continue;
      const [a,b]=hands.map(h=>h.points[j]);
      const apart=dot(b.x-a.x,(a.y-b.y)/aspect,nx,ny)/size;
      const w=ease((.44-apart)/.19)*ease((apart+.14)/.13);
      const [p,q]=goals.map(g=>g.joints[j]);
      const height=dot(p[0]+q[0],p[1]+q[1],x,y)*.5;
      if(!w||height<span*1.25)continue;
      const gap=dot(goals[0].x-goals[1].x+p[0]-q[0],goals[0].y-goals[1].y+p[1]-q[1],nx,ny);
      // A glove fingertip is about a tenth of the drawn palm length.
      // Allow the soft pads to settle without crossing their centre lines.
      skew+=w*(gap-span*Math.max(.10,apart-.05))/(2*(height-.56*span));
      weight+=w;
    }
    return clamp(skew/Math.max(1,weight),0,.13);
  }

  function create(rigs,Skin=GloveSkin){
    const profiles=rigs.map(r=>section(r,Skin.create(r)));
    let state;
    return (hands,goals,t,aspect)=>{
      const right=hands.find(h=>h.side==='Right'),left=hands.find(h=>h.side==='Left');
      const [r,l]=goals;
      const a=measure(right,r,0,aspect),b=measure(left,l,1,aspect);
      // Preserve a single planted palm. With both palms on the torso
      // their shared midpoint is preserved by the symmetric adjustment.
      if(!a||!b||(r.chest?.weight>.45)!==(l.chest?.weight>.45)){state=null;return}
      const size=(a.span+b.span)*.5;
      const parallel=dot(a.dx,a.dy,b.dx,b.dy);
      if(!(size>1e-5&&parallel>.6)){state=null;return}
      // Tangent along both palms and across-axis towards screen right.
      const k=len(a.dx+b.dx,a.dy+b.dy);
      const x=(a.dx+b.dx)/k,y=(a.dy+b.dy)/k,direction=y>0?1:-1;
      const nx=y*direction,ny=-x*direction;
      const along=dot(a.x-b.x,a.y-b.y,x,y)/size;
      const apart=dot(a.x-b.x,a.y-b.y,nx,ny)/size;
      const facing=Math.min(-dot(a.nx,a.ny,nx,ny),dot(b.nx,b.ny,nx,ny));
      const prayer=ease((facing-.46)/.35)*ease((.74-apart)/.27);
      const side=ease((a.nz*b.nz-.36)/.35)*ease((1.27-apart)/.22)*ease((apart-.47)/.2);
      const depth=Math.abs(a.depth-b.depth);
      const weight=Math.max(prayer,side)*ease((parallel-.6)/.26)*ease((nx-.55)/.25)*
        ease((.45-Math.abs(along))/.25)*ease((apart+.04)/.12)*
        ease((Math.min(a.span,b.span)/size-.69)/.18)*
        (Number.isFinite(depth)?ease((.12-depth)/.07):1);
      if(!(weight>0)){state=null;return}
      const offset=dot(r.x-l.x,r.y-l.y,x,y);
      const start=Math.max(.30*a.length,.30*b.length-offset);
      const end=Math.min(.80*a.length,.80*b.length-offset);
      if(end-start<10){state=null;return}
      const step=(end-start)/(cuts-1);
      const one=profiles[0](r.joints,x,y,-direction,start,step);
      const two=profiles[1](l.joints,x,y,direction,start+offset,step);
      const widths=[];
      for(let i=0;i<cuts;i++)if(Number.isFinite(one[i]+two[i]))widths.push(one[i]+two[i]);
      if(widths.length<cuts/2){state=null;return}
      // Use a band of the actual contour, not one protruding vertex.
      widths.sort((u,v)=>u-v);
      // Opposed palms share a longer contact patch than two convex
      // outer edges. Allow the soft thumb pads to overlap by a few pixels.
      const edge=widths[Math.floor(widths.length*.65)];
      const pad=widths[Math.floor(widths.length*.32)];
      const gap=dot(r.x-l.x,r.y-l.y,nx,ny)-(edge+(pad-edge)*prayer);
      if(!state||t<state.t||t-state.t>160||state.r!==r.trackId||state.l!==l.trackId)
        state={start:t,t,r:r.trackId,l:l.trackId};
      // A fast pass through the contact band is a crossing, not a hold.
      if(t>state.t&&Math.abs(state.apart-apart)>.005*(t-state.t))state.start=t;
      state.apart=apart;state.t=t;
      const strength=weight*ease((t-state.start-24)/85);
      if(!strength)return;
      const delta=.5*strength*clamp(gap-1,-120,120);
      r.x-=delta*nx;r.y-=delta*ny;
      l.x+=delta*nx;l.y+=delta*ny;
      if(prayer>0){
        const span=(a.length+b.length)*.5;
        const turn=strength*prayer*closeAngle([right,left],goals,nx,ny,x,y,size,aspect,span);
        if(turn>0)for(const [i,g] of goals.entries()){
          const angle=(i?-1:1)*direction*turn,c=Math.cos(angle),s=Math.sin(angle);
          const shift=direction*s*.56*span;
          g.x+=shift*nx;g.y+=shift*ny;
          g.joints=g.joints.map(([u,v,z])=>[c*u-s*v,s*u+c*v,z]);
          g.direction=(g.direction??Math.atan2(y,x))+angle;
        }
      }
      r.palmContact=l.palmContact={weight:strength,gap};
    };
  }
  return {create};
})();
if(typeof module!=='undefined')module.exports=PalmContact;
