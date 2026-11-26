import { computed, onBeforeUnmount, ref } from 'vue'
import { getPage, type Incident } from '@/shared/api'

import { useStaff } from '@/entities/session'

export function useMergeCandidates() {
  const staff = useStaff()
  const candidates = ref<Incident[]>([])
  const candidateOptions = computed(() =>
    candidates.value.map(({ id, building, effective_priority }) => ({
      value: id,
      label: `${building} · ${effective_priority} · ${id.slice(0, 8)}`,
    })),
  )
  const mergeError = ref('')
  const loadingCandidates = ref(false)
  let request: AbortController | undefined

  function cancelCandidates() {
    request?.abort()
    candidates.value = []
    mergeError.value = ''
    loadingCandidates.value = false
  }

  async function loadCandidates(incident: Incident) {
    cancelCandidates()
    const controller = new AbortController()
    request = controller
    loadingCandidates.value = true
    try {
      for (const state of ['OPEN', 'INVESTIGATING']) {
        let page = 1
        while (!controller.signal.aborted) {
          const result = await getPage<Incident>(
            'incidents',
            { state, service: incident.service },
            page++,
            controller.signal,
            100,
          )
          candidates.value.push(...result.results.filter((row) => row.id !== incident.id))
          if (!result.next) break
        }
      }
    } catch (cause) {
      if (!controller.signal.aborted) mergeError.value = staff.handleError(cause)
    } finally {
      if (!controller.signal.aborted) loadingCandidates.value = false
    }
  }

  onBeforeUnmount(cancelCandidates)
  return { candidates, candidateOptions, mergeError, loadingCandidates, loadCandidates, cancelCandidates }
}
