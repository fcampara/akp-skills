/// <reference types="vite/client" />

declare module '*.json' {
  const value: unknown
  export default value
}

declare const __AKP_EDGE_TYPES__: readonly string[]
