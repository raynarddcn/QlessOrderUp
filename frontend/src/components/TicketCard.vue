<script setup lang="ts">
import { computed } from 'vue'

import AppButton from '@/components/ui/AppButton.vue'
import StatusPill from '@/components/ui/StatusPill.vue'
import { useMoney } from '@/composables/useMoney'
import { useI18nStore } from '@/stores/i18n'

export interface QueueTicket {
  id: number
  order_id: number
  order_code: string
  status: string
  payment_method: string
  payment_status: string
  total_twd: number
  pickup_number: number | null
  pickup_label: string | null
  pickup_at: string | null
  no_show_earliest_at: string | null
  can_mark_no_show: boolean
  created_at: string | null
  customer: { name: string; is_new: boolean; no_show_count: number }
  items: {
    name_en: string
    name_zh: string
    quantity: number
    options: { id: number; name_en: string; name_zh: string; price_delta_twd: number }[]
    /** Who ordered this line, when somebody else paid for it. */
    ordered_by?: string | null
  }[]
}

const props = defineProps<{ ticket: QueueTicket }>()
const emit = defineEmits<{ move: [status: string]; noShow: [] }>()

const i18n = useI18nStore()
const { format } = useMoney()

const TONE: Record<string, 'neutral' | 'success' | 'warning' | 'danger' | 'info'> = {
  pending: 'neutral',
  paid: 'info',
  cash_due: 'info',
  cooking: 'warning',
  ready: 'success',
  picked_up: 'success',
  no_show: 'danger',
}

const nextStatus = computed(() => {
  switch (props.ticket.status) {
    case 'paid':
    case 'cash_due':
      return 'cooking'
    case 'cooking':
      return 'ready'
    case 'ready':
      return 'picked_up'
    default:
      return null
  }
})

const nextLabel = computed(() => {
  switch (nextStatus.value) {
    case 'cooking':
      return i18n.t('queue.startCooking')
    case 'ready':
      return i18n.t('queue.markReady')
    case 'picked_up':
      return i18n.t('queue.markPickedUp')
    default:
      return ''
  }
})

const pickupTime = computed(() => {
  if (!props.ticket.pickup_at) return ''
  return new Date(props.ticket.pickup_at).toLocaleTimeString(i18n.isZh ? 'zh-TW' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
  })
})
</script>

<template>
  <article class="card overflow-hidden">
    <div class="flex items-start gap-4 p-4">
      <!-- The pickup number is what the vendor calls out -->
      <div
        class="flex size-16 shrink-0 flex-col items-center justify-center rounded-2xl bg-ink-900 text-white"
      >
        <span class="text-xl font-bold leading-none tabular-nums">
          {{ ticket.pickup_number ?? '—' }}
        </span>
        <span class="mt-0.5 text-[10px] uppercase tracking-wide opacity-70">pickup</span>
      </div>

      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-2">
          <h3 class="font-medium text-ink-900">{{ ticket.customer.name }}</h3>
          <StatusPill :tone="TONE[ticket.status] ?? 'neutral'">
            {{ i18n.t(`order.status.${ticket.status}`) }}
          </StatusPill>
          <StatusPill v-if="ticket.payment_method === 'cash'" tone="warning">
            {{ i18n.t('order.status.cash_due') }}
          </StatusPill>
          <span
            v-if="ticket.customer.no_show_count > 0"
            class="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800"
          >
            {{ i18n.t('queue.noShows', { count: ticket.customer.no_show_count }) }}
          </span>
        </div>

        <p class="mt-1 font-mono text-xs text-ink-500">{{ ticket.order_code }}</p>

        <ul class="mt-2 space-y-1">
          <li v-for="(item, index) in ticket.items" :key="index" class="text-sm text-ink-700">
            <!--
              A group order where the host pays for everybody has one
              ticket with all the dishes on it, so each line says whose it
              is -- the vendor bags them by name.
            -->
            <span
              v-if="item.ordered_by"
              class="mr-1 rounded bg-ink-100 px-1.5 py-0.5 text-xs font-medium text-ink-600"
            >
              {{ item.ordered_by }}
            </span>
            <span class="font-medium">{{ item.quantity }} ×</span>
            {{ i18n.pick(item.name_en, item.name_zh) }}
            <span v-if="item.options.length" class="text-xs text-ink-500">
              ({{ item.options.map((o) => i18n.pick(o.name_en, o.name_zh)).join(', ') }})
            </span>
          </li>
        </ul>

        <p class="mt-2 text-xs text-ink-500">
          {{ i18n.t('queue.pickedFor', { time: pickupTime }) }}
          · {{ format(ticket.total_twd) }}
        </p>
      </div>
    </div>

    <!-- The actions -->
    <div class="flex flex-wrap items-center gap-2 border-t border-ink-100 bg-ink-50 px-4 py-3">
      <AppButton
        v-if="nextStatus"
        size="sm"
        :disabled="ticket.status === 'picked_up' || ticket.status === 'no_show'"
        @click="emit('move', nextStatus)"
      >
        {{ nextLabel }}
      </AppButton>

      <AppButton
        v-if="ticket.status === 'cash_due'"
        size="sm"
        variant="ghost"
        :disabled="!ticket.can_mark_no_show"
        :title="ticket.can_mark_no_show ? '' : i18n.t('queue.noShowTooEarly')"
        @click="emit('noShow')"
      >
        {{ i18n.t('queue.noShow') }}
      </AppButton>

      <span
        v-if="ticket.status === 'cash_due' && !ticket.can_mark_no_show"
        class="text-xs text-ink-500"
      >
        {{ i18n.t('queue.noShowTooEarly') }}
      </span>
    </div>
  </article>
</template>
