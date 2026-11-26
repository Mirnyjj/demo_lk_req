import { ref, watch, type Ref } from 'vue'
import { useResidentAccount } from '@/entities/session'

import { getBuildingStatus, type Address, type BuildingStatus, type Service } from '@/shared/api'

export function useBuildingStatus(address: Ref<Address | null>, selected: Ref<Service | null>) {
  const account = useResidentAccount()
  const status = ref<BuildingStatus | null>(null)
  const error = ref('')
  const loading = ref(false)
  const revision = ref(0)
  watch(
    [address, selected, revision],
    async ([building, service], _, onCleanup) => {
      status.value = null
      error.value = ''
      loading.value = false
      const effective = service || building?.services[0]
      if (!building || !effective) return
      const controller = new AbortController()
      onCleanup(() => controller.abort())
      loading.value = true
      try {
        status.value = await getBuildingStatus(building.id, effective, controller.signal)
      } catch (cause) {
        if (!controller.signal.aborted) error.value = account.handleError(cause)
      } finally {
        if (!controller.signal.aborted) loading.value = false
      }
    },
    { immediate: true },
  )
  return {
    status,
    error,
    loading,
    refresh: () => {
      revision.value++
    },
  }
}
