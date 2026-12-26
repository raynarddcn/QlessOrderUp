<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'

import { api } from '@/api/client'
import VendorShell from '@/components/layout/VendorShell.vue'
import TicketCard, { type QueueTicket } from '@/components/TicketCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'
import { useRealtimeStore } from '@/stores/realtime'

/**
 * The vendor's orders.
 *
 * Only the orders that have been paid for (or are cash on the way) are
 * here — an unpaid order is not the kitchen's business yet.
 */
const catalog = useCatalogStore()
const realtime = useRealtimeStore()
const i18n = useI18nStore()

const tickets = ref<QueueTicket[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

const SECTIONS = computed(() => [
  {
    key: 'new',
    title: i18n.t('queue.new'),
    items: tickets.value.filter((ticket) => ['paid', 'cash_due'].includes(ticket.status)),
  },
  {
    key: 'cooking',
    title: i18n.t('queue.cooking'),
    items: tickets.value.filter((ticket) => ticket.status === 'cooking'),
  },
  {
    key: 'ready',
    title: i18n.t('queue.ready'),
    items: tickets.value.filter((ticket) => ticket.status === 'ready'),
  },
  {
    key: 'done',
    title: i18n.t('queue.done'),
    items: tickets.value.filter((ticket) => ['picked_up', 'no_show'].includes(ticket.status)),
  },
])

async function load(): Promise<void> {
  loading.value = true
  try {
    await catalog.loadVendorStalls()
    tickets.value = await api.get<QueueTicket[]>('/api/vendor/queue')
    error.value = null
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    loading.value = false
  }
}

async function move(ticket: QueueTicket, status: string): Promise<void> {
  await api.patch(`/api/vendor/tickets/${ticket.id}/status`, { status })
  await load()
}

let stop: (() => void) | null = null

onMounted(async () => {
  await load()
  stop = realtime.on((payload) => {
    if (payload.event === 'ticket.status') void load()
  })
})

onUnmounted(() => stop?.())
</script>

<template>
  <VendorShell>
    <div class="space-y-5">
      <PageHeader :title="i18n.t('vendor.queue')" :description="i18n.t('queue.hint')">
        <AppButton size="sm" variant="secondary" :loading="loading" @click="load">
          {{ i18n.t('common.retry') }}
        </AppButton>
      </PageHeader>

      <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>

      <p v-if="loading && tickets.length === 0" class="text-sm text-ink-500">
        {{ i18n.t('common.loading') }}
      </p>

      <EmptyState
        v-else-if="tickets.length === 0"
        :title="i18n.t('queue.empty')"
        :description="i18n.t('queue.emptyHint')"
        icon="🧾"
      />

      <div v-for="section in SECTIONS" :key="section.key" class="space-y-3">
        <template v-if="section.items.length">
          <h2 class="flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-ink-500">
            {{ section.title }}
            <span class="rounded-full bg-ink-100 px-2 py-0.5 text-xs text-ink-600">
              {{ section.items.length }}
            </span>
          </h2>

          <div class="grid gap-3 xl:grid-cols-2">
            <TicketCard
              v-for="ticket in section.items"
              :key="ticket.id"
              :ticket="ticket"
              @move="(status) => move(ticket, status)"
            />
          </div>
        </template>
      </div>
    </div>
  </VendorShell>
</template>
