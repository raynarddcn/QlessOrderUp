<script setup lang="ts">
import { computed } from 'vue'

import AppButton from '@/components/ui/AppButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useMoney } from '@/composables/useMoney'
import { useCartStore } from '@/stores/cart'
import { useI18nStore } from '@/stores/i18n'

/** The cart, as a bottom sheet. */
defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; checkout: [] }>()

const i18n = useI18nStore()
const cart = useCartStore()
const { format } = useMoney()

const grouped = computed(() => {
  const groups = new Map<number, { stallId: number; items: typeof cart.items }>()
  for (const item of cart.items) {
    const key = item.stall_id
    if (!groups.has(key)) groups.set(key, { stallId: key, items: [] })
    groups.get(key)!.items.push(item)
  }
  return [...groups.values()]
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-end justify-center bg-ink-900/40"
      @click.self="emit('close')"
    >
      <!-- The heading and the total stay put; only the lines scroll. -->
      <div
        class="sheet flex max-h-[88dvh] w-full max-w-full flex-col overflow-hidden pb-[max(0.5rem,var(--safe-bottom))]"
      >
        <div class="flex shrink-0 items-center justify-between px-5 pt-5">
          <h2 class="text-lg font-semibold text-ink-900">{{ i18n.t('cart.title') }}</h2>
          <button
            class="-mr-2 shrink-0 rounded-full px-3 py-1 text-2xl leading-none text-ink-500 transition hover:bg-ink-100"
            @click="emit('close')"
          >
            &times;
          </button>
        </div>

        <EmptyState
          v-if="cart.isEmpty"
          :title="i18n.t('cart.empty')"
          :description="i18n.t('cart.emptyHint')"
          icon="🛒"
        />

        <div v-else class="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain px-5 py-4">
          <div v-for="group in grouped" :key="group.stallId" class="space-y-2">
            <div
              v-for="item in group.items"
              :key="item.id"
              class="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-ink-100 p-3"
            >
              <div class="min-w-0 flex-1">
                <p class="break-words text-sm font-medium text-ink-900">
                  {{ i18n.pick(item.name_en, item.name_zh) }}
                </p>
                <p v-if="item.options.length" class="mt-0.5 break-words text-xs text-ink-500">
                  {{
                    item.options
                      .map((option) => i18n.pick(option.name_en, option.name_zh))
                      .join(' · ')
                  }}
                </p>
                <p class="mt-1 text-sm tabular-nums text-ink-700">{{ format(item.line_total_twd) }}</p>
              </div>

              <div class="flex shrink-0 items-center gap-2">
                <button
                  class="size-8 rounded-full border border-ink-200 text-base leading-none transition hover:bg-ink-50"
                  @click="cart.update(item.id, item.quantity - 1, item.options.map((o) => o.id))"
                >
                  −
                </button>
                <span class="w-5 text-center text-sm tabular-nums">{{ item.quantity }}</span>
                <button
                  class="size-8 rounded-full border border-ink-200 text-base leading-none transition hover:bg-ink-50"
                  @click="cart.update(item.id, item.quantity + 1, item.options.map((o) => o.id))"
                >
                  +
                </button>
                <button
                  class="ml-1 rounded-lg px-2 py-1 text-xs text-rose-600 transition hover:bg-rose-50"
                  @click="cart.remove(item.id)"
                >
                  {{ i18n.t('common.remove') }}
                </button>
              </div>
            </div>
          </div>

          <button
            class="w-full rounded-xl border border-ink-200 py-2 text-sm font-medium text-ink-600 transition hover:bg-ink-50"
            @click="cart.clear()"
          >
            {{ i18n.t('cart.clear') }}
          </button>
        </div>

        <!-- The row at the bottom: the total and the way to pay, or a
             word when there is nothing in the basket. -->
        <div
          class="flex shrink-0 items-center gap-4 border-t border-ink-100 bg-white px-5 py-4"
        >
          <template v-if="!cart.isEmpty">
            <div class="min-w-0 shrink-0">
              <p class="text-xs text-ink-500">{{ i18n.t('common.total') }}</p>
              <p class="text-lg font-semibold tabular-nums text-ink-900">{{ format(cart.total) }}</p>
            </div>
            <AppButton size="lg" class="min-w-0 flex-1" @click="emit('checkout')">
              {{ i18n.t('cart.checkout') }}</AppButton>
          </template>
          <p v-else class="flex-1 text-center text-[15px] text-ink-500">
            {{ i18n.t('cart.emptyBar') }}
          </p>
        </div>
      </div>
    </div>
  </Teleport>
</template>
