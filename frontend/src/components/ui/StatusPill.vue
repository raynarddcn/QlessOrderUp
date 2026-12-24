<script setup lang="ts">
import AppBadge from '@/components/ui/AppBadge.vue'

/** The small pill that says whether a stall is open, or a dish is sold out. */
withDefaults(
  defineProps<{
    tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info' | 'brand'
    label: string
  }>(),
  { tone: 'neutral' },
)
</script>

<template>
  <AppBadge :tone="tone">{{ label }}</AppBadge>
</template>
