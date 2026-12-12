package com.omega.studio;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.net.Uri;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.ViewGroup;
import android.webkit.*;
import android.widget.*;
import com.chaquo.python.Python;
import com.chaquo.python.PyObject;
import com.chaquo.python.android.AndroidPlatform;
import java.io.*;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

public class MainActivity extends Activity {
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private WebView web;
    private LinearLayout splash;
    private TextView status;
    private String origin;
    private String diagnosticReport;
    private volatile boolean closing;
    private static final String[] PAGES = {"index.html","workbench.html","atelier.html","earth.b64"};

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        splash = new LinearLayout(this);
        splash.setBackgroundColor(Color.rgb(3,9,21));
        splash.setOrientation(LinearLayout.VERTICAL);
        splash.setGravity(Gravity.CENTER);
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.omega_logo);
        logo.setContentDescription("OMEGA");
        logo.setScaleType(ImageView.ScaleType.FIT_CENTER);
        int dp = (int)(224 * getResources().getDisplayMetrics().density);
        splash.addView(logo,new LinearLayout.LayoutParams(dp,dp));
        status = new TextView(this);
        status.setTextColor(Color.WHITE); status.setTextSize(16);
        status.setGravity(Gravity.CENTER); status.setPadding(24,24,24,24);
        status.setText("Initialisation du moteur scientifique…");
        splash.addView(status);
        setContentView(splash);
        respectInsets(splash);
        executor.execute(this::startEngine);
    }

    private void respectInsets(View view) {
        view.setOnApplyWindowInsetsListener((v,insets)-> {
            if (android.os.Build.VERSION.SDK_INT>=30) {
                android.graphics.Insets safe=insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                android.graphics.Insets keyboard=insets.getInsets(WindowInsets.Type.ime());
                v.setPadding(safe.left,safe.top,safe.right,Math.max(safe.bottom,keyboard.bottom));
            } else {
                v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            }
            return insets;
        });
        view.requestApplyInsets();
    }

    private void copyStudio(File directory) throws IOException {
        if (!directory.exists() && !directory.mkdirs()) throw new IOException("Studio directory unavailable");
        for (String name : PAGES) {
            File dst = new File(directory,name);
            try (InputStream in = getAssets().open("studio/"+name); OutputStream out = new FileOutputStream(dst)) {
                byte[] buffer = new byte[16384]; int n;
                while ((n=in.read(buffer))!=-1) out.write(buffer,0,n);
            }
        }
    }

    private void startEngine() {
        try {
            File pages = new File(getFilesDir(),"studio");
            copyStudio(pages);
            if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
            PyObject engine = Python.getInstance().getModule("omega_android_bootstrap");
            PyObject result = engine.callAttr("start",pages.getAbsolutePath(),getFilesDir().getAbsolutePath(),
                    getApplicationInfo().nativeLibraryDir);
            String url = result.asList().get(0).toString();
            String token = result.asList().get(1).toString();
            diagnosticReport = result.asList().get(2).toString();
            runOnUiThread(() -> {
                if (closing || isFinishing()) return;
                origin=url;
                CookieManager manager=CookieManager.getInstance();
                manager.setAcceptCookie(true);
                manager.setCookie(origin+"/","omega_session="+token+"; Path=/; HttpOnly; SameSite=Strict",ok-> {
                    if (closing || isFinishing()) return;
                    if (!Boolean.TRUE.equals(ok)) { status.setText("Session locale indisponible."); return; }
                    showStudio();
                });
            });
        } catch (Exception e) {
            android.util.Log.e("OMEGA","Engine startup failed",e);
            runOnUiThread(()-> { if (!closing) status.setText("Impossible de démarrer OMEGA. Consultez le diagnostic Android."); });
        }
    }

    private boolean local(Uri uri) {
        Uri base=Uri.parse(origin);
        return "http".equals(uri.getScheme()) && "127.0.0.1".equals(uri.getHost())
                && uri.getPort()==base.getPort() && uri.getUserInfo()==null;
    }

    private void showStudio() {
        web=new WebView(this);
        web.setBackgroundColor(Color.rgb(3,9,21));
        WebSettings settings=web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setBuiltInZoomControls(true);
        settings.setDisplayZoomControls(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest r) { return !local(r.getUrl()); }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest r) {
                Uri uri=r.getUrl();
                if (local(uri) || "data".equals(uri.getScheme())) return null;
                return new WebResourceResponse("text/plain","UTF-8",new ByteArrayInputStream(new byte[0]));
            }
        });
        web.setWebChromeClient(new WebChromeClient());
        FrameLayout frame=new FrameLayout(this);
        frame.setBackgroundColor(Color.rgb(3,9,21));
        frame.addView(web,new FrameLayout.LayoutParams(-1,-1));
        setContentView(frame);
        respectInsets(frame);
        web.loadUrl(origin+"/");
        try {
            org.json.JSONObject report=new org.json.JSONObject(diagnosticReport);
            if ("degraded".equals(report.optString("state"))) {
                new android.app.AlertDialog.Builder(this).setTitle("OMEGA — mode dégradé")
                    .setMessage("Le moteur Python est disponible. Le noyau Rust n'a pas passé son contrôle local. Les opérations natives peuvent échouer.")
                    .setPositiveButton("Continuer",null).show();
            }
        } catch (org.json.JSONException e) {
            android.util.Log.w("OMEGA","Diagnostic report unavailable");
        }
    }

    @Override public void onBackPressed() {
        if (web!=null && web.canGoBack()) web.goBack(); else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        closing=true;
        if (web!=null) {web.stopLoading();web.destroy();web=null;}
        if (isFinishing()) executor.execute(()-> {
            try {
                if (Python.isStarted()) Python.getInstance().getModule("omega_android_bootstrap").callAttr("stop");
            } catch (Exception e) { android.util.Log.e("OMEGA","Shutdown",e); }
        });
        executor.shutdown();
        super.onDestroy();
    }
}
