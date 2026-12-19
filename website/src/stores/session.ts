import { defineStore } from 'pinia'
import { ref } from 'vue'

export type SimulationRole = 'researcher' | 'store_owner' | 'customer'

export const useSessionStore = defineStore('session', () => {
  const role = ref<SimulationRole>('researcher')
  return { role }
})
