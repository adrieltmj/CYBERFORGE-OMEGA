package com.omega.studio;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.AtomicFile;
import com.chaquo.python.Python;
import com.chaquo.python.PyObject;
import java.io.*;
import java.security.KeyStore;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** One device-bound encrypted backup. No export, restore, or key regeneration on read. */
final class PrivateBackup {
    private static final String ALIAS="omega.science.backup.v1";
    private static final byte[] MAGIC={'O','M','G','B',1};
    private static final int MAX=16*1024*1024;
    private static final int IV=12,TAG=16;
    private static SecretKey key(boolean create) throws Exception {
        KeyStore store=KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if(store.containsAlias(ALIAS)) {
            java.security.Key existing=store.getKey(ALIAS,null);
            if(!(existing instanceof SecretKey))throw new IOException("Invalid backup key");
            return (SecretKey)existing;
        }
        if(!create)throw new IOException("Backup key unavailable");
        KeyGenerator gen=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
        gen.init(new KeyGenParameterSpec.Builder(ALIAS,
            KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
            .setKeySize(256).setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setRandomizedEncryptionRequired(true).build());
        return gen.generateKey();
    }
    private static byte[] readBounded(File file,int max) throws IOException {
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(new FileInputStream(file)))) {
            long n=file.length();
            if(n<=0||n>max)throw new IOException("Backup size limit");
            byte[] data=new byte[(int)n];
            in.readFully(data);
            if(in.read()!=-1)throw new IOException("Backup changed during read");
            return data;
        }
    }
    private static AtomicFile target(Context c) {
        return new AtomicFile(new File(c.getNoBackupFilesDir(),"science-v1.omegabak"));
    }
    private static byte[] decrypt(byte[] envelope,SecretKey key) throws Exception {
        if(envelope.length<=MAGIC.length+IV+TAG||envelope.length>MAX+MAGIC.length+IV+TAG)
            throw new IOException("Invalid encrypted backup size");
        for(int i=0;i<MAGIC.length;i++)if(envelope[i]!=MAGIC[i])throw new IOException("Unknown backup format");
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,key,new GCMParameterSpec(128,envelope,MAGIC.length,IV));
        cipher.updateAAD(MAGIC);
        return cipher.doFinal(envelope,MAGIC.length+IV,envelope.length-MAGIC.length-IV);
    }
    private static void validatePlaintext(PyObject helper,String cache,byte[] plain) throws Exception {
        File directory=new File(cache,"omega-private-backup");
        File f=new File(directory,"verify.sqlite3");
        if(!f.createNewFile())throw new IOException("Verification staging occupied");
        try(FileOutputStream out=new FileOutputStream(f)) {out.write(plain);out.getFD().sync();}
        helper.callAttr("verify_staged",cache);
    }
    static synchronized void create(Context c) throws Exception {
        PyObject helper=Python.getInstance().getModule("omega_aegis_private_backup");
        String cache=c.getCacheDir().getAbsolutePath();
        AtomicFile dest=target(c);
        // Never silently replace an unreadable existing backup with a new key.
        if(dest.getBaseFile().exists()||new File(dest.getBaseFile()+".bak").exists())key(false);
        byte[] plain=null,checked=null;
        FileOutputStream out=null;
        try {
            String path=helper.callAttr("prepare",c.getFilesDir().getAbsolutePath(),cache).toString();
            plain=readBounded(new File(path),MAX);
            SecretKey k=key(true);
            Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,k);
            byte[] iv=cipher.getIV();
            if(iv==null||iv.length!=IV)throw new IOException("Invalid nonce");
            cipher.updateAAD(MAGIC);
            byte[] encrypted=cipher.doFinal(plain);
            ByteArrayOutputStream buffer=new ByteArrayOutputStream(MAGIC.length+IV+encrypted.length);
            buffer.write(MAGIC);buffer.write(iv);buffer.write(encrypted);
            byte[] envelope=buffer.toByteArray();
            checked=decrypt(envelope,k);
            if(!java.security.MessageDigest.isEqual(plain,checked))throw new IOException("Backup round-trip failed");
            validatePlaintext(helper,cache,checked);
            out=dest.startWrite();
            out.write(envelope);
            dest.finishWrite(out);out=null;
        } catch(Exception e) {
            if(out!=null)dest.failWrite(out);
            throw e;
        } finally {
            if(plain!=null)Arrays.fill(plain,(byte)0);
            if(checked!=null)Arrays.fill(checked,(byte)0);
            helper.callAttr("cleanup",cache);
        }
    }
    static synchronized void verify(Context c) throws Exception {
        PyObject helper=Python.getInstance().getModule("omega_aegis_private_backup");
        String cache=c.getCacheDir().getAbsolutePath();
        byte[] plain=null;
        try {
            helper.callAttr("cleanup",cache);
            AtomicFile dest=target(c);
            // openRead resolves an interrupted AtomicFile write.
            byte[] envelope;
            try(FileInputStream in=dest.openRead();DataInputStream data=new DataInputStream(in)) {
                long n=in.getChannel().size();
                if(n<=0||n>MAX+MAGIC.length+IV+TAG)throw new IOException("Invalid backup size");
                envelope=new byte[(int)n];data.readFully(envelope);
                if(data.read()!=-1)throw new IOException("Backup changed");
            }
            plain=decrypt(envelope,key(false));
            validatePlaintext(helper,cache,plain);
        } finally {
            if(plain!=null)Arrays.fill(plain,(byte)0);
            helper.callAttr("cleanup",cache);
        }
    }
}
