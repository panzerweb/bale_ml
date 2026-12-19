import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { createLabRouter } from './router'
import './style.css'

createApp(App).use(createPinia()).use(createLabRouter()).mount('#app')
