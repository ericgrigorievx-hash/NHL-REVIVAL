"""The self-contained, mobile-first Wrapped experience."""

PAGE = r"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#071423"><title>FACEOFF · Итоги года</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{font-family:Inter,Arial,sans-serif;color:#f5fbff;background:#071423}*{box-sizing:border-box}
html,body{margin:0;min-height:100%;overflow:hidden}button{font:inherit}main{height:100dvh;position:relative;overflow:hidden}
.slide{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;padding:clamp(28px,7vw,56px);opacity:0;transform:translateX(12%);transition:opacity .55s,transform .55s;pointer-events:none;overflow-y:auto}
.slide.active{opacity:1;transform:none;pointer-events:auto}.slide.out{transform:translateX(-12%)}
.slide:before{content:"";position:absolute;inset:0;z-index:-1;background:radial-gradient(circle at 85% 20%,var(--glow),transparent 46%),linear-gradient(155deg,#071423,#10263b 65%,#071423)}
.slide:after{content:"";position:absolute;inset:8% -30%;z-index:-1;border:2px solid rgba(226,246,255,.13);border-radius:50%;transform:rotate(-30deg)}
.kicker{font-size:clamp(13px,3vw,17px);font-weight:800;letter-spacing:.18em;text-transform:uppercase;color:#b9eaff}
h1{font-size:clamp(44px,13vw,88px);line-height:.96;letter-spacing:-.07em;margin:22px 0;font-weight:900;max-width:740px}
.number{font-size:clamp(90px,31vw,220px);line-height:.84;font-weight:900;letter-spacing:-.09em;margin:24px 0;text-shadow:0 12px 55px var(--glow)}
.label{font-size:clamp(22px,6vw,36px);line-height:1.15;font-weight:800;max-width:600px}.detail{font-size:clamp(16px,4vw,23px);line-height:1.45;color:#d4e4ee;max-width:600px;margin-top:24px}
.ice{height:8px;width:min(78vw,420px);border-radius:8px;background:linear-gradient(90deg,#d9faff,#4fc8f5,#fba442);transform:skew(-22deg);margin:38px 0}
.mark{position:absolute;top:max(18px,env(safe-area-inset-top));left:28px;font-size:12px;letter-spacing:.26em;font-weight:900;z-index:3}
.progress{position:absolute;top:max(43px,calc(env(safe-area-inset-top) + 32px));left:28px;right:28px;display:flex;gap:6px;z-index:3}.progress span{height:3px;background:#ffffff55;flex:1;border-radius:4px}.progress span.on{background:#e5faff}
.controls{position:absolute;bottom:max(20px,env(safe-area-inset-bottom));left:28px;right:28px;display:flex;justify-content:space-between;align-items:center;z-index:3}
.controls button{min-width:52px;min-height:48px;border:1px solid #ffffff88;border-radius:30px;background:#0d243bd9;color:#fff;cursor:pointer;font-size:22px}.controls button:focus-visible{outline:3px solid #ffbc64;outline-offset:3px}
.counter{font-size:14px;font-weight:700;letter-spacing:.12em}.empty{font-size:22px;line-height:1.35;max-width:560px}
@media(prefers-reduced-motion:reduce){.slide{transition:none!important}}
</style></head><body><main><div class="mark">FACEOFF / WRAPPED</div><div class="progress" id="progress"></div><div id="slides"></div><div class="controls"><button id="prev" aria-label="Предыдущий экран">←</button><span class="counter" id="counter"></span><button id="next" aria-label="Следующий экран">→</button></div></main>
<script>
const tg=window.Telegram?.WebApp;tg?.ready();tg?.expand();
const host=document.getElementById('slides'),bars=document.getElementById('progress'),counter=document.getElementById('counter');
let index=0,slides=[];const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function add(kicker,number,label,detail,glow){const s=document.createElement('section');s.className='slide';s.style.setProperty('--glow',glow);s.innerHTML=`<div class="kicker">${esc(kicker)}</div>${number?`<div class="number">${esc(number)}</div>`:''}<div class="label">${esc(label)}</div><div class="ice"></div><div class="detail">${esc(detail)}</div>`;host.append(s);slides.push(s)}
function draw(){slides.forEach((s,i)=>s.className='slide'+(i===index?' active':i<index?' out':''));bars.innerHTML=slides.map((_,i)=>`<span class="${i<=index?'on':''}"></span>`).join('');counter.textContent=`${index+1} / ${slides.length}`;document.getElementById('prev').disabled=index===0;document.getElementById('next').textContent=index===slides.length-1?'↺':'→'}
function move(n){index=n>=slides.length?0:Math.max(0,n);tg?.HapticFeedback?.selectionChanged();draw()}
document.getElementById('prev').onclick=()=>move(index-1);document.getElementById('next').onclick=()=>move(index+1);document.onkeydown=e=>{if(e.key==='ArrowRight')move(index+1);if(e.key==='ArrowLeft')move(index-1)};
let x=0;host.addEventListener('touchstart',e=>x=e.touches[0].clientX,{passive:true});host.addEventListener('touchend',e=>{let d=e.changedTouches[0].clientX-x;if(Math.abs(d)>55)move(index+(d<0?1:-1))},{passive:true});
async function load(){try{const r=await fetch('/api/wrapped/2026',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initData:tg?.initData||''})});if(!r.ok)throw Error('auth');const d=await r.json();
add('Твой сезон · 2026','',`Твой год на льду`,d.provisional?'Предварительные итоги. Данные обновляются по мере завершения матчей.':'Календарный год по московскому времени.','#2989b5');
if(!d.matches){add('Пока начало','0','Завершённых матчей','Сыграй первый матч — и твоя история появится здесь.','#2989b5')}else{
add('Матчи',d.matches,'Раз ты вышел на лёд, история уже началась.',`Побед: ${d.wins} · поражений: ${d.losses}`,'#236c9c');
add('Победы',d.win_rate+'%','матчей закончились твоей победой',`${d.wins} побед из ${d.matches} завершённых матчей`,'#2baea7');
add('Атака',d.goals,'шайб в воротах соперников',`Пропущено: ${d.conceded} · разница: ${d.goals-d.conceded>=0?'+':''}${d.goals-d.conceded}`,'#ff9947');
add('На кураже',d.best_streak,'побед подряд',d.best_streak?'Твоя самая длинная серия за год.':'Первая серия ещё впереди.','#ad6bd5');
if(d.best_win)add('Твой разгром',d.best_win.score,'самая крупная победа',`Матч #${d.best_win.match_id}`,'#e76575');
if(d.rival)add('Главное противостояние',d.rival.games,'встреч с одним соперником',d.rival.name,'#54b4d7');}
add('До следующего вбрасывания','',`Это был твой ${d.year}.`,`FACEOFF · ${d.provisional?'Итоги ещё растут':'Увидимся в новом сезоне'}`,'#e99848');draw()
}catch(e){add('Не удалось открыть','','Открой итоги из бота в Telegram.','Если связь пропала, попробуй ещё раз.','#cc6666');draw()}}load();
</script></body></html>"""
