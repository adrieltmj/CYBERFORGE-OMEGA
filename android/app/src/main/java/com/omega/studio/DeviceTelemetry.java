package com.omega.studio;

import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.Build;
import android.os.PowerManager;
import org.json.JSONObject;

/** Read-only Android signals. No hardware identifiers, runtime permissions, or clock control. */
public final class DeviceTelemetry {
    private final Context context;
    public DeviceTelemetry(Context context) { this.context=context.getApplicationContext(); }

    public String sample() {
        JSONObject out=new JSONObject();
        try {
            ActivityManager am=context.getSystemService(ActivityManager.class);
            if(am!=null) {
                ActivityManager.MemoryInfo m=new ActivityManager.MemoryInfo();
                am.getMemoryInfo(m);
                out.put("available_bytes",m.availMem);
                out.put("total_bytes",m.totalMem);
                out.put("threshold_bytes",m.threshold);
                out.put("low_memory",m.lowMemory);
            }
        } catch(Exception ignored) {}
        try {
            PowerManager p=context.getSystemService(PowerManager.class);
            if(p!=null) {
                out.put("power_save",p.isPowerSaveMode());
                if(Build.VERSION.SDK_INT>=29)out.put("thermal_status",p.getCurrentThermalStatus());
            }
        } catch(Exception ignored) {}
        try {
            Intent battery=context.registerReceiver(null,new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            if(battery!=null) {
                int level=battery.getIntExtra(BatteryManager.EXTRA_LEVEL,-1);
                int scale=battery.getIntExtra(BatteryManager.EXTRA_SCALE,-1);
                int plugged=battery.getIntExtra(BatteryManager.EXTRA_PLUGGED,-1);
                if(scale>0&&level>=0&&level<=scale)out.put("battery_percent",100.0*level/scale);
                if(plugged>=0)out.put("plugged",plugged!=0);
            }
        } catch(Exception ignored) {}
        return out.toString();
    }
}
