<script setup lang="ts">
import { computed } from 'vue'

import { useI18nStore } from '@/stores/i18n'

const props = defineProps<{
  dietary: string[]
  allergens: string[]
}>()

const i18n = useI18nStore()

const DIETARY_LABELS: Record<string, { en: string; zh: string; style: string }> = {
  veg: { en: 'Vegetarian', zh: '素食', style: 'bg-emerald-100 text-emerald-800' },
  halal: { en: 'Halal', zh: '清真', style: 'bg-sky-100 text-sky-800' },
}

const ALLERGEN_LABELS: Record<string, { en: string; zh: string }> = {
  peanut: { en: 'Peanut', zh: '花生' },
  dairy: { en: 'Dairy', zh: '乳製品' },
  gluten: { en: 'Gluten', zh: '麩質' },
  soy: { en: 'Soy', zh: '大豆' },
  shellfish: { en: 'Shellfish', zh: '貝類' },
  egg: { en: 'Egg', zh: '蛋' },
}

const dietaryBadges = computed(() =>
  props.dietary
    .filter((flag) => flag in DIETARY_LABELS)
    .map((flag) => ({ flag, ...DIETARY_LABELS[flag] })),
)

const allergenBadges = computed(() =>
  props.allergens
    .filter((allergen) => allergen in ALLERGEN_LABELS)
    .map((allergen) => ({ allergen, ...ALLERGEN_LABELS[allergen] })),
)
</script>

<template>
  <div class="flex flex-wrap items-center gap-1.5">
    <span
      v-for="badge in dietaryBadges"
      :key="badge.flag"
      class="rounded-full px-2 py-0.5 text-xs font-medium"
      :class="badge.style"
    >
      {{ i18n.pick(badge.en, badge.zh) }}
    </span>

    <span
      v-for="badge in allergenBadges"
      :key="badge.allergen"
      class="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800"
      :title="i18n.t('catalog.dietary.asReported')"
    >
      {{ i18n.pick(badge.en, badge.zh) }}
    </span>
  </div>
</template>
