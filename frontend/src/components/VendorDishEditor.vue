<script setup lang="ts">
import { ref } from 'vue'

import { api } from '@/api/client'
import type { VendorMenuItem } from '@/api/types'
import AppButton from '@/components/ui/AppButton.vue'
import AppDialog from '@/components/ui/AppDialog.vue'
import AppInput from '@/components/ui/AppInput.vue'
import DishImage from '@/components/DishImage.vue'
import { useI18nStore } from '@/stores/i18n'

const props = defineProps<{ item: VendorMenuItem }>()
const emit = defineEmits<{ changed: []; deleted: [] }>()

const i18n = useI18nStore()

const price = ref(String(props.item.price_twd))
const nameEn = ref(props.item.name_en)
const nameZh = ref(props.item.name_zh)
const busy = ref(false)
const uploading = ref(false)
const error = ref<string | null>(null)
const confirmOpen = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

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

function saveDetails(): void {
  const value = Number(price.value)
  const payload: Record<string, unknown> = {}
  if (nameEn.value !== props.item.name_en) payload.name_en = nameEn.value
  if (nameZh.value !== props.item.name_zh) payload.name_zh = nameZh.value
  if (Number.isFinite(value) && Math.trunc(value) !== props.item.price_twd) {
    payload.price_twd = Math.trunc(value)
  }
  if (Object.keys(payload).length === 0) return
  void run(() => api.patch(`/api/vendor/menu-items/${props.item.id}`, payload))
}

async function uploadPhoto(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  uploading.value = true
  error.value = null
  try {
    const body = new FormData()
    body.append('file', file)
    await api.post(`/api/vendor/menu-items/${props.item.id}/image`, body)
    emit('changed')
  } catch (err) {
    error.value = err instanceof Error ? err.message : i18n.t('vendor.photoFailed')
  } finally {
    uploading.value = false
    input.value = ''
  }
}

function removePhoto(): void {
  void run(async () => {
    await api.delete(`/api/vendor/menu-items/${props.item.id}/image`)
  })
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

function hideDish(): void {
  confirmOpen.value = false
  void run(async () => {
    await api.post(`/api/vendor/menu-items/${props.item.id}/visibility`, { is_hidden: true })
    emit('deleted')
  })
}
</script>

<template>
  <div class="space-y-5">
    <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
      {{ error }}
    </p>

    <!-- The picture -->
    <div class="card p-4">
      <div class="flex items-start gap-4">
        <DishImage
          class="w-28 shrink-0"
          :src="item.image_url"
          :alt="i18n.pick(item.name_en, item.name_zh)"
          :seed="item.name_en"
          ratio="square"
          rounded="rounded-xl"
        />

        <div class="min-w-0 flex-1">
          <h3 class="text-sm font-semibold text-ink-900">{{ i18n.t('common.photo') }}</h3>
          <p class="mt-0.5 text-xs text-ink-500">{{ i18n.t('vendor.photoHint') }}</p>

          <div class="mt-3 flex flex-wrap gap-2">
            <AppButton size="sm" variant="secondary" :loading="uploading" @click="fileInput?.click()">
              {{ item.image_url ? i18n.t('vendor.replacePhoto') : i18n.t('vendor.uploadPhoto') }}
            </AppButton>
            <AppButton v-if="item.image_url" size="sm" variant="ghost" @click="removePhoto">
              {{ i18n.t('vendor.removePhoto') }}
            </AppButton>
          </div>

          <input
            ref="fileInput"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            class="hidden"
            @change="uploadPhoto"
          />
        </div>
      </div>
    </div>

    <!-- The details -->
    <div class="card space-y-3 p-4">
      <AppInput v-model="nameEn" :label="i18n.t('vendor.dishName')" />
      <AppInput v-model="nameZh" :label="i18n.t('vendor.chineseName')" />
      <AppInput v-model="price" type="number" :label="i18n.t('vendor.price')" />

      <AppButton size="sm" :loading="busy" @click="saveDetails">
        {{ i18n.t('common.save') }}
      </AppButton>
    </div>

    <!-- The option groups -->
    <div class="card space-y-3 p-4">
      <h3 class="text-sm font-semibold text-ink-900">{{ i18n.t('vendor.options') }}</h3>

      <div
        v-for="group in item.option_groups"
        :key="group.id"
        class="rounded-xl border border-ink-200 p-3"
      >
        <div class="flex items-start justify-between gap-2">
          <p class="text-sm font-medium text-ink-800">
            {{ i18n.pick(group.name_en, group.name_zh) }}
            <span class="text-xs font-normal text-ink-400">
              · {{ group.selection_type }} · max {{ group.max_selections }}
            </span>
          </p>
          <button
            class="shrink-0 text-xs font-medium text-rose-600 transition hover:underline"
            @click="deleteGroup(group.id)"
          >
            {{ i18n.t('vendor.deleteGroup') }}
          </button>
        </div>

        <ul class="mt-2 space-y-1">
          <li
            v-for="choice in group.choices"
            :key="choice.id"
            class="flex items-center justify-between text-xs text-ink-600"
          >
            <span>
              {{ i18n.pick(choice.name_en, choice.name_zh) }}
              <span v-if="choice.price_delta_twd" class="text-ink-400">
                ({{ choice.price_delta_twd > 0 ? '+' : '' }}NT${{ choice.price_delta_twd }})
              </span>
            </span>
            <button class="px-1 text-rose-600 transition hover:underline" @click="deleteChoice(choice.id)">
              &times;
            </button>
          </li>
        </ul>

        <div class="mt-2 flex flex-wrap items-center gap-2">
          <input
            v-model="choiceDraft(group.id).name_en"
            :placeholder="i18n.t('common.dish')"
            class="w-28 rounded-lg border border-ink-200 px-2 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
          />
          <input
            v-model="choiceDraft(group.id).name_zh"
            placeholder="中文"
            class="w-20 rounded-lg border border-ink-200 px-2 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
          />
          <input
            v-model.number="choiceDraft(group.id).price_delta_twd"
            type="number"
            :placeholder="i18n.t('vendor.extraPrice')"
            class="w-24 rounded-lg border border-ink-200 px-2 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
          />
          <AppButton size="sm" variant="secondary" @click="addChoice(group.id)">
            {{ i18n.t('vendor.addChoice') }}
          </AppButton>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2 rounded-xl bg-ink-50 p-3">
        <input
          v-model="newGroup.name_en"
          :placeholder="i18n.t('vendor.options')"
          class="w-32 rounded-lg border border-ink-200 px-2 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
        />
        <input
          v-model="newGroup.name_zh"
          placeholder="中文"
          class="w-20 rounded-lg border border-ink-200 px-2 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
        />
        <select
          v-model="newGroup.selection_type"
          class="rounded-lg border border-ink-200 px-2 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
        >
          <option value="single">{{ i18n.t('vendor.pickOne') }}</option>
          <option value="multiple">{{ i18n.t('vendor.pickAny') }}</option>
        </select>
        <AppButton size="sm" @click="addOptionGroup">{{ i18n.t('vendor.addGroup') }}</AppButton>
      </div>
    </div>

    <!-- The dangerous action -->
    <div class="card p-4">
      <AppButton variant="danger" size="sm" @click="confirmOpen = true">
        {{ i18n.t('vendor.deleteDish') }}
      </AppButton>
    </div>

    <AppDialog
      :open="confirmOpen"
      :title="i18n.t('vendor.deleteDish')"
      :description="i18n.t('vendor.deleteDishConfirm')"
      @close="confirmOpen = false"
    >
      <template #actions="{ close }">
        <AppButton variant="secondary" size="sm" @click="close()">
          {{ i18n.t('common.cancel') }}
        </AppButton>
        <AppButton variant="danger" size="sm" @click="hideDish">
          {{ i18n.t('common.confirm') }}
        </AppButton>
      </template>
    </AppDialog>
  </div>
</template>
