<script setup lang="ts">
import { useMoney } from '@/composables/useMoney'
import { useCartStore } from '@/stores/cart'
import { useI18nStore } from '@/stores/i18n'

/**
 * The fixed bar at the bottom of the screen: the way into the cart.
 * It sits above the gesture area and is the only way into the cart.
 */
const emit = defineEmits<{ open: [] }>()

const i18n = useI18nStore()
const cart = useCartStore()
const { format } = useMoney()
</script>

<template>
  <Transition
    enter-active-class="transition duration-200"
    enter-from-class="translate-y-full"
    leave-active-class="transition duration-150"
    leave-to-class="translate-y-full"
  >
    <button
      v-if="!cart.isEmpty"
      class="fixed inset-x-0 bottom-0 z-40 mx-auto max-w-6xl px-4 pb-[max(1rem,var(--safe-bottom))]"
      @click="emit('open')"
    >
      <span
        class="flex items-center justify-between rounded-2xl bg-ink-900 px-4 py-3.5 text-white shadow-lift transition hover:bg-ink-800"
      >
        <span class="flex items-center gap-2.5">
          <span class="flex size-6 items-center justify-center rounded-full bg-white/15 text-xs font-semibold">
            {{ cart.itemCount }}
          </span>
          <span class="text-sm font-medium">{{ i18n.t('cart.view') }}</span>
        </span>
        <span class="text-base font-semibold tabular-nums">{{ format(cart.total) }}</span>
      </span>
    </button>
  </Transition>
</template>
