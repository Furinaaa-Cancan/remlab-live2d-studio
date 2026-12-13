// Posed 3D landmarks and rest data share the same units and handedness.
// Positive Z points away from the camera. No screen-space angle is involved.
const GloveSkin=(()=>{
  'use strict';
  const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
  const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const unit=v=>{
    const s=1/Math.max(1e-9,Math.hypot(...v));
    return [s*v[0],s*v[1],s*v[2]];
  };
  const rotate=(r,v)=>[0,1,2].map(i=>r[0][i]*v[0]+r[1][i]*v[1]+r[2][i]*v[2]);

  // Parallel transport the parent's transverse axes. A straight finger has
  // no well-defined bending plane, but always inherits a stable roll here.
  function aim(r,axis,target){
    const a=unit(rotate(r,axis)),b=unit(target);
    const v=cross(a,b),den=1+dot(a,b);
    if(den<1e-7){
      // An exact reversal is ambiguous. Pick a transverse axis in palm space.
      const hinge=unit(cross(a,Math.abs(dot(a,r[2]))<.9?r[2]:r[1]));
      return r.map(u=>u.map((x,i)=>2*hinge[i]*dot(hinge,u)-x));
    }
    return r.map(u=>{
      const d=cross(v,u),e=cross(v,d);
      return [u[0]+d[0]+e[0]/den,u[1]+d[1]+e[1]/den,u[2]+d[2]+e[2]/den];
    });
  }

  function create(side){
    const rest=side.joints,vertices=Float32Array.from(side.vertices);
    const bones=Uint8Array.from(side.bones),weights=Float32Array.from(side.weights);
    const matrices=new Float64Array(16*12),output=new Float32Array(vertices.length);
    const span=Math.hypot(...sub(rest[0],rest[9]));
    const across=rest[17][0]>rest[5][0]?[17,5]:[5,17];

    // One palm transform and three transforms per finger. Only longitudinal
    // scale follows a changed phalanx length. Thickness follows the palm.
    function bind(bone,r,scale,origin,pos,axis,target){
      const m=matrices;
      for(let row=0;row<3;row++){
        const i=12*bone+4*row;
        m[i]=scale*r[0][row];m[i+1]=scale*r[1][row];m[i+2]=scale*r[2][row];
        if(axis){
          const diff=(target[row]-m[i]*axis[0]-m[i+1]*axis[1]-m[i+2]*axis[2])/dot(axis,axis);
          m[i]+=diff*axis[0];m[i+1]+=diff*axis[1];m[i+2]+=diff*axis[2];
        }
        m[i+3]=pos[row]-m[i]*origin[0]-m[i+1]*origin[1]-m[i+2]*origin[2];
      }
    }

    // Reuse the buffer for each successive pose of this hand.
    function deform(joints){
      const down=sub(joints[0],joints[9]),scale=Math.hypot(...down)/span;
      const y=unit(down),z=unit(cross(sub(joints[across[0]],joints[across[1]]),y));
      const palm=[cross(y,z),y,z];
      bind(0,palm,scale,rest[0],joints[0]);
      let bone=1;
      for(let base=1;base<=17;base+=4){
        let r=palm;
        for(let j=base;j<base+3;j++){
          const axis=sub(rest[j+1],rest[j]),to=sub(joints[j+1],joints[j]);
          r=aim(r,axis,to);
          bind(bone++,r,scale,rest[j],joints[j],axis,to);
        }
      }
      const m=matrices;
      for(let v=0,k=0;v<vertices.length;v+=3,k+=4){
        const x=vertices[v],y=vertices[v+1],z=vertices[v+2];
        let tx=0,ty=0,tz=0;
        for(let j=k;j<k+4;j++){
          const w=weights[j];
          if(!w)break;
          const i=bones[j]*12;
          tx+=w*(m[i]*x+m[i+1]*y+m[i+2]*z+m[i+3]);
          ty+=w*(m[i+4]*x+m[i+5]*y+m[i+6]*z+m[i+7]);
          tz+=w*(m[i+8]*x+m[i+9]*y+m[i+10]*z+m[i+11]);
        }
        output[v]=tx;output[v+1]=ty;output[v+2]=tz;
      }
      return output;
    }
    return {deform};
  }
  return {create};
})();
