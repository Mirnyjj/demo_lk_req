import { computed, reactive, ref, watch, type Ref } from 'vue'
import {
  getPage,
  type Filters,
  type Incident,
  type Page,
  type Repair,
  type Report,
  type View,
  ApiError,
} from '@/shared/api'

import { rememberVersion, type EntityType } from '@/entities/dispatch-record'
import { useStaff } from '@/entities/session'

export type Row = Incident | Report | Repair
const entityType: Record<View, EntityType> = {
  incidents: 'incident',
  reports: 'report',
  repairs: 'repair',
}

export function useQueue(view: Ref<View>, revision: Ref<number>, versions: Map<string, number>) {
  const staff = useStaff()
  const filters = reactive<Filters>({
    state: 'OPEN',
    service: '',
    priority: '',
    district_id: '',
    zone_id: '',
    created_from: '',
    created_to: '',
  })
  const page = ref(1)
  const listing = ref<Page<Row>>()
  const error = ref('')
  const loading = ref(false)
  const query = computed(() => JSON.stringify([view.value, filters, page.value]))
  let listedQuery: string | undefined

  watch(
    view,
    (value) => {
      filters.state = value === 'incidents' ? 'OPEN' : ''
      if (value === 'repairs') {
        filters.priority = ''
        filters.zone_id = ''
        filters.district_id = ''
        filters.created_from = ''
        filters.created_to = ''
      }
    },
    { flush: 'sync' },
  )
  watch(
    filters,
    () => {
      page.value = 1
    },
    { flush: 'sync' },
  )

  watch(
    [view, query, revision],
    async ([target, currentQuery], [previousView], onCleanup) => {
      if (target !== previousView) listing.value = undefined
      const controller = new AbortController()
      onCleanup(() => controller.abort())
      error.value = ''
      loading.value = true
      try {
        const result = await getPage<Row>(target, filters, page.value, controller.signal)
        const oldRows = new Map(
          listedQuery === currentQuery ? listing.value?.results.map((row) => [row.id, row]) : undefined,
        )
        const results = result.results.flatMap((row) => {
          if (rememberVersion(versions, entityType[target], row.id, row.version)) return [row]
          const old = oldRows.get(row.id)
          return old && old.version === versions.get(`${entityType[target]}:${row.id}`) ? [old] : []
        })
        listing.value = { ...result, results }
        listedQuery = currentQuery
      } catch (cause) {
        if (controller.signal.aborted) return
        if (page.value > 1 && cause instanceof ApiError && cause.status === 404) page.value--
        else error.value = staff.handleError(cause)
      } finally {
        if (!controller.signal.aborted) loading.value = false
      }
    },
    { immediate: true },
  )
  return { filters, page, listing, error, loading }
}
