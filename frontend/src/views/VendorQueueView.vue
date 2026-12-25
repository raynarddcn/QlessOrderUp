<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import { api } from '@/api/client'
import AppButton from '@/components/ui/AppButton.vue'
import AppDialog from '@/components/ui/AppDialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import TicketCard, { type QueueTicket } from '@/components/TicketCard.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'
import { useRealtimeStore } from '@/stores/realtime'

const i18n = useI18nStore()
const catalog = useCatalogStore()
const realtime = useRealtimeStore()

const tickets = ref<QueueTicket[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const busyId = ref<number | null>(null)
const noShowFor = ref<QueueTicket | null>(null)
const noShowReason = ref('')

const groups = computed(() => ({
  waiting: tickets.value.filter((ticket) => ['paid', 'cash_due'].includes(ticket.status)),
  cooking: tickets.value.filter((ticket) => ticket.status === 'cooking'),
  ready: tickets.value.filter((ticket) => ticket.status === 'ready'),
  done: tickets.value.filter((ticket) => ['picked_up', 'no_show'].includes(ticket.status)),
}))

const SECTIONS = [
  { key: 'waiting', title: 'queue.waiting' },
  { key: 'cooking', title: 'queue.cooking' },
  { key: 'ready', title: 'queue.ready' },
] as const

async function load(): Promise<void> {
  loading.value = true
  try {
    const stallId = catalog.selectedStallId
    const query = stallId ? `?stall_id=${stallId}` : ''
    tickets.value = await api.get<QueueTicket[]>(`/api/vendor/queue${query}`)
    error.value = null
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    loading.value = false
  }
}

async function move(ticket: QueueTicket, status: string): Promise<void> {
  busyId.value = ticket.id
  error.value = null
  try {
    await api.patch(`/api/vendor/tickets/${ticket.id}/status`, { status })
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busyId.value = null
  }
}

async function confirmNoShow(): Promise<void> {
  if (!noShowFor.value) return
  busyId.value = noShowFor.value.id
  error.value = null
  try {
    await api.post(`/api/vendor/tickets/${noShowFor.value.id}/no-show`, {
      reason: noShowReason.value,
    })
    noShowFor.value = null
    noShowReason.value = ''
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busyId.value = null
  }
}

let stop: (() => void) | null = null

onMounted(async () => {
  await catalog.loadVendorStalls()
  await load()
  // The queue follows the tickets as they move.
  stop = realtime.on((payload) => {
    if (payload.event === 'ticket.status') void load()
  })
})

watch(() => catalog.selectedStallId, () => void load())

onUnmounted(() => stop?.())
</script>

<template>
  <section class="space-y-5">
    <PageHeader :title="i18n.t('vendor.queue')" :description="i18n.t('queue.hint')">
      <AppButton size="sm" variant="secondary" :loading="loading" @click="load">
        {{ i18n.t('common.retry') }}
      </AppButton>
    </PageHeader>

    <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{{ error }}</p>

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
      <template v-if="groups[section.key].length">
        <h2 class="flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-ink-500">
          {{ i18n.t(section.title) }}
          <span class="rounded-full bg-ink-100 px-2 py-0.5 text-xs text-ink-600">
            {{ groups[section.key].length }}
          </span>
        </h2>

        <div class="grid gap-3 lg:grid-cols-2">
          <TicketCard
            v-for="ticket in groups[section.key]"
            :key="ticket.id"
            :ticket="ticket"
            @move="(status) => move(ticket, status)"
            @no-show="noShowFor = ticket"
          />
        </div>
      </template>
    </div>

    <!-- The no-show confirmation -->
    <AppDialog
      :open="noShowFor !== null"
      :title="i18n.t('queue.noShow')"
      :description="i18n.t('queue.noShowConfirm')"
      @close="noShowFor = null"
    >
      <template #actions="{ close }">
        <AppButton variant="secondary" size="sm" @click="close()">
          {{ i18n.t('common.cancel') }}
        </AppButton>
        <AppButton variant="danger" size="sm" @click="confirmNoShow">
          {{ i18n.t('common.confirm') }}
        </AppButton>
      </template>
    </AppDialog>
  </section>
</template>
