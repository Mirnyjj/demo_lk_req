import { onBeforeUnmount, ref } from 'vue'
import {
  ApiError,
  findAddresses,
  findLocalAddresses,
  resolveAddress,
  type Address,
  type AddressSuggestion,
} from '@/shared/api'

const suggestionLimit = 10

function mergeSuggestions(local: Address[], combined: AddressSuggestion[]) {
  const unique = new Map<number | string, AddressSuggestion>(local.map((address) => [address.id, address]))
  for (const suggestion of combined) {
    const key = suggestion.id === null ? suggestion.suggestion : suggestion.id
    if (!unique.has(key)) unique.set(key, suggestion)
  }
  return [...unique.values()].slice(0, suggestionLimit)
}

export function useAddressSuggestions() {
  const matches = ref<AddressSuggestion[]>([])
  const state = ref<'idle' | 'loading' | 'loadingExternal' | 'resolving' | 'ready' | 'error'>('idle')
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

  function search(value: string, catalogOnly = false) {
    reset()
    const query = value.trim()
    if (query.length < 2) return
    state.value = 'loading'
    timer = setTimeout(async () => {
      const pending = new AbortController()
      controller = pending
      try {
        const local = await findLocalAddresses(query, pending.signal).catch((cause: unknown) => {
          if (catalogOnly) throw cause
          return []
        })
        if (pending.signal.aborted) return
        matches.value = local
        if (catalogOnly || local.length >= suggestionLimit) {
          state.value = 'ready'
          return
        }
        state.value = 'loadingExternal'
        const results = await findAddresses(query, pending.signal)
        if (pending.signal.aborted) return
        matches.value = mergeSuggestions(local, results)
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
