package com.omega.studio;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.webkit.*;
import android.net.Uri;
import java.util.TreeSet;
import java.util.Set;

/** No web-origin device privileges. Android document access is native and explicit. */
final class AccessPolicy {
    private AccessPolicy() {}
    static WebChromeClient restrictedChrome() {
        return new WebChromeClient() {
            @Override public void onPermissionRequest(PermissionRequest request) { request.deny(); }
            @Override public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback callback) {
                callback.invoke(origin,false,false);
            }
            @Override public boolean onShowFileChooser(WebView view,ValueCallback<Uri[]> callback,FileChooserParams params) {
                callback.onReceiveValue(null);
                return true;
            }
            @Override public boolean onCreateWindow(WebView view,boolean dialog,boolean gesture,android.os.Message result) {
                return false;
            }
        };
    }
    @SuppressWarnings("deprecation")
    static String report(Context context) throws PackageManager.NameNotFoundException {
        PackageInfo info=context.getPackageManager().getPackageInfo(context.getPackageName(),PackageManager.GET_PERMISSIONS);
        Set<String> unexpected=new TreeSet<>();
        boolean internet=false;
        if(info.requestedPermissions!=null)for(String permission:info.requestedPermissions) {
            if("android.permission.INTERNET".equals(permission))internet=true;
            else unexpected.add(permission);
        }
        StringBuilder out=new StringBuilder();
        out.append("Internet (session locale et services externes autorisés) : ").append(internet?"déclaré":"non déclaré");
        out.append("\nCaméra, microphone, localisation et sélection de fichiers depuis STUDIO : refusés.");
        out.append("\nFichiers APK : sélection Android explicite uniquement.");
        out.append("\nSauvegardes privées : espace interne de l'application.");
        if(unexpected.isEmpty())out.append("\nAucune autre permission déclarée détectée.");
        else {
            out.append("\nPermissions supplémentaires détectées (audit requis) :");
            for(String name:unexpected)out.append("\n").append(name);
        }
        return out.toString();
    }
}
