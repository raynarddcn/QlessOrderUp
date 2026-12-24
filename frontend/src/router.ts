import { createRouter, createWebHistory } from 'vue-router'

import { useSessionStore, type Role } from '@/stores/session'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('@/views/CanteenListView.vue'),
    },
    {
      path: '/stalls/:id',
      name: 'stall',
      component: () => import('@/views/StallView.vue'),
    },
    {
      path: '/status',
      name: 'status',
      component: () => import('@/views/StatusView.vue'),
    },
    {
      path: '/signin',
      name: 'signin',
      component: () => import('@/views/SignInView.vue'),
    },
    {
      path: '/vendor',
      name: 'vendor',
      component: () => import('@/views/VendorMenuView.vue'),
      meta: { requiresRole: 'vendor' },
    },
    {
      path: '/admin',
      name: 'admin',
      component: () => import('@/views/AdminView.vue'),
      meta: { requiresRole: 'admin' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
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
