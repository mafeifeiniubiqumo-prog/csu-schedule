package com.example.zonenan;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONObject;

/** 桌面小组件读取的本机快照与点击目标（由 WebView 通过 WidgetBridge 写入） */
public final class WidgetData {
    private static final String PREFS = "zn_widget_data";
    private static final String KEY_JSON = "snapshot_json";
    private static final String KEY_TODAY_OFFSET = "today_offset";
    private static final String KEY_WEEK_OFFSET = "week_offset";
    private static final String KEY_TARGETS = "widget_targets_json";

    private WidgetData() {}

    private static SharedPreferences prefs(Context context) {
        return context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    public static void saveSnapshot(Context context, String json) {
        prefs(context).edit().putString(KEY_JSON, json == null ? "" : json).apply();
    }

    public static String snapshot(Context context) {
        return prefs(context).getString(KEY_JSON, "");
    }

    public static int offset(Context context, boolean weekly) {
        return prefs(context).getInt(weekly ? KEY_WEEK_OFFSET : KEY_TODAY_OFFSET, 0);
    }

    public static void setOffset(Context context, boolean weekly, int value) {
        prefs(context).edit().putInt(weekly ? KEY_WEEK_OFFSET : KEY_TODAY_OFFSET, value).apply();
    }

    /** 保存一次渲染中生成的点击目标：hero / s1 / s2 / s3 / s4 / blank */
    public static void saveTargets(Context context, String json) {
        prefs(context).edit().putString(KEY_TARGETS, json == null ? "" : json).apply();
    }

    /** 读取本次点击对应的课程；读取后清除，避免下次冷启动误用旧目标 */
    public static String consumeTarget(Context context, String key) {
        if (key == null) return null;
        SharedPreferences p = prefs(context);
        String raw = p.getString(KEY_TARGETS, "");
        if (raw.isEmpty()) return null;
        try {
            JSONObject obj = new JSONObject(raw);
            String value = obj.optString(key, "");
            p.edit().remove(KEY_TARGETS).apply();
            return value.isEmpty() ? null : value;
        } catch (Exception e) {
            return null;
        }
    }
}
