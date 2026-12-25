import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api } from '@/api/client'
import type {
  Canteen,
  Category,
  FilterOptions,
  SearchHit,
  Stall,
  VendorCategory,
  VendorStall,
} from '@/api/types'

/** The catalogue, for customers and for vendors. */
export const useCatalogStore = defineStore('catalog', () => {
  /* --- Customer side --------------------------------------------------- */
  const canteens = ref<Canteen[]>([])
  const menu = ref<Category[]>([])
  const stall = ref<Stall | null>(null)
  const filterOptions = ref<FilterOptions>({ dietary: [], allergens: [] })
  const searchHits = ref<SearchHit[]>([])

  const dietary = ref<string[]>([])
  const excludedAllergens = ref<string[]>([])
  const availableOnly = ref(false)
  const query = ref('')

  const loading = ref(false)
  const error = ref<string | null>(null)

  async function loadCanteens(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      canteens.value = await api.get<Canteen[]>('/api/catalog/canteens')
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loading.value = false
    }
  }

  async function loadFilters(): Promise<void> {
    filterOptions.value = await api.get<FilterOptions>('/api/catalog/filters')
  }

  async function loadStall(stallId: number): Promise<void> {
    loading.value = true
    error.value = null
    try {
      stall.value = await api.get<Stall>(`/api/catalog/stalls/${stallId}`)
      await loadMenu(stallId)
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loading.value = false
    }
  }

  async function loadMenu(stallId: number): Promise<void> {
    const params = new URLSearchParams()
    if (dietary.value.length) params.set('dietary', dietary.value.join(','))
    if (excludedAllergens.value.length) {
      params.set('exclude_allergens', excludedAllergens.value.join(','))
    }
    if (availableOnly.value) params.set('available_only', 'true')

    const suffix = params.toString() ? `?${params.toString()}` : ''
    menu.value = await api.get<Category[]>(`/api/catalog/stalls/${stallId}/menu${suffix}`)
  }

  async function search(term: string): Promise<void> {
    query.value = term
    if (!term.trim()) {
      searchHits.value = []
      return
    }
    searchHits.value = await api.get<SearchHit[]>(
      `/api/catalog/search?q=${encodeURIComponent(term.trim())}`,
    )
  }

  /* --- Vendor side ----------------------------------------------------- */
  const vendorStalls = ref<VendorStall[]>([])
  const vendorMenu = ref<VendorCategory[]>([])
  const selectedStallId = ref<number | null>(null)

  const selectedStall = computed(
    () => vendorStalls.value.find((stall) => stall.id === selectedStallId.value) ?? null,
  )

  async function loadVendorStalls(): Promise<void> {
    vendorStalls.value = await api.get<VendorStall[]>('/api/vendor/stalls')
    if (selectedStallId.value === null && vendorStalls.value.length) {
      selectedStallId.value = vendorStalls.value[0].id
    }
  }

  async function loadVendorMenu(): Promise<void> {
    if (selectedStallId.value === null) {
      vendorMenu.value = []
      return
    }
    vendorMenu.value = await api.get<VendorCategory[]>(
      `/api/vendor/menu?stall_id=${selectedStallId.value}`,
    )
  }

  async function selectStall(stallId: number): Promise<void> {
    selectedStallId.value = stallId
    await loadVendorMenu()
  }

  /* --- Live updates ---------------------------------------------------- */
  /** Called when the server says the menu changed. */
  async function refresh(): Promise<void> {
    if (stall.value) {
      await loadMenu(stall.value.id)
    }
    if (selectedStallId.value !== null) {
      await loadVendorMenu()
    }
  }

  /** Called when the room in a pickup slot changed -- the wait times. */
  async function refreshWaitTimes(): Promise<void> {
    await loadCanteens()
    if (stall.value) {
      const id = stall.value.id
      const details = await api.get<Stall>(`/api/catalog/stalls/${id}`)
      stall.value = details
    }
  }

  return {
    canteens,
    menu,
    stall,
    filterOptions,
    searchHits,
    dietary,
    excludedAllergens,
    availableOnly,
    query,
    loading,
    error,
    vendorStalls,
    vendorMenu,
    selectedStallId,
    selectedStall,
    loadCanteens,
    loadFilters,
    loadStall,
    loadMenu,
    search,
    loadVendorStalls,
    loadVendorMenu,
    selectStall,
    refresh,
    refreshWaitTimes,
  }
})
