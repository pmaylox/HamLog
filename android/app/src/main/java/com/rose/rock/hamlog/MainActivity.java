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
import org.json.*;
public class MainActivity extends Activity {
 private WebView web; private String pending;
 private android.hardware.usb.UsbDeviceConnection connection;
 private UsbDevice activeDevice;
 private boolean identifying;
 private void identifyRadio(boolean readBlock, boolean fullRead){
 if(identifying){notifyStatus("Radio operation already running; wait for result.");return;}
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
 int total=fullRead?2048:64;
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
 if(fullRead){for(int slot=0;slot<128;slot++){int off=slot*16;block.append(String.format(java.util.Locale.US,"%03d  RX %s  TX %s%n",slot,decodeFrequency(bytes,off),decodeFrequency(bytes,off+4)));}}
 else for(byte b:bytes)block.append(String.format(java.util.Locale.US,"%02X ",b&255));
 final String dump=block.toString();
 runOnUiThread(()->web.evaluateJavascript("document.getElementById('readBlockResult').textContent="+JSONObject.quote(dump),null));
 result="Read PASS: "+total+" bytes. Power-cycle radio. No memory writes.";
 }else result="UV-5G handshake accepted: "+hex+" Power-cycle radio before normal use. No memory writes.";
 }catch(Exception e){result="Identification failed: "+e.getMessage()+". Power-cycle radio before retry.";}
 final String msg=result;runOnUiThread(()->{identifying=false;closeCable();notifyStatus(msg);});
 }).start();
 }
 private void sendByte(android.hardware.usb.UsbDeviceConnection c,android.hardware.usb.UsbEndpoint ep,byte b)throws java.io.IOException{if(c.bulkTransfer(ep,new byte[]{b},1,1000)!=1)throw new java.io.IOException("Serial send failed");}
 private int readByte(android.hardware.usb.UsbDeviceConnection c,android.hardware.usb.UsbEndpoint ep,java.util.ArrayDeque<Integer> q)throws java.io.IOException{long end=android.os.SystemClock.elapsedRealtime()+1500;byte[] buf=new byte[ep.getMaxPacketSize()];while(q.isEmpty()&&android.os.SystemClock.elapsedRealtime()<end){int n=c.bulkTransfer(ep,buf,buf.length,200);for(int i=2;i<n;i++)q.add(buf[i]&255);}if(q.isEmpty())throw new java.io.IOException("Serial response timeout");return q.remove();}

 private android.hardware.usb.UsbInterface serialInterface;
 private void releaseSerial(){if(connection!=null && serialInterface!=null)connection.releaseInterface(serialInterface);serialInterface=null;}
 private void configureSerial(){if(identifying)return;if(connection==null || activeDevice==null){notifyStatus("Connect PC-03 first.");return;}releaseSerial();for(int n=0;n<activeDevice.getInterfaceCount();n++){android.hardware.usb.UsbInterface f=activeDevice.getInterface(n);boolean in=false,out=false;for(int e=0;e<f.getEndpointCount();e++){android.hardware.usb.UsbEndpoint ep=f.getEndpoint(e);if(ep.getType()==android.hardware.usb.UsbConstants.USB_ENDPOINT_XFER_BULK){if(ep.getDirection()==128)in=true;else out=true;}}if(in&&out){serialInterface=f;break;}}if(serialInterface==null || !connection.claimInterface(serialInterface,true)){serialInterface=null;notifyStatus("FTDI interface claim failed.");return;}int index=serialInterface.getId()+1;int reset=connection.controlTransfer(0x40,0,0,index,null,0,1000);int baud=connection.controlTransfer(0x40,3,0x4138,index,null,0,1000);int data=connection.controlTransfer(0x40,4,8,index,null,0,1000);int flow=connection.controlTransfer(0x40,2,0,index,null,0,1000);if(reset<0||baud<0||data<0||flow<0){releaseSerial();notifyStatus("FTDI configuration failed: "+reset+"/"+baud+"/"+data+"/"+flow);return;}notifyStatus("FTDI interface configured: 9600 8N1, no flow control. No radio bytes sent.");}

 private final String permissionAction = "com.rose.rock.hamlog.USB_PERMISSION";
 private final android.content.BroadcastReceiver receiver = new android.content.BroadcastReceiver(){ public void onReceive(android.content.Context c, Intent i){ if(permissionAction.equals(i.getAction())) { UsbDevice d=i.getParcelableExtra(UsbManager.EXTRA_DEVICE); if(d!=null && i.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED,false)) openCable(d); else notifyStatus("USB permission denied."); } else if(UsbManager.ACTION_USB_DEVICE_DETACHED.equals(i.getAction())) closeCable(); }};
 private void closeCable(){releaseSerial();activeDevice=null;if(connection!=null){connection.close();connection=null;} notifyStatus("USB disconnected.");}
 private void openCable(UsbDevice d){releaseSerial();activeDevice=d;if(connection!=null)connection.close(); connection=((UsbManager)getSystemService(USB_SERVICE)).openDevice(d);notifyStatus(connection!=null?"USB access granted; device opened. No radio commands sent.":"USB open failed.");}
 @Override protected void onDestroy(){releaseSerial();if(connection!=null)connection.close();unregisterReceiver(receiver);super.onDestroy();}
 @Override public void onCreate(Bundle b){super.onCreate(b); android.content.IntentFilter filter=new android.content.IntentFilter(permissionAction);filter.addAction(UsbManager.ACTION_USB_DEVICE_DETACHED);if(android.os.Build.VERSION.SDK_INT>=33)registerReceiver(receiver,filter,android.content.Context.RECEIVER_NOT_EXPORTED);else registerReceiver(receiver,filter); web=new WebView(this); setContentView(web); web.getSettings().setJavaScriptEnabled(true); web.getSettings().setDomStorageEnabled(true); web.getSettings().setAllowFileAccess(true); web.getSettings().setAllowContentAccess(false); web.getSettings().setAllowFileAccessFromFileURLs(false); web.getSettings().setAllowUniversalAccessFromFileURLs(false); web.setWebViewClient(new WebViewClient(){ @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r){return !r.getUrl().toString().startsWith("file:///android_asset/");}}); web.addJavascriptInterface(new Bridge(),"HamLogAndroid"); web.loadUrl("file:///android_asset/index.html"); }
 private String decodeFrequency(byte[] b,int off){long value=0;for(int i=3;i>=0;i--){int v=b[off+i]&255;if((v>>4)>9||(v&15)>9)return i==3&&v==255?"Empty/disabled":"Invalid";value=value*100+(v>>4)*10+(v&15);}return String.format(java.util.Locale.US,"%.5f",value/100000.0);}
 public class Bridge {
 @JavascriptInterface public void readChannelMemory(){runOnUiThread(()->identifyRadio(true,true));}
 @JavascriptInterface public void readFirstBlock(){runOnUiThread(()->identifyRadio(true,false));}
 @JavascriptInterface public void identifyUV5G(){runOnUiThread(()->identifyRadio(false,false));}
 @JavascriptInterface public void configureSerialPort(){runOnUiThread(()->configureSerial());}
 @JavascriptInterface public void connectCable(){runOnUiThread(()->{if(identifying)return;UsbManager m=(UsbManager)getSystemService(USB_SERVICE);for(UsbDevice d:m.getDeviceList().values()){if(d.getVendorId()==0x0403 && d.getProductId()==0x6015){if(m.hasPermission(d))openCable(d);else {Intent i=new Intent(permissionAction).setPackage(getPackageName());m.requestPermission(d,android.app.PendingIntent.getBroadcast(MainActivity.this,0,i,android.app.PendingIntent.FLAG_IMMUTABLE));}return;}}notifyStatus("PC-03 cable not found.");});}
 @JavascriptInterface public void disconnectCable(){runOnUiThread(()->{if(!identifying)closeCable();});}

 @JavascriptInterface public String usbDevices(){JSONArray a=new JSONArray(); UsbManager m=(UsbManager)getSystemService(USB_SERVICE); for(UsbDevice d:m.getDeviceList().values()){JSONObject j=new JSONObject();try{j.put("vendor",d.getVendorId());j.put("product",d.getProductId());j.put("permission",m.hasPermission(d));a.put(j);}catch(JSONException ignored){}}return a.toString();}
 @JavascriptInterface public void saveExport(String name,String data){runOnUiThread(()->{if(pending!=null)return;pending=data;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.setType("application/json");i.addCategory(Intent.CATEGORY_OPENABLE);i.putExtra(Intent.EXTRA_TITLE,name);startActivityForResult(i,42);});}
 }
 @Override protected void onActivityResult(int r,int c,Intent i){super.onActivityResult(r,c,i);if(r!=42)return;String data=pending;pending=null;if(c==RESULT_OK&&i!=null&&data!=null){try(OutputStream out=getContentResolver().openOutputStream(i.getData())){out.write(data.getBytes(StandardCharsets.UTF_8));notifyStatus("Export saved.");}catch(Exception e){notifyStatus("Export failed; retry.");}}}
 private void notifyStatus(String s){web.evaluateJavascript("status("+JSONObject.quote(s)+")",null);}
}
