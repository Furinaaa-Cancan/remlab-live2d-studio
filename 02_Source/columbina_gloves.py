"""Reuse the Columbina player's wrist-local hand artwork between stage passes."""


def wire_gloves(runtime: str) -> str:
    def replace(old, new):
        nonlocal runtime
        if runtime.count(old) != 1:
            raise ValueError(f"Unexpected Columbina glove source: {old[:65]}")
        runtime = runtime.replace(old, new)

    def through(first, last, new):
        i = runtime.index(first)
        replace(runtime[i:runtime.index(last, i) + len(last)], new)

    # Keep one finished texture per side. The fill/depth pass can use the
    # same scratch buffer for both, even when hair splits the drawing order.
    replace("const hands=rigs.map(mesh),surface=layer(true),art=layer(false);",
            """const hands=rigs.map(mesh),surface=layer(true);
    for(const hand of hands){
      hand.art=layer(false);
      hand.pose=new Float64Array(21*3+4);
    }""")
    replace("   const verts=skin[s].deform(joints);\n", "")
    replace("arm.palmEdge=live.prepare(s,verts,edge);",
            "arm.palmEdge=live.prepare(s,skin[s],joints,edge);")
    replace("  function prepare(s,vertices,bone){", """  function prepare(s,skin,joints,bone){
    // Tracking reuses its arrays. Compare all 21 joint positions in 3D and
    // the linear part of the forearm transform used by project().
    const hand=hands[s],prev=hand.pose;
    let same=!!hand.edge,k=0;
    for(let i=0;i<21;i++){
      for(let j=0;j<3;j++,k++){
        const v=joints[i][j];
        if(prev[k]!==v)same=false;
        prev[k]=v;
      }
    }
    for(const j of [0,1,3,4]){
      if(prev[k]!==bone[j])same=false;
      prev[k++]=bone[j];
    }
    if(same)return hand.edge;
    hand.art.ready=false;
    hand.edge=null;
    hand.edge=projectPalm(s,skin.deform(joints),bone);
    return hand.edge;
  }
  function projectPalm(s,vertices,bone){""")

    # Preserve the original fill, ink and stage shaders. Only the stage
    # transform and cut plane change when a hand crosses a strand of hair.
    start = runtime.index("    function draw(s,x,y,view,root,cut){")
    draw = runtime[start:runtime.index("      const prev=bindings(),program=", start)]
    through(draw, "gl.disable(gl.BLEND);gl.disable(gl.CULL_FACE);gl.disable(gl.SCISSOR_TEST);",
            """    function refresh(hand,width,height,density,unit){
      const art=hand.art,port=gl.getParameter(gl.VIEWPORT);
      const frame=gl.getParameter(gl.DRAW_FRAMEBUFFER_BINDING),buffer=gl.getParameter(gl.ARRAY_BUFFER_BINDING);
      const blend=gl.isEnabled(gl.BLEND),scissor=gl.isEnabled(gl.SCISSOR_TEST);
      try{
        gl.colorMask(true,true,true,true);
        if(blend)gl.disable(gl.BLEND);
        if(scissor)gl.disable(gl.SCISSOR_TEST);""")
    through("        // The stage already uses ONE", "gl.bindTexture(target,art.texture);gl.generateMipmap(target);",
            """      }finally{
        gl.bindFramebuffer(fb,frame);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
        gl.viewport(...port);gl.colorMask(...channels);
        gl.depthFunc(func);gl.depthMask(mask);
        if(blend)gl.enable(gl.BLEND);
        if(scissor)gl.enable(gl.SCISSOR_TEST);
      }
      gl.bindTexture(target,art.texture);gl.generateMipmap(target);
      art.ready=true;
    }
""" + draw + """      const art=hand.art;
      const vao=gl.getParameter(gl.VERTEX_ARRAY_BINDING),texture=gl.getParameter(gl.TEXTURE_BINDING_2D);
      const program=gl.getParameter(gl.CURRENT_PROGRAM),unit=gl.getParameter(gl.ACTIVE_TEXTURE)-gl.TEXTURE0;
      const depth=gl.isEnabled(gl.DEPTH_TEST),cull=gl.isEnabled(gl.CULL_FACE);
      try{
        if(cull)gl.disable(gl.CULL_FACE);
        if(!art.ready)refresh(hand,width,height,density,unit);
        else{
          if(depth)gl.disable(gl.DEPTH_TEST);
          gl.bindVertexArray(quad);gl.bindTexture(target,art.texture);
        }
        gl.useProgram(stage.id);""")
    through("        if(blend)gl.enable(gl.BLEND);\n        if(cull)", "gl.useProgram(program);restore(prev);",
            """        if(cull)gl.enable(gl.CULL_FACE);
        if(depth)gl.enable(gl.DEPTH_TEST);else if(!art.ready)gl.disable(gl.DEPTH_TEST);
        gl.useProgram(program);gl.bindVertexArray(vao);gl.bindTexture(target,texture);""")
    return runtime
