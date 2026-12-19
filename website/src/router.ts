import { createRouter, createWebHashHistory, type RouterHistory } from 'vue-router'
import FoundationView from './views/FoundationView.vue'
import HomeView from './views/HomeView.vue'
import ImportView from './views/ImportView.vue'
import ResearchView from './views/ResearchView.vue'
import StoreView from './views/StoreView.vue'
import CustomerView from './views/CustomerView.vue'
import AboutView from './views/AboutView.vue'

export function createLabRouter(history: RouterHistory = createWebHashHistory()) {
  return createRouter({
    history,
    routes: [
      { path: '/', component: HomeView },
      { path: '/import', component: ImportView },
      ...['overview', 'quality', 'models', 'features', 'geography', 'seasons', 'export'].map(section => ({ path: `/research/${section}`, component: ResearchView, meta: { section } })),
      { path: '/stores/:storeId?', component: StoreView },
      { path: '/stores/:storeId/seasons', component: StoreView, meta: { storeSection: 'seasons' } },
      { path: '/stores/:storeId/geography', component: StoreView, meta: { storeSection: 'geography' } },
      { path: '/customers/:customerId?', component: CustomerView },
      { path: '/about', component: AboutView },
      { path: '/:pathMatch(.*)*', component: FoundationView, meta: { title: 'Page unavailable', section: 'missing' } },
    ],
  })
}
