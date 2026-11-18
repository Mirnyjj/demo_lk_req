import { onBeforeUnmount, ref } from 'vue'
import { getPage } from '../../shared/dispatchApi'
import type { Incident } from '../../shared/dispatchTypes'
import { useStaff } from './useStaff'

export function useMergeCandidates() {
  const staff = useStaff()
  const candidates = ref<Incident[]>([])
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
  return { candidates, mergeError, loadingCandidates, loadCandidates, cancelCandidates }
}
