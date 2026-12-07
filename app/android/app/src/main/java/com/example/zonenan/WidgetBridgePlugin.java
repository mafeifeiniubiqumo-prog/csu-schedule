package com.example.zonenan;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** 把 WebView 里的本机快照同步给桌面小组件 */
@CapacitorPlugin(name = "WidgetBridge")
public class WidgetBridgePlugin extends Plugin {

    @PluginMethod
    public void sync(PluginCall call) {
        String json = call.getString("snapshot");
        if (json == null) {
            call.reject("snapshot is required");
            return;
        }
        WidgetData.saveSnapshot(getContext(), json);
        WidgetViews.refreshAll(getContext());
        JSObject ret = new JSObject();
        ret.put("ok", true);
        call.resolve(ret);
    }

    @PluginMethod
    public void state(PluginCall call) {
        String json = WidgetData.snapshot(getContext());
        JSObject ret = new JSObject();
        ret.put("hasData", json != null && json.length() > 10);
        call.resolve(ret);
    }

    /** App 被小组件点击拉起时，取出这次点击对应的课程 / 当天课表目标 */
    @PluginMethod
    public void consumeTarget(PluginCall call) {
        String key = null;
        if (getActivity() != null && getActivity().getIntent() != null) {
            key = getActivity().getIntent().getStringExtra(WidgetViews.EXTRA_TARGET_KEY);
        }
        String json = WidgetData.consumeTarget(getContext(), key);
        JSObject ret = new JSObject();
        if (json != null) {
            try {
                ret.put("target", new org.json.JSONObject(json));
            } catch (Exception ignored) {
                // 目标损坏时按普通启动处理
            }
        }
        call.resolve(ret);
    }
}
