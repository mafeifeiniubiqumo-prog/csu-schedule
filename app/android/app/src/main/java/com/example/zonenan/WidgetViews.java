package com.example.zonenan;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;
import android.util.TypedValue;
import android.view.View;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 桌面小组件渲染：一张纯色画布，只靠字号层级表达信息。
 *
 * <p>数据全部来自本机的课表快照（WebView 通过 WidgetBridge 写入 SharedPreferences），
 * 不联网、不写死示例课程。2x2 与 4x4 共用同一套排版规则，4x4 只是多显示两节后续课程。
 */
public final class WidgetViews {
    public static final String ACTION_REFRESH = "com.example.zonenan.WIDGET_REFRESH";
    public static final String ACTION_PREV = "com.example.zonenan.WIDGET_PREV";
    public static final String ACTION_NEXT = "com.example.zonenan.WIDGET_NEXT";
    public static final String ACTION_TODAY = "com.example.zonenan.WIDGET_TODAY";
    public static final String EXTRA_APPWIDGET_ID = "appWidgetId";
    public static final String EXTRA_WEEKLY = "weekly";
    public static final String EXTRA_TARGET_KEY = "widgetTargetKey";

    private static final Pattern RANGE = Pattern.compile("(\\d+)\\s*[-~—至]\\s*(\\d+)");
    private static final Pattern NUMBER = Pattern.compile("\\d+");

    private WidgetViews() {}

    /* ------------------------------------------------------------------ *
     * 入口
     * ------------------------------------------------------------------ */
    public static void refreshAll(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        updateProvider(context, manager, TodayWidgetProvider.class, false);
        updateProvider(context, manager, WeeklyWidgetProvider.class, true);
    }

    private static void updateProvider(Context context, AppWidgetManager manager,
                                       Class<?> provider, boolean weekly) {
        for (int id : manager.getAppWidgetIds(new ComponentName(context, provider))) {
            update(context, manager, id, weekly);
        }
    }

    public static void update(Context context, AppWidgetManager manager, int id, boolean weekly) {
        if (id == AppWidgetManager.INVALID_APPWIDGET_ID) return;
        RemoteViews views;
        try {
            Bundle options = manager.getAppWidgetOptions(id);
            views = build(context, id, weekly, options);
        } catch (Throwable t) {
            // 任何异常都不能让桌面显示「载入小部件时出现问题」：降级为稳定的空视图。
            views = new RemoteViews(context.getPackageName(),
                    weekly ? R.layout.widget_large : R.layout.widget_small);
            bindEmpty(views, "暂无课程", "打开应用同步课表", "", "");
        }
        try {
            manager.updateAppWidget(id, views);
        } catch (Throwable ignored) {
            // 桌面进程忙碌或组件已被移除，忽略即可
        }
    }

    /* ------------------------------------------------------------------ *
     * 排版：2x2 / 4x4 共用
     * ------------------------------------------------------------------ */
    private static RemoteViews build(Context context, int id, boolean weekly, Bundle options) {
        RemoteViews views = new RemoteViews(context.getPackageName(),
                weekly ? R.layout.widget_large : R.layout.widget_small);

        // 按桌面实际分配到的尺寸自适应缩放（手机 / 平板、可拖动调整大小）
        applySizing(context, views, weekly, options);

        JSONObject snapshot = loadSnapshot(context);
        if (snapshot == null) {
            bindEmpty(views, "暂无课程", "点开 App 登录并同步课表", "", "");
            bindTargets(context, views, id, null, 1, 1);
            return views;
        }

        String firstMonday = firstMonday(snapshot);
        Calendar anchor = Calendar.getInstance();
        int offset = WidgetData.offset(context, weekly);
        anchor.add(Calendar.DATE, weekly ? offset * 7 : offset);
        int weekNo = firstMonday.isEmpty() ? 1 : weekNumber(firstMonday, anchor);
        Set<String> holidays = holidays(snapshot);

        Timeline timeline = timeline(snapshot, firstMonday, anchor, weekNo, holidays);
        if (timeline == null || timeline.main == null) {
            // 只显示当天课程：全天没排课 → 今日无事；有课但都上完 → 今日已无课
            String title = (timeline != null && timeline.dayFinished) ? "今日已无课" : "今日无事";
            bindEmpty(views, title, "", "", "");
            bindTargets(context, views, id, null, weekday(anchor), weekNo);
            return views;
        }

        // 有课状态：恢复常规主栏，隐藏无课大标题
        views.setViewVisibility(R.id.widget_hero, View.VISIBLE);
        views.setViewVisibility(R.id.widget_hero_name, View.VISIBLE);
        views.setViewVisibility(R.id.widget_hero_time, View.VISIBLE);
        views.setViewVisibility(R.id.widget_hero_room, View.VISIBLE);
        views.setViewVisibility(R.id.widget_empty_title, View.GONE);

        Lesson main = timeline.main;
        views.setTextViewText(R.id.widget_hero_name, main.name);
        views.setTextViewText(R.id.widget_hero_time, timeSpan(main));
        views.setTextViewText(R.id.widget_hero_room, roomText(main));
        // 参考图没有状态文字，隐藏；小尺寸下也避免挤占标题
        views.setViewVisibility(R.id.widget_hero_status, View.GONE);

        int[] rows = {R.id.widget_s1, R.id.widget_s2, R.id.widget_s3, R.id.widget_s4};
        int[] names = {R.id.widget_s1_name, R.id.widget_s2_name,
                R.id.widget_s3_name, R.id.widget_s4_name};
        int[] metas = {R.id.widget_s1_meta, R.id.widget_s2_meta,
                R.id.widget_s3_meta, R.id.widget_s4_meta};
        // 2x4 横条行数多（最多 4 行），2x2 方形只有 2 行
        int limit = weekly ? 4 : 2;
        for (int i = 0; i < rows.length; i++) {
            Lesson item = i < limit && i < timeline.following.size()
                    ? timeline.following.get(i) : null;
            if (item == null) {
                views.setViewVisibility(rows[i], View.GONE);
                continue;
            }
            views.setViewVisibility(rows[i], View.VISIBLE);
            views.setTextViewText(names[i], item.name);
            views.setTextViewText(metas[i], shortMeta(item));
        }

        bindTargets(context, views, id, timeline,
                main.day, main.week);
        return views;
    }

    /**
     * 根据桌面实际分配给小组件的大小自适应缩放字号与内边距。
     * 关键：宽高都要考虑，取更紧张的一边（min）作为缩放依据。
     * 2x2 是方形，高度同样受限，课程名两行 + 时间 + 地点必须都放得下，
     * 所以缩放上限压到 1.15；2x4 横条才允许放大到 1.5。
     */
    private static void applySizing(Context context, RemoteViews views,
                                    boolean weekly, Bundle options) {
        int widthDp = 0, heightDp = 0;
        if (options != null) {
            widthDp = options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 0);
            heightDp = options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, 0);
        }
        float baseW = weekly ? 250f : 110f;
        float baseH = weekly ? 130f : 110f;
        // 字号基准已调小，缩放上限也收一档，避免宽屏上又被放大到显示不全
        float maxScale = weekly ? 1.2f : 1.15f;
        float minScale = 0.8f;
        float scaleW = widthDp > 0 ? widthDp / baseW : 1f;
        float scaleH = heightDp > 0 ? heightDp / baseH : 1f;
        // 取更紧张的一边，避免宽度够但高度不够时字号撑爆
        float scale = Math.min(scaleW, scaleH);
        scale = Math.max(minScale, Math.min(maxScale, scale));

        // 字号：以布局 XML 的 sp 值为基准按 scale 缩放
        float label, name, meta, subName, subMeta;
        if (weekly) {
            // 2x4 字号整体收紧：主栏曾因 27sp + 110dp 留白把课程名截成两三个字
            label = 14f; name = 21f; meta = 14f; subName = 13f; subMeta = 11f;
        } else {
            label = 11f; name = 18f; meta = 11f; subName = 11f; subMeta = 9f;
        }
        views.setTextViewTextSize(R.id.widget_hero_label, TypedValue.COMPLEX_UNIT_SP, label * scale);
        views.setTextViewTextSize(R.id.widget_hero_name, TypedValue.COMPLEX_UNIT_SP, name * scale);
        // 无课大标题与常规课程名同字号，保证两种状态视觉一致
        views.setTextViewTextSize(R.id.widget_empty_title, TypedValue.COMPLEX_UNIT_SP, name * scale);
        views.setTextViewTextSize(R.id.widget_hero_time, TypedValue.COMPLEX_UNIT_SP, meta * scale);
        views.setTextViewTextSize(R.id.widget_hero_room, TypedValue.COMPLEX_UNIT_SP, meta * scale);
        int[] subNames = {R.id.widget_s1_name, R.id.widget_s2_name,
                R.id.widget_s3_name, R.id.widget_s4_name};
        int[] subMetas = {R.id.widget_s1_meta, R.id.widget_s2_meta,
                R.id.widget_s3_meta, R.id.widget_s4_meta};
        for (int id : subNames) {
            views.setTextViewTextSize(id, TypedValue.COMPLEX_UNIT_SP, subName * scale);
        }
        for (int id : subMetas) {
            views.setTextViewTextSize(id, TypedValue.COMPLEX_UNIT_SP, subMeta * scale);
        }

        // 内边距：dp 值按 scale 缩放后转 px（setViewPadding 单位为像素）
        float density = context.getResources().getDisplayMetrics().density;
        int pxStart, pxTopMain, pxEnd, pxTopBottom, pxBottom;
        if (weekly) {
            pxStart = Math.round(28f * scale * density);
            pxTopMain = Math.round(16f * scale * density);
            pxEnd = pxStart;
            pxTopBottom = Math.round(10f * scale * density);
            pxBottom = Math.round(14f * scale * density);
        } else {
            pxStart = Math.round(13f * scale * density);
            pxTopMain = Math.round(8f * scale * density);
            // 右侧收紧，给课程名让出宽度，避免「大学英语」被截成「大学英语...」
            pxEnd = Math.round(6f * scale * density);
            pxTopBottom = Math.round(4f * scale * density);
            pxBottom = Math.round(8f * scale * density);
        }
        views.setViewPadding(R.id.widget_padtop, pxStart, pxTopMain, pxEnd, 0);
        views.setViewPadding(R.id.widget_bottom, pxStart, pxTopBottom, pxEnd, pxBottom);
    }

    /**
     * 无课状态：顶部不再挂「下一节课」标签，改用占满整行的大标题 + 留白。
     */
    private static void bindEmpty(RemoteViews views, String name, String time,
                                  String room, String status) {
        views.setViewVisibility(R.id.widget_hero, View.GONE);
        views.setViewVisibility(R.id.widget_hero_name, View.GONE);
        views.setViewVisibility(R.id.widget_hero_time, View.GONE);
        views.setViewVisibility(R.id.widget_hero_room, View.GONE);
        views.setViewVisibility(R.id.widget_hero_status, View.GONE);
        views.setViewVisibility(R.id.widget_empty_title, View.VISIBLE);
        views.setTextViewText(R.id.widget_empty_title, name);
        int[] rows = {R.id.widget_s1, R.id.widget_s2, R.id.widget_s3, R.id.widget_s4};
        for (int row : rows) views.setViewVisibility(row, View.GONE);
    }

    /* ------------------------------------------------------------------ *
     * 点击目标：课程详情 / 当天课表
     * ------------------------------------------------------------------ */
    private static void bindTargets(Context context, RemoteViews views, int id,
                                    Timeline timeline, int day, int week) {
        JSONObject targets = new JSONObject();
        try {
            targets.put("blank", new JSONObject()
                    .put("tab", "week").put("day", day).put("week", week));
            if (timeline != null && timeline.main != null) {
                targets.put("hero", courseTarget(timeline.main));
                for (int i = 0; i < timeline.following.size() && i < 4; i++) {
                    targets.put("s" + (i + 1), courseTarget(timeline.following.get(i)));
                }
            }
        } catch (Exception ignored) {
            // 目标写不进去时点击仍然会打开当天课表
        }
        WidgetData.saveTargets(context, targets.toString());

        views.setOnClickPendingIntent(R.id.widget_root, openApp(context, id, "blank"));
        views.setOnClickPendingIntent(R.id.widget_hero, openApp(context, id, "hero"));
        int[] rows = {R.id.widget_s1, R.id.widget_s2, R.id.widget_s3, R.id.widget_s4};
        for (int i = 0; i < rows.length; i++) {
            views.setOnClickPendingIntent(rows[i], openApp(context, id, "s" + (i + 1)));
        }
    }

    private static JSONObject courseTarget(Lesson lesson) {
        JSONObject out = new JSONObject();
        try {
            out.put("tab", "week");
            out.put("course", lesson.name);
            out.put("day", lesson.day);
            out.put("sec", lesson.sec);
            out.put("week", lesson.week);
            out.put("room", lesson.room);
        } catch (Exception ignored) {}
        return out;
    }

    private static PendingIntent openApp(Context context, int id, String key) {
        Intent intent = new Intent(context, MainActivity.class);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        intent.setAction("com.example.zonenan.OPEN_TAB");
        intent.putExtra(EXTRA_TARGET_KEY, key);
        intent.putExtra("tab", "week");
        // requestCode 必须为非负。key.hashCode() 可能为负，部分 ROM（如 HyperOS）
        // 会据此抛异常，导致整个 RemoteViews 载入失败并显示「载入小部件时出现问题」。
        // 用有限枚举映射到稳定的小正整数，同时保证不同 key/组件互不冲突。
        int slot;
        if ("hero".equals(key)) slot = 1;
        else if ("s1".equals(key)) slot = 2;
        else if ("s2".equals(key)) slot = 3;
        else if ("s3".equals(key)) slot = 4;
        else if ("s4".equals(key)) slot = 5;
        else slot = 0; // blank
        int requestCode = (Math.abs(id % 10000) * 10) + slot;
        return PendingIntent.getActivity(context, requestCode, intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    /* ------------------------------------------------------------------ *
     * 下一节课计算
     * ------------------------------------------------------------------ */
    private static final class Lesson {
        String name;
        String room;
        String sec;
        String start;
        String end;
        int day;
        int week;
        boolean custom;
    }

    private static final class Timeline {
        Lesson main;
        final List<Lesson> following = new ArrayList<>();
        String status = "";
        /** 今日无课（全天没排课） */
        boolean dayEmpty;
        /** 今日课程已全部上完 */
        boolean dayFinished;
    }

    /**
     * 只看当天课程：正在上课 / 尚未开始的最近一节优先；当天没课或全部上完就不再顺延到下一教学日，
     * 而是返回空主栏，由调用方显示「今日无事」/「今日已无课」。
     */
    private static Timeline timeline(JSONObject snapshot, String firstMonday, Calendar anchor,
                                     int weekNo, Set<String> holidays) {
        Timeline out = new Timeline();
        int day = weekday(anchor);
        List<Lesson> list = collect(snapshot, day, weekNo, holidays);
        boolean today = sameDay(anchor, Calendar.getInstance());

        if (list.isEmpty()) {
            out.dayEmpty = true;
            return out;
        }

        int best = -1;
        if (today) {
            int now = nowMinutes();
            // 正在上课优先
            for (int i = 0; i < list.size(); i++) {
                Lesson l = list.get(i);
                int a = minutes(l.start), b = minutes(l.end);
                if (a >= 0 && b > a && now >= a && now < b) {
                    best = i;
                    out.status = "正在上课 · 剩余 " + (b - now) + " 分钟";
                    break;
                }
            }
            // 尚未开始的最近一节
            if (best < 0) {
                for (int i = 0; i < list.size(); i++) {
                    int a = minutes(list.get(i).start);
                    if (a > now) {
                        best = i;
                        int left = a - now;
                        out.status = left < 60
                                ? "还有 " + left + " 分钟"
                                : "还有 " + (left / 60) + " 小时 " + (left % 60) + " 分钟";
                        break;
                    }
                }
            }
            // 当天有课但都已结束：不再顺延到下一教学日
            if (best < 0) {
                out.dayFinished = true;
                return out;
            }
        } else {
            // 非今天（小组件被翻到别的日期）：显示当天第一节
            best = 0;
        }

        // collect() 已按开始时间排序，best 下标可直接复用
        out.main = list.get(best);
        for (int i = best + 1; i < list.size() && out.following.size() < 4; i++) {
            out.following.add(list.get(i));
        }
        return out;
    }

    private static List<Lesson> collect(JSONObject snapshot, int day, int week,
                                        Set<String> holidays) {
        List<Lesson> out = new ArrayList<>();
        JSONArray courses = snapshot.optJSONArray("courses");
        JSONObject clock = snapshot.optJSONObject("clock");
        if (courses == null) return out;
        Calendar anchor = Calendar.getInstance();
        for (int i = 0; i < courses.length(); i++) {
            JSONObject c = courses.optJSONObject(i);
            if (c == null) continue;
            if (c.optInt("day", 0) != day) continue;
            if (!containsWeek(c.optJSONArray("weeks_list"), week)) continue;
            if (!holidays.isEmpty() && holidays.contains(dateKey(anchor, week, day))) continue;

            Lesson l = new Lesson();
            l.sec = c.optString("sec", "");
            JSONArray pair = span(clock, l.sec);
            l.start = pair == null ? "" : pair.optString(0, "");
            l.end = pair == null ? "" : pair.optString(1, "");
            if (l.start.isEmpty()) {
                l.start = l.sec.isEmpty() ? "00:00" : l.sec;
                l.end = l.start;
            }
            l.name = text(c.optString("name", ""), "未命名课程");
            l.room = c.optString("room", "");
            l.day = day;
            l.week = week;
            l.custom = c.optBoolean("custom", false);

            // 教务备注里的“停课”直接过滤；“调课”只在名称后标注，不改变原课表
            if (isSuspended(snapshot.optJSONArray("remarks"), l)) continue;
            if (isRescheduled(snapshot.optJSONArray("remarks"), l)) l.name += "（调课）";
            out.add(l);
        }
        sortLessons(out);
        return out;
    }

    private static void sortLessons(List<Lesson> list) {
        Collections.sort(list, new Comparator<Lesson>() {
            @Override
            public int compare(Lesson a, Lesson b) {
                int x = minutes(a.start), y = minutes(b.start);
                if (x < 0) x = 9999;
                if (y < 0) y = 9999;
                return x != y ? x - y : a.name.compareTo(b.name);
            }
        });
    }

    private static boolean isSuspended(JSONArray remarks, Lesson lesson) {
        return remarkMatch(remarks, lesson, "停课");
    }

    private static boolean isRescheduled(JSONArray remarks, Lesson lesson) {
        return remarkMatch(remarks, lesson, "调课");
    }

    private static boolean remarkMatch(JSONArray remarks, Lesson lesson, String keyword) {
        if (remarks == null) return false;
        for (int i = 0; i < remarks.length(); i++) {
            JSONObject r = remarks.optJSONObject(i);
            if (r == null) continue;
            String name = r.optString("name", "");
            if (name.isEmpty()) continue;
            if (!name.contains(keyword)) continue;
            String target = name.replace(keyword, "").trim();
            if (target.isEmpty()) continue;
            if (!lesson.name.contains(target) && !target.contains(lesson.name)) continue;
            if (weekMatches(r.optString("weeks", ""), lesson.week)) return true;
        }
        return false;
    }

    private static boolean weekMatches(String text, int week) {
        if (text == null || text.trim().isEmpty()) return true;
        if (text.contains("单周") && week % 2 == 0) return false;
        if (text.contains("双周") && week % 2 == 1) return false;
        boolean found = false;
        Matcher range = RANGE.matcher(text);
        while (range.find()) {
            found = true;
            int a = Integer.parseInt(range.group(1)), b = Integer.parseInt(range.group(2));
            if (week >= a && week <= b) return true;
        }
        Matcher num = NUMBER.matcher(text);
        while (num.find()) {
            found = true;
            if (Integer.parseInt(num.group()) == week) return true;
        }
        return !found;
    }

    private static String dateKey(Calendar anchor, int week, int day) {
        // 当前 anchorday 由 week/day 确定；跨周时用 firstMonday 换算更准确，
        // 这里只用于节假日过滤，直接用真实日期即可。
        Calendar c = (Calendar) anchor.clone();
        int delta = day - weekday(c);
        if (delta != 0) c.add(Calendar.DATE, delta);
        return String.format(Locale.CHINA, "%04d%02d%02d",
                c.get(Calendar.YEAR), c.get(Calendar.MONTH) + 1, c.get(Calendar.DAY_OF_MONTH));
    }

    private static Set<String> holidays(JSONObject snapshot) {
        Set<String> out = new HashSet<>();
        JSONArray arr = snapshot.optJSONArray("holidays");
        if (arr == null) arr = snapshot.optJSONArray("holiday");
        if (arr == null) return out;
        for (int i = 0; i < arr.length(); i++) {
            String value = String.valueOf(arr.opt(i)).replace("-", "").trim();
            if (value.length() == 8) out.add(value);
        }
        return out;
    }

    /* ------------------------------------------------------------------ *
     * 数据工具
     * ------------------------------------------------------------------ */
    private static JSONObject loadSnapshot(Context context) {
        String json = WidgetData.snapshot(context);
        if (json == null || json.length() <= 10) return null;
        try {
            JSONObject obj = new JSONObject(json);
            // 用户自己加的日程与教务课程合并，两者使用同一套字体层级
            JSONArray custom = obj.optJSONArray("customEvents");
            if (custom != null && custom.length() > 0) {
                JSONArray courses = obj.optJSONArray("courses");
                if (courses == null) {
                    courses = new JSONArray();
                    obj.put("courses", courses);
                }
                for (int i = 0; i < custom.length(); i++) {
                    JSONObject src = custom.optJSONObject(i);
                    if (src == null) continue;
                    JSONObject item = new JSONObject();
                    Iterator<String> keys = src.keys();
                    while (keys.hasNext()) {
                        String key = keys.next();
                        try { item.put(key, src.opt(key)); } catch (Exception ignored) {}
                    }
                    item.put("custom", true);
                    courses.put(item);
                }
            }
            return obj;
        } catch (Exception e) {
            return null;
        }
    }

    private static String firstMonday(JSONObject snapshot) {
        String value = snapshot.optString("firstMonday", "");
        if (value.isEmpty() && snapshot.optJSONObject("semester") != null) {
            value = snapshot.optJSONObject("semester").optString("first_monday", "");
        }
        return value == null ? "" : value;
    }

    private static JSONArray span(JSONObject clock, String sec) {
        if (clock == null || sec == null || sec.isEmpty()) return null;
        JSONArray pair = clock.optJSONArray(sec);
        if (pair != null && pair.length() >= 2) return pair;
        // 兼容 {sections:{1:[..]}} / {blocks:{"01-02":[..]}} 两种形态
        JSONObject blocks = clock.optJSONObject("blocks");
        if (blocks != null) {
            pair = blocks.optJSONArray(sec);
            if (pair != null && pair.length() >= 2) return pair;
        }
        JSONObject sections = clock.optJSONObject("sections");
        if (sections != null) {
            String first = sec.split("-")[0].trim();
            pair = sections.optJSONArray(first);
            if (pair != null && pair.length() >= 2) return pair;
            try {
                pair = sections.optJSONArray(String.valueOf(Integer.parseInt(first)));
                if (pair != null && pair.length() >= 2) return pair;
            } catch (Exception ignored) {}
        }
        return null;
    }

    private static boolean containsWeek(JSONArray weeks, int week) {
        if (weeks == null) return false;
        for (int i = 0; i < weeks.length(); i++) {
            try {
                if (weeks.getInt(i) == week) return true;
            } catch (Exception ignored) {}
            if (String.valueOf(weeks.opt(i)).equals(String.valueOf(week))) return true;
        }
        return false;
    }

    private static String roomText(Lesson l) {
        String room = l.room == null ? "" : l.room.trim();
        return room.isEmpty() ? "地点未填" : room;
    }

    private static String timeSpan(Lesson l) {
        if (l.start.isEmpty()) return l.sec;
        if (l.end.isEmpty() || l.end.equals(l.start)) return l.start;
        return l.start + "-" + l.end;
    }

    /** 后续课程：时间 + 地点，与效果图一致；没有地点时只显示时间，避免长文本挤掉课程名 */
    private static String shortMeta(Lesson l) {
        String room = l.room == null ? "" : l.room.trim();
        String span = timeSpan(l);
        return room.isEmpty() ? span : span + " " + room;
    }

    private static String text(String value, String fallback) {
        return value == null || value.trim().isEmpty() ? fallback : value.trim();
    }

    private static int minutes(String time) {
        if (time == null) return -1;
        try {
            String[] p = time.trim().split(":");
            if (p.length < 2) return -1;
            return Integer.parseInt(p[0]) * 60 + Integer.parseInt(p[1]);
        } catch (Exception e) {
            return -1;
        }
    }

    private static int nowMinutes() {
        Calendar c = Calendar.getInstance();
        return c.get(Calendar.HOUR_OF_DAY) * 60 + c.get(Calendar.MINUTE);
    }

    private static int weekday(Calendar calendar) {
        int w = calendar.get(Calendar.DAY_OF_WEEK);
        return w == Calendar.SUNDAY ? 7 : w - 1;
    }

    private static boolean sameDay(Calendar a, Calendar b) {
        return a.get(Calendar.YEAR) == b.get(Calendar.YEAR)
                && a.get(Calendar.DAY_OF_YEAR) == b.get(Calendar.DAY_OF_YEAR);
    }

    private static Calendar parseDay(String yyyymmdd) {
        if (yyyymmdd == null || yyyymmdd.length() != 8) return null;
        try {
            Calendar c = Calendar.getInstance();
            c.setTime(new SimpleDateFormat("yyyyMMdd", Locale.CHINA).parse(yyyymmdd));
            c.set(Calendar.HOUR_OF_DAY, 0);
            c.set(Calendar.MINUTE, 0);
            c.set(Calendar.SECOND, 0);
            c.set(Calendar.MILLISECOND, 0);
            return c;
        } catch (Exception e) {
            return null;
        }
    }

    private static int weekNumber(String firstMonday, Calendar day) {
        Calendar base = parseDay(firstMonday);
        if (base == null) return 1;
        long diff = day.getTimeInMillis() - base.getTimeInMillis();
        return Math.max(1, (int) (diff / 86400000L / 7) + 1);
    }
}
