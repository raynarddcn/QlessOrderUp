<script setup lang="ts">
import { computed } from 'vue'

import type { MenuItem } from '@/api/types'
import DietaryBadges from '@/components/DietaryBadges.vue'
import { useMoney } from '@/composables/useMoney'
import { useI18nStore } from '@/stores/i18n'

const props = defineProps<{ item: MenuItem }>()

const i18n = useI18nStore()
const { format } = useMoney()

const soldOut = computed(() => !props.item.is_available)

const stockLabel = computed(() => {
  if (props.item.stock_qty === null) return i18n.t('catalog.unlimited')
  return i18n.t('catalog.stockLeft', { count: props.item.stock_qty })
})

const optionSummary = computed(() =>
  props.item.option_groups
    .map((group) => {
      const names = group.choices
        .filter((choice) => choice.is_available)
        .map((choice) => i18n.pick(choice.name_en, choice.name_zh))
      return names.join(' / ')
    })
    .filter(Boolean)
    .join(' · '),
)
</script>

<template>
  <article
    class="card p-4 transition"
    :class="soldOut ? 'opacity-60' : 'hover:shadow-md'"
  >
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0">
        <h3 class="truncate font-medium" :class="soldOut ? 'text-slate-500' : ''">
          {{ i18n.pick(item.name_en, item.name_zh) }}
        </h3>
        <p
          v-if="i18n.pick(item.desc_en, item.desc_zh)"
          class="mt-0.5 line-clamp-2 text-sm text-slate-500"
        >
          {{ i18n.pick(item.desc_en, item.desc_zh) }}
        </p>
      </div>

      <span class="shrink-0 font-semibold tabular-nums">{{ format(item.price_twd) }}</span>
    </div>

    <div class="mt-3 flex flex-wrap items-center gap-2">
      <span
        v-if="soldOut"
        class="rounded-full bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-700"
      >
        {{ i18n.t('catalog.soldOut') }}
      </span>
      <span v-else class="text-xs text-slate-500">{{ stockLabel }}</span>

      <DietaryBadges :dietary="item.dietary_flags" :allergens="item.allergens" />
    </div>

    <p v-if="optionSummary" class="mt-2 truncate text-xs text-slate-400">
      {{ optionSummary }}
    </p>
  </article>
</template>
