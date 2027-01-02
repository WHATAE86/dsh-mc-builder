import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const script = fileURLToPath(new URL('./skills/mc-structure-builder/scripts/studio.py', import.meta.url))
const cwd = fileURLToPath(new URL('.', import.meta.url))
let queue = Promise.resolve()

// Only a fixed, bundled interpreter entrypoint is run. No command or path is
// taken from a library, a prompt, or the current session's working directory.
function run(input, signal) {
  signal?.throwIfAborted()
  return new Promise((resolve, reject) => {
    const exe = process.env.MC_BUILDER_PYTHON || (process.platform === 'win32' ? 'python' : 'python3')
    const child = spawn(exe, ['-E', '-B', '-X', 'utf8', script, 'bridge'], { cwd, windowsHide: true })
    const chunks = []
    let bytes = 0, stderr = '', failure
    function stop(message) {
      failure ??= new Error(message)
      child.kill()
    }
    const cancel = () => stop('已取消工坊请求')
    const timer = setTimeout(() => stop('工坊请求超时，请检查本机 Git 或网络状态'), 180000)
    signal?.addEventListener('abort', cancel, { once: true })
    child.on('error', () => { failure ??= new Error('无法启动 Python，请检查 Python 3.10+ 或 MC_BUILDER_PYTHON') })
    child.stdin.on('error', () => {}) // spawn/close report a missing interpreter or early exit
    child.stdout.on('data', data => {
      bytes += data.length
      if (bytes > 20 * 1024 * 1024) stop('工坊响应过大，请缩小查询范围')
      else chunks.push(data)
    })
    child.stderr.setEncoding('utf8').on('data', data => { stderr = (stderr + data).slice(-1024) })
    child.once('close', code => {
      clearTimeout(timer)
      signal?.removeEventListener('abort', cancel)
      if (failure) return reject(failure)
      if (code !== 0) return reject(new Error(stderr.trim().split('\n').at(-1).slice(0, 480) || '工坊请求失败'))
      try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))) }
      catch { reject(new Error('工坊返回了无效数据')) }
    })
    child.stdin.end(input)
  })
}

export function bridge(action, payload = {}, signal) {
  if (typeof action !== 'string' || !payload || typeof payload !== 'object' || Array.isArray(payload)) throw new Error('无效的工坊请求')
  const input = JSON.stringify({ action, payload })
  if (Buffer.byteLength(input) > 65536) throw new Error('工坊请求过大')
  // Serialize state changes and reads of the component + index pair.
  const result = queue.then(() => run(input, signal))
  queue = result.catch(() => {})
  return result
}
