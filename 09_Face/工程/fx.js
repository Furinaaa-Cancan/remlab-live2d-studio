// 眼泪、汗、怒筋、蒸汽。都是有厚度的立体面：把一串圆球和胶囊融合成高度场，算出法线再上材质。
//   水：折射底下的脸，边缘变暗，背光一侧聚光发亮，带硬高光；  漆：怒筋；  云：蒸汽。
// 位置全部挂在脸部关键点上，跟着转头、歪头和脸颊走；时间只取片段时间，任何一帧都能单独重画。
const drawFx=(()=>{
  const c01=v=>Math.max(0,Math.min(1,v)),sm=(a,b,v)=>{const t=c01((v-a)/(b-a));return t*t*(3-2*t)},mix=(a,b,t)=>a+(b-a)*t;
  const MAX=64,canvas=document.createElement('canvas');canvas.width=canvas.height=960;let g=null,U,tex,tex2;
  // 播放器画到前发之前会来这里存一张
  const bare=document.createElement('canvas');bare.width=bare.height=960;const bc=bare.getContext('2d');window.fxUnder=src=>{bc.clearRect(0,0,960,960);bc.drawImage(src,0,0,960,960)};
  function boot(){
    g=canvas.getContext('webgl2',{antialias:false,alpha:true,premultipliedAlpha:true,preserveDrawingBuffer:true});if(!g)return false;
    const p=g.createProgram();
    for(const [t,s] of [[g.VERTEX_SHADER,`#version 300 es
      void main(){vec2 q=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(q*2.-1.,0.,1.);}`],[g.FRAGMENT_SHADER,`#version 300 es
      precision highp float;uniform sampler2D face,under;uniform float hide;uniform int n,mat;uniform vec4 A[${MAX}],B[${MAX}];uniform float k,alpha,time,flat_;uniform vec2 res;out vec4 o;
      // A: x0 y0 x1 y1   B: r0 r1
      float h1(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
      float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
      vec2 field(vec2 p){ // 距离、当地半径
        float d=1e5,r=1.;
        for(int i=0;i<n;i++){
          vec2 a=A[i].xy,b=A[i].zw,ab=b-a;float t=clamp(dot(p-a,ab)/max(dot(ab,ab),1e-4),0.,1.),R=mix(B[i].x,B[i].y,t),e=length(p-a-ab*t)-R;
          float q=B[i].z>0.?B[i].z:k,m=clamp(.5+.5*(e-d)/q,0.,1.);d=mix(e,d,m)-q*m*(1.-m);r=mix(R,r,m);
        }
        return vec2(d,r);
      }
      float cel(float e,float v){float w=fwidth(v)*.75+.004;return smoothstep(e-w,e+w,v);}
      float lift(vec2 p){vec2 f=field(p);float R=max(f.y,1.2)*1.02,t=clamp(-f.x/R,0.,1.);return R*sqrt(max(0.,1.-(1.-t)*(1.-t)))*flat_;}
      void main(){
        vec2 p=vec2(gl_FragCoord.x,res.y-gl_FragCoord.y);vec2 f=field(p);float d=f.x;
        if(d>9.){o=vec4(0.);return;}
        float cover=1.-smoothstep(-.8,.5,d),e=1.2,h=lift(p);
        vec3 N=normalize(vec3(lift(p-vec2(e,0))-lift(p+vec2(e,0)),lift(p-vec2(0,e))-lift(p+vec2(0,e)),2.*e));
        vec3 L=normalize(vec3(-.52,-.50,.69)),H=normalize(L+vec3(0,0,1));float dif=dot(N,L)*.5+.5,sp=dot(N,H);
        if(mat==0){
          // 水：淡蓝平色透出底下的脸，背光一侧一道深色块，迎光一侧硬边高光，蓝色勾线
          vec3 bg=texture(face,p/res).rgb;float dark=1.-smoothstep(.2,.6,dot(bg,vec3(.3,.59,.11)));
          vec3 c=mix(bg,vec3(.835,.940,1.),.60+.30*dark);
          c=mix(c,mix(bg,vec3(.590,.800,.975),.80+.15*dark),1.-cel(.455,dif));
          c=mix(c,vec3(1.),cel(.955,sp));
          c=mix(c,vec3(.960,.990,1.),cel(.978,dot(N,normalize(normalize(vec3(.62,.50,.60))+vec3(0,0,1))))*.85);
          float line=smoothstep(-2.15-.7*(1.-dif),-1.35-.7*(1.-dif),d);c=mix(c,vec3(.345,.560,.835),line*.92);
          // 落在皮肤上的影子：一小块平的皮肤暗色
          float sh=(1.-smoothstep(-.8,.8,field(p-vec2(1.6,2.9)).x))*.34*(1.-cover);
          vec3 dv=abs(texture(face,p/res).rgb-texture(under,p/res).rgb);float hair=hide*smoothstep(.035,.11,max(dv.r,max(dv.g,dv.b)));
          float a=cover+sh*(1.-cover);o=vec4(c*cover+vec3(.86,.50,.48)*sh,a)*alpha*(1.-hair);return;
        }
        if(mat==1){
          vec3 c=mix(vec3(.690,.125,.180),vec3(.905,.270,.285),cel(.52,dif));c=mix(c,vec3(1.,.800,.760),cel(.972,sp));
          c=mix(c,vec3(.390,.070,.110),smoothstep(-2.3,-1.4,d));o=vec4(c*cover,cover)*alpha;return;
        }
        vec3 c=mix(vec3(.845,.815,.880),vec3(1.,.990,.980),cel(.485,dif));c=mix(c,vec3(.560,.455,.500),smoothstep(-2.1,-1.2,d)*.85);o=vec4(c*cover,cover)*alpha;
      }`]]){
      const q=g.createShader(t);g.shaderSource(q,s);g.compileShader(q);if(!g.getShaderParameter(q,g.COMPILE_STATUS))throw Error('特效着色器 '+g.getShaderInfoLog(q));g.attachShader(p,q);
    }
    g.linkProgram(p);g.useProgram(p);U={};for(const k of ['n','mat','A','B','k','alpha','time','flat_','res','under','hide','face'])U[k]=g.getUniformLocation(p,k);
    const make=()=>{const tex=g.createTexture();g.bindTexture(g.TEXTURE_2D,tex);for(const [a,b] of [[g.TEXTURE_MIN_FILTER,g.LINEAR],[g.TEXTURE_MAG_FILTER,g.LINEAR],[g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE],[g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE]])g.texParameteri(g.TEXTURE_2D,a,b);return tex};tex=make();tex2=make();g.uniform1i(U.face,0);g.uniform1i(U.under,1);
    g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE_MINUS_SRC_ALPHA);g.enable(g.SCISSOR_TEST);g.clearColor(0,0,0,0);return true;
  }
  function pass(mat,parts,k,alpha,time,flat=1){
    parts=parts.filter(p=>Math.max(p[4],p[5])>.25).slice(0,MAX);if(!parts.length||alpha<.01)return;
    const A=new Float32Array(4*MAX),B=new Float32Array(4*MAX);let x0=1e4,y0=1e4,x1=0,y1=0;
    parts.forEach((p,i)=>{A.set(p.slice(0,4),4*i);B.set([p[4],p[5],p[6]||0,0],4*i);const r=Math.max(p[4],p[5])+14;x0=Math.min(x0,p[0]-r,p[2]-r);x1=Math.max(x1,p[0]+r,p[2]+r);y0=Math.min(y0,p[1]-r,p[3]-r);y1=Math.max(y1,p[1]+r,p[3]+r)});
    x0=Math.max(0,x0|0);y0=Math.max(0,y0|0);x1=Math.min(960,Math.ceil(x1));y1=Math.min(960,Math.ceil(y1));if(x1<=x0||y1<=y0)return;
    g.scissor(x0,960-y1,x1-x0,y1-y0);g.uniform1i(U.mat,mat);g.uniform1i(U.n,parts.length);g.uniform4fv(U.A,A);g.uniform4fv(U.B,B);g.uniform1f(U.k,k);g.uniform1f(U.alpha,alpha);g.uniform1f(U.time,time);g.uniform1f(U.flat_,flat);g.uniform2f(U.res,960,960);
    g.drawArrays(g.TRIANGLES,0,3);
  }
  const rnd=i=>{const s=Math.sin(i*91.7+3.1)*4375.85;return s-Math.floor(s)};
  // 沿脸颊的路径：下眼睑 → 颧骨 → 脸颊 → 下颌，再从下颌滴落
  const PATH=[[[145,1,33,0],[50,.9,117,.1],[187,.6,172,.4],[150,.62,172,.38]],[[374,1,263,0],[280,.9,346,.1],[411,.6,397,.4],[379,.62,397,.38]]];
  // 一颗水滴：圆肚子加一个收尖的小尾巴。v 是下落快慢，0 是圆珠，1 是完整的水滴形。尾巴总偏向竖直
  function drop(out,p,back,z,v,k){
    const l=Math.hypot(...back)||1;let d=[back[0]/l*.42,back[1]/l*.42-.58];const m=Math.hypot(...d);d=d.map(x=>x/m);
    const at=q=>[p[0]+d[0]*z*q,p[1]+d[1]*z*q];out.push([...p,...p,z,z,k]);if(v<.05)return;
    out.push([...at(.62*v),...at(0),z*mix(.95,.66,v),z,k*.8],[...at(1.18*v),...at(.62*v),z*mix(.8,.33,v),z*mix(.95,.66,v),k*.6],[...at(1.75*v),...at(1.18*v),z*mix(.7,.07,v),z*mix(.8,.33,v),k*.4]);
  }
  function tears(at,k,t,roll,k0){
    const out=[],s=960/392;
    PATH.forEach((path,side)=>{
      const P=path.map(([a,u,b,v])=>{const p=at(a),q=at(b);return p&&q?[p[0]*u+q[0]*v,p[1]*u+q[1]*v]:null});if(P.some(v=>!v))return;
      const on=u=>{const n=3,x=Math.min(n-1e-6,Math.max(0,u*n)),i=x|0,f=x-i,q=j=>P[Math.max(0,Math.min(n,j))],[a,b,c,d]=[q(i-1),q(i),q(i+1),q(i+2)];return [0,1].map(m=>.5*(2*b[m]+(c[m]-a[m])*f+(2*a[m]-5*b[m]+4*c[m]-d[m])*f*f+(3*b[m]-a[m]-3*c[m]+d[m])*f*f*f))};
      const [i0,i1]=side?[374,263]:[145,33],c0=at(i0),c1=at(i1),dx=side?-1:1,tilt=(c1[1]-c0[1])/Math.max(20,Math.abs(c1[0]-c0[0]));
      // 眼角噙着的一颗圆泪珠，跟着抽泣一颤一颤
      const w=s*(8+5.5*k),r=s*(2.2+3.4*k),wob=q=>1+.10*Math.sin(t*6.5+q*2.2+side*1.7),bx=c0[0]+dx*w*1.02,by=c0[1]+w*tilt*.55+s*2.6+r*.62;
      out.push([bx,by-r*.18*wob(3),bx,by+r*.16*wob(3),r*.93*wob(1),r*wob(0),.5]);
      // 大颗泪珠：从水里鼓出来、挂一会儿、滚下脸颊，快的时候拉长，离开下颌后往下掉
      for(let i=0;i<3;i++){
        const T=1.5+.35*rnd(i+side*7),q=(t/T+rnd(3+side)*.9+i/3)%1,u=.10+.10*sm(0,.36,q)+1.5*Math.pow(Math.max(0,(q-.32)/.68),1.75),z=sm(.30,.62,k)*s*(4.+3.5*k)*(.82+.32*rnd(i+5+side*3))*sm(0,.26,q);
        if(z<.6)continue;
        if(u<1){const p=on(u),v=Math.min(1,Math.max(0,(q-.32)*2.4)),l=on(Math.max(0,u-.05));drop(out,p,[l[0]-p[0],l[1]-p[1]],z,v,i?.8:s*1.3)}
        else{const f=(u-1)*1.6,p=on(1);drop(out,[p[0],p[1]+s*(3+70*f*f+26*f)],[0,-1],z*.95,1,.8)}
      }
    });
    return out;
  }
  return (ctx,f,roll,t)=>{
    const at=window.faceAt;if(!at?.(1)||!(f.tear>.03||f.vein>.03||f.steam>.03||f.sweat>.03))return;
    if(!g&&!boot())return;
    [[tex,ctx.canvas],[tex2,bare]].forEach(([k,c],i)=>{g.activeTexture(g.TEXTURE0+i);g.bindTexture(g.TEXTURE_2D,k);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,c)});g.uniform1f(U.hide,0);
    g.viewport(0,0,960,960);g.scissor(0,0,960,960);g.clear(g.COLOR_BUFFER_BIT);
    const s=960/392,a=roll*Math.PI/180,ca=Math.cos(a),sa=Math.sin(a),O=at(10),loc=(x,y)=>[O[0]+s*(x*ca-y*sa),O[1]+s*(x*sa+y*ca)];
    if(f.steam>.03){
      // 头顶两侧噗噗冒出的小云朵：靠大小变化出现和消失，不用半透明
      const v=c01(f.steam);for(const d of [-1,1]){const parts=[];for(let i=0;i<3;i++){
        const u=(t*.85+i/3+(d>0?.17:0))%1,g0=sm(0,.18,u)*(1-sm(.72,1,u))*v,x=d*(100+50*u),y=62-60*u+5*Math.sin(u*6+i),r=(6+9*Math.sqrt(u))*g0;if(r<1)continue;
        for(const [ox,oy,z] of [[0,-.15,1],[-.95,.28,.68],[.95,.24,.72],[.42,.55,.55],[-.40,.58,.52]]){const q=loc(x+ox*r,y+oy*r);parts.push([...q,...q,s*r*z,s*r*z,.6])}
      }pass(2,parts,.6,1,t,1)}
    }
    if(f.vein>.36){
      const v=c01((f.vein-.35)/.65),beat=1+.10*Math.pow(Math.max(0,Math.sin(t*9.5)),3),z=(.25+.97*sm(0,.5,v))*beat,parts=[];
      for(let i=0;i<4;i++){const w=i*Math.PI/2+.20,cw=Math.cos(w),sw=Math.sin(w),q=[];
        for(let j=0;j<=9;j++){const m=j/9,X=(1-m)**2*3.4+2*m*(1-m)*4.2+m*m*15.5,Y=(1-m)**2*15.5+2*m*(1-m)*4.2+m*m*3.4;q.push([...loc(71+z*(X*cw-Y*sw),36+z*(X*sw+Y*cw)),s*z*(1.7+1.95*Math.pow(Math.sin(Math.PI*m),.8))])}
        for(let j=0;j<9;j++)parts.push([q[j][0],q[j][1],q[j+1][0],q[j+1][1],q[j][2],q[j+1][2],.25])}
      pass(1,parts,1.2,sm(0,.08,v),t,1.1);
    }
    if(f.sweat>.25){
      const v=sm(.25,.6,f.sweat),parts=[],z=7.2*v*(1+.03*Math.sin(t*5)),y=58+5*sm(.25,1,f.sweat)+1.5*Math.sin(t*2.3);
      if(z>.8){drop(parts,loc(80,y),[loc(80,y-9)[0]-loc(80,y)[0],loc(80,y-9)[1]-loc(80,y)[1]],s*z,1,.9);pass(0,parts,1.5,1,t,1.05)}
    }
    if(f.tear>.03){const k=c01(f.tear);g.uniform1f(U.hide,1);pass(0,tears(at,k,t,roll),s*2.6,sm(0,.2,k),t,1)}
    ctx.drawImage(canvas,0,0,ctx.canvas.width,ctx.canvas.height);
  };
})();
