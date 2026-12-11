"use strict";
(async function () {
  const canvas = document.querySelector("#scene");
  const status = document.querySelector(".status");
  try {
    const gl = canvas.getContext("webgl2", { antialias: true, alpha: false });
    if (!gl) throw Error("WebGL 2 is unavailable. Enable graphics acceleration and reopen this file.");
    const vertexSource = `#version 300 es
      layout(location=0) in vec3 position;
      layout(location=1) in vec2 uv;
      layout(location=2) in vec3 normal;
      layout(location=3) in vec4 color;
      uniform vec3 eye, rightDir, upDir, forwardDir;
      uniform float aspect, zoom;
      out vec2 texCoord;
      out vec3 surfaceNormal;
      out vec4 paint;
      out float depth;
      void main() {
        vec3 delta = position-eye;
        depth=dot(delta, forwardDir);
        // Positive view depth, OpenGL clip depths -1 and +1 at 1 and 15000 metres.
        gl_Position=vec4(dot(delta,rightDir)*zoom/aspect, dot(delta,upDir)*zoom,
                         depth*1.00013334-2.00013334,depth);
        texCoord=uv; surfaceNormal=normal; paint=color;
      }`;
    const fragmentSource = `#version 300 es
      precision highp float;
      uniform sampler2D photo;
      uniform bool usePhoto;
      in vec2 texCoord; in vec3 surfaceNormal; in vec4 paint; in float depth;
      out vec4 fragment;
      void main(){
        vec3 n=normalize(surfaceNormal);
        vec3 light=normalize(vec3(-0.45,0.88,-0.24));
        float shade = clamp(dot(n,light),0.,1.);
        vec3 rgb = usePhoto ? texture(photo,texCoord).rgb*(.92+.08*shade)
                            : pow(clamp(paint.rgb*(.72+.28*shade),0.,1.),vec3(1./2.2));
        fragment=vec4(mix(rgb,vec3(.74,.81,.77),smoothstep(1000.,5500.,depth)*.21),usePhoto?1.:paint.a);
      }`;
    function compile(type, source) {
      const shader=gl.createShader(type);
      gl.shaderSource(shader,source); gl.compileShader(shader);
      if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
      return shader;
    }
    const program=gl.createProgram();
    gl.attachShader(program,compile(gl.VERTEX_SHADER,vertexSource));
    gl.attachShader(program,compile(gl.FRAGMENT_SHADER,fragmentSource));
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    const uniforms={};
    for(const key of ["eye","rightDir","upDir","forwardDir","aspect","zoom","usePhoto"]) {
      uniforms[key]=gl.getUniformLocation(program,key);
    }
    const elementWidth={SCALAR:1,VEC2:2,VEC3:3,VEC4:4};
    const fallbackTexture=gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D,fallbackTexture);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,1,1,0,gl.RGB,gl.UNSIGNED_BYTE,new Uint8Array([255,255,255]));
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
    async function loadMesh(tag, textured) {
      const encoded=atob(tag.textContent.trim());
      const bytes=new Uint8Array(encoded.length);
      for(let i=0;i<bytes.length;i++) bytes[i]=encoded.charCodeAt(i);
      const header=new DataView(bytes.buffer);
      if(header.getUint32(0,true)!==0x46546c67 || header.getUint32(8,true)!==bytes.length) throw Error("Invalid GLB envelope");
      const jsonSize=header.getUint32(12,true);
      const doc=JSON.parse(new TextDecoder().decode(bytes.subarray(20,20+jsonSize)));
      const bin=bytes.subarray(28+jsonSize);
      if(doc.nodes.some(n=>n.matrix||n.translation||n.rotation||n.scale)) throw Error("Expected terrain vertices in the local corridor frame");
      let texture=fallbackTexture;
      if(textured) {
        const material=doc.materials[doc.meshes[0].primitives[0].material];
        const image=doc.images[doc.textures[material.pbrMetallicRoughness.baseColorTexture.index].source];
        const view=doc.bufferViews[image.bufferView];
        const imageOffset=view.byteOffset||0;
        const bitmap=await createImageBitmap(new Blob([bin.subarray(imageOffset,imageOffset+view.byteLength)],{type:image.mimeType}), {imageOrientation:"none",colorSpaceConversion:"none"});
        texture=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,texture);
        gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,bitmap);
        gl.generateMipmap(gl.TEXTURE_2D);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
        const ext=gl.getExtension("EXT_texture_filter_anisotropic");
        if(ext) gl.texParameterf(gl.TEXTURE_2D,ext.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(8,gl.getParameter(ext.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
        bitmap.close();
      }
      const vertexBuffer=gl.createBuffer(),indexBuffer=gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER,vertexBuffer);gl.bufferData(gl.ARRAY_BUFFER,bin,gl.STATIC_DRAW);
      gl.bindVertexArray(null);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,indexBuffer);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,bin,gl.STATIC_DRAW);
      const draws=[];
      let grid=null;
      for(const mesh of doc.meshes) for(const part of mesh.primitives) {
        if((part.mode??4)!==4) throw Error("Expected terrain triangles");
        const vao=gl.createVertexArray();
        gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,vertexBuffer);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,indexBuffer);
        for(const [i,name] of ["POSITION","TEXCOORD_0","NORMAL","COLOR_0"].entries()) {
          if(part.attributes[name]===undefined)continue;
          const acc=doc.accessors[part.attributes[name]],view=doc.bufferViews[acc.bufferView];
          gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,elementWidth[acc.type],acc.componentType,!!acc.normalized,view.byteStride||0,(view.byteOffset||0)+(acc.byteOffset||0));
        }
        const index=doc.accessors[part.indices],iv=doc.bufferViews[index.bufferView];
        const albedo=doc.materials?.[part.material]?.pbrMetallicRoughness?.baseColorFactor??[.26,.37,.21,1];
        draws.push({vao,texture,textured,count:index.count,type:index.componentType,offset:(iv.byteOffset||0)+(index.byteOffset||0),albedo});
        if(textured) {
          const pos=doc.accessors[part.attributes.POSITION],view=doc.bufferViews[pos.bufferView];
          if(pos.componentType!==gl.FLOAT) throw Error("Expected metre-valued terrain vertices");
          const side=Math.round(Math.sqrt(pos.count));
          if(side*side!==pos.count) throw Error("Expected regular terrain lattice");
          const heights=new Float32Array(pos.count),data=new DataView(bin.buffer,bin.byteOffset,bin.byteLength);
          const step=(pos.max[0]-pos.min[0])/(side-1);
          for(let i=0;i<pos.count;i++){
            const offset=(view.byteOffset||0)+(pos.byteOffset||0)+i*(view.byteStride||12);
            const col=Math.round((data.getFloat32(offset,true)-pos.min[0])/step);
            const row=Math.round((data.getFloat32(offset+8,true)-pos.min[2])/step);
            heights[row*side+col]=data.getFloat32(offset+4,true);
          }
          grid={heights,side,step,minX:pos.min[0],minZ:pos.min[2],maxX:pos.max[0],maxZ:pos.max[2]};
        }
      }
      return {draws,grid};
    }
    const scene=await loadMesh(document.querySelector("#mesh"),true);
    const canopyTag=document.querySelector("#canopy");
    const foliage=canopyTag?.textContent.trim()?(await loadMesh(canopyTag,false)).draws:[];
    const water=(await loadMesh(document.querySelector("#waterMesh"),false)).draws;
    let showWater=true;
    const waterBtn=document.querySelector("#water");
    const canopyBtn=document.querySelector("#trees");
    if(canopyBtn) canopyBtn.hidden=!foliage.length;
    const g=scene.grid,limit=(x,a,b)=>Math.max(a,Math.min(b,x));
    function ground(x,z){
      const c=limit((x-g.minX)/g.step,0,g.side-1),r=limit((z-g.minZ)/g.step,0,g.side-1);
      const ci=Math.min(g.side-2,Math.floor(c)),ri=Math.min(g.side-2,Math.floor(r)),u=c-ci,v=r-ri;
      const a=ri*g.side+ci, h=g.heights;
      return (1-v)*(h[a]*(1-u)+h[a+1]*u)+v*(h[a+g.side]*(1-u)+h[a+g.side+1]*u);
    }
    let yaw=0,pitch=0,distance=1,target=[0,0,0],flyEye=[0,0,0],fly=false,showCanopy=true;
    function basis(){
      const s=Math.sin(yaw),c=Math.cos(yaw),sp=Math.sin(pitch),cp=Math.cos(pitch);
      return {forward:[s*cp,-sp,-c*cp],right:[c,0,s],up:[s*sp,cp,-c*sp]};
    }
    function eye(){
      if(fly)return flyEye;
      return target.map((v,i)=>v-distance*basis().forward[i]);
    }
    const presets={
      river:{target:[-95,185],yaw:-.95,pitch:.70,distance:640},
      low:{target:[-210,150],yaw:-1.09,pitch:.205,distance:460},
      plan:{target:[0,0],yaw:0,pitch:Math.PI/2-.001,distance:3900}
    };
    function changeMode(on){
      const was=eye(),forward=basis().forward;
      if(on&&!fly)flyEye=was;
      if(!on&&fly){target=flyEye.map((v,i)=>v+forward[i]*distance);target[0]=limit(target[0],g.minX,g.maxX);target[2]=limit(target[2],g.minZ,g.maxZ);target[1]=ground(target[0],target[2]);pitch=limit(pitch,.13,1.56);}
      fly=on;document.querySelector("#mode").setAttribute("aria-pressed",String(on));
      document.querySelector("#help").textContent=on?"WASD to fly · Drag to look · Q / E height":"Drag to orbit · Scroll to zoom";
    }
    function preset(name){
      changeMode(false);const p=presets[name];yaw=p.yaw;pitch=p.pitch;distance=p.distance;
      target=[p.target[0],ground(...p.target),p.target[1]];
      for(const b of document.querySelectorAll("[data-view]"))b.setAttribute("aria-pressed",String(b.dataset.view===name));
      canvas.dataset.view=name;
    }
    let last=0,scheduled=false;
    const keys=new Set();
    function draw(now=0){
      scheduled=false;
      const dt=limit((now-last)/1000,0,.055);last=now;
      const b=basis();
      if(fly&&keys.size){
        const speed=(keys.has("shift")?350:145)*dt;
        const forward=Number(keys.has("w")||keys.has("arrowup"))-Number(keys.has("s")||keys.has("arrowdown"));
        const side=Number(keys.has("d")||keys.has("arrowright"))-Number(keys.has("a")||keys.has("arrowleft"));
        const lift=Number(keys.has("e"))-Number(keys.has("q"));
        flyEye=flyEye.map((v,i)=>v+speed*(forward*b.forward[i]+side*b.right[i]+(i===1?lift:0)));
        flyEye[0]=limit(flyEye[0],g.minX,g.maxX);flyEye[2]=limit(flyEye[2],g.minZ,g.maxZ);
        flyEye[1]=limit(flyEye[1],ground(flyEye[0],flyEye[2])+3,4300);
      }
      const scale=Math.min(devicePixelRatio||1,1.6),w=Math.round(innerWidth*scale),h=Math.round(innerHeight*scale);
      if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
      gl.viewport(0,0,w,h);gl.clearColor(.76,.83,.83,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      gl.uniform3fv(uniforms.eye,eye());gl.uniform3fv(uniforms.rightDir,b.right);gl.uniform3fv(uniforms.upDir,b.up);gl.uniform3fv(uniforms.forwardDir,b.forward);
      gl.uniform1f(uniforms.aspect,w/h);gl.uniform1f(uniforms.zoom,Math.max(1,(w/h)/(16/9))/Math.tan(46*Math.PI/360));
      for(const d of [...scene.draws,...(showCanopy?foliage:[]),...(showWater?water:[])]){
        gl.bindVertexArray(d.vao);gl.vertexAttrib3f(2,0,1,0);gl.vertexAttrib4fv(3,d.albedo);
        gl.bindTexture(gl.TEXTURE_2D,d.texture);gl.uniform1i(uniforms.usePhoto,d.textured?1:0);
        const transparent=d.albedo[3]<1;
        if(transparent){gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);}
        gl.drawElements(gl.TRIANGLES,d.count,d.type,d.offset);
        if(transparent){gl.disable(gl.BLEND);gl.depthMask(true); }
      }
      canvas.dataset.eye=eye().map(Math.round).join(",");
      if(keys.size&&fly)schedule();
    }
    function schedule(){if(!scheduled){scheduled=true;requestAnimationFrame(draw);}}
    for(const btn of document.querySelectorAll("[data-view]")) btn.onclick=()=>{preset(btn.dataset.view);schedule();};
    document.querySelector("#mode").onclick=()=>{changeMode(!fly);canvas.focus();schedule();};
    waterBtn.onclick=()=>{showWater=!showWater;waterBtn.setAttribute("aria-pressed",String(showWater));schedule();};
    if(canopyBtn)canopyBtn.onclick=()=>{showCanopy=!showCanopy;canopyBtn.setAttribute("aria-pressed",String(showCanopy));schedule();};
    let dragging=null;
    canvas.onpointerdown=e=>{dragging=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId);canvas.focus();};
    canvas.onpointermove=e=>{if(!dragging)return;let dx=e.clientX-dragging[0],dy=e.clientY-dragging[1];dragging=[e.clientX,e.clientY];yaw+=(fly?1:-1)*dx*.004;pitch=limit(pitch+(fly?1:-1)*dy*.004,fly?-1.45:.10,1.568);schedule();};
    canvas.onpointerup=canvas.onpointercancel=()=>{dragging=null;};
    canvas.addEventListener("wheel",e=>{e.preventDefault();if(fly){flyEye[1]=limit(flyEye[1]+e.deltaY*.55,ground(flyEye[0],flyEye[2])+3,4300);}else distance=limit(distance*Math.exp(e.deltaY*.001),22,5200);schedule();},{passive:false});
    addEventListener("keydown",e=>{const k=e.key.toLowerCase();if(fly&&["w","a","s","d","q","e","shift","arrowup","arrowdown","arrowleft","arrowright"].includes(k)){e.preventDefault();keys.add(k);schedule();}});
    addEventListener("keyup",e=>keys.delete(e.key.toLowerCase()));addEventListener("blur",()=>keys.clear());
    addEventListener("resize",schedule);
    preset("river");draw();canvas.dataset.ready="true";canvas.dataset.triangles=String(scene.draws.reduce((n,d)=>n+d.count/3,0));status.hidden=true;
  } catch(error) {
    status.textContent=error.message;document.querySelector("#scene").dataset.error=error.message;
  }
})();
