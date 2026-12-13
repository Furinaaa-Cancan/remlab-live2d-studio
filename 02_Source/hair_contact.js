// A long lock is a strip of the original painted mesh, including its
// hollow curl. Shift entire rows so contact never tears the loop apart.
const HairContact=(()=>{
  const {min,max,hypot,exp}=Math;
  const unit=t=>min(1,max(0,t));
  function ramp(a,b,x){
    const t=unit((x-a)/(b-a));
    return t*t*(3-2*t);
  }
  // A hanging sleeve supports the lock. A lifted or crossing forearm can
  // pass in front. Measure the projection as well as the wrist height:
  // a bent elbow can be low even while the hand is up at the chest.
  function depth([ex,ey,wx,wy],[ax,ay],sign){
    const drop=wy-ey;
    const down=ramp(40,180,drop)*ramp(190,365,wy-ay)*
      ramp(.28,.77,drop/max(1,hypot(wx-ex,drop)));
    // An elbow above the shoulder puts the entire arm in front of the
    // temple, even on the outside of the shoulder. The wrist moving
    // across the chest only brings the forearm forward.
    const high=ramp(-32,96,ay-ey);
    const across=ramp(26,114,(ax-ex)*sign);
    const lower=1-down*(1-ramp(50,152,(ax-wx)*sign));
    return {upper:max(high,across*lower),lower:max(high,lower)};
  }
  // The lock slides around the side as the forearm comes forward. Use
  // a solid edge along the cloth, never fade through the embroidered band.
  function plane([x,y],[u,v],front,sign){
    const length=max(1,hypot(u-x,v-y)),dx=(u-x)/length,dy=(v-y)/length;
    const a=.18*dx+sign*dy,b=.18*dy-sign*dx;
    const edge=(1-front)*(.18*length+140)-front*140;
    return [a,b,-a*x-b*y-edge];
  }
  // Find each strand's centre of coverage in the bind texture once.
  // The samples then follow the exact nine-view grid and spring offsets.
  function bind({nx,ny},vertices,image){
    const {naturalWidth:w,naturalHeight:h}=image;
    const canvas=document.createElement('canvas');
    canvas.width=w;canvas.height=h;
    const ctx=canvas.getContext('2d');
    ctx.drawImage(image,0,0);
    const alpha=ctx.getImageData(0,0,w,h).data;
    const stride=nx*ny*2;
    const strips=[1,-1].map(sign=>{
      const edges=new Int32Array(ny),bend=new Float32Array(ny);
      for(let row=0;row<ny;row++){
        const y=Math.round((h-1)*row/(ny-1));
        let sum=0,mass=0;
        for(let x=sign>0?w>>1:0;x<(sign>0?w:w>>1);x++){
          const a=alpha[4*(y*w+x)+3];
          sum+=x*a;mass+=a;
        }
        const col=mass?Math.round(sum/mass*(nx-1)/(w-1)):Math.round((.5+sign*.28)*(nx-1));
        edges[row]=2*(row*nx+col);
      }
      // Blend only in the unpainted gap between the two locks.
      const weights=Float32Array.from({length:nx},(_,j)=>ramp(-.16,.16,sign*(j/(nx-1)-.5)));
      return {edges,bend,weights,sign};
    });
    // A soft sleeve capsule. The influence fades once the arm has passed
    // the strand, so folding both elbows in doesn't drag hair across the face.
    function pressure(x,y,a,b,c,d,radius){
      const dx=c-a,dy=d-b;
      const t=unit(((x-a)*dx+(y-b)*dy)/max(1,dx*dx+dy*dy));
      return 1-ramp(5,radius,hypot(x-a-t*dx,y-b-t*dy));
    }
    return (offset,ids,u,v,head,arms,anchors,depths)=>{
      const [c,s,tx,ty]=head;
      const f=[(1-u)*(1-v),u*(1-v),(1-u)*v,u*v];
      for(let side=0;side<2;side++){
        const {edges,bend,weights,sign}=strips[side];
        const [ax,ay]=anchors[side][0],[ex,ey,wx,wy]=arms[side],z=depths[side];
        for(let i=0;i<ny;i++){
          const k=edges[i];
          let x=offset[k],y=offset[k+1];
          for(let j=0;j<4;j++){
            const q=ids[j]*stride+k;
            x+=vertices[q]*f[j];y+=vertices[q+1]*f[j];
          }
          const follow=1-ramp(454,860,y),a=x-483,b=y-531;
          x+=follow*((c-1)*a-s*b+tx);y+=follow*(s*a+(c-1)*b+ty);
          const upper=(1-z.upper)*pressure(x,y,ax,ay,ex,ey,87);
          // Most pressure occurs as the sleeve is tangent to the hair.
          const lower=(1-z.lower)*(1+4*z.lower)*pressure(x,y,ex,ey,wx,wy,119);
          bend[i]=ramp(535,824,y)*max(30*upper,45*lower);
        }
        // Spread the load along the strand in both directions. Attach at
        // the ear and keep the wind and head motion as the resting shape.
        const falloff=exp(-h/((ny-1)*57));
        for(let i=1;i<ny;i++)bend[i]+=falloff*(bend[i-1]-bend[i]);
        for(let i=ny-2;i>=0;i--)bend[i]+=falloff*(bend[i+1]-bend[i]);
        for(let i=0;i<ny;i++){
          const push=-sign*bend[i]*ramp(.12,.38,i/(ny-1));
          for(let j=0,k=i*nx*2;j<nx;j++,k+=2)offset[k]+=weights[j]*push;
        }
      }
    };
  }
  return {depth,plane,bind};
})();
