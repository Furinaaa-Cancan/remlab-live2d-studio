// Image landmarks arrive in raw, unmirrored camera coordinates. Each pair
// below starts on the viewer's right, e.g. 33 belongs to the 眼L texture.
// Positions are pixels on the neutral drawing, before root or crop.
const FaceSurface=(()=>{
  // Profile rows are [camera id, drawing x, drawing y, optional painter role].
  // Unlabelled points stay on the skin, even when a layer is repainted.
  const sandrone={pivot:[483,531], marks:{
    '脸部轮廓':[
      [10,483,230],[151,483,286],[9,483,339],[168,484,395],[6,484,422],
      [2,485,474],[199,486,545],[152,486,563],
      [67,557,237],[297,409,237],[54,620,273],[284,346,273],
      [162,641,328],[389,324,328],[127,632,390],[356,332,390],
      [234,618,431],[454,347,431],[93,605,461],[323,361,461],
      [132,588,498],[361,379,498],[58,569,522],[288,397,522],
      [172,547,535],[397,417,535],[150,521,548],[379,444,548],
      [148,499,558],[377,472,558]
    ],
    '鼻尖':[[4,485,459],[1,485,463]],
    // Blush centroids, lower eyelid and cheek contact points. These stay
    // on the skin even when the iris moves or the eyelid closes.
    '腮红':[
      [117,582,446],[346,384,451],[119,554,443],[348,412,448],
      [50,568,464],[280,400,469],[205,546,478],[425,422,482],
      [123,592,459],[352,376,463],[187,569,486],[411,399,490],
      [212,544,502],[432,426,505],[98,505,469],[327,465,470]
    ],
    '眼L':[[33,602,416],[133,526,420],[159,562,395,'upper'],[145,562,438,'lower'],[468,557,415,'pupil']],
    '眼R':[[263,364,422],[362,441,423],[386,403,400,'upper'],[374,403,443,'lower'],[473,409,420,'pupil']],
    '眉L':[[70,602,349,'brow'],[105,562,333,'brow'],[107,524,339,'brow']],
    '眉R':[[300,358,354,'brow'],[334,402,337,'brow'],[336,437,342,'brow']],
    // The closed mouth texture is centred and scaled .74 x .48 at rest.
    '微笑':[[0,487,495,'outerTop'],[13,487,500,'innerTop'],[14,487,504,'innerBottom'],
      [17,487,510,'outerBottom'],[61,507,498,'right'],[291,466,499,'left']]
  }};

  function bind(layer,anchors){
    const {nx,ny,poses}=layer;
    const mesh=typeof poses==='string'
      ?new Float32Array(Uint8Array.from(atob(poses),c=>c.charCodeAt(0)).buffer):poses;
    const stride=nx*ny*2,zero=4*stride;
    const left=mesh[zero],top=mesh[zero+1];
    const sx=(nx-1)/(mesh[zero+2*(nx-1)]-left);
    const sy=(ny-1)/(mesh[zero+stride-1]-top);
    function bake(x,y,xy){
      // The neutral grid is regular. Match mesh.js's diagonal exactly,
      // then reuse the same barycentric weights on all nine deformations.
      const u=Math.max(0,Math.min(nx-1,(x-left)*sx));
      const v=Math.max(0,Math.min(ny-1,(y-top)*sy));
      const i=Math.min(nx-2,Math.floor(u)),j=Math.min(ny-2,Math.floor(v));
      const a=u-i,b=v-j;
      const start=2*(j*nx+i),end=start+2*(nx+1);
      const side=start+2*(a>b?1:nx);
      const first=1-Math.max(a,b),middle=Math.abs(a-b),last=Math.min(a,b);
      for(let k=0;k<9;k++)for(let axis=0;axis<2;axis++){
        const offset=k*stride+axis;
        xy[2*k+axis]=first*mesh[offset+start]+middle*mesh[offset+side]+last*mesh[offset+end];
      }
      return xy;
    }
    return anchors.map(([id,x,y,role])=>{
      // Canvas coordinates start at the texture edge. The first vertex in
      // mesh.js is at the centre of texel 0. A moving point may change
      // triangles, so rebind it before projecting the pose, never afterwards.
      function move(paint,xy){
        const uv=paint[layer.name]?.(role,x-left+.5,y-top+.5);
        return uv && bake(left+uv[0]-.5,top+uv[1]-.5,xy);
      }
      return [id,bake(x,y,new Float32Array(18)),role?move:null];
    });
  }

  // Use the actual projected landmarks for both sides, including head
  // roll and yaw. Keep a held finger from firing a new blink each frame.
  const regions={
    leftCheek:[280,348,425,352,411,432], rightCheek:[50,119,205,123,187,212],
    leftEye:[263,362,386,374,473],rightEye:[33,133,159,145,468],
    nose:[1,4,2,6,98,327], chin:[199,152,150,379,148,377],
    forehead:[10,151,9,67,297,70,334,105,107,336,300]
  };
  function reactions(){
    const levels={},held=new Map();
    let last=-Infinity;
    function reset(){
      last=-Infinity;held.clear();
      for(const k in levels)levels[k]=0;
    }
    function sample(points,arms,goalAt,t){
      if(!points||t<last||t-last>250)reset();
      if(!points)return null;
      const dt=Number.isFinite(last)?t-last:0;
      last=t;
      const targets={};
      for(let s=0;s<2;s++){
        const g=goalAt(s),hit=g?.contact;
        if(!hit||g.behindHead||g.inferred||hit.weight<.48)continue;
        const tip=g.joints[hit.tip];
        const x=arms[s][2]+tip[0],y=arms[s][3]+tip[1];
        if(Math.hypot(x-hit.x,y-hit.y)>22)continue;
        let best=Infinity,zone=null;
        for(const [name,ids] of Object.entries(regions))for(const id of ids){
          const p=points[id];
          if(!p)continue;
          const d=Math.hypot(p[0]-x,p[1]-y);
          if(d<best){best=d;zone=name}
        }
        const radius=zone==='forehead'?44:zone==='chin'?31:25;
        const strength=hit.weight*Math.min(1,(radius-best)/10);
        if(strength>0)targets[zone]=Math.max(targets[zone]||0,strength);
      }
      let active=false;
      for(const key in regions){
        let contact=held.get(key);
        if(targets[key]){
          if(!contact)held.set(key,contact={start:t});
          contact.seen=t;
        }else if(contact&&t-contact.seen>95)held.delete(key);
        const elapsed=contact?t-contact.start:0;
        let target=elapsed>=34?(targets[key]||0):0;
        if(key==='nose')target*=Math.max(0,Math.min(1,(270-elapsed)/125));
        const prev=levels[key]||0,fast=key==='nose'||key.endsWith('Eye');
        const tau=target>prev?(fast?24:44):(fast?56:85);
        const value=prev+(target-prev)*(1-Math.exp(-dt/tau));
        levels[key]=value<.003?0:value;
        active ||= levels[key]>0;
      }
      return active?{...levels}:null;
    }
    return {sample,reset};
  }

  function create(layers,profile=sandrone){
    const [px,py]=profile.pivot, scratch=new Float32Array(18);
    const points=Object.entries(profile.marks).flatMap(([name,anchors])=>{
      const layer=layers.find(layer=>layer.name===name);
      if(!layer)throw Error('Missing face landmark layer: '+name);
      return bind(layer,anchors);
    });
    // yaw/pitch are the clamped faceAngles in degrees. roll is the local
    // shader angle in radians with the body's rotation already removed.
    // Pass face.landmarks after face.update() to follow painted features.
    // Omit it for stable, expression-independent contact detection.
    function project(yaw,pitch,roll=0,tx=0,ty=0,paint=null){
      const u=1+yaw/30,v=1-pitch/30;
      const col=Math.min(1,Math.floor(u)),row=Math.min(1,Math.floor(v));
      const start=2*(row*3+col),a=u-col,b=v-row;
      const c=Math.cos(roll),s=Math.sin(roll),out={};
      function sample(p,j){
        return (1-b)*((1-a)*p[j]+a*p[j+2])+b*((1-a)*p[j+6]+a*p[j+8]);
      }
      for(const [id,rest,move] of points){
        const p=(paint&&move?.(paint,scratch))||rest;
        const x=sample(p,start)-px,y=sample(p,start+1)-py;
        out[id]=[px+c*x-s*y+tx,py+s*x+c*y+ty];
      }
      return out;
    }
    return {project,touch:reactions()};
  }
  return {create,sandrone};
})();
