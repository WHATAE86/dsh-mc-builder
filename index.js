import { bridge } from './bridge.js'

export const inject = ['connection', 'webServer']

const fail = (code, message) => ({ ok: false, error: { code, message, details: {} } })

// Return only the intersection of explicit user grants and advertised models.
// Secrets, connection settings and ungranted providers stay on the host.
export async function models(ctx, signal) {
  const routes = ctx.get?.('subagentModelSelection')?.allowedRoutes()
  const llm = ctx.get?.('llm')
  if (!routes?.length || !llm) return { available: false, models: [] }
  const authorized = []
  for (const { id } of llm.listProviders()) {
    const allowed = new Set(routes.filter(route => route.provider === id).map(route => route.model))
    if (!allowed.size) continue
    signal?.throwIfAborted()
    try {
      for (const model of await llm.listModels(id)) {
        if (allowed.has(model.id)) authorized.push({ provider: id, model: model.id, label: model.name || model.id })
      }
    } catch { signal?.throwIfAborted() }
  }
  return { available: authorized.length > 0, models: authorized }
}

export function apply(ctx) {
  ctx.connection.rpc.handle('/mc-builder', async (endpoint, request, signal, peer) => {
    if (peer?.principal?.kind !== 'owner') return fail('FORBIDDEN', '仅限工坊所有者操作')
    if (endpoint !== 'studio') return fail('NOT_FOUND', '未知工坊接口')
    try {
      if (request?.action === 'models') return { ok: true, value: await models(ctx, signal) }
      if (['settings', 'savePreset'].includes(request?.action)) {
        const cfg = request.payload?.settings || {}
        const routes = [...Object.values(cfg.roleModels || {}),
          ...Object.values(cfg.seatModels || {}).flatMap(group => Object.values(group || {}))]
        // Inactive preferences may refer to grants that no longer exist. They
        // confer no authority; activation, planning and dispatch recheck grants.
        if (routes.length && cfg.mode !== 'energy' && cfg.modelPolicy !== 'default') {
          const allowed = ctx.get?.('subagentModelSelection')?.allowedRoutes() || []
          if (routes.some(r => !allowed.some(a => a.provider === r?.provider && a.model === r?.model))) {
            return fail('MODEL_NOT_ALLOWED', '有岗位或席位使用未授权模型。请在进阶 → 模型分配中清除或更换，或改为跟随默认。')
          }
        }
      }
      const value = await bridge(request?.action, request?.payload, signal)
      return { ok: true, value }
    } catch (error) {
      return fail('MC_STUDIO', error.message)
    }
  })
}
