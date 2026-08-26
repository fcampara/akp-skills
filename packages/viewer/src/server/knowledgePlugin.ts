import type { Plugin } from 'vite'
import { handleKnowledgeRequest } from './handleKnowledgeRequest'

export function knowledgePlugin(contextRoot: string): Plugin {
  const mount = (
    server: { middlewares: { use: (path: string, fn: (req: any, res: any, next: () => void) => void) => void } },
  ) => {
    server.middlewares.use('/knowledge', (req, res, _next) => {
      const url = req.url || '/'
      const result = handleKnowledgeRequest(contextRoot, url)
      res.statusCode = result.status
      res.setHeader('Content-Type', result.contentType)
      res.end(result.body)
    })
  }
  return {
    name: 'akp-knowledge',
    configureServer: mount,
    configurePreviewServer: mount,
  }
}
