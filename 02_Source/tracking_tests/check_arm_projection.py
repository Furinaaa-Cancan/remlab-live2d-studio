"""GPU tests of sleeve deformation, wrist seams and the painted trim under foreshortening."""

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

SOURCE = Path(__file__).resolve().parents[1]
CHECK = """
async data=>{
  model=data;
  const canvas=document.createElement('canvas');
  canvas.width=576;canvas.height=416;
  gl=canvas.getContext('webgl2',{antialias:true,premultipliedAlpha:true,depth:false});
  const program=gl.createProgram();
  function attach(type,source){
    const sh=gl.createShader(type);
    gl.shaderSource(sh,'#version 300 es\\n'+source);gl.compileShader(sh);
    if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
    gl.attachShader(program,sh);
  }
  attach(gl.VERTEX_SHADER,Elbow.shader+`
    layout(location=0) in vec2 xy;
    layout(location=1) in vec2 uv;
    out vec2 tex;
    uniform mat3 bone;
    out vec2 pt;
    void main(){pt=ElbowSkin(xy,bone);tex=uv;gl_Position=vec4(pt/vec2(144.,104.)-1.,0.,1.);}`);
  attach(gl.FRAGMENT_SHADER,`precision highp float;
    in vec2 tex;
    uniform sampler2D img;
    out vec4 color;
    ${Elbow.lining}
    void main(){color=SleeveLining(texture(img,tex));}`);
  gl.transformFeedbackVaryings(program,['pt'],gl.INTERLEAVED_ATTRIBS);
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  const transform=gl.getUniformLocation(program,'bone');
  gl.enable(gl.RASTERIZER_DISCARD);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
  const readback=gl.createBuffer();
  gl.bindBuffer(gl.TRANSFORM_FEEDBACK_BUFFER,readback);
  gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER,0,readback);
  const sentinel=gl.createSampler();
  gl.bindSampler(0,sentinel);

  let triangles=0,shoulder=0,worst=0,axial=0,poses=0,step=0,lip=0,ink=0;
  function nearEdge(side,t){
    const [gx,gy]=model.anchors[side][3],norm=.82**2+.572**2;
    const s=99.65-11*Math.sqrt(1-((t-13)/84)**2);
    return [gx+(side?1:-1)*(.82*t-.572*s)/norm,gy+(.572*t+.82*s)/norm];
  }
  for(const {name,nx,ny,poses:packed} of data.layers){
    const upper=name.startsWith('上臂'),side=name.endsWith('L')?1:0;
    const [A,,E,,W]=model.anchors[side],from=upper?A:W;
    const rest=Math.hypot(from[0]-E[0],from[1]-E[1]);
    const ax=(E[0]-from[0])/rest,ay=(E[1]-from[1])/rest;
    const bytes=Uint8Array.from(atob(packed),c=>c.charCodeAt(0));
    const source=new Float32Array(bytes.buffer,4*nx*ny*8,2*nx*ny);
    // The glove mask meets the painted silk here. The transparent rest
    // wrist vertex beyond the far rim is free to move when the cuff opens.
    const contacts=[];
    if(name.startsWith('袖口')){
      for(let t=-25;t<=25;t++){
        const [x,y]=nearEdge(side,t);
        // Reconstruct the rendered edge with the triangle split in mesh.js.
        // The shader also receives synthetic vertices on the analytic arc.
        const u=(x-source[0])*(nx-1)/(source.at(-2)-source[0]);
        const v=(y-source[1])*(ny-1)/(source.at(-1)-source[1]);
        const i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j,k=2*(j*nx+i);
        const mid=k+2*(a>b?1:nx),end=k+2*(nx+1);
        contacts.push({x,y,k,mid,end,w:1-Math.max(a,b),a:Math.abs(a-b),q:Math.min(a,b)});
      }
    }
    const points=new Float32Array([...source,...E,...from,...contacts.flatMap(p=>[p.x,p.y])]);
    const out=new Float32Array(points.length);
    gl.bufferData(gl.ARRAY_BUFFER,points,gl.STATIC_DRAW);
    gl.bufferData(gl.TRANSFORM_FEEDBACK_BUFFER,out.byteLength,gl.DYNAMIC_READ);
    const key=upper?[85,110,173,199,288,350]:[68,75,89,96,133,134,192,250,261,346,425];
    const previous=new Float32Array(points.length);
    function project(span,angle,wind,live,sweep=false){
      const c=Math.cos(angle),s=Math.sin(angle);
      const facing=Math.sqrt(Math.max(0,1-(span/rest)**2));
      const profile=!upper&&live?Elbow.profile(rest,span,facing):null;
      const width=upper?1:profile?.breadth??1.07;
      const joint=[477,612],tip=[joint[0]+span*c,joint[1]+span*s];
      const m=bone(E,from,joint,tip,width);
      const tangent=profile?bone(E,W,[tip[0]-rest*profile.tip*c,tip[1]-rest*profile.tip*s],tip,width):m;
      gl.uniformMatrix3fv(transform,false,m);
      const air=new Proxy({},{get:()=>wind});
      const label=[name,span,angle,wind,live].join(' ');
      Elbow.bind(gl,program,name,air,1.5,profile);
      Elbow.textile(gl,live,()=>{
        gl.beginTransformFeedback(gl.POINTS);
        gl.drawArrays(gl.POINTS,0,points.length/2);
        gl.endTransformFeedback();
      });
      gl.getBufferSubData(gl.TRANSFORM_FEEDBACK_BUFFER,0,out);
      if(gl.getError()||gl.getParameter(gl.SAMPLER_BINDING)!==sentinel)throw Error('GL state '+label);
      poses++;
      function check(a,b,c){
        const ex=out[b]-out[a],ey=out[b+1]-out[a+1];
        const det=ex*(out[c+1]-out[a+1])-ey*(out[c]-out[a]);
        if(!(det>0))throw Error('Inverted triangle '+label+' at '+a);
        triangles++;
      }
      for(let j=0;j<ny-1;j++)for(let i=0;i<nx-1;i++){
        const a=2*(j*nx+i);
        check(a,a+2,a+2+2*nx);check(a,a+2+2*nx,a+2*nx);
      }
      const p=source.length;
      const pivot=Math.hypot(out[p+2]-tip[0],out[p+3]-tip[1]);
      worst=Math.max(worst,Math.hypot(out[p]-joint[0],out[p+1]-joint[1]));
      if(upper)shoulder=Math.max(shoulder,pivot);
      else if(!profile?.open)worst=Math.max(worst,pivot);
      for(let j=0;j<contacts.length;j++){
        const {x,y,k,mid,end,w,a,q}=contacts[j],t=p+4+2*j;
        const u=tip[0]+tangent[0]*(x-W[0])+tangent[3]*(y-W[1]);
        const v=tip[1]+tangent[1]*(x-W[0])+tangent[4]*(y-W[1]);
        const px=w*out[k]+a*out[mid]+q*out[end],py=w*out[k+1]+a*out[mid+1]+q*out[end+1];
        lip=Math.max(lip,Math.hypot(u-out[t],v-out[t+1]));
        ink=Math.max(ink,Math.hypot(u-px,v-py));
      }
      for(let i=0;i<p;i+=2){
        // Dragging, upper arms and uncompressed sleeves keep the
        // original joint falloff even under transverse gusts.
        if(!profile||profile.blend===0){
          const d=(E[0]-points[i])*ax+(E[1]-points[i+1])*ay;
          const along=(out[i]-joint[0])*c+(out[i+1]-joint[1])*s;
          const expected=d*(span/rest+(1-span/rest)*Math.exp(Math.min(0,-d)/32));
          axial=Math.max(axial,Math.abs(along-expected));
        }
        if(sweep&&span>key[0])step=Math.max(step,Math.abs(previous[i]-out[i]));
        // The original curved lip reaches about 26 px inside the wrist.
        // Include its ink and the adjacent 10 px of lining.
        if(!name.startsWith('袖口')||profile?.open)continue;
        const x=points[i]-W[0],y=points[i+1]-W[1];
        if(x*ax+y*ay>36||Math.abs(x*ay-y*ax)>80)continue;
        const dx=tip[0]+tangent[0]*x+tangent[3]*y-out[i];
        const dy=tip[1]+tangent[1]*x+tangent[4]*y-out[i+1];
        worst=Math.max(worst,Math.hypot(dx,dy));
      }
      if(sweep)previous.set(out);
    }
    // Sweep every integer length and exercise sharp elbows at multiple
    // camera angles. Repeat without tracking as an independent control.
    for(let span=key[0];span<=key.at(-1);span++)project(span,0,0,true,true);
    for(const span of key)for(const angle of [0,1.56,3.67,-.96,-2.16]){
      for(const wind of [-1,0,1]){
        project(span,angle,wind,true);
        if(!upper)project(span,angle,wind,false);
      }
    }
  }
  if(!(step<2))throw Error('Axial jump across consecutive lengths '+step);
  if(!(axial<.001))throw Error('Rest shape drift '+axial);
  // Account for the small tail of the elbow easing at the inner edge.
  if(!(worst<.02))throw Error('Sleeve seam drift '+worst);
  if(!(lip<.02&&ink<.1))throw Error('Wrist contact drift '+lip+' mesh '+ink);
  // The upper cap decays exponentially into the shoulder underlay.
  if(!(shoulder<.05))throw Error('Shoulder drift '+shoulder);
  // Render the same sleeve atlas and triangle indices that the stage uses.
  // A horizontal forearm makes the silk and gold widths directly measurable
  // on either side of the wrist, clear of the palm. Two samples per unit.
  gl.disable(gl.RASTERIZER_DISCARD);
  gl.bindSampler(0,null);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);
  gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  const cloth=await Promise.all(data.layers.filter(l=>l.name.startsWith('宽袖')||
    l.name.startsWith('袖口')).map(l=>loadLayer(l)));
  gl.enableVertexAttribArray(1);
  const pixels=new Uint8Array(canvas.width*canvas.height*4);
  // Use continuous runs of opaque silk and gold instead of a bounding
  // box. Count the dark diamond only when gold brackets both of its sides.
  const wrist=[210,canvas.height/4];
  function stripe(y,opening){
    let silk=0,gold=0,whiteRun=0,goldRun=0;
    let core=0,black=0,seenGold=false;
    // Exclude the far rim even where it curves beyond the wrist.
    const stop=y>=opening.start&&y<=opening.end?opening.rows[y].first-1:2*wrist[0];
    for(let x=stop;x>=0;x--){
      const i=(y*canvas.width+x)*4;
      const r=pixels[i],g=pixels[i+1],b=pixels[i+2],opaque=pixels[i+3]>222;
      // The lilac fold in the painted silk reaches RGB (176,155,180).
      // Include that shade without treating the warm gold as more silk.
      whiteRun=opaque&&Math.min(r,g,b)>150&&Math.abs(r-b)<25?whiteRun+1:0;
      goldRun=opaque&&r>170&&g>124&&r-b>34&&g-b>7?goldRun+1:0;
      if(goldRun===2){
        if(seenGold)core=Math.max(core,black);
        seenGold=true;black=0;
      }
      if(seenGold&&opaque&&Math.max(r,g,b)<124)black++;
      silk=Math.max(silk,whiteRun);
      gold=Math.max(gold,goldRun);
    }
    return [silk/2,gold/2,core/2];
  }
  function median(opening,direction,from,to,index){
    const values=[];
    for(let j=2*from;j<2*to;j++)values.push(stripe(canvas.height/2+direction*j,opening)[index]);
    values.sort((a,b)=>a-b);
    return (values[values.length/2-1]+values[values.length/2])/2;
  }
  // The original lining is wine-red. Trace the longest opaque wine run
  // on each row and follow only adjacent, overlapping runs from the wrist.
  // This excludes the brown decorative strokes elsewhere on the sleeve.
  function aperture(){
    const rows=[];
    for(let y=0;y<canvas.height;y++){
      let first=0,last=-1,run=0;
      for(let x=canvas.width-1;x>=2*(wrist[0]-40);x--){
        const i=(y*canvas.width+x)*4;
        const r=pixels[i],g=pixels[i+1],b=pixels[i+2];
        const wine=pixels[i+3]>220&&r>=76&&r<150&&r-g>25&&Math.abs(g-b)<17;
        run=wine?run+1:0;
        if(run>last-first+1){first=x;last=x+run-1}
      }
      rows.push({first,last,len:(last-first+1)/2});
    }
    const centre=canvas.height/2;
    let start=centre,end=centre;
    function connected(a,b){
      return b&&b.len>=1&&Math.max(a.first,b.first)<=Math.min(a.last,b.last);
    }
    while(connected(rows[start],rows[start-1]))start--;
    while(connected(rows[end],rows[end+1]))end++;
    const visible=rows.slice(start,end+1),width=visible.length/2;
    function band(a,b){
      const values=visible.slice(Math.floor(visible.length*a),Math.ceil(visible.length*b))
        .map(r=>r.len).sort((a,b)=>a-b);
      return values[Math.floor(values.length/2)];
    }
    const depth=band(.4,.6),ratio=depth/width;
    const wing=Math.min(band(.1,.25),band(.75,.9));
    const area=visible.reduce((s,r)=>s+r.len,0)/2;
    const reach=Math.min(centre-start,end-centre)/2;
    return {width,depth,ratio,wing,area,reach,rows,start,end};
  }
  const frontal={width:Infinity,depth:Infinity,ratio:Infinity,wing:Infinity,area:Infinity};
  let paintedGap=0;
  const minimum={silk:Infinity,gold:Infinity,piping:Infinity,core:Infinity};
  for(let side=0;side<2;side++){
    const suffix=side?'L':'R',[,,E,,W]=model.anchors[side];
    const rest=Math.hypot(W[0]-E[0],W[1]-E[1]),tip=wrist;
    const air=new Proxy({},{get:()=>0});
    for(const span of [68,75,80,89,96,110,133,150,170,200,240,300,346,425]){
      const facing=Math.sqrt(Math.max(0,1-(span/rest)**2));
      const profile=Elbow.profile(rest,span,facing);
      const m=bone(E,W,[tip[0]-span,tip[1]],tip,profile.breadth);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniformMatrix3fv(transform,false,m);
      Elbow.textile(gl,true,()=>{
        for(const name of ['宽袖','袖口']){
          const layer=cloth.find(l=>l.name===name+suffix);
          Elbow.bind(gl,program,layer.name,air,1,profile);
          gl.bindBuffer(gl.ARRAY_BUFFER,layer.points);
          gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,4*layer.step);
          gl.bindBuffer(gl.ARRAY_BUFFER,layer.mesh.uv);
          gl.vertexAttribPointer(1,2,gl.FLOAT,false,0,0);
          gl.bindTexture(gl.TEXTURE_2D,layer.texture);
          gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,layer.mesh.idx);
          gl.drawElements(gl.TRIANGLES,layer.mesh.count,layer.mesh.type,0);
        }
      });
      gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
      if(gl.getError())throw Error('Sleeve render failed');
      const opening=aperture();
      let actual=0;
      const target=bone(E,W,[tip[0]-rest*profile.tip,tip[1]],tip,profile.breadth);
      for(let t=-25;t<=25;t++){
        const [x,y]=nearEdge(side,t);
        const X=target[0]*x+target[3]*y+target[6];
        const Y=target[1]*x+target[4]*y+target[7];
        const row=opening.rows[Math.floor(Y*2)];
        actual=Math.max(actual,Math.abs(X-row.first/2));
      }
      paintedGap=Math.max(paintedGap,actual);
      // A disconnected half or a thin dark line must not count as an open
      // sleeve. Evaluate the aperture independently of the trim thickness.
      if(span<=150){
        const {width,depth,ratio,wing,area,reach}=opening;
        const front=span<=96;
        if(!(reach>=30&&width>=82&&depth>=(front?35:24)&&ratio>=(front ? .30 : .22)
             &&wing>=(front?25:16)&&area>=(front?2600:1900)))
          throw Error('Flat or broken lining '+[suffix,span,width,depth,ratio,wing,area,reach]);
        if(front)for(const part of Object.keys(frontal)){
          frontal[part]=Math.min(frontal[part],opening[part]);
        }
      }
      // At 28–52 units from the centre use the narrower of the two ends.
      // The diamond occupies 12–24 on the opposite side to the piping.
      const sign=side?-1:1;
      const widths={
        silk:Math.min(median(opening,1,28,52,0),median(opening,-1,28,52,0)),
        gold:Math.min(median(opening,1,28,52,1),median(opening,-1,28,52,1)),
        piping:median(opening,-sign,12,24,1),core:median(opening,sign,12,24,2)
      };
      for(const [part,limit] of Object.entries({silk:17,gold:5,piping:3,core:5})){
        const value=widths[part];
        if(!(value>=limit))throw Error([suffix,span,part,value,'below',limit].join(' '));
        minimum[part]=Math.min(minimum[part],value);
      }
    }
  }
  if(!(paintedGap<2))throw Error('Visible lip drift '+paintedGap);
  return {poses,triangles,axial,worst,shoulder,step,minimum,lip,ink,paintedGap,frontal};
}
"""


def main():
    html = (SOURCE.parent / "01_Player/Handcap.html").read_text(encoding="utf-8")
    raw = html.split('<script id="model" type="application/json">', 1)[1].split("</script>", 1)[0]
    model = json.loads(raw)
    layers = [
        {k: layer[k] for k in ("name", "nx", "ny", "poses", "image")}
        for layer in model["layers"]
        if layer["name"].startswith(("上臂", "宽袖", "袖口"))
    ]
    assert len(layers) == 8
    dance = (SOURCE / "dance.js").read_text(encoding="utf-8")
    bone = dance[dance.index("function bone(") : dance.index("function drive(")]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
        page = browser.new_page()
        page.add_script_tag(content="let model,gl;const meshes=new Map();" + bone)
        page.add_script_tag(content=(SOURCE / "mesh.js").read_text(encoding="utf-8"))
        page.add_script_tag(content=(SOURCE / "elbow.js").read_text(encoding="utf-8"))
        result = page.evaluate(CHECK, {"anchors": model["anchors"], "layers": layers})
        browser.close()
    print(result)


if __name__ == "__main__":
    main()
