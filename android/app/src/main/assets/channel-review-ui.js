"use strict";
/* Read-only channel UI. All radio values are rendered with textContent. */
(function(root){
  const el=id=>document.getElementById(id),model=root.HamLogChannelReview;
  if(!model||!el("channel-review-panel"))return;
  let review=null;
  const search=el("channel-query"),category=el("channel-category"),warnings=el("channel-warnings-only"),list=el("channel-results");
  const add=(p,cls,value,tag="span")=>{const n=document.createElement(tag);if(cls)n.className=cls;n.textContent=String(value);p.appendChild(n);return n;};
  function status(msg,error=false){const n=el("channel-status");n.textContent=msg;n.classList.toggle("error",error);}
  function render(){
    list.replaceChildren();
    if(!review){el("channel-matching").textContent="—";add(list,"channel-empty","Open a verified UV-5G backup or complete Read Advanced.","p");return;}
    if(review.selection){
      const panel=add(list,"channel-result","","div");
      add(panel,"channel-result-title","Experimental saved A/B channel snapshot","strong");
      for(const [side,value] of [["A",review.selection.a],["B",review.selection.b]]){
        const slot=value&127,channel=review.channels.find(c=>c.slot===slot);
        add(panel,"channel-result-value",side+": raw 0x"+value.toString(16).padStart(2,"0").toUpperCase()+(value===255?" — ambiguous/unverified": " — candidate #"+slot+(channel?" "+channel.name:"")),"div");
      }
      const refs=review.channels.filter(c=>["GMRS13","OKCEST"].includes(c.name.toUpperCase()));
      add(panel,"channel-result-value","Reference memories: "+refs.map(c=>"#"+c.slot+" "+c.name).join(" / "),"div");
      const compare=add(panel,"","","div");
      add(compare,"channel-result-title","Memory comparison (read only)","strong");
      const key="hamlog.uv5g.compare.baseline.v1";
      const baseline=add(compare,"","Save current capture as baseline","button");
      baseline.type="button";
      const clear=add(compare,"","Clear baseline","button");clear.type="button";
      const output=add(compare,"channel-result-value","","div");
      function compareNow(){
        output.replaceChildren();
        try{
          const saved=localStorage.getItem(key);
          if(!saved){add(output,"","No baseline saved. Save this capture before changing one radio channel.","div");return;}
          const b=atob(saved),current=review.selection.raw;
          if(b.length!==6144||current.length!==6144)throw Error("Invalid capture length");
          const changes=[];
          for(let i=0;i<6144;i++)if(b.charCodeAt(i)!==current.charCodeAt(i))changes.push([i,b.charCodeAt(i),current.charCodeAt(i)]);
          const hex=(n,w)=>n.toString(16).toUpperCase().padStart(w,"0");
          add(output,"","Changed bytes: "+changes.length+" / 6144","strong");
          for(const [addr,oldValue,newValue] of changes.slice(0,256))add(output,"","0x"+hex(addr,4)+": "+hex(oldValue,2)+" → "+hex(newValue,2),"div");
          if(changes.length>256)add(output,"","Showing first 256 changes only.","div");
          if(!changes.length)add(output,"","No differences. Confirm a fresh Advanced Read was loaded.","div");
        }catch(e){add(output,"","Comparison unavailable: "+e.message,"div");}
      }
      baseline.addEventListener("click",()=>{
        try{if(localStorage.getItem(key)&&!root.confirm("Replace the saved baseline?"))return;localStorage.setItem(key,btoa(review.selection.raw));compareNow();status("Baseline saved locally. Change one radio channel, perform a fresh Advanced Read, then load it.");}catch(e){status("Baseline save failed: "+e.message,true);}
      });
      clear.addEventListener("click",()=>{try{localStorage.removeItem(key);compareNow();}catch(e){status(e.message,true);}});
      compareNow();
      const diag=add(panel,"","","details");
      add(diag,"","","summary").textContent="Expand raw settings diagnostics";
      for(const line of review.selection.dump)add(diag,"channel-result-value",line,"div");
      add(diag,"channel-result-info","Compare repeated captures with known display selections. Raw values alone do not establish channel identity.","div");
      add(panel,"channel-result-info","CHIRP-derived settings candidates; compare with radio display. Not live telemetry or confirmed active channel.","div");
    }
    const needle=search.value.trim().toLowerCase(),group=category.value;
    const rows=review.channels.filter(c=>{
      if(group!=="All"&&model.groupFor(c)!==group)return false;
      if(warnings.checked&&!model.flagsFor(c).length)return false;
      return [c.slot,c.name,c.rxMHz,c.txMHz,c.offsetMHz,c.txTone,c.rxTone,c.mode,c.power].join(" ").toLowerCase().includes(needle);
    });
    el("channel-matching").textContent=rows.length;
    for(const c of rows){
      const display=model.displayFor(c),flags=model.flagsFor(c),notes=model.informational(c);
      const item=add(list,"channel-result channel-result-compact","","details");
      const summary=add(item,"channel-result-summary","","summary");
      const identity=add(summary,"channel-summary-identity","","span");
      add(identity,"channel-result-title","#"+c.slot+"  "+c.name,"strong");
      add(identity,"channel-result-group",model.groupFor(c),"span");
      const right=add(summary,"channel-summary-right","","span");
      add(right,"channel-summary-rx",Number(c.rxMHz)>0?"RX "+c.rxMHz+" MHz":"RX invalid","span");
      const statusLabel=flags.length?"REVIEW":display.zeroTx?"TX ?":display.noTx?"TX unset":"TX/RX";
      add(right,"channel-summary-tag"+(flags.length?" channel-summary-warning":""),statusLabel,"span");
      const detail=add(item,"channel-result-details","","div");
      add(detail,"channel-result-value",display.rxLabel+" | "+display.txLabel,"div");
      add(detail,"channel-result-value",display.offsetLabel,"div");
      add(detail,"channel-result-value","TX tone: "+c.txTone+" | RX tone: "+c.rxTone,"div");
      add(detail,"channel-result-value","Mode: "+c.mode+" | "+display.powerLabel,"div");
      if(display.noTx)add(detail,"channel-result-rx-note","No configured TX frequency in the backup. Receive-only review.","div");
      if(display.zeroTx)add(detail,"channel-result-flags","Do not transmit: zero-value TX marker has not been verified as disabled.","div");
      for(const flag of flags)add(detail,"channel-result-flags","Review: "+flag,"div");
      for(const note of notes)add(detail,"channel-result-info","Note: "+note,"div");
      const use=add(detail,"","Use in Logbook (stored channel)","button");
      use.type="button";
      use.disabled=!(Number(c.rxMHz)>0&&Number.isFinite(Number(c.rxMHz)));
      use.addEventListener("click",()=>{
        if(editingId!==null){status("Finish editing the existing contact before autofill.",true);return;}
        const f=document.getElementById("contact").elements;
        const group=model.groupFor(c);
        const rx=Number(c.rxMHz),tx=Number(c.txMHz);
        const gmrs=group.startsWith("GMRS")&&((rx>=462.55&&rx<=462.725)||(rx>=467.55&&rx<=467.725));
        if(!gmrs&&group!=="Ham / Satellite RX"){status("This memory is not a verified logbook service channel.",true);return;}
        const label="#"+c.slot+" "+c.name;
        const metadata="Stored UV-5G memory "+label+" | "+display.rxLabel+" | "+display.txLabel+" | "+display.offsetLabel+" | TX tone: "+c.txTone+" | RX tone: "+c.rxTone+" | Mode: "+c.mode+" | Active A/B unknown; not live telemetry.";
        const manualNotes=f.notes.value.split("\n").filter(line=>!/^Stored UV-5G memory #\d+ .* \| Active A\/B unknown; not live telemetry\.$/.test(line)).join("\n");
        const combined=[manualNotes,metadata].filter(Boolean).join("\n");
        if(combined.length>2000){status("Notes too long to add channel details. Shorten notes and retry.",true);return;}
        setService(gmrs?"GMRS":"Amateur Radio");
        const option=new Option(label,label);
        const presets=document.getElementById("presets");
        if(!Array.from(presets.options).some(o=>o.value===label))presets.add(option);
        f.channel.value=label;
        f.frequency.value=c.rxMHz;
        f.operation.value=Number.isFinite(tx)&&tx>0&&Math.abs(tx-rx)>0.000001?"Repeater":"Simplex";
        f.mode.value=["FM","NFM"].includes(c.mode)?c.mode:"FM";
        const tone=/^(CTCSS|DCS)\s+(.+)$/.exec(c.txTone);
        f.tone_type.value=tone?tone[1]:"";
        f.tone.value=tone?tone[2].slice(0,12):"";
        toneState();
        f.notes.value=combined;
        document.querySelector('nav button[data-page="operate"]').click();
        f.callsign.focus();
      });
    }
    if(!rows.length)add(list,"channel-empty","No matching channels.","p");
  }
  function feedback(message,error=false){
    const n=el("channel-import-feedback");if(n){n.hidden=!message;n.textContent=String(message||"");n.style.borderColor=error?"#d88461":"#85c2a8";n.style.background=error?"#47201b":"#123728";}
  }
  function showImportError(msg){status(msg,true);feedback(msg,true);}
  function loadNativeSelectedBackup(filename){
    if(!root.HamLogAndroid || typeof root.HamLogAndroid.consumeImportedRadioBackup!=="function"){
      showImportError("Android import bridge unavailable. Reinstall the current Phase 3G test APK.");
      return "error: Android import bridge unavailable";
    }
    try{
      const raw=root.HamLogAndroid.consumeImportedRadioBackup();
      if(typeof raw!=="string"||!raw.length){
        showImportError("No file data was received from Android. Reopen the JSON backup.");
        return "error: No file data received";
      }
      if(loadBackupData(raw,filename)) return "ok";
      return "error: "+el("channel-status").textContent;
    }catch(e){
      const message="Android import failed: "+(e?.message||String(e));
      showImportError(message);return "error: "+message;
    }
  }
  function loadBackupData(input,filename="UV-5G backup"){
    try{
      const result=model.parseBackup(input);
      const raw=atob((typeof input==="string"?JSON.parse(input):input).rawBase64);
      const dump=[];
      for(let addr=0x0E20;addr<0x0F00;addr+=16){
        dump.push(addr.toString(16).toUpperCase().padStart(4,"0")+": "+Array.from(raw.slice(addr,addr+16),v=>v.charCodeAt(0).toString(16).toUpperCase().padStart(2,"0")).join(" "));
      }
      result.selection={a:raw.charCodeAt(0x0E76),b:raw.charCodeAt(0x0E77),dump,raw};
      review=result;
      el("channel-source").textContent=String(filename)+": "+result.bytes.toLocaleString()+" memory bytes validated. No data written.";
      el("channel-total").textContent=result.channels.length;
      el("channel-warning-count").textContent=result.channels.filter(c=>model.flagsFor(c).length).length;
      status("Loaded "+result.channels.length+" channel records (read only).");feedback("Loaded "+result.channels.length+" UV-5G channels from "+filename+". No radio memory changed.");
      render();
      if(root.HamLogDraftUI&&typeof root.HamLogDraftUI.setBackup==="function")root.HamLogDraftUI.setBackup(result,filename);
      return true;
    }catch(e){showImportError("Backup not loaded from "+filename+": "+(e&&e.message?e.message:String(e)));return false;}
  }
  el("channel-last-read").addEventListener("click",()=>{
    if(root.HamLogAndroid&&typeof root.HamLogAndroid.loadLatestRadioRead==="function"){
      status("Loading the most recent Advanced Read...");
      try{root.HamLogAndroid.loadLatestRadioRead();return;}
      catch(e){showImportError("Could not load last Advanced Read: "+e.message);return;}
    }
    showImportError("Last Advanced Read is available only inside the Android test app.");
  });
  el("channel-import").addEventListener("click",()=>{feedback("");status("Opening Android file picker. Choose your UV5G-main-memory JSON backup.");
    if(root.HamLogAndroid&&typeof root.HamLogAndroid.chooseRadioBackup==="function"){
      try{root.HamLogAndroid.chooseRadioBackup();return;}catch(e){showImportError("Android picker error: "+e.message);return;}
    }
    el("channel-file-fallback").click();
  });
  el("channel-file-fallback").addEventListener("change",e=>{
    const f=e.target.files&&e.target.files[0];if(!f)return;
    if(f.size>131072){showImportError("File too large (128 KiB limit).");return;}
    const reader=new FileReader();
    reader.onload=()=>loadBackupData(String(reader.result),f.name);
    reader.onerror=()=>showImportError("Unable to read selected file.");
    reader.readAsText(f,"UTF-8");e.target.value="";
  });
  for(const input of [search,category,warnings])input.addEventListener("input",render);
  render();
  root.HamLogChannelReviewUI=Object.freeze({loadBackupData,loadNativeSelectedBackup,showImportError});
})(window);
