<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import type { MenuItem } from '@/api/types'
import DishImage from '@/components/DishImage.vue'
import DishSheet from '@/components/DishSheet.vue'
import MenuItemCard from '@/components/MenuItemCard.vue'
import WaitBadge from '@/components/WaitBadge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import SkeletonCard from '@/components/ui/SkeletonCard.vue'
import StatusPill from '@/components/ui/StatusPill.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'

const route = useRoute()
const catalog = useCatalogStore()
const i18n = useI18nStore()

const stallId = Number(route.params.id)

const WEEKDAYS_EN = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const WEEKDAYS_ZH = ['一', '二', '三', '四', '五', '六', '日']

const selectedDish = ref<MenuItem | null>(null)
const dishOpen = ref(false)

function openDish(item: MenuItem): void {
  if (!item.is_available) return
  selectedDish.value = item
  dishOpen.value = true
}

const itemCount = computed(() =>
  catalog.menu.reduce((total, category) => total + category.items.length, 0),
)

onMounted(async () => {
  await catalog.loadFilters()
  await catalog.loadStall(stallId)
})

watch(
  () => [catalog.dietary, catalog.excludedAllergens, catalog.availableOnly],
  async () => {
    await catalog.loadMenu(stallId)
  },
  { deep: true },
)
</script>

<template>
  <section class="space-y-5">
    <RouterLink
      to="/"
      class="inline-flex items-center gap-1 text-sm font-medium text-brand-700 transition hover:text-brand-800"
    >
      <span aria-hidden="true">&larr;</span>
      {{ i18n.t('catalog.backToCanteens') }}
    </RouterLink>

    <!-- The stall -->
    <div class="card overflow-hidden">
      <div class="relative">
        <DishImage
          :src="catalog.stall?.image_url"
          :alt="catalog.stall ? i18n.pick(catalog.stall.name_en, catalog.stall.name_zh) : ''"
          :seed="catalog.stall?.name_en"
          ratio="wide"
          rounded="rounded-none"
        />
        <div class="absolute bottom-3 left-3">
          <StatusPill
            :tone="catalog.stall?.is_open ? 'success' : 'neutral'"
            :label="i18n.t(catalog.stall?.is_open ? 'catalog.open' : 'catalog.closed')"
          />
        </div>
      </div>

      <div class="p-4">
        <h1 class="text-xl font-semibold tracking-tight text-ink-900">
          {{
            catalog.stall
              ? i18n.pick(catalog.stall.name_en, catalog.stall.name_zh)
              : i18n.t('common.loading')
          }}
        </h1>
        <p v-if="catalog.stall" class="mt-0.5 text-sm text-ink-500">
          {{ i18n.pick(catalog.stall.canteen_name_en, catalog.stall.canteen_name_zh) }}
        </p>

        <div v-if="catalog.stall" class="mt-2 flex items-center gap-2">
          <WaitBadge
            :wait-minutes="catalog.stall.wait_minutes"
            :is-open="catalog.stall.is_open"
            :pause-orders="catalog.stall.pause_orders"
            :message="catalog.stall.message"
          />
          <span v-if="catalog.stall.next_slot_at" class="text-xs text-ink-400">
            {{
              i18n.t('wait.nextSlot', {
                time: new Date(catalog.stall.next_slot_at).toLocaleTimeString(
                  i18n.isZh ? 'zh-TW' : 'en-GB',
                  { hour: '2-digit', minute: '2-digit' },
                ),
              })
            }}
          </span>
        </div>

        <p
          v-if="catalog.stall && i18n.pick(catalog.stall.desc_en, catalog.stall.desc_zh)"
          class="mt-3 text-sm text-ink-600"
        >
          {{ i18n.pick(catalog.stall.desc_en, catalog.stall.desc_zh) }}
        </p>

        <div v-if="catalog.stall?.hours.length" class="mt-4 flex flex-wrap gap-1.5">
          <span
            v-for="hour in catalog.stall.hours"
            :key="hour.weekday"
            class="rounded-lg bg-ink-100 px-2.5 py-1 text-xs text-ink-600"
          >
            {{ i18n.isZh ? WEEKDAYS_ZH[hour.weekday] : WEEKDAYS_EN[hour.weekday] }}
            {{ hour.open_time }}–{{ hour.close_time }}
          </span>
        </div>

        <p
          v-if="catalog.stall?.pause_orders"
          class="mt-4 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800"
        >
          {{ i18n.t('catalog.pauseNotice') }}
        </p>
      </div>
    </div>

    <!-- The menu -->
    <div v-if="catalog.loading" class="grid gap-3 sm:grid-cols-2">
      <SkeletonCard v-for="index in 4" :key="index" :lines="1" />
    </div>

    <div v-for="category in catalog.menu" :key="category.id ?? 'other'" class="space-y-3">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-ink-500">
        {{ i18n.pick(category.name_en, category.name_zh) }}
      </h2>
      <div class="grid gap-3 sm:grid-cols-2">
        <button
          v-for="item in category.items"
          :key="item.id"
          type="button"
          class="text-left"
          @click="openDish(item)"
        >
          <MenuItemCard :item="item" />
        </button>
      </div>
    </div>

    <EmptyState
      v-if="!catalog.loading && itemCount === 0"
      :title="i18n.t('state.noDishes.title')"
      :description="i18n.t('state.noDishes.description')"
      icon="🍱"
    />

    <EmptyState
      v-if="!catalog.loading && catalog.error"
      :title="i18n.t('state.error.title')"
      :description="i18n.t('state.error.description')"
      icon="⚠️"
    >
      <button
        class="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white"
        @click="catalog.loadStall(stallId)"
      >
        {{ i18n.t('common.retry') }}
      </button>
    </EmptyState>

    <DishSheet :item="selectedDish" :open="dishOpen" @close="dishOpen = false" />
  </section>
</template>
