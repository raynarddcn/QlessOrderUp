<script setup lang="ts">
import { computed, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { api } from '@/api/client'
import AppToggle from '@/components/ui/AppToggle.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'
import { usePageTitle } from '@/composables/usePageTitle'

/**
 * The vendor's layout.
 *
 * A stall tablet is a large screen, so the navigation sits in a sidebar
 * beside the content. On a narrow screen it becomes a row of tabs.
 */
const catalog = useCatalogStore()
const i18n = useI18nStore()
const route = useRoute()
const { setTitle } = usePageTitle()

const stall = computed(() => catalog.selectedStall)

// The top bar names the **canteen**, not the screen.
watch(
  () => stall.value?.canteen_name_en,
  (name) => {
    setTitle(name ? i18n.pick(name, stall.value?.canteen_name_zh ?? '') : '')
  },
  { immediate: true },
)

const ITEMS = computed(() => [
  { name: 'queue', to: '/vendor/queue', label: i18n.t('vendor.queue') },
  { name: 'menu', to: '/vendor', label: i18n.t('vendor.menuItems') },
])

function isActive(to: string): boolean {
  return route.path === to
}

async function togglePause(): Promise<void> {
  if (catalog.selectedStallId === null) return
  const stallId = catalog.selectedStallId
  const pause = !stall.value?.pause_orders
  await api.patch(`/api/vendor/stalls/${stallId}`, { pause_orders: pause })
  await catalog.loadVendorStalls()
}
</script>

<template>
  <div class="flex gap-6">
    <!-- The sidebar -->
    <aside class="hidden w-60 shrink-0 lg:block">
      <div class="card sticky top-20 space-y-4 p-4">
        <div>
          <p class="text-xs font-medium uppercase tracking-wide text-ink-500">
            {{ i18n.t('vendor.yourStall') }}
          </p>
          <p class="mt-1 font-semibold text-ink-900">
            {{ stall ? i18n.pick(stall.canteen_name_en, stall.canteen_name_zh) : '—' }}
          </p>
          <p v-if="stall" class="text-sm text-ink-500">
            {{ i18n.pick(stall.name_en, stall.name_zh) }}
          </p>
        </div>

        <nav class="space-y-1">
          <RouterLink
            v-for="item in ITEMS"
            :key="item.name"
            :to="item.to"
            class="flex min-h-11 items-center rounded-lg px-3 text-sm font-medium transition"
            :class="
              isActive(item.to)
                ? 'bg-brand-50 text-brand-800'
                : 'text-ink-700 hover:bg-ink-100'
            "
          >
            {{ item.label }}
          </RouterLink>
        </nav>

        <AppToggle
          :model-value="stall?.pause_orders ?? false"
          :label="i18n.t('vendor.pauseOrders')"
          @update:model-value="togglePause"
        />
      </div>
    </aside>

    <!-- The content -->
    <div class="min-w-0 flex-1">
      <!-- The tabs, when there is no room for a sidebar -->
      <div class="mb-4 flex gap-1 rounded-xl bg-ink-100 p-1 lg:hidden">
        <RouterLink
          v-for="item in ITEMS"
          :key="item.name"
          :to="item.to"
          class="flex-1 rounded-lg px-3 py-2 text-center text-sm font-medium transition"
          :class="
            isActive(item.to) ? 'bg-white text-ink-900 shadow-sm' : 'text-ink-600'
          "
        >
          {{ item.label }}
        </RouterLink>
      </div>

      <slot />
    </div>
  </div>
</template>
