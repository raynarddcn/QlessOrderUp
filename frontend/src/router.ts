import { createRouter, createWebHistory } from 'vue-router'

import { useSessionStore, type Role } from '@/stores/session'
import AdminView from '@/views/AdminView.vue'
import CanteenListView from '@/views/CanteenListView.vue'
import SignInView from '@/views/SignInView.vue'
import StallView from '@/views/StallView.vue'
import StatusView from '@/views/StatusView.vue'
import VendorMenuView from '@/views/VendorMenuView.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: CanteenListView },
    { path: '/stalls/:id', name: 'stall', component: StallView },
    { path: '/status', name: 'status', component: StatusView },
    { path: '/signin', name: 'signin', component: SignInView },
    {
      path: '/vendor',
      name: 'vendor',
      component: VendorMenuView,
      meta: { requiresRole: 'vendor' },
    },
    {
      path: '/admin',
      name: 'admin',
      component: AdminView,
      meta: { requiresRole: 'admin' },
    },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

/** Keep a signed-in administrator out of the consumer-only screens. */
router.beforeEach(async (to) => {
  const required = to.meta.requiresRole as Role | undefined
  if (!required) return true

  const session = useSessionStore()
  if (!session.user) await session.loadUser()
  if (!session.user) return { name: 'signin', query: { next: to.fullPath } }
  if (session.user.role !== required) {
    return session.user.role === 'admin' ? { name: 'admin' } : { name: 'home' }
  }
  return true
})
