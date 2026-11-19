import { onBeforeUnmount, ref } from 'vue'
import { ApiError } from '../../shared/http'
import { findAddresses, resolveAddress, type Address, type AddressSuggestion } from '../../shared/publicApi'

export function useAddressSuggestions() {
  const matches = ref<AddressSuggestion[]>([])
  const state = ref<'idle' | 'loading' | 'resolving' | 'ready' | 'error'>('idle')
  const error = ref('')
  let timer: ReturnType<typeof setTimeout>
  let controller: AbortController | undefined

  function reset() {
    clearTimeout(timer)
    controller?.abort()
    matches.value = []
    state.value = 'idle'
    error.value = ''
  }

  function showError(cause: unknown) {
    state.value = 'error'
    error.value =
      cause instanceof ApiError
        ? cause.message
        : 'Поиск временно недоступен. Измените запрос и попробуйте снова.'
  }

  function search(value: string) {
    reset()
    const query = value.trim()
    if (query.length < 2) return
    state.value = 'loading'
    timer = setTimeout(async () => {
      const pending = new AbortController()
      controller = pending
      try {
        const results = await findAddresses(query, pending.signal)
        if (pending.signal.aborted) return
        matches.value = results
        state.value = 'ready'
      } catch (cause) {
        if (!pending.signal.aborted) showError(cause)
      }
    }, 250)
  }

  async function resolve(suggestion: AddressSuggestion): Promise<Address | undefined> {
    reset()
    if (suggestion.id !== null) return suggestion
    const pending = new AbortController()
    controller = pending
    state.value = 'resolving'
    try {
      const address = await resolveAddress(suggestion.suggestion, pending.signal)
      if (!pending.signal.aborted) {
        state.value = 'idle'
        return address
      }
    } catch (cause) {
      if (!pending.signal.aborted) showError(cause)
    }
  }

  onBeforeUnmount(reset)
  return { matches, state, error, search, resolve }
}
