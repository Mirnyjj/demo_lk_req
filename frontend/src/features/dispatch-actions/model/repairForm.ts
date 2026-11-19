import { computed, ref, watch, type Ref } from 'vue'
import {
  createRepair,
  operate,
  updateRepair,
  type Building,
  type Repair,
  type RepairInput,
  type RepairState,
  type Address,
} from '@/shared/api'

import { useAction } from './useAction'
import { toApi, toInput } from './repairDates'

const transitions: Record<RepairState, RepairState[]> = {
  DRAFT: ['DRAFT', 'SCHEDULED', 'ACTIVE'],
  SCHEDULED: ['SCHEDULED', 'ACTIVE', 'CANCELLED'],
  ACTIVE: ['ACTIVE', 'COMPLETED', 'CANCELLED'],
  COMPLETED: ['COMPLETED'],
  CANCELLED: ['CANCELLED'],
}

function makeDraft(repair: Repair | null) {
  return {
    service: repair?.service || 'HEATING',
    type: repair?.type || 'PLANNED',
    status: repair?.status || 'DRAFT',
    description: repair?.description || '',
    source: repair?.source || '',
    planned_start: toInput(repair?.planned_start ?? null),
    eta: toInput(repair?.eta ?? null),
    actual_completed_at: toInput(repair?.actual_completed_at ?? null),
  } satisfies Omit<RepairInput, 'building_ids'>
}

export function useRepairForm(
  repair: Ref<Repair | null>,
  refresh: () => void,
  saved: (result: Repair) => void,
) {
  const draft = ref<Omit<RepairInput, 'building_ids'>>(makeDraft(repair.value))
  const buildings = ref<Building[]>(repair.value?.buildings || [])
  const address = ref<Address | null>(null)
  const editing = ref(!repair.value)
  const version = ref(repair.value?.version)
  const options = computed<RepairState[]>(() => (repair.value ? transitions[repair.value.status] : ['DRAFT']))
  const { error, busy, run } = useAction(refresh)

  function reset() {
    draft.value = makeDraft(repair.value)
    buildings.value = repair.value?.buildings || []
    version.value = repair.value?.version
    address.value = null
  }

  watch(repair, () => {
    if (!editing.value) reset()
  })
  watch(address, add)
  watch(
    () => draft.value.status,
    (status) => {
      if (status === 'COMPLETED' && !draft.value.actual_completed_at) {
        draft.value.actual_completed_at = toInput(new Date().toISOString(), 'millisecond')
      }
    },
  )

  function add() {
    const current = address.value
    if (!current || !current.services.includes(draft.value.service)) return
    if (!buildings.value.some((building) => building.id === current.id)) {
      buildings.value = [...buildings.value, { id: current.id, label: current.label }]
    }
    address.value = null
    error.value = ''
  }

  async function submit() {
    if (address.value && !address.value.services.includes(draft.value.service)) {
      error.value = 'Выберите дом с услугой ремонта или очистите выбранный адрес.'
      return
    }
    const current = repair.value
    const payload: RepairInput = {
      ...draft.value,
      description: draft.value.description.trim(),
      source: draft.value.source.trim(),
      planned_start: toApi(draft.value.planned_start, current?.planned_start),
      eta: toApi(draft.value.eta, current?.eta),
      actual_completed_at: draft.value.status === 'COMPLETED' ? toApi(draft.value.actual_completed_at) : null,
      building_ids: buildings.value.map(({ id }) => id),
    }
    const originalVersion = version.value
    await run(
      () =>
        current && originalVersion !== undefined
          ? updateRepair(current.id, { ...payload, version: originalVersion })
          : createRepair(payload),
      (result) => {
        editing.value = false
        saved(result)
      },
    )
  }

  function start() {
    reset()
    error.value = ''
    editing.value = true
  }

  function cancel() {
    reset()
    error.value = ''
    editing.value = false
  }

  function reprocess() {
    const current = repair.value
    if (current)
      void run(() =>
        operate('repairs', current.id, 'reprocess', {
          version: current.version,
        }),
      )
  }

  return {
    draft,
    buildings,
    address,
    editing,
    options,
    version,
    error,
    busy,
    submit,
    start,
    cancel,
    reprocess,
  }
}
