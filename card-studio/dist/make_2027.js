'use strict';
/* Three player-authored FACE​OFF MAKE collections. Source art stays credited. */
const MAKE_2027={
  make_darkside:{name:'Тёмная сторона льда',author:'@allnw9',fileTag:'Darkside',art:'darkside.jpg',ink:'#ff6666',dark:true},
  make_iceos:{name:'IceOS 98',author:'naice',fileTag:'IceOS98',art:'iceos.jpg',ink:'#092772',dark:false},
  make_snowglobe:{name:'Снежный шар',author:'legare29',fileTag:'Snowglobe',art:'snowglobe.jpg',ink:'#f1d5a5',dark:true},
};
for(const [key,theme] of Object.entries(MAKE_2027)){
  collections[key]={name:theme.name,fileTag:theme.fileTag,label:theme.name.toUpperCase(),issue:'FACEOFF MAKE',eyebrow:`MAKE · ${theme.author}`,title:theme.name,hint:`Автор шаблона: ${theme.author}.`,surfaceA:'#0b1424',surfaceB:'#030a15',ink:theme.ink,muted:theme.ink,band:'#080e19',plate:'#111827',stats:'#080e19',statInk:theme.ink,dark:theme.dark,accentA:theme.ink,accentB:theme.ink};
}
const makeArt={};
for(const [key,theme] of Object.entries(MAKE_2027)){
  const image=new Image();image.onload=()=>{makeArt[key]=image;render();};image.src=`assets/make/${theme.art}`;
}
window.drawMakeCard=function(canvas,level){
  const theme=MAKE_2027[state.collection];if(!theme)return false;
  const ctx=canvas.getContext('2d');canvas.width=900;canvas.height=1260;
  ctx.fillStyle=theme.dark?'#081120':'#2e6bd0';ctx.fillRect(0,0,900,1260);
  const art=makeArt[state.collection];if(art)ctx.drawImage(art,0,0,900,1260);
  if(state.collection==='make_darkside'){
    ctx.fillStyle='#06101dea';ctx.fillRect(780,20,100,58);ctx.fillStyle='#ff6060';ctx.font='bold 30px Arial';ctx.fillText('NHL',800,61);
  }
  if(state.collection==='make_iceos'){
    // Replace third-party desktop marks with FACE​OFF's own four-pane ice symbol.
    ctx.fillStyle='#2d63c9';ctx.fillRect(15,76,145,145);ctx.fillRect(480,95,390,300);
    ctx.fillStyle='#eff8ff';for(const [x,y] of [[535,145],[680,145],[535,260],[680,260]])ctx.fillRect(x,y,115,85);
    ctx.fillStyle='#e8f1ff';ctx.font='bold 24px Arial';ctx.fillText('FACEOFF OS',25,120);
  }
  // The original templates carry placeholder type. Opaque plates make actual game data legible.
  const fg=theme.dark?'#f7f0e2':'#071e52';const plate=theme.dark?'#09111dea':'#e8ecf4ee';
  ctx.fillStyle=plate;ctx.fillRect(35,230,270,160);ctx.fillRect(30,875,840,180);ctx.fillRect(25,1090,850,105);
  ctx.fillStyle=fg;ctx.font='bold 76px Arial';ctx.fillText(String(Number(state.baseOvr)+level),55,310);
  ctx.font='bold 35px Arial';ctx.fillText(state.position,55,365);
  if(state.photo){ctx.save();ctx.beginPath();ctx.roundRect(320,130,545,690,30);ctx.clip();ctx.drawImage(state.photo,320,130,545,690);ctx.restore();}
  ctx.font='bold 55px Arial';ctx.fillText(state.lastName.toUpperCase(),52,950,790);
  ctx.font='bold 28px Arial';ctx.fillText(`${state.firstName.toUpperCase()} · ${state.club.toUpperCase()}`,52,1010,790);
  const codes=state.statCodes||(state.position==='G'?goalieCodes:skaterCodes);
  activeStats().forEach((value,i)=>{const x=42+i*140;ctx.font='bold 19px Arial';ctx.fillText(codes[i],x,1125);ctx.font='bold 36px Arial';ctx.fillText(String(Math.min(99,value+level)),x,1170);});
  ctx.fillStyle=plate;ctx.fillRect(27,1210,846,38);ctx.fillStyle=fg;ctx.font='bold 20px Arial';ctx.fillText(`FACEOFF MAKE · ${theme.author}`,45,1236);
  return true;
};
