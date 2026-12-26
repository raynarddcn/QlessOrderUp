<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'

/** A small confirm dialog, used for the actions that cannot be undone. */
const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    description?: string
    /** A wider pop-up, for the editors that need the room. */
    wide?: boolean
  }>(),
  { description: '', wide: false },
)

const emit = defineEmits<{ close: [] }>()

function onKey(event: KeyboardEvent): void {
  if (event.key === 'Escape' && props.open) emit('close')
}

onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-end justify-center bg-ink-900/40 p-4 sm:items-center"
      @click.self="emit('close')"
    >
      <div
        class="w-full rounded-2xl bg-white p-5 shadow-lift"
        :class="wide ? 'max-w-2xl' : 'max-w-sm'"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
      >
        <h2 class="text-base font-semibold text-ink-900">{{ title }}</h2>
        <p v-if="description" class="mt-1.5 text-sm text-ink-600">{{ description }}</p>
        <div v-if="$slots.default" class="mt-4">
          <slot />
        </div>
        <div class="mt-5 flex justify-end gap-2">
          <slot name="actions" :close="() => emit('close')" />
        </div>
      </div>
    </div>
  </Teleport>
</template>
