<script setup lang="ts">
import { onMounted, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import MenuItemCard from '@/components/MenuItemCard.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'

const route = useRoute()
const catalog = useCatalogStore()
const i18n = useI18nStore()

const stallId = Number(route.params.id)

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

const WEEKDAYS_EN = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const WEEKDAYS_ZH = ['一', '二', '三', '四', '五', '六', '日']
</script>

<template>
  <section class="space-y-6">
    <RouterLink to="/" class="text-sm text-teal-700 hover:underline">
      &larr; {{ i18n.t('nav.canteens') }}
    </RouterLink>

    <div class="card p-5">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 class="text-xl font-semibold tracking-tight">
            {{ catalog.stall ? i18n.pick(catalog.stall.name_en, catalog.stall.name_zh) : '...' }}
          </h1>
          <p
            v-if="catalog.stall"
            class="mt-0.5 text-sm text-slate-500"
          >
            {{ i18n.pick(catalog.stall.canteen_name_en, catalog.stall.canteen_name_zh) }}
          </p>
        </div>

        <span
          v-if="catalog.stall"
          class="rounded-full px-3 py-1 text-xs font-medium"
          :class="
            catalog.stall.is_open
              ? 'bg-emerald-100 text-emerald-700'
              : 'bg-slate-200 text-slate-500'
          "
        >
          {{ catalog.stall.is_open ? (i18n.isZh ? '營業中' : 'Open') : (i18n.isZh ? '休息中' : 'Closed') }}
        </span>
      </div>

      <p
        v-if="catalog.stall && i18n.pick(catalog.stall.desc_en, catalog.stall.desc_zh)"
        class="mt-3 text-sm text-slate-600"
      >
        {{ i18n.pick(catalog.stall.desc_en, catalog.stall.desc_zh) }}
      </p>

      <div v-if="catalog.stall?.hours.length" class="mt-4 flex flex-wrap gap-2 text-xs">
        <span
          v-for="hour in catalog.stall.hours"
          :key="hour.weekday"
          class="rounded-lg bg-slate-100 px-2.5 py-1 text-slate-600"
        >
          {{ i18n.isZh ? WEEKDAYS_ZH[hour.weekday] : WEEKDAYS_EN[hour.weekday] }}
          {{ hour.open_time }}–{{ hour.close_time }}
        </span>
      </div>

      <p
        v-if="catalog.stall?.pause_orders"
        class="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800"
      >
        {{ i18n.isZh ? '此攤販目前暫停接單。' : 'This stall is not taking orders at the moment.' }}
      </p>
    </div>

    <p v-if="catalog.loading" class="text-sm text-slate-500">{{ i18n.t('common.loading') }}</p>
    <p v-if="catalog.error" class="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
      {{ catalog.error }}
    </p>

    <div v-for="category in catalog.menu" :key="category.id ?? 'other'" class="space-y-3">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-slate-500">
        {{ i18n.pick(category.name_en, category.name_zh) }}
      </h2>
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <MenuItemCard v-for="item in category.items" :key="item.id" :item="item" />
      </div>
    </div>

    <p
      v-if="!catalog.loading && catalog.menu.length === 0"
      class="rounded-lg bg-slate-50 px-3 py-6 text-center text-sm text-slate-500"
    >
      {{ i18n.t('common.empty') }}
    </p>
  </section>
</template>
