import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api } from '@/api/client'

export interface AppNotification {
  id: number
  type: string
  title_en: string
  title_zh: string
  body_en: string
  body_zh: string
  order_id: number | null
  ticket_id: number | null
  is_read: boolean
  created_at: string | null
}

/**
 * The notifications of the signed-in customer.
 *
 * The browser permission is asked for **once**, after the first order -- a
 * customer is asked for nothing before they have something to be told.
 */
export const useNotificationStore = defineStore('notifications', () => {
  const items = ref<AppNotification[]>([])
  const permission = ref<NotificationPermission>(
    typeof Notification === 'undefined' ? 'denied' : Notification.permission,
  )
  const asked = ref(false)

  const canAsk = computed(() => permission.value === 'default')

  async function load(): Promise<void> {
    try {
      items.value = await api.get<AppNotification[]>('/api/notifications')
    } catch {
      /* the notifications are not important enough to shout about */
    }
  }

  /** Ask the browser for permission, once. */
  async function askPermission(): Promise<void> {
    if (asked.value || typeof Notification === 'undefined') return
    if (permission.value !== 'default') return
    asked.value = true
    try {
      permission.value = await Notification.requestPermission()
    } catch {
      permission.value = 'denied'
    }
  }

  /** Show a system notification, if the browser allows it. */
  function show(notification: AppNotification, lang: 'en' | 'zh_TW'): void {
    items.value = [notification, ...items.value].slice(0, 50)
    if (typeof Notification === 'undefined' || permission.value !== 'granted') return

    const title = lang === 'zh_TW' ? notification.title_zh : notification.title_en
    const body = lang === 'zh_TW' ? notification.body_zh : notification.body_en
    try {
      new Notification(title, { body, tag: `orderup-${notification.id}` })
    } catch {
      /* some browsers refuse notifications outside a service worker */
    }
  }

  return { items, permission, asked, canAsk, load, askPermission, show }
})
