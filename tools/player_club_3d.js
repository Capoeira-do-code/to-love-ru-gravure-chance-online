// Both Club modes render saved cards using the local Revival assets.
// Only desktop preview windows embed this renderer.
window.ClubScene = (() => {
  "use strict";
  const pad = x => String(x).padStart(2, "0");
  const clamp = (value,min,max) => Math.max(min, Math.min(value,max));
  const unpack = data => {
    const bytes = Uint8Array.from(atob(data), c => c.charCodeAt(0));
    return new DataView(bytes.buffer);
  };
  const slice = (data, pos, len) => new DataView(data.buffer, data.byteOffset + pos, len ?? data.byteLength - pos);
  const u16 = (d, i=0) => d.getUint16(i,true), u32 = (d,i=0) => d.getUint32(i,true);
  const f32 = (d, i=0) => d.getFloat32(i,true);
  const str = (v, i=0, len=v.byteLength) => {
    let name = "";
    for (let j=i; j<i+len && v.getUint8(j); j++) name += String.fromCharCode(v.getUint8(j));
    return name;
  };
  function chunks(data, offset=0) {
    const tags = Object.create(null);
    for (let pos=offset; pos < data.byteLength;) {
      const k = str(data,pos,4), n = u32(data,pos+4);
      if (n<8 || n > data.byteLength-pos) throw Error("Invalid 3D resource.");
      (tags[k] ||= []).push(slice(data,pos+8,n-8));
      pos += n;
    }
    return tags;
  }
  const floats = v => new Float32Array(v.buffer, v.byteOffset, v.byteLength/4);
  function half(d,i) {
    const n=u16(d,i), exp=n>>10 & 31, mant=n & 1023;
    return (n & 32768 ? -1 : 1) * (exp ? 1024+mant : mant) * 2**((exp||1)-25);
  }
  // Indexed by the Revival character ID, as in CCharaModel's default scale
  // and costume node tables. Some characters share a cut but not a height.
  const characterScale=[1,1,.92,.92,.93,.93,.97,.98,.90];
  const costumeNode=["","bs_la","bs_la","bs_sm","bs_sm","bs_sm","bs_la","bs_la","bs_sm"];
  // v014 co_motion/covermesh.bin, COSP hand records indexed by accessory
  // model. All eleven props attach to the right hand. equip_point in master 7
  // is not a left/right switch. The four am_R groups are distinct grips.
  const rightGrip=[1,2,3,2,4,2,3,3,3,3,3,3];
  // CCharaModel::SetFacialExId sets high_L and high_R in local face space.
  // Rows follow the character IDs, columns the five expression motions.
  const upperLid=[
    null,
    [.918,.918,.918,.918,.818],
    [.867,.767,.747,.867,.797],
    [.824,.824,.724,.824,.824],
    [.817,.777,.737,.817,.867],
    [.871,.901,.731,.871,.771],
    [.872,.892,.892,.872,.772],
    [.789,.789,.719,.789,.749],
    [.852,.852,.742,.792,.852]
  ];

  function eyelidHeight(actor,expression,scene) {
    const open=upperLid[actor][expression-1];
    // MepatiAnim uses the same fraction on closing, held and opening frames.
    // Older photos do not save a blink and should keep the selected expression.
    const phase=scene?.mepati_trig, amount=scene?.mepati_anim;
    const blink=Number.isInteger(phase) && phase>=1 && phase<=4 && Number.isFinite(amount)
      ? clamp(amount,0,1) : 0;
    return open+(.53-open)*blink;
  }

  // Sparse translation, quaternion and stepped visibility tracks use half-float keys.
  function motion(raw,frame=0) {
    const tags = chunks(unpack(raw),24);
    const names=tags.FCTN[0], indices=tags.MFAT[0], tracks=tags.MFCD[0];
    const end=f32(tags.MPRA[0],4), pose=new Map();
    if (!Number.isFinite(end) || end<0 || !Number.isFinite(frame)) throw Error("Invalid pose frame.");
    frame = clamp(frame,0,end);
    for (let i=0,pos=2; i<u16(names); ++i) {
      const len=names.getUint8(pos++), name=str(names,pos,len);
      pos+=len;
      const start=u32(indices,i*4), kind=tracks.getUint8(start+2), count=u16(tracks,start+4);
      if (!count || ![1,2,4].includes(kind)) continue;
      const size=kind===4 ? 1 : kind===2 ? 4 : 3, step=2+2*size;
      let a=start+6, last=a+step*(count-1);
      while (a<last && half(tracks,a+step)<=frame) a+=step;
      if (!pose.has(name)) pose.set(name,{});
      if (kind===4) {
        pose.get(name).visible=half(tracks,a+2)>.5;
        continue;
      }
      const b=Math.min(a+step,last);
      const span=half(tracks,b)-half(tracks,a);
      const mix=span>0 ? clamp((frame-half(tracks,a))/span,0,1) : 0;
      const sample=idx=>Array.from({length:size},(_,j)=>half(tracks,idx+2+j*2));
      const p=sample(a), q=sample(b);
      const flip=size===4 && dot(p,q)<0 ? -1 : 1;
      const value=p.map((v,j)=>v+(flip*q[j]-v)*mix);
      pose.get(name)[kind===1?"t":"q"]=value;
    }
    return {pose,end};
  }

  function sampleAnimation({anim,head},pose,frame) {
    const special=pose.startsWith("gsup");
    const clip=(special?head:"com")+"_"+pose+".bum";
    const {pose:tracks,end}=motion(anim["co_"+clip],frame);
    // Head tracks include the authored hair motion and visibility switches.
    const headClip=anim[special ? clip : "ch_"+clip];
    const face=headClip ? motion(headClip,frame).pose : tracks;
    return {tracks,face,end,frame:clamp(frame,0,end)};
  }
  const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
  const sub=(a,b)=>a.map((v,i)=>v-b[i]);
  const unit=a=>a.map(v=>v/(Math.hypot(...a)||1));
  const cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a];
  function matrix([tx,ty,tz]=[0,0,0], q=[0,0,0,1]) {
    const [x,y,z,w]=unit(q);
    return [1-2*(y*y+z*z),2*(x*y+w*z),2*(x*z-w*y),0,
      2*(x*y-w*z),1-2*(x*x+z*z),2*(y*z+w*x),0,
      2*(x*z+w*y),2*(y*z-w*x),1-2*(x*x+y*y),0,tx,ty,tz,1];
  }
  function mul(a,b) {
    const out=new Float32Array(16);
    for(let i=0;i<16;++i) {
      const r=i&3, c=i&12;
      out[i]=a[r]*b[c]+a[4+r]*b[c+1]+a[8+r]*b[c+2]+a[12+r]*b[c+3];
    }
    return out;
  }
  function camera(eye,focus,aspect,fov) {
    const z=unit(sub(eye,focus)),x=unit(cross([0,1,0],z)), y=cross(z,x);
    const view=[x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,
      -dot(eye,x),-dot(eye,y),-dot(eye,z),1];
    const f=1/Math.tan(fov/2);
    return mul([f/aspect,0,0,0, 0,f,0,0, 0,0,-1.0005,-1, 0,0,-.100025,0],view);
  }
  // Resolve a saved target in a posed joint's local frame. Missing or zero
  // targets on older cards leave the authored animation alone.
  function lookDirection(scene,key,world,pivot) {
    if (!scene) return;
    const target=["x","y","z"].map(axis=>scene[key+"_"+axis]);
    if (!target.every(Number.isFinite) || !target.some(Boolean)) return;
    const delta=sub(target,(pivot || world).slice(12,15));
    return unit([0,4,8].map(i=>dot(delta,world.slice(i,i+3))));
  }
  // Standard portrait rigs: summer/winter uniform, duffle coats and sweaters.
  const portraitModels=new Set([1,2,25,30,46,47]);
  function portraitTurn(scene,head,forward) {
    // At eye level, ease out over the last 30 degrees of the forward
    // hemisphere. Crossing 60 degrees must not snap back to the idle pose.
    if (forward>.5) return 1;
    if (forward<=0 || !scene.portrait) return 0;
    const dx=scene.camera_pos_x-head[12], dy=scene.camera_pos_y-head[13], dz=scene.camera_pos_z-head[14];
    const distance=Math.hypot(dx,dz);
    if (!(distance>0 && Math.abs(dy)<=distance*Math.tan(Math.PI/9))) return 0;
    const t=Math.asin(forward)/(Math.PI/6);
    return t*t*(3-2*t);
  }
  function applyLook(name,world,scene,head) {
    if (name==="head") {
      const bearing=lookDirection(scene,"face_target",world);
      const weight=bearing && portraitTurn(scene,world,bearing[2]);
      if (weight) {
        const dir=lookDirection(scene,"face_target",world,mul(world,matrix([0,.75,1])));
        const angle=Math.atan2(dir[0],dir[2]);
        const yaw=Math.max(-Math.PI/3,Math.min(Math.PI/3,angle))*.5*weight;
        const tilt=-Math.atan2(dir[1],Math.hypot(dir[0],dir[2]))*.5;
        const x=clamp(tilt,-Math.PI/8,14*Math.PI/180)*weight;
        return mul(mul(world,matrix(undefined,[0,Math.sin(yaw),0,Math.cos(yaw)])),
          matrix(undefined,[Math.sin(x),0,0,Math.cos(x)]));
      }
    }
    if (head && (name==="eye_L" || name==="eye_R")) {
      // GetEyePosition supplies one common pivot. Solving each eye from its
      // own origin made close portraits converge even for a centered look.
      const dir=lookDirection(scene,"eye_target",head,mul(head,matrix([0,.75,1])));
      if (dir && dir[2]>0) {
        const dx=clamp(.15*dir[0],-.1,.1), dy=clamp(.12*dir[1],-.1,.1);
        const halfYaw=.75*dx;
        return mul(world,matrix([dx,dy,0],[0,Math.sin(halfYaw),0,Math.cos(halfYaw)]));
      }
    }
    return world;
  }
  function visibleNode(name,defaultVisible,{actor,expression,grip}) {
    if (actor && (name==="bs_sm" || name==="bs_la")) return name===costumeNode[actor];
    if (name==="hair_hide" || (name==="ap_01" && actor>3)) return false;
    if (grip && /^am_R_0[1-4]$/.test(name)) return name===grip;
    const face=/^ch\d+_fa(\d+)$/.exec(name);
    return face ? Number(face[1])===expression : defaultVisible;
  }

  // BUM nodes are in parent-first order. Resolve every joint before drawing
  // a part because it can reference bones declared after its attachment node.
  function sampleRig(nodes,tracks,transform,rig) {
    const bones=[], named=Object.create(null), parts=[];
    const {scene,lid}=rig;
    for (const raw of nodes) {
      const n=chunks(raw), name=str(n.NAME[0]), parent=bones[u32(n.PARE[0])];
      const track=tracks?.get(name);
      let position=track?.t || (n.TRNS && floats(n.TRNS[0]));
      if (position && lid!=null && (name==="high_L" || name==="high_R"))
        position=[position[0],lid,position[2]];
      const local=matrix(position,track?.q || (n.ROTQ && floats(n.ROTQ[0])));
      const world=applyLook(name,mul(parent?.world || transform,local),scene,named.head);
      const authored=track?.visible ?? (!n.VISI || !!u32(n.VISI[0]));
      const visible=parent?.visible!==false && visibleNode(name,authored,rig);
      bones.push({world,visible});
      named[name]=world;
      if (n.DRWP && visible) parts.push({index:u32(n.DRWP[0],4),node:n,world});
    }
    return {bones,named,parts};
  }

  function materialTable(tags,withOutlines) {
    const materials=new Map();
    for (const raw of tags.MATS) {
      const m=chunks(raw,4), key=str(m.NAME[0]);
      const line=m.SFPR?.find(v=>v.byteLength>=25 && str(v,16,v.byteLength-16)==="LineColor");
      if (line && withOutlines) {
        materials.set(key,{ink:[f32(line,4),f32(line,8),f32(line,12)]});
      } else if (m.SAMP) {
        // A sampler stores two NAME records followed by raw sampler settings.
        const sampler=m.SAMP[0], second=u32(sampler,4);
        const texture=str(sampler,second+8,u32(sampler,second+4)-8)+".png";
        materials.set(key,{texture});
      }
    }
    return tags.MATR.map(m=>materials.get(str(chunks(m).NAME[0])));
  }

  function bonePalette(node,bones) {
    const binding=node.BLEB?.[0];
    if (!binding) return null;
    const offsets=floats(node.BLEO[0]), count=u32(binding);
    if (count*2+4>binding.byteLength || count*16>offsets.length) throw Error("Invalid joint bindings.");
    return Array.from({length:count}, (_,i)=>{
      const bone=bones[u16(binding,4+2*i)];
      if (!bone) throw Error("Invalid joint index.");
      return mul(bone.world,offsets.subarray(i*16,i*16+16));
    });
  }

  function drawTransforms(ids,palette) {
    if (!ids || !palette) return null;
    const count=u32(ids);
    if (count*4+4>ids.byteLength) throw Error("Invalid mesh palette.");
    return Array.from({length:count},(_,i)=>palette[u32(ids,4+i*4)]);
  }

  function jointPosition(data,start,outline,transforms,world) {
    // Outline vertices contain a normal instead of UVs and put weights after it.
    const pos=axis=>f32(data,start+axis)+(outline ? .011*f32(data,start+12+axis) : 0);
    const x=pos(0),y=pos(4),z=pos(8);
    let X=0,Y=0,Z=0,total=0;
    for (let j=0;j<(transforms?.length || 1);++j) {
      const weight=transforms ? data.getUint8(start+(outline?24:20)+j) : 1;
      if (!weight) continue;
      const m=transforms ? transforms[j] : world;
      if (!m) throw Error("Missing joint transform.");
      total+=weight;
      X+=(m[0]*x+m[4]*y+m[8]*z+m[12])*weight;
      Y+=(m[1]*x+m[5]*y+m[9]*z+m[13])*weight;
      Z+=(m[2]*x+m[6]*y+m[10]*z+m[14])*weight;
    }
    if (!total || !Number.isFinite(X+Y+Z)) throw Error("Invalid mesh weights or coordinates.");
    return [X/total,Y/total,Z/total];
  }

  function appendDraw(buffer,draw,data,world,transforms,ink,bounds) {
    const count=u16(data,2), stride=(data.byteLength-4)/count;
    if (!Number.isInteger(stride) || stride<16) throw Error("Invalid mesh vertex size.");
    if (ink && stride!==32) return;
    const colored=(data.getUint8(0)&4)!==0;
    // The beach uses compact half-float UVs and a 20-byte vertex.
    const uv=(data.getUint8(1)&32) ? f32 : half;
    const colorOffset=uv===half ? 16 : 20;
    const vertices=new Map();
    for (let i=0;i<u16(draw,2);++i) {
      const id=u16(draw,4+2*i);
      if (id>=count) throw Error("Invalid mesh vertex index.");
      let vertex=vertices.get(id);
      if (!vertex) {
        const start=4+id*stride;
        vertex=jointPosition(data,start,!!ink,transforms,world);
        if (ink) vertex.push(0,0,...ink);
        else {
          const color=j=>colored ? data.getUint8(start+colorOffset+j)/255 : 1;
          vertex.push(uv(data,start+12),uv(data,start+(uv===half?14:16)),color(0),color(1),color(2));
          if (bounds) for(let j=0;j<3;j++) {
            bounds.min[j]=Math.min(bounds.min[j],vertex[j]);
            bounds.max[j]=Math.max(bounds.max[j],vertex[j]);
          }
        }
        vertices.set(id,vertex);
      }
      buffer.push(...vertex);
    }
  }

  function meshData(binary,pose,transform,output,materials,bounds,settings={}) {
    if (!binary) throw Error("Missing 3D model.");
    const tags=chunks(unpack(binary),16);
    const rig=sampleRig(tags.NODE,pose,transform,settings);
    const table=materialTable(tags,!!bounds);
    for (const {index,node,world} of rig.parts) {
      const part=chunks(tags.PART[index]);
      const palette=bonePalette(node,rig.bones);
      for (const raw of part.MESH) {
        const mesh=chunks(raw), entry=table[u32(mesh.SMAT[0])];
        if (!entry) continue;
        const material=entry.ink ? entry : materials(entry.texture);
        if (!material) throw Error("Missing texture "+entry.texture);
        if (!output.has(material)) output.set(material,[]);
        const transforms=drawTransforms(mesh.BLES?.[0],palette);
        for (const draw of mesh.DRWA) {
          appendDraw(output.get(material),draw,part.ARAY[draw.getUint8(1)],world,transforms,entry.ink,bounds);
        }
      }
    }
    return rig.named;
  }
  function renderer(canvas) {
    const gl=canvas.getContext("webgl2",{alpha:false,antialias:true,preserveDrawingBuffer:true});
    if(!gl) throw Error("3D photo mode requires WebGL 2. Check graphics acceleration in WebView2.");
    const program=gl.createProgram();
    function shader(type, source) {
      const s=gl.createShader(type);
      gl.shaderSource(s,"#version 300 es\n"+source);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
      gl.attachShader(program,s);
      gl.deleteShader(s);
    }
    shader(gl.VERTEX_SHADER,`
      uniform mat4 projection;
      layout(location=0) in vec3 position;
      layout(location=1) in vec2 uv;
      layout(location=2) in vec3 color;
      out vec2 texcoord;
      out vec3 tint;
      void main(){
        gl_Position=projection*vec4(position,1.);
        texcoord=uv;
        tint=color;
      }`);
    shader(gl.FRAGMENT_SHADER,`
      precision highp float;
      uniform sampler2D diffuse;
      in vec2 texcoord;
      in vec3 tint;
      out vec4 result;
      void main(){
        vec4 c=texture(diffuse,texcoord);
        result=vec4(c.rgb*tint,1.);
      }`);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    const projection=gl.getUniformLocation(program,"projection");
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.CULL_FACE);
    gl.depthFunc(gl.LEQUAL);
    gl.clearColor(.8,.84,.9,1);
    let groups=[], frame, home;
    function release(batch) {
      batch.forEach(g=>{gl.deleteTexture(g.texture);gl.deleteBuffer(g.buffer);});
    }
    function upload(batch,material,points) {
      const texture=gl.createTexture(), buffer=gl.createBuffer();
      batch.push({texture,buffer,count:points.length/8,outline:!!material.ink});
      if (!texture || !buffer) throw Error("Insufficient graphics memory for this scene.");
      gl.bindTexture(gl.TEXTURE_2D,texture);
      if (material.ink)
        gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([255,255,255,255]));
      else gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,material.bitmap);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
      gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(points),gl.STATIC_DRAW);
    }
    // Keep the last complete frame if any resource fails during upload.
    function replace(meshes) {
      const next=[];
      try {
        for (const [material,points] of meshes) upload(next,material,points);
        if (gl.getError()!==gl.NO_ERROR) throw Error("Unable to upload this 3D scene.");
      } catch (error) {
        release(next);
        throw error;
      }
      release(groups);
      groups=next;
    }
    const perspective=37*Math.PI/180;
    function paint() {
      if (!frame || !canvas.isConnected) return;
      const scale=Math.min(2,window.devicePixelRatio || 1);
      const w=Math.max(1,Math.round(canvas.clientWidth*scale)), h=Math.max(1,Math.round(canvas.clientHeight*scale));
      if (canvas.width!==w || canvas.height!==h) {canvas.width=w; canvas.height=h;}
      const {azimuth:a,pitch:b,distance:r,target}=frame;
      const eye=[target[0]+r*Math.sin(a)*Math.cos(b),target[1]+r*Math.sin(b),target[2]+r*Math.cos(a)*Math.cos(b)];
      gl.viewport(0,0,w,h);
      gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
      gl.uniformMatrix4fv(projection,false,camera(eye,target,w/h,perspective));
      for (const {texture,buffer,count,outline} of groups) {
        gl.cullFace(outline ? gl.FRONT : gl.BACK);
        gl.bindTexture(gl.TEXTURE_2D,texture);
        gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
        for (const [location,size,offset] of [[0,3,0],[1,2,12],[2,3,20]]) {
          gl.enableVertexAttribArray(location);
          gl.vertexAttribPointer(location,size,gl.FLOAT,false,32,offset);
        }
        gl.drawArrays(gl.TRIANGLES,0,count);
      }
      canvas.dataset.view=[a,b,r,...target].map(v=>v.toFixed(3)).join(",");
    }
    function reset() {
      if (home) frame={...home,target:[...home.target]};
      paint();
    }
    function fit(scene, bounds, saved) {
      const target=bounds.min.map((v,i)=>(v+bounds.max[i])/2);
      const height=Math.max(6,bounds.max[1]-bounds.min[1],bounds.max[0]-bounds.min[0]);
      const distance=height*.565/Math.tan(perspective/2);
      home={target,distance,azimuth:0,pitch:.055};
      if (saved && scene) {
        const vec=key=>["x","y","z"].map(axis=>scene[key+"_"+axis]);
        const focus=vec("camera_target"), v=sub(vec("camera_pos"),focus), r=Math.hypot(...v);
        if (r>1 && r<150 && focus.every(Number.isFinite)) {
          home={target:focus,distance:r,azimuth:Math.atan2(v[0],v[2]),pitch:Math.asin(v[1]/r)};
        }
      }
      reset();
    }
    function move(dx,dy,pan) {
      if (!frame) return;
      if (pan) {
        const k=frame.distance*.65/Math.max(1,canvas.clientHeight), a=frame.azimuth;
        frame.target[0]-=dx*k*Math.cos(a);
        frame.target[1]+=dy*k;
        frame.target[2]+=dx*k*Math.sin(a);
      } else {
        frame.azimuth-=dx*.009;
        frame.pitch=clamp(frame.pitch+dy*.007,-.48,1.3);
      }
      paint();
    }
    function zoom(amount) {
      if(frame && Number.isFinite(amount)) frame.distance=clamp(frame.distance*Math.exp(amount),2.5,65);
      paint();
    }
    let pointer;
    canvas.onpointerdown=e=>{
      canvas.focus();
      canvas.setPointerCapture(e.pointerId);
      pointer={x:e.clientX,y:e.clientY,pan:e.button===2||e.shiftKey};
    };
    canvas.onpointermove=e=>{
      if(!pointer||!canvas.hasPointerCapture(e.pointerId)) return;
      move(e.clientX-pointer.x,e.clientY-pointer.y,pointer.pan);
      pointer.x=e.clientX; pointer.y=e.clientY;
    };
    canvas.onlostpointercapture=()=>pointer=null;
    canvas.oncontextmenu=e=>e.preventDefault();
    canvas.onwheel=e=>{e.preventDefault();zoom(clamp(e.deltaY*.001,-.5,.5));};
    canvas.onkeydown=e=>{
      const dir={ArrowLeft:[-16,0],ArrowRight:[16,0],ArrowUp:[0,-16],ArrowDown:[0,16]}[e.key];
      if(dir) move(...dir,e.shiftKey);
      else if(e.key==="+" || e.key==="=") zoom(-.1);
      else if(e.key==="-") zoom(.1);
      else if(e.key==="Home") reset();
      else return;
      e.preventDefault();
    };
    const observer=new ResizeObserver(paint);
    observer.observe(canvas);
    function dispose(){
      observer.disconnect();
      canvas.onpointerdown=canvas.onpointermove=canvas.onlostpointercapture=null;
      canvas.oncontextmenu=canvas.onwheel=canvas.onkeydown=null;
      frame=home=pointer=null;
      release(groups);
      groups=[];
      gl.deleteProgram(program);
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    }
    return {replace,paint,fit,reset,zoom,dispose};
  }
  // Match ClubScene.Read. These identifiers select the launcher's pinned
  // archives. Neither scene data nor the animation hooks can supply a URI.
  function resourceAdapter(fetchAsset) {
    const cache=new Map();
    function asset(key) {
      if (!cache.has(key)) {
        if (cache.size>=12) cache.delete(cache.keys().next().value);
        const load=Promise.resolve().then(()=>fetchAsset(key)).catch(error=>{
          if (cache.get(key)===load) cache.delete(key);
          throw error;
        });
        cache.set(key,load);
      }
      return cache.get(key);
    }
    const id=(n,min,max)=>Number.isInteger(n) && n>=min && n<=max;
    async function read({actor,outfit,pose,background=0,prop=0,expression=1,frame=0}) {
      if (!id(actor,1,8) || !id(outfit?.model,1,999) || !id(background,0,7) || !id(prop,0,99) ||
          !id(expression,1,5) || !Number.isFinite(frame) || typeof pose!=="string" ||
          !/^(?:(?:gs|gf|os|gscp|wait)\d{2}|gsup0[12])$/.test(pose))
        throw Error("Invalid character, outfit or scene selection.");
      const head="ch"+pad(actor), body="co"+pad(outfit.model), stage="bg"+pad(background);
      const acc=prop ? "ac"+pad(prop) : null;
      const [ch,co,bg,anim,ac]=await Promise.all([asset(head),asset(body),background && asset(stage),
        pose.startsWith("gsup") ? asset(head) : asset(pose),acc && asset(acc)]);
      return {head,body,stage,acc,ch,co,bg,anim,ac};
    }
    return {read,clear:()=>cache.clear()};
  }

  // Scope texture names to their own archive. Collect first, then decode when
  // the complete scene passes validation. A failed decode must free its peers.
  function materialSources() {
    const images=[];
    function lookup(files) {
      const byName=new Map();
      return name=>{
        if (!/^[\w.-]+\.png$/.test(name) || !Object.hasOwn(files,name)) return null;
        if (!byName.has(name)) {
          const image={data:files[name]};
          byName.set(name,image);
          images.push(image);
        }
        return byName.get(name);
      };
    }
    async function decode() {
      const result=await Promise.allSettled(images.map(async image=>{
        // Face maps carry material data in alpha, including zero. Keep RGB.
        const blob=new Blob([unpack(image.data).buffer],{type:"image/png"});
        image.bitmap=await createImageBitmap(blob,{premultiplyAlpha:"none",colorSpaceConversion:"none"});
      }));
      const failure=result.find(r=>r.status==="rejected");
      if (failure) throw failure.reason;
    }
    return {lookup,decode,close:()=>images.forEach(img=>img.bitmap?.close())};
  }

  function outfitMaterials(co,outfit,images) {
    const clothImage=images.lookup(co);
    return name=>{
      if (outfit.model===33 && outfit.color===1 && name.includes("_skin_") && co["tex_co33_collar.png"])
        return clothImage("tex_co33_collar.png");
      const variant=name.replace(/_(\d)(\d)\.png$/, "_"+(outfit.color||0)+"$2.png");
      return clothImage(variant)||clothImage(name);
    };
  }
  function actorTransform(actor,scene) {
    const read=key=>Number.isFinite(scene?.[key]) ? scene[key] : 0;
    const position=["x","y","z"].map(k=>read("pose_play_pos_"+k));
    const rotation=read("pose_play_rot_y");
    const angle=Math.abs(rotation)>Math.PI*2 ? rotation*Math.PI/180 : rotation;
    const transform=matrix(position,[0,Math.sin(angle/2),0,Math.cos(angle/2)]);
    for (let k=0;k<12;k++) transform[k]*=characterScale[actor];
    return transform;
  }

  // Each packaged costume includes its matching rig and body as one unit.
  // Never publish a partial character when this required model cannot load.
  function assembleOutfit({co,body},outfit,images,rig,meshes,bounds) {
    const suffix=outfit.rarity>=4 ? "_ssr" : "_nsr";
    const costume=co[body+suffix+".bum"]||co[body+"_nsr.bum"]||co[body+"_ssr.bum"]||co[body+".bum"];
    const joints=meshData(costume,rig.tracks,rig.transform,meshes,outfitMaterials(co,outfit,images),bounds,rig);
    if (!bounds.min.every(Number.isFinite) || !bounds.max.every(Number.isFinite))
      throw Error("This outfit is unavailable.");
    return joints;
  }
  function assembleActor(files,options,animation,images,physics) {
    const {actor,outfit,scene,expression=1}=options, {tracks,face,frame}=animation;
    const meshes=new Map(), bounds={min:[Infinity,Infinity,Infinity],max:[-Infinity,-Infinity,-Infinity]};
    const transform=actorTransform(actor,scene);
    const look=scene && {...scene,portrait:portraitModels.has(outfit.model) && portraitModels.has(scene.costume_model)};
    const grip="am_R_"+pad(rightGrip[options.prop] || 1);
    const rig={actor,expression,transform,scene:look,tracks,grip};
    const root=assembleOutfit(files,outfit,images,rig,meshes,bounds);
    const {ch,head}=files;
    const faceRig={expression,scene:look,lid:eyelidHeight(actor,expression,scene)};
    const joints=meshData(ch[head+".bum"],face,transform,meshes,images.lookup(ch),bounds,faceRig);
    attachAccessory(files,options,images,meshes,root,transform,frame,physics);
    return {meshes,bounds,joints};
  }

  // Optional local simulation receives only scalar samples and can tilt a
  // prop in its socket. A missing or invalid sample keeps the authored pose.
  function accessoryTransform(socket,physics,sample) {
    let tilt;
    try { tilt=physics?.sampleAccessory?.(Object.freeze(sample)); } catch { return socket; }
    if (!Number.isFinite(tilt) || !tilt) return socket;
    const angle=clamp(tilt,-.1,.1)/2;
    return mul(socket,matrix(undefined,[0,0,Math.sin(angle),Math.cos(angle)]));
  }
  function attachAccessory({ac,acc},{actor,prop},images,meshes,root,transform,frame,physics) {
    if (!ac) return;
    const socket=root.weapon_R || root.hand_R || transform;
    const placement=accessoryTransform(socket,physics,{actor,prop,side:"R",frame});
    meshData(ac[acc+".bum"],null,placement,meshes,images.lookup(ac));
  }
  function assembleBackground({bg,stage},pose,images) {
    const meshes=new Map();
    if (bg) {
      const key=pose.startsWith("gf")?"gf":"gs";
      const backdrop=bg[stage+"_"+key+"00.bum"]||bg[stage+"_gs00.bum"]||bg[stage+"_gf00.bum"];
      meshData(backdrop,null,matrix(),meshes,images.lookup(bg));
    }
    return meshes;
  }

  function create(canvas,fetchAsset,{physics}={}) {
    const viewer=renderer(canvas), resources=resourceAdapter(fetchAsset);
    let version=0, ready=false, disposed=false;
    async function load(options,refit=true) {
      if (disposed) return;
      const request=++version;
      const {actor,pose,frame=0,scene}=options;
      const files=await resources.read(options);
      if (request!==version) return;
      const animation=sampleAnimation(files,pose,frame);
      const images=materialSources();
      const {meshes,bounds,joints}=assembleActor(files,options,animation,images,physics);
      const background=assembleBackground(files,pose,images);
      try {
        await images.decode();
        if (request!==version) return;
        viewer.replace([...background,...meshes]);
      } finally {
        images.close();
      }
      if (refit || !ready) viewer.fit(scene,bounds,true);
      else viewer.paint();
      ready=true;
      canvas.dataset.actor=actor;
      canvas.dataset.characterScale=characterScale[actor];
      canvas.dataset.costumeNode=costumeNode[actor];
      canvas.dataset.hair=animation.face.get("hair_trans_on")?.visible?"transformed":"standard";
      canvas.dataset.headForward=joints.head ? unit(Array.from(joints.head.slice(8,11))).map(x=>x.toFixed(4)).join(",") : "";
      canvas.dataset.triangles=[...meshes].reduce((s,[m,v])=>m.ink?s:s+v.length/24,0);
      return {end:animation.end,center:()=>{if (!disposed && request===version) viewer.fit(scene,bounds,false);}};
    }
    function dispose() {
      if (disposed) return;
      disposed=true;
      version++;
      resources.clear();
      viewer.dispose();
    }
    return {load,reset:viewer.reset,zoom:viewer.zoom,dispose};
  }
  return {create};
})();
