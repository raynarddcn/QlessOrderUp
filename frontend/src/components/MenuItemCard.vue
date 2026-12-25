<script setup lang="ts">
import { computed } from 'vue'

import type { MenuItem } from '@/api/types'
import DishImage from '@/components/DishImage.vue'
import DietaryBadges from '@/components/DietaryBadges.vue'
import { useMoney } from '@/composables/useMoney'
import { useI18nStore } from '@/stores/i18n'

const props = defineProps<{ item: MenuItem }>()
const emit = defineEmits<{ click: [] }>()

const i18n = useI18nStore()
const { format } = useMoney()

const soldOut = computed(() => !props.item.is_available)

const stockLabel = computed(() => {
  if (props.item.stock_qty === null) return i18n.t('catalog.unlimited')
  return i18n.t('catalog.stockLeft', { count: props.item.stock_qty })
})

const optionSummary = computed(() =>
  props.item.option_groups
    .map((group) =>
      group.choices
        .filter((choice) => choice.is_available)
        .map((choice) => i18n.pick(choice.name_en, choice.name_zh))
        .join(' / '),
    )
    .filter(Boolean)
    .join(' · '),
)
</script>

<template>
  <!--
    The card is the button itself: a button cannot shrink below its content,
    so a wrapper button around the card made the whole row overflow the
    screen on a phone.
  -->
  <button
    type="button"
    class="card flex w-full min-w-0 gap-3 overflow-hidden p-3 text-left transition"
    :class="soldOut ? 'opacity-60' : 'hover:shadow-lift'"
    @click="emit('click')"
  >
    <DishImage
      class="w-24 shrink-0 sm:w-28"
      :src="item.image_url"
      :id="item.id"
      :alt="i18n.pick(item.name_en, item.name_zh)"
      :seed="item.name_en"
      ratio="square"
      rounded="rounded-xl"
    />

    <div class="flex min-w-0 flex-1 flex-col">
      <div class="flex items-start justify-between gap-2">
        <h3 class="min-w-0 truncate font-medium text-ink-900">
          {{ i18n.pick(item.name_en, item.name_zh) }}
        </h3>
        <span class="shrink-0 font-semibold tabular-nums text-ink-900">
          {{ format(item.price_twd) }}
        </span>
      </div>

      <p
        v-if="i18n.pick(item.desc_en, item.desc_zh)"
        class="mt-0.5 line-clamp-2 text-sm text-ink-500"
      >
        {{ i18n.pick(item.desc_en, item.desc_zh) }}
      </p>

      <div class="mt-2 flex flex-wrap items-center gap-1.5">
        <span
          v-if="soldOut"
          class="rounded-full bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-700"
        >
          {{ i18n.t('catalog.soldOut') }}
        </span>
        <span v-else class="text-xs text-ink-500">{{ stockLabel }}</span>

        <DietaryBadges :dietary="item.dietary_flags" :allergens="item.allergens" />
      </div>

      <p v-if="optionSummary" class="mt-auto truncate pt-1.5 text-xs text-ink-500">
        {{ optionSummary }}
      </p>
    </div>
  </button>
</template>
