// ══ REGISTER ═════════════════════════════════════════════════
async function doRegister(){
  const u=document.getElementById('ru').value.trim();
  const p=document.getElementById('rp').value;
  const p2=document.getElementById('rp2').value;
  const e=document.getElementById('re').value.trim();
  const emailRe=/^[A-Za-z0-9](?:[A-Za-z0-9._%+-]{0,62}[A-Za-z0-9])?@gmail\.com$/;
  if(!u){msg('rmsg','err','Username is required.');return}
  if(!p){msg('rmsg','err','Passphrase is required.');return}
  if(!e){msg('rmsg','err','Email is required.');return}
  if(!emailRe.test(e)){msg('rmsg','err','Invalid email. Only @gmail.com addresses are allowed.');return}
  if(p!==p2){msg('rmsg','err','Passphrases do not match.');return}
  setLD('btn-reg',true);clr('rmsg');
  try{
    const{ok,data}=await api('/api/register','POST',{username:u,password:p,email:e});
    if(ok){
      msg('rmsg','ok',data.message);
      const secretEl=document.getElementById('sk-val');
      const qrImg=document.getElementById('qr-img');
      const qrCanvas=document.getElementById('qr-canvas');

      secretEl.textContent=data.totp_secret||'—';

      if(data.totp_qr_image){
        qrImg.src=data.totp_qr_image;
        qrImg.classList.remove('hidden');
        qrCanvas.classList.add('hidden');
      }else if(data.totp_uri){
        qrImg.classList.add('hidden');
        qrCanvas.classList.remove('hidden');
        drawQR(data.totp_uri);
      }
    }else msg('rmsg','err',data.error);
  }catch(err){
    console.error('Registration error:',err);
    msg('rmsg','err','Registration failed. Please try again.');
  }finally{
    setLD('btn-reg',false,'REGISTER');
  }
}

// ══ QR CODE (browser-side, no server lib needed) ═════════════
function drawQR(text){
  const c=document.getElementById('qr-canvas');
  if(window.QRCode){renderQR(c,text);return}
  const s=document.createElement('script');
  s.src='https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js';
  s.onload=()=>renderQR(c,text);
  s.onerror=()=>{c.style.display='none'};
  document.head.appendChild(s);
}
function renderQR(canvas,text){
  const tmp=document.createElement('div');tmp.style.display='none';document.body.appendChild(tmp);
  try{
    new QRCode(tmp,{text,width:200,height:200,colorDark:'#000',colorLight:'#fff',correctLevel:QRCode.CorrectLevel.M});
    setTimeout(()=>{
      const el=tmp.querySelector('canvas')||tmp.querySelector('img');
      if(el){canvas.width=200;canvas.height=200;const c=canvas.getContext('2d');
        if(el.tagName==='CANVAS')c.drawImage(el,0,0,200,200);
        else{const i=new Image();i.onload=()=>c.drawImage(i,0,0,200,200);i.src=el.src}}
      document.body.removeChild(tmp);
    },350);
  }catch(e){document.body.removeChild(tmp)}
}

// ══ LOGIN ════════════════════════════════════════════════════
async function doLogin(){
  const u=document.getElementById('lu').value.trim();
  const p=document.getElementById('lp').value;
  setLD('btn-lo',true);clr('lmsg');
  try{
    const{ok,data}=await api('/api/login','POST',{username:u,password:p});
    if(ok){
      tempTok=(typeof data.temp_token==='string'?data.temp_token:'').trim();
      if(!tempTok){
        msg('lmsg','err','Login succeeded but no temporary token was returned. Please retry.');
        return;
      }
      sessionStorage.setItem('tempTok', tempTok);
      showView('v-2fa');setStep(2);startTOTPcd();
    }else msg('lmsg','err',data.error);
  }catch(err){
    console.error('Login error:',err);
    msg('lmsg','err','Login failed. Please try again.');
  }finally{
    setLD('btn-lo',false,'AUTHENTICATE');
  }
}

// ══ TOTP TIMER ═══════════════════════════════════════════════
function startTOTPcd(){
  if(totpInt)clearInterval(totpInt);
  const upd=()=>{const r=30-(Math.floor(Date.now()/1000)%30);document.getElementById('tc').textContent=r;document.getElementById('tr').style.setProperty('--p',(r/30*100)+'%')};
  upd();totpInt=setInterval(upd,1000);
}

// ══ VERIFY 2FA ═══════════════════════════════════════════════
async function doVerify(){
  const code=document.getElementById('ti').value.trim();
  const activeTempTok=tempTok||sessionStorage.getItem('tempTok');
  if(!activeTempTok){
    msg('tmsg','err','2FA session token missing. Please login again.');
    showView('v-login');setStep(1);
    return;
  }

  setLD('btn-2fa',true);clr('tmsg');
  try{
    const payload={temp_token:activeTempTok,totp_code:code};
    const{ok,data}=await api('/api/verify-2fa','POST',payload);
    if(ok){
      tempTok=null;
      sessionStorage.removeItem('tempTok');
      token=data.token;
      sessionStorage.setItem('jwtToken', token);
      sessEnd=Date.now()+data.session_expires_in*1000;
      document.getElementById('su').textContent=data.username.toUpperCase();
      document.getElementById('sess').classList.add('on');
      startSessTimer();setStep(3);
      if(totpInt)clearInterval(totpInt);
      unlockTabs();
      showDashboard();
      msg('tmsg','ok','Authenticated. Redirected to dashboard.');
      activL(1,2,3,4,5);
    }else{
      document.getElementById('ti').value='';document.getElementById('ti').focus();
      msg('tmsg','err',(data.error||'Invalid code.')+(data.hint?`<br><small style="opacity:.7">${data.hint}</small>`:''));
    }
  }catch(err){
    console.error('2FA verification error:',err);
    document.getElementById('ti').value='';document.getElementById('ti').focus();
    msg('tmsg','err','Verification failed. Please try again.');
  }finally{
    setLD('btn-2fa',false,'VERIFY & START SESSION');
  }
}

// ══ LOGOUT ═══════════════════════════════════════════════════
function doLogout(){
  token=null;sessEnd=null;
  sessionStorage.removeItem('jwtToken');
  tempTok=null;
  sessionStorage.removeItem('tempTok');
  if(sessInt)clearInterval(sessInt);
  lockTabs();
  document.getElementById('sess').classList.remove('on');
  setStep(1);activL(3,4,5);
}
