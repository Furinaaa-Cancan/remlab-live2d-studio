"""GNM lip grids -> monotone, paired upper and lower 2D curves."""
from shared import RUN,ORIGINAL
from geometry import W
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path
from scipy.interpolate import PchipInterpolator

def grid(model,label):
    """Order the 29x5 grid by distances to its two inner commissure corners."""
    group=list(model['vertex_group_names']).index(label)
    ix=np.flatnonzero(model['vertex_groups'][group]>.5)
    T=model['template_vertex_positions'][ix]*1000
    Q=model['quads']
    edges=np.c_[Q.ravel(),np.roll(Q,-1,1).ravel()]
    sub=edges[np.isin(edges,ix).all(1)]
    i,j=np.searchsorted(ix,sub).T
    G=csr_matrix((np.ones(len(i)),(i,j)),shape=(len(ix),len(ix)))
    G=G.maximum(G.T)
    corners=np.where(G.getnnz(axis=1)==2)[0]
    assert len(corners)==4 and len(ix)==145
    c=[]
    for s in (+1,-1):
        ends=corners[s*T[corners,0]>0]
        c.append(ends[T[ends,2].argmin()])
    r,l=shortest_path(G,directed=False,unweighted=True,indices=c).astype(int)
    col=(28+r-l)//2;row=(r+l-28)//2
    assert np.array_equal(np.sort(29*row+col),np.arange(145))
    return ix[np.argsort(29*row+col)].reshape(5,29)

def raw_lips(src=ORIGINAL):
    E=np.load(src/'expression.npz')['pca']
    with np.load(W/'gnm_head.npz') as m:
        inds=np.stack([grid(m,k) for k in ('upper_lip','lower_lip')])
        basis=m['expression_basis'][:,inds]
        neutral=m['template_vertex_positions'][inds]
    V=neutral+np.einsum('te,efijk->tfijk',E,basis,optimize=True)
    return V*[-1000,-1000,1000],neutral*[-1000,-1000,1000]

def transfer_lips(src=ORIGINAL,first=54,end=264):
    """Fit lip boundaries in screen coordinates without using expression labels."""
    import json
    V,rest=raw_lips(src)
    valid=np.array([r['rect'] is not None for r in json.loads((src/'mp.json').read_text())])
    assert len(V)==len(valid) and valid.sum()>=20
    # A missing detection or a blink must not drive a different mouth pose.
    # Interpolate between valid measurements in the offline sequence.
    ids=np.flatnonzero(valid)
    holes=np.flatnonzero(~valid)
    prev=ids[np.maximum(0,np.searchsorted(ids,holes)-1)]
    nxt=ids[np.minimum(len(ids)-1,np.searchsorted(ids,holes))]
    alpha=np.clip((holes-prev)/np.maximum(1,nxt-prev),0,1).reshape(-1,1,1,1,1)
    V[holes]=V[prev]+alpha*(V[nxt]-V[prev])
    V=gaussian_filter1d(V,.84,axis=0,mode='nearest')
    # Dynamic 3D corners and lip boundaries. The back two rows define the
    # air passage. The middle and outer rows constrain projected width and
    # curvature. Pair adjacent columns in anatomical order so they cannot flip.
    x=V[:,:,1:4,:,0].mean(axis=(1,2))
    upper=V[:,0,:2,:,1].max(1)
    lower=V[:,1,:2,:,1].min(1)
    center=(upper+lower)*.5
    rim=V[:,:,2,:,1].mean(axis=1)
    mid=.76*center+.24*rim
    gap=lower-upper
    measure=gap[:,10:19].mean(1)
    width=x[:,-1]-x[:,0]
    depth=V[:,:,2,9:20,2].mean((1,2))
    med=lambda a:np.median(a[valid],axis=0)
    resting=valid & (measure<=max(.8,np.percentile(measure[valid],28)))
    # Clamp calibration constants to plausible distances on the average head.
    # A quiet clip should not expand noise into a full open vowel.
    residual=np.clip(np.median(gap[resting],axis=0),-.25,.65)
    ref=np.clip(med(width),47,53)
    # A neutral GNM head already has corners below the middle of its lips.
    # Remove this resting curvature, with a bounded correction from the quiet
    # part of this performance. Preserve real differences between the sides.
    r=.38*(rest[0,:2,:,1].max(0)+rest[1,:2,:,1].min(0))+.24*rest[:,2,:,1].mean(0)
    r-=r[14]
    quiet=np.median((mid-mid[:,14:15])[resting],axis=0)
    neutral=.85*r+.32*np.clip(quiet-r,-1.3,1.3)
    spread=np.percentile(measure[valid],97)-np.percentile(measure[valid],8)
    activity=np.clip((spread-1.)/3.,0,1)
    gain_y=1+activity*(28/np.clip(np.percentile(measure[valid],97),10.5,29)-1)
    width_span=np.percentile(width[valid],95)-np.percentile(width[valid],5)
    gain_x=1.32+.65*activity*np.clip((12-width_span)/7,0,1)
    # Projection along Z narrows the stylized mouth when the lips move forward.
    w=np.clip(47+gain_x*(width-ref)-.63*(depth-med(depth)),29,69)
    horizontal=V[:,:,1:4,10:19,0].mean((1,2,3))
    offset_x=np.clip(.72*(x[:,0]+x[:,-1]-med(x[:,0]+x[:,-1]))+.48*(horizontal-med(horizontal)),-5,5)
    offset_y=np.clip(.78*(mid[:,14]-med(mid[:,14])),-4.6,5.5)
    # Filter in the physical lip grid before sampling at equal horizontal
    # spacing. Shape-preserving interpolation avoids ringing at the corners.
    target=np.linspace(-1,1,29)
    tracks=[];wire=[]
    for i in range(len(V)):
        step=np.maximum(.12,np.diff(x[i]))
        u=np.r_[0.,np.cumsum(step)]
        u=u/u[-1]*2-1
        m=mid[i]-mid[i,14]-neutral
        h=np.maximum(0,gap[i]-residual-.43)
        h*=np.clip((measure[i]-.15)/.85,0,1)
        # No interior is visible at the two meeting points.
        h[[0,-1]]=0
        height=PchipInterpolator(u,h)(target)*gain_y
        height=np.maximum(height,0)
        height*=min(1.,30/max(1.,height.max()))
        centerline=PchipInterpolator(u,m)(target)
        # Retain the high corners of a broad smile even when the jaw opens.
        # Smooth along the lip, never between the upper and lower curves.
        c=gaussian_filter1d(1.68*centerline,.79,mode='nearest')
        # When the corners pull apart and rise, carry the motion into
        # the outside third of the drawn mouth. Keep its asymmetry.
        reach=np.clip((w[i]-45)/13,0,1)
        lift=np.interp(target,[-1.,1.],np.clip(-c[[0,-1]]*.44,0,4.6))
        c-=reach*lift*target**2
        c=np.clip(c,-13.8,9.5)
        height=gaussian_filter1d(height,.76,mode='nearest')
        c-=c[14]
        # Bound the two envelopes symmetrically within the artwork.
        c=np.clip(c,-20+height/2,20-height/2)
        tracks.append([c,height])
        wire.append(np.round(V[i,:,:,:,[0,1]].transpose(1,2,3,0).reshape(-1,2),3))
    t=gaussian_filter1d(np.array(tracks),.59,axis=0,mode='nearest')
    t[:,1,[0,-1]]=0
    t[:,1]=np.where(t[:,1]<.14,0,t[:,1])
    f=t[:,0]-t[:,1]/2;g=t[:,0]+t[:,1]/2
    assert (f<=g).all() and np.isfinite(t).all() and np.max(np.abs(t[:,0]))<15
    assert np.allclose(f[:,[0,-1]],g[:,[0,-1]])
    # A single view box for the source mesh preserves motion in x, y and width.
    wire=np.array(wire);ctr=np.median(wire[valid].reshape(-1,2),axis=0)
    uv=(wire-ctr)*10
    result=[]
    for i in range(first,end):
        result.append({'w':round(float(w[i]),3),'top':np.round(f[i],3).tolist(),
            'bottom':np.round(g[i],3).tolist(),'grid':np.rint(uv[i]).astype(int).flatten().tolist()})
    return result,offset_x[first:end],offset_y[first:end]
