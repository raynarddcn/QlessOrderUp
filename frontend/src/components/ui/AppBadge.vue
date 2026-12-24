<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info' | 'brand'
    size?: 'sm' | 'md'
  }>(),
  { tone: 'neutral', size: 'sm' },
)

const TONES: Record<string, string> = {
  neutral: 'bg-ink-100 text-ink-600',
  success: 'bg-emerald-100 text-emerald-800',
  warning: 'bg-amber-100 text-amber-800',
  danger: 'bg-rose-100 text-rose-700',
  info: 'bg-sky-100 text-sky-800',
  brand: 'bg-brand-100 text-brand-800',
}

const classes = computed(
  () =>
    [
      'inline-flex items-center gap-1 rounded-full font-medium',
      props.size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-sm',
      TONES[props.tone],
    ].join(' '),
)
</script>

<template>
  <span :class="classes"><slot /></span>
</template>
