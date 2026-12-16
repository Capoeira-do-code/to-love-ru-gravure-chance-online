// Run with node --test tests/test_club_3d_math.js. The fixtures are triangles,
// sparse keyframes and a mock WebGL context. No game files or GPU are needed.
"use strict";
const assert=require("node:assert/strict");
const test=require("node:test");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const source=fs.readFileSync(path.join(__dirname,"../tools/player_club_3d.js"),"utf8");

const byte=(...n)=>Buffer.from(n);
const word=(...n)=>Buffer.from(new Uint16Array(n).buffer);
const int=(...n)=>Buffer.from(new Uint32Array(n).buffer);
const float=(...n)=>Buffer.from(new Float32Array(n).buffer);
const join=(...args)=>Buffer.concat(args);
const chunk=(tag,...args)=>{
  const data=join(...args);
  return join(Buffer.from(tag),int(data.length+8),data);
};
const name=key=>chunk("NAME",Buffer.from(key+"\0"));
const encode=(...args)=>join(...args).toString("base64");
const one=0x3c00,two=0x4000;
function animation(tracks) {
  const names=[word(tracks.length)],offsets=[],keys=[];
  let offset=0;
  for (const [key,type,...values] of tracks) {
    names.push(byte(key.length),Buffer.from(key));
    offsets.push(int(offset));
    const data=join(word(0),byte(type,0),word(values.length),...values.map(v=>word(...v)));
    keys.push(data);
    offset+=data.length;
  }
  return encode(Buffer.alloc(24),chunk("FCTN",...names),chunk("MFAT",...offsets),
    chunk("MFCD",...keys),chunk("MPRA",float(0,2)));
}

function triangle(node,compact=false,weighted=false) {
  const vertex=(x,y)=>join(float(x,y,0),compact ? join(word(0x3800,one),byte(51,102,255,255)) : float(.5,1),
    weighted ? byte(1,3,0,0) : byte());
  const identity=float(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1);
  const bones=weighted ? join(
    chunk("NODE",name("base\0\0\0"),chunk("PARE",int(-1))),
    chunk("NODE",name("tip"),chunk("PARE",int(1)),chunk("TRNS",float(0,4,0)))
  ) : byte();
  const bindings=weighted ? join(chunk("BLEB",int(2),word(1,2)),chunk("BLEO",identity,identity)) : byte();
  const palette=weighted ? chunk("BLES",int(2,0,1)) : byte();
  return encode(Buffer.alloc(16),chunk("NODE",name(node),chunk("PARE",int(-1)),chunk("DRWP",int(0,0)),bindings),bones,
    chunk("MATR",name("plain")),chunk("MATS",int(0),name("plain"),chunk("SAMP",name("map"),name("tile"))),
    chunk("PART",chunk("MESH",chunk("SMAT",int(0)),palette,chunk("DRWA",byte(0,0),word(3,0,1,2))),
      chunk("ARAY",compact ? byte(4,0) : byte(0,32),word(3),vertex(0,0),vertex(1,0),vertex(0,1))));
}
function riggedTriangle(nodes) {
  const mesh=Buffer.from(triangle("base"),"base64");
  return encode(Buffer.alloc(16),...nodes.map(({key,parent=-1,position=[0,0,0],draw=false,visible=true})=>{
    const padded=key.padEnd(Math.ceil((key.length+1)/4)*4-1,"\0");
    return chunk("NODE",name(padded),chunk("PARE",int(parent)),chunk("TRNS",float(...position)),
      chunk("VISI",int(visible)),draw ? chunk("DRWP",int(0,0)) : byte());
  }),mesh.subarray(16+mesh.readUInt32LE(20)));
}
function fixtures() {
  const body=animation([["base",1,[0,0,0,0],[two,two,0,0]],["base",2,[0,0,0,0,one],[two,0,0,0,one|0x8000]]]);
  const head=animation([["hair_trans_on",4,[0,0],[one,one]]]);
  const texture={"tile.png":encode(byte(1))};
  return {
    ch01:{...texture,"ch01.bum":triangle("head"),"co_ch01_gsup02.bum":body,"ch01_gsup02.bum":head},
    co03:{...texture,"co03_nsr.bum":triangle("base")},
    ac01:{...texture,"ac01.bum":triangle("prop")},
    bg01:{...texture,"bg01_gs00.bum":triangle("stage",true)},
    wait00:{"co_com_wait00.bum":body,"ch_com_wait00.bum":head}
  };
}
const defaults={actor:1,outfit:{model:3},pose:"wait00",frame:.5};
const close=(actual,expected)=>assert.ok(Math.abs(actual-expected)<1e-5,actual+" != "+expected);

function simulate({physics,fetch,decode}={}) {
  const resources=fixtures(), requests=[], buffers=[], textures=new Set(), shaders=[];
  let closed=0, draws=0;
  const gl=new Proxy({
    createBuffer:()=>({}),createTexture(){const texture={};textures.add(texture);return texture;},
    deleteTexture:texture=>textures.delete(texture),
    bufferData:(_,data)=>buffers.push(data),
    getProgramParameter:()=>true,getShaderParameter:()=>true,
    shaderSource:(_,source)=>shaders.push(source),
    drawArrays:()=>draws++,
    NO_ERROR:0,getError:()=>0
  },{get:(target,key)=>target[key]??(()=>{})});
  const canvas={dataset:{},isConnected:true,clientWidth:320,clientHeight:250,getContext:()=>gl};
  const context={window:{},atob,Blob,ResizeObserver:class {observe(){} disconnect(){}},
    async createImageBitmap(blob,options) {
      assert.equal(options.premultiplyAlpha,"none");
      if (decode) await decode(blob);
      return {close(){closed++;}};
    }};
  vm.runInNewContext(source,context);
  const scene=context.window.ClubScene.create(canvas,async key=>{
    requests.push(key);
    if (fetch) await fetch(key);
    assert.ok(Object.hasOwn(resources,key),key);
    return resources[key];
  },{physics});
  return {scene,canvas,resources,requests,buffers,textures,shaders,gl,get closed(){return closed;},get draws(){return draws;}};
}

test("sparse rig, stepped head visibility, compact UVs and preserved camera",async()=>{
  const t=simulate();
  const options={...defaults,background:1,scene:{camera_pos_x:0,camera_pos_y:2,camera_pos_z:8,
    camera_target_x:0,camera_target_y:2,camera_target_z:0,pose_play_pos_y:3}};
  const result=await t.scene.load(options,false);
  assert.equal(result.end,2);
  assert.equal(t.canvas.dataset.hair,"standard");
  assert.equal(t.canvas.dataset.headForward,"0.0000,0.0000,1.0000");
  assert.equal(t.canvas.dataset.triangles,2);
  assert.equal(t.closed,3); // Reused names must remain distinct between packages.
  assert.equal(t.textures.size,3);
  assert.equal(t.draws,3);
  assert.match(t.shaders[1],/result=vec4\(c\.rgb\*tint,1\.\)/);
  assert.equal(t.canvas.dataset.view,"0.000,0.000,8.000,0.000,2.000,0.000");
  const [backdrop,body]=t.buffers;
  close(backdrop[3],.5);close(backdrop[4],1);close(backdrop[5],.2);close(backdrop[6],.4);
  close(body[0],.5);close(body[1],3);close(body[8],1.5);
  t.canvas.onkeydown({key:"ArrowRight",preventDefault(){}});
  const orbit=t.canvas.dataset.view;
  assert.ok(!orbit.startsWith("0.000,"));
  await t.scene.load({...options,pose:"gsup02",frame:3},false);
  assert.equal(t.canvas.dataset.view,orbit);
  assert.equal(t.canvas.dataset.hair,"transformed");
  close(t.buffers[4][0],2);
  assert.deepEqual(t.requests,["ch01","co03","bg01","wait00"]);
  t.scene.reset();
  assert.ok(t.canvas.dataset.view.startsWith("0.000,"));
  t.scene.dispose();
  assert.equal(t.canvas.onkeydown,null);
  assert.equal(t.textures.size,0);
});

test("resolve later joints, inherit parent motion and normalize two weights",async()=>{
  const t=simulate();
  t.resources.co03["co03_nsr.bum"]=triangle("cut",false,true);
  await t.scene.load({...defaults,scene:{pose_play_pos_z:9}});
  const [mesh]=t.buffers;
  close(mesh[0],.5);
  close(mesh[1],3);
  close(mesh[2],9);
  close(mesh[17],4);
  t.scene.dispose();
});

test("the microphone and the other ten models use their right socket and matching hand",async()=>{
  const t=simulate();
  t.resources.co03["co03_nsr.bum"]=riggedTriangle([
    {key:"weapon_R",position:[-4,9,1]},{key:"weapon_L",position:[3,11,0]},
    ...[1,2,3,4].map(i=>({key:"am_R_0"+i,draw:true,visible:i===1,position:[i,0,0]}))
  ]);
  const grips=[1,2,3,2,4,2,3,3,3,3,3,3];
  for (const [prop,grip] of grips.entries()) {
    const id="ac"+String(prop).padStart(2,"0");
    if (prop) t.resources[id]={"tile.png":"AQ==",[id+".bum"]:triangle("prop")};
    t.buffers.length=0;
    await t.scene.load({...defaults,prop,point:prop<=8?1:0});
    const [arm,,accessory]=t.buffers;
    assert.equal(arm.length,24);
    close(arm[0],grip);
    if (prop) assert.deepEqual(Array.from(accessory.slice(0,3)),[-4,9,1]);
  }
  t.scene.dispose();
});

test("expression groups, per-character eyelid position and saved blink fraction",async()=>{
  const t=simulate();
  t.resources.ch07={"tile.png":"AQ==","ch07.bum":riggedTriangle([
    {key:"head"},{key:"high_L",parent:0,position:[.38,.789,.8],draw:true},
    {key:"high_R",parent:0,position:[-.38,.789,.8],draw:true},
    ...[1,2,3,4,5].map(i=>({key:"ch07_fa00"+i,parent:0,draw:true,visible:i===1,position:[i,0,0]}))
  ])};
  for (const [expression,phase,amount,expected] of [
    [1,0,1,.789],[2,1,.5,.6595],[3,0,0,.719],[4,2,1,.53],[5,4,0,.749],[5,undefined,undefined,.749]
  ]) {
    t.buffers.length=0;
    await t.scene.load({...defaults,actor:7,expression,scene:{mepati_trig:phase,mepati_anim:amount}});
    const [,head]=t.buffers;
    assert.equal(head.length,72);
    close(head[1],expected*.98); close(head[25],expected*.98);
    close(head[48],expression*.98);
  }
  t.scene.dispose();
});

test("centered targets use a shared eye pivot and do not cross the eyes",async()=>{
  const t=simulate();
  t.resources.ch01["ch01.bum"]=riggedTriangle([
    {key:"head"},{key:"eye_L",parent:0,position:[.38,.72,.73],draw:true},
    {key:"eye_R",parent:0,position:[-.38,.72,.73],draw:true}
  ]);
  await t.scene.load({...defaults,scene:{eye_target_x:0,eye_target_y:.75,eye_target_z:4,
    face_target_x:0,face_target_y:.75,face_target_z:4}});
  const [,eyes]=t.buffers;
  close(eyes[0],.38);close(eyes[24],-.38);
  close(eyes[1],.72);close(eyes[25],.72);
  assert.equal(t.canvas.dataset.headForward,"0.0000,0.0000,1.0000");
  t.scene.dispose();
});

test("only a bounded local prop tilt is permitted, neutral by default",async()=>{
  for (const value of [undefined,Infinity,NaN,()=>{throw Error("missing provider");},100,-100]) {
    const physics=value===undefined ? undefined : {sampleAccessory(sample) {
      assert.equal(Object.isFrozen(sample),true);
      assert.deepEqual(Object.keys(sample).sort(),["actor","frame","prop","side"]);
      return typeof value==="function" ? value() : value;
    }};
    const t=simulate({physics});
    await t.scene.load({...defaults,prop:1});
    close(t.buffers[0][0],.5);
    close(t.buffers[2][9],Number.isFinite(value)?Math.sin(Math.sign(value)*.1):0);
    t.scene.dispose();
  }
});

test("invalid selectors do not reach the local resource bridge",async()=>{
  const t=simulate();
  for (const bad of [{actor:0},{actor:"01"},{outfit:null},{outfit:{model:0}},{background:8},{prop:100},
      {pose:"../wait00"},{pose:"https://invalid/"},{pose:"gsup99"},{frame:Infinity},{expression:-1}])
    await assert.rejects(t.scene.load({...defaults,...bad}),/Invalid/);
  assert.equal(t.requests.length,0);
  t.scene.dispose();
});

test("a missing outfit never uploads a partial replacement, and failed requests can retry",async()=>{
  let failed=false;
  const t=simulate({fetch:key=>{if (!failed && key==="co03") {failed=true;throw Error("retry");}}});
  await assert.rejects(t.scene.load(defaults),/retry/);
  await t.scene.load(defaults);
  assert.equal(t.requests.filter(key=>key==="co03").length,2);
  const visible=[...t.textures];
  delete t.resources.co03["co03_nsr.bum"];
  await assert.rejects(t.scene.load(defaults),/Missing 3D model/);
  assert.equal(t.draws,2);
  assert.deepEqual([...t.textures],visible);
  t.scene.dispose();
});

test("free all decoded bitmaps on a decode error and reject incomplete GPU uploads",async()=>{
  let count=0;
  const t=simulate({decode:()=>{if (++count===1) throw Error("decode");}});
  await assert.rejects(t.scene.load(defaults),/decode/);
  assert.equal(t.closed,1);
  assert.equal(t.draws,0);
  await t.scene.load(defaults);
  const visible=[...t.textures];
  t.gl.getError=()=>1285;
  await assert.rejects(t.scene.load(defaults),/upload/);
  assert.equal(t.closed,5);
  assert.equal(t.textures.size,2);
  assert.ok(visible.every(x=>t.textures.has(x)));
  t.scene.dispose();
});

test("a newer load or disposal supersedes a pending frame",async()=>{
  for (const exit of [false,true]) {
    let release,notify;
    const block=new Promise(resolve=>release=resolve);
    const entered=new Promise(resolve=>notify=resolve);
    const t=simulate({decode:()=>{notify();return block;}});
    const pending=t.scene.load(defaults);
    await entered;
    if (exit) t.scene.dispose();
    const next=t.scene.load({...defaults,frame:2},false);
    release();
    assert.equal(await pending,undefined);
    await next;
    assert.equal(t.draws,exit?0:2);
    assert.equal(t.closed,exit?2:4);
    if (!exit) assert.equal(t.canvas.dataset.hair,"transformed");
    t.scene.dispose();
  }
});
