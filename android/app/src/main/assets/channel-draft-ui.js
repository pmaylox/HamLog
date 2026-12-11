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
  function jumpTo(slotNumber){
    if(!session || !session.original.has(Number(slotNumber)))return;
    slot.value=String(slotNumber);
    chooseSlot();
    info("Selected memory #"+slotNumber+". Drafts remain saved; unsaved form edits were not kept.");
    renderSearch();
  }
  function renderSearch(){
    const results=el("draft-find-results"),status=el("draft-find-status");
    results.replaceChildren();
    if(!session){status.textContent="Import a backup to search channels.";return;}
    const query=el("draft-find").value.trim().toUpperCase();
    if(!query){status.textContent="Enter a memory number, name or receive frequency to find a channel.";return;}
    const hits=Array.from(session.original.values()).filter(c=>{
      const proposed=session.current(c.slot);
      return String(c.slot).includes(query) ||
        String(c.name).toUpperCase().includes(query) ||
        String(proposed.name).toUpperCase().includes(query) ||
        String(c.rxMHz).includes(query);
    });
    const shown=hits.slice(0,8);
    status.textContent=hits.length===0?"No matching memories.":
      hits.length+" match"+(hits.length===1?"":"es")+(hits.length>8?" — showing first 8":"")+".";
    for(const c of shown){
      const proposed=session.current(c.slot);
      const item=document.createElement("button");item.type="button";item.className="draft-jump";
      item.textContent="#"+c.slot+" "+c.name+(proposed.name!==c.name?" → "+proposed.name:"")+" · "+c.rxMHz+" MHz";
      item.addEventListener("click",()=>jumpTo(c.slot));
      results.append(item);
    }
  }
  function refresh(){
    const n=session?session.changes().length:0;
    el("draft-count").textContent=String(n);
    for(const id of ["draft-export","draft-clear"])el(id).disabled=!n;
    el("draft-import").disabled=!session||n>0;
    const rootList=el("draft-list");rootList.replaceChildren();
    if(!n){rootList.textContent="No draft changes yet.";renderSearch();return;}
    const head=document.createElement("strong");head.textContent="Pending offline changes";rootList.append(head);
    for(const item of session.changes()){
      const btn=document.createElement("button");btn.type="button";btn.className="draft-jump draft-pending-jump";
      btn.textContent="#"+item.slot+" "+item.before.name+" → "+item.after.name+" ("+item.changed.join(", ")+")";
      btn.setAttribute("aria-label","Go to pending change in slot "+item.slot);
      btn.addEventListener("click",()=>jumpTo(item.slot));
      rootList.append(btn);
    }
    renderSearch();
  }
  function chooseSlot(){
    el("draft-preview-box").hidden=true;
    const c=session&&session.original.get(Number(slot.value));
    for(const id of Object.values(names))el(id).disabled=!c;
    for(const id of ["draft-preview","draft-add","draft-revert"])el(id).disabled=!c;
    if(!c)return;
    writeFields(session.current(slot.value));
    const protectedTx=["Empty/disabled","0.00000"].includes(c.txMHz);
    const txField=el("draft-tx");
    // readOnly still summons the Android IME; disabled also prevents focus.
    if(protectedTx && document.activeElement===txField)txField.blur();
    txField.readOnly=protectedTx;
    txField.disabled=protectedTx;
    txField.tabIndex=protectedTx?-1:0;
    txField.inputMode=protectedTx?"none":"decimal";
    txField.setAttribute("aria-disabled",String(protectedTx));
    txField.setAttribute("title",protectedTx?"Protected TX: not editable in offline drafts":"Proposed TX frequency (offline draft only)");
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
    el("draft-find").disabled=false;
    el("draft-find").value="";
    el("draft-source").textContent="Source: "+filename+" (6,144 raw bytes remain unchanged).";
    chooseSlot();refresh();
    info(previously?"A new backup was loaded. "+previously+" unexported draft changes were cleared.":"Backup loaded. Choose a channel, edit a value, and preview it.",!!previously);
  }
  slot.addEventListener("change",()=>{chooseSlot();info("");});
  el("draft-find").addEventListener("input",renderSearch);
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
  function importDraftJSON(text,filename){
    if(!session){info("Import a matching original UV-5G memory backup first.",true);return false;}
    try{
      const result=session.importPlan(text);
      slot.value=String(result.slots[0]);
      chooseSlot();
      refresh();
      const restored=session.changes()[0];
      previewCard(restored);
      info("Imported "+result.count+" offline change(s) from "+filename+". Selected #"+result.slots[0]+". No radio memory changed.");
      return true;
    }catch(e){info("Draft import rejected: "+(e&&e.message||String(e)),true);return false;}
  }
  function loadNativeDraftPlan(filename){
    if(!root.HamLogAndroid||typeof root.HamLogAndroid.consumeImportedDraftPlan!=="function"){
      info("Native draft import bridge missing. Install the latest test APK.",true);
      return "error: Import bridge unavailable";
    }
    try{
      const data=root.HamLogAndroid.consumeImportedDraftPlan();
      if(typeof data!=="string"||!data){info("Android returned an empty draft file.",true);return "error: Empty draft";}
      return importDraftJSON(data,filename)?"ok":"error: "+el("draft-status").textContent;
    }catch(e){info("Native draft import failed: "+e.message,true);return "error: "+e.message;}
  }
  el("draft-import").addEventListener("click",()=>{
    if(!session){info("Import the source radio backup first.",true);return;}
    if(session.changes().length){info("Discard or export existing draft changes before importing another plan.",true);return;}
    info("Choose UV5G-OFFLINE-DRAFT.json from your Phase 3I Drive folder.");
    if(root.HamLogAndroid&&typeof root.HamLogAndroid.chooseDraftPlan==="function"){
      try{root.HamLogAndroid.chooseDraftPlan();return;}catch(e){info("Android file picker error: "+e.message,true);return;}
    }
    el("draft-file-fallback").click();
  });
  el("draft-file-fallback").addEventListener("change",e=>{
    const f=e.target.files&&e.target.files[0];if(!f)return;
    if(f.size>65536){info("Draft file exceeds the 64 KiB safety limit.",true);e.target.value="";return;}
    const reader=new FileReader();
    reader.onload=()=>importDraftJSON(String(reader.result),f.name);
    reader.onerror=()=>info("Could not read selected draft file.",true);
    reader.readAsText(f,"UTF-8");e.target.value="";
  });
  for(const id of Object.values(names))el(id).disabled=true;
  for(const id of ["draft-preview","draft-add","draft-revert","draft-export","draft-clear","draft-import"])el(id).disabled=true;
  slot.disabled=true;el("draft-find").disabled=true;refresh();
  function showNativeDraftError(message){info(String(message),true);}
  root.HamLogDraftUI=Object.freeze({setBackup,loadNativeDraftPlan,importDraftJSON,showNativeDraftError});
})(window);