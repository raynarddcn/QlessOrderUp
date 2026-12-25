<script setup lang="ts">
import { computed } from 'vue'

import type { MenuItem } from '@/api/types'
import DishImage from '@/components/DishImage.vue'
import DietaryBadges from '@/components/DietaryBadges.vue'
import { useMoney } from '@/composables/useMoney'
import { useI18nStore } from '@/stores/i18n'

/**
 * One dish on the menu.
 *
 * The row shows the dish, its price and an add button. The **options are
 * never listed here** -- they are chosen in the sheet, which is what keeps
 * the row readable on a phone.
 */
const props = withDefaults(
  defineProps<{
    item: MenuItem
    /** The stall is closed or paused, so nothing can be ordered. */
    disabled?: boolean
  }>(),
  { disabled: false },
)

const emit = defineEmits<{ click: [] }>()

const i18n = useI18nStore()
const { format } = useMoney()

const soldOut = computed(() => !props.item.is_available)

/** The stock is only worth showing when it is nearly gone. */
const stockLabel = computed(() => {
  const stock = props.item.stock_qty
  if (stock === null) return ''
  if (stock > 5) return ''
  return i18n.t('catalog.stockLeft', { count: stock })
})
</script>

<template>
  <!--
    The card is the button itself: a button cannot shrink below its content,
    so a wrapper button around the card made the whole row overflow the
    screen on a phone.
  -->
  <button
    type="button"
    class="card flex w-full min-w-0 items-center gap-3 overflow-hidden p-3 text-left transition"
    :class="[
      soldOut || disabled ? 'opacity-60' : 'hover:shadow-lift',
      soldOut ? 'cursor-default' : '',
    ]"
    @click="emit('click')"
  >
    <DishImage
      class="w-[88px] shrink-0"
      :src="item.image_url"
      :id="item.id"
      :alt="i18n.pick(item.name_en, item.name_zh)"
      :seed="item.name_en"
      ratio="square"
      rounded="rounded-xl"
    />

    <div class="min-w-0 flex-1">
      <p class="break-words font-medium text-ink-900">
        {{ i18n.pick(item.name_en, item.name_zh) }}
      </p>

      <div class="mt-1 flex flex-wrap items-center gap-1.5">
        <DietaryBadges :dietary="item.dietary_flags" :allergens="item.allergens" />
        <span v-if="stockLabel" class="text-xs font-medium text-amber-700">
          {{ stockLabel }}
        </span>
      </div>

      <p v-if="soldOut" class="mt-1 text-xs font-medium text-rose-600">
        {{ i18n.t('catalog.soldOut') }}
      </p>
    </div>

    <!-- The price and the add button -->
    <div class="flex shrink-0 flex-col items-end gap-1.5">
      <span class="font-semibold tabular-nums text-ink-900">{{ format(item.price_twd) }}</span>

      <span
        v-if="!soldOut && !disabled"
        class="flex size-9 items-center justify-center rounded-full bg-brand-600 text-lg font-medium leading-none text-white"
        aria-hidden="true"
      >
        +
      </span>
    </div>
  </button>
</template>
