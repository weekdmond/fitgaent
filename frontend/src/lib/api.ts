// ─── Types ───────────────────────────────────────────────────────────────────

export interface JobLog {
  id: number
  job_type: string
  status: string
  summary: string | null
  input_tokens: number | null
  output_tokens: number | null
  cost_usd: number | null
  duration_ms: number | null
  error: string | null
  created_at: string | null
}

export interface JobStats {
  job_type: string
  count: number
  total_cost_usd: number
  avg_duration_ms: number
}

export interface PoolItem {
  id: number
  taobao_item_id: string
  title: string
  price: number
  image_url: string | null
  affiliate_url: string | null
  category: string | null
  tags: Record<string, string[]> | null
  tagged_at: string | null
  created_at: string | null
}

export interface TagProgress {
  status: string
  total: number
  done: number
  current_title: string
  error_count: number
  task_id: string
}

export interface Session {
  id: number
  theme: string
  style: string | null
  budget: number | null
  season: string | null
  body_type: string | null
  total_price: number | null
  styling_note: string | null
  created_at: string | null
}

// ─── Core fetch helper ───────────────────────────────────────────────────────

async function req<T>(url: string, opts?: RequestInit): Promise<T> {
  const r = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  })
  if (!r.ok) {
    const text = await r.text()
    throw new Error(`${r.status}: ${text}`)
  }
  return r.json()
}

// ─── API surface ─────────────────────────────────────────────────────────────

export const api = {
  jobs: {
    list: (params?: { job_type?: string; status?: string; limit?: number }) => {
      const q = new URLSearchParams(
        Object.fromEntries(
          Object.entries(params ?? {}).filter(([, v]) => v !== undefined).map(([k, v]) => [k, String(v)])
        )
      ).toString()
      return req<JobLog[]>(`/api/jobs${q ? `?${q}` : ''}`)
    },
    stats: () => req<JobStats[]>('/api/jobs/stats'),
  },

  pool: {
    list: (category?: string) => {
      const q = category ? `?category=${category}` : ''
      return req<PoolItem[]>(`/api/pool${q}`)
    },
    search: (body: { keyword: string; category: string; max_price?: number; page_size?: number }) =>
      req<{ items: Record<string, unknown>[]; total: number }>('/api/pool/search', {
        method: 'POST',
        body: JSON.stringify(body),
      }),
    import: (items: unknown[]) =>
      req<{ imported: number; skipped: number }>('/api/pool/import', {
        method: 'POST',
        body: JSON.stringify({ items }),
      }),
    tagOne: (id: number) =>
      req<{ id: number; tags: Record<string, string[]> }>(`/api/pool/${id}/tag`, { method: 'POST' }),
    tagAll: () =>
      req<{ status: string; task_id: string; total: number }>('/api/pool/tag-all', { method: 'POST' }),
    tagProgress: () => req<TagProgress>('/api/pool/tag-progress'),
    delete: (id: number) => req<{ ok: boolean }>(`/api/pool/${id}`, { method: 'DELETE' }),
  },

  select: {
    run: (body: {
      theme: string
      style?: string
      budget?: number
      season?: string
      body_type?: string
      provider?: string
    }) => req<Record<string, unknown>>('/api/select', { method: 'POST', body: JSON.stringify(body) }),
  },

  sessions: {
    list: () => req<Session[]>('/api/sessions'),
    get: (id: number) => req<Session>(`/api/sessions/${id}`),
  },
}
