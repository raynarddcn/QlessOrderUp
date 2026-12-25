<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'

import CartBar from '@/components/CartBar.vue'
import CartSheet from '@/components/CartSheet.vue'
import { useCartStore } from '@/stores/cart'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'
import { useNotificationStore } from '@/stores/notifications'
import type { AppNotification } from '@/stores/notifications'
import { useRealtimeStore } from '@/stores/realtime'
import { useSessionStore } from '@/stores/session'

const i18n = useI18nStore()
const session = useSessionStore()
const realtime = useRealtimeStore()
const catalog = useCatalogStore()
const cart = useCartStore()
const notifications = useNotificationStore()
const router = useRouter()

const cartOpen = ref(false)

const homeFor = computed(() => {
  switch (session.user?.role) {
    case 'admin':
      return '/admin'
    case 'vendor':
      return '/vendor'
    default:
      return '/'
  }
})

async function signOut(): Promise<void> {
  await session.signOut()
  await router.push('/signin')
}

// A vendor changes the menu; the customer view has to follow along.
let stopListening: (() => void) | null = null

onMounted(async () => {
  await session.loadConfig()
  await session.loadUser()
  realtime.connect()
  if (session.user) await cart.load()

  stopListening = realtime.on((payload) => {
    if (payload.event === 'menu.updated') void catalog.refresh()
    if (payload.event === 'slot.updated') void catalog.refreshWaitTimes()
    if (payload.event === 'notification') {
      const event = payload.data as unknown as AppNotification
      notifications.show(event, i18n.lang)
    }
  })
})

async function goCheckout(): Promise<void> {
  cartOpen.value = false
  await router.push('/checkout')
}

onUnmounted(() => stopListening?.())
</script>

<template>
  <div class="min-h-screen">
    <header
      class="sticky top-0 z-30 border-b border-ink-200 bg-white/90 backdrop-blur"
      :style="{ paddingTop: 'var(--safe-top)' }"
    >
      <div class="mx-auto flex h-14 max-w-6xl items-center justify-between gap-3 px-4">
        <RouterLink :to="homeFor" class="text-lg font-semibold tracking-tight text-brand-700">
          {{ i18n.t('app.name') }}
        </RouterLink>

        <nav class="flex items-center gap-2 text-sm">
          <RouterLink to="/" class="hidden text-ink-600 transition hover:text-brand-700 sm:inline">
            {{ i18n.t('nav.canteens') }}
          </RouterLink>
          <RouterLink
            v-if="session.user"
            to="/orders"
            class="hidden text-ink-600 transition hover:text-brand-700 sm:inline"
          >
            {{ i18n.t('nav.orders') }}
          </RouterLink>
          <RouterLink
            v-if="session.user?.role === 'vendor'"
            to="/vendor/queue"
            class="hidden text-ink-600 transition hover:text-brand-700 sm:inline"
          >
            {{ i18n.t('vendor.queue') }}
          </RouterLink>
          <RouterLink
            v-if="session.user?.role === 'vendor'"
            to="/vendor"
            class="hidden text-ink-600 transition hover:text-brand-700 sm:inline"
          >
            {{ i18n.t('vendor.menu') }}
          </RouterLink>
          <RouterLink
            v-if="session.user?.role === 'admin'"
            to="/admin"
            class="hidden text-ink-600 transition hover:text-brand-700 sm:inline"
          >
            {{ i18n.t('nav.admin') }}
          </RouterLink>

          <span
            class="inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-xs font-medium"
            :class="realtime.connected ? 'bg-emerald-100 text-emerald-700' : 'bg-ink-200 text-ink-500'"
            :title="realtime.connected ? 'Live updates connected' : 'Live updates disconnected'"
          >
            <span class="size-1.5 rounded-full bg-current" />
            <span class="hidden sm:inline">
              {{ i18n.t(realtime.connected ? 'nav.live' : 'nav.offline') }}
            </span>
          </span>

          <button
            class="rounded-lg border border-ink-200 px-2.5 py-1.5 font-medium text-ink-700 transition hover:bg-ink-50"
            @click="i18n.setLang(i18n.isZh ? 'en' : 'zh_TW')"
          >
            {{ i18n.isZh ? 'EN' : '中文' }}
          </button>

          <template v-if="session.user">
            <span
              class="hidden rounded-full bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700 sm:inline"
            >
              {{ session.user.role }}
            </span>
            <button
              class="rounded-lg border border-ink-200 px-2.5 py-1.5 font-medium text-ink-700 transition hover:bg-ink-50"
              @click="signOut"
            >
              {{ i18n.t('nav.signOut') }}
            </button>
          </template>
          <RouterLink
            v-else
            to="/signin"
            class="rounded-lg bg-brand-600 px-3 py-1.5 font-medium text-white transition hover:bg-brand-700"
          >
            {{ i18n.t('nav.signIn') }}
          </RouterLink>
        </nav>
      </div>
    </header>

    <main class="mx-auto max-w-6xl px-4 pb-24 pt-5">
      <RouterView />
    </main>

    <CartBar @open="cartOpen = true" />
    <CartSheet :open="cartOpen" @close="cartOpen = false" @checkout="goCheckout" />
  </div>
</template>
