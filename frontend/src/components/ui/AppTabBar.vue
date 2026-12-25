<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import TabIcon from '@/components/ui/TabIcon.vue'
import { useCartStore } from '@/stores/cart'
import { useI18nStore } from '@/stores/i18n'

/**
 * The bottom tab bar: Home, Cart, Orders, Me.
 *
 * It is on every consumer page except sign-in and payment. The active tab
 * is the one whose route we are on.
 */
const route = useRoute()
const cart = useCartStore()
const i18n = useI18nStore()

const emit = defineEmits<{ openCart: [] }>()

const TABS = computed(() => [
  { name: 'home', to: '/', label: i18n.t('nav.home'), icon: 'home' as const },
  {
    name: 'cart',
    to: '/cart',
    label: i18n.t('nav.cart'),
    icon: 'cart' as const,
    badge: cart.itemCount,
  },
  { name: 'orders', to: '/orders', label: i18n.t('nav.orders'), icon: 'orders' as const },
  { name: 'me', to: '/me', label: i18n.t('nav.me'), icon: 'me' as const },
])

function isActive(to: string): boolean {
  if (to === '/') return route.path === '/'
  return route.path.startsWith(to)
}
</script>

<template>
  <nav
    class="fixed inset-x-0 bottom-0 z-40 border-t border-ink-200 bg-white/95 backdrop-blur"
    :style="{ paddingBottom: 'max(0.25rem, env(safe-area-inset-bottom))' }"
    aria-label="Main"
  >
    <div class="mx-auto flex max-w-[960px] items-stretch justify-around px-2">
      <template v-for="tab in TABS" :key="tab.name">
        <!-- The cart opens the sheet rather than a page. -->
        <button
          v-if="tab.name === 'cart'"
          type="button"
          class="relative flex min-h-11 flex-1 flex-col items-center justify-center gap-0.5 py-1.5 text-xs font-medium text-ink-600 transition"
          @click="emit('openCart')"
        >
          <TabIcon :name="tab.icon" />
          <span>{{ tab.label }}</span>
          <span
            v-if="tab.badge"
            class="absolute right-[22%] top-1 min-w-4 rounded-full bg-brand-600 px-1 text-[10px] font-semibold leading-4 text-white"
          >
            {{ tab.badge }}
          </span>
        </button>

        <RouterLink
          v-else
          :to="tab.to"
          class="relative flex min-h-11 flex-1 flex-col items-center justify-center gap-0.5 py-1.5 text-xs font-medium transition"
          :class="isActive(tab.to) ? 'text-brand-700' : 'text-ink-600'"
          :aria-current="isActive(tab.to) ? 'page' : undefined"
        >
          <TabIcon :name="tab.icon" />
          <span>{{ tab.label }}</span>
        </RouterLink>
      </template>
    </div>
  </nav>
</template>
