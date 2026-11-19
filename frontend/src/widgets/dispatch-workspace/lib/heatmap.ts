import type { HeatmapFeature } from '@/shared/api'

const colors = [
  [30, 152, 74],
  [246, 206, 39],
  [221, 52, 38],
]
export const heatGradient = `linear-gradient(to right, ${colors.map((color) => `rgb(${color.join(' ')})`).join(', ')})`

const sampleSize = 2
const radius = 36 / sampleSize

export function createHeatmap(
  element: HTMLElement,
  project: (coordinates: [number, number]) => [number, number],
) {
  const canvas = document.createElement('canvas')
  canvas.className = 'map-heatmap'
  canvas.setAttribute('aria-hidden', 'true')
  const context = canvas.getContext('2d')
  element.after(canvas)
  let features: HeatmapFeature[] = []
  let frame = 0

  function paint() {
    frame = 0
    const width = Math.ceil(element.clientWidth / sampleSize)
    const height = Math.ceil(element.clientHeight / sampleSize)
    if (!context || !width || !height || !features.length) return
    if (canvas.width !== width) canvas.width = width
    if (canvas.height !== height) canvas.height = height
    const image = context.createImageData(width, height)
    const opacity = new Float32Array(width * height)
    const heat = new Float32Array(width * height)

    for (const { geometry, properties } of features) {
      const [longitude, latitude] = geometry.coordinates
      const [pixelX, pixelY] = project([longitude, latitude])
      const x = pixelX / sampleSize
      const y = pixelY / sampleSize
      const left = Math.max(0, Math.ceil(x - radius))
      const right = Math.min(width - 1, Math.floor(x + radius))
      const top = Math.max(0, Math.ceil(y - radius))
      const bottom = Math.min(height - 1, Math.floor(y + radius))

      for (let row = top; row <= bottom; row++) {
        const verticalDistance = (row - y) ** 2
        for (let column = left; column <= right; column++) {
          const distance = ((column - x) ** 2 + verticalDistance) / radius ** 2
          if (distance >= 1) continue
          const index = row * width + column
          const weight = (1 - distance) ** 2
          // Take the strongest contribution so overlapping zero-intensity homes stay green.
          heat[index] = Math.max(heat[index], weight * properties.intensity)
          opacity[index] = Math.max(opacity[index], weight)
        }
      }
    }

    for (let index = 0; index < opacity.length; index++) {
      if (!opacity[index]) continue
      const value = Math.min(1, heat[index]) * 2
      const stop = value < 1 ? 0 : 1
      const fraction = value - stop
      const offset = index * 4
      for (let channel = 0; channel < 3; channel++) {
        image.data[offset + channel] =
          colors[stop][channel] * (1 - fraction) + colors[stop + 1][channel] * fraction
      }
      image.data[offset + 3] = opacity[index] * 200
    }
    context.putImageData(image, 0, 0)
  }

  function redraw() {
    if (features.length && !frame) frame = requestAnimationFrame(paint)
  }

  function clear() {
    cancelAnimationFrame(frame)
    frame = 0
    features = []
    context?.clearRect(0, 0, canvas.width, canvas.height)
  }

  return {
    draw(points: HeatmapFeature[]) {
      if (!points.length) return clear()
      features = points
      redraw()
    },
    redraw,
    clear,
    destroy() {
      clear()
      canvas.remove()
    },
  }
}
