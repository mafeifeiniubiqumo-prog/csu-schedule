package com.example.zonenan;

import android.content.Intent;
import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        // 注册自定义插件：把本机快照同步给桌面小组件
        registerPlugin(WidgetBridgePlugin.class);
        super.onCreate(savedInstanceState);
        // 不启用 EdgeToEdge：让 WebView 从状态栏下方开始，避免内容顶到状态栏里
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        // 小组件点击可能拉起已有实例：更新 Intent，插件才能读到本次点击目标
        setIntent(intent);
    }
}
