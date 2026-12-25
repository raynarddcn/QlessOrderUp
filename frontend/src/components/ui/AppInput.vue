<script setup lang="ts">
withDefaults(
  defineProps<{
    label?: string
    hint?: string
    error?: string | null
    type?: string
    placeholder?: string
    min?: number
    step?: number
    disabled?: boolean
  }>(),
  { label: '', hint: '', error: null, type: 'text', placeholder: '', disabled: false },
)

const model = defineModel<string | number>()
</script>

<template>
  <label class="block">
    <span v-if="label" class="mb-1 block text-xs font-medium text-ink-600">{{ label }}</span>
    <input
      v-model="model"
      :type="type"
      :placeholder="placeholder"
      :min="min"
      :step="step"
      :disabled="disabled"
      class="w-full rounded-xl border px-3 py-2.5 text-base transition placeholder:text-ink-500 disabled:bg-ink-50 disabled:text-ink-500"
      :class="error ? 'border-rose-300 focus:border-rose-500' : 'border-ink-200 focus:border-brand-500'"
    />
    <span v-if="error" class="mt-1 block text-xs text-rose-600">{{ error }}</span>
    <span v-else-if="hint" class="mt-1 block text-xs text-ink-500">{{ hint }}</span>
  </label>
</template>
