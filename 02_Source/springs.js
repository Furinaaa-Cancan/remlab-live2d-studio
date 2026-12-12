/* One solver shared by the offline renderer and pointer-driven preview.
   Normalized head coordinates. Springs are attached to the previous joint, in
   head space. A fixed timestep keeps the drag response independent of frame rate. */
const Silks = (() => {
  const Hz=120, period=14.4, tau=Math.PI*2, sin=Math.sin;
  const limit=(x,h=1.36)=>h*Math.tanh(x/h);
  function wind(t,x,depth,exposure=0) {
    const p=tau*(t-.19*x-.21*depth)/period;
    // Spatially travelling gusts with different envelopes on successive turns.
    const flow=.49*sin(2*p-.67)+.22*sin(p+.7)+.25*sin(5*p+.33)+.235*sin(7*p+.9)
      +.112*sin(11*p-.45*x)+.067*sin(15*p+.9*depth);
    const lift=.30*sin(3*p-.2)+.26*sin(6*p+.78)+.17*sin(10*p-.76*x)+.075*sin(17*p);
    if(!exposure)return [flow,lift];
    // Short fronts travel across the two sides and down the strand. Vary their
    // width and direction, then let the springs settle in the gaps between them.
    const front=7*p+.48*sin(2*p-.3);
    const gust=(.5+.5*sin(front))**3;
    const pressure=gust*(.94*sin(2*p-.53)+.56*sin(5*p-.26))
      +.24*sin(9*p+.58*sin(3*p))+.15*sin(17*p-.68*x);
    const updraft=gust*(.74+.32*sin(14*p-.55*x))+.28*sin(12*p+.82*depth);
    return [flow+exposure*pressure,lift-exposure*updraft];
  }
  class World {
    constructor(){
      this.joints=Object.create(null);
      this.clock=0;
      this.breeze=1;
      this.activity=0;
      this.follow=1;
    }
    // Semi-implicit damped oscillator, with damping solved at the new velocity.
    joint(id,hz,damping,x,y) {
      const p=this.joints[id] ||= [x,y,0,0];
      const w=tau*hz, k=w*w/Hz, inv=1/(1+2*damping*w/Hz);
      p[2]=(p[2]+k*(x-p[0]))*inv;
      p[3]=(p[3]+k*(y-p[1]))*inv;
      p[0]+=p[2]/Hz;p[1]+=p[3]/Hz;
      return p;
    }
    step(u,v,breeze=1,follow=1,wake=[0,0,0,0],dx=0,dy=0,bounce=1) {
      this.clock=(this.clock+1)%(period*Hz);
      const t=this.clock/Hz;
      this.breeze+=(breeze-this.breeze)*.055;
      this.follow+=(follow-this.follow)*.063;
      const speed=Math.hypot(dx,dy)*Hz;
      const effort=Math.min(1,speed/235+.74*Math.hypot(...wake));
      this.activity+=(effort-this.activity)*(effort>this.activity ? .095 : .013);
      const force=this.breeze*(1+.54*this.activity),a=this.follow;
      const head=this.joint('head',7.3,.93,u,v), wave=tau*t/period;
      const travel=wind(t,0,1);
      const chest=this.joint('chest',1.12,.8,.74*head[0]*a+.25*travel[0]*force,.6*head[1]*a);
      const breath=this.joint('breath',1.15,.94, .84*sin(4*wave-.86)+.15*sin(8*wave+.2)+.12*sin(3*wave),0);
      const out={breath:breath[0],turn:chest[0],rise:chest[1],
                 sway:.72*sin(2*wave-.26)+.28*sin(3*wave+1.17)};
      // Integrate rotational modes for both sides with separate lengths and air samples.
      const left=this.joint('wakeL',3.4,.77,wake[0],wake[1]);
      const right=this.joint('wakeR',3.4,.77,wake[2],wake[3]);
      // A continuous crosswind travels down from the temples. The moving
      // sleeves add a local draft, strongest at the mid-lengths and ribbon.
      const sample=(x,z,exposure)=>{
        const air=wind(t,x,z,exposure);
        const side=x<0?left:right;
        const sweep=.16+.77*Math.min(1,Math.abs(x)*1.4)*Math.exp(-.92*(z-1.03)**2);
        const waveAngle=4*wave-.82*x-1.34*z;
        air[0]=1.18*air[0]+(.23+.19*exposure)*sin(waveAngle)+sweep*side[0];
        air[1]=1.08*air[1]+.19*sin(waveAngle+.9)+.78*sweep*side[1];
        return air;
      };
      const chain=(id,parent,anchor,f,d,x,z,drag,inertia,exposure=0)=>{
        const air=sample(x,z,exposure);
        const p=this.joint(id,f,d,parent[0]+drag*force*air[0],parent[1]-drag*force*air[1]);
        const pull=(anchor===head && !/^(lock|mid|end|tape|tail|tassel)/.test(id))?1.42:1;
        const dx=limit((p[0]-anchor[0])*inertia*pull),dy=limit((anchor[1]-p[1])*inertia*pull);
        out[id]=dx;out[id+'Y']=dy;out[id+'Lift']=dx*dx;
        return p;
      };
      chain('fringe',head,head,2.66,.64,0,0,.66,1.23);
      chain('rear',head,head,2.24,.72,-.03,.32,.58,1);
      chain('jewel',chest,chest,1.62,.45,.06,.63,.26,1.12);
      chain('knot',chest,chest,2.61,.65,.03,.58,.46,1);
      chain('ruffle',chest,chest,2.12,.55,-.04,1,.51,1.05);
      chain('apron',chest,chest,1.19,.69,0,1.82,.67,1.02,.72);
      for(const s of [-1,1]){
        const suffix=s<0?'L':'R', hz=1+s*.034;
        const part=(id,parent,f,d,x,z,drag,drive=1.04,anchor=head,exposure=0)=>
            chain(id+suffix,parent,anchor,f*hz,d,x*s,z,drag,drive,exposure);
        part('temple',head,2.42,.61,.52,.17,.86);
        part('flock',head,1.89,.57,.78,.42,.83);
        part('curl',head,1.77,.56,.65,.49,.93);
        part('bow',head,2.7,.69,.87,.18,.60);
        // Joint angles accumulate along each hanging strand. Later links receive
        // local wind as well as the motion of the attachment above them.
        const lock=part('lock',head,1.86,.73,.54,.71,.56,.95,head,1.15);
        const mid=part('mid',lock,1.32,.67,.81,1.31,.37,.88,head,1.42);
        part('end',mid,1.03,.55,.95,1.88,.38,.87,head,1.60);
        const loop=part('tape',head,1.58,.64,.74,.57,.77,1.03,head,1.24);
        const tail=part('tail',loop,1.16,.55,.90,1.18,.31,.99,head,1.62);
        part('tassel',tail,.93,.59,1,1.74,.46,.92,head,1.85);
        const arm=part('sleeve',chest,1.56,.72,.84,1.21,.56,.97,chest);
        part('cuff',arm,1.2,.61,1.08,1.77,.56,.94,chest);
        part('collar',chest,2.22,.59,.25,.65,.63,1.03,chest);
        part('skirt',chest,1.33,.57,.43,1.81,.83,.96,chest,1.04);
        // A loose pleat flutters above the heavy hem. This local gust mode
        // vanishes in still air, leaving all head/body inertia intact.
        const air=sample(.61*s,1.52,1.22);
        const pleat=this.joint('pleat'+suffix,1.72*hz,.58,force*air[0],force*air[1]);
        out['pleat'+suffix]=limit(pleat[0]);
        out['pleat'+suffix+'Y']=limit(pleat[1]);
        // The thin tape ripples first, the heavier locks follow. Both
        // quadrature components decay when a gust passes.
        const phase=16*wave-.85*s+.63*sin(5*wave+.49*s);
        const load=force*Math.min(1,.18+.65*Math.abs(air[0])+.46*Math.max(0,-air[1]));
        const flutter=this.joint('flutter'+suffix,2.18*hz,.62,load*sin(phase),load*Math.cos(phase));
        const fx=limit(flutter[0]),fy=limit(flutter[1]);
        out['flutter'+suffix]=fx;
        out['flutter'+suffix+'Y']=fy;
        out['flutter'+suffix+'Lift']=fx*fx+fy*fy;
        part('frill',chest,2.34,.6,.91,.91,.76,1.04,chest);
      }
      // Each mass keeps its world position when the support moves. In the
      // support frame this is a displacement, not a force based on position.
      // A lightly damped response overshoots on braking and settles on its own.
      const mode=(name,hz,damping,h,v)=>{
        const state=this.joints[name];
        if(state){state[0]-=dx*h;state[1]-=dy*v}
        return this.joint(name,hz,damping*Math.exp(1.14*(1-bounce)),0,0);
      };
      const long=mode('massHair',1.23,.245,1,1);
      const tape=mode('massTape',1.64,.205,1,1);
      const fabric=mode('massSkirt',1.32,.29,.79,.7);
      const short=mode('massCurl',2.28,.38,1,1);
      const gain=(.30+.70*this.breeze)*bounce;
      for(const s of ['L','R']){
        const gust=s==='L'?left:right;
        const sign=s==='L'?-1:1;
        const kick=this.joint('airKick'+s,1.74+.09*sign,.24,
          this.breeze*gust[0],this.breeze*gust[1]);
        const hair=long[0]*gain/67+.74*kick[0]*bounce;
        const ribbon=tape[0]*gain/55+.96*kick[0]*bounce;
        const end=this.joint('tipHair'+s,1.86+.08*sign,.50,hair,long[1]*gain/85);
        const tail=this.joint('tipTape'+s,2.25+.10*sign,.47,ribbon,tape[1]*gain/65);
        const add=(id,offset,rise,cap,weight=1)=>{
          const key=id+s;
          const val=limit(weight*out[key]+offset,cap);
          out[key]=val;out[key+'Lift']=val*val;
          out[key+'Y']=limit(out[key+'Y']+rise,1.42);
        };
        add('lock',hair*.72,long[1]*gain/120,1.72,1.22);
        add('mid',hair*.52+.64*end[0],end[1],2.02,1.38);
        add('end',end[0]*1.46,end[1],2.22,1.44);
        add('tape',ribbon*.70,tape[1]*gain/96,1.78,1.17);
        add('tail',ribbon*.75+.56*tail[0],tail[1],2.04,1.29);
        add('tassel',tail[0]*1.36,tail[1],2.23,1.38);
        add('curl',short[0]*gain/70+.29*kick[0],short[1]*gain/105,1.42);
        add('skirt',fabric[0]*gain/67+.55*kick[0],fabric[1]*gain/95,1.52,1.16);
        add('pleat',fabric[0]*gain/81+.42*kick[0],.35*kick[1],1.48,1.14);
        add('cuff',.66*kick[0],.6*kick[1],1.6,1.23);
        add('frill',.51*kick[0],.6*kick[1],1.5,1.18);
      }
      this.values=out;
      return out;
    }
  }
  // Hermite interpolation of the original angle track at each integration step.
  function position(track,sub){
    const n=track.length,i=Math.floor(sub/4),s=sub/4-i;
    return [0,1].map(k=>{
      const a=track[(i+n-1)%n][k],b=track[i%n][k],c=track[(i+1)%n][k],d=track[(i+2)%n][k];
      return Math.max(-1,Math.min(1,(b+.5*s*(c-a+s*(2*a-5*b+4*c-d+s*(3*(b-c)+d-a))))/30));
    });
  }
  function advance(world,track,sub,breeze=1,follow=1){
    const p=position(track,sub);return world.step(p[0],p[1],breeze,follow);
  }
  function settled(track,breeze=1,follow=1){
    const w=new World();w.breeze=breeze;w.follow=follow;
    for(let j=1;j<=track.length*4;j++)advance(w,track,j,breeze,follow);
    return w;
  }
  function bake(track,breeze,follow,samples=1){
    const world=settled(track,breeze,follow);
    const frames=[world.values];
    for(let j=1;j<track.length*4;j++){
      const values=advance(world,track,j,breeze,follow);
      if(j%(4/samples)===0)frames.push(values);
    }
    return frames;
  }
  return {World, Hz, advance, settled, bake, position};
})();
if (typeof module!=='undefined' && typeof process!=='undefined' && require.main===module) {
  const data=JSON.parse(require('fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(Silks.bake(data.timeline,data.breeze??1,data.follow??1,data.samples??1)));
}
