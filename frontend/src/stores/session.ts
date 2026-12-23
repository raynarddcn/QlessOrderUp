import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api } from '@/api/client'

export interface SessionUser {
  id: number
  email: string
  name: string
  role: 'admin' | 'vendor' | 'consumer'
}

export interface AppConfig {
  app_name: string
  supported_langs: string[]
  dev_login_enabled: boolean
  google_oauth_configured: boolean
  cash_spending_cap_twd: number
  max_unpaid_cash_orders: number
}

/** Who is signed in, plus the public configuration of the deployment. */
export const useSessionStore = defineStore('session', () => {
  const user = ref<SessionUser | null>(null)
  const config = ref<AppConfig | null>(null)

  async function loadConfig(): Promise<void> {
    config.value = await api.get<AppConfig>('/api/config')
  }

  async function loadUser(): Promise<void> {
    try {
      user.value = await api.get<SessionUser>('/api/auth/me')
    } catch {
      user.value = null
    }
  }

  async function signOut(): Promise<void> {
    await api.post('/api/auth/logout')
    user.value = null
  }

  return { user, config, loadConfig, loadUser, signOut }
})
