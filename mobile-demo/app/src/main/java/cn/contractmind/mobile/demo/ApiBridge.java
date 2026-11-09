package cn.contractmind.mobile.demo;

import android.app.Activity;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URL;
import java.util.Iterator;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Only bundled local pages can access this bridge. No keys or request bodies are logged. */
public final class ApiBridge {
    private final Activity activity;
    private final WebView web;
    private final ExecutorService executor = Executors.newFixedThreadPool(3);
    private volatile String base = "http://172.11.22.22:8001";
    ApiBridge(Activity activity, WebView web) { this.activity=activity; this.web=web; }
    @JavascriptInterface public boolean configure(String value) {
        try {
            URI uri = new URI(value);
            if (!("https".equals(uri.getScheme()) || "http".equals(uri.getScheme())) || uri.getHost()==null || uri.getUserInfo()!=null || uri.getQuery()!=null || uri.getFragment()!=null || !(uri.getPath().isEmpty() || "/".equals(uri.getPath()))) return false;
            base=value.replaceAll("/+$", ""); return true;
        } catch (Exception e) { return false; }
    }
    @JavascriptInterface public void request(String id, String method, String path, String headerJson, String body) {
        final String server = base;
        executor.submit(() -> {
            JSONObject reply = new JSONObject(); HttpURLConnection connection=null;
            try {
                URI relative = new URI(path);
                if (!path.startsWith("/api/v1/") || relative.isAbsolute() || relative.getRawAuthority()!=null || relative.getPath().contains("..") || !(method.equals("GET") || method.equals("POST") || method.equals("PUT") || method.equals("DELETE"))) throw new Exception("Invalid request");
                connection=(HttpURLConnection)new URL(server+path).openConnection();
                connection.setInstanceFollowRedirects(false);
                connection.setConnectTimeout(10000); connection.setReadTimeout(180000);
                connection.setRequestMethod(method);
                JSONObject headers=new JSONObject(headerJson);
                for(Iterator<String> it=headers.keys();it.hasNext();) {
                    String key=it.next();
                    if(key.equalsIgnoreCase("Authorization") || key.equalsIgnoreCase("Content-Type") || key.equalsIgnoreCase("X-LLM-Provider")) connection.setRequestProperty(key, headers.getString(key));
                }
                if(body!=null && !body.isEmpty()) {
                    byte[] bytes=Base64.decode(body,Base64.NO_WRAP);
                    if(bytes.length>45*1024*1024) throw new Exception("File too large");
                    connection.setDoOutput(true); connection.setFixedLengthStreamingMode(bytes.length);
                    try(java.io.OutputStream out=connection.getOutputStream()){out.write(bytes);}
                }
                int status=connection.getResponseCode();
                InputStream stream=status>=400?connection.getErrorStream():connection.getInputStream();
                ByteArrayOutputStream out=new ByteArrayOutputStream();
                if(stream!=null) try(InputStream input=stream){byte[] buffer=new byte[16384];int n;while((n=input.read(buffer))!=-1){out.write(buffer,0,n);if(out.size()>40*1024*1024)throw new Exception("Response too large");}}
                reply.put("status",status);reply.put("body",Base64.encodeToString(out.toByteArray(),Base64.NO_WRAP));
                reply.put("type",connection.getContentType()==null?"application/octet-stream":connection.getContentType());
            } catch(Exception error) {
                try{reply.put("status",0);reply.put("error","无法连接服务器或请求超时，请检查校园网和服务器地址。");}catch(Exception ignored){}
            } finally {if(connection!=null)connection.disconnect();}
            String script="window.ContractMindApi.receive("+JSONObject.quote(id)+","+reply.toString()+")";
            activity.runOnUiThread(() -> {if(!activity.isDestroyed())web.evaluateJavascript(script,null);});
        });
    }
    void close(){executor.shutdownNow();}
}
