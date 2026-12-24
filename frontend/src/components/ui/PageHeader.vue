<script setup lang="ts">
/** The heading of a screen, with its actions on the right. */
withDefaults(defineProps<{ title: string; description?: string }>(), {
  description: '',
})
</script>

<template>
  <header class="flex flex-wrap items-start justify-between gap-3">
    <div class="min-w-0">
      <h1 class="text-xl font-semibold tracking-tight text-ink-900 sm:text-2xl">{{ title }}</h1>
      <p v-if="description" class="mt-1 text-sm text-ink-500">{{ description }}</p>
    </div>
    <div class="flex shrink-0 items-center gap-2">
      <slot />
    </div>
  </header>
</template>
