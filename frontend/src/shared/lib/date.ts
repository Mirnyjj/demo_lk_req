const dateFormat = new Intl.DateTimeFormat('ru-RU', {
  timeZone: 'Europe/Samara',
  day: 'numeric',
  month: 'long',
  hour: '2-digit',
  minute: '2-digit',
})

export const cityTime = (value?: string | null) => (value ? dateFormat.format(new Date(value)) : '—')
