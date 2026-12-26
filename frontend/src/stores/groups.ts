import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api } from '@/api/client'
import type { Group, GroupMode } from '@/api/types'

/**
 * The group orders (團購) the signed-in customer is part of.
 *
 * A group is a pickup time and a deadline with a link other people can
 * join: everybody pays for their own share, or the host pays for
 * everybody.
 */
export const useGroupStore = defineStore('groups', () => {
  const groups = ref<Group[]>([])
  const current = ref<Group | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function load(): Promise<void> {
    loading.value = true
    try {
      groups.value = await api.get<Group[]>('/api/groups')
      error.value = null
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
    } finally {
      loading.value = false
    }
  }

  async function fetch(code: string): Promise<Group | null> {
    loading.value = true
    try {
      current.value = await api.get<Group>(`/api/groups/${code}`)
      error.value = null
      return current.value
    } catch (err) {
      error.value = err instanceof Error ? err.message : String(err)
      current.value = null
      return null
    } finally {
      loading.value = false
    }
  }

  async function create(pickupSlotId: number, mode: GroupMode): Promise<Group> {
    const group = await api.post<Group>('/api/groups', {
      pickup_slot_id: pickupSlotId,
      mode,
    })
    current.value = group
    return group
  }

  async function join(code: string): Promise<Group> {
    current.value = await api.post<Group>(`/api/groups/${code}/join`)
    return current.value
  }

  async function leave(code: string): Promise<void> {
    await api.post(`/api/groups/${code}/leave`)
    if (current.value?.code === code) current.value = null
  }

  async function cancel(code: string): Promise<Group> {
    current.value = await api.post<Group>(`/api/groups/${code}/cancel`)
    return current.value
  }

  /** Say that I have paid the host back. */
  async function repay(code: string): Promise<Group> {
    current.value = await api.post<Group>(`/api/groups/${code}/repay`)
    return current.value
  }

  /** The link to share with the other people. */
  function shareUrl(code: string): string {
    const base = `${window.location.origin}/groups/${code}`
    // LINE's in-app browser cannot sign in with Google, so the link asks
    // it to open in the real browser.
    return `${base}?openExternalBrowser=1`
  }

  return {
    groups,
    current,
    loading,
    error,
    load,
    fetch,
    create,
    join,
    leave,
    cancel,
    repay,
    shareUrl,
  }
})
