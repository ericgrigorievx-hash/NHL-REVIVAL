'use strict';
/* NEW YEAR 2027: the winter collection on the Default layout (header, OVR plate, name band,
   stats). Five looks: a frosted Default with a snowflake in place of the rings, red and gold
   with baubles, midnight with a clock at 00:00 and fireworks, a fir with holiday lights, and an
   outdoor rink under the northern lights. Snow sits on the edge of the name band. */
const NY_STYLES={
  ny1:{name:'New Year · Frost',a:'#4f9cff',b:'#bfe3ff',ink:'#0f2747',bg:['#f3f8ff','#d6e6f7'],band:'#0f2747',stats:'#f6faff',statInk:'#0f2747',muted:'#5d7593',dark:false,tag:'FROSTED',title:'Лёд и иней.',hint:'Светлый Default во льду: вместо колец большая снежинка, иней по углам, снег на ленте.'},
  ny2:{name:'New Year · Red & Gold',a:'#e8b04a',b:'#ffe3a1',ink:'#2a0508',bg:['#a4111d','#3c0308'],band:'#2a0508',stats:'#21050a',statInk:'#fff1d6',muted:'#e7b7a8',dark:true,tag:'HAPPY NEW YEAR',title:'Красное с золотом.',hint:'Глубокий красный, золотые шары на лентах из шапки, бант и искры.'},
  ny3:{name:'New Year · Midnight',a:'#ffd166',b:'#7fb4ff',ink:'#05091a',bg:['#0f1a3d','#03050f'],band:'#03050f',stats:'#060b1d',statInk:'#ffffff',muted:'#9aa7c8',dark:true,tag:'00:00',title:'Полночь.',hint:'Тёмно-синяя ночь, циферблат на 00:00, золотой салют и «2027» за игроком.'},
  ny4:{name:'New Year · Garland',a:'#ff4d5e',b:'#ffd166',ink:'#04140c',bg:['#0f3b26','#03110a'],band:'#04140c',stats:'#05170e',statInk:'#ffffff',muted:'#9cc5ad',dark:true,tag:'HOLIDAY LIGHTS',title:'Гирлянда.',hint:'Тёмная хвоя, гирлянда с цветными лампочками, еловые ветки и снег.'},
  ny6:{name:'New Year · Ugly Sweater',a:'#e23b3b',b:'#f4ead2',ink:'#14301f',bg:['#c62f33','#8e1b20'],band:'#14301f',stats:'#14301f',statInk:'#f4ead2',muted:'#f2c9b8',dark:true,tag:'UGLY SWEATER',title:'Свитер с оленями.',hint:'Вязаный новогодний свитер: петли, зигзаги, пиксельные олени и снежинки.'},
  ny7:{name:'New Year · Snow Globe',a:'#ffd88a',b:'#bfe6ff',ink:'#120a24',bg:['#2b1d52','#0b0718'],band:'#0b0718',stats:'#120a24',statInk:'#ffffff',muted:'#b7acd6',dark:true,tag:'SNOW GLOBE',title:'Снежный шар.',hint:'Игрок внутри стеклянного снежного шара: снег внутри, блики стекла поверх, золотая подставка.'},
  ny8:{name:'New Year · Gift Wrap',a:'#ff4f8b',b:'#2fd1c5',ink:'#1b1030',bg:['#16b8ae','#0b6f78'],band:'#1b1030',stats:'#1b1030',statInk:'#ffffff',muted:'#c9f3ef',dark:true,tag:'OPEN ME',title:'Подарок.',hint:'Карточка-подарок: обёрточная бумага, атласная лента крест-накрест, большой бант и бирка.'},
  ny5:{name:'New Year · Northern Lights',a:'#5cf2b0',b:'#b48cff',ink:'#04121a',bg:['#0b2a3a','#02070d'],band:'#02070d',stats:'#04101a',statInk:'#ffffff',muted:'#9bc1cf',dark:true,tag:'OUTDOOR GAME',title:'Северное сияние.',hint:'Уличная коробка ночью: северное сияние, ели в снегу, прожекторы.'},
};
for(const [key,s] of Object.entries(NY_STYLES)){
  collections[key]={name:s.name,fileTag:'NewYear',label:'NEW YEAR',issue:'2027',eyebrow:s.name.toUpperCase(),title:s.title,
    hint:s.hint+' Новогодняя коллекция FACEOFF.',surfaceA:s.bg[0],surfaceB:s.bg[1],ink:s.dark?'#ffffff':s.ink,muted:s.muted,band:s.band,plate:'#000',stats:s.stats,statInk:s.statInk,dark:s.dark,accentA:s.a,accentB:s.b,numInk:s.dark?'#ffffff10':'#0f274714'};
}
const nyS=()=>NY_STYLES[state.collection]||NY_STYLES.ny1;

function nyGlow(ctx,x,y,r,color){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);}
// A six-armed snowflake with side branches.
function nySnowflake(ctx,x,y,r,color,lw){
  ctx.save();ctx.translate(x,y);ctx.strokeStyle=color;ctx.lineWidth=lw;ctx.lineCap='round';
  for(let i=0;i<6;i++){ctx.save();ctx.rotate(i*Math.PI/3);ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(0,-r);
    for(const [p,l] of [[.38,.26],[.62,.2],[.82,.13]]){ctx.moveTo(0,-r*p);ctx.lineTo(-r*l,-r*p-r*l*.9);ctx.moveTo(0,-r*p);ctx.lineTo(r*l,-r*p-r*l*.9);}
    ctx.stroke();ctx.restore();}
  ctx.beginPath();for(let i=0;i<=6;i++){const a=i*Math.PI/3-Math.PI/2;ctx.lineTo(Math.cos(a)*r*.2,Math.sin(a)*r*.2);}ctx.stroke();ctx.restore();
}
function nySnow(ctx,seed,n,color,y0=95,y1=860,max=4){const r=sRand(seed);ctx.fillStyle=color;
  for(let i=0;i<n;i++){const s=.8+r()*max;ctx.globalAlpha=.35+r()*.6;ctx.beginPath();ctx.arc(r()*900,y0+r()*(y1-y0),s,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;}
function nyBauble(ctx,x,y,r,color,top,line){
  ctx.save();ctx.strokeStyle=line;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,top);ctx.lineTo(x,y-r);ctx.stroke();
  roundRect(ctx,x-r*.28,y-r-r*.3,r*.56,r*.34,3,'#e9c46a');
  const g=ctx.createRadialGradient(x-r*.35,y-r*.35,r*.1,x,y,r);g.addColorStop(0,'#ffffff');g.addColorStop(.25,color);g.addColorStop(1,'#00000088');
  ctx.fillStyle=color;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();ctx.fillStyle=g;ctx.globalAlpha=.75;ctx.fill();ctx.globalAlpha=1;
  ctx.strokeStyle='#ffffff55';ctx.lineWidth=r*.08;ctx.beginPath();ctx.ellipse(x,y,r*.98,r*.32,0,0,Math.PI*2);ctx.stroke();ctx.restore();
}
function nySpark(ctx,x,y,r,color){ctx.save();ctx.fillStyle=color;ctx.beginPath();
  for(let i=0;i<8;i++){const a=i*Math.PI/4,l=i%2?r*.28:r;ctx.lineTo(x+Math.cos(a)*l,y+Math.sin(a)*l);}ctx.closePath();ctx.fill();ctx.restore();}
function nyFirework(ctx,x,y,r,color,rays,seed){const rnd=sRand(seed);ctx.save();ctx.lineCap='round';nyGlow(ctx,x,y,r*1.1,color+'40');
  for(let i=0;i<rays;i++){const a=i/rays*Math.PI*2+rnd()*.1,l=r*(.75+rnd()*.25);ctx.strokeStyle=color;ctx.globalAlpha=.9;ctx.lineWidth=3;
    ctx.beginPath();ctx.moveTo(x+Math.cos(a)*r*.25,y+Math.sin(a)*r*.25);ctx.lineTo(x+Math.cos(a)*l,y+Math.sin(a)*l);ctx.stroke();
    ctx.fillStyle='#ffffff';ctx.beginPath();ctx.arc(x+Math.cos(a)*l,y+Math.sin(a)*l,3.2,0,Math.PI*2);ctx.fill();}
  ctx.restore();}
function nyFir(ctx,x,y,w,h,color,snow){ctx.save();ctx.fillStyle=color;
  for(let i=0;i<4;i++){const tw=w*(1-i*.2),ty=y-h*i*.24;ctx.beginPath();ctx.moveTo(x-tw/2,ty);ctx.lineTo(x,ty-h*.42);ctx.lineTo(x+tw/2,ty);ctx.closePath();ctx.fill();
    if(snow){ctx.fillStyle=snow;ctx.beginPath();ctx.moveTo(x-tw*.18,ty-h*.27);ctx.lineTo(x,ty-h*.42);ctx.lineTo(x+tw*.18,ty-h*.27);ctx.closePath();ctx.fill();ctx.fillStyle=color;}}
  ctx.fillRect(x-w*.05,y,w*.1,h*.08);ctx.restore();}
function nyBulb(ctx,x,y,a,color){ctx.save();nyGlow(ctx,x,y+14,46,color+'99');ctx.translate(x,y);ctx.rotate(a);
  roundRect(ctx,-6,-4,12,10,2,'#2b2b2b');ctx.fillStyle=color;ctx.beginPath();ctx.ellipse(0,18,11,17,0,0,Math.PI*2);ctx.fill();
  ctx.fillStyle='#ffffffaa';ctx.beginPath();ctx.ellipse(-4,12,3,6,0,0,Math.PI*2);ctx.fill();ctx.restore();}
function nyBranch(ctx,x,y,len,ang,color){ctx.save();ctx.translate(x,y);ctx.rotate(ang);ctx.strokeStyle=color;ctx.lineCap='round';
  ctx.lineWidth=6;ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(len,0);ctx.stroke();ctx.lineWidth=3;
  for(let p=12;p<len;p+=11){const l=26*(1-p/len)+10;ctx.beginPath();ctx.moveTo(p,0);ctx.lineTo(p+l*.6,-l);ctx.moveTo(p,0);ctx.lineTo(p+l*.6,l);ctx.stroke();}ctx.restore();}
// Frost in a corner: a fan of thin crystal needles.
function nyFrost(ctx,x,y,r,a0,a1,color,seed){const rnd=sRand(seed);ctx.save();ctx.strokeStyle=color;ctx.lineCap='round';
  for(let i=0;i<26;i++){const a=a0+(a1-a0)*rnd(),l=r*(.3+rnd()*.7),ex=x+Math.cos(a)*l,ey=y+Math.sin(a)*l;ctx.lineWidth=1+rnd()*2.2;ctx.globalAlpha=.25+rnd()*.5;
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(ex,ey);for(const p of [.4,.65,.85]){const px=x+Math.cos(a)*l*p,py=y+Math.sin(a)*l*p,b=l*.12;
      ctx.moveTo(px,py);ctx.lineTo(px+Math.cos(a+.7)*b,py+Math.sin(a+.7)*b);ctx.moveTo(px,py);ctx.lineTo(px+Math.cos(a-.7)*b,py+Math.sin(a-.7)*b);}ctx.stroke();}
  ctx.restore();}

// --- Ugly Sweater: knit stitches and pixel motifs ------------------------------------------
const NY_DEER=['..x.x.......','..xxx.......','...xx.......','...xxxxxxxx.','....xxxxxxxx','....xxxxxxx.','....x.x..x.x','....x.x..x.x'];
const NY_FLAKE=['...x...','.x.x.x.','..xxx..','xxxxxxx','..xxx..','.x.x.x.','...x...'];
function nyStitch(ctx,x,y,u,color){ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+u*.5,y+u*.9);ctx.lineTo(x+u*.5,y+u*.55);ctx.closePath();ctx.fill();
  ctx.beginPath();ctx.moveTo(x+u,y);ctx.lineTo(x+u*.5,y+u*.9);ctx.lineTo(x+u*.5,y+u*.55);ctx.closePath();ctx.fill();}
function nyKnitRow(ctx,y,u,color,shadow){for(let x=0;x<900;x+=u){nyStitch(ctx,x+1,y+1,u,shadow);nyStitch(ctx,x,y,u,color);}}
function nyPixels(ctx,map,x,y,u,color,flip){ctx.fillStyle=color;map.forEach((row,j)=>[...row].forEach((ch,i)=>{if(ch==='x'){const ii=flip?row.length-1-i:i;
  ctx.fillRect(x+ii*u,y+j*u,u-1,u-1);}}));}
function nySweater(ctx,s){
  ctx.fillStyle=s.bg[0];ctx.fillRect(0,95,900,770);
  const u=18,cream='#f4ead2',green='#1f6b3a',dark='#00000033';
  for(let y=95;y<865;y+=u)nyKnitRow(ctx,y,u,(Math.floor((y-95)/u)%2)?'#cf3438':'#bf2c31',dark);
  const band=(y,h,col)=>{ctx.fillStyle=col;ctx.fillRect(0,y,900,h);for(let yy=y;yy<y+h;yy+=u)nyKnitRow(ctx,yy,u,col,dark);};
  band(150,72,green);band(700,72,green);
  // zigzag cream on the green bands
  for(const y0 of [150,700])for(let x=0;x<900;x+=u*2){nyStitch(ctx,x,y0+18,u,cream);nyStitch(ctx,x+u,y0+36,u,cream);}
  for(let i=0;i<4;i++){nyPixels(ctx,NY_DEER,40+i*230,262,u*.9,cream,i%2);}
  for(let i=0;i<5;i++)nyPixels(ctx,NY_FLAKE,30+i*190,500+(i%2)*60,u*.8,cream,false);
  for(let i=0;i<5;i++)nyPixels(ctx,NY_FLAKE,120+i*190,600-(i%2)*40,u*.45,'#ffd166',false);
  // a darker fold at the edges, like a real sweater
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,'#00000055');g.addColorStop(.12,'#00000000');g.addColorStop(.88,'#00000000');g.addColorStop(1,'#00000055');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
}
// --- Snow Globe ---------------------------------------------------------------------------
const NY_GLOBE={x:620,y:440,r:340};
function nyGlobeBack(ctx,s){
  const sky=ctx.createLinearGradient(0,95,0,865);sky.addColorStop(0,'#2b1d52');sky.addColorStop(1,'#0b0718');ctx.fillStyle=sky;ctx.fillRect(0,95,900,770);
  const r0=sRand(71);ctx.fillStyle='#ffffff';for(let i=0;i<60;i++){ctx.globalAlpha=.2+r0()*.5;ctx.beginPath();ctx.arc(r0()*900,100+r0()*700,.8+r0()*1.4,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
  const {x,y,r}=NY_GLOBE;ctx.save();ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.clip();
  const g=ctx.createRadialGradient(x-r*.3,y-r*.4,r*.1,x,y,r);g.addColorStop(0,'#5b7fd6');g.addColorStop(.7,'#2a3a86');g.addColorStop(1,'#1a1f55');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);
  // a tiny snowy village at the bottom of the globe
  ctx.fillStyle='#eef6ff';ctx.beginPath();ctx.ellipse(x,y+r*.82,r*1.05,r*.32,0,0,Math.PI*2);ctx.fill();
  for(const [hx,hw,hh,col] of [[x-250,90,70,'#7a3b2e'],[x+170,110,84,'#2e4f7a'],[x+275,70,56,'#6b2e7a']]){const hy=y+r*.66;
    ctx.fillStyle=col;ctx.fillRect(hx,hy-hh,hw,hh);ctx.fillStyle='#ffffff';ctx.beginPath();ctx.moveTo(hx-10,hy-hh+4);ctx.lineTo(hx+hw/2,hy-hh-hw*.45);ctx.lineTo(hx+hw+10,hy-hh+4);ctx.closePath();ctx.fill();
    ctx.fillStyle='#ffd88a';ctx.fillRect(hx+hw*.35,hy-hh*.6,hw*.3,hh*.3);}
  nyFir(ctx,x-150,y+r*.7,80,150,'#0f3a2a','#ffffff');nyFir(ctx,x+95,y+r*.72,60,110,'#0f3a2a','#ffffff');
  nySnow(ctx,72,140,'#ffffff',y-r,y+r,3.2);ctx.restore();
  // the gold base under the glass
  const by=y+r*.86;const bg=ctx.createLinearGradient(0,by,0,by+90);bg.addColorStop(0,'#ffe2a3');bg.addColorStop(.5,'#c9913d');bg.addColorStop(1,'#6b4415');
  ctx.fillStyle=bg;ctx.beginPath();ctx.moveTo(x-r*.72,by);ctx.lineTo(x+r*.72,by);ctx.lineTo(x+r*.86,by+90);ctx.lineTo(x-r*.86,by+90);ctx.closePath();ctx.fill();
  ctx.strokeStyle='#fff3cf';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(x-r*.74,by+16);ctx.lineTo(x+r*.74,by+16);ctx.stroke();
}
function nyGlobeGlass(ctx){
  const {x,y,r}=NY_GLOBE;ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  ctx.strokeStyle='#ffffff55';ctx.lineWidth=6;ctx.beginPath();ctx.arc(x,y,r,Math.PI*.82,Math.PI*2.18);ctx.stroke();
  ctx.strokeStyle='#ffffff';ctx.lineCap='round';ctx.globalAlpha=.55;ctx.lineWidth=16;ctx.beginPath();ctx.arc(x,y,r-38,Math.PI*1.08,Math.PI*1.32);ctx.stroke();
  ctx.globalAlpha=.35;ctx.lineWidth=9;ctx.beginPath();ctx.arc(x,y,r-70,Math.PI*1.12,Math.PI*1.2);ctx.stroke();
  ctx.globalAlpha=.25;ctx.lineWidth=10;ctx.beginPath();ctx.arc(x,y,r-30,Math.PI*.05,Math.PI*.2);ctx.stroke();
  ctx.globalAlpha=1;ctx.save();ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.clip();nySnow(ctx,73,45,'#ffffff',y-r,y+r*.6,3);ctx.restore();ctx.restore();
}
// --- Gift Wrap ----------------------------------------------------------------------------
function nyWrapPaper(ctx,s){
  ctx.fillStyle=s.bg[0];ctx.fillRect(0,95,900,770);
  ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();ctx.translate(450,480);ctx.rotate(-Math.PI/7);
  for(let i=-14;i<14;i++){ctx.fillStyle=i%2?'#13a79e':'#1cc4b8';ctx.fillRect(i*70,-900,70,1800);}
  ctx.restore();
  const r=sRand(81);for(let i=0;i<34;i++){const x=r()*900,y=110+r()*740;i%3?nySpark(ctx,x,y,8+r()*8,'#ffffffcc'):nySnowflake(ctx,x,y,14+r()*8,'#ffe9f2',3);}
}
function nyRibbon(ctx,s){
  const vx=640,hy=520,w=78;
  for(const [rx,ry,rw,rh] of [[vx-w/2,95,w,770],[0,hy-w/2,900,w]]){const g=rw>rh?ctx.createLinearGradient(0,ry,0,ry+rh):ctx.createLinearGradient(rx,0,rx+rw,0);
    g.addColorStop(0,'#c21f5c');g.addColorStop(.35,s.a);g.addColorStop(.5,'#ffb3cf');g.addColorStop(.65,s.a);g.addColorStop(1,'#c21f5c');ctx.fillStyle=g;ctx.fillRect(rx,ry,rw,rh);}
}
function nyBow(ctx,s,x,y,k){ctx.save();ctx.translate(x,y);ctx.scale(k,k);ctx.shadowColor='#00000055';ctx.shadowBlur=18;ctx.shadowOffsetY=6;
  const loop=(dir)=>{const g=ctx.createLinearGradient(0,-60,dir*150,60);g.addColorStop(0,'#ffb3cf');g.addColorStop(.5,s.a);g.addColorStop(1,'#a3134a');ctx.fillStyle=g;
    ctx.beginPath();ctx.moveTo(0,0);ctx.bezierCurveTo(dir*60,-120,dir*190,-90,dir*150,0);ctx.bezierCurveTo(dir*190,90,dir*60,110,0,0);ctx.fill();};
  loop(-1);loop(1);
  for(const dir of [-1,1]){ctx.fillStyle='#d42a6a';ctx.beginPath();ctx.moveTo(-14*dir,10);ctx.lineTo(dir*70,150);ctx.lineTo(dir*40,140);ctx.lineTo(dir*28,170);ctx.lineTo(dir*-4,20);ctx.closePath();ctx.fill();}
  ctx.shadowColor='transparent';const g=ctx.createRadialGradient(-8,-8,4,0,0,36);g.addColorStop(0,'#ffd1e1');g.addColorStop(1,'#c21f5c');ctx.fillStyle=g;ctx.beginPath();ctx.ellipse(0,0,36,30,0,0,Math.PI*2);ctx.fill();ctx.restore();}

function drawNyMotif(ctx,theme){
  const s=nyS(),c=state.collection;ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  if(c==='ny1'){
    nyGlow(ctx,680,385,420,'#ffffffcc');
    nySnowflake(ctx,680,385,300,'#b9d2ee',5);nySnowflake(ctx,680,385,300,'#ffffff',2);
    ctx.strokeStyle='#c9dcf2';ctx.lineWidth=2;ctx.beginPath();ctx.arc(680,385,330,0,Math.PI*2);ctx.stroke();
    nyFrost(ctx,0,95,330,0,Math.PI/2,'#9fc3ea',11);nyFrost(ctx,900,860,300,Math.PI,Math.PI*1.5,'#9fc3ea',12);
    for(const [x,y,r] of [[420,170,34],[850,620,26],[390,640,20]])nySnowflake(ctx,x,y,r,'#a9c6e8',3);
    nySnow(ctx,3,90,'#ffffff',95,860,3.5);nySnow(ctx,4,40,'#a6c3e6',95,860,2.5);
  }else if(c==='ny2'){
    nyGlow(ctx,620,420,520,'#ff5a4a55');
    ctx.globalAlpha=.12;ctx.strokeStyle=s.b;ctx.lineWidth=2;for(let i=0;i<14;i++){ctx.beginPath();ctx.moveTo(380+i*50,95);ctx.lineTo(280+i*50,865);ctx.stroke();}ctx.globalAlpha=1;
    for(const [x,y,r,col] of [[400,300,46,'#e8b04a'],[520,210,34,'#d21f2c'],[640,330,58,'#e8b04a'],[770,190,40,'#f6efe2'],[860,360,50,'#d21f2c'],[470,470,28,'#f6efe2'],[820,560,34,'#e8b04a']])nyBauble(ctx,x,y,r,col,95,'#e8b04acc');
    const r=sRand(21);for(let i=0;i<26;i++)nySpark(ctx,340+r()*560,110+r()*720,4+r()*12,i%3?'#ffe3a1':'#ffffff');
  }else if(c==='ny3'){
    nyGlow(ctx,650,360,460,'#3a63c955');
    ctx.save();ctx.globalAlpha=.22;drawText(ctx,'2027',640,660,220,s.a,620,'Termina','center');ctx.restore();
    // the clock: ticks, numerals at the quarters, both hands at twelve
    const cx=650,cy=330,R=210;ctx.save();ctx.strokeStyle='#ffd16699';ctx.lineWidth=4;ctx.beginPath();ctx.arc(cx,cy,R,0,Math.PI*2);ctx.stroke();ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(cx,cy,R-18,0,Math.PI*2);ctx.stroke();
    for(let i=0;i<60;i++){const a=i/60*Math.PI*2,l=i%5?10:24;ctx.lineWidth=i%5?2:5;ctx.beginPath();ctx.moveTo(cx+Math.cos(a)*(R-24),cy+Math.sin(a)*(R-24));ctx.lineTo(cx+Math.cos(a)*(R-24-l),cy+Math.sin(a)*(R-24-l));ctx.stroke();}
    ctx.lineCap='round';ctx.strokeStyle='#ffd166';ctx.lineWidth=12;ctx.beginPath();ctx.moveTo(cx,cy+20);ctx.lineTo(cx,cy-R*.52);ctx.stroke();ctx.lineWidth=7;ctx.beginPath();ctx.moveTo(cx,cy+26);ctx.lineTo(cx,cy-R*.78);ctx.stroke();
    ctx.fillStyle='#ffd166';ctx.beginPath();ctx.arc(cx,cy,14,0,Math.PI*2);ctx.fill();ctx.restore();
    nyFirework(ctx,420,200,110,'#ffd166',22,5);nyFirework(ctx,860,170,90,'#7fb4ff',18,6);nyFirework(ctx,840,600,70,'#ff7a9a',16,7);nyFirework(ctx,400,560,60,'#7fb4ff',14,8);
    nySnow(ctx,9,60,'#ffffff',95,860,1.6);
  }else if(c==='ny4'){
    nyGlow(ctx,640,420,480,'#2fa86a44');
    for(const [x,y,l,a] of [[900,120,300,Math.PI*.82],[900,330,240,Math.PI*.9],[340,95,220,Math.PI*.3],[900,700,260,Math.PI*1.08]])nyBranch(ctx,x,y,l,a,'#0a2a1a');
    nyFir(ctx,650,800,520,640,'#0b2f1e','#ffffff22');
    // two strings of lights sagging across the art
    const cols=['#ff4d5e','#ffd166','#4dc3ff','#7dff8a','#ff9a3d','#c78bff'];let k=0;
    for(const [y0,sag] of [[150,90],[420,110]]){ctx.strokeStyle='#123a26';ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(320,y0);ctx.quadraticCurveTo(610,y0+sag*2,900,y0-20);ctx.stroke();
      for(let i=0;i<=10;i++){const t=i/10,x=(1-t)*(1-t)*320+2*(1-t)*t*610+t*t*900,y=(1-t)*(1-t)*y0+2*(1-t)*t*(y0+sag*2)+t*t*(y0-20);nyBulb(ctx,x,y,(t-.5)*.5,cols[k++%cols.length]);}}
    nySnow(ctx,13,110,'#ffffff',95,860,3);
  }else if(c==='ny6'){
    nySweater(ctx,s);
  }else if(c==='ny7'){
    nyGlobeBack(ctx,s);
  }else if(c==='ny8'){
    nyWrapPaper(ctx,s);nyRibbon(ctx,s);
  }else{
    const sky=ctx.createLinearGradient(0,95,0,860);sky.addColorStop(0,'#05101c');sky.addColorStop(1,'#0e2f40');ctx.fillStyle=sky;ctx.fillRect(0,95,900,770);
    // the northern lights: soft waving ribbons
    for(const [y,amp,col,w] of [[210,60,'#5cf2b0',120],[300,70,'#3ee0c0',90],[160,45,'#b48cff',80],[250,50,'#8affd0',30]]){ctx.save();ctx.globalAlpha=.6;ctx.strokeStyle=col;ctx.lineWidth=w;ctx.filter='blur(18px)';ctx.beginPath();
      for(let x=0;x<=900;x+=20){const yy=y+Math.sin(x/140+y)*amp;x?ctx.lineTo(x,yy):ctx.moveTo(x,yy);}ctx.stroke();ctx.restore();}
    const r=sRand(17);ctx.fillStyle='#ffffff';for(let i=0;i<70;i++){ctx.globalAlpha=.3+r()*.6;ctx.beginPath();ctx.arc(r()*900,100+r()*380,.8+r()*1.6,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
    // snowy hills and firs
    ctx.fillStyle='#d9ecf5';ctx.beginPath();ctx.moveTo(0,700);ctx.quadraticCurveTo(250,620,480,690);ctx.quadraticCurveTo(700,610,900,670);ctx.lineTo(900,865);ctx.lineTo(0,865);ctx.closePath();ctx.fill();
    for(const [x,y,w,h] of [[370,720,150,300],[455,700,100,200],[790,700,170,340],[870,720,110,220],[700,720,90,170]])nyFir(ctx,x,y,w,h,'#06202b','#d9ecf5');
    nySnow(ctx,19,90,'#ffffff',95,860,2.6);
  }
  ctx.restore();
}
function drawNyHeader(ctx){
  const s=nyS();ctx.fillStyle=s.dark?'#00000066':'#ffffff99';ctx.fillRect(0,12,900,83);
  nySnowflake(ctx,72,52,24,s.dark?s.b:s.a,4);
  drawText(ctx,'NEW YEAR',112,65,26,s.dark?'#ffffff':s.ink,420);
  roundRect(ctx,730,30,122,40,20,s.a);drawText(ctx,'2027',791,59,20,s.dark?s.ink:'#ffffff',110,'Termina','center');
  ctx.fillStyle=s.dark?s.a+'88':'#b6c9de';ctx.fillRect(48,90,804,2);
}
function drawNyPlate(ctx,theme,level){
  const s=nyS(),x=35,y=112,w=270,h=250;ctx.save();
  if(s.dark){ctx.shadowColor=s.a+'66';ctx.shadowBlur=26;roundRect(ctx,x,y,w,h,22,'#000000cc');ctx.shadowColor='transparent';ctx.strokeStyle=s.a;ctx.lineWidth=4;sRound(ctx,x,y,w,h,22);ctx.stroke();}
  else{roundRect(ctx,x,y,w,h,22,'#ffffffd9');ctx.strokeStyle='#bcd5ef';ctx.lineWidth=3;sRound(ctx,x,y,w,h,22);ctx.stroke();}
  nySnowflake(ctx,x+w-40,y+40,22,s.dark?s.b:s.a,3);
  const num=s.dark?s.a:s.ink;drawText(ctx,String(state.baseOvr+level),x+22,y+150,140,num,230);drawText(ctx,'OVR',x+28,y+205,20,s.dark?s.b:s.muted,90);
  roundRect(ctx,x+w-118,y+176,94,46,23,s.dark?s.a:s.ink);drawText(ctx,state.position,x+w-71,y+208,23,s.dark?s.ink:'#ffffff',80,'Termina','center');ctx.restore();
}
// In front of the player: the look's tag on a pill, like the Halloween one.
function drawNyFront(ctx){
  const s=nyS();
  if(state.collection==='ny7')nyGlobeGlass(ctx);
  if(state.collection==='ny8'){nyBow(ctx,s,640,150,1);nyGiftTag(ctx,s);return;}
  ctx.save();ctx.translate(680,726);ctx.rotate(.018);ctx.shadowColor='#00000066';ctx.shadowBlur=18;ctx.shadowOffsetY=6;
  const w=Math.max(220,s.tag.length*22+80);roundRect(ctx,-w/2,-36,w,72,36,s.dark?s.a:'#ffffff');ctx.shadowColor='transparent';
  nySnowflake(ctx,-w/2+40,0,16,s.dark?s.ink:s.a,3);drawText(ctx,s.tag,18,10,22,s.dark?s.ink:s.ink,w-100,'Termina','center');ctx.restore();
}
// The gift tag on a string instead of the pill: «TO / FROM».
function nyGiftTag(ctx,s){ctx.save();ctx.translate(560,690);ctx.rotate(-.12);
  ctx.strokeStyle='#ffd1e1';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(-6,-30);ctx.bezierCurveTo(-40,-120,40,-160,80,-170);ctx.stroke();
  ctx.shadowColor='#00000066';ctx.shadowBlur=16;ctx.shadowOffsetY=6;ctx.fillStyle='#fffaf0';
  ctx.beginPath();ctx.moveTo(-30,-40);ctx.lineTo(230,-40);ctx.lineTo(230,60);ctx.lineTo(-30,60);ctx.lineTo(-70,10);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
  ctx.fillStyle=s.b;ctx.beginPath();ctx.arc(-38,10,9,0,Math.PI*2);ctx.fill();
  drawText(ctx,'TO: '+(state.lastName||'PLAYER').toUpperCase(),-8,0,19,s.ink,230);drawText(ctx,'FROM: FACEOFF · 2027',-8,38,15,'#c21f5c',230);ctx.restore();}
// Snow lying on the edge of the name band, then the frame.
function drawNyFrame(ctx){
  const s=nyS(),r=sRand(41);ctx.save();ctx.fillStyle='#ffffff';ctx.beginPath();ctx.moveTo(0,862);
  let x=0;while(x<900){const w=70+r()*90;ctx.quadraticCurveTo(x+w/2,834-r()*12,x+w,858+r()*4);x+=w;}ctx.lineTo(900,866);ctx.lineTo(0,866);ctx.closePath();
  ctx.shadowColor='#00000040';ctx.shadowBlur=10;ctx.shadowOffsetY=4;ctx.fill();ctx.shadowColor='transparent';
  const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.b);g.addColorStop(.5,s.a);g.addColorStop(1,s.b);
  if(s.dark){ctx.shadowColor=s.a;ctx.shadowBlur=14;}ctx.strokeStyle=g;ctx.lineWidth=s.dark?8:6;sRound(ctx,4,4,892,1252,24);ctx.stroke();ctx.restore();
}
