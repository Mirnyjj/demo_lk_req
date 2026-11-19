import js from '@eslint/js'
import vue from 'eslint-plugin-vue'
import ts from 'typescript-eslint'
import { fsdBoundaries } from './tools/fsd-boundaries.mjs'

export default ts.config(
  { ignores: ['dist/**', '.npm-cache/**'] },
  js.configs.recommended,
  ...ts.configs.recommended,
  ...vue.configs['flat/essential'],
  {
    files: ['**/*.vue'],
    languageOptions: { parserOptions: { parser: ts.parser } },
  },
  { files: ['**/*.ts', '**/*.vue'], rules: { 'no-undef': 'off' } },
  {
    files: ['src/**/*.ts', 'src/**/*.vue'],
    plugins: { fsd: { rules: { boundaries: fsdBoundaries } } },
    rules: { 'fsd/boundaries': 'error' },
  },
)
