/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
  readonly VITE_SIMULATOR_PORT?: string
  readonly VITE_SIMULATOR_HOST?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
