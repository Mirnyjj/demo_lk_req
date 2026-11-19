import fs from 'node:fs'
import path from 'node:path'
import { log } from 'node:console'
import { fileURLToPath, URL } from 'node:url'
import ts from 'typescript'
import { parse } from 'vue/compiler-sfc'

const root = fileURLToPath(new URL('../src', import.meta.url))
const relative = (file) => path.relative(root, file).split(path.sep).join('/')
const files = (folder) =>
  fs.readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const file = path.join(folder, entry.name)
    return entry.isDirectory() ? files(file) : /\.(?:ts|vue)$/.test(file) ? [file] : []
  })

function resolve(from, specifier) {
  const base = specifier.startsWith('@/')
    ? path.join(root, specifier.slice(2))
    : specifier.startsWith('.')
      ? path.resolve(path.dirname(from), specifier)
      : null
  if (!base) return null
  const found = [base, base + '.ts', base + '.vue', path.join(base, 'index.ts')].find(
    (file) => fs.existsSync(file) && fs.statSync(file).isFile(),
  )
  if (!found) throw new Error(`Unresolved import: ${relative(from)} -> ${specifier}`)
  return found
}

const graph = new Map()
for (const file of files(root)) {
  const content = fs.readFileSync(file, 'utf8')
  const scripts = file.endsWith('.vue')
    ? (() => {
        const { descriptor, errors } = parse(content, { filename: file })
        if (errors.length) throw errors[0]
        return [descriptor.script, descriptor.scriptSetup].filter(Boolean).map((script) => script.content)
      })()
    : [content]
  const dependencies = new Set()
  for (const script of scripts) {
    const source = ts.createSourceFile(file + '.ts', script, ts.ScriptTarget.Latest, true)
    function visit(node) {
      let specifier
      if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) specifier = node.moduleSpecifier?.text
      else if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword)
        specifier = node.arguments[0]?.text
      if (typeof specifier === 'string') {
        const target = resolve(file, specifier)
        if (target) dependencies.add(target)
      }
      ts.forEachChild(node, visit)
    }
    visit(source)
  }
  graph.set(file, dependencies)
}

const visited = new Set()
const active = []
function visit(file) {
  if (active.includes(file))
    throw new Error(
      'Import cycle: ' + [...active.slice(active.indexOf(file)), file].map(relative).join(' -> '),
    )
  if (visited.has(file)) return
  active.push(file)
  for (const target of graph.get(file) || []) visit(target)
  active.pop()
  visited.add(file)
}
for (const file of graph.keys()) visit(file)
log(
  `FSD imports: ${graph.size} modules, ${[...graph.values()].reduce((sum, items) => sum + items.size, 0)} local edges, no cycles or unresolved imports.`,
)
