import { createPinia } from 'pinia'
import { createApp } from 'vue'

import App from './App.vue'
import { createAppI18n, followLocaleQuery, initialLocale, persistLocale } from './i18n'
import { createAppRouter } from './router'
import '@fontsource-variable/space-grotesk'
import '@fontsource-variable/jetbrains-mono'
import './styles/main.css'

const locale = initialLocale()
persistLocale(locale)

const i18n = createAppI18n(locale)
const router = createAppRouter()
followLocaleQuery(router, i18n)

createApp(App).use(createPinia()).use(i18n).use(router).mount('#app')
