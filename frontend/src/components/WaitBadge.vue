<script setup lang="ts">
import { computed } from 'vue'

import { useI18nStore } from '@/stores/i18n'

/**
 * How long the customer has to wait for a stall.
 *
 * The point is to let a student pick between two stalls -- "this one is
 * free now, that one is 25 minutes away".
 */
const props = defineProps<{
  waitMinutes: number | null
  isOpen: boolean
  pauseOrders?: boolean
  message?: string
}>()

const i18n = useI18nStore()

const label = computed(() => {
  if (props.pauseOrders) return i18n.t('wait.paused')
  if (props.message === 'closed' || !props.isOpen) return i18n.t('wait.closed')
  if (props.message === 'full' || props.waitMinutes === null) return i18n.t('wait.full')
  if (props.waitMinutes <= 2) return i18n.t('wait.now')
  return i18n.t('wait.minutes', { count: props.waitMinutes })
})

const tone = computed(() => {
  if (props.pauseOrders || !props.isOpen) return 'neutral'
  if (props.waitMinutes === null) return 'danger'
  if (props.waitMinutes <= 10) return 'success'
  return 'warning'
})
</script>

<template>
  <span
    class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium"
    :class="{
      'bg-emerald-100 text-emerald-700': tone === 'success',
      'bg-amber-100 text-amber-800': tone === 'warning',
      'bg-rose-100 text-rose-700': tone === 'danger',
      'bg-ink-200 text-ink-600': tone === 'neutral',
    }"
  >
    {{ label }}
  </span>
</template>
