package com.omega.studio;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Uri;
import android.os.Build;
import com.chaquo.python.Python;
import org.json.*;
import java.io.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.zip.ZipFile;
import java.util.zip.ZipEntry;

/** Inspect only a user-selected local APK; installation is never requested here. */
final class UpdateInspector {
    private static final long MAX_BYTES=256L*1024*1024;
    private static String hex(byte[] bytes) {
        StringBuilder s=new StringBuilder();
        for(byte b:bytes) s.append(String.format(Locale.ROOT,"%02x",b&255));
        return s.toString();
    }
    @SuppressWarnings("deprecation")
    private static JSONObject identity(PackageInfo p) throws Exception {
        if(p==null)throw new IOException("APK illisible");
        Signature[] signatures=Build.VERSION.SDK_INT>=28
            ? (p.signingInfo==null?null:p.signingInfo.getApkContentsSigners()) : p.signatures;
        if(signatures==null || signatures.length==0 || signatures.length>8)throw new IOException("Certificat indisponible");
        JSONArray signers=new JSONArray();
        for(Signature s:signatures)signers.put(hex(MessageDigest.getInstance("SHA-256").digest(s.toByteArray())));
        long version=Build.VERSION.SDK_INT>=28?p.getLongVersionCode():p.versionCode;
        return new JSONObject().put("package",p.packageName).put("version",version).put("signers",signers);
    }
    @SuppressWarnings("deprecation")
    static JSONObject inspect(Context context,Uri uri,String expected) throws Exception {
        if(!"content".equals(uri.getScheme()) || !expected.matches("[a-f0-9]{64}"))
            throw new IOException("Sélection ou empreinte invalide");
        File tmp=File.createTempFile("omega-update-",".apk",context.getCacheDir());
        try {
            MessageDigest digest=MessageDigest.getInstance("SHA-256");
            long total=0;
            try(InputStream in=context.getContentResolver().openInputStream(uri);
                OutputStream out=new FileOutputStream(tmp)) {
                if(in==null)throw new IOException("Fichier indisponible");
                byte[] buf=new byte[65536]; int n;
                while((n=in.read(buf))!=-1) {
                    total+=n;if(total>MAX_BYTES)throw new IOException("APK trop volumineux");
                    digest.update(buf,0,n);out.write(buf,0,n);
                }
            }
            String sha=hex(digest.digest());
            if(!sha.equals(expected))throw new IOException("Empreinte SHA-256 différente");
            int flags=Build.VERSION.SDK_INT>=28?PackageManager.GET_SIGNING_CERTIFICATES:PackageManager.GET_SIGNATURES;
            PackageManager pm=context.getPackageManager();
            PackageInfo current=pm.getPackageInfo(context.getPackageName(),flags);
            PackageInfo candidate=pm.getPackageArchiveInfo(tmp.getAbsolutePath(),flags);
            JSONObject candidateIdentity=identity(candidate);
            if(candidate.applicationInfo==null)throw new IOException("Manifest APK indisponible");
            Set<String> abis=new TreeSet<>();
            try(ZipFile zip=new ZipFile(tmp)) {
                if(zip.size()>20000)throw new IOException("Archive trop complexe");
                Enumeration<? extends ZipEntry> entries=zip.entries();
                while(entries.hasMoreElements()) {
                    String n=entries.nextElement().getName();
                    String[] parts=n.split("/");
                    if(parts.length==3 && parts[0].equals("lib") && parts[2].endsWith(".so"))abis.add(parts[1]);
                }
            }
            JSONObject evidence=new JSONObject().put("identity",candidateIdentity).put("sha256",sha)
                .put("bytes",total).put("min_sdk",candidate.applicationInfo.minSdkVersion).put("abis",new JSONArray(abis));
            JSONObject device=new JSONObject().put("sdk",Build.VERSION.SDK_INT)
                .put("abis",new JSONArray(Arrays.asList(Build.SUPPORTED_ABIS)));
            JSONObject request=new JSONObject().put("installed",identity(current)).put("candidate",evidence)
                .put("device",device).put("expected_sha256",expected);
            String result=Python.getInstance().getModule("omega_android_update").callAttr("assess_json",request.toString()).toString();
            return new JSONObject(result);
        } finally { if(!tmp.delete())tmp.deleteOnExit(); }
    }
}
