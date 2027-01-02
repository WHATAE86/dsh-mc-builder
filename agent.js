import { bridge } from './bridge.js'

export const inject = ['tools']
const actions = ['defaults', 'search', 'info', 'runtime']
const properties = {
  action: { type: 'string', enum: actions }, query: { type: 'string' }, category: { type: 'string' },
  data_version: { type: 'integer', minimum: 1 }, limit: { type: 'integer', minimum: 1, maximum: 8 },
  library: { type: 'string' }, id: { type: 'string' },
}

async function runtime(ctx, exec) {
  const tree = ctx.get?.('subagents')
  const query = ctx.get?.('sessionQuery')
  const caller = exec.agent
  if (!tree || !caller) return { available: false, usage: null }
  if (tree.rootOf(caller) !== caller) throw new Error('仅团队主管可查询项目用量')
  const result = { available: true, ...tree.capacityOf(caller), usage: null }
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
    description: '只读建筑工坊：defaults 查设置；runtime 查主管会话树 running/limit 和累计 usage（空则不可用）；search 查构件；info 传 library 和 id 查参数。',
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
      if (action === 'info' && !(payload.library && payload.id)) throw new Error('需要 library 和 id')
      return JSON.stringify(await bridge(action, payload, exec.signal))
    },
  })
}
