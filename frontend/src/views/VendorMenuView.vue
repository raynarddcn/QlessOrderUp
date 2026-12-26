<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { api } from '@/api/client'
import type { VendorMenuItem } from '@/api/types'
import DishImage from '@/components/DishImage.vue'
import VendorDishEditor from '@/components/VendorDishEditor.vue'
import VendorShell from '@/components/layout/VendorShell.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppDialog from '@/components/ui/AppDialog.vue'
import AppInput from '@/components/ui/AppInput.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'

/**
 * The vendor's menu.
 *
 * A **list** of the dishes. Pressing *Edit* opens a pop-up with everything
 * that can be changed: the photo, the names, the price, the stock, and the
 * option groups.
 */
const catalog = useCatalogStore()
const i18n = useI18nStore()

const search = ref('')
const busy = ref(false)
const error = ref<string | null>(null)
const editing = ref<VendorMenuItem | null>(null)
const adding = ref(false)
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

const categories = computed(() =>
  catalog.vendorMenu
    .map((category) => ({
      name: i18n.pick(category.name_en, category.name_zh),
      items: category.items.filter((item) => visibleItems.value.includes(item)),
    }))
    .filter((category) => category.items.length > 0),
)

onMounted(async () => {
  await catalog.loadVendorStalls()
  await catalog.loadVendorMenu()
})

watch(
  () => catalog.vendorMenu,
  () => {
    // The item in the pop-up may have been changed or removed.
    if (editing.value && !allItems.value.some((item) => item.id === editing.value?.id)) {
      editing.value = null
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
    adding.value = false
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
</script>

<template>
  <VendorShell>
    <div class="space-y-5">
      <!-- The administrator may have hidden this stall from the customers. -->
      <p
        v-if="catalog.selectedStall?.hidden"
        class="rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900"
      >
        {{ i18n.t('vendor.hiddenByAdmin') }}
      </p>

      <PageHeader :title="i18n.t('vendor.menuItems')" :description="i18n.t('vendor.menuHint')">
        <AppButton size="sm" @click="adding = true">{{ i18n.t('vendor.addDish') }}</AppButton>
      </PageHeader>

      <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>

      <input
        v-model="search"
        type="search"
        :placeholder="i18n.t('vendor.searchDishes')"
        class="w-full rounded-xl border border-ink-200 bg-white px-3 py-2.5 text-sm focus:border-brand-500 focus:outline-none"
      />

      <EmptyState
        v-if="!busy && visibleItems.length === 0"
        :title="i18n.t('state.noDishes.title')"
        :description="i18n.t('state.noDishes.description')"
        icon="🍽️"
      />

      <!-- The list -->
      <div v-for="category in categories" :key="category.name" class="space-y-2">
        <h2 class="text-sm font-semibold uppercase tracking-wide text-ink-500">
          {{ category.name }}
        </h2>

        <ul class="space-y-2">
          <li
            v-for="item in category.items"
            :key="item.id"
            class="card flex items-center gap-3 p-3"
            :class="item.is_available ? '' : 'opacity-60'"
          >
            <DishImage
              class="w-14 shrink-0"
              :src="item.image_url"
              :id="item.id"
              :alt="i18n.pick(item.name_en, item.name_zh)"
              :seed="item.name_en"
              ratio="square"
              rounded="rounded-lg"
            />

            <div class="min-w-0 flex-1">
              <p class="truncate font-medium text-ink-900">
                {{ i18n.pick(item.name_en, item.name_zh) }}
              </p>
              <p class="text-sm tabular-nums text-ink-600">NT${{ item.price_twd }}</p>
              <p v-if="!item.is_available" class="text-xs text-rose-600">
                {{ i18n.t('catalog.soldOut') }}
              </p>
              <p v-else-if="item.is_hidden" class="text-xs text-amber-700">
                {{ i18n.t('vendor.hiddenBadge') }}
              </p>
            </div>

            <div class="flex shrink-0 items-center gap-2">
              <AppButton
                size="sm"
                variant="ghost"
                class="hidden xl:inline-flex"
                @click="toggleAvailability(item)"
              >
                {{
                  item.is_available
                    ? i18n.t('vendor.markSoldOut')
                    : i18n.t('vendor.markAvailable')
                }}
              </AppButton>
              <AppButton size="sm" variant="ghost" @click="toggleHidden(item)">
                {{ item.is_hidden ? i18n.t('vendor.showDish') : i18n.t('vendor.hideDish') }}
              </AppButton>
              <AppButton size="sm" variant="secondary" @click="editing = item">
                {{ i18n.t('vendor.editDish') }}
              </AppButton>
            </div>
          </li>
        </ul>
      </div>
    </div>

    <!-- Editing a dish -->
    <AppDialog
      :open="editing !== null"
      :title="editing ? i18n.pick(editing.name_en, editing.name_zh) : ''"
      wide
      @close="editing = null"
    >
      <VendorDishEditor
        v-if="editing"
        :item="editing"
        @changed="catalog.loadVendorMenu()"
        @deleted="editing = null; catalog.loadVendorMenu()"
      />
      <template #actions="{ close }">
        <AppButton variant="secondary" size="sm" @click="close()">
          {{ i18n.t('common.close') }}
        </AppButton>
      </template>
    </AppDialog>

    <!-- Adding a dish -->
    <AppDialog
      :open="adding"
      :title="i18n.t('vendor.addDish')"
      @close="adding = false"
    >
      <div class="space-y-3">
        <AppInput v-model="newItem.name_en" :label="i18n.t('vendor.dishName')" />
        <AppInput v-model="newItem.name_zh" :label="i18n.t('vendor.chineseName')" />
        <AppInput
          v-model.number="newItem.price_twd"
          type="number"
          :label="i18n.t('vendor.price')"
        />
      </div>
      <template #actions="{ close }">
        <AppButton variant="secondary" size="sm" @click="close()">
          {{ i18n.t('common.cancel') }}
        </AppButton>
        <AppButton size="sm" :loading="busy" @click="addItem">
          {{ i18n.t('common.save') }}
        </AppButton>
      </template>
    </AppDialog>
  </VendorShell>
</template>
