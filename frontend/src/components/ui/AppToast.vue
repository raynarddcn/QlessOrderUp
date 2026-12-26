<script setup lang="ts">
import { watch } from 'vue'

/**
 * A message that floats near the bottom of the screen.
 *
 * It is used for the things the customer has to know about right away --
 * "your cart already has food from another stall" -- because those are
 * said while the sheet is open and the sheet covers the bottom of the
 * screen.
 */
const props = withDefaults(
  defineProps<{
    /** The message. Nothing is shown when it is empty. */
    message: string
    /** How long the message stays, in milliseconds. */
    duration?: number
  }>(),
  { duration: 4000 },
)

const emit = defineEmits<{ close: [] }>()

let timer: number | undefined

watch(
  () => props.message,
  (message) => {
    window.clearTimeout(timer)
    if (message) timer = window.setTimeout(() => emit('close'), props.duration)
  },
  { immediate: true },
)
</script>

<template>
  <Transition
    enter-active-class="transition duration-200 ease-out"
    enter-from-class="translate-y-2 opacity-0"
    leave-active-class="transition duration-150 ease-in"
    leave-to-class="translate-y-2 opacity-0"
  >
    <!--
      The message floats above the sheet's own bar, so it never covers
      the button the customer is about to press again.
    -->
    <div
      v-if="message"
      class="pointer-events-none fixed inset-x-0 z-[60] flex justify-center px-4"
      :style="{ bottom: 'calc(env(safe-area-inset-bottom) + 5.5rem)' }"
      role="status"
      aria-live="polite"
    >
      <p
        class="pointer-events-auto max-w-sm rounded-xl bg-ink-900 px-4 py-3 text-sm font-medium text-white shadow-lift"
      >
        {{ message }}
      </p>
    </div>
  </Transition>
</template>
