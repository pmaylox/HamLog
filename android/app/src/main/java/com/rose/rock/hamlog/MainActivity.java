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
 @Override public void onCreate(Bundle b){super.onCreate(b); web=new WebView(this); setContentView(web); web.getSettings().setJavaScriptEnabled(true); web.getSettings().setDomStorageEnabled(true); web.getSettings().setAllowFileAccess(true); web.getSettings().setAllowContentAccess(false); web.getSettings().setAllowFileAccessFromFileURLs(false); web.getSettings().setAllowUniversalAccessFromFileURLs(false); web.setWebViewClient(new WebViewClient(){ @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r){return !r.getUrl().toString().startsWith("file:///android_asset/");}}); web.addJavascriptInterface(new Bridge(),"HamLogAndroid"); web.loadUrl("file:///android_asset/index.html"); }
 public class Bridge {
 @JavascriptInterface public String usbDevices(){JSONArray a=new JSONArray(); UsbManager m=(UsbManager)getSystemService(USB_SERVICE); for(UsbDevice d:m.getDeviceList().values()){JSONObject j=new JSONObject();try{j.put("vendor",d.getVendorId());j.put("product",d.getProductId());j.put("permission",m.hasPermission(d));a.put(j);}catch(JSONException ignored){}}return a.toString();}
 @JavascriptInterface public void saveExport(String name,String data){runOnUiThread(()->{if(pending!=null)return;pending=data;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.setType("application/json");i.addCategory(Intent.CATEGORY_OPENABLE);i.putExtra(Intent.EXTRA_TITLE,name);startActivityForResult(i,42);});}
 }
 @Override protected void onActivityResult(int r,int c,Intent i){super.onActivityResult(r,c,i);if(r!=42)return;String data=pending;pending=null;if(c==RESULT_OK&&i!=null&&data!=null){try(OutputStream out=getContentResolver().openOutputStream(i.getData())){out.write(data.getBytes(StandardCharsets.UTF_8));notifyStatus("Export saved.");}catch(Exception e){notifyStatus("Export failed; retry.");}}}
 private void notifyStatus(String s){web.evaluateJavascript("status("+JSONObject.quote(s)+")",null);}
}
