<script setup lang="ts">
import { ref } from 'vue'

import { api } from '@/api/client'
import type { VendorMenuItem } from '@/api/types'
import { useI18nStore } from '@/stores/i18n'

const props = defineProps<{ item: VendorMenuItem }>()
const emit = defineEmits<{ changed: [] }>()

const i18n = useI18nStore()

const price = ref(String(props.item.price_twd))
const expanded = ref(false)
const busy = ref(false)
const error = ref<string | null>(null)

const newGroup = ref({ name_en: '', name_zh: '', selection_type: 'multiple' as 'single' | 'multiple' })
const newChoice = ref<Record<number, { name_en: string; name_zh: string; price_delta_twd: number }>>({})

async function run(action: () => Promise<unknown>): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await action()
    emit('changed')
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

function savePrice(): void {
  const value = Number(price.value)
  if (!Number.isFinite(value) || value < 0 || value === props.item.price_twd) return
  void run(() =>
    api.patch(`/api/vendor/menu-items/${props.item.id}`, { price_twd: Math.trunc(value) }),
  )
}

function toggleAvailability(): void {
  void run(() =>
    api.post(`/api/vendor/menu-items/${props.item.id}/availability`, {
      is_available: !props.item.is_available,
    }),
  )
}

function toggleHidden(): void {
  void run(() =>
    api.post(`/api/vendor/menu-items/${props.item.id}/visibility`, {
      is_hidden: !props.item.is_hidden,
    }),
  )
}

function addOptionGroup(): void {
  if (!newGroup.value.name_en.trim()) return
  void run(async () => {
    await api.post(`/api/vendor/menu-items/${props.item.id}/option-groups`, {
      menu_item_id: props.item.id,
      name_en: newGroup.value.name_en.trim(),
      name_zh: newGroup.value.name_zh.trim() || newGroup.value.name_en.trim(),
      selection_type: newGroup.value.selection_type,
      is_required: false,
      min_selections: 0,
      max_selections: newGroup.value.selection_type === 'single' ? 1 : 5,
    })
    newGroup.value = { name_en: '', name_zh: '', selection_type: 'multiple' }
  })
}

function choiceDraft(groupId: number) {
  if (!newChoice.value[groupId]) {
    newChoice.value[groupId] = { name_en: '', name_zh: '', price_delta_twd: 0 }
  }
  return newChoice.value[groupId]
}

function addChoice(groupId: number): void {
  const draft = choiceDraft(groupId)
  if (!draft.name_en.trim()) return
  void run(async () => {
    await api.post(`/api/vendor/option-groups/${groupId}/choices`, {
      name_en: draft.name_en.trim(),
      name_zh: draft.name_zh.trim() || draft.name_en.trim(),
      price_delta_twd: Math.trunc(Number(draft.price_delta_twd) || 0),
    })
    draft.name_en = ''
    draft.name_zh = ''
    draft.price_delta_twd = 0
  })
}

function deleteChoice(choiceId: number): void {
  void run(() => api.delete(`/api/vendor/option-choices/${choiceId}`))
}

function deleteGroup(groupId: number): void {
  void run(() => api.delete(`/api/vendor/option-groups/${groupId}`))
}
</script>

<template>
  <li class="border-b border-slate-100 px-4 py-3 last:border-b-0">
    <div class="flex flex-wrap items-center gap-3">
      <div class="min-w-0 flex-1">
        <p class="truncate font-medium">
          {{ i18n.pick(item.name_en, item.name_zh) }}
          <span v-if="item.is_hidden" class="ml-2 rounded bg-slate-200 px-1.5 py-0.5 text-xs text-slate-600">
            hidden
          </span>
          <span v-if="!item.is_available" class="ml-2 rounded bg-rose-100 px-1.5 py-0.5 text-xs text-rose-700">
            {{ i18n.t('catalog.soldOut') }}
          </span>
        </p>
        <p class="text-xs text-slate-400">
          {{ i18n.pick(item.name_zh, item.name_en) }}
        </p>
      </div>

      <label class="flex items-center gap-1.5 text-xs text-slate-600">
        NT$
        <input
          v-model="price"
          type="number"
          min="0"
          class="w-20 rounded-lg border border-slate-300 px-2 py-1 text-right text-sm tabular-nums focus:border-teal-600 focus:outline-none"
          @blur="savePrice"
          @keyup.enter="savePrice"
        />
      </label>

      <label class="flex items-center gap-1.5 text-xs text-slate-600">
        <input
          type="checkbox"
          class="size-4 rounded border-slate-300"
          :checked="!item.is_available"
          @change="toggleAvailability"
        />
        {{ i18n.isZh ? '售罄' : 'Sold out' }}
      </label>

      <label class="flex items-center gap-1.5 text-xs text-slate-600">
        <input
          type="checkbox"
          class="size-4 rounded border-slate-300"
          :checked="item.is_hidden"
          @change="toggleHidden"
        />
        {{ i18n.isZh ? '隱藏' : 'Hidden' }}
      </label>

      <button
        class="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-50"
        @click="expanded = !expanded"
      >
        {{ i18n.isZh ? '選項' : 'Options' }}
        ({{ item.option_groups.length }})
      </button>
    </div>

    <p v-if="error" class="mt-2 rounded-lg bg-rose-50 px-3 py-1.5 text-xs text-rose-700">
      {{ error }}
    </p>

    <!-- Option groups -->
    <div v-if="expanded" class="mt-3 space-y-3 rounded-xl bg-slate-50 p-3">
      <div
        v-for="group in item.option_groups"
        :key="group.id"
        class="rounded-lg border border-slate-200 bg-white p-3"
      >
        <div class="flex items-center justify-between">
          <p class="text-sm font-medium">
            {{ i18n.pick(group.name_en, group.name_zh) }}
            <span class="text-xs text-slate-400">
              · {{ group.selection_type }}
              <template v-if="group.is_required"> · required</template>
              · max {{ group.max_selections }}
            </span>
          </p>
          <button
            class="text-xs font-medium text-rose-600 hover:underline"
            @click="deleteGroup(group.id)"
          >
            {{ i18n.isZh ? '刪除' : 'Delete' }}
          </button>
        </div>

        <ul class="mt-2 space-y-1">
          <li
            v-for="choice in group.choices"
            :key="choice.id"
            class="flex items-center justify-between text-xs text-slate-600"
          >
            <span>
              {{ i18n.pick(choice.name_en, choice.name_zh) }}
              <span v-if="choice.price_delta_twd" class="text-slate-400">
                ({{ choice.price_delta_twd > 0 ? '+' : '' }}NT${{ choice.price_delta_twd }})
              </span>
            </span>
            <button class="text-rose-600 hover:underline" @click="deleteChoice(choice.id)">
              &times;
            </button>
          </li>
        </ul>

        <div class="mt-2 flex flex-wrap items-center gap-2">
          <input
            v-model="choiceDraft(group.id).name_en"
            :placeholder="i18n.isZh ? '選項名稱' : 'Choice name'"
            class="w-32 rounded-lg border border-slate-300 px-2 py-1 text-xs focus:border-teal-600 focus:outline-none"
          />
          <input
            v-model="choiceDraft(group.id).name_zh"
            placeholder="中文"
            class="w-24 rounded-lg border border-slate-300 px-2 py-1 text-xs focus:border-teal-600 focus:outline-none"
          />
          <input
            v-model.number="choiceDraft(group.id).price_delta_twd"
            type="number"
            :placeholder="i18n.isZh ? '加價' : 'Extra NT$'"
            class="w-24 rounded-lg border border-slate-300 px-2 py-1 text-xs focus:border-teal-600 focus:outline-none"
          />
          <button
            class="rounded-lg bg-slate-800 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-700"
            @click="addChoice(group.id)"
          >
            {{ i18n.isZh ? '新增' : 'Add' }}
          </button>
        </div>
      </div>

      <!-- Add a group -->
      <div class="flex flex-wrap items-center gap-2">
        <input
          v-model="newGroup.name_en"
          :placeholder="i18n.isZh ? '選項群組' : 'Group name'"
          class="w-36 rounded-lg border border-slate-300 px-2 py-1 text-xs focus:border-teal-600 focus:outline-none"
        />
        <input
          v-model="newGroup.name_zh"
          placeholder="中文"
          class="w-24 rounded-lg border border-slate-300 px-2 py-1 text-xs focus:border-teal-600 focus:outline-none"
        />
        <select
          v-model="newGroup.selection_type"
          class="rounded-lg border border-slate-300 px-2 py-1 text-xs focus:border-teal-600 focus:outline-none"
        >
          <option value="single">{{ i18n.isZh ? '單選' : 'Pick one' }}</option>
          <option value="multiple">{{ i18n.isZh ? '多選' : 'Pick any' }}</option>
        </select>
        <button
          class="rounded-lg bg-teal-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-teal-800"
          @click="addOptionGroup"
        >
          {{ i18n.isZh ? '新增選項群組' : 'Add group' }}
        </button>
      </div>
    </div>
  </li>
</template>
