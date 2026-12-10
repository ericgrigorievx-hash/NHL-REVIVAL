'use strict';
/* FACEOFF MAKE: generated clean art based on each author's original design.
   The native Card Studio state supplies every player-specific field. */
const MAKE_2027={
 make_darkside:{name:'Тёмная сторона льда',author:'@allnw9',fileTag:'Darkside',ink:'#ff7478',muted:'#f5b5b4',bg:'#080c17',accent:'#fa5055'},
 make_iceos:{name:'IceOS 98',author:'naice',fileTag:'IceOS98',ink:'#122c68',muted:'#425aa0',bg:'#b7bfda',accent:'#1749b3'},
 make_snowglobe:{name:'Снежный шар',author:'legare29',fileTag:'Snowglobe',ink:'#f7dfb0',muted:'#f9f2de',bg:'#071521',accent:'#d7aa70'},
};
for(const [key,s] of Object.entries(MAKE_2027))collections[key]={name:s.name,fileTag:s.fileTag,label:s.name.toUpperCase(),issue:'FACEOFF MAKE',eyebrow:`MAKE · ${s.author}`,title:s.name,hint:`Шаблон автора: ${s.author}.`,surfaceA:s.bg,surfaceB:s.bg,ink:s.ink,muted:s.muted,band:s.bg,plate:s.bg,stats:s.bg,statInk:s.ink,dark:key!=='make_iceos',accentA:s.accent,accentB:s.muted};

const makeArt={};
const makeArtReady=Promise.all(Object.entries(MAKE_ART_DATA).map(([key,data])=>new Promise((resolve,reject)=>{
 const image=new Image();image.onload=()=>{makeArt[key]=image;resolve();if(typeof render==='function'&&state.collection===key)render();};image.onerror=reject;image.src=data;
})));
function makePortrait(ctx,box,clip,fade=false){
 if(!state.photo)return;
 ctx.save();
 if(clip){ctx.beginPath();ctx.ellipse(...clip,0,0,Math.PI*2);ctx.clip();}
 const [x,y,w,h]=box,iw=state.photo.naturalWidth||state.photo.width,ih=state.photo.naturalHeight||state.photo.height;
 const scale=Math.min(w/iw,h/ih)*(state.zoom/100),dw=iw*scale,dh=ih*scale;
 if(fade){const layer=document.createElement('canvas');layer.width=900;layer.height=1260;const lc=layer.getContext('2d');lc.drawImage(state.photo,x+(w-dw)/2+state.offsetX,y+h-dh+state.offsetY,dw,dh);lc.globalCompositeOperation='destination-in';const g=lc.createLinearGradient(0,y+h-85,0,y+h);g.addColorStop(0,'#fff');g.addColorStop(1,'#ffffff00');lc.fillStyle=g;lc.fillRect(0,0,900,1260);ctx.drawImage(layer,0,0);}else ctx.drawImage(state.photo,x+(w-dw)/2+state.offsetX,y+h-dh+state.offsetY,dw,dh);
 ctx.restore();
}
function makeValues(ctx,level,centers,y,color,size=36){
 activeStats().forEach((value,i)=>drawText(ctx,String(Math.min(99,value+level)),centers[i],y,size,color,108,'Termina','center'));
}
function makeDarkside(ctx,level){
 // Empty portrait ring and all lettering surfaces belong to the generated art.
 makePortrait(ctx,[137,105,745,730],null,true);
 drawText(ctx,state.league,843,72,25,'#b63c47',100,'Georgia','right');
 drawText(ctx,String(state.baseOvr+level),56,271,104,'#ff8482',190,'Georgia');
 drawText(ctx,'OVR',59,312,21,'#c45b60',92,'Georgia');
 drawText(ctx,state.position,246,310,31,'#ff8482',63,'Georgia','right');
 ctx.save();ctx.shadowColor='#ad1c2b';ctx.shadowBlur=12;
 drawText(ctx,state.lastName.toUpperCase(),450,955,78,'#fb6a6d',730,'Georgia','center');
 ctx.shadowBlur=0;ctx.restore();
 drawText(ctx,`${state.firstName.toUpperCase()}  ·  ${state.club.toUpperCase()}`,450,996,24,'#e29495',670,'Georgia','center');
 makeValues(ctx,level,[94,234,374,514,654,794],1165,'#ff9997',38);
 drawText(ctx,level?`UPGRADE +${level}`:'BASE CARD',57,1225,21,'#e98983',244,'Georgia');
 drawText(ctx,'THE UPSIDE DOWN',450,1225,21,'#d47772',280,'Georgia','center');
}
function makeIceos(ctx,level){
 makePortrait(ctx,[388,188,491,740],null);
 drawText(ctx,'ICEOS 98',49,61,37,'#0e245b',260,'Arial');
 drawText(ctx,state.league,843,61,32,'#0e245b',95,'Arial','right');
 drawText(ctx,'OVR.EXE',48,510,25,'#ffffff',210,'Courier New');
 drawText(ctx,String(state.baseOvr+level),163,581,52,'#17265d',100,'Arial');
 drawText(ctx,state.position,279,579,28,'#17265d',50,'Arial','right');
 drawText(ctx,'OK',199,650,24,'#15214e',80,'Arial','center');
 drawText(ctx,`${state.lastName.toUpperCase()}.EXE`,50,961,22,'#ffffff',630,'Courier New');
 drawText(ctx,state.lastName.toUpperCase(),48,1024,48,'#142d65',515,'Arial');
 drawText(ctx,`${state.firstName.toUpperCase()} · ${state.club.toUpperCase()}`,840,1020,23,'#334979',317,'Arial','right');
 const codes=state.statCodes||(state.position==='G'?goalieCodes:skaterCodes);
 codes.forEach((code,i)=>drawText(ctx,code,89+i*144,1092,20,'#253153',104,'Arial','center'));
 makeValues(ctx,level,[89,233,377,521,665,809],1120,'#182a5c',35);
 drawText(ctx,'START',93,1211,26,'#1c2c59',118,'Arial','center');
 drawText(ctx,level?`UPGRADE +${level}`:'BASE CARD',220,1211,24,'#1c2c59',272,'Arial');
}
function makeSnowglobe(ctx,level){
 makePortrait(ctx,[137,105,745,730],null,true);
 drawText(ctx,'SNOWGLOBE',142,66,29,'#fae6c6',240,'Termina');
 drawText(ctx,state.league,849,66,29,'#fae6c6',97,'Termina','right');
 drawText(ctx,String(state.baseOvr+level),56,258,109,'#fce9c7',200,'Termina');
 drawText(ctx,'OVR',62,302,22,'#e9c895',77,'Termina');
 drawText(ctx,state.position,278,303,31,'#fce9c7',70,'Termina','right');
 ctx.save();ctx.shadowColor='#020813';ctx.shadowBlur=8;
 drawText(ctx,state.firstName.toUpperCase(),52,911,31,'#fff4e3',455,'Termina');
 drawText(ctx,state.lastName.toUpperCase(),48,975,65,'#ffe2ac',466,'Termina');
 drawText(ctx,state.club.toUpperCase(),53,1013,22,'#e3bc83',453,'Termina');
 ctx.restore();
 const codes=state.statCodes||(state.position==='G'?goalieCodes:skaterCodes);
 codes.forEach((code,i)=>drawText(ctx,code,91+i*143,1092,20,'#f8e6c6',100,'Termina','center'));
 makeValues(ctx,level,[91,234,377,520,663,806],1140,'#f6d69d',36);
 drawText(ctx,level?`UPGRADE +${level}`:'BASE CARD',119,1214,18,'#f5dfb6',234,'Termina');
 drawText(ctx,'LEGARE29',666,1214,18,'#e5bf87',170,'Termina','center');
}
function drawMakeTemplate(ctx,theme,level){
 const art=makeArt[state.collection];
 if(!art){drawText(ctx,'ЗАГРУЗКА ШАБЛОНА',450,630,35,theme.ink,720,'Termina','center');return;}
 ctx.drawImage(art,0,0,900,1260);
 if(state.collection==='make_darkside')makeDarkside(ctx,level);
 else if(state.collection==='make_iceos')makeIceos(ctx,level);
 else makeSnowglobe(ctx,level);
 if(state.exclusive)drawExclusiveFrame(ctx,theme);
}
