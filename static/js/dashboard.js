// ══ GLOBAL STATE ═════════════════════════════════════════════
let token=sessionStorage.getItem('jwtToken')||null,tempTok=sessionStorage.getItem('tempTok')||null,sessEnd=null,sessInt=null,totpInt=null,stegoB64=null;

// ══ API ═══════════════════════════════════════════════════════
async function api(url,method,body,isForm=false){
  const h={};
  if(token)h['Authorization']='Bearer '+token;
  if(!isForm)h['Content-Type']='application/json';
  try{
    const r=await fetch(url,{method,headers:h,body:isForm?body:body?JSON.stringify(body):undefined});
    let data={};
    try{
      data=await r.json();
    }catch(e){
      data={error:'Invalid server response'};
    }
    return{ok:r.ok,data:data};
  }catch(err){
    console.error('API error:',err);
    return{ok:false,data:{error:'Network error. Please check your connection.'}};
  }
}

// ══ UI HELPERS ═══════════════════════════════════════════════
function msg(id,t,html){
  const icons={ok:'✦',err:'✕',wrn:'⚠',inf:'◈'};
  const e=document.getElementById(id);
  if(e)e.innerHTML='<div class="alert a-'+t+'"><span class="ai">'+(icons[t]||'•')+'</span><span>'+html+'</span></div>';
}
function clr(id){const e=document.getElementById(id);if(e)e.innerHTML=''}
function setLD(bid,on,lbl=''){
  const b=document.getElementById(bid);
  if(!b)return;
  b.disabled=on;
  b.innerHTML=on?`<span class="spin"></span> PROCESSING...`:lbl;
}
function showView(id){
  ['v-login','v-2fa','v-reg','v-dashboard'].forEach(v=>{
    const el=document.getElementById(v);
    if(el)el.classList.add('hidden');
  });
  const active=document.getElementById(id);
  if(active)active.classList.remove('hidden');
}
function setStep(n){
  [1,2,3].forEach(i=>{
    const s=document.getElementById('as'+i);
    s.classList.remove('active','done');
    if(i<n)s.classList.add('done');
    else if(i===n)s.classList.add('active');
  });
}

// ══ PARTICLE BACKGROUND ══════════════════════════════════════
const cv=document.getElementById('bg-canvas'),cx=cv.getContext('2d');
let pts=[];
function rsz(){cv.width=innerWidth;cv.height=innerHeight;pts=[]}
function mkPts(){
  for(let i=0;i<80;i++) pts.push({
    x:Math.random()*cv.width,
    y:Math.random()*cv.height,
    vx:(Math.random()-.5)*.3,
    vy:(Math.random()-.5)*.3,
    r:Math.random()*1.5+.5
  });
}
function drawPts(){
  cx.clearRect(0,0,cv.width,cv.height);
  pts.forEach(p=>{
    p.x+=p.vx;p.y+=p.vy;
    if(p.x<0)p.x=cv.width;if(p.x>cv.width)p.x=0;
    if(p.y<0)p.y=cv.height;if(p.y>cv.height)p.y=0;
    cx.beginPath();cx.arc(p.x,p.y,p.r,0,Math.PI*2);
    cx.fillStyle='rgba(0,229,204,0.35)';cx.fill();
  });
  // draw lines between close particles
  for(let i=0;i<pts.length;i++) for(let j=i+1;j<pts.length;j++){
    const dx=pts[i].x-pts[j].x,dy=pts[i].y-pts[j].y,dist=Math.sqrt(dx*dx+dy*dy);
    if(dist<120){
      cx.beginPath();cx.moveTo(pts[i].x,pts[i].y);cx.lineTo(pts[j].x,pts[j].y);
      cx.strokeStyle=`rgba(0,229,204,${.12*(1-dist/120)})`;cx.lineWidth=.5;cx.stroke();
    }
  }
  requestAnimationFrame(drawPts);
}
rsz();mkPts();drawPts();
window.addEventListener('resize',()=>{rsz();mkPts()});

// ══ SESSION STATUS MARKER (legacy no-op hook) ════════════════
function activL(){
  return;
}

// ══ TAB CONTROL — locked until authenticated ═════════════════
function goTab(name,el){
  if(el.classList.contains('locked')) return;
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('on'));
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('on'));
  const panel=document.getElementById('p-'+name);
  if(panel)panel.classList.add('on');
  el.classList.add('on');
  if(name==='text'||name==='img') activL(1,2,3,4,5);
  else if(name==='auth') activL(3,4,5);
  else activL(1,2,3,4,5);
}
function unlockTabs(){
  ['tab-text','tab-img'].forEach(id=>{
    const el=document.getElementById(id);
    if(el)el.classList.remove('locked');
  });
}
function lockTabs(){
  ['tab-text','tab-img'].forEach(id=>{
    const el=document.getElementById(id);
    if(el)el.classList.add('locked');
  });
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('on'));
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('on'));
  const pAuth=document.getElementById('p-auth');
  const tAuth=document.getElementById('tab-auth');
  if(pAuth)pAuth.classList.add('on');
  if(tAuth)tAuth.classList.add('on');
  showView('v-login');
}

function showDashboard(){
  const pAuth=document.getElementById('p-auth');
  const tAuth=document.getElementById('tab-auth');
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('on'));
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('on'));
  if(pAuth)pAuth.classList.add('on');
  if(tAuth)tAuth.classList.add('on');
  showView('v-dashboard');
}

function toggleTextMode(mode){
  const enc=document.getElementById('encode-section');
  const dec=document.getElementById('decode-section');
  if(enc)enc.classList.toggle('hidden',mode!=='encode');
  if(dec)dec.classList.toggle('hidden',mode!=='decode');
}

function setModeButtonState(mode){
  document.querySelectorAll('.mode-btn').forEach(btn=>{
    const isActive=btn.dataset.mode===mode;
    btn.classList.toggle('active',isActive);
    btn.classList.toggle('btn-teal',isActive);
    btn.classList.toggle('btn-ghost',!isActive);
  });
}

function setImageModeButtonState(mode){
  document.querySelectorAll('.mode-btn-img').forEach(btn=>{
    const isActive=btn.dataset.mode===mode;
    btn.classList.toggle('active',isActive);
    btn.classList.toggle('btn-teal',isActive);
    btn.classList.toggle('btn-ghost',!isActive);
  });
}

function toggleTextMode(mode){
  const enc=document.getElementById('encode-section');
  const dec=document.getElementById('decode-section');
  if(enc)enc.classList.toggle('hidden',mode!=='encode');
  if(dec)dec.classList.toggle('hidden',mode!=='decode');
}

function toggleImageMode(mode){
  const enc=document.getElementById('img-encode-section');
  const dec=document.getElementById('img-decode-section');
  if(enc)enc.classList.toggle('hidden',mode!=='img-encode');
  if(dec)dec.classList.toggle('hidden',mode!=='img-decode');
}

function showEncode(){
  const pText=document.getElementById('p-text');
  const tText=document.getElementById('tab-text');
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('on'));
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('on'));
  if(pText)pText.classList.add('on');
  if(tText)tText.classList.add('on');
  toggleTextMode('encode');
  setModeButtonState('encode');
  activL(1,2,3,4,5);
}

function showDecode(){
  const pText=document.getElementById('p-text');
  const tText=document.getElementById('tab-text');
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('on'));
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('on'));
  if(pText)pText.classList.add('on');
  if(tText)tText.classList.add('on');
  toggleTextMode('decode');
  setModeButtonState('decode');
  activL(1,2,3,4,5);
}

function showImageEncode(){
  const pImg=document.getElementById('p-img');
  const tImg=document.getElementById('tab-img');
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('on'));
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('on'));
  if(pImg)pImg.classList.add('on');
  if(tImg)tImg.classList.add('on');
  toggleImageMode('img-encode');
  setImageModeButtonState('img-encode');
  activL(1,2,3,4,5);
}

function showImageDecode(){
  const pImg=document.getElementById('p-img');
  const tImg=document.getElementById('tab-img');
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('on'));
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('on'));
  if(pImg)pImg.classList.add('on');
  if(tImg)tImg.classList.add('on');
  toggleImageMode('img-decode');
  setImageModeButtonState('img-decode');
  activL(1,2,3,4,5);
}

// ══ SESSION TIMER ════════════════════════════════════════════
function startSessTimer(){
  if(sessInt)clearInterval(sessInt);
  sessInt=setInterval(()=>{
    const rem=Math.max(0,Math.floor((sessEnd-Date.now())/1000));
    const mm=String(Math.floor(rem/60)).padStart(2,'0'),ss=String(rem%60).padStart(2,'0');
    const el=document.getElementById('st');
    el.textContent=`${mm}:${ss}`;
    el.className='s-time'+(rem>120?'':rem>30?' w':' d');
    if(rem===0){
      clearInterval(sessInt);token=null;lockTabs();
      sessionStorage.removeItem('jwtToken');
      document.getElementById('sess').classList.remove('on');
      setStep(1);activL(3,4,5);
      alert('Session expired. Please login again.');
    }
  },1000);
}

// ══ IMAGE MODE TOGGLES ══════════════════════════════════════
window.imgEncodeMode='text';
window.imgDecodeMode='text';

function setImageEncodeMode(mode){
  window.imgEncodeMode=mode;
  const textSection=document.getElementById('img-hide-text-mode'),imageSection=document.getElementById('img-hide-image-mode');
  if(mode==='text'){
    if(textSection)textSection.classList.remove('hidden');
    if(imageSection)imageSection.classList.add('hidden');
  }else{
    if(textSection)textSection.classList.add('hidden');
    if(imageSection)imageSection.classList.remove('hidden');
  }
  document.querySelectorAll('.img-mode-btn').forEach(b=>{
    const isActive=b.dataset.imgMode===mode;
    b.classList.toggle('active',isActive);
    b.classList.toggle('btn-teal',isActive);
    b.classList.toggle('btn-ghost',!isActive);
  });
}

function setImageDecodeMode(mode){
  window.imgDecodeMode=mode;
  const textOut=document.getElementById('img-extract-text-out'),imageOut=document.getElementById('img-extract-image-out');
  if(textOut)textOut.classList.add('hidden');
  if(imageOut)imageOut.classList.add('hidden');
  document.querySelectorAll('.img-mode-btn-dec').forEach(b=>{
    const isActive=b.dataset.imgMode===mode;
    b.classList.toggle('active',isActive);
    b.classList.toggle('btn-teal',isActive);
    b.classList.toggle('btn-ghost',!isActive);
  });
}

window.showDashboard=showDashboard;
window.showEncode=showEncode;
window.showDecode=showDecode;
window.setModeButtonState=setModeButtonState;
window.showImageEncode=showImageEncode;
window.showImageDecode=showImageDecode;
window.setImageModeButtonState=setImageModeButtonState;
window.setImageEncodeMode=setImageEncodeMode;
window.setImageDecodeMode=setImageDecodeMode;
