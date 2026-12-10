'use strict';
const $ = id => document.getElementById(id);
const statKeys = ['skating','shooting','passing','hands','defense','physical'];
const skaterLabels = ['Скорость','Бросок','Пас','Дриблинг','Защита','Силовая'];
const goalieLabels = ['Рефлексы','Ловушка','Блин','Позиция','Контроль','Ловкость'];
const skaterCodes = ['SKT','SHT','PAS','HND','DEF','PHY'];
const goalieCodes = ['REF','GLV','BLK','POS','CTL','AGL'];
const collections={
  default:{name:'Default',fileTag:'Default',label:'DEFAULT',issue:'',eyebrow:'DEFAULT COLLECTION',title:'Чистая игра.',hint:'Чистый ледовый шаблон основной коллекции.',surfaceA:'#edf2f8',surfaceB:'#dfe7f0',ink:'#142035',muted:'#586577',band:'#142035',plate:'#f0f4f9',stats:'#f8fafc',statInk:'#142035',dark:false,accentA:null,accentB:null},
  launch:{name:'First Line',fileTag:'FirstLine',label:'FIRST LINE',issue:'LAUNCH EVENT',eyebrow:'FIRST LINE · LAUNCH EVENT',title:'Выбери свою сторону.',hint:'Стартовая коллекция с противостоянием красного и синего.',surfaceA:'#f4f7fb',surfaceB:'#dfe7f2',ink:'#122039',muted:'#6f7f96',band:'#122039',plate:'#edf2f8',stats:'#f8fafc',statInk:'#122039',dark:false,accentA:'#ed1745',accentB:'#1976c9'},
  totw:{name:'Team of the Week',fileTag:'TOTW',label:'TEAM OF THE WEEK',issue:'WEEK 01',eyebrow:'TEAM OF THE WEEK · WEEK 01',title:'Лучшие за неделю.',hint:'Тёмный металлический выпуск с золотыми акцентами.',surfaceA:'#202734',surfaceB:'#090d14',ink:'#fff4c7',muted:'#a9a38e',band:'#090d14',plate:'#151b25',stats:'#111720',statInk:'#fff7d7',dark:true,accentA:'#f3c95d',accentB:'#9a6e16'},
  predictions:{name:'Prediction Pass',fileTag:'PredictionPass',label:'PREDICTION PASS',issue:'SEASON 01',eyebrow:'PREDICTION PASS · SEASON 01',title:'Ставка на игру.',hint:'Эксклюзивная коллекция пропуска прогнозов.',surfaceA:'#131b45',surfaceB:'#090d20',ink:'#edf5ff',muted:'#92a0ca',band:'#0b1028',plate:'#18224e',stats:'#0e1534',statInk:'#f4f7ff',dark:true,accentA:'#42e8d3',accentB:'#ae63ff'},
  nhlmake:{name:'NHL Make',fileTag:'NHLMake',label:'NHL MAKE',issue:'PLAYER CREATED',eyebrow:'NHL MAKE · PLAYER CREATED',title:'Сделано игроками.',hint:'Авторская коллекция Гэвина Маккены и Мэтью Маджио.',surfaceA:'#2b185c',surfaceB:'#0c1029',ink:'#ffffff',muted:'#b9b4dc',band:'#11112b',plate:'#f3efff',stats:'#11112b',statInk:'#ffffff',dark:true,accentA:'#ff4fd8',accentB:'#56e8ff'},
  caphit:{name:'Cap Hit',fileTag:'CapHit',label:'CAP HIT',issue:'2027 / 28',eyebrow:'CAP HIT · 2027/28',title:'Цена большой игры.',hint:'Самые дорогие контракты НХЛ и КХЛ на фоне падающих денег.',surfaceA:'#123c2c',surfaceB:'#07130f',ink:'#fff4c4',muted:'#a9c5b5',band:'#07130f',plate:'#e9f0cf',stats:'#0b1b14',statInk:'#fff4c4',dark:true,accentA:'#e6c767',accentB:'#63d597'},
  newsmaker:{name:'Newsmaker',fileTag:'Newsmaker',label:'NEWSMAKER',issue:'NEWS FLASH / 01',eyebrow:'NEWSMAKER · NEWS FLASH',title:'Эта новость меняет игру.',hint:'Громкий спецвыпуск: вспышки камер, пресс-лента и заголовок события.',surfaceA:'#151923',surfaceB:'#05070b',ink:'#f8fafc',muted:'#aab4c2',band:'#05070b',plate:'#1b202b',stats:'#10141c',statInk:'#f8fafc',dark:true,accentA:'#ff3347',accentB:'#ffd84d'},
  halloween:{name:'Halloween Green',fileTag:'HalloweenGreen',label:'HALLOWEEN',issue:'HAUNTED ICE',eyebrow:'HALLOWEEN · HAUNTED ICE',title:'Лёд помнит каждого.',hint:'Фирменный зелёный шаблон с лаконичной маской чумного доктора и холодным свечением.',surfaceA:'#132b1d',surfaceB:'#030806',ink:'#effff3',muted:'#86ad92',band:'#040806',plate:'#0c1a12',stats:'#08100b',statInk:'#effff3',dark:true,accentA:'#59f27c',accentB:'#b6ff8c'}
};
const collectionRosters={
  nhlmake:[
    {firstName:'GAVIN',lastName:'MCKENNA',league:'NHL',club:'TORONTO MAPLE LEAFS',position:'LW',number:92,baseOvr:74,stats:[79,75,78,80,66,68],accent:'#003E7E',photoSrc:'player-photos/gavin-mckenna.jpg',zoom:180},
    {firstName:'MATTHEW',lastName:'MAGGIO',league:'NHL',club:'BRIDGEPORT ISLANDERS',position:'RW',number:18,baseOvr:68,stats:[71,70,67,72,64,66],accent:'#00539B',photoSrc:'player-photos/matthew-maggio.png',zoom:105,offsetY:5}
  ],
  caphit:[
    {firstName:'CALE',lastName:'MAKAR',league:'NHL',club:'COLORADO AVALANCHE',position:'RD',number:8,baseOvr:75,stats:[72,76,79,72,81,81],accent:'#6F263D',photoSrc:'player-photos/cale-makar.png',editionLabel:'$20.40M',rank:1},
    {firstName:'MACKLIN',lastName:'CELEBRINI',league:'NHL',club:'SAN JOSE SHARKS',position:'C',number:71,baseOvr:74,stats:[72,74,81,80,70,71],accent:'#006D75',photoSrc:'player-photos/macklin-celebrini.png',editionLabel:'$18.80M',rank:2},
    {firstName:'LEO',lastName:'CARLSSON',league:'NHL',club:'ANAHEIM DUCKS',position:'C',number:91,baseOvr:71,stats:[72,70,72,74,71,69],accent:'#F47A38',photoSrc:'player-photos/leo-carlsson.png',editionLabel:'$18.00M',rank:3},
    {firstName:'KIRILL',lastName:'KAPRIZOV',league:'NHL',club:'MINNESOTA WILD',position:'LW',number:97,baseOvr:76,stats:[80,81,78,82,67,70],accent:'#154734',photoSrc:'player-photos/kirill-kaprizov.png',zoom:120,editionLabel:'$17.00M',rank:4},
    {firstName:'CONNOR',lastName:'BEDARD',league:'NHL',club:'CHICAGO BLACKHAWKS',position:'C',number:98,baseOvr:75,stats:[78,82,80,84,65,66],accent:'#CF0A2C',photoSrc:'player-photos/connor-bedard.webp',zoom:112,editionLabel:'$15.00M',rank:5},
    {firstName:'LEON',lastName:'DRAISAITL',league:'NHL',club:'EDMONTON OILERS',position:'RW',number:29,baseOvr:75,stats:[81,76,78,76,69,73],accent:'#FF4C00',photoSrc:'player-photos/leon-draisaitl.png',editionLabel:'$14.00M',rank:6},
    {firstName:'JACK',lastName:'EICHEL',league:'NHL',club:'VEGAS GOLDEN KNIGHTS',position:'C',number:9,baseOvr:74,stats:[77,74,81,75,73,69],accent:'#B4975A',photoSrc:'player-photos/jack-eichel.png',editionLabel:'$13.50M',rank:7},
    {firstName:'ALEXANDER',lastName:'BARABANOV',league:'KHL',club:'AVTOMOBILIST',position:'RW',number:17,baseOvr:72,stats:[76,73,77,78,67,68],accent:'#E21F26',photoSrc:'player-photos/alexander-barabanov.jpg',editionLabel:'₽100M + ₽24M BONUS',rank:1},
    {firstName:'MICHAEL',lastName:'MCLEOD',league:'KHL',club:'AVANGARD',position:'C',number:9,baseOvr:71,stats:[77,71,72,73,75,78],accent:'#C8102E',photoSrc:'player-photos/michael-mcleod.jpg',zoom:180,editionLabel:'₽95M',rank:2},
    {firstName:'ALEXANDER',lastName:'KHMELEVSKIY',league:'KHL',club:'AK BARS',position:'C',number:55,baseOvr:73,stats:[75,78,76,78,70,75],accent:'#007A33',photoSrc:'player-photos/alexander-khmelevskiy.jpg',zoom:180,editionLabel:'₽95M',rank:3},
    {firstName:'ROCCO',lastName:'GRIMALDI',league:'KHL',club:'SKA',position:'RW',number:23,baseOvr:71,stats:[81,74,72,78,61,64],accent:'#0050A4',photoSrc:'player-photos/rocco-grimaldi.jpeg',zoom:160,editionLabel:'₽92M',rank:4},
    {firstName:'DANIEL',lastName:'SPRONG',league:'KHL',club:'AVTOMOBILIST',position:'LW',number:11,baseOvr:70,stats:[76,73,69,74,64,67],accent:'#E21F26',photoSrc:'player-photos/daniel-sprong.png',editionLabel:'₽90M',rank:5},
    {firstName:'VLADIMIR',lastName:'TKACHEV',league:'KHL',club:'METALLURG MG',position:'C',number:55,baseOvr:70,stats:[68,68,75,75,71,66],accent:'#1C4E9D',photoSrc:'player-photos/vladimir-tkachev.png',editionLabel:'₽90M',rank:6},
    {firstName:'KONSTANTIN',lastName:'OKULOV',league:'KHL',club:'AVANGARD',position:'RW',number:17,baseOvr:70,stats:[75,73,67,75,63,68],accent:'#C8102E',photoSrc:'player-photos/konstantin-okulov.png',editionLabel:'₽85M',rank:7}
  ]
};
const state = {collection:'default',firstName:'ALEXANDER',lastName:'OVECHKIN',league:'NHL',position:'LW',number:8,club:'WASHINGTON',baseOvr:84,stats:[82,91,83,85,76,87],goalieStats:[84,84,84,84,84,84],accent:'#2854d8',editionLabel:'',collectionRank:null,zoom:100,offsetX:0,offsetY:0,level:0,photo:null,photoData:null,photoName:'',demo:true,exclusive:false};
const requestedCollection=new URLSearchParams(location.search).get('collection');if(requestedCollection&&Object.hasOwn(collections,requestedCollection))state.collection=requestedCollection;
const clamp = (v,min,max) => Math.max(min,Math.min(max,v));
const status = (message,error=false) => {$('status').textContent=message;$('status').classList.toggle('error',error);};
const activeStats = () => state.position==='G'?state.goalieStats:state.stats;
function drawText(ctx,text,x,y,size,color,maxWidth,font='Termina',align='left'){
  ctx.fillStyle=color;ctx.textAlign=align;ctx.textBaseline='alphabetic';
  let actual=size;ctx.font=`900 ${actual}px ${font}, "Arial Black", Arial, sans-serif`;
  while(maxWidth && ctx.measureText(text).width>maxWidth && actual>10){actual-=1;ctx.font=`900 ${actual}px ${font}, "Arial Black", Arial, sans-serif`;}
  ctx.fillText(text,x,y);ctx.textAlign='left';
}
function roundRect(ctx,x,y,w,h,r,fill){ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fillStyle=fill;ctx.fill();}
function drawFallingMoney(ctx,theme){
  const notes=[[385,150,-.32],[548,122,.2],[735,198,-.18],[833,338,.3],[405,390,.16],[610,430,-.28],[790,560,.18],[360,650,-.12],[555,690,.31],[750,735,-.24]];
  const symbol=state.league==='KHL'?'₽':'$';ctx.save();
  for(const [x,y,angle] of notes){ctx.save();ctx.translate(x,y);ctx.rotate(angle);ctx.globalAlpha=.2;roundRect(ctx,-58,-28,116,56,8,theme.accentB);ctx.strokeStyle=theme.accentA;ctx.lineWidth=3;ctx.strokeRect(-45,-18,90,36);drawText(ctx,symbol,0,13,31,theme.ink,45,'Arial','center');ctx.restore();}
  ctx.globalAlpha=.16;ctx.strokeStyle=theme.accentA;ctx.lineWidth=2;for(let i=0;i<7;i++){ctx.beginPath();ctx.arc(420+i*73,245+(i%3)*120,18,0,Math.PI*2);ctx.stroke();}
  ctx.restore();
}
function drawBat(ctx,x,y,size,color){ctx.save();ctx.translate(x,y);ctx.scale(size,size);ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(0,8);ctx.quadraticCurveTo(-18,-12,-42,-4);ctx.quadraticCurveTo(-30,5,-34,18);ctx.quadraticCurveTo(-17,8,0,24);ctx.quadraticCurveTo(17,8,34,18);ctx.quadraticCurveTo(30,5,42,-4);ctx.quadraticCurveTo(18,-12,0,8);ctx.fill();ctx.restore();}
function drawPlagueMask(ctx,x,y,scale,theme){
  ctx.save();ctx.translate(x,y);ctx.scale(scale,scale);ctx.strokeStyle=theme.accentA;ctx.lineWidth=9;ctx.lineJoin='round';ctx.lineCap='round';ctx.globalAlpha=.58;
  ctx.beginPath();ctx.moveTo(-128,-96);ctx.quadraticCurveTo(0,-150,132,-92);ctx.moveTo(-176,-70);ctx.quadraticCurveTo(0,-112,178,-62);ctx.stroke();
  ctx.beginPath();ctx.moveTo(-80,-56);ctx.quadraticCurveTo(-106,8,-78,72);ctx.quadraticCurveTo(10,104,156,48);ctx.quadraticCurveTo(68,18,24,-42);ctx.quadraticCurveTo(-22,-76,-80,-56);ctx.closePath();ctx.stroke();
  ctx.fillStyle=theme.accentB;ctx.globalAlpha=.22;ctx.fill();ctx.globalAlpha=.78;for(const cx of [-42,38]){ctx.beginPath();ctx.arc(cx,-20,28,0,Math.PI*2);ctx.stroke();}
  ctx.beginPath();ctx.moveTo(12,22);ctx.quadraticCurveTo(92,14,156,48);ctx.stroke();ctx.restore();
}
// Collections drawn by their own file (starry.js, hw.js, sp.js, bs.js) supply every layer.
function themeKit(){
  const c=String(state.collection);
  if(c.startsWith('starry'))return {motif:drawStarryMotif,header:drawStarryHeader,front:drawStarryFront,plate:drawStarryPlate,frame:drawStarryFrame};
  if(/^hw\d/.test(c))return {motif:drawHwMotif,header:drawHwHeader,front:drawHwFront,plate:drawHwPlate,frame:drawHwFrame};
  if(/^sp\d/.test(c))return {motif:drawSpMotif,header:drawSpHeader,front:drawSpFront,plate:drawSpPlate,frame:drawSpFrame};
  if(/^bs\d/.test(c))return {motif:drawBsMotif,header:drawBsHeader,front:drawBsFront,plate:drawBsPlate,frame:drawBsFrame};
  if(/^promo\d/.test(c))return PROMO_KITS.promo1;
  if(/^cr\d/.test(c))return {motif:drawCrMotif,header:drawCrHeader,front:drawCrFront,plate:drawCrPlate,frame:drawCrFrame};
  if(/^val\d/.test(c))return {motif:drawValMotif,header:drawValHeader,front:drawValFront,plate:drawValPlate,frame:drawValFrame};
  if(/^alb\d/.test(c))return {motif:drawAlbMotif,header:drawAlbHeader,front:drawAlbFront,plate:drawAlbPlate,frame:drawAlbFrame};
  if(/^(totm|tw)\d/.test(c))return {motif:drawTmMotif,header:drawTmHeader,front:drawTmFront,plate:drawTmPlate,frame:drawTmFrame};
  if(/^nc\d/.test(c))return {motif:drawNcMotif,header:drawNcHeader,front:drawNcFront,plate:drawNcPlate,frame:drawNcFrame};
  if(/^ny\d/.test(c))return {motif:drawNyMotif,header:drawNyHeader,front:drawNyFront,plate:drawNyPlate,frame:drawNyFrame};
  if(c.startsWith('make_'))return {layout:drawMakeTemplate};
  if(c.startsWith('clan_'))return {layout:drawClanTemplate};
  if(/^gs\d/.test(c))return {motif:drawGsMotif,header:drawGsHeader,front:drawGsFront,plate:drawGsPlate,frame:drawGsFrame};
  if(/^pink\d/.test(c))return {motif:drawPinkMotif,header:drawPinkHeader,front:drawPinkFront,plate:drawPinkPlate,frame:drawPinkFrame};
  if(/^king\d/.test(c))return {motif:drawKingMotif,header:drawKingHeader,front:drawKingFront,plate:drawKingPlate,frame:drawKingFrame};
  if(/^staff\d/.test(c))return {motif:drawStaffMotif,header:drawStaffHeader,front:drawStaffFront,plate:drawStaffPlate,frame:drawStaffFrame};
  if(/^live\d/.test(c))return {motif:drawLiveMotif,header:drawLiveHeader,front:drawLiveFront,plate:drawLivePlate,frame:drawLiveFrame};
  if(/^col\d/.test(c))return {motif:drawColMotif,header:drawColHeader,front:drawColFront,plate:drawColPlate,frame:drawColFrame};
  if(/^trf\d/.test(c))return {motif:drawTrfMotif,header:drawTrfHeader,front:drawTrfFront,plate:drawTrfPlate,frame:drawTrfFrame};
  return null;
}
function drawCollectionMotif(ctx,theme){
  const kit=themeKit();if(kit){kit.motif(ctx,theme);return;}
  if(state.collection==='default'){ctx.strokeStyle='#d1dae6';ctx.lineWidth=2;ctx.beginPath();ctx.arc(680,385,310,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.arc(680,385,210,0,Math.PI*2);ctx.stroke();return;}
  ctx.save();
  if(state.collection==='launch'){
    ctx.globalAlpha=.65;ctx.strokeStyle='#c7d3e2';ctx.lineWidth=2;ctx.beginPath();ctx.arc(682,386,306,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.arc(682,386,205,0,Math.PI*2);ctx.stroke();
    ctx.globalAlpha=.11;ctx.fillStyle=theme.accentB;ctx.beginPath();ctx.moveTo(510,0);ctx.lineTo(900,0);ctx.lineTo(900,725);ctx.closePath();ctx.fill();ctx.fillStyle=theme.accentA;ctx.beginPath();ctx.moveTo(0,610);ctx.lineTo(0,850);ctx.lineTo(340,850);ctx.closePath();ctx.fill();
  }else if(state.collection==='totw'){
    ctx.globalAlpha=.28;ctx.strokeStyle=theme.accentA;ctx.lineWidth=2;for(let i=0;i<6;i++){ctx.beginPath();ctx.moveTo(450+i*70,94);ctx.lineTo(900,505+i*46);ctx.stroke();}ctx.globalAlpha=.12;ctx.beginPath();ctx.arc(660,385,294,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.arc(660,385,190,0,Math.PI*2);ctx.stroke();
  }else if(state.collection==='predictions'){
    ctx.globalAlpha=.38;ctx.strokeStyle=theme.accentA;ctx.lineWidth=3;const points=[[390,620],[485,490],[565,540],[655,330],[745,400],[875,180]];ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();ctx.fillStyle=theme.accentB;for(const [x,y] of points){ctx.beginPath();ctx.arc(x,y,6,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=.11;ctx.lineWidth=1;for(let x=360;x<900;x+=54){ctx.beginPath();ctx.moveTo(x,100);ctx.lineTo(x,820);ctx.stroke();}ctx.strokeStyle=theme.accentB;for(let y=120;y<820;y+=54){ctx.beginPath();ctx.moveTo(350,y);ctx.lineTo(900,y);ctx.stroke();}
  }else if(state.collection==='nhlmake'){
    ctx.globalAlpha=.12;ctx.strokeStyle=theme.accentB;ctx.lineWidth=1;for(let x=350;x<900;x+=42){ctx.beginPath();ctx.moveTo(x,96);ctx.lineTo(x,840);ctx.stroke();}for(let y=110;y<840;y+=42){ctx.beginPath();ctx.moveTo(340,y);ctx.lineTo(900,y);ctx.stroke();}
    ctx.globalAlpha=.55;ctx.strokeStyle=theme.accentA;ctx.lineWidth=7;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(390,650);ctx.lineTo(458,590);ctx.lineTo(515,625);ctx.lineTo(590,485);ctx.lineTo(670,535);ctx.lineTo(820,330);ctx.stroke();
    ctx.globalAlpha=.8;ctx.setLineDash([12,9]);ctx.strokeStyle=theme.accentB;ctx.lineWidth=3;ctx.strokeRect(382,145,410,540);ctx.setLineDash([]);ctx.save();ctx.translate(560,205);ctx.rotate(-.08);drawText(ctx,'PLAYER MADE',0,0,31,theme.ink,290,'Termina','center');ctx.restore();
  }else if(state.collection==='caphit'){
    drawFallingMoney(ctx,theme);
  }else if(state.collection==='newsmaker'){
    ctx.save();ctx.translate(595,435);ctx.rotate(-.09);ctx.globalAlpha=.16;drawText(ctx,'NEWS',0,-88,150,theme.accentA,590,'Termina','center');drawText(ctx,'MAKER',0,62,150,theme.ink,650,'Termina','center');ctx.restore();
    const flash=(x,y,r)=>{ctx.save();ctx.translate(x,y);ctx.strokeStyle=theme.accentB;ctx.fillStyle=theme.ink;for(let i=0;i<16;i++){const a=i*Math.PI/8,len=i%2?r:r*.56;ctx.globalAlpha=i%2?.45:.22;ctx.lineWidth=i%2?3:8;ctx.beginPath();ctx.moveTo(Math.cos(a)*24,Math.sin(a)*24);ctx.lineTo(Math.cos(a)*len,Math.sin(a)*len);ctx.stroke();}ctx.globalAlpha=.9;ctx.beginPath();ctx.arc(0,0,15,0,Math.PI*2);ctx.fill();ctx.restore();};
    flash(760,205,145);flash(390,570,92);
    ctx.globalAlpha=.2;ctx.fillStyle=theme.accentA;for(let y=130;y<700;y+=30){for(let x=350+(y/30%2)*15;x<900;x+=30){ctx.beginPath();ctx.arc(x,y,3+(x+y)%5,0,Math.PI*2);ctx.fill();}}
    ctx.globalAlpha=.95;ctx.fillStyle='#05070b';for(const [x,y,s] of [[380,755,1],[455,735,.8],[765,742,.9],[835,765,.72]]){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.beginPath();ctx.arc(0,0,30,0,Math.PI*2);ctx.fill();ctx.fillRect(-42,23,84,80);roundRect(ctx,22,-15,92,50,8,'#05070b');ctx.fillStyle=theme.accentB;ctx.beginPath();ctx.arc(67,10,14,0,Math.PI*2);ctx.fill();ctx.restore();}
  }else if(state.collection==='halloween'){
    const glow=ctx.createRadialGradient(735,310,20,735,310,330);glow.addColorStop(0,'#59f27c52');glow.addColorStop(1,'#59f27c00');ctx.globalAlpha=1;ctx.fillStyle=glow;ctx.fillRect(390,70,510,690);
    ctx.globalAlpha=.28;ctx.fillStyle=theme.accentA;ctx.beginPath();ctx.arc(765,295,180,0,Math.PI*2);ctx.fill();ctx.globalAlpha=.96;ctx.fillStyle='#07100a';ctx.beginPath();ctx.arc(795,275,154,0,Math.PI*2);ctx.fill();
    drawPlagueMask(ctx,690,405,1.18,theme);
    ctx.globalAlpha=.42;for(const [x,y,s] of [[430,175,.64],[555,130,.42],[832,520,.5]])drawBat(ctx,x,y,s,theme.accentB);
    ctx.globalAlpha=.14;ctx.strokeStyle=theme.accentA;ctx.lineWidth=3;for(let i=0;i<7;i++){ctx.beginPath();ctx.arc(405+i*76,730+(i%2)*26,34+i%3*10,Math.PI,Math.PI*2);ctx.stroke();}
  }
  ctx.restore();
}
function drawCard(canvas,level=state.level){
  const ctx=canvas.getContext('2d');const w=900,h=1260;canvas.width=w;canvas.height=h;
  ctx.clearRect(0,0,w,h);ctx.save();ctx.beginPath();ctx.roundRect(0,0,w,h,26);ctx.clip();
  const theme=collections[state.collection]||collections.default;const kit=themeKit();const isS=!!kit;
  const wash=ctx.createLinearGradient(0,100,800,820);wash.addColorStop(0,theme.surfaceA);wash.addColorStop(1,theme.surfaceB);ctx.fillStyle=wash;ctx.fillRect(0,0,w,h);
  // Author-supplied MAKE art has its own field geometry; the Studio still owns
  // the player state, upgrade levels, preview and export for these layouts.
  if(kit?.layout){kit.layout(ctx,theme,level);ctx.restore();return;}
  drawCollectionMotif(ctx,theme);
  const collectionAccent=ctx.createLinearGradient(0,0,w,0);collectionAccent.addColorStop(0,theme.accentA||state.accent);collectionAccent.addColorStop(1,theme.accentB||state.accent);ctx.fillStyle=collectionAccent;ctx.fillRect(0,0,w,12);
  if(isS)kit.header(ctx,theme);else{drawText(ctx,theme.label,48,65,state.collection==='default'?24:22,theme.ink,570);
  drawText(ctx,theme.issue||state.league,850,65,theme.issue?19:24,theme.issue?theme.muted:theme.ink,230,'Termina','right');
  ctx.fillStyle=theme.dark?'#38415a':'#b6c4d5';ctx.fillRect(48,90,804,2);}
  if(Number(state.number)>0)drawText(ctx,String(state.number).padStart(2,'0'),846,749,252,theme.numInk||(theme.dark?'#283148':'#ccd7e5'),560,'Termina','right');
  if(state.photo){
    const iw=state.photo.naturalWidth||state.photo.width,ih=state.photo.naturalHeight||state.photo.height;
    const scale=Math.min(745/iw,730/ih)*(state.zoom/100);
    const dw=iw*scale,dh=ih*scale;const dx=510-dw/2+state.offsetX,dy=835-dh+state.offsetY;
    ctx.save();ctx.beginPath();ctx.rect(15,107,870,742);ctx.clip();ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';ctx.drawImage(state.photo,dx,dy,dw,dh);ctx.restore();
  }else{
    const initials=(Array.from(state.firstName.trim())[0]||'')+(Array.from(state.lastName.trim())[0]||'');
    ctx.beginPath();ctx.arc(536,515,156,0,Math.PI*2);ctx.strokeStyle=theme.dark?'#48547a':'#b6c4d5';ctx.lineWidth=2;ctx.stroke();
    drawText(ctx,initials.toUpperCase()||'—',536,545,86,theme.muted,265,'Termina','center');
    drawText(ctx,'NO PHOTO',536,715,19,theme.muted,300,'Termina','center');
  }
  if(isS)kit.front(ctx,theme);
  // OVR and position stay readable even with a wide uploaded image.
  if(isS)kit.plate(ctx,theme,level);else{roundRect(ctx,35,112,285,255,14,theme.plate);
  drawText(ctx,String(state.baseOvr+level),48,248,147,theme.ink,265);drawText(ctx,'OVR',55,281,20,theme.muted,200);
  roundRect(ctx,50,305,108,46,7,theme.ink);drawText(ctx,state.position,104,337,24,theme.dark?'#0a0f1c':'#fff',90,'Termina','center');}
  if(state.collection==='nhlmake'){
    ctx.save();ctx.translate(680,720);ctx.rotate(-.055);roundRect(ctx,-160,-39,320,78,12,'#f3efff');drawText(ctx,'CREATED BY PLAYER',0,12,23,'#2b185c',280,'Termina','center');ctx.restore();
  }
  if(state.collection==='caphit'){
    const value=state.editionLabel.trim()||'TOP CONTRACT';roundRect(ctx,455,700,397,92,14,'#fff4c4');drawText(ctx,value,832,759,36,'#123c2c',340,'Termina','right');
    if(state.collectionRank)drawText(ctx,`#${state.collectionRank}`,474,759,22,'#486953',80,'Termina');
  }
  if(state.collection==='newsmaker'){
    const headline=(state.editionLabel.trim()||'ГЛАВНАЯ НОВОСТЬ ДНЯ').toUpperCase();
    ctx.save();ctx.translate(452,752);ctx.rotate(-.052);ctx.shadowColor='#00000080';ctx.shadowBlur=22;ctx.shadowOffsetY=13;roundRect(ctx,-405,-58,810,116,6,theme.accentA);ctx.shadowColor='transparent';
    ctx.fillStyle=theme.accentB;ctx.beginPath();ctx.moveTo(-405,-58);ctx.lineTo(-214,-58);ctx.lineTo(-246,58);ctx.lineTo(-405,58);ctx.closePath();ctx.fill();drawText(ctx,'NEWS FLASH',-318,11,22,'#101218',150,'Termina','center');drawText(ctx,headline,-215,13,31,'#ffffff',585,'Termina');
    ctx.strokeStyle='#ffffff';ctx.globalAlpha=.45;ctx.lineWidth=3;ctx.setLineDash([16,10]);ctx.beginPath();ctx.moveTo(-198,39);ctx.lineTo(379,39);ctx.stroke();ctx.setLineDash([]);ctx.restore();
  }
  if(state.collection==='halloween'){
    ctx.save();ctx.translate(680,726);ctx.rotate(.018);roundRect(ctx,-170,-38,340,76,38,theme.accentA);drawText(ctx,'HAUNTED ICE',0,10,24,'#07100a',296,'Termina','center');ctx.restore();
  }
  const fade=ctx.createLinearGradient(0,765,0,855);fade.addColorStop(0,theme.band+'00');fade.addColorStop(1,theme.band);ctx.fillStyle=fade;ctx.fillRect(0,765,w,95);
  ctx.fillStyle=theme.band;ctx.fillRect(0,850,w,215);
  ctx.fillStyle=state.accent;ctx.fillRect(0,850,12,215);
  if(state.exclusive)drawExclusiveBand(ctx,theme);
  drawText(ctx,state.firstName.toUpperCase(),48,908,28,theme.dark?theme.muted:'#c8d4e6',800);
  drawText(ctx,state.lastName.toUpperCase(),43,988,76,'#ffffff',806);
  drawText(ctx,state.club.toUpperCase(),48,1036,20,theme.dark?'#c7cee1':'#d7e1ef',780,'Arial');
  ctx.fillStyle=theme.stats;ctx.fillRect(0,1065,w,195);
  const codes=state.statCodes||(state.position==='G'?goalieCodes:skaterCodes);
  activeStats().forEach((v,i)=>{const x=48+i*137;drawText(ctx,codes[i],x,1111,17,theme.muted,118);drawText(ctx,String(Math.min(99,v+level)),x,1157,34,theme.statInk,118);if(i<5){ctx.fillStyle=theme.dark?'#303852':'#d6dfea';ctx.fillRect(x+119,1090,1,75);}});
  ctx.fillStyle=theme.dark?'#343d59':'#d1dbe7';ctx.fillRect(48,1184,804,1);
  const steps=state.hyperSteps||5;  // HYPER cards grow +1 per 100 matches up to +10
  drawText(ctx,level===0?'BASE CARD':state.hyperSteps&&level>state.hyperSteps?'HYPER':`UPGRADE +${level}`,48,1223,16,theme.statInk,370);
  drawText(ctx,theme.label.replaceAll(' ', '_'),620,1223,13,theme.muted,210,'Termina','right');
  const dot=steps>5?16:28,gap=steps>5?20:39;
  for(let i=0;i<steps;i++){roundRect(ctx,662+i*gap,1208,dot,8,4,i<level?(theme.accentA||state.accent):(theme.dark?'#343d59':'#d6dfeb'));}
  if(isS)kit.frame(ctx,theme);
  if(state.exclusive)drawExclusiveFrame(ctx,theme);
  ctx.restore();
}
function render(){
  drawCard($('cardCanvas'));
  const theme=collections[state.collection]||collections.default;
  $('maxOvr').textContent=state.baseOvr+5;
  $('previewName').textContent=`${state.firstName} ${state.lastName}`.toUpperCase();
  $('levelCaption').textContent=`${state.level===0?'Базовая карта':'Прокачка +'+state.level} · ${state.baseOvr+state.level} OVR`;
  $('exportSummary').textContent=`6 карточек · ${state.baseOvr}–${state.baseOvr+5} OVR`;
  $('cardCanvas').setAttribute('aria-label',`${state.firstName} ${state.lastName}, ${theme.name}, ${state.league}, ${state.position}, ${state.baseOvr+state.level} OVR, уровень ${state.level}`);
  $('collectionEyebrow').textContent=theme.eyebrow;$('collectionTitle').textContent=theme.title;$('collectionHint').textContent=theme.hint;$('stageWord').textContent=theme.label;
  const roster=collectionRosters[state.collection]||[];$('collectionRosterGroup').hidden=!roster.length;
  const hasEditionLabel=(['caphit','newsmaker'].includes(state.collection)||state.collection.startsWith('col')||state.collection.startsWith('live')||state.collection.startsWith('staff')||state.collection.startsWith('pink')||state.collection.startsWith('gs')||state.collection.startsWith('trf')||state.collection.startsWith('promo')||state.collection.startsWith('cr'));$('editionLabelGroup').hidden=!hasEditionLabel;
  if(state.collection.startsWith('promo')){$('editionLabelTitle').textContent='Блогер';$('editionLabel').placeholder='@hockeyblog';$('editionLabelHint').textContent='Ник блогера: на купоне поверх фото.';}
  else if(state.collection.startsWith('cr')){$('editionLabelTitle').textContent='Креатор';$('editionLabel').placeholder='@hockeychannel';$('editionLabelHint').textContent='Ник официального креатора: на белой плашке поверх фото.';}
  else if(state.collection.startsWith('staff')){$('editionLabelTitle').textContent='Должность';$('editionLabel').placeholder='HEAD ADMIN';$('editionLabelHint').textContent='Роль в команде FACEOFF: на бейдже поверх фото.';}
  else if(state.collection.startsWith('gs')){$('editionLabelTitle').textContent='Лента';$('editionLabel').placeholder='HELSINKI • FINLAND';$('editionLabelHint').textContent='Город и страна на ледяной ленте над именем. Пусто — HELSINKI • FINLAND.';}
  else if(state.collection.startsWith('pink')){$('editionLabelTitle').textContent='Участник';$('editionLabel').placeholder='@nickname';$('editionLabelHint').textContent='Ник участника элиты комьюнити: на розовой плашке поверх фото. Пусто — COMMUNITY ELITE.';}
  else if(state.collection.startsWith('trf')){$('editionLabelTitle').textContent='Прежний клуб';$('editionLabel').placeholder='AK BARS';$('editionLabelHint').textContent='Откуда перешёл игрок: слева на табло. Новый клуб берётся из поля «Клуб».';}
  else if(hasEditionLabel){const isNews=state.collection==='newsmaker';$('editionLabelTitle').textContent=isNews?'Заголовок новости':'Стоимость сезона';$('editionLabel').placeholder=isNews?'Рекорд, обмен или решающий момент':'$20.40M';$('editionLabelHint').textContent=isNews?'Короткая причина выпуска карты. Лучше 3–7 слов.':'Подпись появится на карточке. Можно изменить после выбора игрока.';}
  $('zoomOut').textContent=`${state.zoom}%`;
  $('photoControls').hidden=!state.photo;
  $('photoLabel').textContent=state.photo?(state.photoName||'Заменить фото игрока'):'Загрузить фото игрока';
  $('demoNote').hidden=!state.demo;
  [...$('levelStrip').children].forEach((b,i)=>{b.setAttribute('aria-pressed',String(i===state.level));b.querySelector('strong').textContent=state.baseOvr+i;});
  document.querySelectorAll('.swatch').forEach(b=>{b.classList.toggle('selected',b.dataset.color===state.accent);b.setAttribute('aria-pressed',String(b.dataset.color===state.accent));});
}
function createStatFields(){
  $('statFields').replaceChildren();
  (state.position==='G'?goalieLabels:skaterLabels).forEach((label,i)=>{const wrapper=document.createElement('label');wrapper.textContent=label;const input=document.createElement('input');input.type='number';input.min=40;input.max=99;input.value=activeStats()[i];input.id=statKeys[i];input.inputMode='numeric';input.required=true;input.addEventListener('input',()=>{const n=Number(input.value);if(input.value!==''&&Number.isInteger(n)&&n>=40&&n<=99){activeStats()[i]=n;state.demo=false;render();}});input.addEventListener('change',()=>{if(!input.checkValidity()||input.value===''){input.value=activeStats()[i];status('Характеристики должны быть целыми числами от 40 до 99.',true);}});wrapper.append(input);$('statFields').append(wrapper);});
}
function setup(){
  for(let i=0;i<=5;i++){const b=document.createElement('button');b.type='button';b.className='level-button';b.innerHTML=`<strong>${state.baseOvr+i}</strong><span>${i===0?'Базовая':'Уровень '+i}</span>`;b.setAttribute('aria-label',i===0?'Базовая карта':`Прокачка +${i} OVR`);b.addEventListener('click',()=>{state.level=i;render();});$('levelStrip').append(b);}
  for(const id of ['firstName','lastName','club']){$(id).addEventListener('input',()=>{state[id]=$(id).value;state.demo=false;render();});}
  for(const id of ['league','position']){$(id).addEventListener('change',()=>{state[id]=$(id).value;if(id==='position')createStatFields();render();});}
  $('collection').addEventListener('change',()=>{state.collection=$('collection').value;state.collectionRank=null;state.editionLabel='';$('editionLabel').value='';populateCollectionRoster();render();});
  $('collectionRoster').addEventListener('change',()=>{const selected=$('collectionRoster').value;if(selected==='')return;const roster=collectionRosters[state.collection]||[],player=roster[Number(selected)];if(player)void applyRosterPlayer(player);});
  $('editionLabel').addEventListener('input',()=>{state.editionLabel=$('editionLabel').value;state.collectionRank=null;render();});
  for(const [id,min,max] of [['baseOvr',40,94],['number',0,99]]){$(id).addEventListener('input',()=>{const n=Number($(id).value);if($(id).value!==''&&Number.isInteger(n)&&n>=min&&n<=max){state[id]=n;state.demo=false;render();}});$(id).addEventListener('change',()=>{if(!$(id).checkValidity()||$(id).value===''){$(id).value=state[id];status(`${id==='baseOvr'?'Базовый OVR':'Номер'}: целое число от ${min} до ${max}.`,true);}});}
  for(const id of ['zoom','offsetX','offsetY']){$(id).addEventListener('input',()=>{state[id]=Number($(id).value);render();});}
  document.querySelectorAll('.swatch').forEach(b=>b.addEventListener('click',()=>{state.accent=b.dataset.color;$('accent').value=state.accent;render();}));
  $('accent').addEventListener('input',()=>{state.accent=$('accent').value;render();});
  $('exclusive').addEventListener('change',()=>{state.exclusive=$('exclusive').checked;render();});
  $('exclusiveStyle').addEventListener('change',()=>{state.exclusiveStyle=$('exclusiveStyle').value;render();});
  $('cardForm').addEventListener('submit',e=>e.preventDefault());populateCollectionRoster();createStatFields();render();
}
function populateCollectionRoster(){
  const select=$('collectionRoster'),roster=collectionRosters[state.collection]||[];select.replaceChildren(new Option('Выбрать игрока',''));
  roster.forEach((player,index)=>select.add(new Option(`${player.firstName} ${player.lastName}${player.editionLabel?' · '+player.editionLabel:''}`,String(index))));
  $('collectionRosterHint').textContent=state.collection==='nhlmake'?'В этой коллекции только Гэвин Маккена и Мэтью Маджио.':'14 игроков: семь контрактов НХЛ и семь зарплат КХЛ из прикреплённого списка.';
}
function loadImage(data){return new Promise((resolve,reject)=>{const img=new Image();img.onload=()=>resolve(img);img.onerror=()=>reject(new Error('Не удалось прочитать изображение. Попробуй другой PNG, JPG или WebP.'));img.src=data;});}
async function applyRosterPlayer(player){
  const request=++photoRequest;
  for(const key of ['firstName','lastName','league','club','position','number','baseOvr','accent'])if(player[key]!==undefined)state[key]=player[key];
  if(player.stats)state.stats=[...player.stats];
  state.editionLabel=player.editionLabel||'';state.collectionRank=player.rank||null;state.zoom=player.zoom||100;state.offsetX=player.offsetX||0;state.offsetY=player.offsetY||0;state.photo=null;state.photoData=null;state.photoName='';state.demo=false;syncForm();
  if(!player.photoSrc){status(`${player.firstName} ${player.lastName}: игрока нет в актуальной базе фото и рейтингов — данные коллекции оставлены для ручного заполнения.`);return;}
  try{
    status(`${player.firstName} ${player.lastName}: загружаю фото и характеристики из базы…`);
    const image=await loadImage(new URL(player.photoSrc,document.baseURI).href),canvas=document.createElement('canvas');canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;canvas.getContext('2d').drawImage(image,0,0);const data=canvas.toDataURL('image/png'),normalized=await loadImage(data);
    if(request!==photoRequest)return;state.photo=normalized;state.photoData=data;state.photoName=`База: ${player.firstName} ${player.lastName}`;render();status(`${player.firstName} ${player.lastName}: фото, OVR и шесть характеристик загружены из базы.`);
  }catch(e){if(request===photoRequest)status(`${player.firstName} ${player.lastName}: данные загружены, но встроенное фото не открылось.`,true);}
}
async function init(){
  for(const id of ['exportPng','exportZip','saveProject'])$(id).disabled=true;
  try{const font=new FontFace('Termina',`url(${window.CARD_FONT_DATA})`,{weight:'900'});await font.load();document.fonts.add(font);await document.fonts.ready;}catch(e){status('Termina не загрузилась. Перезагрузи страницу перед экспортом.',true);return;}
  setup();
  try{state.photo=await loadImage(window.DEMO_PHOTO);state.photoData=window.DEMO_PHOTO;state.photoName='Демо: Alexander Ovechkin';render();}catch(e){status(e.message,true);}
  if(typeof setupExports==='function')setupExports();
}
let busy=false,photoRequest=0;
function setBusy(value){busy=value;for(const id of ['exportPng','exportZip','saveProject'])$(id).disabled=value;}
function validateCard(){
  if(!$('cardForm').reportValidity())throw new Error('Заполни обязательные поля и проверь числовые значения.');
  for(const key of ['firstName','lastName','club'])if(!state[key].trim())throw new Error('Укажи имя, фамилию и клуб игрока.');
  if(!state.photo)throw new Error('Добавь фотографию игрока перед экспортом.');
}
function safeName(){return `${state.lastName}-${state.firstName}`.normalize('NFC').replace(/[^\p{L}\p{N}_-]/gu,'-').replace(/-+/g,'-').slice(0,65)||'player';}
function download(blob,name){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>{const a=$('downloadAgain');a.href=reader.result;a.download=name;a.textContent=`Скачать готовый файл · ${name}`;a.hidden=false;a.click();resolve();};reader.onerror=()=>reject(new Error('Не удалось подготовить скачивание. Попробуй ещё раз.'));reader.readAsDataURL(blob);});}
function pngBlob(canvas){return new Promise((resolve,reject)=>canvas.toBlob(blob=>blob?resolve(blob):reject(new Error('Не удалось создать PNG. Попробуй ещё раз.')),'image/png'));}
function projectData(){return {schemaVersion:2,collection:state.collection,firstName:state.firstName,lastName:state.lastName,league:state.league,position:state.position,number:state.number,club:state.club,baseOvr:state.baseOvr,stats:[...state.stats],goalieStats:[...state.goalieStats],accent:state.accent,editionLabel:state.editionLabel,collectionRank:state.collectionRank,zoom:state.zoom,offsetX:state.offsetX,offsetY:state.offsetY,level:state.level,photoData:state.photoData,photoName:state.photoName,demo:state.demo,exclusive:state.exclusive};}
function levelsData(){const tag=collections[state.collection].fileTag;return Array.from({length:6},(_,level)=>({level,ovr:state.baseOvr+level,stats:Object.fromEntries((state.position==='G'?goalieCodes:skaterCodes).map((key,i)=>[key,Math.min(99,activeStats()[i]+level)])),file:`${safeName()}_${tag}_L${level}_OVR${state.baseOvr+level}.png`}));}
// ZIP STORE: PNG is already compressed. UTF-8 names, CRC32 and central directory.
const crcTable=Uint32Array.from({length:256},(_,n)=>{for(let k=0;k<8;k++)n=n&1?0xedb88320^(n>>>1):n>>>1;return n>>>0;});
function crc32(bytes){let crc=0xffffffff;for(const b of bytes)crc=crcTable[(crc^b)&255]^(crc>>>8);return (crc^0xffffffff)>>>0;}
function makeZip(files){
  const local=[],central=[];let offset=0;const encoder=new TextEncoder();const now=new Date();
  const time=(now.getHours()<<11)|(now.getMinutes()<<5)|(now.getSeconds()>>1),date=((Math.max(1980,now.getFullYear())-1980)<<9)|((now.getMonth()+1)<<5)|now.getDate();
  for(const {name,data} of files){
    const n=encoder.encode(name),crc=crc32(data),header=new Uint8Array(30+n.length),view=new DataView(header.buffer);
    view.setUint32(0,0x04034b50,true);view.setUint16(4,20,true);view.setUint16(6,0x800,true);view.setUint16(10,time,true);view.setUint16(12,date,true);view.setUint32(14,crc,true);view.setUint32(18,data.length,true);view.setUint32(22,data.length,true);view.setUint16(26,n.length,true);header.set(n,30);local.push(header,data);
    const entry=new Uint8Array(46+n.length),ev=new DataView(entry.buffer);ev.setUint32(0,0x02014b50,true);ev.setUint16(4,20,true);ev.setUint16(6,20,true);ev.setUint16(8,0x800,true);ev.setUint16(12,time,true);ev.setUint16(14,date,true);ev.setUint32(16,crc,true);ev.setUint32(20,data.length,true);ev.setUint32(24,data.length,true);ev.setUint16(28,n.length,true);ev.setUint32(42,offset,true);entry.set(n,46);central.push(entry);offset+=header.length+data.length;
  }
  const end=new Uint8Array(22),e=new DataView(end.buffer);e.setUint32(0,0x06054b50,true);e.setUint16(8,files.length,true);e.setUint16(10,files.length,true);e.setUint32(12,central.reduce((n,b)=>n+b.length,0),true);e.setUint32(16,offset,true);return new Blob([...local,...central,end],{type:'application/zip'});
}
async function exportZip(){
  if(busy)return;
  try{validateCard();setBusy(true);await document.fonts.ready;const files=[],canvas=document.createElement('canvas'),levels=levelsData();
    // Freeze edits while rendering the complete series so a ZIP cannot mix players.
    $('cardForm').inert=true;$('levelStrip').inert=true;
    for(const item of levels){status(`Создаём карточку ${item.level+1} из 6…`);drawCard(canvas,item.level);const blob=await pngBlob(canvas);files.push({name:item.file,data:new Uint8Array(await blob.arrayBuffer())});}
    const theme=collections[state.collection],manifest={schemaVersion:2,collection:{key:state.collection,name:theme.name,editionLabel:state.editionLabel||null,rank:state.collectionRank,exclusive:state.exclusive},player:{firstName:state.firstName,lastName:state.lastName,league:state.league,club:state.club,position:state.position,number:state.number},size:{width:900,height:1260},progression:{maxLevel:5,ovrPerLevel:1,statPerLevel:1,statCap:99},levels};
    files.push({name:'cards.json',data:new TextEncoder().encode(JSON.stringify(manifest,null,2))});await download(makeZip(files),`${safeName()}_${theme.fileTag}_${state.baseOvr}-${state.baseOvr+5}.zip`);status(`ZIP готов: ${theme.name}, 6 PNG-карточек и cards.json.`);
  }catch(e){status(e.message,true);}finally{$('cardForm').inert=false;$('levelStrip').inert=false;setBusy(false);}
}
async function exportPng(){if(busy)return;try{validateCard();setBusy(true);await document.fonts.ready;const canvas=document.createElement('canvas');drawCard(canvas);await download(await pngBlob(canvas),levelsData()[state.level].file);status(`PNG готов: ${state.baseOvr+state.level} OVR · 900 × 1260.`);}catch(e){status(e.message,true);}finally{setBusy(false);}}
function resetCrop(){state.zoom=100;state.offsetX=0;state.offsetY=0;for(const id of ['zoom','offsetX','offsetY'])$(id).value=state[id];render();}
async function setPhoto(file){
  if(!file||busy)return;const request=++photoRequest;
  try{
    if(!['image/png','image/jpeg','image/webp'].includes(file.type))throw new Error('Выбери изображение PNG, JPG или WebP.');
    if(file.size>15*1024*1024)throw new Error('Фото больше 15 МБ. Уменьши файл и загрузи снова.');
    status('Читаем фото…');const url=URL.createObjectURL(file);let image;try{image=await loadImage(url);}finally{URL.revokeObjectURL(url);}
    if(image.naturalWidth*image.naturalHeight>40000000)throw new Error('Фото слишком большое. Уменьши его до 40 мегапикселей.');
    const factor=Math.min(1,2400/Math.max(image.naturalWidth,image.naturalHeight)),canvas=document.createElement('canvas');canvas.width=Math.round(image.naturalWidth*factor);canvas.height=Math.round(image.naturalHeight*factor);canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);const data=canvas.toDataURL('image/png');const normalized=await loadImage(data);
    if(request!==photoRequest)return;
    state.photo=normalized;state.photoData=data;state.photoName=file.name;state.demo=false;resetCrop();status('Фото добавлено. Масштаб и положение можно настроить ползунками.');
  }catch(e){if(request===photoRequest)status(e.message,true);}finally{$('photoInput').value='';}
}
function validProject(data){
  const fail=()=>{throw new Error('Файл проекта повреждён или имеет неподдерживаемый формат.');};
  if(!data||![1,2].includes(data.schemaVersion))fail();
  if(data.schemaVersion===1&&data.collection==='Default')data={...data,schemaVersion:2,collection:'default'};
  if(data.schemaVersion!==2||!Object.hasOwn(collections,data.collection))fail();
  if(data.editionLabel===undefined)data.editionLabel='';if(data.exclusive===undefined)data.exclusive=false;if(typeof data.exclusive!=='boolean')fail();if(data.collectionRank===undefined)data.collectionRank=null;
  for(const [key,max] of [['firstName',28],['lastName',32],['club',36]])if(typeof data[key]!=='string'||data[key].length>max)fail();
  if(!['NHL','KHL'].includes(data.league)||!['LW','C','RW','D','LD','RD','G'].includes(data.position))fail();
  for(const [key,min,max] of [['number',0,99],['baseOvr',40,94],['zoom',50,220],['offsetX',-300,300],['offsetY',-300,300],['level',0,5]])if(!Number.isInteger(data[key])||data[key]<min||data[key]>max)fail();
  for(const key of ['stats','goalieStats'])if(!Array.isArray(data[key])||data[key].length!==6||data[key].some(v=>!Number.isInteger(v)||v<40||v>99))fail();
  if(typeof data.accent!=='string'||!/^#[a-f\d]{6}$/i.test(data.accent))fail();
  if(typeof data.editionLabel!=='string'||data.editionLabel.length>56)fail();if(data.collectionRank!==null&&(!Number.isInteger(data.collectionRank)||data.collectionRank<1||data.collectionRank>99))fail();
  if(data.photoData!==null&&(typeof data.photoData!=='string'||!/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(data.photoData)||data.photoData.length>24000000))fail();
  if(typeof data.photoName!=='string'||data.photoName.length>255||typeof data.demo!=='boolean')fail();
  return Object.fromEntries(Object.keys(projectData()).map(key=>[key,data[key]]));
}
function syncForm(){for(const id of ['firstName','lastName','league','position','number','club','baseOvr','accent','editionLabel','zoom','offsetX','offsetY','collection'])$(id).value=state[id];$('exclusive').checked=state.exclusive;populateCollectionRoster();createStatFields();render();}
async function importProject(file){
  if(!file||busy)return;
  try{if(file.size>25*1024*1024)throw new Error('Проект больше 25 МБ. Выбери файл, сохранённый этим конструктором.');setBusy(true);const data=validProject(JSON.parse(await file.text()));const image=data.photoData?await loadImage(data.photoData):null;if(image&&image.naturalWidth*image.naturalHeight>40000000)throw new Error('Слишком большое изображение в проекте.');photoRequest++;Object.assign(state,data,{photo:image});syncForm();status('Проект открыт: данные, фото и кадрирование восстановлены.');}catch(e){status(e instanceof SyntaxError?'Это не JSON-проект. Выбери файл, сохранённый кнопкой «Сохранить проект».':e.message,true);}finally{setBusy(false);$('projectInput').value='';}
}
function setupExports(){
  $('exportZip').addEventListener('click',exportZip);$('exportPng').addEventListener('click',exportPng);
  $('saveProject').addEventListener('click',async()=>{try{setBusy(true);await download(new Blob([JSON.stringify(projectData(),null,2)],{type:'application/json'}),`${safeName()}_${collections[state.collection].fileTag}_project.json`);status('Проект сохранён вместе с фото. Его можно снова открыть в конструкторе.');}catch(e){status(e.message,true);}finally{setBusy(false);}});
  $('projectInput').addEventListener('change',e=>importProject(e.target.files[0]));$('photoInput').addEventListener('change',e=>setPhoto(e.target.files[0]));
  $('resetCrop').addEventListener('click',resetCrop);$('removePhoto').addEventListener('click',()=>{photoRequest++;state.photo=null;state.photoData=null;state.photoName='';render();status('Фото убрано. Загрузи новое изображение перед экспортом.');});
  const zone=$('dropZone');for(const event of ['dragover','dragenter'])zone.addEventListener(event,e=>{e.preventDefault();zone.classList.add('dragging');});for(const event of ['dragleave','drop'])zone.addEventListener(event,e=>{e.preventDefault();zone.classList.remove('dragging');});zone.addEventListener('drop',e=>setPhoto(e.dataTransfer.files[0]));
  setBusy(false);registerTools();
}
function registerTools(){
  if(!document.modelContext?.registerTool)return;
  const lifecycle=new AbortController();window.addEventListener('pagehide',()=>lifecycle.abort(),{once:true});
  const tools=[{name:'get_card_configuration',description:'Read the hockey card currently shown in the editor, including all six upgrade levels. No changes or download.',inputSchema:{type:'object',properties:{},additionalProperties:false},annotations:{readOnlyHint:true,untrustedContentHint:true},execute(){const {photoData,...data}=projectData();return {...data,hasPhoto:!!photoData,levels:levelsData()};}},{name:'preview_card_level',description:'Select an upgrade level 0–5 in the visible card preview. Does not export or save files.',inputSchema:{type:'object',properties:{level:{type:'integer',minimum:0,maximum:5}},required:['level'],additionalProperties:false},annotations:{readOnlyHint:false,untrustedContentHint:false},execute(input){if(!input||!Number.isInteger(input.level)||input.level<0||input.level>5)throw new Error('level must be an integer from 0 through 5.');if(busy)throw new Error('Wait until the current export completes.');state.level=input.level;render();return {level:state.level,ovr:state.baseOvr+state.level};}}];
  for(const tool of tools)try{Promise.resolve(document.modelContext.registerTool(tool,{signal:lifecycle.signal})).catch(()=>{});}catch{}
}
init();
