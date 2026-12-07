/**
 * 小组件点击回传：原生插件读取 Intent 里的目标 key，
 * 返回本次点击对应的课程或当天课表，App 据此跳到对应内容。
 */
import { s, loadWeek } from '../state'

export async function consumeWidgetTarget() {
  const bridge = typeof window !== 'undefined'
    ? window.Capacitor?.Plugins?.WidgetBridge : null
  if (!bridge || typeof bridge.consumeTarget !== 'function') return null

  try {
    const res = await bridge.consumeTarget()
    const target = res?.target
    if (!target) return null

    s.tab = 'week'
    const week = Number(target.week) || s.week
    await loadWeek(week)
    s.widgetTarget = target
    return target
  } catch (e) {
    return null
  }
}
