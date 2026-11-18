import { ref, watch, type Ref } from 'vue'
import { getDetail } from '../../shared/dispatchApi'
import type { View } from '../../shared/dispatchTypes'
import { ApiError } from '../../shared/http'
import { rememberVersion, type EntityType } from './liveEvents'
import type { Row } from './useQueue'
import { useStaff } from './useStaff'

export type Selection = { view: View; id: string }
const entityType: Record<View, EntityType> = {
  incidents: 'incident',
  reports: 'report',
  repairs: 'repair',
}

export function useDetail(
  selection: Ref<Selection | null>,
  revision: Ref<number>,
  versions: Map<string, number>,
) {
  const staff = useStaff()
  const detail = ref<Row | null>(null)
  const loading = ref(false)
  const error = ref('')
  watch(
    [selection, revision],
    async ([selected], previous, onCleanup) => {
      if (selected?.id !== previous[0]?.id && selected?.id !== detail.value?.id) detail.value = null
      if (!selected) detail.value = null
      loading.value = false
      error.value = ''
      if (!selected) return
      const { view, id } = selected
      const controller = new AbortController()
      onCleanup(() => controller.abort())
      loading.value = true
      try {
        const result = await getDetail<Row>(view, id, controller.signal)
        if (rememberVersion(versions, entityType[view], id, result.version)) {
          detail.value = result
        }
      } catch (cause) {
        if (controller.signal.aborted) return
        if (cause instanceof ApiError && cause.status === 404) detail.value = null
        error.value = staff.handleError(cause)
      } finally {
        if (!controller.signal.aborted) loading.value = false
      }
    },
    { immediate: true },
  )
  return { detail, loading, error }
}
