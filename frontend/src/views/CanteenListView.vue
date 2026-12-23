<script setup lang="ts">
import { onMounted, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'

const catalog = useCatalogStore()
const i18n = useI18nStore()

onMounted(async () => {
  await Promise.all([catalog.loadCanteens(), catalog.loadFilters()])
})

watch(
  () => [catalog.dietary, catalog.excludedAllergens, catalog.availableOnly],
  async () => {
    if (catalog.stall) await catalog.loadMenu(catalog.stall.id)
  },
  { deep: true },
)

function toggle(list: string[], value: string): void {
  const index = list.indexOf(value)
  if (index === -1) list.push(value)
  else list.splice(index, 1)
}
</script>

<template>
  <section class="space-y-6">
    <!-- Search -->
    <div class="card p-4">
      <input
        :value="catalog.query"
        type="search"
        :placeholder="i18n.isZh ? '搜尋餐點...' : 'Search for a dish...'"
        class="w-full rounded-lg border border-slate-300 px-4 py-2.5 text-sm focus:border-teal-600 focus:outline-none"
        @input="catalog.search(($event.target as HTMLInputElement).value)"
      />

      <ul v-if="catalog.searchHits.length" class="mt-3 divide-y divide-slate-100">
        <li v-for="hit in catalog.searchHits" :key="hit.id">
          <RouterLink
            :to="`/stalls/${hit.stall_id}`"
            class="flex items-center justify-between py-2 text-sm hover:text-teal-700"
          >
            <span>
              {{ i18n.pick(hit.name_en, hit.name_zh) }}
              <span class="text-slate-400">· {{ i18n.pick(hit.stall_name_en, hit.stall_name_zh) }}</span>
            </span>
            <span class="tabular-nums text-slate-500">NT${{ hit.price_twd }}</span>
          </RouterLink>
        </li>
      </ul>
    </div>

    <!-- Filters -->
    <div class="card p-4">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-xs font-semibold uppercase tracking-wide text-slate-500">
          {{ i18n.isZh ? '飲食' : 'Dietary' }}
        </span>
        <button
          v-for="flag in catalog.filterOptions.dietary"
          :key="flag"
          class="rounded-full border px-3 py-1 text-xs font-medium transition"
          :class="
            catalog.dietary.includes(flag)
              ? 'border-teal-600 bg-teal-50 text-teal-700'
              : 'border-slate-300 text-slate-600 hover:bg-slate-50'
          "
          @click="toggle(catalog.dietary, flag)"
        >
          {{ flag === 'veg' ? (i18n.isZh ? '素食' : 'Vegetarian') : (i18n.isZh ? '清真' : 'Halal') }}
        </button>

        <span class="mx-1 h-4 w-px bg-slate-200" />

        <span class="text-xs font-semibold uppercase tracking-wide text-slate-500">
          {{ i18n.isZh ? '避開過敏原' : 'Avoid' }}
        </span>
        <button
          v-for="allergen in catalog.filterOptions.allergens"
          :key="allergen"
          class="rounded-full border px-3 py-1 text-xs font-medium transition"
          :class="
            catalog.excludedAllergens.includes(allergen)
              ? 'border-amber-500 bg-amber-50 text-amber-800'
              : 'border-slate-300 text-slate-600 hover:bg-slate-50'
          "
          @click="toggle(catalog.excludedAllergens, allergen)"
        >
          {{ allergen }}
        </button>

        <label class="ml-auto flex items-center gap-2 text-xs text-slate-600">
          <input
            v-model="catalog.availableOnly"
            type="checkbox"
            class="size-4 rounded border-slate-300"
          />
          {{ i18n.isZh ? '只看有貨' : 'Only available' }}
        </label>
      </div>
    </div>

    <!-- Canteens -->
    <p v-if="catalog.loading" class="text-sm text-slate-500">{{ i18n.t('common.loading') }}</p>
    <p v-if="catalog.error" class="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
      {{ catalog.error }}
    </p>

    <div v-for="canteen in catalog.canteens" :key="canteen.id" class="space-y-3">
      <div class="card p-5">
        <h2 class="text-lg font-semibold tracking-tight">
          {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
        </h2>
        <p v-if="i18n.pick(canteen.desc_en, canteen.desc_zh)" class="mt-1 text-sm text-slate-600">
          {{ i18n.pick(canteen.desc_en, canteen.desc_zh) }}
        </p>
      </div>

      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <RouterLink
          v-for="stall in canteen.stalls"
          :key="stall.id"
          :to="`/stalls/${stall.id}`"
          class="card p-4 transition hover:shadow-md"
        >
          <div class="flex items-start justify-between gap-2">
            <h3 class="font-medium">{{ i18n.pick(stall.name_en, stall.name_zh) }}</h3>
            <span
              class="shrink-0 rounded-full px-2 py-0.5 text-xs font-medium"
              :class="
                stall.is_open
                  ? 'bg-emerald-100 text-emerald-700'
                  : 'bg-slate-200 text-slate-500'
              "
            >
              {{ stall.is_open ? (i18n.isZh ? '營業中' : 'Open') : (i18n.isZh ? '休息中' : 'Closed') }}
            </span>
          </div>
          <p v-if="stall.pause_orders" class="mt-2 text-xs text-amber-700">
            {{ i18n.isZh ? '暫停接單' : 'Not taking orders' }}
          </p>
        </RouterLink>
      </div>
    </div>

    <p v-if="!catalog.loading && catalog.canteens.length === 0" class="text-sm text-slate-500">
      {{ i18n.t('common.empty') }}
    </p>
  </section>
</template>
