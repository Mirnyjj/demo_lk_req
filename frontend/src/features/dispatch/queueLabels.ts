const states: Record<string, string> = {
  OPEN: 'Открыт',
  INVESTIGATING: 'В работе',
  RESOLVED: 'Закрыт',
  MERGED: 'Объединён',
  RECEIVED: 'Получен',
  MATCHED_REPAIR: 'Найдена работа',
  WAITING_CLUSTER: 'Ожидает группы',
  LINKED_INCIDENT: 'В инциденте',
  NEEDS_REVIEW: 'Нужно разобрать',
  REPAIR_COMPLETED: 'Работа завершена',
  INCIDENT_RESOLVED: 'Обработка завершена',
  PROCESSING_FAILED: 'Ошибка обработки',
  DRAFT: 'Черновик',
  SCHEDULED: 'Запланирован',
  ACTIVE: 'Активен',
  COMPLETED: 'Завершён',
  CANCELLED: 'Отменён',
}

export const queueStates = {
  incidents: ['OPEN', 'INVESTIGATING', 'RESOLVED', 'MERGED'],
  reports: [
    'RECEIVED',
    'MATCHED_REPAIR',
    'WAITING_CLUSTER',
    'LINKED_INCIDENT',
    'NEEDS_REVIEW',
    'REPAIR_COMPLETED',
    'INCIDENT_RESOLVED',
    'PROCESSING_FAILED',
  ],
  repairs: ['DRAFT', 'SCHEDULED', 'ACTIVE', 'COMPLETED', 'CANCELLED'],
}

export const stateLabel = (state: string) => states[state] || state
export const stateStyle = (state: string) =>
  ['NEEDS_REVIEW', 'PROCESSING_FAILED', 'OPEN', 'ACTIVE'].includes(state) ? 'warning' : ''

const reasons: Record<string, string> = {
  P1_VOTES: 'Достигнут порог сигналов для P1',
  P2_VOTES: 'Достигнут порог сигналов для P2',
  SOCIAL_FACILITY_NEAR: 'Социальный объект рядом в той же зоне',
  NEAR_SOCIAL_FACILITY: 'Социальный объект рядом в той же зоне',
  MULTIPLE_REPAIRS: 'Несколько действующих работ',
  UNKNOWN_SERVICE: 'Услуга требует уточнения',
  REPAIR_COMPLETED_CLOSE_REQUIRED: 'Ремонт завершён. Проверьте, можно ли закрыть инцидент',
  REPAIR_COVERAGE_CHANGED: 'Изменилось покрытие ремонта',
  BELOW_THRESHOLD: 'Число подтверждений в текущем окне ниже порога',
  NO_ACTIVE_REPAIR: 'Активная работа отсутствует',
  AMBIGUOUS_REPAIR: 'Подходит несколько работ',
  DIFFERENT_REPAIR: 'Дом затронут другой работой',
  MANUAL: 'Ручная классификация',
  EXPLICIT: 'Выбрано жителем',
  NLP: 'По описанию',
  UNKNOWN: 'Не определена',
}

export const reasonLabel = (reason: string) => reasons[reason] || reason
