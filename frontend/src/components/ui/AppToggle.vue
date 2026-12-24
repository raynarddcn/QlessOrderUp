<script setup lang="ts">
withDefaults(
  defineProps<{
    label?: string
    description?: string
    disabled?: boolean
  }>(),
  { label: '', description: '', disabled: false },
)

const model = defineModel<boolean>({ required: true })
</script>

<template>
  <label class="flex min-h-11 cursor-pointer items-center gap-3" :class="disabled ? 'opacity-60' : ''">
    <button
      type="button"
      role="switch"
      :aria-checked="model"
      :disabled="disabled"
      class="relative h-6 w-11 shrink-0 rounded-full transition"
      :class="model ? 'bg-brand-600' : 'bg-ink-300'"
      @click="model = !model"
    >
      <span
        class="absolute top-0.5 size-5 rounded-full bg-white shadow transition"
        :class="model ? 'left-[1.375rem]' : 'left-0.5'"
      />
    </button>
    <span v-if="label" class="min-w-0">
      <span class="block text-sm font-medium text-ink-800">{{ label }}</span>
      <span v-if="description" class="block text-xs text-ink-500">{{ description }}</span>
    </span>
  </label>
</template>
