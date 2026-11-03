'use strict';
/* CENTRAL C · COMMUNITY ELITE: the card of players who wear the pink Central C avatar. A big
   letter C is the motif of every look. Three looks on the Default layout:
   Pink Crown (light pink, a crowned ring-letter C, sparkles), Neon Pink (a night with a glowing
   neon C and a grid floor), Velvet Gold (magenta velvet, a gold C monogram in a laurel wreath).
   The field «Издание» (editionLabel) is the header pill; empty shows ELITE. */
const CC_STYLES={
  cc1:{name:'Central C · Pink Crown',a:'#ff4fa3',b:'#ffc2df',ink:'#4a0f2c',top:'#fff1f7',bottom:'#ffc9e2',band:'#4a0f2c',stats:'#fff5fa',statInk:'#4a0f2c',muted:'#a35a7f',dark:false,tag:'COMMUNITY ELITE',title:'Розовая корона.',hint:'Светло-розовая карта: огромная буква C с короной за игроком, блёстки.'},
  cc2:{name:'Central C · Neon Pink',a:'#ff2e9a',b:'#ff9ad5',ink:'#12020c',top:'#2a0720',bottom:'#08020a',band:'#08020a',stats:'#0d0310',statInk:'#ffffff',muted:'#d79ac0',dark:true,tag:'ELITE',title:'Неоновая C.',hint:'Ночь, светящаяся неоновая буква C и сетка пола, розовое свечение.'},
  cc3:{name:'Central C · Velvet Gold',a:'#f2c14e',b:'#ff6fb5',ink:'#2a0418',top:'#7a0f4a',bottom:'#2a0418',band:'#2a0418',stats:'#24030f',statInk:'#ffffff',muted:'#e8b8cf',dark:true,tag:'CENTRAL C · ELITE',title:'Бархат и золото.',hint:'Тёмно-малиновый бархат, золотая монограмма C в лавровом венке.'},
};
for(const [key,s] of Object.entries(CC_STYLES)){
  collections[key]={name:s.name,fileTag:'CentralC',label:'CENTRAL C',issue:'ELITE',eyebrow:s.name.toUpperCase(),title:s.title,
    hint:s.hint+' Карта элиты комьюнити: розовая ава Central C.',surfaceA:s.top,surfaceB:s.bottom,ink:s.dark?'#ffffff':s.ink,muted:s.muted,
    band:s.band,plate:'#000',stats:s.stats,statInk:s.statInk,dark:s.dark,accentA:s.a,accentB:s.b,numInk:s.dark?'#ffffff0d':'#4a0f2c12'};
}
const ccS=()=>CC_STYLES[state.collection]||CC_STYLES.cc1;
const ccIssue=()=>(state.editionLabel||'').trim().toUpperCase()||'ELITE';
function ccGlow(ctx,x,y,r,color){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);}
// The letter C: a thick open ring, the gap facing right.
function ccLetter(ctx,x,y,r,w,color,gap=.72){ctx.save();ctx.strokeStyle=color;ctx.lineWidth=w;ctx.lineCap='round';
  ctx.beginPath();ctx.arc(x,y,r,gap/2,Math.PI*2-gap/2);ctx.stroke();ctx.restore();}
function ccSparkle(ctx,x,y,r,color){ctx.save();ctx.fillStyle=color;ctx.beginPath();
  for(let i=0;i<8;i++){const a=i*Math.PI/4,l=i%2?r*.22:r;ctx.lineTo(x+Math.cos(a)*l,y+Math.sin(a)*l);}ctx.closePath();ctx.fill();ctx.restore();}
function ccCrown(ctx,x,y,w,color,line){ctx.save();ctx.translate(x,y);const h=w*.62;ctx.fillStyle=color;ctx.beginPath();
  ctx.moveTo(-w/2,h*.5);ctx.lineTo(-w/2,-h*.2);ctx.lineTo(-w*.25,h*.1);ctx.lineTo(0,-h*.5);ctx.lineTo(w*.25,h*.1);ctx.lineTo(w/2,-h*.2);ctx.lineTo(w/2,h*.5);ctx.closePath();ctx.fill();
  if(line){ctx.strokeStyle=line;ctx.lineWidth=3;ctx.stroke();}
  for(const [px,py] of [[-w/2,-h*.2],[0,-h*.5],[w/2,-h*.2]]){ctx.beginPath();ctx.arc(px,py,w*.07,0,Math.PI*2);ctx.fill();}ctx.restore();}
function ccLeaf(ctx,x,y,a,len,color){ctx.save();ctx.translate(x,y);ctx.rotate(a);ctx.fillStyle=color;ctx.beginPath();
  ctx.moveTo(0,0);ctx.quadraticCurveTo(len*.5,-len*.32,len,0);ctx.quadraticCurveTo(len*.5,len*.32,0,0);ctx.fill();ctx.restore();}
function ccWreath(ctx,cx,cy,r,color){for(const side of [-1,1])for(let i=0;i<9;i++){const t=Math.PI*(.62+i*.085),a=side<0?Math.PI-t:t;
  const x=cx+Math.cos(a)*r,y=cy+Math.sin(a)*r;ccLeaf(ctx,x,y,a+(side<0?-1:1)*Math.PI*.62,34,color);}}

function drawCcMotif(ctx){
  const s=ccS(),c=state.collection;ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  if(c==='cc1'){
    ccGlow(ctx,660,400,440,'#ffffffcc');
    ccLetter(ctx,660,410,270,70,'#ffb3d6');ccLetter(ctx,660,410,270,18,s.a);
    ccCrown(ctx,660,150,130,s.a,'#ffffff');
    ctx.globalAlpha=.4;ctx.strokeStyle=s.a;ctx.lineWidth=2;ctx.beginPath();ctx.arc(660,410,340,0,Math.PI*2);ctx.stroke();ctx.globalAlpha=1;
    const r=sRand(61);for(let i=0;i<34;i++)ccSparkle(ctx,330+r()*570,110+r()*700,5+r()*14,i%3?s.a:'#ffffff');
  }else if(c==='cc2'){
    ccGlow(ctx,650,400,460,'#ff2e9a44');
    // a grid floor going to the horizon
    ctx.save();ctx.globalAlpha=.45;ctx.strokeStyle=s.a;ctx.lineWidth=2;const hy=560;
    for(let i=-10;i<=10;i++){ctx.beginPath();ctx.moveTo(650+i*14,hy);ctx.lineTo(650+i*120,865);ctx.stroke();}
    for(let k=0;k<8;k++){const y=hy+Math.pow(k/7,1.8)*305;ctx.beginPath();ctx.moveTo(300,y);ctx.lineTo(900,y);ctx.stroke();}ctx.restore();
    ctx.save();ctx.shadowColor=s.a;ctx.shadowBlur=40;ccLetter(ctx,650,360,240,26,s.a);ctx.shadowBlur=14;ccLetter(ctx,650,360,240,8,'#ffe1f1');ctx.restore();
    const r=sRand(62);ctx.fillStyle='#ffffff';for(let i=0;i<60;i++){ctx.globalAlpha=.25+r()*.6;ctx.beginPath();ctx.arc(r()*900,100+r()*440,.7+r()*1.6,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
  }else{
    // velvet: soft diagonal folds
    for(let i=0;i<9;i++){const x=260+i*90,g=ctx.createLinearGradient(x,0,x+90,0);g.addColorStop(0,'#00000000');g.addColorStop(.5,'#ffffff12');g.addColorStop(1,'#00000022');ctx.fillStyle=g;ctx.fillRect(x,95,90,770);}
    ccGlow(ctx,650,380,380,'#ff6fb540');
    ccWreath(ctx,650,390,250,s.a);
    ctx.save();ctx.shadowColor='#00000088';ctx.shadowBlur=18;ccLetter(ctx,650,380,170,46,s.a);ctx.restore();
    ccLetter(ctx,650,380,170,10,'#fff1c2');
    ccCrown(ctx,650,150,96,s.a);
    const r=sRand(63);for(let i=0;i<18;i++)ccSparkle(ctx,330+r()*570,120+r()*620,4+r()*9,'#fff1c2');
  }
  ctx.restore();
}
function drawCcHeader(ctx){
  const s=ccS();ctx.fillStyle=s.dark?'#000000aa':'#ffffffcc';ctx.fillRect(0,12,900,83);
  ccLetter(ctx,66,52,20,9,s.a);
  drawText(ctx,'CENTRAL C',104,65,26,s.dark?'#ffffff':s.ink,420);
  const t=ccIssue(),w=Math.max(120,t.length*17+44);roundRect(ctx,850-w,30,w,40,20,s.a);drawText(ctx,t,850-w/2,59,19,s.dark?s.ink:'#ffffff',w-20,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(48,90,804,3);
}
function drawCcPlate(ctx,theme,level){
  const s=ccS(),x=35,y=112,w=270,h=250;ctx.save();
  if(s.dark){ctx.shadowColor=s.a+'77';ctx.shadowBlur=26;roundRect(ctx,x,y,w,h,22,'#000000cc');ctx.shadowColor='transparent';ctx.strokeStyle=s.a;ctx.lineWidth=3;sRound(ctx,x,y,w,h,22);ctx.stroke();}
  else{roundRect(ctx,x,y,w,h,22,'#ffffffe6');ctx.strokeStyle=s.a;ctx.lineWidth=4;sRound(ctx,x,y,w,h,22);ctx.stroke();}
  ccLetter(ctx,x+w-40,y+40,15,6,s.a);
  drawText(ctx,String(state.baseOvr+level),x+22,y+150,140,s.dark?s.a:s.ink,230);drawText(ctx,'OVR',x+28,y+205,20,s.dark?s.b:s.muted,90);
  roundRect(ctx,x+w-118,y+176,94,46,23,s.dark?s.a:s.ink);drawText(ctx,state.position,x+w-71,y+208,23,s.dark?s.ink:'#ffffff',80,'Termina','center');ctx.restore();
}
function drawCcFront(ctx){
  if(!state.photo)return;  // the placeholder keeps its NO PHOTO line free
  const s=ccS();ctx.save();ctx.translate(680,726);ctx.rotate(-.02);ctx.shadowColor='#00000066';ctx.shadowBlur=18;ctx.shadowOffsetY=6;
  const w=Math.max(220,s.tag.length*21+80);roundRect(ctx,-w/2,-36,w,72,36,s.dark?s.a:s.ink);ctx.shadowColor='transparent';
  ccLetter(ctx,-w/2+40,0,13,6,s.dark?s.ink:s.a);drawText(ctx,s.tag,16,10,22,s.dark?s.ink:'#ffffff',w-90,'Termina','center');ctx.restore();
}
function drawCcFrame(ctx){
  const s=ccS(),g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.b);g.addColorStop(.5,s.a);g.addColorStop(1,s.b);
  ctx.save();if(s.dark){ctx.shadowColor=s.a;ctx.shadowBlur=16;}ctx.strokeStyle=g;ctx.lineWidth=9;sRound(ctx,4,4,892,1252,24);ctx.stroke();ctx.restore();
}
