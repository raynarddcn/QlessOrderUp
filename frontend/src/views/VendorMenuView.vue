<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { api } from '@/api/client'
import type { VendorMenuItem } from '@/api/types'
import DishImage from '@/components/DishImage.vue'
import VendorDishEditor from '@/components/VendorDishEditor.vue'
import VendorDishRow from '@/components/VendorDishRow.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppToggle from '@/components/ui/AppToggle.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'

const catalog = useCatalogStore()
const i18n = useI18nStore()

const selectedId = ref<number | null>(null)
const search = ref('')
const busy = ref(false)
const error = ref<string | null>(null)
const showAdd = ref(false)
const newItem = ref({ name_en: '', name_zh: '', price_twd: 70 })

const allItems = computed(() =>
  catalog.vendorMenu.flatMap((category) => category.items),
)

const visibleItems = computed(() => {
  const term = search.value.trim().toLowerCase()
  if (!term) return allItems.value
  return allItems.value.filter((item) =>
    `${item.name_en} ${item.name_zh}`.toLowerCase().includes(term),
  )
})

const selectedItem = computed<VendorMenuItem | null>(
  () => allItems.value.find((item) => item.id === selectedId.value) ?? null,
)

onMounted(async () => {
  await catalog.loadVendorStalls()
  await catalog.loadVendorMenu()
  if (visibleItems.value.length) selectedId.value = visibleItems.value[0].id
})

watch(
  () => catalog.vendorMenu,
  () => {
    if (selectedId.value === null && visibleItems.value.length) {
      selectedId.value = visibleItems.value[0].id
    }
  },
)

async function run(action: () => Promise<unknown>): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await action()
    await catalog.loadVendorMenu()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

function addItem(): void {
  if (!newItem.value.name_en.trim() || catalog.selectedStallId === null) return
  const stallId = catalog.selectedStallId
  void run(async () => {
    await api.post('/api/vendor/menu-items', {
      stall_id: stallId,
      name_en: newItem.value.name_en.trim(),
      name_zh: newItem.value.name_zh.trim() || newItem.value.name_en.trim(),
      price_twd: Math.trunc(Number(newItem.value.price_twd) || 0),
      dietary_flags: [],
      allergens: [],
    })
    newItem.value = { name_en: '', name_zh: '', price_twd: 70 }
    showAdd.value = false
  })
}

function toggleAvailability(item: VendorMenuItem): void {
  void run(() =>
    api.post(`/api/vendor/menu-items/${item.id}/availability`, {
      is_available: !item.is_available,
    }),
  )
}

function toggleHidden(item: VendorMenuItem): void {
  void run(() =>
    api.post(`/api/vendor/menu-items/${item.id}/visibility`, {
      is_hidden: !item.is_hidden,
    }),
  )
}

function togglePause(): void {
  if (catalog.selectedStallId === null) return
  const stallId = catalog.selectedStallId
  const pause = !catalog.selectedStall?.pause_orders
  void run(() => api.patch(`/api/vendor/stalls/${stallId}`, { pause_orders: pause }))
}

async function uploadStallPhoto(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || catalog.selectedStallId === null) return
  const stallId = catalog.selectedStallId
  const body = new FormData()
  body.append('file', file)
  await run(async () => {
    await api.post(`/api/vendor/stalls/${stallId}/image`, body)
    await catalog.loadVendorStalls()
  })
  input.value = ''
}
</script>

<template>
  <section class="space-y-5">
    <!-- The administrator may have hidden this stall from the customers. -->
    <p
      v-if="catalog.selectedStall?.hidden"
      class="rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900"
    >
      {{ i18n.t('vendor.hiddenByAdmin') }}
    </p>

    <PageHeader
      :title="i18n.t('vendor.menu')"
      :description="i18n.isZh ? '管理餐點、售罄狀態與照片。' : 'Manage dishes, availability and photos.'"
    >
      <AppButton size="sm" @click="showAdd = !showAdd">
        {{ i18n.t('vendor.addDish') }}
      </AppButton>
    </PageHeader>

    <!-- The stall -->
    <div class="card p-4">
      <div class="flex flex-wrap items-center gap-4">
        <DishImage
          class="w-20 shrink-0"
          :src="catalog.selectedStall?.image_url"
          :alt="catalog.selectedStall?.name_en"
          :seed="catalog.selectedStall?.name_en"
          ratio="square"
          rounded="rounded-xl"
        />

        <div class="min-w-0 flex-1 space-y-3">
          <AppSelect
            v-if="catalog.vendorStalls.length > 1"
            v-model="catalog.selectedStallId"
            @change="catalog.selectStall(Number(catalog.selectedStallId))"
          >
            <option v-for="stall in catalog.vendorStalls" :key="stall.id" :value="stall.id">
              {{ i18n.pick(stall.name_en, stall.name_zh) }}
            </option>
          </AppSelect>

          <div class="flex flex-wrap items-center gap-3">
            <AppToggle
              :model-value="catalog.selectedStall?.pause_orders ?? false"
              :label="i18n.t('vendor.pauseOrders')"
              @update:model-value="togglePause"
            />
            <button
              class="rounded-lg border border-ink-200 px-3 py-1.5 text-xs font-medium text-ink-700 transition hover:bg-ink-50"
              @click="($refs.stallFile as HTMLInputElement)?.click()"
            >
              {{ i18n.t('vendor.uploadPhoto') }}
            </button>
            <input
              ref="stallFile"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              class="hidden"
              @change="uploadStallPhoto"
            />
          </div>
        </div>
      </div>
    </div>

    <EmptyState
      v-if="catalog.vendorStalls.length === 0"
      :title="i18n.t('state.noStallAssigned.title')"
      :description="i18n.t('state.noStallAssigned.description')"
      icon="🏪"
    />

    <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{{ error }}</p>

    <!-- Add a dish -->
    <div v-if="showAdd" class="card p-4">
      <div class="grid gap-3 sm:grid-cols-3">
        <AppInput v-model="newItem.name_en" :label="i18n.t('vendor.dishName')" />
        <AppInput v-model="newItem.name_zh" :label="i18n.t('vendor.chineseName')" />
        <AppInput v-model.number="newItem.price_twd" type="number" :label="i18n.t('vendor.price')" />
      </div>
      <div class="mt-3 flex justify-end gap-2">
        <AppButton variant="secondary" size="sm" @click="showAdd = false">
          {{ i18n.t('common.cancel') }}
        </AppButton>
        <AppButton size="sm" :loading="busy" @click="addItem">
          {{ i18n.t('common.save') }}
        </AppButton>
      </div>
    </div>

    <!-- The two panes -->
    <div v-if="catalog.vendorStalls.length" class="grid gap-4 lg:grid-cols-[22rem_1fr]">
      <!-- The list -->
      <div class="card overflow-hidden">
        <div class="border-b border-ink-100 p-3">
          <input
            v-model="search"
            type="search"
            :placeholder="i18n.t('vendor.searchDishes')"
            class="w-full rounded-xl border border-ink-200 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
          />
        </div>

        <ul class="max-h-[60vh] divide-y divide-ink-100 overflow-y-auto">
          <VendorDishRow
            v-for="item in visibleItems"
            :key="item.id"
            :item="item"
            :selected="item.id === selectedId"
            @select="selectedId = item.id"
            @toggle-availability="toggleAvailability(item)"
            @toggle-hidden="toggleHidden(item)"
          />
        </ul>

        <p v-if="visibleItems.length === 0" class="px-4 py-8 text-center text-sm text-ink-500">
          {{ i18n.t('state.noDishes.title') }}
        </p>
      </div>

      <!-- The editor -->
      <div v-if="selectedItem">
        <VendorDishEditor
          :key="selectedItem.id"
          :item="selectedItem"
          @changed="catalog.loadVendorMenu()"
          @deleted="catalog.loadVendorMenu()"
        />
      </div>
      <div v-else class="card">
        <EmptyState
          :title="i18n.t('state.noDishes.title')"
          :description="i18n.t('state.noDishes.description')"
          icon="🍽️"
        />
      </div>
    </div>
  </section>
</template>
