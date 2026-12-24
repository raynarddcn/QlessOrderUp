<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '@/api/client'
import AppBadge from '@/components/ui/AppBadge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useMoney } from '@/composables/useMoney'
import { useI18nStore } from '@/stores/i18n'

interface OrderSummary {
  code: string
  canteen_name_en: string
  canteen_name_zh: string
  payment_status: string
  status: string
  total_twd: number
  created_at: string | null
  tickets: { id: number; status: string; pickup_label: string | null }[]
}

const i18n = useI18nStore()
const { format } = useMoney()

const orders = ref<OrderSummary[]>([])
const spending = ref({ total_twd: 0, order_count: 0 })
const loading = ref(true)

async function load(): Promise<void> {
  loading.value = true
  try {
    const [history, total] = await Promise.all([
      api.get<OrderSummary[]>('/api/orders'),
      api.get<{ total_twd: number; order_count: number }>('/api/orders/spending'),
    ])
    orders.value = history
    spending.value = total
  } finally {
    loading.value = false
  }
}

function day(iso: string | null): string {
  if (!iso) return ''
  const date = new Date(iso)
  return date.toLocaleDateString(i18n.isZh ? 'zh-TW' : 'en-GB', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

onMounted(load)
</script>

<template>
  <section class="space-y-5">
    <PageHeader :title="i18n.t('order.history')" />

    <div class="card p-5">
      <p class="text-xs font-medium uppercase tracking-wide text-ink-500">
        {{ i18n.t('order.spending') }}
      </p>
      <p class="mt-1 text-3xl font-bold tabular-nums text-ink-900">{{ format(spending.total_twd) }}</p>
      <p class="mt-1 text-xs text-ink-500">
        {{ i18n.t('order.spendingCount', { count: spending.order_count }) }}
      </p>
    </div>

    <p v-if="loading" class="text-sm text-ink-500">{{ i18n.t('common.loading') }}</p>

    <EmptyState
      v-else-if="orders.length === 0"
      :title="i18n.t('order.none')"
      :description="i18n.t('order.noneHint')"
      icon="🧾"
    />

    <div v-else class="space-y-3">
      <RouterLink
        v-for="order in orders"
        :key="order.code"
        :to="`/orders/${order.code}`"
        class="card flex items-center justify-between gap-3 p-4 transition hover:shadow-lift"
      >
        <div class="min-w-0">
          <p class="truncate text-sm font-medium text-ink-900">
            {{ i18n.pick(order.canteen_name_en, order.canteen_name_zh) }}
          </p>
          <p class="mt-0.5 font-mono text-xs text-ink-500">{{ order.code }}</p>
          <p class="mt-0.5 text-xs text-ink-400">{{ day(order.created_at) }}</p>
        </div>

        <div class="flex shrink-0 flex-col items-end gap-1.5">
          <span class="text-base font-semibold tabular-nums text-ink-900">
            {{ format(order.total_twd) }}
          </span>
          <AppBadge :tone="order.payment_status === 'paid' ? 'success' : 'warning'">
            {{ i18n.t(`order.status.${order.payment_status}`) }}
          </AppBadge>
          <span v-if="order.tickets[0]?.pickup_label" class="text-xs tabular-nums text-ink-500">
            {{ order.tickets[0].pickup_label }}
          </span>
        </div>
      </RouterLink>
    </div>
  </section>
</template>
