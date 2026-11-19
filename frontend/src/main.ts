import { createPinia } from 'pinia'
import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import { useResidentAccount } from './features/account/useResidentAccount'
import './styles/base.css'
import './styles/layout.css'
import './styles/controls.css'
import './styles/address.css'
import './styles/portal.css'
import './styles/hero.css'
import './styles/resident-status.css'
import './styles/adaptive.css'
import './styles/account.css'
import './styles/account-layout.css'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', component: () => import('./pages/ResidentPage.vue'), meta: { resident: true } },
    { path: '/login', component: () => import('./pages/AccountLoginPage.vue') },
    { path: '/account', component: () => import('./pages/AccountPage.vue'), meta: { resident: true } },
    {
      path: '/report/:token',
      component: () => import('./pages/ReportPage.vue'),
      meta: { resident: true },
    },
    { path: '/dispatch', component: () => import('./pages/DispatchPage.vue') },
    {
      path: '/:pathMatch(.*)*',
      component: () => import('./pages/NotFoundPage.vue'),
    },
  ],
})

const pinia = createPinia()
router.beforeEach(async (to) => {
  if (to.meta.resident && !(await useResidentAccount(pinia).check()))
    return { path: '/login', query: { next: to.fullPath } }
})
createApp(App).use(pinia).use(router).mount('#app')
