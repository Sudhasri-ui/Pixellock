// ══ TEXT STEGANOGRAPHY ═══════════════════════════════════════
async function hideText(){
  if(!token){msg('hmsg','err','Authentication required.');return}
  const payload={
    cover_text:document.getElementById('ct').value,
    secret_message:document.getElementById('sm').value,
    encryption_key:document.getElementById('ek').value
  };
  const r=await fetch('/api/hide/text',{
    method:'POST',
    headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
    body:JSON.stringify(payload)
  });
  const raw=await r.text();
  let data={};
  try{data=raw?JSON.parse(raw):{}}catch(_){data={error:raw||'Invalid server response.'}};
  clr('hmsg');document.getElementById('hout').classList.add('hidden');
  if(r.ok && typeof data.stego_text==='string'){
    document.getElementById('sout').textContent=data.stego_text||'';
    document.getElementById('hout').classList.remove('hidden');
    msg('hmsg','ok','Encoding successful.');
  }else msg('hmsg','err',data.error||'Encode failed.');
}

async function revealText(){
  if(!token){msg('dmsg','err','Authentication required.');return}
  const payload={
    stego_text:document.getElementById('rin').value,
    encryption_key:document.getElementById('dkin').value
  };
  const r=await fetch('/api/reveal/text',{
    method:'POST',
    headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
    body:JSON.stringify(payload)
  });
  const raw=await r.text();
  let data={};
  try{data=raw?JSON.parse(raw):{}}catch(_){data={error:raw||'Invalid server response.'}};
  clr('dmsg');document.getElementById('dout').classList.add('hidden');
  if(r.ok && typeof data.secret_message==='string'){
    document.getElementById('rout').textContent=data.secret_message||'';
    document.getElementById('dout').classList.remove('hidden');
    msg('dmsg','ok','Decoding successful.');
  }else msg('dmsg',data.tampered?'wrn':'err',data.error||'Decode failed.');
}

function clearText(){
  ['ct','sm','ek','rin','dkin'].forEach(id=>document.getElementById(id).value='');
  ['hout','dout'].forEach(id=>document.getElementById(id).classList.add('hidden'));
  clr('hmsg');clr('dmsg');
}

function cpText(id){
  navigator.clipboard.writeText(document.getElementById(id).textContent).then(()=>{
    event.target.textContent='✦ COPIED!';
    setTimeout(()=>event.target.textContent='COPY OUTPUT',2000);
  });
}

// ══ IMAGE STEGANOGRAPHY ══════════════════════════════════════
document.getElementById('ci').addEventListener('change',function(){
  if(this.files[0]){
    document.getElementById('cpi').src=URL.createObjectURL(this.files[0]);
    document.getElementById('cpw').classList.remove('hidden');
  }
});

document.getElementById('sii-upload').addEventListener('change',function(){
  if(this.files[0]){
    document.getElementById('sipi').src=URL.createObjectURL(this.files[0]);
    document.getElementById('sipw').classList.remove('hidden');
  }
});

async function hideImgStego(){
  if(!token){msg('ihmsg','err','Authentication required.');return}
  const covImg=document.getElementById('ci').files[0];
  if(!covImg){msg('ihmsg','err','No cover image selected.');return}
  
  clr('ihmsg');document.getElementById('iout').classList.add('hidden');
  
  if(window.imgEncodeMode==='text'){
    const fd=new FormData();
    fd.append('image',covImg);
    fd.append('secret_message',document.getElementById('smi').value);
    fd.append('encryption_key',document.getElementById('eki').value);
    const r=await fetch('/api/hide/image',{
      method:'POST',
      headers:{'Authorization':'Bearer '+token},
      body:fd
    });
    const data=await r.json();
    if(r.ok && data.stego_image){
      stegoB64=data.stego_image;
      document.getElementById('sip').src='data:image/png;base64,'+stegoB64;
      document.getElementById('iout').classList.remove('hidden');
      msg('ihmsg','ok','Encoding successful.');
    }else msg('ihmsg','err',data.error||'Encode failed.');
  }else{
    const secImg=document.getElementById('sii-upload').files[0];
    if(!secImg){msg('ihmsg','err','No secret image selected.');return}
    const fd=new FormData();
    fd.append('cover_image',covImg);
    fd.append('secret_image',secImg);
    fd.append('encryption_key',document.getElementById('eki-img').value);
    const r=await fetch('/api/hide/image-image',{
      method:'POST',
      headers:{'Authorization':'Bearer '+token},
      body:fd
    });
    const data=await r.json();
    if(r.ok && data.stego_image){
      stegoB64=data.stego_image;
      document.getElementById('sip').src='data:image/png;base64,'+stegoB64;
      document.getElementById('iout').classList.remove('hidden');
      msg('ihmsg','ok','Encoding successful.');
    }else msg('ihmsg','err',data.error||'Encode failed.');
  }
}

async function revealImgStego(){
  if(!token){msg('irmsg','err','Authentication required.');return}
  const stegoImg=document.getElementById('sii').files[0];
  if(!stegoImg){msg('irmsg','err','No stego image selected.');return}
  
  clr('irmsg');
  document.getElementById('img-extract-text-out').classList.add('hidden');
  document.getElementById('img-extract-image-out').classList.add('hidden');
  
  if(window.imgDecodeMode==='text'){
    const fd=new FormData();
    fd.append('image',stegoImg);
    fd.append('encryption_key',document.getElementById('dki').value);
    const r=await fetch('/api/reveal/image',{
      method:'POST',
      headers:{'Authorization':'Bearer '+token},
      body:fd
    });
    const data=await r.json();
    if(r.ok && data.secret_message){
      document.getElementById('irm').textContent=data.secret_message;
      document.getElementById('img-extract-text-out').classList.remove('hidden');
      msg('irmsg','ok','Extraction successful.');
    }else msg('irmsg',data.tampered?'wrn':'err',data.error||'Extraction failed.');
  }else{
    const fd=new FormData();
    fd.append('image',stegoImg);
    fd.append('encryption_key',document.getElementById('dki').value);
    const r=await fetch('/api/reveal/image-image',{
      method:'POST',
      headers:{'Authorization':'Bearer '+token},
      body:fd
    });
    const data=await r.json();
    if(r.ok && data.secret_image){
      document.getElementById('irimg').src='data:image/png;base64,'+data.secret_image;
      document.getElementById('img-extract-image-out').classList.remove('hidden');
      msg('irmsg','ok','Extraction successful.');
    }else msg('irmsg',data.tampered?'wrn':'err',data.error||'Extraction failed.');
  }
}

function dlImg(){
  if(!stegoB64){msg('ihmsg','err','No stego image to download.');return}
  const a=document.createElement('a');
  a.href='data:image/png;base64,'+stegoB64;
  a.download='stego_image_'+Date.now()+'.png';
  a.click();
}

function dlExtractedImg(){
  const img=document.getElementById('irimg');
  if(!img.src){msg('irmsg','err','No extracted image to download.');return}
  const a=document.createElement('a');
  const b64=img.src.split(',')[1]||'';
  a.href='data:image/png;base64,'+b64;
  a.download='extracted_image_'+Date.now()+'.png';
  a.click();
}

window.hideText=hideText;
window.revealText=revealText;
window.clearText=clearText;
window.cpText=cpText;
window.hideImgStego=hideImgStego;
window.revealImgStego=revealImgStego;
window.dlImg=dlImg;
window.dlExtractedImg=dlExtractedImg;
