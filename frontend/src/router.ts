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
      path: '/checkout',
      name: 'checkout',
      component: () => import('@/views/CheckoutView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/orders',
      name: 'orders',
      component: () => import('@/views/OrdersView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/orders/:code',
      name: 'order',
      component: () => import('@/views/ReceiptView.vue'),
      meta: { requiresAuth: true },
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
      path: '/vendor/queue',
      name: 'vendor-queue',
      component: () => import('@/views/VendorQueueView.vue'),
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
  const session = useSessionStore()
  if (!session.user) await session.loadUser()

  // The cart, the checkout and the receipts need an account.
  if (to.meta.requiresAuth && !session.user) {
    return { name: 'signin', query: { next: to.fullPath } }
  }

  const required = to.meta.requiresRole as Role | undefined
  if (!required) return true

  if (!session.user) return { name: 'signin', query: { next: to.fullPath } }
  if (session.user.role !== required) {
    return session.user.role === 'admin' ? { name: 'admin' } : { name: 'home' }
  }
  return true
})
