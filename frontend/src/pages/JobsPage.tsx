import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, type JobLog, type JobStats } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

const JOB_TYPE_LABELS: Record<string, string> = {
  taobao_search: '淘宝搜索',
  ollama_tag: 'Ollama 打标',
  claude_select: 'Claude 选品',
  gemini_select: 'Gemini 选品',
}

const STATUS_VARIANT: Record<string, 'default' | 'secondary' | 'destructive'> = {
  done: 'default',
  error: 'destructive',
  running: 'secondary',
}

function formatDuration(ms: number | null) {
  if (ms === null) return '-'
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

function formatCost(usd: number | null) {
  if (usd === null || usd === 0) return '-'
  if (usd < 0.001) return `$${(usd * 1000).toFixed(3)}m`
  return `$${usd.toFixed(4)}`
}

export default function JobsPage() {
  const [filterType, setFilterType] = useState('')

  const { data: jobs = [], isLoading } = useQuery({
    queryKey: ['jobs', filterType],
    queryFn: () => api.jobs.list({ job_type: filterType || undefined, limit: 200 }),
    refetchInterval: 5000,
  })

  const { data: stats = [] } = useQuery({
    queryKey: ['job-stats'],
    queryFn: () => api.jobs.stats(),
    refetchInterval: 10000,
  })

  const totalCost = stats.reduce((s: number, r: JobStats) => s + r.total_cost_usd, 0)
  const totalCalls = stats.reduce((s: number, r: JobStats) => s + r.count, 0)

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">任务日志</h1>

      {/* 统计卡片 */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card>
          <CardContent className="pt-4">
            <p className="text-sm text-muted-foreground">总调用次数</p>
            <p className="text-2xl font-bold">{totalCalls}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            <p className="text-sm text-muted-foreground">累计 AI 费用</p>
            <p className="text-2xl font-bold">${totalCost.toFixed(4)}</p>
          </CardContent>
        </Card>
        {stats.filter((s: JobStats) => ['claude_select', 'gemini_select'].includes(s.job_type)).map((s: JobStats) => (
          <Card key={s.job_type}>
            <CardContent className="pt-4">
              <p className="text-sm text-muted-foreground">{JOB_TYPE_LABELS[s.job_type] || s.job_type}</p>
              <p className="text-2xl font-bold">{s.count} 次</p>
              <p className="text-sm text-muted-foreground">${s.total_cost_usd.toFixed(4)} total</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* 过滤 + 日志表 */}
      <Card>
        <CardHeader>
          <div className="flex justify-between items-center">
            <CardTitle>调用记录</CardTitle>
            <Select value={filterType} onValueChange={setFilterType}>
              <SelectTrigger className="w-36"><SelectValue placeholder="全部类型" /></SelectTrigger>
              <SelectContent>
                <SelectItem value="">全部类型</SelectItem>
                {Object.entries(JOB_TYPE_LABELS).map(([k, v]) => (
                  <SelectItem key={k} value={k}>{v}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="text-muted-foreground text-sm">加载中...</p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>类型</TableHead>
                  <TableHead>状态</TableHead>
                  <TableHead>摘要</TableHead>
                  <TableHead>耗时</TableHead>
                  <TableHead>Tokens</TableHead>
                  <TableHead>费用</TableHead>
                  <TableHead>时间</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {jobs.map((j: JobLog) => (
                  <TableRow key={j.id}>
                    <TableCell>
                      <Badge variant="outline">{JOB_TYPE_LABELS[j.job_type] || j.job_type}</Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={STATUS_VARIANT[j.status] || 'secondary'}>{j.status}</Badge>
                    </TableCell>
                    <TableCell className="max-w-xs truncate text-sm">{j.summary || '-'}</TableCell>
                    <TableCell className="text-sm">{formatDuration(j.duration_ms)}</TableCell>
                    <TableCell className="text-sm">
                      {j.input_tokens ? `${j.input_tokens}+${j.output_tokens}` : '-'}
                    </TableCell>
                    <TableCell className="text-sm font-mono">{formatCost(j.cost_usd)}</TableCell>
                    <TableCell className="text-xs text-muted-foreground">
                      {j.created_at ? new Date(j.created_at).toLocaleString('zh-CN') : '-'}
                    </TableCell>
                  </TableRow>
                ))}
                {jobs.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={7} className="text-center text-muted-foreground">暂无记录</TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
