<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '@/api/client'
import type { Canteen, StallSummary } from '@/api/types'
import DishImage from '@/components/DishImage.vue'
import SkeletonCard from '@/components/ui/SkeletonCard.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'
import { useSessionStore } from '@/stores/session'

/**
 * The home screen: the active order, and then the canteens -- each with
 * the name and the stalls inside it.
 */
const catalog = useCatalogStore()
const session = useSessionStore()
const i18n = useI18nStore()

interface OrderSummary {
  code: string
  status: string
  tickets: { id: number; status: string; pickup_label: string | null }[]
}

const orders = ref<OrderSummary[]>([])

onMounted(async () => {
  await catalog.loadCanteens()
  if (session.user) {
    try {
      orders.value = await api.get<OrderSummary[]>('/api/orders')
    } catch {
      /* the strip is a nicety, not a reason to fail the page */
    }
  }
})

const canteens = computed<Canteen[]>(() => catalog.canteens)

/** The order that is still running, if there is one. */
const activeOrder = computed(() =>
  orders.value.find((order) =>
    order.tickets.some((ticket) => !['picked_up', 'no_show'].includes(ticket.status)),
  ),
)

const activeLabel = computed(() => {
  const order = activeOrder.value
  if (!order) return ''
  const ticket = order.tickets.find((entry) => !['picked_up', 'no_show'].includes(entry.status))
  const status = ticket ? i18n.t(`order.status.${ticket.status}`) : ''
  return `${ticket?.pickup_label ?? order.code} · ${status}`
})

/** The canteens, with the stalls inside each one. */
const visibleCanteens = computed(() =>
  canteens.value
    .map((canteen) => ({ canteen, stalls: canteen.stalls }))
    .filter((entry) => entry.stalls.length > 0),
)

function pickTime(stall: StallSummary): string {
  if (!stall.next_slot_at) return ''
  return new Date(stall.next_slot_at).toLocaleTimeString(i18n.isZh ? 'zh-TW' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
  })
}
</script>

<template>
  <section class="space-y-4">
    <!-- The active order -->
    <RouterLink
      v-if="activeOrder"
      :to="`/orders/${activeOrder.code}`"
      class="flex items-center justify-between gap-3 rounded-xl bg-ink-900 px-4 py-3 text-white transition hover:bg-ink-800"
    >
      <span class="truncate text-sm font-medium">{{ activeLabel }}</span>
      <span class="shrink-0 text-xs opacity-70">{{ i18n.t('order.view') }}</span>
    </RouterLink>

    <!-- The canteens, and the stalls in each one -->
    <div v-if="catalog.loading" class="space-y-3">
      <SkeletonCard v-for="index in 4" :key="index" :lines="1" />
    </div>

    <div v-for="entry in visibleCanteens" :key="entry.canteen.id" class="space-y-2">
      <h2 class="text-lg font-semibold tracking-tight text-ink-900">
        {{ i18n.pick(entry.canteen.name_en, entry.canteen.name_zh) }}
      </h2>

      <div class="space-y-2 pt-1">
        <RouterLink
          v-for="stall in entry.stalls"
          :key="stall.id"
          :to="`/stalls/${stall.id}`"
          class="card flex items-center gap-3 p-3 transition hover:shadow-lift"
        >
          <DishImage
            class="w-20 shrink-0"
            :src="stall.image_url"
            :id="stall.id"
            :alt="i18n.pick(stall.name_en, stall.name_zh)"
            :seed="stall.name_en"
            ratio="square"
            rounded="rounded-xl"
          />

          <div class="min-w-0 flex-1">
            <p class="truncate font-medium text-ink-900">
              {{ i18n.pick(stall.name_en, stall.name_zh) }}
            </p>
            <p class="truncate text-[15px] text-ink-500">
              {{ i18n.pick(entry.canteen.name_en, entry.canteen.name_zh) }}
            </p>
          </div>

          <div class="shrink-0 text-right">
            <p
              class="text-[15px] font-medium"
              :class="stall.is_open ? 'text-emerald-700' : 'text-ink-500'"
            >
              {{ i18n.t(stall.is_open ? 'catalog.open' : 'catalog.closed') }}
            </p>
            <p v-if="stall.next_slot_at" class="text-xs text-ink-500">
              {{ i18n.t('wait.nextSlot', { time: pickTime(stall) }) }}
            </p>
          </div>
        </RouterLink>
      </div>
    </div>
  </section>
</template>
