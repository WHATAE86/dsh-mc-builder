import { bridge } from './bridge.js'
import { models } from './index.js'

export const inject = ['tools']
const actions = ['defaults', 'search', 'info', 'runtime', 'models']
const properties = {
  action: { type: 'string', enum: actions }, query: { type: 'string' }, category: { type: 'string' },
  data_version: { type: 'integer', minimum: 1 }, limit: { type: 'integer', minimum: 1, maximum: 8 },
  library: { type: 'string' }, id: { type: 'string' },
}

// Read only identifiers, never provider configuration or session transcripts.
function route(value) {
  if (typeof value?.provider === 'string' && value.provider && typeof value.model === 'string' && value.model)
    return { provider: value.provider, model: value.model }
}

async function runtime(ctx, exec) {
  const tree = ctx.get?.('subagents')
  const query = ctx.get?.('sessionQuery')
  const caller = exec.agent
  if (!tree || !caller) return { available: false, usage: null, delegation: false, reason:'unavailable' }
  if (tree.rootOf(caller) !== caller) throw new Error('仅团队主管可查询项目用量')
  // DSH counts active descendants only. Studio's budget includes the lead.
  const { running: runningChildren, limit: childLimit } = tree.capacityOf(caller)
  const result = { available: true, runningChildren, childLimit,
    running: runningChildren + 1, limit: childLimit + 1, usage: null }
  const spawn = tree.getProvider?.('spawn')
  const lead = route(caller.model?.current?.())
  if (lead) result.leadModel = lead
  if (spawn) {
    const defaults = spawn.agentRouteDefaults
    const selection = ctx.get?.('subagentModelSelection')
    if (defaults !== undefined) {
      result.childDefault = { source: 'provider', expected: route(defaults) ?? null }
    } else if (selection?.defaultRoute) {
      const chosen = route(selection.defaultRoute())
      result.childDefault = { source: chosen ? 'settings' : 'inherit', expected: chosen ?? lead ?? null }
    }
  }
  // Shared task boards and native delegation are independent DSH features.
  if (tree.getProvider && tree.resolveMaxDepth) {
    result.delegation = !!spawn && tree.resolveMaxDepth() !== 0 && childLimit > 0
    if (!result.delegation) result.reason = '请检查子智能体提供方、最大深度与并发上限；可改用节能单人模式或暂停。'
  }
  if (!query) return result
  try {
    const children = await tree.listDescendants(caller.id, exec.signal)
    if (children.some(row => row.kind !== 'child')) return result
    let total = 0
    for (const id of new Set([caller.id, ...children.map(row => row.id)])) {
      exec.signal?.throwIfAborted()
      const observation = await query.observeSession(id, { projectionMode: 'all', signal: exec.signal })
      try {
        const u = observation.projections?.values?.tokenUsage
        if (!u) return result
        for (const key of ['uncachedInputTokens','outputTokens','cacheReadTokens','cacheWriteTokens']) {
          if (!Number.isSafeInteger(u[key]) || u[key] < 0) return result
          total += u[key]
        }
      } finally { observation[Symbol.dispose]() }
    }
    result.usage = total
  } catch { exec.signal?.throwIfAborted() } // missing telemetry must never be reported as zero usage
  return result
}

export function apply(ctx) {
  ctx.tools.register({
    name: 'mc_studio', host: 'independent',
    description: '只读建筑工坊：defaults 查设置；runtime 查普通委派能力、运行人数和累计用量；models 仅列允许的子模型；search 查构件；info 传 library 和 id 查参数。',
    parameters: { type: 'object', properties, additionalProperties: false, required: ['action'] },
    output: { schema: { type: 'string' }, render: (_, value) => [{ type: 'text', text: value }] },
    async execute(args, exec) {
      if (!actions.includes(args?.action)) throw new Error('只支持只读查询')
      for (const [key, value] of Object.entries(args)) {
        if (!Object.hasOwn(properties, key)) throw new Error('未知参数')
        const rule = properties[key]
        if (rule.type === 'integer' ? !Number.isSafeInteger(value) || value < 1 || value > (rule.maximum ?? 2147483647)
          : typeof value !== 'string' || value.length > 160) throw new Error('参数无效：' + key)
      }
      const { action, ...payload } = args
      if (action === 'runtime') return JSON.stringify(await runtime(ctx, exec))
      if (action === 'models') return JSON.stringify(await models(ctx, exec.signal))
      if (action === 'info' && !(payload.library && payload.id)) throw new Error('需要 library 和 id')
      return JSON.stringify(await bridge(action, payload, exec.signal))
    },
  })
}
