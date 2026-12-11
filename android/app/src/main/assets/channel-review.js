"use strict";
/* Phase 3G - read-only UV-5G backup model, no radio write or USB calls. */
(function(root){
  function groupFor(c){const n=String(c.name||"").toUpperCase();
    if(n.startsWith("NOAA"))return "Weather / Receive";
    if(n.startsWith("ISS")||n.startsWith("HAM"))return "Ham / Satellite RX";
    if(n.startsWith("GMRS"))return "GMRS Simplex";
    return "GMRS Repeaters";
  }
  function flagsFor(c){const a=[],g=groupFor(c);
    if(c.rxMHz==="Invalid"||!Number.isFinite(Number(c.rxMHz))||Number(c.rxMHz)<=0)a.push("Invalid receive frequency");
    if(c.txMHz==="0.00000")a.push("Zero-valued TX field: receive-only behavior not verified");
    if(g==="Ham / Satellite RX"&&c.txMHz!=="Empty/disabled")a.push("Expected disabled transmit field: inspect");
    if(g==="Weather / Receive"&&c.txMHz!=="Empty/disabled"&&c.txMHz!=="0.00000")a.push("Weather entry has a nonzero TX frequency: inspect");
    return a;
  }
  function informational(c){const a=[];
    if(groupFor(c)==="Weather / Receive"){
      const f=Number(c.rxMHz),standard=[162.4,162.425,162.45,162.475,162.5,162.525,162.55];
      if(Number.isFinite(f)&&f>0&&!standard.some(v=>Math.abs(f-v)<0.000001))a.push("Not one of seven standard US NOAA Weather Radio frequencies; verify intended use");
    }
    if(c.name==="GMRS10"&&c.txTone!=="None")a.push("Custom TX tone on simplex memory; verify intentional");
    return a;
  }
  function displayFor(c){
    const noTx=c.txMHz==="Empty/disabled";
    const zeroTx=c.txMHz==="0.00000";
    const rxOK=Number.isFinite(Number(c.rxMHz))&&Number(c.rxMHz)>0;
    const txOK=Number.isFinite(Number(c.txMHz))&&Number(c.txMHz)>0;
    const rxLabel=rxOK?"RX "+c.rxMHz+" MHz":"RX invalid — review required";
    const txLabel=noTx?"TX not configured in backup":zeroTx?"TX zero marker — status unverified":txOK?"TX "+c.txMHz+" MHz":"TX value invalid — review required";
    const offsetLabel=rxOK&&txOK?"Offset "+c.offsetMHz:"Offset N/A — no confirmed TX frequency";
    const powerLabel=noTx?"Stored power: "+c.power+" (not applicable to this RX memory)":zeroTx?"Stored power: "+c.power+" (TX behavior unverified)":c.power+" power";
    return {rxLabel,txLabel,offsetLabel,powerLabel,noTx,zeroTx};
  }
  function parseBackup(value){
    const d=typeof value==="string"?JSON.parse(value):value;
    if(d&&d.type==="8n-hamlog-mobile")throw Error("That is a HamLog contact export, not a radio-memory backup. Select UV5G-main-memory-*.json.");
    if(!d||d.format!=="HamLog UV5G main memory v1"||d.startAddress!==0||d.byteCount!==6144||!Array.isArray(d.channels))
      throw Error("Unexpected backup format; expected HamLog UV5G main memory v1, 6,144 bytes.");
    if(typeof d.rawBase64!=="string")throw Error("Raw memory image missing.");
    const raw=atob(d.rawBase64);if(raw.length!==6144)throw Error("Backup raw memory length mismatch.");
    const seen=new Set();
    const channels=d.channels.map(c=>{
      const slot=Number(c.slot);
      if(!Number.isInteger(slot)||slot<1||slot>128||seen.has(slot))throw Error("Invalid/repeated slot "+c.slot);
      seen.add(slot);
      for(const k of ["name","rxMHz","txMHz","offsetMHz","rxTone","txTone","power","mode"])if(typeof c[k]!=="string")throw Error("Malformed field "+k+" in slot "+slot);
      return {...c,slot};
    }).sort((a,b)=>a.slot-b.slot);
    return {channels,bytes:raw.length,format:d.format};
  }
  root.HamLogChannelReview=Object.freeze({groupFor,flagsFor,informational,displayFor,parseBackup});
})(window);
