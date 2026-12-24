// 三维脸: Google's GNM head in the camera card, moved by the same solved frame
// that drives 新表情. The mesh and its renderer come in their own download,
// after the camera starts and only while the card shows them.
const HeadView=(()=>{
  'use strict';
  const $=id=>document.getElementById(id),screen=$('cam-screen'),canvas=$('cam-head');
  let draw=null,loading=null,next=null,raf=0,then=0,drawn=0,lag=0,cost=0,gap=30;
  // Small windows show only the buttons, so there is nothing to draw into.
  const room=()=>canvas.clientWidth>40;
  async function open(){
    LiveAssets.addPack('head3d');
    const pack=await LiveAssets.unpack('head3d');
    const url=URL.createObjectURL(new Blob([pack.head.code],{type:'text/javascript'}));
    let code;
    try{code=await import(url)}finally{URL.revokeObjectURL(url)}
    draw=code.openHead(pack.binary,pack.head,canvas);
    LiveAssets.ready('head3d');
  }
  function tick(now){
    raf=requestAnimationFrame(tick);
    if(!next||!LiveAssets.stageVisible||!room()){then=now;return}
    const step=Math.min(.25,(now-then)/1000);
    if(now-drawn<gap)return;
    then=drawn=now;
    // A machine that cannot keep up keeps the character, not the extra head.
    lag=step>.12?lag+step:Math.max(0,lag-step);
    if(lag>4)return view.failed(Error('这台设备画不动三维脸'));
    const frame=next(step);
    if(!frame)return;
    const size=Math.min(2,devicePixelRatio||1),w=Math.round(canvas.clientWidth*size),h=Math.round(canvas.clientHeight*size);
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
    const start=performance.now();
    draw(frame);
    cost+=.05*(performance.now()-start-cost);gap=cost>12?62:30;
    screen.classList.add('live');
  }
  const view={
    failed(){},
    get room(){return room()},
    get cost(){return cost},
    get running(){return !!next},
    // `frames(dt)` returns the solved frame to show.
    async start(frames){
      if(!draw)await (loading||=open().finally(()=>{loading=null}));
      next=frames;lag=0;
      if(!raf){then=performance.now();raf=requestAnimationFrame(tick)}
    },
    stop(){
      next=null;cancelAnimationFrame(raf);raf=0;
      LiveAssets.dropPack('head3d');screen.classList.remove('live');
    }
  };
  canvas.addEventListener('webglcontextlost',()=>{draw=null;view.stop()});
  return view;
})();
