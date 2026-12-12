package com.omega.studio;

import android.app.Activity;
import android.content.Intent;
import java.util.Locale;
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
    private Button retryStartup;
    private boolean rendererRetryUsed;
    private String origin;
    private String diagnosticReport;
    private String expectedUpdateDigest;
    private static final int UPDATE_PICK=310;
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
        retryStartup=new Button(this);
        retryStartup.setText("Réessayer le démarrage");
        retryStartup.setVisibility(View.GONE);
        retryStartup.setOnClickListener(v->{
            retryStartup.setVisibility(View.GONE);
            status.setText("Nouvelle vérification du moteur…");
            executor.execute(this::startEngine);
        });
        splash.addView(retryStartup);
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
            Python.getInstance().getModule("omega_aegis_private_backup")
                .callAttr("cleanup",getCacheDir().getAbsolutePath());
            PyObject engine = Python.getInstance().getModule("omega_android_bootstrap");
            PyObject result = engine.callAttr("start",pages.getAbsolutePath(),getFilesDir().getAbsolutePath(),
                    getApplicationInfo().nativeLibraryDir,new DeviceTelemetry(getApplicationContext()));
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
                    if (!Boolean.TRUE.equals(ok)) {
                        status.setText("Session locale indisponible.");
                        retryStartup.setVisibility(View.VISIBLE);
                        recordIncident("session_failed");
                        return;
                    }
                    showStudio();
                });
            });
        } catch (Exception e) {
            android.util.Log.e("OMEGA","Engine startup failed: "+e.getClass().getSimpleName());
            runOnUiThread(()-> { if (!closing) {
                status.setText("Impossible de démarrer OMEGA. Réessayez sans effacer vos données.");
                retryStartup.setVisibility(View.VISIBLE);
            } });
        }
    }

    private void recordIncident(String event) {
        if(closing || executor.isShutdown())return;
        executor.execute(()->{
            try {
                if(Python.isStarted())Python.getInstance().getModule("omega_android_bootstrap")
                    .callAttr("record_incident",getFilesDir().getAbsolutePath(),event);
            } catch(Exception ignored) { android.util.Log.w("OMEGA","Incident recording unavailable"); }
        });
    }

    private boolean local(Uri uri) {
        Uri base=Uri.parse(origin);
        return "http".equals(uri.getScheme()) && "127.0.0.1".equals(uri.getHost())
                && uri.getPort()==base.getPort() && uri.getUserInfo()==null;
    }

    private void showStudio() {
        web=new WebView(this);
        web.setBackgroundColor(Color.rgb(3,9,21));
        WebView.setWebContentsDebuggingEnabled(false);
        WebSettings settings=web.getSettings();
        settings.setGeolocationEnabled(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setSafeBrowsingEnabled(true);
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
            @Override public boolean onRenderProcessGone(WebView view,RenderProcessGoneDetail detail) {
                if(view.getParent() instanceof ViewGroup)((ViewGroup)view.getParent()).removeView(view);
                view.destroy();
                if(web==view)web=null;
                recordIncident(detail.didCrash()?"renderer_crashed":"renderer_terminated");
                if(closing || isFinishing())return true;
                new android.app.AlertDialog.Builder(MainActivity.this)
                    .setTitle("Interface interrompue")
                    .setMessage("Le moteur d'affichage s'est arrêté. Les données enregistrées ne sont pas effacées.")
                    .setCancelable(false)
                    .setNegativeButton("Fermer",(d,w)->finish())
                    .setPositiveButton(rendererRetryUsed?"Fermer":"Relancer l'interface",(d,w)->{
                        if(rendererRetryUsed){finish();return;}
                        rendererRetryUsed=true;
                        recordIncident("renderer_retry");
                        showStudio();
                    }).show();
                return true;
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest r) { return !local(r.getUrl()); }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest r) {
                Uri uri=r.getUrl();
                if (local(uri) || "data".equals(uri.getScheme())) return null;
                return new WebResourceResponse("text/plain","UTF-8",new ByteArrayInputStream(new byte[0]));
            }
        });
        web.setWebChromeClient(AccessPolicy.restrictedChrome());
        FrameLayout frame=new FrameLayout(this);
        frame.setBackgroundColor(Color.rgb(3,9,21));
        LinearLayout layout=new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        Button update=new Button(this);
        update.setText("Vérifier une mise à jour");
        update.setOnClickListener(v->requestUpdateCheck());
        LinearLayout tools=new LinearLayout(this);
        tools.setOrientation(LinearLayout.HORIZONTAL);
        tools.addView(update,new LinearLayout.LayoutParams(0,-2,1));
        Button backup=new Button(this);
        backup.setText("Sauvegarde privée");
        backup.setOnClickListener(v->backupMenu());
        tools.addView(backup,new LinearLayout.LayoutParams(0,-2,1));
        Button privacy=new Button(this);
        privacy.setText("Accès");
        privacy.setContentDescription("Consulter les permissions et la confidentialité");
        privacy.setOnClickListener(v->showAccessPolicy());
        tools.addView(privacy,new LinearLayout.LayoutParams(-2,-2));
        layout.addView(tools,new LinearLayout.LayoutParams(-1,-2));
        layout.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        frame.addView(layout,new FrameLayout.LayoutParams(-1,-1));
        setContentView(frame);
        respectInsets(frame);
        web.loadUrl(origin+"/");
        try {
            org.json.JSONObject report=new org.json.JSONObject(diagnosticReport);
            org.json.JSONObject recovery=report.optJSONObject("recovery");
            if(recovery!=null && recovery.optInt("pending_count")>0) {
                Toast.makeText(this,recovery.optInt("pending_count")+" travail(aux) conservé(s). Reprise dans la file de tâches.",Toast.LENGTH_LONG).show();
            }
            org.json.JSONObject incidents=report.optJSONObject("incidents");
            if(incidents!=null && incidents.optBoolean("previous_startup_interrupted")) {
                Toast.makeText(this,"Démarrage précédent interrompu : contrôles relancés.",Toast.LENGTH_LONG).show();
            }
            if ("degraded".equals(report.optString("state"))) {
                new android.app.AlertDialog.Builder(this).setTitle("OMEGA — mode dégradé")
                    .setMessage("Le moteur Python est disponible. Le noyau Rust n'a pas passé son contrôle local. Les opérations natives peuvent échouer.")
                    .setPositiveButton("Continuer",null).show();
            }
        } catch (org.json.JSONException e) {
            android.util.Log.w("OMEGA","Diagnostic report unavailable");
        }
    }

    private void showAccessPolicy() {
        String report;
        try { report=AccessPolicy.report(this); }
        catch(android.content.pm.PackageManager.NameNotFoundException e) {
            report="Impossible de lire les permissions installées.";
        }
        new android.app.AlertDialog.Builder(this).setTitle("Permissions et confidentialité")
            .setMessage(report).setPositiveButton("Fermer",null).show();
    }

    private void backupMenu() {
        new android.app.AlertDialog.Builder(this).setTitle("Sauvegarde chiffrée")
            .setMessage("Sauvegarde locale liée à cet appareil et à cette installation. La création remplace la sauvegarde précédente après vérification. Les données actives ne sont pas modifiées. Limite : 16 Mio.")
            .setNegativeButton("Annuler",null)
            .setNeutralButton("Vérifier",(d,w)->runBackup(false))
            .setPositiveButton("Créer / remplacer",(d,w)->runBackup(true)).show();
    }

    private void runBackup(boolean create) {
        executor.execute(()->{
            String message;
            try {
                if(create)PrivateBackup.create(getApplicationContext());
                else PrivateBackup.verify(getApplicationContext());
                message=create?"Sauvegarde chiffrée créée et contrôlée.":"Authentification et intégrité de la sauvegarde vérifiées.";
            } catch(Exception e) {
                message="Sauvegarde non validée. Vérifiez l'espace, la taille de la base et la disponibilité de la clé.";
            }
            String outcome=message;
            runOnUiThread(()->{if(!closing&&!isFinishing())new android.app.AlertDialog.Builder(this)
                .setTitle("Sauvegarde privée").setMessage(outcome).setPositiveButton("Fermer",null).show();});
        });
    }

    private void requestUpdateCheck() {
        EditText input=new EditText(this);
        input.setSingleLine(true);
        input.setHint("SHA-256 de l'APK (64 caractères)");
        new android.app.AlertDialog.Builder(this).setTitle("Contrôle de mise à jour")
            .setMessage("Copiez l'empreinte APK depuis une source de publication de confiance, puis choisissez le fichier APK. Aucune installation automatique.")
            .setView(input).setNegativeButton("Annuler",null)
            .setPositiveButton("Choisir APK",(d,w)->{
                String hash=input.getText().toString().trim().toLowerCase(Locale.ROOT);
                if(!hash.matches("[a-f0-9]{64}")) {Toast.makeText(this,"Empreinte invalide",Toast.LENGTH_LONG).show();return;}
                expectedUpdateDigest=hash;
                Intent picker=new Intent(Intent.ACTION_OPEN_DOCUMENT);
                picker.addCategory(Intent.CATEGORY_OPENABLE);
                picker.setType("*/*");
                startActivityForResult(picker,UPDATE_PICK);
            }).show();
    }

    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if(request!=UPDATE_PICK || result!=RESULT_OK || data==null || data.getData()==null || expectedUpdateDigest==null)return;
        Uri uri=data.getData();String expected=expectedUpdateDigest;expectedUpdateDigest=null;
        executor.execute(()->{
            String message;
            try {
                org.json.JSONObject r=UpdateInspector.inspect(getApplicationContext(),uri,expected);
                boolean ok="eligible_for_system_installation".equals(r.optString("state"));
                org.json.JSONObject checks=r.getJSONObject("checks");
                StringBuilder details=new StringBuilder(ok
                    ?"Contrôles préliminaires réussis. Ouvrez le fichier vérifié dans l'installateur Android pour la validation finale."
                    :"Mise à jour refusée. N'installez pas ce fichier.");
                java.util.Iterator<String> keys=checks.keys();
                while(keys.hasNext()) {String k=keys.next();details.append("\n").append(k).append(": ").append(checks.getBoolean(k)?"OK":"ÉCHEC");}
                message=details.toString();
            } catch(Exception e) {
                message="Impossible de valider cet APK. Vérifiez son empreinte, sa signature et sa compatibilité.";
            }
            String outcome=message;
            runOnUiThread(()->{if(!closing&&!isFinishing())new android.app.AlertDialog.Builder(this)
                .setTitle("Résultat de vérification").setMessage(outcome).setPositiveButton("Fermer",null).show();});
        });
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
