import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api } from '@/api/client'

export type Role = 'admin' | 'vendor' | 'consumer'

export interface SessionUser {
  id: number
  email: string
  name: string
  role: Role
  lang?: string
  stall_ids?: number[]
  cash_banned?: boolean
  no_show_count?: number
}

export interface AppConfig {
  app_name: string
  supported_langs: string[]
  dev_login_enabled: boolean
  google_oauth_configured: boolean
  line_pay_configured: boolean
  cash_spending_cap_twd: number
  max_unpaid_cash_orders: number
}

/** Who is signed in, plus the public configuration of the deployment. */
export const useSessionStore = defineStore('session', () => {
  const user = ref<SessionUser | null>(null)
  const config = ref<AppConfig | null>(null)
  const loading = ref(false)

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

  /** Sign in with Google (the backend decides the role). */
  function signInWithGoogle(): void {
    window.location.href = '/api/auth/google/login'
  }

  /** Sign in locally without Google -- only available in demo mode. */
  async function devSignIn(email: string, role?: Role): Promise<void> {
    loading.value = true
    try {
      await api.post('/api/auth/dev/login', { email, role })
      await loadUser()
    } finally {
      loading.value = false
    }
  }

  async function signOut(): Promise<void> {
    await api.post('/api/auth/logout')
    user.value = null
  }

  return { user, config, loading, loadConfig, loadUser, signInWithGoogle, devSignIn, signOut }
})
