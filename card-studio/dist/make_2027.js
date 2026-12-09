'use strict';
/* Player-authored MAKE collections built as native Card Studio theme kits. */
const MAKE_2027={
 make_darkside:{name:'Тёмная сторона льда',author:'@allnw9',fileTag:'Darkside',ink:'#ffeded',muted:'#ff8a8a',bg:['#090e1b','#03050b'],accent:'#ff464d',plate:'#101424',stats:'#100e18',band:'#090b13'},
 make_iceos:{name:'IceOS 98',author:'naice',fileTag:'IceOS98',ink:'#102a66',muted:'#4966a3',bg:['#4c83de','#a2c7ee'],accent:'#2049b4',plate:'#e8edf8',stats:'#dce4f2',band:'#143a86'},
 make_snowglobe:{name:'Снежный шар',author:'legare29',fileTag:'Snowglobe',ink:'#fff5dd',muted:'#dbbf85',bg:['#0b1725','#020812'],accent:'#e9c58d',plate:'#142234',stats:'#0b1725',band:'#0b1422'},
};
for(const [key,s] of Object.entries(MAKE_2027))collections[key]={name:s.name,fileTag:s.fileTag,label:s.name.toUpperCase(),issue:'FACEOFF MAKE',eyebrow:`MAKE · ${s.author}`,title:s.name,hint:`Автор шаблона: ${s.author}.`,surfaceA:s.bg[0],surfaceB:s.bg[1],ink:s.ink,muted:s.muted,band:s.band,plate:s.plate,stats:s.stats,statInk:s.ink,dark:key!=='make_iceos',accentA:s.accent,accentB:s.muted,numInk:key==='make_iceos'?'#ffffff30':'#ffffff10'};
const makeS=()=>MAKE_2027[state.collection];
function makeLine(ctx,x1,y1,x2,y2,color,width=2){ctx.strokeStyle=color;ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();}
function drawMakeMotif(ctx){const c=state.collection,s=makeS();ctx.save();
 if(c==='make_darkside'){
  ctx.strokeStyle='#ff49485b';ctx.lineWidth=3;for(let i=0;i<5;i++){ctx.beginPath();ctx.arc(670,405,175+i*47,0,Math.PI*2);ctx.stroke();}
  ctx.shadowColor='#ff3344';ctx.shadowBlur=28;ctx.strokeStyle='#ff4545';ctx.lineWidth=5;
  for(const [x,y,z] of [[45,375,1],[835,235,.7],[740,750,.5]]){ctx.save();ctx.translate(x,y);ctx.scale(z,z);ctx.beginPath();ctx.moveTo(-50,90);ctx.bezierCurveTo(70,-85,-100,-50,60,-160);ctx.stroke();ctx.restore();}
  ctx.shadowBlur=0;ctx.fillStyle='#03060c';for(let i=0;i<18;i++){const x=i*56-20,h=110+(i*47)%120;ctx.beginPath();ctx.moveTo(x-32,850);ctx.lineTo(x,850-h);ctx.lineTo(x+32,850);ctx.fill();}
 }else if(c==='make_iceos'){
  ctx.fillStyle='#d9edff';for(const [x,y,w] of [[70,205,135],[505,155,185],[380,445,100]]){ctx.fillRect(x,y,w,24);ctx.fillRect(x+22,y-20,w-48,20);ctx.fillRect(x+12,y+23,w-22,15);}
  ctx.fillStyle='#62ab45';ctx.beginPath();ctx.moveTo(0,745);ctx.quadraticCurveTo(390,590,900,740);ctx.lineTo(900,850);ctx.lineTo(0,850);ctx.fill();
  ctx.fillStyle='#164481';ctx.fillRect(355,125,155,150);ctx.fillStyle='#e7f6ff';ctx.font='bold 22px monospace';ctx.fillText('FACEOFF OS',370,164);ctx.beginPath();ctx.arc(430,218,32,0,Math.PI*2);ctx.fill();ctx.fillStyle='#164481';ctx.beginPath();ctx.arc(430,218,20,0,Math.PI*2);ctx.fill();
  ctx.fillStyle='#214da9';ctx.fillRect(355,315,225,96);ctx.fillStyle='#eff8ff';ctx.font='bold 20px monospace';ctx.fillText('ICE.EXE  /  READY',371,353);
 }else{
  ctx.strokeStyle='#d6e8f480';ctx.lineWidth=7;ctx.beginPath();ctx.arc(660,420,310,Math.PI*1.03,Math.PI*1.97);ctx.stroke();ctx.strokeStyle='#e8c48a';ctx.lineWidth=9;ctx.beginPath();ctx.ellipse(660,745,250,42,0,0,Math.PI*2);ctx.stroke();
  ctx.fillStyle='#ffffffaa';for(let i=0;i<72;i++){const x=340+(i*127)%550,y=120+(i*73)%610;ctx.beginPath();ctx.arc(x,y,i%7?2:4,0,Math.PI*2);ctx.fill();}
  for(const [x,y,r] of [[405,325,15],[780,255,9],[515,635,7]]){makeLine(ctx,x-r,y,x+r,y,s.accent,2);makeLine(ctx,x,y-r,x,y+r,s.accent,2);}
 }
 ctx.restore();}
function drawMakeHeader(ctx){const s=makeS();drawText(ctx,'FACEOFF MAKE',48,64,28,s.ink,590);drawText(ctx,'2027',850,64,24,s.muted,160,'Termina','right');makeLine(ctx,48,90,852,90,s.accent,3);}
function drawMakeFront(ctx){const s=makeS();ctx.save();
 if(state.collection==='make_darkside'){ctx.strokeStyle=s.accent;ctx.lineWidth=4;ctx.shadowColor=s.accent;ctx.shadowBlur=17;ctx.beginPath();ctx.arc(650,412,302,-2.4,.85);ctx.stroke();}
 if(state.collection==='make_iceos'){roundRect(ctx,490,675,330,73,4,'#e8edf8');drawText(ctx,'PLAYER FOUND',655,722,24,'#163c91',290,'Termina','center');}
 if(state.collection==='make_snowglobe'){ctx.strokeStyle='#ffffff77';ctx.lineWidth=4;ctx.beginPath();ctx.arc(660,420,307,-2.55,-.7);ctx.stroke();}
 ctx.restore();}
function drawMakePlate(ctx,theme,level){const s=makeS();ctx.save();ctx.shadowColor='#00000077';ctx.shadowBlur=18;roundRect(ctx,38,120,278,238,state.collection==='make_iceos'?3:18,s.plate);ctx.shadowBlur=0;drawText(ctx,String(state.baseOvr+level),54,251,136,s.ink,245);drawText(ctx,'OVR',60,285,18,s.muted,150);roundRect(ctx,56,303,116,43,5,s.accent);drawText(ctx,state.position,114,334,25,state.collection==='make_iceos'?'#ffffff':'#09101a',96,'Termina','center');ctx.restore();}
function drawMakeFrame(ctx){const s=makeS();ctx.save();ctx.strokeStyle=s.accent;ctx.lineWidth=state.collection==='make_iceos'?7:5;ctx.shadowColor=s.accent;ctx.shadowBlur=state.collection==='make_darkside'?15:0;ctx.beginPath();ctx.roundRect(5,5,890,1250,24);ctx.stroke();ctx.shadowBlur=0;drawText(ctx,`Шаблон: ${s.author}`,840,1237,14,s.muted,330,'Arial','right');ctx.restore();}
