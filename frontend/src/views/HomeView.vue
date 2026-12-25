<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '@/api/client'
import type { Canteen, StallSummary } from '@/api/types'
import DishImage from '@/components/DishImage.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import SkeletonCard from '@/components/ui/SkeletonCard.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'
import { useSessionStore } from '@/stores/session'

/**
 * The home screen: the active order, the canteen chips, the stall rows and
 * the filter chips.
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
const selectedCanteen = ref<number | null>(null)
const withoutOpen = ref(false)

onMounted(async () => {
  await Promise.all([catalog.loadCanteens(), catalog.loadFilters()])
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

const allStalls = computed(() =>
  canteens.value.flatMap((canteen) =>
    canteen.stalls.map((stall) => ({ stall, canteen })),
  ),
)

const visibleStalls = computed(() => {
  const wanted = catalog.dietary
  const avoided = catalog.excludedAllergens
  if (!wanted.length && !avoided.length) return allStalls.value

  return allStalls.value.filter(({ stall }) => {
    const hasAll = wanted.every((flag) => stall.dietary.includes(flag))
    const avoidsAll = avoided.every((allergen) => !stall.allergens.includes(allergen))
    return hasAll && avoidsAll
  })
})

function stallRows(): { stall: StallSummary; canteen: Canteen }[] {
  return visibleStalls.value
}

function toggle(list: string[], value: string): void {
  const index = list.indexOf(value)
  if (index === -1) list.push(value)
  else list.splice(index, 1)
}

function pickTime(stall: StallSummary): string {
  if (!stall.next_slot_at) return ''
  return new Date(stall.next_slot_at).toLocaleTimeString(i18n.isZh ? 'zh-TW' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

const ALLERGENS = ['egg', 'peanut', 'dairy', 'gluten', 'soy', 'shellfish']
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

    <!-- The canteen chips -->
    <div
      v-if="canteens.length > 1"
      class="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
    >
      <button
        class="min-h-11 shrink-0 rounded-full border px-4 py-2 text-sm font-medium transition"
        :class="
          selectedCanteen === null
            ? 'border-brand-600 bg-brand-600 text-white'
            : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
        "
        @click="selectedCanteen = null"
      >
        {{ i18n.t('nav.canteens') }}
      </button>
      <button
        v-for="canteen in canteens"
        :key="canteen.id"
        class="min-h-11 shrink-0 rounded-full border px-4 py-2 text-sm font-medium transition"
        :class="
          selectedCanteen === canteen.id
            ? 'border-brand-600 bg-brand-600 text-white'
            : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
        "
        @click="selectedCanteen = canteen.id"
      >
        {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
      </button>
    </div>

    <!-- The filters -->
    <div class="-mx-4 flex items-center gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
      <button
        v-for="flag in catalog.filterOptions.dietary"
        :key="flag"
        class="min-h-11 shrink-0 rounded-full border px-4 py-2 text-sm font-medium transition"
        :class="
          catalog.dietary.includes(flag)
            ? 'border-brand-600 bg-brand-50 text-brand-700'
            : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
        "
        @click="toggle(catalog.dietary, flag)"
      >
        {{ i18n.t(flag === 'veg' ? 'catalog.filter.vegetarian' : 'catalog.filter.halal') }}
      </button>

      <!-- One "Without:" chip that opens the allergens to avoid -->
      <div class="relative shrink-0">
        <button
          class="min-h-11 rounded-full border px-4 py-2 text-sm font-medium transition"
          :class="
            catalog.excludedAllergens.length
              ? 'border-amber-500 bg-amber-50 text-amber-800'
              : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
          "
          @click="withoutOpen = !withoutOpen"
        >
          {{ i18n.t('catalog.filter.without') }}
        </button>

        <div
          v-if="withoutOpen"
          class="absolute left-0 top-full z-30 mt-2 w-44 rounded-xl border border-ink-200 bg-white p-2 shadow-lift"
        >
          <button
            v-for="allergen in ALLERGENS"
            :key="allergen"
            class="flex min-h-11 w-full items-center gap-2 rounded-lg px-3 text-left text-sm transition hover:bg-ink-50"
            @click="toggle(catalog.excludedAllergens, allergen)"
          >
            <span
              class="flex size-4 items-center justify-center rounded border"
              :class="
                catalog.excludedAllergens.includes(allergen)
                  ? 'border-amber-600 bg-amber-600'
                  : 'border-ink-300'
              "
            >
              <span
                v-if="catalog.excludedAllergens.includes(allergen)"
                class="size-1.5 rounded-full bg-white"
              />
            </span>
            {{ allergen }}
          </button>
        </div>
      </div>
    </div>

    <!-- The stall rows -->
    <div v-if="catalog.loading" class="space-y-3">
      <SkeletonCard v-for="index in 4" :key="index" :lines="1" />
    </div>

    <div v-else-if="stallRows().length === 0" class="card">
      <EmptyState
        :title="i18n.t('state.noCanteens.title')"
        :description="i18n.t('state.noCanteens.description')"
        icon="🍜"
      >
        <button
          class="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white"
          @click="catalog.dietary = []; catalog.excludedAllergens = []"
        >
          {{ i18n.t('catalog.filter.clear') }}
        </button>
      </EmptyState>
    </div>

    <div v-else class="space-y-2">
      <RouterLink
        v-for="{ stall, canteen } in stallRows()"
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
          <p class="truncate font-medium text-ink-900">{{ i18n.pick(stall.name_en, stall.name_zh) }}</p>
          <p class="truncate text-[15px] text-ink-500">
            {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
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
  </section>
</template>
