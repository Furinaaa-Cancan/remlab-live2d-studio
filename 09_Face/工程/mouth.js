
    // In the new path the input envelope itself determines the shape.
    // Every output column samples the same five user-supplied art layers.
    const ink=new Float32Array(4),acc=new Float32Array(4);
    const sample=(profile,u)=>{
      const f=clamp(u)*(profile.length-1),i=Math.floor(f);
      return mix(profile[i],profile[Math.min(profile.length-1,i+1)],f-i);
    };
    // Estimate the ink colour and coverage from the original closed mouth.
    // Under-sampled columns at the centre of the artwork share adjacent ink.
    const pigment=[0,0,0];let mass=0;
    for(let i=0;i<closedInk.length;i+=4){
      const a=closedInk[i+3]/255;
      if(a<.4)continue;
      for(let c=0;c<3;c++)pigment[c]+=closedInk[i+c];
      mass+=a;
    }
    for(let c=0;c<3;c++)pigment[c]/=mass;
    const coverage=seam.map((_,x)=>{
      let sum=0;
      for(let y=0;y<h;y++)sum+=closedInk[(y*w+x)*4+3]/255;
      return Math.min(2.25,Math.max(1.22,sum));
    });
    const pen=coverage.map((_,x)=>.18*(coverage[x-2]+coverage[x+2])+.22*(coverage[x-1]+coverage[x+1])+.2*coverage[x]);
    // The lips act as a moving mask. Hold the teeth relative to the
    // upper jaw and the tongue relative to the lower jaw. Expose more
    // of each layer as the gap grows, without stretching either vertically.
    const [upperStroke,lowerStroke,teeth,tongue,cavity]=[58,59,60,61,62].map(id=>{
      art.clearRect(0,0,w,h);put(id);return pixels(art);
    });
    const colors=stroke=>{
      const cols=outline(stroke);
      return cols.map((c,x)=>{
        if(!c.visible)return pigment;
        const tint=new Float32Array(4);
        over(tint,stroke,w,x,c.mid,1);
        return tint[3]>65?[0,1,2].map(i=>255*tint[i]/tint[3]):pigment;
      });
    };
    const topInk=colors(upperStroke),lowInk=colors(lowerStroke);
    const paintLayer=(src,x,y)=>{
      const i=Math.floor(x),k=x-i;
      ink.fill(0);over(ink,src,w,i,y,1);
      const a=ink[0],b=ink[1],c=ink[2],d=ink[3];
      ink.fill(0);over(ink,src,w,i+1,y,1);
      const remain=1-mix(d,ink[3],k)/255;
      acc[0]=acc[0]*remain+mix(a,ink[0],k);
      acc[1]=acc[1]*remain+mix(b,ink[1],k);
      acc[2]=acc[2]*remain+mix(c,ink[2],k);
      acc[3]=acc[3]*remain+mix(d,ink[3],k);
    };
    function contour(p){
      // Morph the boundaries, not two partially transparent mouths.
      legacy(p);
      const ref=outline(pixels(ctx)),i=ref.findIndex(x=>x.visible);
      let j=w-1;while(j>i&&!ref[j].visible)j--;
      if(i<0||j<=i)return null;
      const top=[],bottom=[];
      for(let k=0;k<=28;k++){
        const f=i+(j-i)*k/28,b=Math.floor(f);
        const c=mix(ref[b].mid,ref[Math.min(b+1,j)].mid,f-b)-h*.5+.5;
        const half=Math.max(0,mix(ref[b].half,ref[Math.min(b+1,j)].half,f-b)-1);
        top.push(c-half);bottom.push(c+half);
      }
      return {w:j-i,top,bottom}
    }
    return p=>{
      const dyn=p.geo?.dense;
      if(!dyn||dyn.gain<=0||p.speech)return legacy(p);
      const gain=dyn.gain;
      const old=gain<1?contour(p):null;
      const alpha=old?gain:1;
      const width=Math.max(23,Math.min(71,old?mix(old.w,dyn.w,alpha):47+(dyn.w-47)*gain));
      const cx=.5*w,cy=.5*h;
      const bounds=u=>{
        let top=sample(dyn.top,u),btm=sample(dyn.bottom,u);
        if(old){
          top=mix(sample(old.top,u),top,alpha);btm=mix(sample(old.bottom,u),btm,alpha);
        }else if(gain>1){
          const mid=(top+btm)*.5*gain,rad=Math.min(17,(btm-top)*(.5+.19*(gain-1)));
          top=mid-rad;btm=mid+rad;
        }
        return [cy+Math.max(-21,top),cy+Math.min(21,btm)];
      }
      const [top,bottom]=bounds(.5);
      const aperture=bottom-top,midY=(top+bottom)*.5;
      const smileRise=Math.max(0,midY-(bounds(0)[0]+bounds(1)[0])*.5);
      const teethBottom=top+Math.min(5.4,aperture*.165+smileRise*.22);
      const tongueTop=midY+1.5-.096*aperture;
      const buf=frame.data;buf.fill(0);
      for(let x=0;x<w;x++){
        const u=(x+.5-cx)/width+.5;
        if(u<-.5/width||u>1+.5/width)continue;
        const [t,b]=bounds(u),mid=(t+b)/2,rad=Math.max(0,(b-t)/2);
        const openWeight=lift(.1,1.35,rad);
        const edge=clamp(.5+Math.min(u,1-u)*width);
        const from=Math.max(0,Math.floor(t-4)),to=Math.min(h,Math.ceil(b+4));
        const sourceX=12+clamp(u)*54,closedX=mix(left+1,right-1,clamp(u));
        const sx=38.5+(x+.5-cx)*Math.min(1.65,Math.max(1,46/width));
        const sideDist=(sx-38.5)/19;
        const tip=teethBottom-3.1*sideDist*sideDist;
        const col=lip[Math.round(sourceX)];
        const strokeX=Math.floor(sourceX),blend=sourceX-strokeX;
        const penWidth=sample(pen,closedX/(w-1))*.93;
        for(let y=from;y<to;y++){
          acc.fill(0);
          const dy=y+.5-mid,dist=Math.abs(dy);
          if(openWeight>0){
            const row=y+.5;
            paintLayer(cavity,sourceX,col.mid+dy/(rad+.5)*Math.max(0,col.half-3));
            if(row>tongueTop-2)paintLayer(tongue,sx,Math.min(38,28.6+(row-tongueTop)/.97));
            if(row<tip+1)paintLayer(teeth,sx,Math.max(20.5,24.5+(row-tip)/.83));
            const factor=clamp(rad+.58-dist)*openWeight;
            for(let c=0;c<4;c++)acc[c]*=factor;
          }
          const seamAlpha=clamp((penWidth*.5+.62-dist)/1.24);
          const outlineAlpha=clamp(1.22-Math.abs(dist-rad))*(dy<0?.82:.63);
          const strength=mix(seamAlpha,outlineAlpha,openWeight);
          const color=dy<0?topInk:lowInk;
          for(let c=0;c<3;c++){
            const tint=mix(color[strokeX][c],color[strokeX+1][c],blend);
            acc[c]=edge*mix(acc[c],mix(pigment[c],tint,openWeight*.27),strength);
          }
          acc[3]=edge*mix(acc[3],255,strength);
          write(buf,(y*w+x)*4,acc);
        }
      }
      ctx.clearRect(0,0,w,h);ctx.putImageData(frame,0,0);
      const marks={left:[cx-width*.5,bounds(0)[0]],right:[cx+width*.5,bounds(1)[0]],
        outerTop:[cx,top-1],outerBottom:[cx,bottom+1],innerTop:[cx,top],innerBottom:[cx,bottom]};
      return role=>marks[role];
    };
