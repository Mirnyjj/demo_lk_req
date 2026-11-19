<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AppSelect from '../../components/AppSelect.vue'
import AddressSearch from '../address/AddressSearch.vue'
import type { Catalog } from '../../shared/dispatchTypes'
import type { Address, Service } from '../../shared/publicApi'
import { services } from '../../shared/labels'

export type BuildingDraft = {
  district_id: string | null
  zone_id: string | null
  street: string
  number: string
  block: string
  longitude: number | null
  latitude: number | null
  services: Service[]
}
const props = defineProps<{ catalog: Catalog; disabled: boolean }>()
const draft = defineModel<BuildingDraft>({ required: true })
const address = ref<Address | null>(null)
const districts = computed(() =>
  props.catalog.districts.map((item) => ({ value: String(item.id), label: item.name })),
)
const zones = computed(() =>
  props.catalog.zones
    .filter((item) => String(item.district_id) === draft.value.district_id)
    .map((item) => ({ value: String(item.id), label: item.code })),
)
watch(
  () => draft.value.district_id,
  () => {
    draft.value.zone_id = null
  },
)
watch(address, (value) => {
  if (!value) return
  draft.value.street = value.street || ''
  draft.value.number = value.number || ''
  draft.value.block = value.block || ''
  if (value.coordinates) [draft.value.longitude, draft.value.latitude] = value.coordinates
})
</script>

<template>
  <AddressSearch v-model="address" label="Найти адрес для заполнения" :disabled="disabled" />
  <div class="form-grid">
    <div class="field">
      <label for="building-district">Район</label
      ><AppSelect
        id="building-district"
        v-model="draft.district_id"
        :options="districts"
        :disabled="disabled"
        placeholder="Выберите район"
        required
      />
    </div>
    <div class="field">
      <label for="building-zone">Зона обслуживания</label
      ><AppSelect
        id="building-zone"
        v-model="draft.zone_id"
        :options="zones"
        :disabled="disabled || !draft.district_id"
        placeholder="Выберите зону"
        required
      />
    </div>
    <label class="field" for="building-street"
      >Улица<input id="building-street" v-model="draft.street" maxlength="120" required :disabled="disabled"
    /></label>
    <label class="field" for="building-number"
      >Номер дома<input
        id="building-number"
        v-model="draft.number"
        maxlength="24"
        required
        :disabled="disabled"
    /></label>
    <label class="field" for="building-block"
      >Корпус<input id="building-block" v-model="draft.block" maxlength="24" :disabled="disabled"
    /></label>
    <label class="field" for="building-lon"
      >Долгота<input
        id="building-lon"
        v-model.number="draft.longitude"
        type="number"
        min="-180"
        max="180"
        step="any"
        required
        :disabled="disabled"
    /></label>
    <label class="field" for="building-lat"
      >Широта<input
        id="building-lat"
        v-model.number="draft.latitude"
        type="number"
        min="-90"
        max="90"
        step="any"
        required
        :disabled="disabled"
    /></label>
  </div>
  <fieldset class="service-choices" :disabled="disabled">
    <legend>Услуги дома</legend>
    <label v-for="(name, service) in services" :key="service" class="service-choice"
      ><input v-model="draft.services" type="checkbox" :value="service" /><span>{{ name }}</span></label
    >
  </fieldset>
</template>
