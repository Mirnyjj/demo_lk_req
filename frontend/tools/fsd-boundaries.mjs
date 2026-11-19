import path from 'node:path'
import { fileURLToPath, URL } from 'node:url'

const sourceRoot = fileURLToPath(new URL('../src', import.meta.url))
const layers = ['app', 'pages', 'widgets', 'features', 'entities', 'shared']
const segments = new Set(['ui', 'model', 'api', 'lib', 'config', 'assets', 'styles'])

function location(filename) {
  const relative = path.relative(sourceRoot, filename)
  if (relative.startsWith('..') || path.isAbsolute(relative)) return null
  const parts = relative.split(path.sep)
  const layer = parts[0]
  const depth = layer === 'app' ? 1 : 2
  return { parts, layer, rank: layers.indexOf(layer), scope: parts.slice(0, depth).join('/'), depth }
}

function isPublic(target) {
  const rest = target.parts.slice(target.depth)
  return !rest.length || (rest.length === 1 && /^index(?:\.[cm]?[jt]s)?$/.test(rest[0]))
}

export const fsdBoundaries = {
  meta: {
    type: 'problem',
    schema: [],
    messages: {
      layer: 'FSD: {{from}} cannot depend on {{to}}. Import only lower layers.',
      api: 'FSD: import {{scope}} through its public index.ts, not an internal file.',
      self: 'FSD: internal modules must not import their own public index.ts.',
      structure: 'FSD: use a standard layer and a slice/segment directory.',
      outside: 'FSD: relative source imports must stay inside src.',
      dynamic: 'FSD: use a literal module path for a checkable lazy import.',
      wildcard: 'FSD: public APIs must use explicit named exports.',
    },
  },
  create(context) {
    const filename = context.filename ?? context.getFilename()
    const source = location(filename)
    function check(node, specifier) {
      if (!source) return
      if (typeof specifier !== 'string') return
      const targetPath = specifier.startsWith('@/')
        ? path.join(sourceRoot, specifier.slice(2))
        : specifier.startsWith('.')
          ? path.resolve(path.dirname(filename), specifier)
          : null
      if (!targetPath) return
      const target = location(targetPath)
      if (!target) return context.report({ node, messageId: 'outside' })
      if (target.rank < 0 || (target.layer === 'shared' && !segments.has(target.parts[1])))
        return context.report({ node, messageId: 'structure' })
      if (source.scope === target.scope) {
        if (isPublic(target) && !/[/\\]index\.[jt]s$/.test(filename))
          context.report({ node, messageId: 'self' })
        return
      }
      const sameFoundation = source.layer === target.layer && ['app', 'shared'].includes(source.layer)
      if (!sameFoundation && target.rank <= source.rank) {
        context.report({ node, messageId: 'layer', data: { from: source.scope, to: target.scope } })
        return
      }
      if (target.layer !== 'app' && !isPublic(target))
        context.report({ node, messageId: 'api', data: { scope: target.scope } })
    }
    return {
      Program(node) {
        if (!source || source.rank < 0) return context.report({ node, messageId: 'structure' })
        if (source.layer === 'app') return
        if (source.layer === 'shared') {
          if (!segments.has(source.parts[1]) || source.parts.length < 3)
            context.report({ node, messageId: 'structure' })
          return
        }
        const segment = source.parts[2]
        if (!(source.parts.length === 3 && /^index\.ts$/.test(segment)) && !segments.has(segment))
          context.report({ node, messageId: 'structure' })
      },
      ImportDeclaration: (node) => check(node, node.source.value),
      ExportNamedDeclaration: (node) => node.source && check(node, node.source.value),
      ExportAllDeclaration(node) {
        context.report({ node, messageId: 'wildcard' })
        check(node, node.source.value)
      },
      ImportExpression(node) {
        if (node.source.type !== 'Literal') context.report({ node, messageId: 'dynamic' })
        else check(node, node.source.value)
      },
    }
  },
}
