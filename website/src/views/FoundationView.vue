<script setup lang="ts">
import { useRoute } from 'vue-router'
const route = useRoute()
</script>

<template>
  <p class="eyebrow">Bale / {{ route.meta.section }}</p>
  <h1>{{ route.meta.title }}</h1>
  <template v-if="route.meta.section === 'overview'">
    <p class="intro">A research workspace for seven-day recorded-sales forecasts, seasonal patterns, and participating-store trends.</p>
    <div class="grid gap-5 md:grid-cols-3 mt-10">
      <article class="panel"><span class="step">01 / Prepare</span><h2>Generate & inspect</h2><p>Reproducible synthetic datasets with explicit reporting and availability evidence. The four scenario generators are available through the Python CLI.</p></article>
      <article class="panel"><span class="step">02 / Evaluate</span><h2>Train in Colab</h2><p>Compare models against baselines using chronological evaluation. The notebook and source ZIP handoff arrives in Phase 5.</p></article>
      <article class="panel"><span class="step">03 / Explore</span><h2>Import & understand</h2><p>Explore exported metrics, store forecasts, and explained customer rankings. Result import and dashboards arrive in Phase 6.</p></article>
    </div>
  </template>
  <template v-else-if="route.meta.section === 'import'">
    <p class="intro">No run loaded. ZIP validation and local import will be available in Phase 6.</p>
    <div class="grid gap-5 md:grid-cols-2 mt-10">
      <section class="panel"><h2>Forecast results</h2><p>The website will read a sanitized synthetic result ZIP exported by Colab. It does not train models.</p></section>
      <section class="panel"><h2>Raw dataset inspection</h2><p>Source CSV/ZIP inspection will show structure and basic counts only. Raw dataset imports do not train models.</p></section>
    </div>
  </template>
  <section v-else-if="route.meta.section === 'about'" class="panel mt-8">
    <h2>What the forecasts mean</h2>
    <p>The target is recorded completed-sales units for the next seven calendar days. Stockouts and incomplete reporting can hide unmet demand.</p>
    <p>Synthetic experiments test assumed scenarios; they do not establish performance on actual Panabo sales. Customer recommendations are a separate explainable ranking feature.</p>
    <p>This static website will display imported results. Training runs in Python/Colab. No production account access or Bale integration is provided.</p>
  </section>
  <section v-else-if="route.meta.section === 'missing'" class="panel mt-8"><p>This route is unavailable. <RouterLink to="/">Return to overview</RouterLink>.</p></section>
  <section v-else class="panel mt-8" role="status">
    <h2>No results available yet</h2>
    <p>There are no imported forecasts, measured model scores, store profiles, or customer recommendations. These views will use verified Colab exports in Phase 6.</p>
    <RouterLink to="/import" class="text-link">Read about result imports →</RouterLink>
  </section>
</template>
