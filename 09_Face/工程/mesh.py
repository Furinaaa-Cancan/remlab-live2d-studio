"""为试验播放器注入局部面部网格。输入位移以中立原画像素计，左右均按画面。"""
from pathlib import Path
import json
import flesh

# 三渲二。法线来自三维的肉，光固定在镜头左上方，跟着头转的只有脸。
# 平脸朝前时正好是原画的亮部，不改颜色；有坡度的地方才分出暗部、过渡、肉缝和高光。
TOON = '''if(skin==0){
   if(flesh.z<0.)base*=-flesh.z;
   if(flesh.z>0.&&base.a>.02){
     vec3 N=normalize(vec3(-hill.xy,1.));
     float a=flesh.x,b=-flesh.y;
     N=vec3(N.x*cos(a)+N.z*sin(a),N.y,N.z*cos(a)-N.x*sin(a));
     N=vec3(N.x,N.y*cos(b)+N.z*sin(b),N.z*cos(b)-N.y*sin(b));
     vec3 L=normalize(vec3(-.30,-.50,.81));
     float s=dot(N,L);
     vec3 c=base.rgb/base.a;
     float skinTone=smoothstep(.62,.80,dot(c,vec3(.3,.59,.11)));
     float dark=1.-smoothstep(.27,.44,s), soft=1.-smoothstep(.38,.80,s);
     float fold=smoothstep(.10,1.1,hill.z);
     vec3 shade=mix(vec3(1.),vec3(1.,.90,.885),soft*.85)*mix(vec3(1.),vec3(.975,.865,.862),dark*.8)*mix(vec3(1.),vec3(.965,.83,.81),fold*.6);
     c*=mix(vec3(1.),shade,skinTone);
     vec3 H=normalize(L+vec3(0.,0.,1.));
     float shine=smoothstep(.976,.996,dot(N,H))*smoothstep(.50,.80,hill.w)*skinTone;
     c=mix(c,vec3(1.,.985,.965),shine*.75);
     // 脸色：气红从脸颊往上漫，吓青从额头往下压，带几道竖线
     float hot=mood.x*(.16+.84*exp(-pow((world.y-476.)/43.,2.))*(.42+.58*smoothstep(12.,78.,abs(world.x-484.))));
     c*=mix(vec3(1.),vec3(1.,.690,.665),hot*.66*skinTone);
     float cold=mood.y*(1.-smoothstep(330.,475.,world.y));
     c*=mix(vec3(1.),vec3(.66,.72,.93),cold*.85*skinTone);
     float bar=abs(fract(world.x/12.5)-.5)*12.5,end=392.+26.*sin(floor(world.x/12.5)*2.4);
     c*=mix(vec3(1.),vec3(.52,.55,.80),mood.y*.6*(1.-smoothstep(.5,1.2,bar))*(1.-smoothstep(end-22.,end,world.y))*skinTone);
     base.rgb=c*base.a;
   }
   frag=base;return;}'''


def patch(html: str) -> str:
    """接收 render_face.player(expressions) 的结果。保持原始着色器与图层顺序。"""
    source = Path(__file__).with_suffix('.js').read_text(encoding='utf-8')
    source = source.replace('/*FLESH*/', json.dumps(flesh.payload()))
    changes = {
        'async function loadLayer(layer,shared){':
            source + '\nasync function loadLayer(layer,shared){',
        ' if(layer.field)res.flow=motionField(layer);':
            ''' if(scope==='face')res.flex=bindFaceOffsets(layer,vertices);
 if(layer.field)res.flow=motionField(layer);''',
        ' function paint(name,matrix=identity,front=0,shape=null){':
            ''' const localFace=capture&&faceOffsets(tracked.face);
 function paint(name,matrix=identity,front=0,shape=null){''',
        '   else {gl.disableVertexAttribArray(5);gl.vertexAttrib2f(5,0,0)}':
            '''   else if(localFace&&layer.flex)layer.flex(localFace);
   else {gl.disableVertexAttribArray(5);gl.vertexAttrib2f(5,0,0)}
   if(tongue)gl.vertexAttrib2f(5,localFace?.[8]||0,(localFace?.[9]||0)+tongue);''',
        "gl.bindTexture(gl.TEXTURE_2D,face.get(name)||texture);":"gl.bindTexture(gl.TEXTURE_2D,tongue?face.get('舌'):face.get(name)||texture);",
    }
    changes |= {
        'in vec2 p00,p10,p01,p11,uv,offset;': 'in vec2 p00,p10,p01,p11,uv,offset;\nin vec4 slope;out vec4 hill;',
        "   if(!/^(上臂|宽袖|袖口)/.test(name))paint(name);":
            """   if(name==='刘海'&&(moodFx.tear>.03||moodFx.sweat>.03))window.fxUnder?.(canvas);
   if(!/^(上臂|宽袖|袖口)/.test(name))paint(name);
    // 眉毛动得明显时，隔着刘海也淡淡看得见（二次元立绘的常规画法）
    if(name==='刘海'&&moodFx.brow>.02)for(const b of ['眉R','眉L'])paint(b,identity,0,null,.70*Math.min(1,moodFx.brow));
   if(name==='微笑'&&face.get('舌位')!=null)paint(name,identity,0,null,0,face.get('舌位'));""",
        ' tex=uv;world=xy;': ' tex=uv;world=xy;hill=slope;',
        'in vec2 tex,world;': 'in vec2 tex,world;\nin vec4 hill;uniform vec3 flesh;uniform vec4 mood;',
        ' if(skin==0){frag=base;return;}': TOON,
        "'offset'].forEach((n,i)=>gl.bindAttribLocation(p,i,n));": "'offset','slope'].forEach((n,i)=>gl.bindAttribLocation(p,i,n));",
        " const localFace=capture&&faceOffsets(tracked.face);\n function paint(name,matrix=identity,front=0,shape=null){":
            " const localFace=capture&&faceOffsets(tracked.face);Flesh?.turn(x,y);\n const fleshOn=gl.getUniformLocation(program,'flesh'),moodFx=capture&&tracked.face?.fx||{};gl.uniform4f(gl.getUniformLocation(program,'mood'),moodFx.red||0,moodFx.blue||0,0,0);\n function paint(name,matrix=identity,front=0,shape=null,veil=0,tongue=0){\n   gl.uniform3f(fleshOn,0,0,veil?-veil:0);gl.disableVertexAttribArray(6);",
    }
    for anchor, replacement in changes.items():
        if html.count(anchor) != 1:
            raise ValueError(f'Facecap 面部网格入口已变化 {anchor}')
        html = html.replace(anchor, replacement, 1)
    return html
