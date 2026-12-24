<script setup lang="ts">
import { computed } from 'vue'

import type { VendorMenuItem } from '@/api/types'
import DishImage from '@/components/DishImage.vue'
import { useI18nStore } from '@/stores/i18n'

const props = defineProps<{
  item: VendorMenuItem
  selected: boolean
}>()

const emit = defineEmits<{
  select: []
  toggleAvailability: []
  toggleHidden: []
}>()

const i18n = useI18nStore()

const soldOut = computed(() => !props.item.is_available)
</script>

<template>
  <li>
    <button
      type="button"
      class="flex w-full items-center gap-3 px-3 py-2.5 text-left transition"
      :class="selected ? 'bg-brand-50' : 'hover:bg-ink-50'"
      @click="emit('select')"
    >
      <DishImage
        class="size-12 shrink-0"
        :src="item.image_url"
        :alt="i18n.pick(item.name_en, item.name_zh)"
        :seed="item.name_en"
        ratio="square"
        rounded="rounded-lg"
      />

      <span class="min-w-0 flex-1">
        <span class="flex items-center gap-1.5">
          <span class="truncate text-sm font-medium text-ink-900">
            {{ i18n.pick(item.name_en, item.name_zh) }}
          </span>
          <span
            v-if="item.is_hidden"
            class="shrink-0 rounded bg-ink-200 px-1.5 py-0.5 text-[10px] font-medium text-ink-600"
          >
            {{ i18n.t('vendor.hiddenBadge') }}
          </span>
        </span>
        <span class="text-xs text-ink-500">NT${{ item.price_twd }}</span>
      </span>

      <span class="flex shrink-0 items-center gap-1" @click.stop>
        <span
          class="rounded-full px-2 py-0.5 text-[11px] font-medium"
          :class="soldOut ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'"
        >
          {{ soldOut ? i18n.t('vendor.soldOut') : '✓' }}
        </span>
      </span>
    </button>

    <!-- The two quick switches, so the vendor does not have to open the dish -->
    <div class="flex gap-2 px-3 pb-2.5">
      <label class="flex items-center gap-1.5 text-[11px] text-ink-600">
        <input
          type="checkbox"
          class="size-3.5 rounded border-ink-300"
          :checked="soldOut"
          @change="emit('toggleAvailability')"
        />
        {{ i18n.t('vendor.soldOut') }}
      </label>
      <label class="flex items-center gap-1.5 text-[11px] text-ink-600">
        <input
          type="checkbox"
          class="size-3.5 rounded border-ink-300"
          :checked="item.is_hidden"
          @change="emit('toggleHidden')"
        />
        {{ i18n.t('vendor.hidden') }}
      </label>
    </div>
  </li>
</template>
