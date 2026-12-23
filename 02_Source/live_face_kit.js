// The drawing half of the optional expressions pack (see live_face.py). It is
// downloaded, never inlined, and runs beside the player's own face painter:
// the player swaps in this painter and shader while the pack is on, and back
// to its own when it is off or fails.
//
// Free names come from the parts live_face.py places above this one:
// faceOffsets, bindFaceOffsets and Flesh (09_Face mesh.js), FaceSurface and
// Expressions (the player's own, patched), and drawFx (symbols and tears).
async function createFaceKit(window,{gl,program,canvas,layers,reference}){
  const face=await Expressions.create(gl,layers,reference);
  // A second landmark table: the player's own marks plus the tear path.
  const surface=FaceSurface.create(layers);
  const flex=new Map();
  for(const layer of layers){
    if(layer.scope!=='face')continue;
    const bind=bindFaceOffsets(layer,layer.poses);
    if(bind)flex.set(layer.name,bind);
  }
  const fleshAt=gl.getUniformLocation(program,'flesh'),moodAt=gl.getUniformLocation(program,'mood');
  window.fine=window.fineKit;
  if(gl.getError()!==gl.NO_ERROR)throw Error('新表情的图层没有准备好');

  // Symbols and tears are painted on a square canvas over her face, 392
  // drawing units wide, the size they were designed at.
  const SIZE=960,SPAN=392;
  const top=document.createElement('canvas'),ink=top.getContext('2d');
  const shot=document.createElement('canvas'),copy=shot.getContext('2d');
  top.width=top.height=shot.width=shot.height=SIZE;
  top.id='face-marks';top.setAttribute('aria-hidden','true');top.hidden=true;
  canvas.after(top);
  window.fxFace=shot;

  let sample=null,shown=null,offsets=null,view=null,points=null,veil=0,tongue=null;
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
  // The 嘴巴开合 slider adds to the solved mouth and the microphone opens it,
  // as they do with the usual face.
  function trimmed(face,mouth,heard){
    const q={...face.l2d},m=mouth/100,more=Math.max(27.5*heard-q.h,0)+27*m;
    if(!more)return face;
    q.h=clamp(q.h+more,0,28.5);if(q.h<.35)q.h=0;
    if(more>0){q.g=Math.max(q.g,Math.min(1,more/14)*(1-q.c));q.t=Math.max(q.t,Math.min(.18*q.h,4.5))}
    q.t=Math.min(q.t,.45*q.h+.2);
    return {...face,l2d:q};
  }
  window.faceAt=id=>{
    if(!points)points=surface.project(view.x,view.y,view.roll,0,0,face.landmarks);
    const p=points[id],r=view.root,k=SIZE/SPAN;
    return p?[(r[0]*p[0]+r[3]*p[1]+r[6]-view.left)*k,(r[1]*p[0]+r[4]*p[1]+r[7]-view.top)*k]:null;
  };

  const kit={
    face,
    // One solved frame: {face, gazeX, gazeY}.
    feed(next){sample=next},
    get sample(){return sample},
    // Channels for the painter. Gaze only offsets the head turn here; the
    // eyes themselves are placed by the solved frame.
    channels(params,heard){return shown=trimmed(sample.face,params.mouth,heard)},
    // Before the layers. No view: a thumbnail, drawn with the pack idle.
    begin(next){
      view=next;points=null;veil=0;tongue=null;
      offsets=view&&faceOffsets(shown);
      const fx=view&&shown.fx||{};
      gl.uniform4f(moodAt,fx.red||0,fx.blue||0,0,0);
      if(!view)return;
      Flesh.turn(view.x,view.y);
      const {root,crop}=view;
      view.left=root[0]*483+root[3]*410+root[6]-SPAN/2;
      view.top=root[1]*483+root[4]*410+root[7]-202;
      const k=canvas.width/crop[2];
      view.region=[(view.left-crop[0])*k,(view.top-crop[1])*k,SPAN*k,SPAN*k];
      window.fxCrop=view.region;
    },
    // Inside each layer's draw, after the player has bound it.
    layer(name){
      gl.disableVertexAttribArray(6);
      gl.uniform3f(fleshAt,0,0,veil?-veil:0);
      const bend=offsets&&flex.get(name);
      if(bend)bend(offsets);
      if(tongue!==null){
        gl.vertexAttrib2f(5,offsets?.[8]||0,(offsets?.[9]||0)+tongue);
        gl.bindTexture(gl.TEXTURE_2D,face.get('舌'));
      }
    },
    before(name){
      if(view&&name==='刘海'&&(shown.fx.tear>.03||shown.fx.sweat>.03))window.fxUnder(canvas);
    },
    after(name,paint){
      if(!view)return;
      // A strongly moved brow shows faintly through the fringe.
      if(name==='刘海'&&shown.fx.brow>.02){
        veil=.7*Math.min(1,shown.fx.brow);
        paint('眉R');paint('眉L');veil=0;
      }
      if(name==='微笑'&&face.get('舌位')!=null){
        tongue=face.get('舌位');paint(name);tongue=null;
      }
    },
    // After the whole portrait is drawn.
    finish(){
      const f=view&&shown.fx;
      if(!f||!(f.tear>.03||f.vein>.03||f.steam>.03||f.sweat>.03||f.spiral>.03)){
        if(!top.hidden){top.hidden=true;ink.clearRect(0,0,SIZE,SIZE)}
        return;
      }
      if(f.tear>.02){
        copy.clearRect(0,0,SIZE,SIZE);
        copy.drawImage(canvas,...view.region,0,0,SIZE,SIZE);
      }
      ink.clearRect(0,0,SIZE,SIZE);
      drawFx(ink,f,view.tilt,shown.clock);
      const [x,y,w]=view.region,sx=canvas.clientWidth/canvas.width,sy=canvas.clientHeight/canvas.height;
      Object.assign(top.style,{left:canvas.offsetLeft+x*sx+'px',top:canvas.offsetTop+y*sy+'px',
        width:w*sx+'px',height:w*sy+'px'});
      top.hidden=false;
    },
    hide(){top.hidden=true;gl.disableVertexAttribArray(6)},
    marks:top
  };
  Object.defineProperty(kit,'view',{get:()=>view});
  return kit;
}
