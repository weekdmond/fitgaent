import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

export default function HistoryPage() {
  const { data: sessions = [], isLoading } = useQuery({
    queryKey: ['sessions'],
    queryFn: api.sessions.list,
  })

  if (isLoading) return <div className="text-muted-foreground">加载中...</div>

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">历史记录</h1>
      {sessions.length === 0 && <p className="text-muted-foreground">暂无记录</p>}
      {sessions.map((s) => (
        <Card key={s.id}>
          <CardHeader>
            <div className="flex justify-between">
              <CardTitle className="text-base">{s.theme}</CardTitle>
              <span className="text-sm text-muted-foreground">
                {s.created_at ? new Date(s.created_at).toLocaleString('zh-CN') : ''}
              </span>
            </div>
            <div className="flex gap-2 mt-1">
              {s.body_type && <Badge variant="outline">{s.body_type}</Badge>}
              {s.season && <Badge variant="outline">{s.season}</Badge>}
              {s.style && <Badge variant="outline">{s.style}</Badge>}
              {s.budget != null && <span className="text-sm">预算 ¥{s.budget}</span>}
            </div>
          </CardHeader>
          {s.styling_note && (
            <CardContent>
              <p className="text-sm text-muted-foreground">{s.styling_note}</p>
            </CardContent>
          )}
        </Card>
      ))}
    </div>
  )
}
