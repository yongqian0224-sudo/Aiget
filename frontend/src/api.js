// 调后端接口的小工具：自动带上登录 token，出错时抛出后端给的中文提示
export const token = {
  get: () => localStorage.getItem('token') || '',
  set: (t) => localStorage.setItem('token', t),
  clear: () => localStorage.removeItem('token'),
}

export async function api(path, { method = 'GET', body } = {}) {
  const res = await fetch('/api' + path, {
    method,
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token.get() },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (res.status === 401) {
    token.clear()
    window.location.reload()
    return
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || '请求失败')
  return data
}
