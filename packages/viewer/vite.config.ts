/// <reference types="vitest/config" />
import { readFileSync } from 'node:fs'
import { homedir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { knowledgePlugin } from './src/server/knowledgePlugin'
import {
  ContextRootError,
  parseContextArgv,
  resolveContextRoot,
} from './src/server/resolveContextRoot'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const schemaPath = path.resolve(
  __dirname,
  '../../skills/akp-knowledge/contracts/sdg.schema.json',
)
const schema = JSON.parse(readFileSync(schemaPath, 'utf8')) as {
  $defs?: { rel?: { enum?: string[] } }
}
const EDGE_TYPES = schema.$defs?.rel?.enum
if (!Array.isArray(EDGE_TYPES)) {
  throw new Error(`EDGE_TYPES ausente em ${schemaPath}`)
}

function contextRootOrExit(): string {
  try {
    return resolveContextRoot({
      cli: parseContextArgv(process.argv),
      env: process.env,
      registryPath: `${homedir()}/.akp/config.yml`,
    })
  } catch (err) {
    const msg = err instanceof ContextRootError ? err.message : String(err)
    console.error(msg)
    process.exit(1)
  }
}

export default defineConfig(() => {
  const isTest = process.env.VITEST === 'true'
  const contextRoot = isTest ? __dirname : contextRootOrExit()
  return {
    plugins: isTest ? [react()] : [react(), knowledgePlugin(contextRoot)],
    define: {
      __AKP_EDGE_TYPES__: JSON.stringify(EDGE_TYPES),
    },
    server: {
      port: 5177,
      fs: { allow: isTest ? [__dirname] : [__dirname, contextRoot] },
    },
    preview: { port: 5177 },
    test: {
      environment: 'node',
      include: ['src/**/*.test.ts'],
    },
  }
})
