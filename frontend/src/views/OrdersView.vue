<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '@/api/client'
import AppBadge from '@/components/ui/AppBadge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useMoney } from '@/composables/useMoney'
import { useI18nStore } from '@/stores/i18n'

/**
 * The orders: the ones that are still running first, with their pickup
 * numbers and the steps they have been through, then the history.
 */
interface Ticket {
  id: number
  status: string
  pickup_label: string | null
  stall_name_en: string
  stall_name_zh: string
}

interface OrderSummary {
  code: string
  created_at: string | null
  total_twd: number
  payment_method: string
  payment_status: string
  tickets: Ticket[]
}

const i18n = useI18nStore()
const { format } = useMoney()

const orders = ref<OrderSummary[]>([])
const loading = ref(true)

const FINISHED = ['picked_up', 'no_show']

const active = computed(() =>
  orders.value.filter((order) => order.tickets.some((ticket) => !FINISHED.includes(ticket.status))),
)

const history = computed(() =>
  orders.value.filter((order) => order.tickets.every((ticket) => FINISHED.includes(ticket.status))),
)

/** The spending, this month and all time. */
const spending = computed(() => {
  const now = new Date()
  let month = 0
  let total = 0
  for (const order of orders.value) {
    if (!order.created_at) continue
    const when = new Date(order.created_at)
    total += order.total_twd
    if (
      when.getFullYear() === now.getFullYear() &&
      when.getMonth() === now.getMonth()
    ) {
      month += order.total_twd
    }
  }
  return { month, total }
})

function day(iso: string | null): string {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString(i18n.isZh ? 'zh-TW' : 'en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  })
}

const STEPS = ['paid', 'cooking', 'ready', 'picked_up']

function stepState(ticket: Ticket, step: string): 'done' | 'now' | 'todo' {
  if (ticket.status === 'no_show') return 'todo'
  if (ticket.status === 'cash_due') return step === 'paid' ? 'now' : 'todo'
  const index = STEPS.indexOf(ticket.status)
  const stepIndex = STEPS.indexOf(step)
  if (index < 0) return 'todo'
  if (stepIndex < index) return 'done'
  if (stepIndex === index) return 'now'
  return 'todo'
}

onMounted(async () => {
  try {
    orders.value = await api.get<OrderSummary[]>('/api/orders')
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section class="space-y-4">
    <!-- The spending -->
    <div class="card p-5">
      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p class="text-xs font-semibold uppercase tracking-wide text-ink-500">
            {{ i18n.t('order.spendingMonth') }}
          </p>
          <p class="mt-1 text-3xl font-bold tabular-nums text-ink-900">
            {{ format(spending.month) }}
          </p>
        </div>
        <div class="text-right">
          <p class="text-xs font-semibold uppercase tracking-wide text-ink-500">
            {{ i18n.t('order.spendingAll') }}
          </p>
          <p class="mt-1 text-xl font-semibold tabular-nums text-ink-700">
            {{ format(spending.total) }}
          </p>
        </div>
      </div>
    </div>

    <p v-if="loading" class="text-[15px] text-ink-500">{{ i18n.t('common.loading') }}</p>

    <!-- The orders that are running -->
    <div v-for="order in active" :key="order.code" class="card p-5">
      <div class="flex items-baseline justify-between gap-3">
        <p class="font-mono text-sm text-ink-500">{{ order.code }}</p>
        <p class="text-sm text-ink-500">{{ day(order.created_at) }}</p>
      </div>

      <div
        v-for="ticket in order.tickets"
        :key="ticket.id"
        class="mt-4 flex flex-wrap items-center gap-4 border-t border-ink-100 pt-4"
      >
        <p class="text-4xl font-bold tabular-nums text-ink-900">
          {{ ticket.pickup_label ?? '—' }}
        </p>

        <div class="min-w-0 flex-1">
          <p class="truncate font-medium text-ink-900">
            {{ i18n.pick(ticket.stall_name_en, ticket.stall_name_zh) }}
          </p>
          <div class="mt-1.5 flex flex-wrap items-center gap-1.5">
            <span
              v-for="step in STEPS"
              :key="step"
              class="rounded-full px-2 py-0.5 text-xs font-medium"
              :class="{
                'bg-emerald-100 text-emerald-800': stepState(ticket, step) === 'done',
                'bg-brand-600 text-white': stepState(ticket, step) === 'now',
                'bg-ink-100 text-ink-500': stepState(ticket, step) === 'todo',
              }"
            >
              {{ i18n.t(`order.status.${step}`) }}
            </span>
            <AppBadge v-if="ticket.status === 'cash_due'" tone="warning">
              {{ i18n.t('order.status.cash_due') }}
            </AppBadge>
          </div>
        </div>
      </div>

      <RouterLink
        :to="`/orders/${order.code}`"
        class="mt-4 inline-block text-sm font-medium text-brand-700 hover:underline"
      >
        {{ i18n.t('order.viewReceipt') }}
      </RouterLink>
    </div>

    <!-- The history -->
    <div v-if="history.length" class="space-y-2">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-ink-500">
        {{ i18n.t('order.history') }}
      </h2>

      <RouterLink
        v-for="order in history"
        :key="order.code"
        :to="`/orders/${order.code}`"
        class="card flex items-center justify-between gap-3 p-3 transition hover:shadow-lift"
      >
        <div class="min-w-0">
          <p class="truncate text-[15px] font-medium text-ink-900">
            {{ order.tickets.map((ticket) => i18n.pick(ticket.stall_name_en, ticket.stall_name_zh)).join(', ') }}
          </p>
          <p class="font-mono text-xs text-ink-500">{{ order.code }} · {{ day(order.created_at) }}</p>
        </div>
        <span class="shrink-0 tabular-nums text-ink-700">{{ format(order.total_twd) }}</span>
      </RouterLink>
    </div>

    <EmptyState
      v-if="!loading && orders.length === 0"
      :title="i18n.t('order.none')"
      :description="i18n.t('order.noneHint')"
      icon="🧾"
    >
      <RouterLink
        to="/"
        class="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white"
      >
        {{ i18n.t('nav.canteens') }}
      </RouterLink>
    </EmptyState>
  </section>
</template>
