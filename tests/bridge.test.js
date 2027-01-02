import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { apply as host } from '../index.js'
import { apply as preset } from '../agent.js'

test('owner-only channel and read-only preset share real Python settings', async t => {
  const home = await mkdtemp(join(tmpdir(), 'mc-studio-'))
  process.env.MC_STUDIO_HOME = home
  t.after(() => rm(home, { recursive: true, force: true }))
  let call, tool
  host({connection: {rpc: {handle(path, fn) { assert.equal(path, '/mc-builder'); call = fn }}}})
  preset({tools: {register(def) { tool = def }}})
  const peer = {principal: {kind: 'owner'}}
  const request = (action, payload = {}) => call('studio', {action, payload}, undefined, peer)
  assert.equal((await call('studio', {action: 'state'})).error.code, 'FORBIDDEN')
  assert.equal((await request('state')).value.settings.mode, 'ask')
  assert.equal((await request('settings', {settings: {mode: 'standard'}})).ok, true)
  const defaults = JSON.parse(await tool.execute({action: 'defaults'}, {}))
  assert.equal(defaults.mode, 'standard')
  assert.equal(defaults.github, undefined)
  const team = (await request('estimate', {settings: {mode:'standard'}})).value[0]
  assert.equal(team.headcount, 7)
  assert.equal(team.construction, 4)
  assert.deepEqual((await request('estimate', {settings: {mode:'smart'}})).value,[{mode:'smart',needsProposal:true}])
  const customTeam = {planners: 0, designers: 2, integrators: 2, reviewers: 1}
  const settings = {mode:'custom', maxAgents:6, customTeam}
  assert.equal((await request('settings', {settings})).ok, true)
  assert.deepEqual(JSON.parse(await tool.execute({action:'defaults'}, {})).customTeam, customTeam)
  assert.deepEqual((await request('estimate', {settings})).value[0].team, customTeam)
  const created = await request('create', {name:'测试建库'})
  assert.match(created.value.library, /^local-/)
  for (const action of ['publish','settings','collect','import','review','use','state','delete','undelete','create']) {
    await assert.rejects(tool.execute({action}, {}))
    assert.equal((await call('studio', {action}, undefined, {principal:{kind:'guest'}})).error.code, 'FORBIDDEN')
  }
  assert.equal((await request('settings', {settings: {maxAgents: 129}})).ok, false)
  const inactive = {mode:'master', modelPolicy:'default',seatModels:{designers:{'2':{provider:'p',model:'revoked'}}}}
  assert.equal((await request('settings', {settings:inactive})).ok,true)
  assert.equal((await request('settings', {settings:{...inactive,modelPolicy:'manual'}})).ok,false)
  assert.equal((await request('settings', {settings:{...inactive,mode:'energy',modelPolicy:'manual'}})).ok,true)
  await assert.rejects(tool.execute({action: 'defaults'}, {signal: AbortSignal.abort()}))
})

test('routes are allowlisted and token usage is counted once per session', async () => {
  let call, tool, disposed = 0
  const agent = {id:'lead'}
  const services = {
    subagentModelSelection:{allowedRoutes:()=>[{provider:'p',model:'m'}]},
    llm:{listProviders:()=>[{id:'p'},{id:'other'}],listModels:async id=>{
      assert.equal(id,'p'); return [{id:'m',name:'Listed',key:'not exposed'},{id:'hidden'}]
    }},
    subagents:{rootOf:()=>agent,capacityOf:()=>({running:1,limit:8}),
      listDescendants:async()=>[{kind:'child',id:'a'},{kind:'child',id:'a'}]},
    sessionQuery:{observeSession:async()=>({projections:{values:{tokenUsage:{uncachedInputTokens:5,
      outputTokens:3,reasoningTokens:1,cacheReadTokens:10,cacheWriteTokens:2}}},[Symbol.dispose](){ disposed++ }})},
  }
  const ctx = {get:key=>services[key],tools:{register(def){tool=def}},connection:{rpc:{handle(path,fn){call=fn}}}}
  host(ctx); preset(ctx)
  const owner={principal:{kind:'owner'}}
  const res=await call('studio',{action:'models'},undefined,owner)
  assert.deepEqual(res.value.models,[{provider:'p',model:'m',label:'Listed'}])
  assert.equal((await call('studio',{action:'models'})).ok,false)
  const settings={roleModels:{designers:{provider:'other',model:'hidden'}}}
  assert.equal((await call('studio',{action:'settings',payload:{settings}},undefined,owner)).ok,false)
  for (const action of ['settings','savePreset']) {
    const value={modelPolicy:'manual',seatModels:{designers:{'2':{provider:'other',model:'hidden'}}}}
    const reply=await call('studio',{action,payload:{settings:value,name:'席位'}},undefined,owner)
    assert.equal(reply.error.code,'MODEL_NOT_ALLOWED')
  }
  const status = async () => JSON.parse(await tool.execute({action:'runtime'},{agent}))
  assert.deepEqual(await status(),{available:true,runningChildren:1,childLimit:8,running:2,limit:9,usage:40})
  assert.equal(disposed,2)
  delete services.sessionQuery
  assert.equal((await status()).usage,null)
  assert.deepEqual(JSON.parse(await tool.execute({action:'models'},{agent})),res.value)
  services.subagents.getProvider=()=>({})
  services.subagents.resolveMaxDepth=()=>0
  assert.equal((await status()).delegation, false)
  services.subagents.resolveMaxDepth=()=>1
  assert.equal((await status()).delegation, true) // no agentTeams service required
  services.subagents.capacityOf=()=>({running:0,limit:1})
  assert.deepEqual(await status(),{available:true,runningChildren:0,childLimit:1,
    running:1,limit:2,usage:null,delegation:true})
  services.subagents.capacityOf=()=>({running:0,limit:0})
  assert.equal((await status()).delegation,false)
  agent.model={current:()=>({provider:'a',model:'main',reasoningEffort:'high',privateConfig:'hidden'})}
  services.subagentModelSelection.defaultRoute=()=>undefined
  assert.deepEqual((await status()).leadModel,{provider:'a',model:'main'})
  assert.deepEqual((await status()).childDefault,{source:'inherit',expected:{provider:'a',model:'main'}})
  services.subagentModelSelection.defaultRoute=()=>({provider:'b',model:'child',secret:'hidden'})
  assert.deepEqual((await status()).childDefault,{source:'settings',expected:{provider:'b',model:'child'}})
  services.subagents.getProvider=()=>({agentRouteDefaults:{provider:'c',model:'fixed'}})
  assert.deepEqual((await status()).childDefault,{source:'provider',expected:{provider:'c',model:'fixed'}})
})
