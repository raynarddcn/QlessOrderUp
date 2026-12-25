<script setup lang="ts">
import { gradientFor } from '@/api/media'

/**
 * What a screen shows when there is nothing to show.
 *
 * The artwork is the same gradient the pictures use, so an empty screen
 * still looks designed rather than broken.
 */
const props = withDefaults(
  defineProps<{
    title: string
    description?: string
    seed?: string
    icon?: string
  }>(),
  { description: '', seed: '', icon: '' },
)

const gradient = gradientFor(null, props.seed || props.title)
</script>

<template>
  <div class="flex flex-col items-center justify-center px-6 py-12 text-center">
    <div
      class="mb-4 flex size-16 items-center justify-center rounded-2xl text-2xl shadow-card"
      :style="{
        background: `linear-gradient(135deg, ${gradient.from}, ${gradient.to})`,
      }"
      aria-hidden="true"
    >
      {{ icon || '🍽️' }}
    </div>

    <h3 class="text-base font-semibold text-ink-900">{{ title }}</h3>
    <p v-if="description" class="mt-1.5 max-w-sm text-sm text-ink-500">{{ description }}</p>

    <div class="mt-5 flex flex-wrap justify-center gap-2">
      <slot />
    </div>
  </div>
</template>
