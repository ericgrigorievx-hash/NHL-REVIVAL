'use strict';
/* ALL★STAR: the series of the promotion «Переезд из ICE Cards», four teams of the KHL All-Star Game
   2026. The background is the approved art of each team (assets/allstar_<team>.jpg: night sky,
   stars, the outline lettering ALL★STAR, a range of peaks): RUS Stars grey, World Stars graphite
   black, Ural Stars copper, U23 Stars malachite. Without the image (not loaded yet) a drawn
   stand-in of the same scene is used. */
const AS_TEAMS={
  as_rus:{team:'RUS STARS',sky:['#62666c','#43474d'],glow:'#ffffff2e',peaks:['#f4f6f8','#c9cdd2','#9a9ea4','#6d7178'],line:'#ffffff',band:'#2c2f34',stats:'#36393f',muted:'#d5d9de'},
  as_world:{team:'WORLD STARS',sky:['#1d2025','#0b0c0f'],glow:'#ffffff24',peaks:['#e9ecf0','#a7adb4','#5d636b','#2b2f35'],line:'#e9ecf0',band:'#0b0c0f',stats:'#14161a',muted:'#b9bec5'},
  as_ural:{team:'URAL STARS',sky:['#3b1d0e','#1e0e06'],glow:'#ffd9b826',peaks:['#fbd8b9','#e2a072','#b0653a','#5c2c14'],line:'#f6c79f',band:'#1c0d06',stats:'#26130a',muted:'#e6b48f'},
  as_u23:{team:'U23 STARS',sky:['#0d3a29','#05170f'],glow:'#c8ffe624',peaks:['#c2f7de','#6fdcae','#2f9c71','#11563c'],line:'#a8f0cf',band:'#05170f',stats:'#0a2219',muted:'#8fd9b7'},
};
for(const [code,t] of Object.entries(AS_TEAMS)){
  collections[code]={name:`All★Star · ${t.team.replace(' STARS',' Stars')}`,fileTag:'AllStar',label:'ALL STAR',issue:t.team,eyebrow:`ALL★STAR · ${t.team}`,title:'Звезда переезда.',hint:'Карты акции «Переезд из ICE Cards»: ночное небо, звёзды, горы и контурная надпись ALL★STAR в цвете команды.',surfaceA:t.sky[0],surfaceB:t.sky[1],ink:'#ffffff',muted:t.muted,band:t.band,plate:'#00000000',stats:t.stats,statInk:'#ffffff',dark:true,accentA:t.peaks[0],accentB:t.peaks[1],numInk:'#ffffff00'};
}
const asTeam=()=>AS_TEAMS[state.collection]||AS_TEAMS.as_rus;
// Background images per collection; the studio loads them here, the render script fills it itself.
var AS_BG=typeof AS_BG==='object'&&AS_BG?AS_BG:{};
if(typeof Image==='function'){for(const code of Object.keys(AS_TEAMS)){const img=new Image();img.onload=()=>{AS_BG[code]=img;if(typeof render==='function'&&String(state.collection)===code)render();};img.src=`assets/allstar_${code.slice(3)}.jpg`;}}
function asRand(seed){let s=seed>>>0;return()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};}
function asStar(ctx,cx,cy,r){ctx.beginPath();for(let i=0;i<10;i++){const a=-Math.PI/2+i*Math.PI/5,rr=i%2?r*.42:r;ctx.lineTo(cx+Math.cos(a)*rr,cy+Math.sin(a)*rr);}ctx.closePath();}
// One range of faceted peaks: every peak is two triangles, the lit face and the shaded one.
function asRange(ctx,seed,base,amp,step,lit,shade,tall){
  const r=asRand(seed);const pts=[];let x=-40;
  while(x<960){const peak=tall&&Math.abs(x-tall.x)<step?tall.h:amp*(.45+r()*.55);pts.push([x,base-peak,x+step*(.35+r()*.3)]);x+=step*(.7+r()*.6);}
  ctx.fillStyle=shade;ctx.beginPath();ctx.moveTo(-40,base+400);for(const [px,py] of pts)ctx.lineTo(px,py);ctx.lineTo(960,base+400);ctx.closePath();ctx.fill();
  ctx.fillStyle=lit;for(let i=0;i<pts.length;i++){const [px,py]=pts[i];const left=pts[i-1]?pts[i-1][2]:px-step*.6;const bot=base+20+r()*40;
    ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(left,bot);ctx.lineTo(px+(r()-.5)*step*.25,bot+30);ctx.closePath();ctx.fill();}
}
function drawAsMotif(ctx){
  const t=asTeam();const bg=AS_BG[state.collection];
  if(bg){ctx.drawImage(bg,0,0,900,1260);const fog=ctx.createLinearGradient(0,700,0,860);fog.addColorStop(0,t.band+'00');fog.addColorStop(1,t.band);ctx.fillStyle=fog;ctx.fillRect(0,700,900,160);return;}
  const sky=ctx.createLinearGradient(0,0,0,860);sky.addColorStop(0,t.sky[0]);sky.addColorStop(1,t.sky[1]);ctx.fillStyle=sky;ctx.fillRect(0,0,900,1260);
  const glow=ctx.createRadialGradient(560,40,10,560,40,420);glow.addColorStop(0,t.glow);glow.addColorStop(1,'#ffffff00');ctx.fillStyle=glow;ctx.fillRect(0,0,900,600);
  const r=asRand(2026);ctx.fillStyle='#ffffff';
  for(let i=0;i<120;i++){ctx.globalAlpha=.25+r()*.6;const s=r()<.12?2.6:1.3;ctx.beginPath();ctx.arc(r()*900,96+r()*420,s,0,Math.PI*2);ctx.fill();}
  ctx.globalAlpha=1;
  // outline lettering ALL★STAR, slanted, across the card above the peaks
  ctx.save();ctx.translate(0,395);ctx.transform(1,0,-.2,1,0,0);ctx.font='900 132px Termina, "Arial Black", Arial, sans-serif';ctx.lineWidth=2.5;ctx.strokeStyle=t.line;ctx.globalAlpha=.42;
  ctx.strokeText('ALL',40,0);const w=ctx.measureText('ALL').width;asStar(ctx,40+w+70,-48,58);ctx.stroke();ctx.strokeText('STAR',40+w+140,0);ctx.restore();
  // three ranges: far and light, middle, near and dark; one tall peak in the middle
  asRange(ctx,11,700,250,92,t.peaks[0],t.peaks[1],{x:560,h:420});
  asRange(ctx,23,770,170,78,t.peaks[1],t.peaks[2]);
  asRange(ctx,37,830,110,64,t.peaks[2],t.peaks[3]);
  const fog=ctx.createLinearGradient(0,640,0,860);fog.addColorStop(0,t.band+'00');fog.addColorStop(1,t.band);ctx.fillStyle=fog;ctx.fillRect(0,640,900,220);
}
function drawAsHeader(ctx){
  const t=asTeam();ctx.fillStyle='#00000059';ctx.fillRect(0,12,900,84);
  ctx.fillStyle=t.peaks[0];asStar(ctx,62,54,20);ctx.fill();
  drawText(ctx,'ALL STAR',96,67,30,'#ffffff',330);
  ctx.save();ctx.strokeStyle=t.peaks[0];ctx.lineWidth=3;ctx.beginPath();ctx.roundRect(612,28,250,48,24);ctx.stroke();ctx.restore();
  drawText(ctx,t.team,737,61,19,t.peaks[0],220,'Termina','center');
}
function drawAsPlate(ctx,theme,level){
  const t=asTeam();ctx.save();ctx.fillStyle='#00000066';ctx.beginPath();ctx.roundRect(35,112,262,250,20);ctx.fill();
  ctx.strokeStyle=t.peaks[0];ctx.lineWidth=3;ctx.stroke();ctx.restore();
  drawText(ctx,String(state.baseOvr+level),58,250,148,'#ffffff',225);
  drawText(ctx,'OVR',62,305,22,t.peaks[0],90);
  roundRect(ctx,170,276,104,46,23,t.peaks[0]);drawText(ctx,state.position,222,308,23,t.band,84,'Termina','center');
}
function drawAsFront(){}
function drawAsFrame(ctx){const t=asTeam();ctx.save();ctx.strokeStyle=t.peaks[0];ctx.lineWidth=5;ctx.beginPath();ctx.roundRect(6,6,888,1248,22);ctx.stroke();ctx.restore();}
const AS_KIT={motif:drawAsMotif,header:drawAsHeader,front:drawAsFront,plate:drawAsPlate,frame:drawAsFrame};
