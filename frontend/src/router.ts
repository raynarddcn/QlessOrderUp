import { createRouter, createWebHistory } from 'vue-router'

import { useSessionStore, type Role } from '@/stores/session'

/**
 * The chrome of a route:
 *
 * - `tabs` — the consumer pages: the top bar, the cart bar and the tab bar.
 * - `plain` — sign-in and payment: the top bar only, no tab bar.
 * - `staff` — the vendor and administrator pages: the top bar only; their
 *   own bar comes with the vendor board.
 */
export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('@/views/HomeView.vue'),
      meta: { chrome: 'tabs', title: '', cartBar: true, requiresAuth: true },
    },
    {
      path: '/stalls/:id',
      name: 'stall',
      component: () => import('@/views/StallView.vue'),
      // The stall page has no title: the banner names the stall.
      meta: { chrome: 'tabs', title: '', cartBar: true, requiresAuth: true },
    },
    {
      path: '/orders',
      name: 'orders',
      component: () => import('@/views/OrdersView.vue'),
      meta: { chrome: 'tabs', title: 'nav.orders', requiresAuth: true },
    },
    {
      path: '/orders/:code',
      name: 'order',
      component: () => import('@/views/ReceiptView.vue'),
      meta: { chrome: 'tabs', title: '', requiresAuth: true },
    },
    {
      path: '/me',
      name: 'me',
      component: () => import('@/views/MeView.vue'),
      meta: { chrome: 'tabs', title: 'nav.me', requiresAuth: true },
    },
    {
      path: '/groups/new',
      name: 'group-new',
      component: () => import('@/views/GroupCreateView.vue'),
      meta: { chrome: 'tabs', title: 'group.start', requiresAuth: true },
    },
    {
      path: '/groups/:code',
      name: 'group',
      component: () => import('@/views/GroupView.vue'),
      meta: { chrome: 'tabs', title: 'group.title', requiresAuth: true },
    },
    {
      path: '/checkout',
      name: 'checkout',
      component: () => import('@/views/CheckoutView.vue'),
      meta: { chrome: 'plain', title: 'checkout.title' },
    },
    {
      path: '/signin',
      name: 'signin',
      component: () => import('@/views/SignInView.vue'),
      meta: { chrome: 'plain', title: 'nav.signIn', logo: true },
    },
    {
      // The vendor door: its own page, and public -- it is the way in.
      path: '/vendor/signin',
      name: 'vendor-signin',
      component: () => import('@/views/VendorSignInView.vue'),
      meta: { chrome: 'plain', title: 'auth.signInAsVendor', logo: true },
    },
    {
      path: '/status',
      name: 'status',
      component: () => import('@/views/StatusView.vue'),
      meta: { chrome: 'plain', title: 'nav.status' },
    },
    {
      path: '/vendor',
      name: 'vendor',
      component: () => import('@/views/VendorMenuView.vue'),
      meta: { chrome: 'staff', title: 'vendor.menu', requiresRole: 'vendor' },
    },
    {
      path: '/vendor/queue',
      name: 'vendor-queue',
      component: () => import('@/views/VendorQueueView.vue'),
      meta: { chrome: 'staff', title: 'vendor.queue', requiresRole: 'vendor' },
    },
    {
      path: '/admin',
      name: 'admin',
      component: () => import('@/views/AdminView.vue'),
      meta: { chrome: 'staff', title: 'nav.admin', requiresRole: 'admin' },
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
