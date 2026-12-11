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
    const needle=search.value.trim().toLowerCase(),group=category.value;
    const rows=review.channels.filter(c=>{
      if(group!=="All"&&model.groupFor(c)!==group)return false;
      if(warnings.checked&&!model.flagsFor(c).length)return false;
      return [c.slot,c.name,c.rxMHz,c.txMHz,c.offsetMHz,c.txTone,c.rxTone,c.mode,c.power].join(" ").toLowerCase().includes(needle);
    });
    el("channel-matching").textContent=rows.length;
    for(const c of rows){
      const item=add(list,"channel-result","","article"),head=add(item,"channel-result-header","","div");
      add(head,"channel-result-title","#"+c.slot+"  "+c.name,"strong");
      add(head,"channel-result-group",model.groupFor(c));
      add(item,"channel-result-value","RX "+c.rxMHz+" MHz  |  TX "+c.txMHz+(/^[0-9]/.test(c.txMHz)?" MHz":""),"div");
      add(item,"channel-result-value","Offset "+c.offsetMHz+"  |  TX tone "+c.txTone+"  |  RX tone "+c.rxTone,"div");
      add(item,"channel-result-value",c.mode+"  |  "+c.power+" power","div");
      for(const f of model.flagsFor(c))add(item,"channel-result-flags","Review: "+f,"div");
      for(const n of model.informational(c))add(item,"channel-result-info","Note: "+n,"div");
    }
    if(!rows.length)add(list,"channel-empty","No matching channels.","p");
  }
  function showImportError(msg){status(msg,true);}
  function loadBackupData(input,filename="UV-5G backup"){
    try{
      const result=model.parseBackup(input);
      review=result;
      el("channel-source").textContent=String(filename)+": "+result.bytes.toLocaleString()+" memory bytes validated. No data written.";
      el("channel-total").textContent=result.channels.length;
      el("channel-warning-count").textContent=result.channels.filter(c=>model.flagsFor(c).length).length;
      status("Loaded "+result.channels.length+" channel records (read only).");
      render();return true;
    }catch(e){showImportError("Backup not loaded: "+(e&&e.message?e.message:String(e)));return false;}
  }
  el("channel-last-read").addEventListener("click",()=>{
    if(root.HamLogAndroid&&typeof root.HamLogAndroid.loadLatestRadioRead==="function"){
      status("Loading the most recent Advanced Read...");
      try{root.HamLogAndroid.loadLatestRadioRead();return;}
      catch(e){showImportError("Could not load last Advanced Read: "+e.message);return;}
    }
    showImportError("Last Advanced Read is available only inside the Android test app.");
  });
  el("channel-import").addEventListener("click",()=>{status("Opening Android file picker. Choose your UV5G-main-memory JSON backup.");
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
  root.HamLogChannelReviewUI=Object.freeze({loadBackupData,showImportError});
})(window);
