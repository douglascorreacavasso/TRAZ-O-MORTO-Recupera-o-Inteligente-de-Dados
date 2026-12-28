"use strict";
const G=require("./cain24/R17/motores/grafo_aprendizado.js");
const lab=require("./cain24/R17/motores/laboratory.js");
const {ReceiverNeural}=require("./receiver-neural.cjs");
const features=["first_png","second_png","first_fraction","second_fraction","lab_gap","reverse_order","strip_gap","baseline_miss"];
let s="";process.stdin.setEncoding("utf8");process.stdin.on("data",x=>{s+=x;if(s.length>4000000)process.exit(2)});
process.stdin.on("end",()=>{const rows=JSON.parse(s),hex=x=>typeof x==="string"&&/^[0-9a-f]{64}$/.test(x);
const map=new Map(rows.map(e=>[e.receipt,e]));if(map.size!==rows.length)throw Error("duplicate receipt");
const verify=e=>{const r=map.get(e.receipt);return !!r&&hex(r.expected_sha)&&hex(r.observed_sha)&&typeof r.decoded==="boolean"&&e.y===Number(r.decoded&&r.expected_sha===r.observed_sha)&&e.y===r.y&&e.cycle===r.cycle&&JSON.stringify(e.x)===JSON.stringify(r.x);};
const schema={receiver:"tom-synthetic-lab",project:"in-memory-fixtures",features,verify,seed:17};
const n=new ReceiverNeural(lab,schema);
const g=new G("tom-synthetic-lab",{armazenamento:null,tarefa:"verificacao-fixture"});
for(const e of rows){if(!hex(e.receipt)||e.path.length!==2||!["forward","reverse"].includes(e.path[0])||!["raw","strip_lab_gap"].includes(e.path[1]))throw Error("invalid fixture");
n.observe({receiver:schema.receiver,project:schema.project,schema:n.schema,cycle:e.cycle,x:e.x,y:e.y,receipt:e.receipt});
g.registrar("miss",e.path[0],"order-checked",!!e.y,1,null,e.receipt+"-0");g.registrar("order-checked",e.path[1],"hash-verified",!!e.y,1,null,e.receipt+"-1");
}
const exported=n.export(),restored=new ReceiverNeural(lab,{...schema,saved:exported});
if(restored.export().sha!==exported.sha)throw Error("restore mismatch");
// No training/promotion: this profile only accumulates objectively labelled fixtures.
console.log(JSON.stringify({graph:g.exportarJson(),neural:exported,summary:{status:"cold_start_no_training",samples:rows.length,positive:rows.filter(e=>e.y===1).length,negative:rows.filter(e=>e.y===0).length,initial_sha:exported.initial_sha,profile_sha:exported.sha,restored:true}}));});
