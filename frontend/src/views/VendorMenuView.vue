<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api } from '@/api/client'
import VendorItemRow from '@/components/VendorItemRow.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'

const catalog = useCatalogStore()
const i18n = useI18nStore()

const busy = ref(false)
const error = ref<string | null>(null)
const newItem = ref({ name_en: '', name_zh: '', price_twd: 70 })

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
  })
}

function togglePause(): void {
  if (catalog.selectedStallId === null) return
  const stallId = catalog.selectedStallId
  const pause = !catalog.selectedStall?.pause_orders
  void run(() => api.patch(`/api/vendor/stalls/${stallId}`, { pause_orders: pause }))
}

onMounted(async () => {
  await catalog.loadVendorStalls()
  await catalog.loadVendorMenu()
})
</script>

<template>
  <section class="space-y-6">
    <div class="card p-5">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 class="text-xl font-semibold tracking-tight">{{ i18n.t('vendor.menu') }}</h1>
          <p class="mt-0.5 text-sm text-slate-500">
            {{ i18n.isZh ? '管理餐點、售罄狀態與選項。' : 'Manage dishes, availability and options.' }}
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <select
            v-if="catalog.vendorStalls.length > 1"
            :value="catalog.selectedStallId ?? undefined"
            class="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
            @change="catalog.selectStall(Number(($event.target as HTMLSelectElement).value))"
          >
            <option
              v-for="stall in catalog.vendorStalls"
              :key="stall.id"
              :value="stall.id"
            >
              {{ i18n.pick(stall.name_en, stall.name_zh) }}
            </option>
          </select>

          <label class="flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm">
            <input
              type="checkbox"
              class="size-4 rounded border-slate-300"
              :checked="catalog.selectedStall?.pause_orders ?? false"
              @change="togglePause"
            />
            {{ i18n.isZh ? '暫停接單' : 'Pause orders' }}
          </label>
        </div>
      </div>

      <p v-if="catalog.vendorStalls.length === 0" class="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
        {{ i18n.isZh ? '你還沒有被分配攤販。請聯絡管理員。' : 'You have not been assigned a stall yet. Ask an administrator.' }}
      </p>

      <p v-if="error" class="mt-4 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>
    </div>

    <!-- Add a dish -->
    <div v-if="catalog.selectedStallId !== null" class="card p-4">
      <div class="flex flex-wrap items-end gap-3">
        <label class="text-xs font-medium text-slate-600">
          {{ i18n.isZh ? '餐點名稱' : 'Dish name' }}
          <input
            v-model="newItem.name_en"
            class="mt-1 block w-48 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
          />
        </label>
        <label class="text-xs font-medium text-slate-600">
          {{ i18n.isZh ? '中文' : 'Chinese' }}
          <input
            v-model="newItem.name_zh"
            class="mt-1 block w-40 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
          />
        </label>
        <label class="text-xs font-medium text-slate-600">
          {{ i18n.isZh ? '價格' : 'Price' }}
          <input
            v-model.number="newItem.price_twd"
            type="number"
            min="0"
            class="mt-1 block w-28 rounded-lg border border-slate-300 px-3 py-2 text-sm tabular-nums focus:border-teal-600 focus:outline-none"
          />
        </label>
        <button
          class="rounded-xl bg-teal-700 px-4 py-2 text-sm font-medium text-white transition hover:bg-teal-800 disabled:opacity-50"
          :disabled="busy || !newItem.name_en.trim()"
          @click="addItem"
        >
          {{ i18n.isZh ? '新增餐點' : 'Add dish' }}
        </button>
      </div>
    </div>

    <!-- The menu -->
    <div
      v-for="category in catalog.vendorMenu"
      :key="category.id ?? 'other'"
      class="card overflow-hidden"
    >
      <h2 class="bg-slate-50 px-4 py-2.5 text-sm font-semibold uppercase tracking-wide text-slate-500">
        {{ i18n.pick(category.name_en, category.name_zh) }}
      </h2>
      <ul>
        <VendorItemRow
          v-for="item in category.items"
          :key="item.id"
          :item="item"
          @changed="catalog.loadVendorMenu()"
        />
      </ul>
    </div>

    <p
      v-if="catalog.vendorMenu.length === 0"
      class="rounded-lg bg-slate-50 px-3 py-6 text-center text-sm text-slate-500"
    >
      {{ i18n.t('common.empty') }}
    </p>
  </section>
</template>
