/* Web Push 接收端：服务端推过来就在这里弹通知 */
self.addEventListener('push', (event) => {
  let data = {}
  try {
    data = event.data ? event.data.json() : {}
  } catch (e) {
    data = { title: '上课提醒', body: event.data ? event.data.text() : '' }
  }
  const title = data.title || '上课提醒'
  const options = {
    body: data.body || '',
    tag: data.tag || 'class-reminder',
    icon: 'icon.svg',
    badge: 'icon.svg',
    renotify: true,
    data: { url: data.url || '/' }
  }
  event.waitUntil(self.registration.showNotification(title, options))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const url = (event.notification.data && event.notification.data.url) || '/'
  event.waitUntil(
    self.clients
      .matchAll({ type: 'window', includeUncontrolled: true })
      .then((list) => {
        for (const c of list) {
          if ('focus' in c) {
            if ('navigate' in c) c.navigate(url)
            return c.focus()
          }
        }
        return self.clients.openWindow(url)
      })
  )
})
