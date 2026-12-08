(function(){
  const launch=document.getElementById('sv-ai-launch'),panel=document.getElementById('sv-ai-panel');
  if(!launch||!panel)return;
  const close=()=>{panel.classList.remove('open');panel.setAttribute('aria-hidden','true');};
  const open=()=>{panel.classList.add('open');panel.setAttribute('aria-hidden','false');document.getElementById('sv-ai-uhid').focus();};
  launch.addEventListener('click',()=>panel.classList.contains('open')?close():open());
  document.getElementById('sv-ai-close').addEventListener('click',close);
  document.getElementById('sv-ai-minimize').addEventListener('click',close);
  document.addEventListener('keydown',e=>{if(e.key==='Escape')close();});
  const uhid=document.getElementById('sv-ai-uhid'),status=document.getElementById('sv-ai-patient-status');
  const input=document.getElementById('sv-ai-input'),send=document.getElementById('sv-ai-send'),messages=document.getElementById('sv-ai-messages');
  const token=document.querySelector('input[name="csrfmiddlewaretoken"]')?.value||'';
  let selected='';const conversations={};
  function addMessage(text,kind){const el=document.createElement('div');el.className='sv-ai-message '+kind;el.textContent=text;messages.appendChild(el);messages.scrollTop=messages.scrollHeight;return el;}
  function showConversation(id){while(messages.children.length>1)messages.removeChild(messages.lastChild);(conversations[id]||[]).forEach(m=>addMessage(m.content,m.role==='user'?'user':'assistant'));}
  uhid.addEventListener('input',()=>{if(selected&&uhid.value.trim()!==selected){selected='';input.disabled=true;send.disabled=true;status.textContent='Select the entered UHID before continuing.';showConversation('');}});
  async function post(url,data){const r=await fetch(url,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRFToken':token},body:JSON.stringify(data)});const d=await r.json().catch(()=>({error:'Invalid server response.'}));if(!r.ok)throw new Error(d.error||'Request failed.');return d;}
  document.getElementById('sv-ai-select').addEventListener('click',async()=>{const id=uhid.value.trim();if(!id){status.textContent='Enter a patient UHID.';return;}status.textContent='Checking access…';selected='';input.disabled=true;send.disabled=true;showConversation('');try{const d=await post('/api/ai/assistant/context/',{uhid:id});selected=d.patient.uhid;conversations[selected]=conversations[selected]||[];showConversation(selected);status.textContent='Selected: '+d.patient.name+' · '+d.patient.uhid+' · '+d.sources.length+' record sources';input.disabled=false;send.disabled=false;input.focus();}catch(e){status.textContent=e.message;}});
  document.getElementById('sv-ai-form').addEventListener('submit',async e=>{e.preventDefault();const question=input.value.trim();if(!question||!selected)return;const history=conversations[selected]||[];history.push({role:'user',content:question});addMessage(question,'user');input.value='';input.disabled=true;send.disabled=true;const pending=addMessage('Reviewing the selected patient records…','assistant');try{const d=await post('/api/ai/assistant/chat/',{uhid:selected,message:question,history:history.slice(0,-1)});const answer=d.response+'\n\nPatient: '+d.patient.name+' ('+d.patient.uhid+') · Audit '+d.audit_id;pending.textContent=answer;history.push({role:'assistant',content:d.response});conversations[selected]=history;}catch(err){pending.classList.add('error');pending.textContent=err.message;history.pop();}finally{input.disabled=false;send.disabled=false;input.focus();}});
})();
