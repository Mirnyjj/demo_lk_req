export function isNewerStatus(incoming: string, current?: string) {
  return current === undefined || Date.parse(incoming) >= Date.parse(current)
}
