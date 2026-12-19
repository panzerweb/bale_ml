<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useSessionStore } from './stores/session'
import { useRunsStore } from './stores/runs'
import { watch } from 'vue'

const session = useSessionStore()
const router = useRouter()
const runs = useRunsStore()
watch(() => router.currentRoute.value.path, path => {
  if (path.startsWith('/stores')) session.role = 'store_owner'
  else if (path.startsWith('/customers')) session.role = 'customer'
  else if (path.startsWith('/research')) session.role = 'researcher'
})
function changeRole() {
  const paths = { researcher: '/research/overview', store_owner: '/stores', customer: '/customers' }
  void router.push(paths[session.role])
}
</script>

<template>
  <a class="skip-link" href="#main">Skip to content</a>
  <div class="notice" role="note">Synthetic / Simulated Data — Not Actual Store Sales</div>
  <header class="page-shell flex flex-wrap items-center justify-between gap-5 py-6">
    <RouterLink to="/" class="brand" aria-label="Bale lab home">bale<span>Research & Simulation Lab</span></RouterLink>
    <label class="role-control">Simulation perspective
      <select v-model="session.role" @change="changeRole">
        <option value="researcher">Researcher</option>
        <option value="store_owner">Store owner</option>
        <option value="customer">Customer</option>
      </select>
    </label>
  </header>
  <nav class="page-shell navigation" aria-label="Main navigation">
    <RouterLink to="/">Overview</RouterLink>
    <RouterLink to="/import">Import</RouterLink>
    <RouterLink to="/research/overview">Research</RouterLink>
    <RouterLink to="/stores">Stores</RouterLink>
    <RouterLink to="/customers">Customers</RouterLink>
    <RouterLink to="/about">About</RouterLink>
  </nav>
  <section v-if="runs.runs.length" class="page-shell run-bar" aria-label="Active result run"><label>Active run<select v-model="runs.activeId"><option v-for="run in runs.runs" :key="run.manifest.run_id" :value="run.manifest.run_id">{{ run.manifest.dataset_id }} · {{ run.manifest.run_id }}</option></select></label><span v-if="runs.active">Issue {{ runs.active.manifest.forecast_issue_date }} · Forecast geography: store-origin · imported snapshot</span></section>
  <main id="main" class="page-shell py-12" tabindex="-1"><RouterView /></main>
  <footer class="page-shell footer">Local imported results · Training runs in Colab · Role switching is a simulation, not authentication.</footer>
</template>
