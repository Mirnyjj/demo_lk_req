import { createPinia } from 'pinia'
import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import './styles/base.css'
import './styles/layout.css'
import './styles/controls.css'
import './styles/address.css'
import './styles/portal.css'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', component: () => import('./pages/ResidentPage.vue') },
    {
      path: '/report/:token',
      component: () => import('./pages/ReportPage.vue'),
    },
    { path: '/dispatch', component: () => import('./pages/DispatchPage.vue') },
    {
      path: '/:pathMatch(.*)*',
      component: () => import('./pages/NotFoundPage.vue'),
    },
  ],
})

createApp(App).use(createPinia()).use(router).mount('#app')
