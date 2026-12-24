<script setup lang="ts">
/** A placeholder that has the shape of the content that is coming. */
withDefaults(defineProps<{ lines?: number; withImage?: boolean }>(), {
  lines: 2,
  withImage: true,
})
</script>

<template>
  <div class="card overflow-hidden p-0">
    <div v-if="withImage" class="aspect-[4/3] w-full animate-pulse bg-ink-200" />
    <div class="space-y-2 p-4">
      <div class="h-3.5 w-2/3 animate-pulse rounded bg-ink-200" />
      <div
        v-for="line in lines"
        :key="line"
        class="h-3 animate-pulse rounded bg-ink-100"
        :class="line === 1 ? 'w-full' : 'w-4/5'"
      />
    </div>
  </div>
</template>
