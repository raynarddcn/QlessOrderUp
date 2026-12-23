import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface LiveEvent {
  event: string
  channel: string
  data: Record<string, unknown>
}

type Listener = (payload: LiveEvent) => void

/**
 * Server-Sent Events connection.
 *
 * The browser reconnects on its own, but we also retry explicitly with a
 * backoff so that a sleeping laptop or a restarted backend recovers without a
 * page reload.
 */
export const useRealtimeStore = defineStore('realtime', () => {
  const connected = ref(false)
  const lastEvent = ref<LiveEvent | null>(null)
  const listeners = new Set<Listener>()

  let source: EventSource | null = null
  let retry = 0
  let timer: number | undefined

  const EVENT_NAMES = [
    'stock.updated',
    'menu.updated',
    'slot.updated',
    'ticket.status',
    'order.paid',
    'group.updated',
    'notification',
  ]

  function connect(): void {
    if (source) return
    source = new EventSource('/api/events', { withCredentials: true })

    source.onopen = () => {
      connected.value = true
      retry = 0
    }

    source.onerror = () => {
      connected.value = false
      source?.close()
      source = null
      retry += 1
      const delay = Math.min(1000 * 2 ** retry, 30000)
      window.clearTimeout(timer)
      timer = window.setTimeout(connect, delay)
    }

    for (const name of EVENT_NAMES) {
      source.addEventListener(name, (raw) => {
        let payload: LiveEvent = { event: name, channel: '', data: {} }
        try {
          const parsed = JSON.parse((raw as MessageEvent).data) as Record<string, unknown>
          const data = (parsed.data ?? {}) as Record<string, unknown>
          payload = { event: name, channel: String(parsed.channel ?? ''), data }
        } catch {
          /* keep the default payload */
        }
        lastEvent.value = payload
        for (const listener of listeners) listener(payload)
      })
    }
  }

  function disconnect(): void {
    window.clearTimeout(timer)
    source?.close()
    source = null
    connected.value = false
  }

  function on(listener: Listener): () => void {
    listeners.add(listener)
    return () => listeners.delete(listener)
  }

  return { connected, lastEvent, connect, disconnect, on }
})
