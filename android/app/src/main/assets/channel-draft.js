"use strict";
/* Phase 3I: offline channel drafts. No raw memory encoding, USB, or radio writes. */
(function(root){
  const fields=["name","rxMHz","txMHz","rxTone","txTone","power","mode"];
  function select(c){return Object.fromEntries(fields.map(k=>[k,c[k]]));}
  function frequency(v){
    const s=String(v).trim();
    if(!/^\d{1,3}(?:\.\d{1,5})?$/.test(s))throw Error("Frequency must be decimal MHz with up to five places.");
    const n=Number(s);
    if(!Number.isFinite(n)||n<100||n>520)throw Error("Draft frequency must be 100–520 MHz. This is format validation, not a legal transmit check.");
    return n.toFixed(5);
  }
  function tone(v){
    const s=String(v).trim().toUpperCase().replace(/\s+/g," ");
    if(!s||s==="NONE")return "None";
    let m=/^CTCSS (\d{2,3}(?:\.\d)?)$/.exec(s);
    if(m){const n=Number(m[1]);if(n<67||n>254.1)throw Error("CTCSS must be in 67.0–254.1 Hz; verify exact supported value.");return "CTCSS "+n.toFixed(1);}
    m=/^DCS ([0-7]{3}) (N|R)$/.exec(s);
    if(m)return "DCS "+m[1]+" "+m[2];
    throw Error("Enter None, CTCSS 141.3, or DCS 306 N.");
  }
  function validate(original,input){
    if(!original||!input)throw Error("Select a channel first.");
    const after=select(original),name=String(input.name||"").trim().toUpperCase();
    if(!/^[A-Z0-9_-]{1,7}$/.test(name))throw Error("Name must be 1–7 letters, numbers, hyphens or underscores.");
    after.name=name;after.rxMHz=frequency(input.rxMHz);
    if(["Empty/disabled","0.00000"].includes(original.txMHz)){
      if(String(input.txMHz).trim()!==original.txMHz)throw Error("TX is protected for this memory. Cannot enable or change its transmit field.");
      after.txMHz=original.txMHz;
    }else after.txMHz=frequency(input.txMHz);
    after.rxTone=tone(input.rxTone);after.txTone=tone(input.txTone);
    if(!["High","Low"].includes(input.power))throw Error("Stored power must be High or Low.");
    if(!["FM","NFM"].includes(input.mode))throw Error("Mode must be FM or NFM.");
    after.power=input.power;after.mode=input.mode;
    return {slot:original.slot,before:select(original),after,changed:fields.filter(k=>original[k]!==after[k])};
  }
  function createSession(parsed,filename){
    if(!parsed||!Array.isArray(parsed.channels)||parsed.bytes!==6144)throw Error("A verified 6,144-byte radio backup is required.");
    const original=new Map(parsed.channels.map(c=>[c.slot,Object.freeze({...c})]));
    const drafts=new Map();
    function current(slot){const n=Number(slot);return drafts.get(n)?.after||select(original.get(n)||{});}
    function preview(slot,values){const o=original.get(Number(slot));if(!o)throw Error("Unknown slot.");return validate(o,values);}
    function apply(slot,values){const d=preview(slot,values);if(d.changed.length)drafts.set(d.slot,d);else drafts.delete(d.slot);return d;}
    function changes(){return Array.from(drafts.values()).sort((a,b)=>a.slot-b.slot);}
    function importPlan(value){
      if(drafts.size)throw Error("Existing pending drafts must be exported or discarded before importing another plan.");
      let plan;
      try{plan=typeof value==="string"?JSON.parse(value):value;}catch(e){throw Error("Selected file is not valid JSON.");}
      if(!plan||plan.format!=="8N HamLog UV5G OFFLINE draft plan v1"||plan.type!=="offline-channel-draft")
        throw Error("Not an 8N HamLog offline draft plan. Choose UV5G-OFFLINE-DRAFT-*.json.");
      if(plan.writeCompatible!==false||plan.rawMemoryIncluded!==false||Object.prototype.hasOwnProperty.call(plan,"rawBase64"))
        throw Error("Unsafe plan format: raw radio images and write-compatible plans are prohibited.");
      if(plan.sourceRawByteCount!==6144||plan.sourceChannelCount!==original.size)
        throw Error("Draft and loaded backup have different memory sizes/channel counts.");
      if(plan.sourceFileName!==String(filename||"UV5G backup"))
        throw Error("Draft was created from a different backup filename. Load the matching original backup first.");
      if(!Array.isArray(plan.changes)||plan.changes.length<1||plan.changes.length>original.size)
        throw Error("Draft must contain 1 to "+original.size+" channel changes.");
      const staged=new Map();
      for(const raw of plan.changes){
        if(!raw||!Number.isInteger(raw.slot)||staged.has(raw.slot))throw Error("Duplicate or invalid draft memory slot.");
        const o=original.get(raw.slot);
        if(!o||!raw.before||!raw.after||!Array.isArray(raw.changed))
          throw Error("Draft references missing or malformed channel #"+raw.slot);
        const originalFields=select(o);
        for(const k of fields){
          if(typeof raw.before[k]!=="string"||raw.before[k]!==originalFields[k])
            throw Error("Source channel #"+raw.slot+" differs from saved draft. No draft was imported.");
        }
        if(Object.keys(raw.before).length!==fields.length||Object.keys(raw.after).length!==fields.length)
          throw Error("Draft channel #"+raw.slot+" contains unknown or missing fields.");
        const valid=validate(o,raw.after);
        if(!valid.changed.length||valid.changed.length!==raw.changed.length||
           valid.changed.some((k,i)=>k!==raw.changed[i]))
          throw Error("Draft change list for #"+raw.slot+" does not match validated differences.");
        for(const k of fields){
          if(valid.after[k]!==raw.after[k])throw Error("Draft field "+k+" for #"+raw.slot+" is not normalized.");
        }
        staged.set(raw.slot,valid);
      }
      for(const [slot,change] of staged)drafts.set(slot,change);
      return {count:staged.size,slots:Array.from(staged.keys()).sort((a,b)=>a-b)};
    }
    return Object.freeze({
      original,current,preview,apply,changes,importPlan,
      revoke(slot){drafts.delete(Number(slot));},clear(){drafts.clear();},
      exportPlan(){return {
        format:"8N HamLog UV5G OFFLINE draft plan v1",
        type:"offline-channel-draft",
        createdUTC:new Date().toISOString(),sourceFileName:String(filename||"UV5G backup"),
        sourceRawByteCount:parsed.bytes,sourceChannelCount:parsed.channels.length,
        writeCompatible:false,rawMemoryIncluded:false,
        warning:"NOT A RADIO MEMORY IMAGE. This plan cannot be uploaded or written to a radio.",
        changes:changes()
      };}
    });
  }
  root.HamLogDraft=Object.freeze({fields,frequency,tone,validate,createSession});
})(window);