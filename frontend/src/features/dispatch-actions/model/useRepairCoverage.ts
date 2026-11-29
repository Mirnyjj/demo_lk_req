import { computed, ref, watch } from 'vue'
import { serviceOptions } from '@/entities/service'
import type { Address, RepairBuilding } from '@/shared/api'

export function useRepairCoverage(initial: RepairBuilding[]) {
  const buildings = ref(initial)
  const address = ref<Address | null>(null)
  const availableServices = computed(() =>
    buildings.value.length
      ? serviceOptions.filter(({ value }) => buildings.value.every((house) => house.services.includes(value)))
      : [],
  )
  const addressIssue = computed(() => {
    const house = address.value
    if (!house) return ''
    if (!house.services.length) return 'Подключите услуги для этого дома в форме «Добавить адрес».'
    if (
      buildings.value.length &&
      !availableServices.value.some(({ value }) => house.services.includes(value))
    )
      return 'У этого дома и уже выбранных домов нет общей услуги. Измените список домов.'
    return ''
  })

  watch([address, addressIssue], () => {
    const house = address.value
    if (!house || addressIssue.value) return
    if (!buildings.value.some(({ id }) => id === house.id)) buildings.value = [...buildings.value, house]
    address.value = null
  })

  function resetCoverage(saved: RepairBuilding[]) {
    buildings.value = saved
    address.value = null
  }

  return { buildings, address, availableServices, addressIssue, resetCoverage }
}
