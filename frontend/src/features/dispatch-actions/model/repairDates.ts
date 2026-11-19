export function toInput(value: string | null, precision: 'minute' | 'millisecond' = 'minute') {
  if (!value) return ''
  return new Date(Date.parse(value) + 4 * 3600 * 1000)
    .toISOString()
    .slice(0, precision === 'minute' ? 16 : 23)
}

export function toApi(value: string | null, original?: string | null) {
  if (!value) return null
  if (original && value === toInput(original)) return original
  return value.length === 16 ? value + ':00+04:00' : value + '+04:00'
}
