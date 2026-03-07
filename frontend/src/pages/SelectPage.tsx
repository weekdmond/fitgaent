import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

export default function SelectPage() {
  const [form, setForm] = useState({
    theme: '', style: '简约', budget: 500, season: '春季', body_type: '梨形', provider: 'claude',
  })
  const [result, setResult] = useState<Record<string, unknown> | null>(null)

  const { mutate, isPending, error } = useMutation({
    mutationFn: () => api.select.run(form),
    onSuccess: (data) => setResult(data),
  })

  const set = (k: string) => (v: string) => setForm(f => ({ ...f, [k]: v }))

  const items = (result?.items ?? []) as Array<Record<string, unknown>>

  return (
    <div className="space-y-6 max-w-2xl">
      <h1 className="text-2xl font-bold">AI 选品</h1>
      <Card>
        <CardContent className="pt-4 space-y-4">
          <div>
            <label className="text-sm font-medium mb-1 block">穿搭主题</label>
            <Input value={form.theme} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setForm(f => ({ ...f, theme: e.target.value }))}
              placeholder="梨形春季通勤穿搭" />
          </div>
          <div className="grid grid-cols-2 gap-4">
            {[
              { label: '风格', key: 'style', opts: ['简约', '休闲', '复古', '甜美', '街头', '优雅', '运动'] },
              { label: '季节', key: 'season', opts: ['春季', '夏季', '秋季', '冬季'] },
              { label: '身型', key: 'body_type', opts: ['梨形', '苹果形', '沙漏形', '直筒形'] },
              { label: 'AI 模型', key: 'provider', opts: ['claude', 'gemini'] },
            ].map(({ label, key, opts }) => (
              <div key={key}>
                <label className="text-sm font-medium mb-1 block">{label}</label>
                <Select value={form[key as keyof typeof form] as string} onValueChange={set(key)}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>{opts.map(o => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
                </Select>
              </div>
            ))}
          </div>
          <div>
            <label className="text-sm font-medium mb-1 block">预算（元）</label>
            <Input type="number" value={form.budget}
              onChange={(e: React.ChangeEvent<HTMLInputElement>) => setForm(f => ({ ...f, budget: parseInt(e.target.value) || 500 }))} />
          </div>
          <Button onClick={() => mutate()} disabled={isPending || !form.theme} className="w-full">
            {isPending ? '选品中...' : '开始选品'}
          </Button>
          {error && <p className="text-destructive text-sm">{(error as Error).message}</p>}
        </CardContent>
      </Card>

      {result && (
        <Card>
          <CardHeader>
            <CardTitle>{result.theme as string}</CardTitle>
            <p className="text-sm text-muted-foreground">{result.styling_note as string}</p>
          </CardHeader>
          <CardContent className="space-y-3">
            {items.map((it, i) => (
              <div key={i} className="flex gap-3 border rounded p-3">
                <img src={(it.image_url ?? it.pict_url) as string} className="w-20 h-20 object-cover rounded"
                  onError={(e: React.SyntheticEvent<HTMLImageElement>) => (e.currentTarget.style.display = 'none')} />
                <div className="flex-1">
                  <p className="font-medium text-sm">{it.title as string}</p>
                  <p className="text-xs text-muted-foreground mt-1">{it.reason as string}</p>
                  <div className="flex justify-between mt-2">
                    <span className="font-bold">¥{it.price as number}</span>
                    <a href={(it.affiliate_url ?? it.coupon_click_url) as string}
                      className="text-xs text-blue-500" target="_blank" rel="noreferrer">购买链接</a>
                  </div>
                </div>
              </div>
            ))}
            <p className="text-sm text-right text-muted-foreground">合计 ¥{result.total_price as number}</p>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
