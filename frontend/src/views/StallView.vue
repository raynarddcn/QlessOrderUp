<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import type { MenuItem } from '@/api/types'
import { mergedWeek, slotTime, todayHours } from '@/api/hours'
import DishImage from '@/components/DishImage.vue'
import DishSheet from '@/components/DishSheet.vue'
import MenuItemCard from '@/components/MenuItemCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import SkeletonCard from '@/components/ui/SkeletonCard.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'

/**
 * The stall page: the banner with the name on it, one row of information
 * (the status and today's hours), the category chips, and the menu.
 */
const route = useRoute()
const catalog = useCatalogStore()
const i18n = useI18nStore()

const stallId = Number(route.params.id)

/**
 * The group the dishes are being ordered for, if the page was opened from
 * a group. The dishes then go into the group's cart, not into the
 * customer's own basket.
 */
const groupCode = computed(() => {
  const value = route.query.group
  return typeof value === 'string' ? value.toUpperCase() : ''
})

const selectedDish = ref<MenuItem | null>(null)
const dishOpen = ref(false)
const weekOpen = ref(false)
const selectedCategory = ref<number | null>(null)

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

const categories = computed(() =>
  catalog.menu
    .filter((category) => category.items.length > 0)
    .map((category) => ({ id: category.id, name: i18n.pick(category.name_en, category.name_zh) })),
)

const visibleCategories = computed(() =>
  selectedCategory.value === null
    ? catalog.menu
    : catalog.menu.filter((category) => category.id === selectedCategory.value),
)

const itemCount = computed(() =>
  visibleCategories.value.reduce((total, category) => total + category.items.length, 0),
)

const today = computed(() =>
  catalog.stall ? todayHours(catalog.stall.hours, i18n.lang) : '',
)

const week = computed(() => (catalog.stall ? mergedWeek(catalog.stall.hours, i18n.lang) : []))

/** One row of information: the status, and when it is open today. */
const statusLine = computed(() => {
  const stall = catalog.stall
  if (!stall) return ''
  const parts: string[] = []

  if (stall.pause_orders) {
    // Paused: the stall is open, but not taking orders.
    parts.push(i18n.t('wait.paused'))
    if (today.value) parts.push(today.value)
    return parts.join(' · ')
  }

  if (stall.is_open) {
    parts.push(i18n.t('catalog.open'))
    if (today.value) parts.push(today.value)
    return parts.join(' · ')
  }

  if (stall.can_order && stall.preorder_for) {
    // Closed, but there is a pickup time left today: you can still order.
    parts.push(i18n.t('catalog.preorderFor', { time: slotTime(stall.preorder_for, i18n.lang) }))
    if (today.value) parts.push(today.value)
    return parts.join(' · ')
  }

  // Closed with nothing left today: say when it opens again. Today's hours
  // are in the past by now, so they are not worth repeating.
  if (stall.opens_next) {
    parts.push(
      i18n.t('catalog.opensNext', {
        time: new Date(stall.opens_next).toLocaleString(i18n.isZh ? 'zh-TW' : 'en-GB', {
          weekday: 'short',
          hour: '2-digit',
          minute: '2-digit',
        }),
      }),
    )
  } else {
    parts.push(i18n.t('catalog.closed'))
  }
  return parts.join(' · ')
})

function openDish(item: MenuItem): void {
  // The sheet opens even when the stall cannot take the order: the customer
  // can still look at the dish and its price. The sheet explains why the
  // order cannot be added.
  if (!item.is_available) return
  selectedDish.value = item
  dishOpen.value = true
}

/** Why the dish cannot be added to the cart, if it cannot. */
const orderProblem = computed(() => {
  const stall = catalog.stall
  if (!stall) return ''
  if (stall.pause_orders) return i18n.t('wait.paused')
  if (!stall.can_order) return i18n.t('catalog.closed')
  return ''
})
</script>

<template>
  <section class="space-y-4">
    <!-- The banner: the name of the stall is on it -->
    <div class="relative -mx-4 overflow-hidden">
      <!--
        The picture fills the 128 px band. It cannot simply be given a
        height: an aspect ratio on a box with a definite height makes the
        width shrink to the ratio instead of filling the screen.
      -->
      <div class="relative h-32">
        <DishImage
          fill
          :src="catalog.stall?.image_url"
          :id="catalog.stall?.id"
          :alt="catalog.stall ? i18n.pick(catalog.stall.name_en, catalog.stall.name_zh) : ''"
          :seed="catalog.stall?.name_en"
        />
      </div>

      <!-- The scrim, so the text is readable over any picture -->
      <div
        class="absolute inset-0 bg-gradient-to-t from-ink-900/70 via-ink-900/20 to-transparent"
        aria-hidden="true"
      />

      <div class="absolute inset-x-0 bottom-0 p-4">
        <h1 class="truncate text-xl font-semibold text-white">
          {{
            catalog.stall
              ? i18n.pick(catalog.stall.name_en, catalog.stall.name_zh)
              : i18n.t('common.loading')
          }}
        </h1>
        <p v-if="catalog.stall" class="truncate text-[15px] text-white/80">
          {{ i18n.pick(catalog.stall.canteen_name_en, catalog.stall.canteen_name_zh) }}
        </p>
      </div>
    </div>

    <!-- The group this order is for -->
    <RouterLink
      v-if="groupCode"
      :to="`/groups/${groupCode}`"
      class="flex items-center justify-between gap-3 rounded-xl bg-brand-50 px-3 py-2 text-sm text-brand-900"
    >
      <span class="min-w-0 truncate">{{ i18n.t('group.orderingFor') }}</span>
      <span class="shrink-0 font-medium">{{ i18n.t('group.openLink') }} →</span>
    </RouterLink>

    <!-- One row of information: the status and today's hours -->
    <div v-if="catalog.stall" class="flex items-center justify-between gap-2">
      <p class="min-w-0 truncate text-[15px] text-ink-600">{{ statusLine }}</p>
      <button
        v-if="week.length"
        type="button"
        class="flex min-h-11 shrink-0 items-center gap-1 rounded-lg px-2 text-sm text-ink-600 transition hover:bg-ink-100"
        :aria-expanded="weekOpen"
        @click="weekOpen = !weekOpen"
      >
        {{ i18n.t('catalog.hours') }}
        <span class="text-xs" aria-hidden="true">{{ weekOpen ? '▾' : '▸' }}</span>
      </button>
    </div>

    <!-- The week, when the arrow is pressed -->
    <ul v-if="weekOpen" class="card space-y-1 p-3 text-sm text-ink-600">
      <li v-for="line in week" :key="line">{{ line }}</li>
    </ul>

    <!-- The category chips -->
    <div
      v-if="categories.length > 1"
      class="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
    >
      <button
        class="min-h-11 shrink-0 rounded-full border px-4 py-2 text-sm font-medium transition"
        :class="
          selectedCategory === null
            ? 'border-brand-600 bg-brand-600 text-white'
            : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
        "
        @click="selectedCategory = null"
      >
        {{ i18n.t('catalog.all') }}
      </button>
      <button
        v-for="category in categories"
        :key="category.id ?? 'other'"
        class="min-h-11 shrink-0 rounded-full border px-4 py-2 text-sm font-medium transition"
        :class="
          selectedCategory === category.id
            ? 'border-brand-600 bg-brand-600 text-white'
            : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
        "
        @click="selectedCategory = category.id"
      >
        {{ category.name }}
      </button>
    </div>

    <!-- The menu -->
    <div v-if="catalog.loading" class="grid gap-3 md:grid-cols-2">
      <SkeletonCard v-for="index in 4" :key="index" :lines="1" />
    </div>

    <div v-for="category in visibleCategories" :key="category.id ?? 'other'" class="space-y-2">
      <h2
        v-if="categories.length > 1"
        class="text-sm font-semibold uppercase tracking-wide text-ink-500"
      >
        {{ i18n.pick(category.name_en, category.name_zh) }}
      </h2>

      <div class="grid gap-2 md:grid-cols-2">
        <MenuItemCard
          v-for="item in category.items"
          :key="item.id"
          :item="item"
          :disabled="!catalog.stall?.can_order"
          @click="openDish(item)"
        />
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

    <DishSheet
      :item="selectedDish"
      :open="dishOpen"
      :disabled-reason="orderProblem"
      :group-code="groupCode"
      @close="dishOpen = false"
    />
  </section>
</template>
