import type { Pinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import { useResidentAccount } from '@/entities/session'

export function createAppRouter(pinia: Pinia) {
  const router = createRouter({
    history: createWebHistory(),
    scrollBehavior: () => ({ top: 0 }),
    routes: [
      { path: '/', component: () => import('@/pages/resident'), meta: { resident: true } },
      { path: '/login', component: () => import('@/pages/account-login') },
      { path: '/account', component: () => import('@/pages/account'), meta: { resident: true } },
      {
        path: '/report/:token',
        component: () => import('@/pages/report'),
        meta: { resident: 'optional' },
      },
      { path: '/dispatch', component: () => import('@/pages/dispatch') },
      {
        path: '/:pathMatch(.*)*',
        component: () => import('@/pages/not-found'),
      },
    ],
  })

  router.beforeEach(async (to) => {
    if (to.meta.resident) {
      const signedIn = await useResidentAccount(pinia).check()
      if (!signedIn && to.meta.resident === true) return { path: '/login', query: { next: to.fullPath } }
    }
  })

  return router
}
