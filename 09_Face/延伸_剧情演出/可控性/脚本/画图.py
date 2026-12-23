"""总图：每个动作「写的强度」对「看见几成」。不 import 工程模块。"""
import os;os.environ.setdefault('MPLCONFIGDIR','_tmp/agents/可控性/mpl')
from 分析 import *
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.lines import Line2D
FP='/System/Library/Fonts/Hiragino Sans GB.ttc';fm.fontManager.addfont(FP);plt.rcParams.update({'font.family':fm.FontProperties(fname=FP).get_name(),'axes.unicode_minus':False})
INK,SUB,GRID,BLUE,ORANGE='#1f2933','#5b6673','#e3e7ec','#257de0','#f47230'
# （扫描里的名字，图上的标题，一句话）
GROUP=[('好控','直接写就行，写几成看见几成',[
  ('眉压双','眉压（两边）','0.8 起会带出怒气红脸'),('眉内扬双','眉内扬（两边）','全程成正比'),('眉挑双','眉挑（两边）','0.8 以后略收'),('瞪眼双','瞪眼（两边）','0.9 到顶；0.4 起瞳孔缩小'),
  ('下睑双','下眼皮（两边）','成正比，满幅只有 7 像素'),('嘴角撇双','嘴角撇（两边）','平滑，越写越省力'),('嘴角扬L','嘴角扬（单边）','另一边会跟 1–2 成'),('舌偏+吐舌','舌头偏向','舌头已伸出时才看得见')]),
 ('要过校正表','形状不对，过一遍 calibrate() 就能用',[
  ('眉压L','眉压（只左边）','0.3 以下两边各动一半，表分不开'),('瞪眼L','瞪眼（只左边）','0.4 以下两边各动一半，表分不开'),('闭眼双','闭眼（两边）','0.35–0.65 之间一下合上'),('腮鼓双','鼓腮（两边）','像开关：0.18 起，0.3 就满'),
  ('嘴角扬双','嘴角扬（两边）','0.8 以后反而落回来'),('歪嘴','歪嘴','0.25 以下没反应'),('扯嘴','扯嘴（两边拉开）','满幅只有 4 像素'),('噘嘴','噘嘴','0.7 起眼睛跟着眯上')]),
 ('校正也救不了','表能把长短拉直，但会带出别的东西，要改代码',[
  ('闭眼L','闭眼（只左边）','0.35 以下两眼一起动'),('大张口','大张口','张嘴就带笑；中间露一段牙'),('收圆','收圆','没有收成圆，只是张开'),('吐舌','吐舌','0.66 前只张嘴，看不见舌头')])]
def main():
    ver={}
    for k in (0,1):ver.update(json.loads((TMP/f'验证{k}.json').read_text()))
    XS=np.round(np.arange(.07,1.,.1),2);rows=sum((len(g[2])+3)//4 for g in GROUP);fig=plt.figure(figsize=(16,3.02*rows+4.75),dpi=150,facecolor='white');H=fig.get_figheight();y=H-.55
    T=lambda x,yy,s,**k:fig.text(x,yy/H,s,**k)
    T(.045,y,'桑多涅：写多少，看见多少',fontsize=27,color=INK,weight='bold',va='top');y-=.62
    T(.045,y,'横轴是写给三维头的强度，竖轴是桑多涅脸上看见几成（1＝写 1.0 以内能到的最大幅度）。每条曲线都是单独做、保持 1.7 秒后的稳定值，片段前面垫了定标段。',fontsize=12.5,color=SUB,va='top');y-=.42
    hs=[Line2D([],[],color='#9aa5b1',lw=1.4,ls=(0,(1,2))),Line2D([],[],color=ORANGE,lw=2.4),Line2D([],[],color=BLUE,marker='o',ms=8,lw=0,mec='white'),Line2D([],[],color=SUB,lw=1.6,ls=(0,(5,3)))]
    fig.legend(hs,['理想：写几成看几成','直接写','过校正表之后（用没参与做表的 10 档强度实测）','没写的另一边跟着动了多少'],loc='upper left',bbox_to_anchor=(.038,(y+.04)/H),ncol=4,frameon=False,fontsize=12.5,labelcolor=INK,handlelength=2.6,columnspacing=2.2);y-=.62
    for g,(nm,why,items) in enumerate(GROUP):
        T(.045,y,nm,fontsize=19,color=INK,weight='bold',va='top');T(.045+.0152*len(nm)+.012,y-.075,why,fontsize=13,color=SUB,va='top');y-=.5
        for i,(n,title,say) in enumerate(items):
            r,c=divmod(i,4);w=.2;x0=.045+c*.241;top=y-r*3.02-.62;ax=fig.add_axes([x0,(top-1.95)/H,w,1.95/H]);d=load(n);v,ch=main_of(n,d);L=d['level'];full=v[L<=1].max()
            ax.plot([0,1],[0,1],color='#9aa5b1',lw=1.4,ls=(0,(1,2)),zorder=1)
            if n[-1] in 'LR' and base(n)!=n:
                o=ch[:-1]+{'L':'R','R':'L'}[n[-1]];s=MAIN[base(n)][1];ax.plot(L,s*(d[o][:,AT]-d[o][0,AT])/full,color=SUB,lw=1.6,ls=(0,(5,3)),zorder=2)
            ax.plot(L,v/full,color=ORANGE,lw=2.4,zorder=3,solid_capstyle='round');b,a=np.array(ver[n]['前']),np.array(ver[n]['后']);ax.plot(XS,a,'o',color=BLUE,ms=7,mec='white',mew=1.2,zorder=4)
            ax.set(xlim=(0,1.2),ylim=(-.12,1.12),xticks=[0,.25,.5,.75,1.],yticks=[0,.5,1.]);ax.set_xticklabels(['0','.25','.5','.75','1']);ax.set_yticklabels(['0','半','满']);ax.grid(color=GRID,lw=.8);ax.set_axisbelow(True);ax.tick_params(length=0,labelsize=10.5,labelcolor=SUB)
            for q in ax.spines.values():q.set_visible(False)
            ax.axhline(0,color='#c3cad2',lw=1)
            fig.text(x0,(top+.42)/H,title,fontsize=14.5,color=INK,weight='bold',va='center');fig.text(x0,(top+.17)/H,say,fontsize=11.5,color=SUB,va='center')
            fig.text(x0+w,(top+.42)/H,f'误差 {abs(b-XS).max()*100:.0f}% → {abs(a-XS).max()*100:.0f}%',fontsize=11.5,color=INK,va='center',ha='right')
        y-=((len(items)+3)//4)*3.02+.28
    T(.045,.34,'误差＝0.07–0.97 共 10 档里离理想线最远的一档，占满幅的百分比，左边是直接写，右边是过校正表。没画的：皱鼻满幅只有 1.7 像素，基本看不见；单边只画左边，右边形状一样（鼓腮左边 0.36 起、右边 0.30 起）。',fontsize=11.5,color=SUB,va='center')
    fig.savefig(OUT/'可控性_总图.png',facecolor='white');print(OUT/'可控性_总图.png')
if __name__=='__main__':main()
