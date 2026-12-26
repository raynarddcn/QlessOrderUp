<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'

import CartSheet from '@/components/CartSheet.vue'
import ConsumerShell from '@/components/layout/ConsumerShell.vue'
import AppToast from '@/components/ui/AppToast.vue'
import { useCartStore } from '@/stores/cart'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'
import { useNotificationStore, type AppNotification } from '@/stores/notifications'
import { useRealtimeStore } from '@/stores/realtime'
import { useSessionStore } from '@/stores/session'

const i18n = useI18nStore()
const session = useSessionStore()
const realtime = useRealtimeStore()
const catalog = useCatalogStore()
const cart = useCartStore()
const notifications = useNotificationStore()
const route = useRoute()
const router = useRouter()

const cartOpen = ref(false)

/** The chrome comes from the route: `tabs`, `plain` or `staff`. */
const chrome = computed(() => (route.meta.chrome as 'tabs' | 'plain' | 'staff') ?? 'tabs')
const title = computed(() => (route.meta.title as string) ?? '')

/**
 * The cart bar shows the customer's own basket. On a group page the
 * dishes go into the group, so the bar would be the wrong thing to show.
 */
const showCartBar = computed(
  () => route.meta.cartBar === true && typeof route.query.group !== 'string',
)

async function goCheckout(): Promise<void> {
  cartOpen.value = false
  await router.push('/checkout')
}

// A vendor changes the menu; the customer view has to follow along.
let stopListening: (() => void) | null = null

onMounted(async () => {
  await i18n.load(i18n.lang)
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

onUnmounted(() => stopListening?.())
</script>

<template>
  <ConsumerShell
    :variant="chrome"
    :title="title"
    :cart-bar="showCartBar"
    @open-cart="cartOpen = true"
  >
    <!-- A page that wants a full-bleed banner puts it first with "-mx-4". -->
    <RouterView />
  </ConsumerShell>

  <CartSheet :open="cartOpen" @close="cartOpen = false" @checkout="goCheckout" />

  <!-- The refusals float above the sheet, so they are actually seen. -->
  <AppToast :message="cart.notice" @close="cart.clearNotice()" />
</template>
