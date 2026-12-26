import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api } from '@/api/client'

export interface CartChoice {
  id: number
  name_en: string
  name_zh: string
  price_delta_twd: number
}

export interface CartItem {
  id: number
  menu_item_id: number
  stall_id: number
  name_en: string
  name_zh: string
  quantity: number
  unit_price_twd: number
  options_total_twd: number
  line_total_twd: number
  options: CartChoice[]
  note: string
}

export interface CartView {
  canteen_id: number | null
  canteen_name_en: string | null
  canteen_name_zh: string | null
  items: CartItem[]
  subtotal_twd: number
  options_total_twd: number
  total_twd: number
}

/** The shopping cart. It lives on the server, so it survives a reload. */
export const useCartStore = defineStore('cart', () => {
  const cart = ref<CartView | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  /** A message to float near the bottom of the screen. */
  const notice = ref('')

  const items = computed(() => cart.value?.items ?? [])
  const total = computed(() => cart.value?.total_twd ?? 0)
  const itemCount = computed(() => items.value.reduce((total, item) => total + item.quantity, 0))
  const isEmpty = computed(() => items.value.length === 0)

  async function load(): Promise<void> {
    loading.value = true
    try {
      cart.value = await api.get<CartView>('/api/cart')
      error.value = null
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loading.value = false
    }
  }

  async function add(
    menuItemId: number,
    quantity: number,
    choiceIds: number[],
    note = '',
    groupCode = '',
  ): Promise<void> {
    // A group order has a cart of its own, so the dish goes there rather
    // than into the customer's own basket.
    const path = groupCode ? `/api/groups/${groupCode}/cart/items` : '/api/cart/items'
    cart.value = await api.post<CartView>(path, {
      menu_item_id: menuItemId,
      quantity,
      choice_ids: choiceIds,
      note,
    })
  }

  /**
   * Say something the customer has to know about, near the bottom of the
   * screen. The sheet covers the bottom, so a refusal that happens while
   * it is open would otherwise be invisible.
   */
  function notify(message: string): void {
    notice.value = message
  }

  function clearNotice(): void {
    notice.value = ''
  }

  async function update(itemId: number, quantity: number, choiceIds: number[]): Promise<void> {
    cart.value = await api.patch<CartView>(`/api/cart/items/${itemId}`, {
      quantity,
      choice_ids: choiceIds,
    })
  }

  async function remove(itemId: number): Promise<void> {
    cart.value = await api.delete<CartView>(`/api/cart/items/${itemId}`)
  }

  async function clear(): Promise<void> {
    cart.value = await api.delete<CartView>('/api/cart')
  }

  return {
    cart,
    loading,
    error,
    notice,
    items,
    total,
    itemCount,
    isEmpty,
    load,
    add,
    update,
    remove,
    clear,
    notify,
    clearNotice,
  }
})
