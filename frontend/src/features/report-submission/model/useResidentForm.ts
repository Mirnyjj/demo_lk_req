import { computed, ref, watch, type Ref } from 'vue'
import type { ResidentProfile, Address, Service } from '@/shared/api'
import { useRouter } from 'vue-router'

import { useSubmission } from './useSubmission'

export function useResidentForm(
  profile: Ref<ResidentProfile | null>,
  onSessionExpired?: (cause: unknown) => void,
) {
  const router = useRouter()
  const submission = useSubmission(profile.value?.id, onSessionExpired)
  const attempt = submission.pending.value
  const address = ref<Address | null>(attempt?.address || profile.value?.address || null)
  const service = ref<Service | null>(attempt?.body.service || profile.value?.services[0] || null)
  const description = ref(attempt?.body.description || '')
  const charCount = computed(() => Array.from(description.value.trim()).length)
  const serviceOptions = computed(
    () => profile.value?.services.filter((item) => profile.value?.address?.services.includes(item)) || [],
  )
  const valid = computed(
    () =>
      !!profile.value &&
      address.value?.id === profile.value.address?.id &&
      !!service.value &&
      serviceOptions.value.includes(service.value) &&
      charCount.value >= 3 &&
      charCount.value <= 500,
  )
  const locked = computed(() => submission.busy.value || submission.uncertain.value)

  watch(
    profile,
    (value) => {
      if (submission.uncertain.value) return
      address.value = value?.address || null
      if (!service.value || !serviceOptions.value.includes(service.value))
        service.value = serviceOptions.value[0] || null
    },
    { flush: 'sync' },
  )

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
    if (!serviceOptions.value.includes(suggested)) return
    service.value = suggested
    void submit()
  }

  return {
    ...submission,
    address,
    service,
    description,
    charCount,
    serviceOptions,
    valid,
    locked,
    submit,
    useSuggested,
  }
}
