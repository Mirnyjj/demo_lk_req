import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { getCatalog } from '../../shared/dispatchApi'
import type { Catalog, Repair, View } from '../../shared/dispatchTypes'
import { rememberVersion } from './liveEvents'
import type { MapItem } from './mapLayers'
import { useDetail, type Selection } from './useDetail'
import { useLive } from './useLive'
import { useQueue, type Row } from './useQueue'
import { useStaff } from './useStaff'

export function useWorkspace() {
  const staff = useStaff()
  const view = ref<View>('incidents')
  const revision = ref(0)
  function refresh() {
    revision.value++
  }

  const versions = new Map<string, number>()
  const connected = useLive(refresh, versions)
  const queue = useQueue(view, revision, versions)
  const selection = ref<Selection | null>(null)
  const creating = ref(false)
  const checked = ref<string[]>([])
  const showMap = ref(false)
  const mapView = computed(() => (view.value === 'repairs' ? null : view.value))
  const { detail, loading: detailLoading, error: detailError } = useDetail(selection, revision, versions)
  const catalog = ref<Catalog | null>(null)
  const catalogError = ref('')
  let catalogRequest: AbortController | undefined

  watch(
    revision,
    async () => {
      if (catalog.value) return
      catalogRequest?.abort()
      const controller = new AbortController()
      catalogRequest = controller
      try {
        catalog.value = await getCatalog(controller.signal)
        catalogError.value = ''
      } catch (cause) {
        if (!controller.signal.aborted) catalogError.value = staff.handleError(cause)
      }
    },
    { immediate: true },
  )
  watch(view, () => {
    queue.page.value = 1
    checked.value = []
  })
  onBeforeUnmount(() => catalogRequest?.abort())

  function select(target: View, id: string) {
    creating.value = false
    selection.value = { view: target, id }
  }
  function openRow(row: Row) {
    select(view.value, row.id)
  }
  function openMap(item: MapItem) {
    if (item.id && item.type) select(item.type, item.id)
  }
  function repairSaved(repair: Repair) {
    if (creating.value) select('repairs', repair.id)
    if (rememberVersion(versions, 'repair', repair.id, repair.version)) detail.value = repair
  }
  function close() {
    creating.value = false
    selection.value = null
  }
  function toggle(id: string, active: boolean) {
    checked.value = active ? [...checked.value, id] : checked.value.filter((item) => item !== id)
  }
  function incidentCreated() {
    checked.value = []
    view.value = 'incidents'
  }

  return {
    ...queue,
    staff,
    view,
    revision,
    refresh,
    connected,
    selection,
    creating,
    checked,
    showMap,
    mapView,
    detail,
    detailLoading,
    detailError,
    catalog,
    catalogError,
    select,
    openRow,
    openMap,
    repairSaved,
    close,
    toggle,
    incidentCreated,
  }
}
