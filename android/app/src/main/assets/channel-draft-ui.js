"use strict";
/* Phase 3I: offline editor for independently exported change plans only. */
(function(root){
  const el=id=>document.getElementById(id),model=root.HamLogDraft;
  if(!model||!el("draft-panel"))return;
  let session=null;
  const slot=el("draft-slot");
  const names={name:"draft-name",rxMHz:"draft-rx",txMHz:"draft-tx",rxTone:"draft-rxtone",txTone:"draft-txtone",power:"draft-power",mode:"draft-mode"};
  const readFields=()=>Object.fromEntries(Object.entries(names).map(([k,v])=>[k,el(v).value]));
  const writeFields=v=>{for(const [k,id] of Object.entries(names))el(id).value=v[k]??"";};
  function info(message,invalid=false){const o=el("draft-status");o.textContent=message||"";o.classList.toggle("invalid",invalid);}
  function previewCard(change){
    const container=el("draft-preview-box");container.replaceChildren();container.hidden=false;
    const h=document.createElement("strong");h.textContent="Before / after — slot #"+change.slot;container.append(h);
    if(!change.changed.length){const p=document.createElement("p");p.textContent="No changes to this memory.";container.append(p);return;}
    for(const key of change.changed){
      const row=document.createElement("div");
      row.textContent=key+": "+change.before[key]+"  →  "+change.after[key];
      container.append(row);
    }
  }
  function refresh(){
    const n=session?session.changes().length:0;
    el("draft-count").textContent=String(n);
    for(const id of ["draft-export","draft-clear"])el(id).disabled=!n;
    const rootList=el("draft-list");rootList.replaceChildren();
    if(!n){rootList.textContent="No draft changes yet.";return;}
    const head=document.createElement("strong");head.textContent="Pending offline changes";rootList.append(head);
    for(const item of session.changes()){
      const line=document.createElement("p");
      line.textContent="#"+item.slot+" "+item.before.name+": "+item.changed.join(", ");
      rootList.append(line);
    }
  }
  function chooseSlot(){
    el("draft-preview-box").hidden=true;
    const c=session&&session.original.get(Number(slot.value));
    for(const id of Object.values(names))el(id).disabled=!c;
    for(const id of ["draft-preview","draft-add","draft-revert"])el(id).disabled=!c;
    if(!c)return;
    writeFields(session.current(slot.value));
    const protectedTx=["Empty/disabled","0.00000"].includes(c.txMHz);
    el("draft-tx").readOnly=protectedTx;
    el("draft-rule").textContent=protectedTx
      ?"Protected TX: cannot enable or change a disabled/zero-valued transmit field in this phase."
      :"Offline TX planning only. This app does not check transmission legality or program the radio.";
    el("draft-revert").disabled=!session.changes().some(d=>d.slot===c.slot);
  }
  function setBackup(parsed,filename){
    const previously=session?.changes().length||0;
    session=model.createSession(parsed,filename);
    slot.replaceChildren();
    for(const c of parsed.channels){
      const o=document.createElement("option");o.value=String(c.slot);o.textContent="#"+c.slot+"  "+c.name;slot.append(o);
    }
    slot.disabled=false;
    el("draft-source").textContent="Source: "+filename+" (6,144 raw bytes remain unchanged).";
    chooseSlot();refresh();
    info(previously?"A new backup was loaded. "+previously+" unexported draft changes were cleared.":"Backup loaded. Choose a channel, edit a value, and preview it.",!!previously);
  }
  slot.addEventListener("change",()=>{chooseSlot();info("");});
  el("draft-preview").addEventListener("click",()=>{
    try{const p=session.preview(slot.value,readFields());previewCard(p);info("Preview only. No draft saved, no radio bytes changed.");}
    catch(e){el("draft-preview-box").hidden=true;info(e.message,true);}
  });
  el("draft-add").addEventListener("click",()=>{
    try{const p=session.apply(slot.value,readFields());previewCard(p);refresh();chooseSlot();previewCard(p);info(p.changed.length?"Draft #"+p.slot+" saved in app memory. Export before closing the app.":"No changes; any prior draft for this slot was cleared.");}
    catch(e){info(e.message,true);}
  });
  el("draft-revert").addEventListener("click",()=>{
    session.revoke(slot.value);chooseSlot();refresh();info("Selected draft discarded. No radio changes.");
  });
  el("draft-clear").addEventListener("click",()=>{
    session.clear();chooseSlot();refresh();info("All draft changes discarded; original backup unchanged.");
  });
  el("draft-export").addEventListener("click",()=>{
    if(!session||!session.changes().length){info("No changes to export.",true);return;}
    const filename="UV5G-OFFLINE-DRAFT-"+new Date().toISOString().replace(/[:.]/g,"-")+".json";
    const json=JSON.stringify(session.exportPlan(),null,2);
    if(root.HamLogAndroid&&typeof root.HamLogAndroid.saveExport==="function"){
      try{root.HamLogAndroid.saveExport(filename,json);info("Opened Android save dialog for offline draft. Select a separate Draft Plans folder.");}
      catch(e){info("Draft export failed: "+e.message,true);}
      return;
    }
    const url=URL.createObjectURL(new Blob([json],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download=filename;a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);info("Offline draft exported. No radio memory changed.");
  });
  for(const id of Object.values(names))el(id).disabled=true;
  for(const id of ["draft-preview","draft-add","draft-revert","draft-export","draft-clear"])el(id).disabled=true;
  slot.disabled=true;refresh();
  root.HamLogDraftUI=Object.freeze({setBackup});
})(window);