import { bridge } from './bridge.js'

export const inject = ['connection', 'webServer']

const fail = (code, message) => ({ ok: false, error: { code, message, details: {} } })

export function apply(ctx) {
  ctx.connection.rpc.handle('/mc-builder', async (endpoint, request, signal, peer) => {
    if (peer?.principal?.kind !== 'owner') return fail('FORBIDDEN', '仅限工坊所有者操作')
    if (endpoint !== 'studio') return fail('NOT_FOUND', '未知工坊接口')
    try {
      const value = await bridge(request?.action, request?.payload, signal)
      return { ok: true, value }
    } catch (error) {
      return fail('MC_STUDIO', error.message)
    }
  })
}
