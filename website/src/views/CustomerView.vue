<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useRunsStore } from '../stores/runs'
import { names, title } from '../data/source'
import DataTable from '../components/DataTable.vue'
import NoRun from '../components/NoRun.vue'
const runs = useRunsStore(), route = useRoute(), router = useRouter()
const run = computed(() => runs.active)
const customerId = computed(() => typeof route.params.customerId === 'string' && route.params.customerId ? route.params.customerId : run.value?.customers[0]?.customer_id ?? '')
const customer = computed(() => run.value?.customers.find(r => r.customer_id === customerId.value))
const labels = computed(() => run.value ? names(run.value) : null)
const reasons: Record<string, string> = { preferred_category: 'Matches this fictional profile’s preferred category', nearby_store_origin: 'Participating store in the same barangay', participating_store_forecast_context: 'Uses the store’s published forecast context' }
const recommendations = computed(() => run.value && customer.value ? runs.source.getRecommendations(run.value.manifest.run_id, customerId.value) : [])
const nearby = computed(() => run.value?.geography.filter(r => r.area_id === customer.value?.area_id).map(r => ({ ...r, category_name: labels.value!.category(r.category_id) })) ?? [])
const offers = computed(() => run.value?.catalog.offerings.filter(r => r.status === 'active' && r.effective_from <= run.value!.manifest.forecast_issue_date && (!r.effective_until || r.effective_until >= run.value!.manifest.forecast_issue_date) && run.value!.stores.find(s => s.store_id === r.store_id)?.area_id === customer.value?.area_id).map(r => ({ store: labels.value!.store(r.store_id), product: labels.value!.product(r.product_id, r.variant_id), availability: 'Unknown; catalog listing is not stock evidence' })) ?? [])
watch(() => runs.activeId, () => { if (route.params.customerId) void router.replace('/customers') })
function select(event: Event) { void router.push('/customers/' + (event.target as HTMLSelectElement).value) }
</script>
<template><p class="eyebrow">Bale / fictional customer perspective</p><h1>Customer workspace</h1><NoRun v-if="!run" /><template v-else>
  <label class="profile-select section-gap">Synthetic customer<select :value="customerId" @change="select"><option v-for="r in run.customers" :key="r.customer_id" :value="r.customer_id">{{ r.display_name }}</option></select></label>
  <p v-if="!run.customers.length" class="empty">This run has no fictional customer profiles or preference evidence. No recommendations are invented.</p><p v-else-if="!customer" class="error">This customer is not present in the active run. Choose a profile from this run.</p>
  <template v-else><section class="store-banner section-gap"><span class="step">{{ labels!.area(customer.area_id) }} · Fictional profile</span><h2>Discover with {{ customer.display_name }}</h2><p>Preferred category: {{ labels!.category(customer.preferred_category_id) }}. These are explainable rule-based rankings, not personal numerical ML predictions. Forecast MAE does not measure recommendation relevance.</p></section>
    <h2 class="section-gap">Explained recommendations</h2><p v-if="!recommendations.length" class="empty">No supported recommendations for this profile.</p><div class="three-columns section-gap"><article v-for="r in recommendations" :key="r.rank" class="panel recommendation" :data-customer="r.customer_id"><span class="step">Rank {{ r.rank }}</span><h3>{{ labels!.product(r.product_id, r.variant_id) }}</h3><p>{{ labels!.store(r.store_id) }}</p><ul><li v-for="reason in r.reason_codes" :key="reason">{{ reasons[reason] ?? title(reason) }}</li></ul><p class="fine">Availability: {{ r.availability_status === 'unknown' ? 'Unknown — no stock evidence supplied' : title(r.availability_status) }} · Source: rule-based synthetic preferences</p></article></div>
    <div class="two-columns section-gap"><section class="panel"><h2>Nearby participating-store trends</h2><p>Store-origin observations in {{ labels!.area(customer.area_id) }}; not a whole-city demand estimate.</p><DataTable :rows="nearby" :columns="['category_name', 'recent_units', 'prior_units', 'change_pct', 'observed_days_7', 'participating_stores', 'status']" caption="Selected profile's barangay trends" /></section><section class="panel"><h2>Nearby catalog listings</h2><p>An active offering indicates a catalog listing, not verified current stock or opening hours.</p><DataTable :rows="offers" caption="Products listed by participating stores in this profile's area" /></section></div>
  </template>
</template></template>
