package com.rose.rock.hamlog;
import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.hardware.usb.UsbManager;
import android.hardware.usb.UsbDevice;
import android.webkit.*;
import android.net.Uri;
import java.nio.charset.StandardCharsets;
import java.io.OutputStream;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import org.json.*;
public class MainActivity extends Activity {
 private WebView web; private String pending;
 private volatile boolean cwStop=true;
 private boolean cwRunning=false;
 private int cwGeneration=0;
 private void cwStatus(String message){web.evaluateJavascript("window.hamlogCwStatus&&window.hamlogCwStatus("+JSONObject.quote(message)+")",null);}
 private void startCw(int hz,int speed,int threshold){
 if(cwRunning){cwStatus("Previous receiver still stopping.");return;}
 if((hz!=0&&(hz<300||hz>1000))||speed<5||speed>40||threshold<5||threshold>90){cwStatus("Invalid receiver settings.");return;}
 if(checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)!=android.content.pm.PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{android.Manifest.permission.RECORD_AUDIO},92);cwStatus("Grant microphone permission, then press Start again.");return;}
 cwStop=false;cwRunning=true;final int generation=++cwGeneration;cwStatus("Listening");
 new Thread(()->{android.media.AudioRecord recorder=null;String outcome="Stopped";try{
 final int rate=8000,n=80;int min=android.media.AudioRecord.getMinBufferSize(rate,android.media.AudioFormat.CHANNEL_IN_MONO,android.media.AudioFormat.ENCODING_PCM_16BIT);
 if(min<=0)throw new Exception("Microphone format unavailable");
 recorder=new android.media.AudioRecord(android.media.MediaRecorder.AudioSource.MIC,rate,android.media.AudioFormat.CHANNEL_IN_MONO,android.media.AudioFormat.ENCODING_PCM_16BIT,Math.max(min,1600));
 if(recorder.getState()!=android.media.AudioRecord.STATE_INITIALIZED)throw new Exception("Microphone initialization failed");
 recorder.startRecording();short[] samples=new short[n];int filled=0;double coeff=2*Math.cos(2*Math.PI*hz/rate);int lockedHz=hz,scanCandidate=0,scanHits=0;int frames=0;StringBuilder batch=new StringBuilder();
 while(!cwStop){int got=recorder.read(samples,filled,n-filled);if(got<=0)throw new Exception("Microphone read failed");filled+=got;if(filled<n)continue;filled=0;if(hz==0&&lockedHz==0){double best=0,total=0;int peak=0;for(short sample:samples){double x=sample/32768.0;total+=x*x;}if(total>0.00000018){for(int f=300;f<=1000;f+=25){double c=2*Math.cos(2*Math.PI*f/rate),a=0,b=0;for(short sample:samples){double q=sample/32768.0+c*a-b;b=a;a=q;}double p=Math.max(0,a*a+b*b-c*a*b);if(p>best){best=p;peak=f;}}if(2*best/(n*total)>=threshold/100.0){if(Math.abs(peak-scanCandidate)<=50)scanHits++;else scanHits=1;scanCandidate=peak;if(scanHits>=2){lockedHz=peak;coeff=2*Math.cos(2*Math.PI*lockedHz/rate);final int detected=lockedHz;runOnUiThread(()->web.evaluateJavascript("window.hamlogCwTone&&window.hamlogCwTone("+detected+")",null));}}else scanHits=0;}}double q1=0,q2=0,energy=0;for(short sample:samples){double x=sample/32768.0;double q=x+coeff*q1-q2;q2=q1;q1=q;energy+=x*x;}double power=Math.max(0,q1*q1+q2*q2-coeff*q1*q2);double ratio=energy>0?Math.min(1,2*power/(n*energy)):0;double rms=Math.sqrt(energy/n);boolean tone=lockedHz!=0&&rms>0.0015&&ratio>=threshold/100.0;batch.append(tone?'1':'0');frames++;if(frames==10){final String bits=batch.toString();final int level=(int)Math.min(100,Math.round(rms*500));runOnUiThread(()->{if(!cwStop&&generation==cwGeneration)web.evaluateJavascript("window.hamlogCwFrames&&window.hamlogCwFrames("+JSONObject.quote(bits)+","+level+")",null);});batch.setLength(0);frames=0;}}
 }catch(Exception e){outcome="Receiver error: "+e.getMessage();}finally{if(recorder!=null){try{recorder.stop();}catch(Exception ignored){}recorder.release();}final String result=outcome;runOnUiThread(()->{cwRunning=false;cwStop=true;cwStatus(result);});}
 }).start();
 }
 
 private final java.util.concurrent.atomic.AtomicReference<String> pendingRadioImport = new java.util.concurrent.atomic.AtomicReference<>();
 private final java.util.concurrent.atomic.AtomicReference<String> pendingDraftImport = new java.util.concurrent.atomic.AtomicReference<>();
 private android.hardware.usb.UsbDeviceConnection connection;
 private UsbDevice activeDevice;
 private boolean identifying;
 private String channelBackup;

 private volatile boolean monitorStop;
 private boolean monitoring;
 private String monitorReport;
 private void startPassiveMonitor(){
 if(identifying||monitoring){notifyStatus("Radio operation already running.");return;}
 if(connection==null){notifyStatus("Connect PC-03 first.");return;}
 if(serialInterface==null)configureSerial();
 if(serialInterface==null)return;
 android.hardware.usb.UsbEndpoint endpoint=null;
 for(int i=0;i<serialInterface.getEndpointCount();i++){android.hardware.usb.UsbEndpoint e=serialInterface.getEndpoint(i);if(e.getType()==2&&e.getDirection()==128){endpoint=e;break;}}
 if(endpoint==null){notifyStatus("Missing receive endpoint.");return;}
 final android.hardware.usb.UsbEndpoint rx=endpoint;
 final android.hardware.usb.UsbDeviceConnection c=connection;
 monitorStop=false;monitoring=true;monitorReport=null;
 notifyStatus("Passive monitor running for up to 60 seconds; no radio commands sent.");
 new Thread(()->{
 JSONArray frames=new JSONArray();int count=0;String outcome="Completed";long start=android.os.SystemClock.elapsedRealtime();
 try{byte[] buf=new byte[rx.getMaxPacketSize()];
 while(!monitorStop&&android.os.SystemClock.elapsedRealtime()-start<60000&&count<16384){
 int n=c.bulkTransfer(rx,buf,buf.length,200);
 if(n<=2){Thread.sleep(10);continue;}
 StringBuilder hex=new StringBuilder();
 for(int i=2;i<n;i++){hex.append(String.format(java.util.Locale.US,"%02X ",buf[i]&255));count++;}
 JSONObject frame=new JSONObject();frame.put("elapsedMs",android.os.SystemClock.elapsedRealtime()-start);frame.put("utcMillis",System.currentTimeMillis());frame.put("hex",hex.toString().trim());frames.put(frame);
 final int total=count;final String line=frame.toString();
 runOnUiThread(()->web.evaluateJavascript("window.hamlogPassiveFrame("+JSONObject.quote(line)+","+total+")",null));
 }
 if(monitorStop)outcome="Stopped";else if(count>=16384)outcome="Capture limit reached";
 }catch(Exception e){outcome="Read interrupted: "+e.getMessage();}
 JSONObject report=new JSONObject();try{report.put("format","HamLog passive serial v1");report.put("baud",9600);report.put("payloadBytes",count);report.put("frames",frames);report.put("outcome",outcome);}catch(JSONException ignored){}
 final String saved=report.toString();final String status=outcome+": "+count+" serial payload bytes. Silence does not prove telemetry is unsupported.";
 runOnUiThread(()->{monitoring=false;monitorReport=saved;notifyStatus(status);web.evaluateJavascript("window.hamlogPassiveDone("+JSONObject.quote(status)+")",null);});
 }).start();
 }
 private void identifyRadio(boolean readBlock, boolean fullRead, boolean advanced){
 identifyRadio(readBlock,fullRead,advanced,false);
 }
 private void identifyRadio(boolean readBlock, boolean fullRead, boolean advanced, boolean auxiliary){
 if(identifying||monitoring){notifyStatus("Radio operation already running; wait for result.");return;}
 if(readBlock && connection==null){
 UsbManager m=(UsbManager)getSystemService(USB_SERVICE);
 for(UsbDevice d:m.getDeviceList().values()){
 if(d.getVendorId()==0x0403 && d.getProductId()==0x6015){
 if(!m.hasPermission(d)){notifyStatus("USB permission required. Press Connect PC-03 and grant access.");return;}
 openCable(d);break;
 }}
 }
 if(connection==null){notifyStatus("USB connection missing. Connect PC-03 first.");return;}
 if(readBlock && serialInterface==null){configureSerial();if(serialInterface==null)return;}
 if(serialInterface==null){notifyStatus("FTDI interface not configured. Press Configure FTDI.");return;}
 final android.hardware.usb.UsbDeviceConnection c=connection;
 android.hardware.usb.UsbEndpoint in=null,out=null;
 for(int i=0;i<serialInterface.getEndpointCount();i++){android.hardware.usb.UsbEndpoint e=serialInterface.getEndpoint(i);if(e.getType()==2){if(e.getDirection()==128)in=e;else out=e;}}
 if(in==null||out==null){notifyStatus("Serial endpoints missing.");return;}
 final android.hardware.usb.UsbEndpoint rx=in,tx=out;
 identifying=true;notifyStatus("Identifying UV-5G...");
 new Thread(()->{String result;try{
 java.util.ArrayDeque<Integer> queue=new java.util.ArrayDeque<>();
 // UV-5G identification sequence documented in CHIRP uv5r.py.
 byte[] magic={0x50,(byte)0xbb,(byte)0xff,0x20,0x12,0x06,0x25};
 for(byte b:magic){sendByte(c,tx,b);Thread.sleep(10);}
 if(readByte(c,rx,queue)!=6)throw new java.io.IOException("No initial ACK");
 sendByte(c,tx,(byte)2);
 java.io.ByteArrayOutputStream id=new java.io.ByteArrayOutputStream();
 for(int i=0;i<12;i++){int b=readByte(c,rx,queue);id.write(b);if(b==221)break;}
 byte[] data=id.toByteArray();
 if((data.length!=8&&data.length!=12)||(data[0]&255)!=170||(data[data.length-1]&255)!=221)throw new java.io.IOException("Unexpected identification frame");
 sendByte(c,tx,(byte)6);if(readByte(c,rx,queue)!=6)throw new java.io.IOException("No final ACK");
 StringBuilder hex=new StringBuilder();for(byte b:data)hex.append(String.format(java.util.Locale.US,"%02X ",b&255));
 if(readBlock){
 if(auxiliary){
 // Prime the existing read session with the verified first block, then use
 // CHIRP's legacy 64-byte auxiliary read layout. Abort on any mismatch.
 java.io.ByteArrayOutputStream aux=new java.io.ByteArrayOutputStream();
 int[] addresses={0,0x1EC0,0x1F00,0x1F40,0x1F80,0x1FC0};
 for(int addr:addresses){
 byte[] request={0x53,(byte)(addr>>8),(byte)addr,0x40};
 if(c.bulkTransfer(tx,request,request.length,1000)!=request.length)throw new java.io.IOException("Aux read request failed at "+addr);
 if(addr!=0&&readByte(c,rx,queue)!=6)throw new java.io.IOException("Missing auxiliary ACK at "+addr);
 int cmd=readByte(c,rx,queue),hi=readByte(c,rx,queue),lo=readByte(c,rx,queue),len=readByte(c,rx,queue);
 if(cmd!=0x58||((hi<<8)|lo)!=addr||len!=64)throw new java.io.IOException("Invalid auxiliary header at "+addr);
 for(int i=0;i<64;i++){int v=readByte(c,rx,queue);if(addr!=0)aux.write(v);}
 sendByte(c,tx,(byte)6);Thread.sleep(50);
 }
 final String payload=android.util.Base64.encodeToString(aux.toByteArray(),android.util.Base64.NO_WRAP);
 runOnUiThread(()->web.evaluateJavascript("window.hamlogAuxCapture("+JSONObject.quote(payload)+")",null));
 result="Auxiliary read PASS: 320 bytes. Power-cycle radio. No memory writes.";
 }else{
 int total=advanced?6144:fullRead?2048:64;
 java.io.ByteArrayOutputStream memory=new java.io.ByteArrayOutputStream();
 for(int addr=0;addr<total;addr+=64){
 byte[] request={0x53,(byte)(addr>>8),(byte)addr,0x40};
 if(c.bulkTransfer(tx,request,request.length,1000)!=request.length)throw new java.io.IOException("Read request failed at "+addr);
 if(addr!=0 && readByte(c,rx,queue)!=6)throw new java.io.IOException("Missing block ACK at "+addr);
 int cmd=readByte(c,rx,queue),hi=readByte(c,rx,queue),lo=readByte(c,rx,queue),len=readByte(c,rx,queue);
 if(cmd!=0x58||((hi<<8)|lo)!=addr||len!=64)throw new java.io.IOException("Invalid memory block header at "+addr);
 for(int i=0;i<64;i++)memory.write(readByte(c,rx,queue));
 sendByte(c,tx,(byte)6);Thread.sleep(50);
 final int done=memory.size();runOnUiThread(()->notifyStatus("Reading channel memory: "+done+"/"+total+" bytes"));
 }
 byte[] bytes=memory.toByteArray();
 StringBuilder block=new StringBuilder();
 if(advanced){
 JSONArray rows=new JSONArray();
 for(int slot=0;slot<128;slot++){
 int off=slot*16; if((bytes[off]&255)==255)continue;
 String rxFreq=decodeFrequency(bytes,off),txFreq=decodeFrequency(bytes,off+4);
 StringBuilder name=new StringBuilder();for(int j=0;j<7;j++){int v=bytes[0x1000+off+j]&255;name.append(v>=32&&v<=126?(char)v:' ');}
 int power=bytes[off+14]&3;String level=power==0?"High":power==1?"Low":"Unknown ("+power+")";
 String mode=(bytes[off+15]&0x40)!=0?"FM":"NFM";
 String offset="N/A";try{offset=String.format(java.util.Locale.US,"%+.5f",Double.parseDouble(txFreq)-Double.parseDouble(rxFreq));}catch(NumberFormatException ignored){}
 JSONObject row=new JSONObject();row.put("slot",slot);row.put("name",name.toString().trim());row.put("rxMHz",rxFreq);row.put("txMHz",txFreq);row.put("offsetMHz",offset);row.put("rxTone",decodeTone(bytes,off+8));row.put("txTone",decodeTone(bytes,off+10));row.put("power",level);row.put("mode",mode);rows.put(row);
 }
 JSONObject backup=new JSONObject();backup.put("format","HamLog UV5G main memory v1");backup.put("startAddress",0);backup.put("byteCount",bytes.length);backup.put("rawBase64",android.util.Base64.encodeToString(bytes,android.util.Base64.NO_WRAP));backup.put("channels",rows);
 final String saved=backup.toString();final String table=rows.toString();
 runOnUiThread(()->{channelBackup=saved;web.evaluateJavascript("showRadioChannels("+table+")",null);web.evaluateJavascript("window.HamLogChannelReviewUI && window.HamLogChannelReviewUI.loadBackupData("+JSONObject.quote(saved)+","+JSONObject.quote("Current UV-5G read")+")",null);});
 block.append("Decoded "+rows.length()+" occupied slots. Main memory backup ready.");
 }else if(fullRead){for(int slot=0;slot<128;slot++){int off=slot*16;block.append(String.format(java.util.Locale.US,"%03d  RX %s  TX %s%n",slot,decodeFrequency(bytes,off),decodeFrequency(bytes,off+4)));}}
 else for(byte b:bytes)block.append(String.format(java.util.Locale.US,"%02X ",b&255));
 final String dump=block.toString();
 runOnUiThread(()->web.evaluateJavascript("document.getElementById('readBlockResult').textContent="+JSONObject.quote(dump),null));
 result="Read PASS: "+total+" bytes. Power-cycle radio. No memory writes.";
 } }else result="UV-5G handshake accepted: "+hex+" Power-cycle radio before normal use. No memory writes.";
 }catch(Exception e){result="Identification failed: "+e.getMessage()+". Power-cycle radio before retry.";}
 final String msg=result;runOnUiThread(()->{identifying=false;closeCable();notifyStatus(msg);});
 }).start();
 }
 private void sendByte(android.hardware.usb.UsbDeviceConnection c,android.hardware.usb.UsbEndpoint ep,byte b)throws java.io.IOException{if(c.bulkTransfer(ep,new byte[]{b},1,1000)!=1)throw new java.io.IOException("Serial send failed");}
 private int readByte(android.hardware.usb.UsbDeviceConnection c,android.hardware.usb.UsbEndpoint ep,java.util.ArrayDeque<Integer> q)throws java.io.IOException{long end=android.os.SystemClock.elapsedRealtime()+1500;byte[] buf=new byte[ep.getMaxPacketSize()];while(q.isEmpty()&&android.os.SystemClock.elapsedRealtime()<end){int n=c.bulkTransfer(ep,buf,buf.length,200);for(int i=2;i<n;i++)q.add(buf[i]&255);}if(q.isEmpty())throw new java.io.IOException("Serial response timeout");return q.remove();}

 private android.hardware.usb.UsbInterface serialInterface;
 private void releaseSerial(){if(connection!=null && serialInterface!=null)connection.releaseInterface(serialInterface);serialInterface=null;}
 private void configureSerial(){if(identifying||monitoring)return;if(connection==null || activeDevice==null){notifyStatus("Connect PC-03 first.");return;}releaseSerial();for(int n=0;n<activeDevice.getInterfaceCount();n++){android.hardware.usb.UsbInterface f=activeDevice.getInterface(n);boolean in=false,out=false;for(int e=0;e<f.getEndpointCount();e++){android.hardware.usb.UsbEndpoint ep=f.getEndpoint(e);if(ep.getType()==android.hardware.usb.UsbConstants.USB_ENDPOINT_XFER_BULK){if(ep.getDirection()==128)in=true;else out=true;}}if(in&&out){serialInterface=f;break;}}if(serialInterface==null || !connection.claimInterface(serialInterface,true)){serialInterface=null;notifyStatus("FTDI interface claim failed.");return;}int index=serialInterface.getId()+1;int reset=connection.controlTransfer(0x40,0,0,index,null,0,1000);int baud=connection.controlTransfer(0x40,3,0x4138,index,null,0,1000);int data=connection.controlTransfer(0x40,4,8,index,null,0,1000);int flow=connection.controlTransfer(0x40,2,0,index,null,0,1000);if(reset<0||baud<0||data<0||flow<0){releaseSerial();notifyStatus("FTDI configuration failed: "+reset+"/"+baud+"/"+data+"/"+flow);return;}notifyStatus("FTDI interface configured: 9600 8N1, no flow control. No radio bytes sent.");}

 private final String permissionAction = "com.rose.rock.hamlog.USB_PERMISSION";
 private final android.content.BroadcastReceiver receiver = new android.content.BroadcastReceiver(){ public void onReceive(android.content.Context c, Intent i){ if(permissionAction.equals(i.getAction())) { UsbDevice d=i.getParcelableExtra(UsbManager.EXTRA_DEVICE); if(d!=null && i.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED,false)) openCable(d); else notifyStatus("USB permission denied."); } else if(UsbManager.ACTION_USB_DEVICE_DETACHED.equals(i.getAction())) closeCable(); }};
 private void closeCable(){monitorStop=true;releaseSerial();activeDevice=null;if(connection!=null){connection.close();connection=null;} notifyStatus("USB disconnected.");}
 private void openCable(UsbDevice d){if(monitoring||identifying)return;releaseSerial();activeDevice=d;if(connection!=null)connection.close(); connection=((UsbManager)getSystemService(USB_SERVICE)).openDevice(d);notifyStatus(connection!=null?"USB access granted; device opened. No radio commands sent.":"USB open failed.");}
 @Override protected void onDestroy(){cwStop=true;monitorStop=true;stopPosition();positionHandler.removeCallbacksAndMessages(null);releaseSerial();if(connection!=null)connection.close();unregisterReceiver(receiver);super.onDestroy();}
 @Override public void onCreate(Bundle b){super.onCreate(b); android.content.IntentFilter filter=new android.content.IntentFilter(permissionAction);filter.addAction(UsbManager.ACTION_USB_DEVICE_DETACHED);if(android.os.Build.VERSION.SDK_INT>=33)registerReceiver(receiver,filter,android.content.Context.RECEIVER_NOT_EXPORTED);else registerReceiver(receiver,filter); web=new WebView(this); setContentView(web); web.getSettings().setJavaScriptEnabled(true); web.getSettings().setDomStorageEnabled(true); web.getSettings().setAllowFileAccess(true); web.getSettings().setAllowContentAccess(false); web.getSettings().setAllowFileAccessFromFileURLs(false); web.getSettings().setAllowUniversalAccessFromFileURLs(false); web.setWebViewClient(new WebViewClient(){ @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r){return !r.getUrl().toString().startsWith("file:///android_asset/");}}); web.addJavascriptInterface(new Bridge(),"HamLogAndroid"); web.loadUrl("file:///android_asset/index.html"); }
 private String decodeFrequency(byte[] b,int off){long value=0;for(int i=3;i>=0;i--){int v=b[off+i]&255;if((v>>4)>9||(v&15)>9)return i==3&&v==255?"Empty/disabled":"Invalid";value=value*100+(v>>4)*10+(v&15);}return String.format(java.util.Locale.US,"%.5f",value/100000.0);}
 private String decodeTone(byte[] b,int off){int v=(b[off]&255)|((b[off+1]&255)<<8);if(v==0||v==65535)return "None";if(v>=600)return String.format(java.util.Locale.US,"CTCSS %.1f",v/10.0);int[] codes={23,25,26,31,32,36,43,47,51,53,54,65,71,72,73,74,114,115,116,122,125,131,132,134,143,145,152,155,156,162,165,172,174,205,212,223,225,226,243,244,245,246,251,252,255,261,263,265,266,271,274,306,311,315,325,331,332,343,346,351,356,364,365,371,411,412,413,423,431,432,445,446,452,454,455,462,464,465,466,503,506,516,523,526,532,546,565,606,612,624,627,631,632,645,654,662,664,703,712,723,731,732,734,743,754};int i=v>=106?v-106:v-1;return i>=0&&i<codes.length?String.format(java.util.Locale.US,"DCS %03d %s",codes[i],v>=106?"R":"N"):"Unknown ("+v+")";}

 private android.location.LocationListener positionListener;
 private final android.os.Handler positionHandler=new android.os.Handler(android.os.Looper.getMainLooper());
 private void stopPosition(){if(positionListener!=null){((android.location.LocationManager)getSystemService(LOCATION_SERVICE)).removeUpdates(positionListener);positionListener=null;}}
 private boolean weatherPosition=false;
 private void capturePosition(){
 if(checkSelfPermission(android.Manifest.permission.ACCESS_FINE_LOCATION)!=android.content.pm.PackageManager.PERMISSION_GRANTED && checkSelfPermission(android.Manifest.permission.ACCESS_COARSE_LOCATION)!=android.content.pm.PackageManager.PERMISSION_GRANTED){
 requestPermissions(new String[]{android.Manifest.permission.ACCESS_FINE_LOCATION,android.Manifest.permission.ACCESS_COARSE_LOCATION},71);return;}
 stopPosition();
 android.location.LocationManager lm=(android.location.LocationManager)getSystemService(LOCATION_SERVICE);
 try{
 boolean fine=checkSelfPermission(android.Manifest.permission.ACCESS_FINE_LOCATION)==android.content.pm.PackageManager.PERMISSION_GRANTED;
 java.util.ArrayList<String> providers=new java.util.ArrayList<>();
 if(fine&&lm.isProviderEnabled(android.location.LocationManager.GPS_PROVIDER))providers.add(android.location.LocationManager.GPS_PROVIDER);
 if(lm.isProviderEnabled(android.location.LocationManager.NETWORK_PROVIDER))providers.add(android.location.LocationManager.NETWORK_PROVIDER);
 if(providers.isEmpty()){notifyStatus("Enable device location or enter coordinates manually.");return;}
 positionListener=new android.location.LocationListener(){
 public void onLocationChanged(android.location.Location l){if(positionListener!=this)return;stopPosition();try{JSONObject j=new JSONObject();j.put("lat",l.getLatitude());j.put("lon",l.getLongitude());j.put("accuracy",l.getAccuracy());j.put("time",l.getTime());j.put("source",l.getProvider());web.evaluateJavascript((weatherPosition?"window.receiveWeatherPosition(":"window.receiveHamLogPosition(")+j.toString()+")",null);}catch(JSONException e){notifyStatus("Position unavailable.");}}
 public void onProviderEnabled(String p){}
 public void onProviderDisabled(String p){}
 public void onStatusChanged(String p,int s,Bundle b){}
 };
 final android.location.LocationListener request=positionListener;
 android.location.Location cached=null;
 for(String provider:providers){try{android.location.Location l=lm.getLastKnownLocation(provider);if(l!=null&&System.currentTimeMillis()-l.getTime()>=0&&System.currentTimeMillis()-l.getTime()<120000&&(cached==null||l.getTime()>cached.getTime()))cached=l;}catch(Exception ignored){}}
 if(cached!=null){request.onLocationChanged(cached);return;}
 int registered=0;
 for(String provider:providers){try{lm.requestLocationUpdates(provider,0,0,request,android.os.Looper.getMainLooper());registered++;}catch(Exception ignored){}}
 if(registered==0){stopPosition();notifyStatus("No location provider available; enter coordinates manually.");return;}
 notifyStatus("Waiting for location fix...");
 positionHandler.postDelayed(()->{if(positionListener==request){stopPosition();notifyStatus("Location timed out; try outdoors or enter coordinates manually.");}},60000);
 }catch(Exception e){stopPosition();notifyStatus("Location unavailable: "+e.getMessage());}
 }
 @Override public void onRequestPermissionsResult(int r,String[] p,int[] g){super.onRequestPermissionsResult(r,p,g);if(r==71){if(checkSelfPermission(android.Manifest.permission.ACCESS_FINE_LOCATION)==android.content.pm.PackageManager.PERMISSION_GRANTED||checkSelfPermission(android.Manifest.permission.ACCESS_COARSE_LOCATION)==android.content.pm.PackageManager.PERMISSION_GRANTED)capturePosition();else notifyStatus("Location permission denied.");}}
 @Override protected void onStop(){cwStop=true;monitorStop=true;stopPosition();super.onStop();}
 public class Bridge {
 @JavascriptInterface public void voiceToCw(){runOnUiThread(()->{
 cwStop=true;
 Intent intent=new Intent(android.speech.RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
 intent.putExtra(android.speech.RecognizerIntent.EXTRA_LANGUAGE_MODEL,android.speech.RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
 intent.putExtra(android.speech.RecognizerIntent.EXTRA_LANGUAGE,"en-US");
 intent.putExtra(android.speech.RecognizerIntent.EXTRA_PROMPT,"Speak your Morse message");
 intent.putExtra(android.speech.RecognizerIntent.EXTRA_PREFER_OFFLINE,true);
 intent.putExtra(android.speech.RecognizerIntent.EXTRA_MAX_RESULTS,1);
 try{startActivityForResult(intent,93);}catch(Exception e){web.evaluateJavascript("window.hamlogCwVoice('', 'Speech recognition unavailable on this device.')",null);}
 });}
 
 @JavascriptInterface public void startCwReceiver(int hz,int speed,int threshold){runOnUiThread(()->startCw(hz,speed,threshold));}
 @JavascriptInterface public void stopCwReceiver(){cwStop=true;}

 @JavascriptInterface public void startPassive(){runOnUiThread(()->startPassiveMonitor());}
 @JavascriptInterface public void stopPassive(){monitorStop=true;}
 @JavascriptInterface public void exportPassive(){runOnUiThread(()->{if(monitoring||monitorReport==null){notifyStatus("Stop or complete a capture first.");return;}saveExport("UV5G-passive-"+System.currentTimeMillis()+".json",monitorReport);});}

 @JavascriptInterface public void fetchLocalForecast(double lat,double lon,String token){
 if(!Double.isFinite(lat)||!Double.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180||!token.matches("[0-9]{1,20}"))return;
 new Thread(()->{String result="";try{
 JSONObject point=new JSONObject(readNws("https://api.weather.gov/points/"+lat+","+lon));
 String url=point.getJSONObject("properties").getString("forecast");
 if(!url.matches("https://api\\.weather\\.gov/gridpoints/[A-Z]{3}/[0-9]+,[0-9]+/forecast"))throw new java.io.IOException("Unexpected forecast URL");
 result=readNws(url);
 }catch(Exception ignored){}final String payload=result;runOnUiThread(()->web.evaluateJavascript("window.receiveLocalForecast("+JSONObject.quote(token)+","+JSONObject.quote(payload)+")",null));}).start();
 }
 private String readNws(String url)throws Exception{
 java.net.HttpURLConnection c=(java.net.HttpURLConnection)new java.net.URL(url).openConnection();
 c.setInstanceFollowRedirects(false);c.setConnectTimeout(15000);c.setReadTimeout(15000);c.setRequestProperty("User-Agent","8N-HamLog (https://github.com/pmaylox/HamLog)");c.setRequestProperty("Accept","application/geo+json");
 try{if(c.getResponseCode()!=200)throw new java.io.IOException("NWS request failed");try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){if(out.size()+n>2000000)throw new java.io.IOException("Response too large");out.write(b,0,n);}return out.toString("UTF-8");}}finally{c.disconnect();}
 }
 @JavascriptInterface public void fetchPointAlerts(double lat,double lon,String token){
 if(!Double.isFinite(lat)||!Double.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180||!token.matches("[0-9]{1,20}"))return;
 new Thread(()->{String result="";try{
 java.net.HttpURLConnection c=(java.net.HttpURLConnection)new java.net.URL("https://api.weather.gov/alerts/active?point="+lat+","+lon).openConnection();
 c.setInstanceFollowRedirects(false);c.setConnectTimeout(15000);c.setReadTimeout(15000);c.setRequestProperty("User-Agent","8N-HamLog (https://github.com/pmaylox/HamLog)");c.setRequestProperty("Accept","application/geo+json");
 try{if(c.getResponseCode()!=200)throw new java.io.IOException();try(java.io.InputStream in=c.getInputStream();java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){if(out.size()+n>2000000)throw new java.io.IOException();out.write(b,0,n);}result=out.toString("UTF-8");}}finally{c.disconnect();}
 }catch(Exception ignored){}final String payload=result;runOnUiThread(()->web.evaluateJavascript("window.receivePointAlerts("+org.json.JSONObject.quote(token)+","+org.json.JSONObject.quote(payload)+")",null));}).start();
 }

 @JavascriptInterface public void fetchRadarFrame(String url,String token){
 if(!token.matches("[0-9]{1,20}")||!url.startsWith("https://mapservices.weather.noaa.gov/eventdriven/rest/services/radar/radar_base_reflectivity/MapServer/export?")||url.length()>2048)return;
 new Thread(()->{String result="";try{
 java.net.HttpURLConnection c=(java.net.HttpURLConnection)new java.net.URL(url).openConnection();c.setInstanceFollowRedirects(false);c.setConnectTimeout(15000);c.setReadTimeout(15000);
 try{if(c.getResponseCode()!=200)throw new java.io.IOException();try(java.io.InputStream in=c.getInputStream();java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){if(out.size()+n>4000000)throw new java.io.IOException();out.write(b,0,n);}byte[] data=out.toByteArray();if(data.length<8||data[0]!=(byte)137||data[1]!=80||data[2]!=78||data[3]!=71)throw new java.io.IOException();result="data:image/png;base64,"+android.util.Base64.encodeToString(data,android.util.Base64.NO_WRAP);}}finally{c.disconnect();}
 }catch(Exception ignored){} final String payload=result;runOnUiThread(()->web.evaluateJavascript("window.receiveRadarFrame("+org.json.JSONObject.quote(token)+","+org.json.JSONObject.quote(payload)+")",null));}).start();
 }

 @JavascriptInterface public void captureWeatherPosition(){runOnUiThread(()->{weatherPosition=true;MainActivity.this.capturePosition();});}
 @JavascriptInterface public void openLocalWeather(double lat,double lon){runOnUiThread(()->{if(!Double.isFinite(lat)||!Double.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return;try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("https://forecast.weather.gov/MapClick.php?lat="+lat+"&lon="+lon)));}catch(Exception e){notifyStatus("Unable to open local NWS forecast.");}});}

 @JavascriptInterface public void openNws(String page){runOnUiThread(()->{String url;switch(page){case "radar":url="https://radar.weather.gov/";break;case "alerts":url="https://www.weather.gov/";break;case "forecast":url="https://www.weather.gov/forecastmaps";break;default:return;}try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}catch(Exception e){notifyStatus("Unable to open NWS browser.");}});}

 @JavascriptInterface public void capturePosition(){runOnUiThread(()->{weatherPosition=false;MainActivity.this.capturePosition();});}
 @JavascriptInterface public void readAuxiliary(){runOnUiThread(()->identifyRadio(true,false,false,true));}
 @JavascriptInterface public void readAdvanced(){runOnUiThread(()->identifyRadio(true,true,true));}
 @JavascriptInterface public void exportRadioBackup(){runOnUiThread(()->{if(channelBackup==null){notifyStatus("Read advanced memory first.");return;}saveExport("UV5G-main-memory-"+System.currentTimeMillis()+".json",channelBackup);});}
 @JavascriptInterface public void readChannelMemory(){runOnUiThread(()->identifyRadio(true,true,false));}
 @JavascriptInterface public void readFirstBlock(){runOnUiThread(()->identifyRadio(true,false,false));}
 @JavascriptInterface public void identifyUV5G(){runOnUiThread(()->identifyRadio(false,false,false));}
 @JavascriptInterface public void configureSerialPort(){runOnUiThread(()->configureSerial());}
 @JavascriptInterface public void connectCable(){runOnUiThread(()->{if(identifying||monitoring)return;UsbManager m=(UsbManager)getSystemService(USB_SERVICE);for(UsbDevice d:m.getDeviceList().values()){if(d.getVendorId()==0x0403 && d.getProductId()==0x6015){if(m.hasPermission(d))openCable(d);else {Intent i=new Intent(permissionAction).setPackage(getPackageName());m.requestPermission(d,android.app.PendingIntent.getBroadcast(MainActivity.this,0,i,android.app.PendingIntent.FLAG_IMMUTABLE));}return;}}notifyStatus("PC-03 cable not found.");});}
 @JavascriptInterface public void disconnectCable(){runOnUiThread(()->{if(!identifying)closeCable();});}

 @JavascriptInterface public String usbDevices(){JSONArray a=new JSONArray(); UsbManager m=(UsbManager)getSystemService(USB_SERVICE); for(UsbDevice d:m.getDeviceList().values()){JSONObject j=new JSONObject();try{j.put("vendor",d.getVendorId());j.put("product",d.getProductId());j.put("permission",m.hasPermission(d));a.put(j);}catch(JSONException ignored){}}return a.toString();}
 @JavascriptInterface public void chooseRadioBackup(){runOnUiThread(()->{
   try {
     Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);
     i.setType("*/*"); // Some cloud providers mislabel JSON as text/plain or octet-stream.
     i.addCategory(Intent.CATEGORY_OPENABLE);
     i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
     startActivityForResult(i,43);
     notifyStatus("Choose UV5G-main-memory-*.json in Drive or Downloads. File content will be validated.");
   }catch(Exception e){
     web.evaluateJavascript("window.HamLogChannelReviewUI.showImportError("+JSONObject.quote("Unable to open Android file picker: "+e.getMessage())+")",null);
   }
 });}
 @JavascriptInterface public void loadLatestRadioRead(){runOnUiThread(()->{
   if(channelBackup==null){web.evaluateJavascript("window.HamLogChannelReviewUI.showImportError("+JSONObject.quote("No completed Advanced Read in this app session. Import a backup or run Read Advanced.")+")",null);return;}
   web.evaluateJavascript("window.HamLogChannelReviewUI.loadBackupData("+JSONObject.quote(channelBackup)+","+JSONObject.quote("Last Advanced Read")+")",null);
 });}
 @JavascriptInterface public String consumeImportedRadioBackup(){return pendingRadioImport.getAndSet(null);}
 @JavascriptInterface public String consumeImportedDraftPlan(){return pendingDraftImport.getAndSet(null);}
 @JavascriptInterface public void chooseDraftPlan(){runOnUiThread(()->{
   try{
     Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);
     i.setType("*/*"); // Google Drive may label JSON as text/plain.
     i.addCategory(Intent.CATEGORY_OPENABLE);
     i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
     startActivityForResult(i,44);
     notifyStatus("Select UV5G-OFFLINE-DRAFT.json from Phase 3I draft folder.");
   }catch(Exception e){
     web.evaluateJavascript("window.HamLogDraftUI.showNativeDraftError("+JSONObject.quote("Could not open draft picker: "+e.getMessage())+")",null);
   }
 });}
 @JavascriptInterface public void chooseLogTransfer(){runOnUiThread(()->{try{Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.setType("*/*");i.addCategory(Intent.CATEGORY_OPENABLE);i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);startActivityForResult(i,45);}catch(Exception e){notifyStatus("Unable to open file picker.");}});}
 @JavascriptInterface public String listMobileExports(){JSONArray rows=new JSONArray();if(android.os.Build.VERSION.SDK_INT<29)return rows.toString();try(android.database.Cursor cur=getContentResolver().query(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI,new String[]{"_id","_display_name","date_added"},"relative_path=? AND mime_type=?",new String[]{"Download/HamLog/Mobile Exports/","application/json"},"date_added DESC")){if(cur!=null)while(cur.moveToNext()){JSONObject row=new JSONObject();row.put("id",cur.getLong(0));row.put("name",cur.getString(1));rows.put(row);}}catch(Exception e){return "[]";}return rows.toString();}
 @JavascriptInterface public void retrieveMobileExport(long id){runOnUiThread(()->{try{Uri uri=android.content.ContentUris.withAppendedId(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI,id);try(android.database.Cursor cur=getContentResolver().query(uri,new String[]{"relative_path","mime_type"},null,null,null)){if(cur==null||!cur.moveToFirst()||!"Download/HamLog/Mobile Exports/".equals(cur.getString(0))||!"application/json".equals(cur.getString(1)))throw new Exception("Not a Mobile Export");}try(InputStream in=getContentResolver().openInputStream(uri);ByteArrayOutputStream out=new ByteArrayOutputStream()){if(in==null)throw new Exception("File unavailable");byte[] b=new byte[8192];int n,total=0;while((n=in.read(b))!=-1){total+=n;if(total>5*1024*1024)throw new Exception("File too large");out.write(b,0,n);}web.evaluateJavascript("window.receiveLogTransfer("+JSONObject.quote(new String(out.toByteArray(),StandardCharsets.UTF_8))+")",null);}}catch(Exception e){notifyStatus("Unable to retrieve export: "+e.getMessage());}});}
 @JavascriptInterface public void saveLocalLog(String name,String data){runOnUiThread(()->{if(android.os.Build.VERSION.SDK_INT<29){saveExport(name,data);return;}Uri uri=null;try{android.content.ContentValues v=new android.content.ContentValues();v.put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME,name);v.put(android.provider.MediaStore.MediaColumns.MIME_TYPE,"application/json");v.put(android.provider.MediaStore.MediaColumns.RELATIVE_PATH,"Download/HamLog/Mobile Exports");v.put(android.provider.MediaStore.MediaColumns.IS_PENDING,1);uri=getContentResolver().insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI,v);if(uri==null)throw new Exception("Cannot create file");try(OutputStream out=getContentResolver().openOutputStream(uri)){if(out==null)throw new Exception("Cannot open file");out.write(data.getBytes(StandardCharsets.UTF_8));}v.clear();v.put(android.provider.MediaStore.MediaColumns.IS_PENDING,0);getContentResolver().update(uri,v,null,null);notifyStatus("Export saved in Mobile Exports.");web.evaluateJavascript("window.refreshMobileExports && window.refreshMobileExports()",null);}catch(Exception e){if(uri!=null)try{getContentResolver().delete(uri,null,null);}catch(Exception ignored){}notifyStatus("Local export failed: "+e.getMessage());}});}
 @JavascriptInterface public void saveExport(String name,String data){runOnUiThread(()->{if(pending!=null)return;pending=data;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.setType("application/json");i.addCategory(Intent.CATEGORY_OPENABLE);i.putExtra(Intent.EXTRA_TITLE,name);try{startActivityForResult(i,42);}catch(Exception e){pending=null;notifyStatus("Unable to open save picker.");}});}
 }
 @Override protected void onActivityResult(int r,int c,Intent i){super.onActivityResult(r,c,i);
 if(r==93){String spoken="",message="Voice input canceled or no speech recognized.";if(c==RESULT_OK&&i!=null){java.util.ArrayList<String> results=i.getStringArrayListExtra(android.speech.RecognizerIntent.EXTRA_RESULTS);if(results!=null&&!results.isEmpty()&&results.get(0)!=null){spoken=results.get(0);message="Review recognized text before playing Morse.";}}web.evaluateJavascript("window.hamlogCwVoice("+JSONObject.quote(spoken)+","+JSONObject.quote(message)+")",null);return;}
 if(r==45){
 if(c!=RESULT_OK||i==null||i.getData()==null){notifyStatus("Transfer import canceled.");return;}
 try(InputStream in=getContentResolver().openInputStream(i.getData());ByteArrayOutputStream out=new ByteArrayOutputStream()){
 if(in==null)throw new Exception("Cannot open file");byte[] b=new byte[8192];int n,total=0;while((n=in.read(b))!=-1){total+=n;if(total>5*1024*1024)throw new Exception("File exceeds 5 MiB");out.write(b,0,n);}
 web.evaluateJavascript("window.receiveLogTransfer("+JSONObject.quote(new String(out.toByteArray(),StandardCharsets.UTF_8))+")",null);
 }catch(Exception e){notifyStatus("Transfer import failed: "+e.getMessage());}return;
 }
 if(r==44){
   if(c!=RESULT_OK||i==null||i.getData()==null){notifyStatus("Offline draft import canceled.");return;}
   try(InputStream in=getContentResolver().openInputStream(i.getData());ByteArrayOutputStream out=new ByteArrayOutputStream()){
     if(in==null)throw new Exception("Could not open draft file");
     byte[] buffer=new byte[4096];int count,total=0;
     while((count=in.read(buffer))!=-1){total+=count;if(total>65536)throw new Exception("Draft file exceeds 64 KiB limit");out.write(buffer,0,count);}
     String contents=new String(out.toByteArray(),StandardCharsets.UTF_8);
     String fileName="Selected draft file";
     try(android.database.Cursor cursor=getContentResolver().query(i.getData(),new String[]{android.provider.OpenableColumns.DISPLAY_NAME},null,null,null)){
       if(cursor!=null&&cursor.moveToFirst())fileName=cursor.getString(0);
     }catch(Exception ignored){}
     final String label=(fileName==null||fileName.isEmpty())?"Selected draft file":fileName;
     pendingDraftImport.set(contents);
     String script="(function(){"+
       "if(!window.HamLogDraftUI)return 'error: Offline editor unavailable';"+
       "return window.HamLogDraftUI.loadNativeDraftPlan("+JSONObject.quote(label)+");"+
       "})()";
     web.evaluateJavascript(script,value->{
       String message;
       try{message=new JSONArray("["+value+"]").getString(0);}catch(Exception ex){message="error: Draft import result unavailable";}
       if("ok".equals(message))notifyStatus("Offline channel draft imported; radio unchanged.");
       else notifyStatus("Draft import: "+message);
     });
   }catch(Exception e){
     web.evaluateJavascript("window.HamLogDraftUI.showNativeDraftError("+JSONObject.quote("Draft file unreadable: "+e.getMessage())+")",null);
     notifyStatus("Draft import failed; radio unchanged.");
   }
   return;
 }
 if(r==43){
  if(c!=RESULT_OK||i==null||i.getData()==null){notifyStatus("Backup import canceled; no radio data changed.");return;}
  try(InputStream in=getContentResolver().openInputStream(i.getData());ByteArrayOutputStream out=new ByteArrayOutputStream()){
    if(in==null)throw new Exception("Cannot open backup");
    byte[] chunk=new byte[4096];int n,total=0;
    while((n=in.read(chunk))!=-1){total+=n;if(total>131072)throw new Exception("Backup file too large");out.write(chunk,0,n);}
    String json=new String(out.toByteArray(),StandardCharsets.UTF_8);
    String displayName="Selected Android document";
    try(android.database.Cursor cursor=getContentResolver().query(i.getData(),new String[]{android.provider.OpenableColumns.DISPLAY_NAME},null,null,null)){
      if(cursor!=null&&cursor.moveToFirst())displayName=cursor.getString(0);
    }catch(Exception ignored){}
    final String label=(displayName==null||displayName.isEmpty())?"Selected Android document":displayName;
    pendingRadioImport.set(json);
    final String script="(function(){"+
       "if(!window.HamLogChannelReviewUI)return 'error: Channel Review UI unavailable';"+
       "return window.HamLogChannelReviewUI.loadNativeSelectedBackup("+JSONObject.quote(label)+");"+
       "})()";
    web.evaluateJavascript(script,value->{
      String message;
      try{message=new JSONArray("["+value+"]").getString(0);}catch(Exception ex){message="error: Import result unavailable";}
      if("ok".equals(message))notifyStatus("UV-5G backup imported. Channel Review loaded.");
      else notifyStatus("JSON import: "+message);
    });
  }catch(Exception e){web.evaluateJavascript("window.HamLogChannelReviewUI.showImportError("+JSONObject.quote("Unable to read backup: "+e.getMessage())+")",null);}
  return;
 }
 if(r!=42)return;String data=pending;pending=null;if(c==RESULT_OK&&i!=null&&data!=null){try(OutputStream out=getContentResolver().openOutputStream(i.getData())){out.write(data.getBytes(StandardCharsets.UTF_8));notifyStatus("Export saved.");}catch(Exception e){notifyStatus("Export failed; retry.");}}}
 private void notifyStatus(String s){web.evaluateJavascript("status("+JSONObject.quote(s)+")",null);}
}
