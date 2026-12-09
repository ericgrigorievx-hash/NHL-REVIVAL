'use strict';
const CLAN_LOOKS={
 clan_silver:{name:'Кубок кланов · Серебро',ink:'#e9eef5',muted:'#a8bfd0',bg:'#081629',band:'#081629',accent:'#85b5d1'},
 clan_patch:{name:'Кубок кланов · Нашивка',ink:'#24262c',muted:'#575b64',bg:'#f3f0e9',band:'#202126',accent:'#aa202b'},
 clan_rink:{name:'Кубок кланов · Лёд',ink:'#0b2d53',muted:'#34546e',bg:'#e8f0f7',band:'#0b2d53',accent:'#a52037'},
};
for(const [key,s] of Object.entries(CLAN_LOOKS))collections[key]={name:s.name,fileTag:key,label:'КУБОК КЛАНОВ',issue:'FACEOFF',eyebrow:'CLAN CUP',title:s.name,hint:'Эксклюзивная карта кланового сезона.',surfaceA:s.bg,surfaceB:s.bg,ink:s.ink,muted:s.muted,band:s.band,plate:s.bg,stats:s.bg,statInk:s.ink,dark:key==='clan_silver',accentA:s.accent,accentB:s.accent};
const clanArt={};
const clanArtReady=Promise.all(Object.entries(CLAN_ART_DATA).map(([key,data])=>new Promise((resolve,reject)=>{
 const img=new Image();img.onload=()=>{clanArt[key]=img;resolve();if(typeof render==='function'&&state.collection===key)render();};img.onerror=reject;img.src=data;
})));
function drawClanDetails(ctx,key){
 ctx.save();
 if(key==='clan_silver'){
  ctx.fillStyle='#bad0df';
  for(let i=0;i<10;i++)ctx.fillRect(42+i*19,382,11,i===0?4:2);
  ctx.strokeStyle='#a7c7da77';ctx.lineWidth=2;
  ctx.beginPath();ctx.moveTo(47,405);ctx.lineTo(232,405);ctx.stroke();
  drawText(ctx,'I',842,991,36,'#d7e5ef',35,'Georgia','right');
 }else if(key==='clan_patch'){
  ctx.strokeStyle='#962938';ctx.lineWidth=3;
  ctx.beginPath();ctx.moveTo(665,153);ctx.lineTo(713,202);ctx.lineTo(798,112);ctx.stroke();
  ctx.fillStyle='#962938';for(let i=0;i<3;i++)ctx.fillRect(672+i*31,223,19,3);
  drawText(ctx,'II–III',837,985,21,'#d6b7b0',115,'Termina','right');
 }else{
  ctx.strokeStyle='#335d7a88';ctx.lineWidth=2;
  ctx.beginPath();ctx.arc(783,226,66,0,Math.PI*2);ctx.stroke();
  ctx.beginPath();ctx.moveTo(783,160);ctx.lineTo(783,292);ctx.moveTo(717,226);ctx.lineTo(849,226);ctx.stroke();
  drawText(ctx,'IV–X',840,1034,20,'#a8c9da',112,'Termina','right');
 }
 ctx.restore();
}
function drawClanTemplate(ctx,theme,level){
 const art=clanArt[state.collection];if(!art){drawText(ctx,'ЗАГРУЗКА ШАБЛОНА',450,630,35,theme.ink,720,'Termina','center');return;}
 ctx.drawImage(art,0,0,900,1260);
 drawClanDetails(ctx,state.collection);
 makePortrait(ctx,[126,126,750,762],null,true);
 const key=state.collection,light=key==='clan_silver',ink=light?'#f0f5f9':'#112b48';
 const band=key==='clan_patch'?'#f5f1e9':key==='clan_rink'?'#eaf2f8':'#0a1a2e';
 const nameInk=key==='clan_patch'?'#f7f3eb':'#f6f7fa';
 drawText(ctx,'CLAN CUP',46,69,26,key==='clan_patch'?'#f8f6f1':ink,355,'Termina');
 drawText(ctx,state.league,851,69,25,ink,110,'Termina','right');
 const ovrShift=key==='clan_rink'?68:0;
 drawText(ctx,String(state.baseOvr+level),48,263+ovrShift,112,ink,224,'Termina');
 drawText(ctx,'OVR',58,303+ovrShift,23,ink,95,'Termina');
 drawText(ctx,state.position,260,303+ovrShift,30,ink,74,'Termina','right');
 if(key==='clan_patch'||key==='clan_rink'){
  drawText(ctx,state.firstName.toUpperCase(),48,1036,26,nameInk,700,'Termina');
  drawText(ctx,state.lastName.toUpperCase(),44,key==='clan_rink'?1090:1074,60,nameInk,810,'Termina');
 }else{
  drawText(ctx,state.firstName.toUpperCase(),48,1030,26,'#9fb5c7',700,'Termina');
  drawText(ctx,state.lastName.toUpperCase(),44,1070,61,ink,810,'Termina');
 }
 const codes=state.statCodes||(state.position==='G'?goalieCodes:skaterCodes);
 const y=key==='clan_rink'?1169:1168,statInk=key==='clan_patch'?'#262933':key==='clan_rink'?'#0c3158':'#f3f7fa';
 codes.forEach((code,i)=>drawText(ctx,code,89+i*144,y,18,statInk,110,'Termina','center'));
 activeStats().forEach((value,i)=>drawText(ctx,String(Math.min(99,value+level)),89+i*144,1220,33,statInk,110,'Termina','center'));
 if(state.exclusive)drawExclusiveFrame(ctx,theme);
}
