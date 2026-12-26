<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { ApiError } from '@/api/client'
import type { MenuItem } from '@/api/types'
import AppButton from '@/components/ui/AppButton.vue'
import { useMoney } from '@/composables/useMoney'
import { useCartStore } from '@/stores/cart'
import { useI18nStore } from '@/stores/i18n'

/**
 * The bottom sheet that opens when a dish is tapped: the option groups, a
 * quantity stepper, the running price and one big button at the bottom.
 */
const props = withDefaults(
  defineProps<{
    item: MenuItem | null
    open: boolean
    /** Why the dish cannot be added, if it cannot. */
    disabledReason?: string
    /** The group the dish is ordered for, if it is a group order. */
    groupCode?: string
  }>(),
  { disabledReason: '', groupCode: '' },
)

const emit = defineEmits<{ close: []; added: [] }>()

const i18n = useI18nStore()
const cart = useCartStore()
const { format, formatDelta } = useMoney()

const quantity = ref(1)
const chosen = ref<Record<number, number[]>>({})
const busy = ref(false)
const error = ref<string | null>(null)

watch(
  () => props.item,
  (item) => {
    quantity.value = 1
    error.value = null
    chosen.value = {}
    if (!item) return
    // Start from the default of every group.
    for (const group of item.option_groups) {
      const preferred = group.choices.find((choice) => choice.is_default && choice.is_available)
      if (preferred) chosen.value[group.id] = [preferred.id]
    }
  },
)

const optionTotal = computed(() => {
  if (!props.item) return 0
  let total = 0
  for (const group of props.item.option_groups) {
    for (const choiceId of chosen.value[group.id] ?? []) {
      const choice = group.choices.find((entry) => entry.id === choiceId)
      if (choice) total += choice.price_delta_twd
    }
  }
  return total
})

const lineTotal = computed(() => {
  if (!props.item) return 0
  return (props.item.price_twd + optionTotal.value) * quantity.value
})

const choiceIds = computed(() =>
  Object.values(chosen.value).flat().filter((id): id is number => typeof id === 'number'),
)

function toggle(groupId: number, choiceId: number, single: boolean): void {
  const current = chosen.value[groupId] ?? []
  if (single) {
    chosen.value[groupId] = current.includes(choiceId) ? [] : [choiceId]
    return
  }
  chosen.value[groupId] = current.includes(choiceId)
    ? current.filter((id) => id !== choiceId)
    : [...current, choiceId]
}

function isChosen(groupId: number, choiceId: number): boolean {
  return (chosen.value[groupId] ?? []).includes(choiceId)
}

async function addToCart(): Promise<void> {
  if (!props.item) return
  if (props.disabledReason) {
    error.value = props.disabledReason
    return
  }
  busy.value = true
  error.value = null
  try {
    await cart.add(props.item.id, quantity.value, choiceIds.value, '', props.groupCode)
    emit('added')
    emit('close')
  } catch (err) {
    // A refusal -- the cart already has food from another stall, say --
    // has to be seen, and the sheet covers the bottom of the screen, so
    // it floats above everything instead.
    const message = refusalMessage(err)
    error.value = message
    cart.notify(message)
  } finally {
    busy.value = false
  }
}

/** The wording of a refusal, in the customer's language. */
function refusalMessage(err: unknown): string {
  const code = err instanceof ApiError ? err.code : ''
  if (code === 'cart_other_stall') return i18n.t('cart.otherStall')
  if (code === 'cart_other_canteen') return i18n.t('cart.otherCanteen')
  return err instanceof Error ? err.message : String(err)
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open && item"
      class="fixed inset-0 z-50 flex items-end justify-center bg-ink-900/40"
      @click.self="emit('close')"
    >
      <!--
        The sheet is a column: the heading and the price bar stay put, and
        only the options scroll. On a phone the price is therefore always
        visible, and nothing can push the sheet wider than the screen.
      -->
      <div
        class="sheet flex max-h-[90dvh] w-full max-w-full flex-col overflow-hidden pb-[max(0.5rem,var(--safe-bottom))]"
      >
        <div class="shrink-0 px-5 pt-5">
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0">
              <h2 class="truncate text-lg font-semibold text-ink-900">
                {{ i18n.pick(item.name_en, item.name_zh) }}
              </h2>
              <p class="text-sm text-ink-500">{{ format(item.price_twd) }}</p>
            </div>
            <button
              class="-mr-2 -mt-1 shrink-0 rounded-full px-3 py-1 text-2xl leading-none text-ink-500 transition hover:bg-ink-100"
              @click="emit('close')"
            >
              &times;
            </button>
          </div>
        </div>

        <div class="min-h-0 flex-1 space-y-5 overflow-y-auto overscroll-contain px-5 py-4">
          <!-- The option groups -->
          <div v-for="group in item.option_groups" :key="group.id" class="space-y-2">
            <div class="flex flex-wrap items-baseline gap-x-2 gap-y-1">
              <h3 class="text-sm font-semibold text-ink-900">
                {{ i18n.pick(group.name_en, group.name_zh) }}
              </h3>
              <span class="text-xs text-ink-500">
                {{
                  group.selection_type === 'single'
                    ? i18n.t('vendor.pickOne')
                    : i18n.t('vendor.pickAny')
                }}
                <template v-if="group.is_required"> · *</template>
              </span>
            </div>

            <div class="space-y-1">
              <button
                v-for="choice in group.choices"
                :key="choice.id"
                type="button"
                class="flex min-h-11 w-full items-center justify-between gap-3 rounded-xl px-3 py-2 text-left transition"
                :class="
                  isChosen(group.id, choice.id)
                    ? 'bg-brand-50 text-brand-900'
                    : 'text-ink-700 hover:bg-ink-50'
                "
                :disabled="!choice.is_available"
                @click="toggle(group.id, choice.id, group.selection_type === 'single')"
              >
                <span class="flex min-w-0 items-center gap-2.5">
                  <span
                    class="flex size-5 shrink-0 items-center justify-center border"
                    :class="group.selection_type === 'single' ? 'rounded-full' : 'rounded'"
                    :style="
                      isChosen(group.id, choice.id)
                        ? 'border-color: var(--color-brand-600); background: var(--color-brand-600)'
                        : 'border-color: var(--color-ink-300)'
                    "
                  >
                    <span
                      v-if="isChosen(group.id, choice.id)"
                      class="size-1.5 rounded-full bg-white"
                    />
                  </span>
                  <span class="min-w-0 break-words text-sm">
                    {{ i18n.pick(choice.name_en, choice.name_zh) }}
                  </span>
                </span>
                <span v-if="choice.price_delta_twd" class="shrink-0 text-sm tabular-nums text-ink-500">
                  {{ formatDelta(choice.price_delta_twd) }}
                </span>
              </button>
            </div>
          </div>

          <!-- The quantity -->
          <div class="flex items-center justify-between gap-3">
            <h3 class="text-sm font-semibold text-ink-900">{{ i18n.t('common.quantity') }}</h3>
            <div class="flex shrink-0 items-center gap-3">
              <button
                class="size-9 rounded-full border border-ink-200 text-lg leading-none transition hover:bg-ink-50"
                :disabled="quantity <= 1"
                @click="quantity -= 1"
              >
                −
              </button>
              <span class="w-6 text-center tabular-nums">{{ quantity }}</span>
              <button
                class="size-9 rounded-full border border-ink-200 text-lg leading-none transition hover:bg-ink-50"
                @click="quantity += 1"
              >
                +
              </button>
            </div>
          </div>

          <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
            {{ error }}
          </p>
        </div>

        <!-- Why it cannot be added, when it cannot -->
        <p
          v-if="disabledReason"
          class="shrink-0 bg-amber-50 px-5 py-2 text-center text-sm text-amber-800"
        >
          {{ disabledReason }}
        </p>

        <!-- The price and the button, always visible -->
        <div
          class="flex shrink-0 items-center gap-4 border-t border-ink-100 bg-white px-5 py-4"
        >
          <div class="min-w-0 shrink-0">
            <p class="text-xs text-ink-500">{{ i18n.t('common.total') }}</p>
            <p class="text-lg font-semibold tabular-nums text-ink-900">{{ format(lineTotal) }}</p>
          </div>
          <AppButton
            size="lg"
            class="min-w-0 flex-1"
            :loading="busy"
            :disabled="Boolean(disabledReason)"
            @click="addToCart"
          >
            {{ i18n.t('cart.add') }}
          </AppButton>
        </div>
      </div>
    </div>
  </Teleport>
</template>
