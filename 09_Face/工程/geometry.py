"""GNM Head v4 in bind pose. Identity and rigid pose cancel in the displacement."""
from shared import RUN, ORIGINAL
import json,hashlib
import numpy as np
from scipy.ndimage import gaussian_filter1d

W=RUN/'weights'
def load_basis():
    for k,digest in [('gnm_head.npz','89bfb586614cf9baf7afbbe552877d6e96ea9d1877117fb8d01ebca0b0a2fc44'),
            ('head_sparse_68.txt','d8b6066a87ca37c48bcf4d0834542db841709b65cb983e873fa1e441a22219d0')]:
        with (W/k).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError(k)
    with np.load(W/'gnm_head.npz',allow_pickle=False) as data:
        names=list(data['expression_names'].astype(str))
        basis=data['expression_basis']
        template=data['template_vertex_positions']
        # Read the pupil group on the template, not a pixel-measured face.
        ids=data['vertex_groups'][list(data['vertex_group_names']).index('pupils')]>.5
        ids &= template[:,0]>0
        pupil=template[ids,:2].astype(float)
        pupil-=pupil.mean(0)
        pupil_basis=basis[:,ids,:2].astype(float)
        pupil_basis-=pupil_basis.mean(1,keepdims=True)
    assert len(names)==383 and basis.shape==(383,*template.shape)
    expected=json.loads((ORIGINAL/'weights/mapper.json').read_text())['input_expression_names']
    if names!=expected:
        raise ValueError([(n,m) for n,m in zip(names,expected) if n!=m][:5])
    records=np.loadtxt(W/'head_sparse_68.txt')
    triangles=records[:,::2].astype(int)
    weights=records[:,1::2]
    weights/=weights.sum(1,keepdims=True)
    assert weights.shape==(68,3)
    # Use the same 3D samples for the neutral template and for the 383 basis vectors.
    # Google GNM 68 sparse landmarks do not include the malar fat pads.
    # Integrate a small Gaussian patch on each cheek of the template in mm.
    q=template.astype(np.float64)*1000
    cheeks=[]
    for side in (1,-1):
        d2=(((q-[side*48,257,110])/[6.5,8.0,7.0])**2).sum(1)
        v=np.flatnonzero(d2<5)
        w=np.exp(-.5*d2[v])
        assert len(v)>=9
        cheeks.append((v,w/w.sum()))
    def sample(V):
        L=np.einsum('...ijk,ij->...ik',V[...,triangles,:],weights)
        C=np.stack([np.einsum('...jk,j->...k',V[...,v,:],w) for v,w in cheeks],axis=-2)
        # Mirror the performer, as in the original rig. Positive y is down in the image.
        return np.concatenate([L,C],axis=-2)*[-1000,-1000,1000]
    rest,B=sample(template),sample(basis)
    assert rest[45,0]<rest[42,0]<rest[39,0] and rest[27,1]<rest[8,1]
    return rest,B,sample,basis,pupil,pupil_basis

def project(source=ORIGINAL,verify=False):
    rows=json.loads((source/'mp.json').read_text())
    coef=np.load(source/'expression.npz')['pca'].astype(float)
    assert coef.shape==(len(rows),383) and np.isfinite(coef).all()
    rest,B,sample,basis,pupil,pupil_basis=load_basis()
    delta=(coef@B.reshape(383,-1)).reshape(len(rows),70,3)
    if verify:
        # The projected basis must give the same result as full 3D deformation
        # followed by landmark sampling, including cheek patches.
        pick=np.linspace(0,len(rows)-1,7,dtype=int)
        err=max(np.abs(delta[i]-sample(np.einsum('i,ijk->jk',coef[i],basis))).max() for i in pick)
        assert err<1e-5
        print('vertex and projected basis max error in mm',round(err,10))
        print('eye basis energy',np.round([[np.linalg.norm(B[a:a+100,j:j+6]) for j in (36,42)] for a in (0,100)],2))
    valid=np.array([r['rect'] is not None for r in rows])
    # Reject tracking dropouts for calibration and bridge short gaps.
    if valid.sum()<20:raise ValueError('稳定露脸帧太少')
    for i in np.flatnonzero(~valid):
        lo=max(0,i-3);hi=min(len(rows),i+4)
        prev=np.flatnonzero(valid[lo:i])+lo
        nxt=np.flatnonzero(valid[i+1:hi])+i+1
        if len(prev) and len(nxt):
            a,b=prev[-1],nxt[0]
            delta[i]=delta[a]+(delta[b]-delta[a])*(i-a)/(b-a)
    smooth=gaussian_filter1d(delta,.93,axis=0,mode='nearest')
    radii=np.linalg.norm(pupil+np.einsum('te,eij->tij',coef,pupil_basis),axis=2).mean(1)
    return rest,smooth,valid,radii

if __name__=='__main__':
    R,D,V,radii=project(verify=True)
    np.savez_compressed(RUN/'probe.npz',rest=R,delta=D,valid=V)
    for i in (8,26,24,22,44,46,30,48,54,51,57,62,66,68,69):
        print(i,np.round(np.percentile(D[V,i],[5,50,95],axis=0),2).tolist())
