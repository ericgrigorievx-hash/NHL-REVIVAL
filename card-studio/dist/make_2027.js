'use strict';
/* Original player templates supply the art; Card Studio fills their fields. */
const MAKE_2027={
 make_darkside:{name:'Тёмная сторона льда',author:'@allnw9',fileTag:'Darkside',ink:'#ff7478',muted:'#f5b5b4',bg:'#080c17',accent:'#fa5055'},
 make_iceos:{name:'IceOS 98',author:'naice',fileTag:'IceOS98',ink:'#122c68',muted:'#425aa0',bg:'#b7bfda',accent:'#1749b3'},
 make_snowglobe:{name:'Снежный шар',author:'legare29',fileTag:'Snowglobe',ink:'#f7dfb0',muted:'#f9f2de',bg:'#071521',accent:'#d7aa70'},
};
for(const [key,s] of Object.entries(MAKE_2027))collections[key]={name:s.name,fileTag:s.fileTag,label:s.name.toUpperCase(),issue:'FACEOFF MAKE',eyebrow:`MAKE · ${s.author}`,title:s.name,hint:`Оригинальный шаблон: ${s.author}.`,surfaceA:s.bg,surfaceB:s.bg,ink:s.ink,muted:s.muted,band:s.bg,plate:s.bg,stats:s.bg,statInk:s.ink,dark:key!=='make_iceos',accentA:s.accent,accentB:s.muted};

const makeArt={};
const makeArtReady=Promise.all(Object.entries(MAKE_ART_DATA).map(([key,data])=>new Promise((resolve,reject)=>{
 const image=new Image();image.onload=()=>{makeArt[key]=image;resolve();if(typeof render==='function'&&state.collection===key)render();};image.onerror=reject;image.src=data;
})));
function makePhoto(ctx,box,scale=1){
 if(!state.photo)return;
 const [x,y,w,h]=box,iw=state.photo.naturalWidth||state.photo.width,ih=state.photo.naturalHeight||state.photo.height;
 const factor=Math.min(w/iw,h/ih)*(state.zoom/100)*scale,dw=iw*factor,dh=ih*factor;
 ctx.drawImage(state.photo,x+(w-dw)/2+state.offsetX,y+h-dh+state.offsetY,dw,dh);
}
function makeStats(ctx,y,color,size=37){
 activeStats().forEach((value,i)=>drawText(ctx,String(Math.min(99,value+state.level)),77+i*147,y,size,color,112,'Termina','center'));
}
function makeUpgrade(ctx,x,y,color){drawText(ctx,state.level?`+${state.level}`:'BASE',x,y,17,color,70,'Termina');}
function makeDarkside(ctx){
 ctx.save();ctx.beginPath();ctx.ellipse(675,393,197,208,0,0,Math.PI*2);ctx.clip();makePhoto(ctx,[485,160,385,470],1.22);ctx.restore();
 ctx.save();ctx.strokeStyle='#c9545888';ctx.lineWidth=2;ctx.beginPath();ctx.ellipse(675,393,199,210,0,0,Math.PI*2);ctx.stroke();ctx.restore();
 ctx.fillStyle='#080e1b';ctx.fillRect(40,238,269,129);
 drawText(ctx,String(state.baseOvr+state.level),51,327,76,'#ff777a',175,'Georgia');
 drawText(ctx,state.position,215,324,33,'#ff777a',80,'Georgia');
 const grad=ctx.createLinearGradient(0,875,0,1065);grad.addColorStop(0,'#07101c');grad.addColorStop(1,'#050914');ctx.fillStyle=grad;ctx.fillRect(100,884,700,160);
 ctx.shadowColor='#d61926';ctx.shadowBlur=13;drawText(ctx,state.lastName.toUpperCase(),450,970,78,'#f26367',668,'Georgia','center');ctx.shadowBlur=0;
 drawText(ctx,`${state.firstName.toUpperCase()}  ·  ${state.club.toUpperCase()}`,450,1011,24,'#e37f80',680,'Georgia','center');
 makeStats(ctx,1154,'#ff8080',36);
 ctx.fillStyle='#080e1b';ctx.fillRect(782,47,82,45);
 drawText(ctx,state.league,839,79,25,'#9b363d',100,'Georgia','right');
 ctx.fillStyle='#080b17';ctx.fillRect(769,1192,95,34);makeUpgrade(ctx,785,1216,'#cf6564');
}
function makeIceos(ctx){
 ctx.save();ctx.beginPath();ctx.rect(390,190,490,701);ctx.clip();makePhoto(ctx,[396,208,482,670],1.12);ctx.restore();
 ctx.fillStyle='#b9c1d9';ctx.fillRect(44,23,247,49);
 drawText(ctx,'ICEOS 98',54,57,38,'#0d255b',222,'Arial');
 ctx.fillStyle='#b8bacd';ctx.fillRect(134,526,131,66);
 drawText(ctx,String(state.baseOvr+state.level),142,574,42,'#0e1641',83,'Arial');
 drawText(ctx,state.position,228,573,25,'#0e1641',36,'Arial');
 ctx.fillStyle='#c0c6d8';ctx.fillRect(25,843,850,102);ctx.strokeStyle='#f0f3ff';ctx.lineWidth=4;ctx.strokeRect(25,843,850,102);
 ctx.fillStyle='#102d8f';ctx.fillRect(31,849,838,29);drawText(ctx,`${state.lastName.toUpperCase()}.EXE`,43,871,20,'#ffffff',580,'Arial');
 drawText(ctx,state.lastName.toUpperCase(),45,921,42,'#122657',525,'Arial');
 drawText(ctx,`${state.firstName.toUpperCase()}  ·  ${state.club.toUpperCase()}`,849,916,20,'#354877',302,'Arial','right');
 makeStats(ctx,1122,'#17244a',34);
 ctx.fillStyle='#b9bfce';ctx.fillRect(580,1188,126,56);drawText(ctx,'NAICE',588,1222,20,'#13295c',108,'Arial');
 ctx.fillStyle='#b9bfce';ctx.fillRect(699,1190,177,49);makeUpgrade(ctx,719,1222,'#13295c');
}
function makeSnowglobe(ctx){
 ctx.save();ctx.beginPath();ctx.ellipse(718,600,191,257,0,0,Math.PI*2);ctx.clip();makePhoto(ctx,[530,324,370,561],1.23);ctx.restore();
 ctx.fillStyle='#091723';ctx.fillRect(128,28,241,51);
 drawText(ctx,'SNOWGLOBE',142,65,26,'#f8ead2',221,'Termina');
 ctx.fillStyle='#0a1a28e8';ctx.fillRect(46,235,247,114);
 drawText(ctx,String(state.baseOvr+state.level),55,310,75,'#f7e2bb',140,'Termina');
 drawText(ctx,state.position,225,314,26,'#d9b786',68,'Termina');
 ctx.fillStyle='#081724e6';ctx.fillRect(39,752,495,175);
 drawText(ctx,state.firstName.toUpperCase(),55,801,27,'#f7ecdb',455,'Termina');
 drawText(ctx,state.lastName.toUpperCase(),52,867,61,'#f7e0b7',471,'Termina');
 drawText(ctx,state.club.toUpperCase(),55,903,21,'#c7a375',450,'Termina');
 makeStats(ctx,1117,'#f9e3bb',35);
 ctx.fillStyle='#061320';ctx.fillRect(544,1182,226,56);
 drawText(ctx,'LEGARE29',566,1218,17,'#eac491',130,'Termina');
 makeUpgrade(ctx,701,1218,'#eac491');
}
function drawMakeTemplate(ctx,theme,level){
 const original=makeArt[state.collection];
 if(original)ctx.drawImage(original,0,0,900,1260);
 else{drawText(ctx,'ЗАГРУЗКА ШАБЛОНА',450,630,35,theme.ink,720,'Termina','center');return;}
 if(state.collection==='make_darkside')makeDarkside(ctx);
 else if(state.collection==='make_iceos')makeIceos(ctx);
 else makeSnowglobe(ctx);
 if(state.exclusive)drawExclusiveFrame(ctx,theme);
}
