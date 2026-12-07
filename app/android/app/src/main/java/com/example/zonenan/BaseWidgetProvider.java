package com.example.zonenan;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;

public abstract class BaseWidgetProvider extends AppWidgetProvider {

    protected abstract boolean isWeekly();

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] appWidgetIds) {
        for (int id : appWidgetIds) {
            WidgetViews.update(context, manager, id, isWeekly());
        }
    }

    @Override
    public void onReceive(Context context, Intent intent) {
        super.onReceive(context, intent);
        String action = intent == null ? null : intent.getAction();
        if (action == null) return;
        boolean weekly = intent.getBooleanExtra(WidgetViews.EXTRA_WEEKLY, isWeekly());
        if (!WidgetViews.ACTION_REFRESH.equals(action)
                && !WidgetViews.ACTION_PREV.equals(action)
                && !WidgetViews.ACTION_NEXT.equals(action)
                && !WidgetViews.ACTION_TODAY.equals(action)) {
            return;
        }

        int offset = WidgetData.offset(context, weekly);
        if (WidgetViews.ACTION_PREV.equals(action)) {
            WidgetData.setOffset(context, weekly, Math.max(0, offset - 1));
        } else if (WidgetViews.ACTION_NEXT.equals(action)) {
            WidgetData.setOffset(context, weekly, Math.min(20, offset + 1));
        } else if (WidgetViews.ACTION_TODAY.equals(action)) {
            WidgetData.setOffset(context, weekly, 0);
        }

        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        int id = intent.getIntExtra(WidgetViews.EXTRA_APPWIDGET_ID,
                AppWidgetManager.INVALID_APPWIDGET_ID);
        if (id != AppWidgetManager.INVALID_APPWIDGET_ID) {
            WidgetViews.update(context, manager, id, weekly);
        } else {
            int[] ids = manager.getAppWidgetIds(new ComponentName(context, getClass()));
            for (int widgetId : ids) {
                WidgetViews.update(context, manager, widgetId, weekly);
            }
        }
    }
}
