import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import './styles/base.css'
import './styles/layout.css'
import './styles/controls.css'
import './styles/portal.css'
import './styles/hero.css'
import './styles/resident-status.css'
import './styles/adaptive.css'
import './styles/account.css'
import './styles/account-layout.css'

import { createAppRouter } from './providers'

const pinia = createPinia()
const router = createAppRouter(pinia)
createApp(App).use(pinia).use(router).mount('#app')
