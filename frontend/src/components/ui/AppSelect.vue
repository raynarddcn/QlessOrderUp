<script setup lang="ts">
withDefaults(
  defineProps<{
    label?: string
    hint?: string
    error?: string | null
    disabled?: boolean
  }>(),
  { label: '', hint: '', error: null, disabled: false },
)

const model = defineModel<string | number | null>()
</script>

<template>
  <label class="block">
    <span v-if="label" class="mb-1 block text-xs font-medium text-ink-600">{{ label }}</span>
    <select
      v-model="model"
      :disabled="disabled"
      class="w-full appearance-none rounded-xl border bg-white px-3 py-2.5 text-base transition disabled:bg-ink-50"
      :class="error ? 'border-rose-300' : 'border-ink-200 focus:border-brand-500'"
    >
      <slot />
    </select>
    <span v-if="error" class="mt-1 block text-xs text-rose-600">{{ error }}</span>
    <span v-else-if="hint" class="mt-1 block text-xs text-ink-500">{{ hint }}</span>
  </label>
</template>
