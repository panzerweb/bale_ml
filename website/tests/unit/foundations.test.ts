import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createMemoryHistory } from 'vue-router'
import { describe, expect, it } from 'vitest'
import App from '../../src/App.vue'
import { createLabRouter } from '../../src/router'

async function open(path: string) {
  const router = createLabRouter(createMemoryHistory())
  await router.push(path)
  await router.isReady()
  const element = document.createElement('div')
  document.body.append(element)
  const app = createApp(App).use(createPinia()).use(router)
  app.mount(element)
  const wrapper = {
    text: () => element.textContent ?? '',
    get: (selector: string) => {
      const node = element.querySelector(selector)
      if (!node) throw new Error(`Missing element: ${selector}`)
      return {
        text: () => node.textContent,
        setValue: async (value: string) => {
          (node as HTMLSelectElement).value = value
          node.dispatchEvent(new Event('change', { bubbles: true }))
          await new Promise(resolve => setTimeout(resolve, 0))
        },
      }
    },
    unmount: () => { app.unmount(); element.remove() },
  }
  return { wrapper, router }
}

describe('foundation navigation', () => {
  it('keeps synthetic provenance and honest empty states across role changes', async () => {
    const { wrapper, router } = await open('/')
    expect(wrapper.text()).toContain('Synthetic / Simulated Data — Not Actual Store Sales')
    for (const [role, path] of [['store_owner', '/stores'], ['customer', '/customers'], ['researcher', '/research/overview']]) {
      await wrapper.get('select').setValue(role)
      expect(router.currentRoute.value.path).toBe(path)
      expect(wrapper.text()).toContain('No results available yet')
      expect(wrapper.text()).toContain('Synthetic / Simulated Data — Not Actual Store Sales')
    }
    wrapper.unmount()
  })

  it('does not present raw dataset inspection as training', async () => {
    const { wrapper } = await open('/import')
    expect(wrapper.text()).toContain('Raw dataset imports do not train models')
    wrapper.unmount()
  })

  it('handles unknown URLs without invented data', async () => {
    const { wrapper } = await open('/unavailable')
    expect(wrapper.get('h1').text()).toBe('Page unavailable')
    wrapper.unmount()
  })
})
