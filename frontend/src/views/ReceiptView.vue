<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { api } from '@/api/client'
import AppBadge from '@/components/ui/AppBadge.vue'
import StatusPill from '@/components/ui/StatusPill.vue'
import { useMoney } from '@/composables/useMoney'
import { useI18nStore } from '@/stores/i18n'
import { useNotificationStore } from '@/stores/notifications'
import { useRealtimeStore } from '@/stores/realtime'

interface TicketItem {
  name_en: string
  name_zh: string
  quantity: number
  unit_price_twd: number
  options: { id: number; name_en: string; name_zh: string; price_delta_twd: number }[]
}

interface Ticket {
  id: number
  stall_id: number
  stall_name_en: string
  stall_name_zh: string
  status: string
  total_twd: number
  pickup_number: number | null
  pickup_label: string | null
  items: TicketItem[]
}

interface Order {
  code: string
  canteen_name_en: string
  canteen_name_zh: string
  payment_method: string
  payment_status: string
  total_twd: number
  hold_seconds_left: number
  created_at: string | null
  tickets: Ticket[]
}

const route = useRoute()
const i18n = useI18nStore()
const realtime = useRealtimeStore()
const notifications = useNotificationStore()
const { format } = useMoney()

const order = ref<Order | null>(null)
const error = ref<string | null>(null)
let stop: (() => void) | null = null

const code = computed(() => String(route.params.code ?? ''))

const STATUS_TONE: Record<string, 'neutral' | 'success' | 'warning' | 'danger' | 'info'> = {
  pending: 'neutral',
  paid: 'info',
  cash_due: 'info',
  cooking: 'warning',
  ready: 'success',
  picked_up: 'success',
  no_show: 'danger',
  cancelled: 'neutral',
}

async function load(): Promise<void> {
  try {
    order.value = await api.get<Order>(`/api/orders/${code.value}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
}

onMounted(async () => {
  await load()
  // The customer has an order now, so it is a good moment to ask for the
  // notification permission.
  void notifications.askPermission()
  // The ticket statuses follow along live.
  stop = realtime.on((payload) => {
    if (payload.event === 'ticket.status' || payload.event === 'order.paid') void load()
  })
})

onUnmounted(() => stop?.())
</script>

<template>
  <section class="mx-auto max-w-lg space-y-5">
    <RouterLink to="/orders" class="text-sm font-medium text-brand-700 hover:text-brand-800">
      &larr; {{ i18n.t('order.history') }}
    </RouterLink>

    <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{{ error }}</p>

    <template v-if="order">
      <!-- The pickup number is the biggest thing on the screen -->
      <div class="card overflow-hidden">
        <div
          v-for="ticket in order.tickets"
          :key="ticket.id"
          class="border-b border-ink-100 p-5 text-center last:border-b-0"
        >
          <p class="text-xs font-medium uppercase tracking-wide text-ink-500">
            {{ i18n.t('order.pickupNumber') }}
          </p>
          <p class="mt-1 text-5xl font-bold tabular-nums tracking-tight text-ink-900">
            {{ ticket.pickup_label ?? '—' }}
          </p>
          <p class="mt-1 text-sm text-ink-500">
            {{ i18n.pick(ticket.stall_name_en, ticket.stall_name_zh) }}
          </p>
          <div class="mt-2 flex justify-center">
            <StatusPill
              :tone="STATUS_TONE[ticket.status] ?? 'neutral'"
              :label="i18n.t(`order.status.${ticket.status}`)"
            />
          </div>
        </div>
      </div>

      <!-- What was ordered -->
      <div class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('order.items') }}</h2>

        <div v-for="ticket in order.tickets" :key="ticket.id" class="mt-3 space-y-2">
          <p class="text-xs font-medium text-ink-500">
            {{ i18n.pick(ticket.stall_name_en, ticket.stall_name_zh) }}
          </p>
          <div
            v-for="(item, index) in ticket.items"
            :key="index"
            class="flex items-baseline justify-between gap-3 text-sm"
          >
            <span class="min-w-0 text-ink-700">
              {{ item.quantity }} × {{ i18n.pick(item.name_en, item.name_zh) }}
              <span v-if="item.options.length" class="text-xs text-ink-500">
                ({{ item.options.map((o) => i18n.pick(o.name_en, o.name_zh)).join(', ') }})
              </span>
            </span>
            <span class="shrink-0 tabular-nums text-ink-600">
              {{ format(item.unit_price_twd * item.quantity) }}
            </span>
          </div>
        </div>

        <div class="mt-4 flex items-baseline justify-between border-t border-ink-100 pt-3">
          <span class="text-sm font-medium text-ink-700">{{ i18n.t('common.total') }}</span>
          <span class="text-lg font-semibold tabular-nums text-ink-900">
            {{ format(order.total_twd) }}
          </span>
        </div>
      </div>

      <!-- The order itself -->
      <div class="card space-y-2 p-4 text-sm">
        <div class="flex items-center justify-between">
          <span class="text-ink-500">{{ i18n.t('order.code') }}</span>
          <span class="font-mono font-medium text-ink-900">{{ order.code }}</span>
        </div>
        <div class="flex items-center justify-between">
          <span class="text-ink-500">{{ i18n.t('common.status') }}</span>
          <AppBadge :tone="order.payment_status === 'paid' ? 'success' : 'warning'">
            {{ i18n.t(`order.status.${order.payment_status}`) }}
          </AppBadge>
        </div>
        <div class="flex items-center justify-between">
          <span class="text-ink-500">{{ i18n.t('checkout.how') }}</span>
          <span class="font-medium text-ink-900">
            {{ order.payment_method === 'linepay' ? 'LINE Pay' : i18n.t('checkout.cash') }}
          </span>
        </div>
      </div>
    </template>
  </section>
</template>
