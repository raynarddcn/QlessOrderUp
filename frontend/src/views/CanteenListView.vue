<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { RouterLink } from 'vue-router'

import DishImage from '@/components/DishImage.vue'
import WaitBadge from '@/components/WaitBadge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import SkeletonCard from '@/components/ui/SkeletonCard.vue'
import StatusPill from '@/components/ui/StatusPill.vue'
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

const hasFilters = computed(
  () =>
    catalog.dietary.length > 0 ||
    catalog.excludedAllergens.length > 0 ||
    catalog.availableOnly ||
    catalog.query.length > 0,
)

const allergenLabels: Record<string, string> = {
  peanut: 'Peanut',
  dairy: 'Dairy',
  gluten: 'Gluten',
  soy: 'Soy',
  shellfish: 'Shellfish',
  egg: 'Egg',
}
</script>

<template>
  <section class="space-y-5">
    <!-- Search and filters, pinned while the list scrolls -->
    <div class="sticky top-14 z-20 -mx-4 space-y-3 bg-ink-50/95 px-4 py-3 backdrop-blur">
      <div class="relative">
        <svg
          class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-400"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          aria-hidden="true"
        >
          <circle cx="11" cy="11" r="7" />
          <path d="m20 20-3.5-3.5" />
        </svg>
        <input
          :value="catalog.query"
          type="search"
          :placeholder="i18n.t('catalog.searchPlaceholder')"
          class="w-full rounded-xl border border-ink-200 bg-white py-2.5 pl-9 pr-3 text-sm transition placeholder:text-ink-400 focus:border-brand-500 focus:outline-none"
          @input="catalog.search(($event.target as HTMLInputElement).value)"
        />
      </div>

      <div class="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        <button
          v-for="flag in catalog.filterOptions.dietary"
          :key="flag"
          class="shrink-0 rounded-full border px-3 py-1.5 text-xs font-medium transition"
          :class="
            catalog.dietary.includes(flag)
              ? 'border-brand-600 bg-brand-50 text-brand-700'
              : 'border-ink-200 bg-white text-ink-600'
          "
          @click="toggle(catalog.dietary, flag)"
        >
          {{ i18n.t(flag === 'veg' ? 'catalog.filter.vegetarian' : 'catalog.filter.halal') }}
        </button>

        <button
          v-for="allergen in catalog.filterOptions.allergens"
          :key="allergen"
          class="shrink-0 rounded-full border px-3 py-1.5 text-xs font-medium transition"
          :class="
            catalog.excludedAllergens.includes(allergen)
              ? 'border-amber-500 bg-amber-50 text-amber-800'
              : 'border-ink-200 bg-white text-ink-600'
          "
          @click="toggle(catalog.excludedAllergens, allergen)"
        >
          {{ allergenLabels[allergen] ?? allergen }}
        </button>

        <button
          class="shrink-0 rounded-full border px-3 py-1.5 text-xs font-medium transition"
          :class="
            catalog.availableOnly
              ? 'border-brand-600 bg-brand-50 text-brand-700'
              : 'border-ink-200 bg-white text-ink-600'
          "
          @click="catalog.availableOnly = !catalog.availableOnly"
        >
          {{ i18n.t('catalog.filter.availableOnly') }}
        </button>
      </div>
    </div>

    <!-- Search results -->
    <ul v-if="catalog.query" class="card divide-y divide-ink-100 overflow-hidden">
      <li v-for="hit in catalog.searchHits" :key="hit.id">
        <RouterLink
          :to="`/stalls/${hit.stall_id}`"
          class="flex items-center justify-between gap-3 px-4 py-3 text-sm transition hover:bg-ink-50"
        >
          <span class="min-w-0">
            <span class="block truncate font-medium text-ink-800">
              {{ i18n.pick(hit.name_en, hit.name_zh) }}
            </span>
            <span class="text-xs text-ink-500">
              {{ i18n.pick(hit.stall_name_en, hit.stall_name_zh) }}
            </span>
          </span>
          <span class="shrink-0 tabular-nums text-ink-600">NT${{ hit.price_twd }}</span>
        </RouterLink>
      </li>
    </ul>

    <!-- Loading -->
    <div v-if="catalog.loading" class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <SkeletonCard v-for="index in 3" :key="index" :lines="1" />
    </div>

    <!-- The canteens -->
    <div v-for="canteen in catalog.canteens" :key="canteen.id" class="space-y-3">
      <div>
        <h2 class="text-lg font-semibold tracking-tight text-ink-900">
          {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
        </h2>
        <p
          v-if="i18n.pick(canteen.desc_en, canteen.desc_zh)"
          class="mt-0.5 text-sm text-ink-500"
        >
          {{ i18n.pick(canteen.desc_en, canteen.desc_zh) }}
        </p>
      </div>

      <div class="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <RouterLink
          v-for="stall in canteen.stalls"
          :key="stall.id"
          :to="`/stalls/${stall.id}`"
          class="card overflow-hidden transition hover:shadow-lift"
        >
          <div class="relative">
            <DishImage
              :src="stall.image_url"
              :alt="i18n.pick(stall.name_en, stall.name_zh)"
              :seed="stall.name_en"
              ratio="wide"
              rounded="rounded-none"
            />
            <div class="absolute left-2 top-2">
              <StatusPill
                :tone="stall.is_open ? 'success' : 'neutral'"
                :label="i18n.t(stall.is_open ? 'catalog.open' : 'catalog.closed')"
              />
            </div>
          </div>

          <div class="p-3">
            <div class="flex items-start justify-between gap-2">
              <h3 class="min-w-0 truncate text-sm font-medium text-ink-900">
                {{ i18n.pick(stall.name_en, stall.name_zh) }}
              </h3>
              <WaitBadge
                class="shrink-0"
                :wait-minutes="stall.wait_minutes"
                :is-open="stall.is_open"
                :pause-orders="stall.pause_orders"
                :message="stall.message"
              />
            </div>
            <p v-if="stall.pause_orders" class="mt-1 truncate text-xs text-amber-700">
              {{ i18n.t('catalog.pauseNotice') }}
            </p>
          </div>
        </RouterLink>
      </div>
    </div>

    <!-- Nothing to show -->
    <EmptyState
      v-if="!catalog.loading && catalog.canteens.length === 0"
      :title="i18n.t('state.noCanteens.title')"
      :description="i18n.t('state.noCanteens.description')"
      icon="🍜"
    />

    <p
      v-if="hasFilters && catalog.searchHits.length === 0 && !catalog.query"
      class="text-center text-sm text-ink-500"
    >
      {{ i18n.t('state.noResults.title') }}
    </p>
  </section>
</template>
