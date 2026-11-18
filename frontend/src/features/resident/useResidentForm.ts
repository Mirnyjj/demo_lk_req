import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import type { Address, Service } from '../../shared/publicApi'
import { useSubmission } from './useSubmission'

export function useResidentForm() {
  const router = useRouter()
  const submission = useSubmission()
  const attempt = submission.pending.value
  const address = ref<Address | null>(attempt?.address || null)
  const service = ref<Service | null>(attempt?.body.service || null)
  const description = ref(attempt?.body.description || '')
  const charCount = computed(() => Array.from(description.value.trim()).length)
  const valid = computed(() => !!address.value && charCount.value >= 3 && charCount.value <= 500)
  const locked = computed(() => submission.busy.value || submission.uncertain.value)

  watch(address, (value) => {
    if (service.value && !value?.services.includes(service.value)) service.value = null
  })
  watch(
    [address, service, description],
    () => {
      submission.confirmation.value = null
      submission.error.value = ''
    },
    { flush: 'sync' },
  )

  async function submit(confirmationToken: string | null = null) {
    const building = address.value
    const original = submission.pending.value
    if (!original && (!valid.value || !building)) return
    const payload = original?.body || {
      building_id: building!.id,
      description: description.value,
      service: service.value,
      service_choice_confirmed: !!confirmationToken,
      confirmation_token: confirmationToken,
    }
    const result = await submission.send(payload, building || undefined)
    if (result) await router.push(result.status_url)
  }

  function useSuggested(suggested: Service) {
    if (!address.value?.services.includes(suggested)) return
    service.value = suggested
    void submit()
  }

  return {
    ...submission,
    address,
    service,
    description,
    charCount,
    valid,
    locked,
    submit,
    useSuggested,
  }
}
