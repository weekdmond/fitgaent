import { useState, useEffect, useRef } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { PoolItem, TagProgress } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'

const CATEGORIES = ['上装', '下装', '鞋子', '配件']

export default function PoolPage() {
  // 搜索状态
  const [keyword, setKeyword] = useState('')
  const [category, setCategory] = useState('上装')
  const [maxPrice, setMaxPrice] = useState('')
  const [searchResults, setSearchResults] = useState<any[]>([])
  const [selectedIdxs, setSelectedIdxs] = useState<Set<number>>(new Set())
  const [searching, setSearching] = useState(false)

  // 池列表过滤
  const [filterCat, setFilterCat] = useState('')

  // 打标进度轮询
  const [tagJobId, setTagJobId] = useState('')
  const progressRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const [progress, setProgress] = useState<TagProgress | null>(null)

  const { data: pool = [], refetch: refetchPool } = useQuery({
    queryKey: ['pool', filterCat],
    queryFn: () => api.pool.list(filterCat || undefined),
  })

  // 轮询进度
  useEffect(() => {
    if (!tagJobId) return
    progressRef.current = setInterval(async () => {
      const p = await api.pool.tagProgress()
      setProgress(p)
      if (p.status === 'done' || p.status === 'error' || p.status === 'idle') {
        clearInterval(progressRef.current!)
        setTagJobId('')
        refetchPool()
      }
    }, 2000)
    return () => clearInterval(progressRef.current!)
  }, [tagJobId])

  async function handleSearch() {
    if (!keyword.trim()) return
    setSearching(true)
    try {
      const body: any = { keyword, category, page_size: 20 }
      if (maxPrice) body.max_price = parseFloat(maxPrice)
      const data = await api.pool.search(body)
      setSearchResults(data.items || [])
      setSelectedIdxs(new Set(data.items.map((_: any, i: number) => i)))
    } finally {
      setSearching(false)
    }
  }

  async function handleImport() {
    const items = Array.from(selectedIdxs).map(i => {
      const it = searchResults[i]
      return {
        taobao_item_id: it.item_id,
        title: it.title,
        price: parseFloat(it.zk_final_price),
        image_url: it.pict_url,
        affiliate_url: it.coupon_click_url,
        commission_rate: it.commission_rate,
        commission: it.commission,
        category,
        source_keyword: keyword,
      }
    })
    const res = await api.pool.import(items)
    alert(`导入 ${res.imported} 件，跳过重复 ${res.skipped} 件`)
    refetchPool()
  }

  async function handleTagAll() {
    if (!confirm('对所有未打标商品调用本地大模型打标，确认？')) return
    const res = await api.pool.tagAll()
    if (res.status === 'started') {
      setTagJobId(res.task_id)
      setProgress({ status: 'running', total: res.total, done: 0, current_title: '', error_count: 0, task_id: res.task_id })
    } else {
      alert(res.status)
    }
  }

  async function handleTagOne(id: number) {
    await api.pool.tagOne(id)
    refetchPool()
  }

  async function handleDelete(id: number) {
    if (!confirm('确认删除？')) return
    await api.pool.delete(id)
    refetchPool()
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">选品库</h1>

      {/* 搜索区 */}
      <Card>
        <CardHeader><CardTitle>从淘宝搜索商品</CardTitle></CardHeader>
        <CardContent>
          <div className="flex gap-3 items-end flex-wrap">
            <div className="flex-1 min-w-48">
              <label className="text-sm font-medium mb-1 block">关键词</label>
              <Input value={keyword} onChange={e => setKeyword(e.target.value)}
                placeholder="梨形 上衣 显瘦" onKeyDown={e => e.key === 'Enter' && handleSearch()} />
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">品类</label>
              <Select value={category} onValueChange={setCategory}>
                <SelectTrigger className="w-28"><SelectValue /></SelectTrigger>
                <SelectContent>{CATEGORIES.map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">最高价格</label>
              <Input type="number" value={maxPrice} onChange={e => setMaxPrice(e.target.value)}
                placeholder="不限" className="w-24" />
            </div>
            <Button onClick={handleSearch} disabled={searching}>
              {searching ? '搜索中...' : '搜索'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* 搜索结果 */}
      {searchResults.length > 0 && (
        <Card>
          <CardContent className="pt-4">
            <div className="flex justify-between items-center mb-3">
              <span className="text-sm text-muted-foreground">找到 {searchResults.length} 件商品</span>
              <Button onClick={handleImport}>导入勾选商品</Button>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
              {searchResults.map((it, i) => (
                <div key={i} className="border rounded-lg p-2 cursor-pointer"
                  onClick={() => setSelectedIdxs(s => {
                    const ns = new Set(s); ns.has(i) ? ns.delete(i) : ns.add(i); return ns
                  })}>
                  <div className={`rounded border-2 ${selectedIdxs.has(i) ? 'border-primary' : 'border-transparent'}`}>
                    <img src={it.pict_url} className="w-full aspect-square object-cover rounded"
                      onError={(e: React.SyntheticEvent<HTMLImageElement>) => (e.currentTarget.style.display = 'none')} />
                    <div className="p-1">
                      <p className="text-xs line-clamp-2">{it.title}</p>
                      <p className="font-bold text-sm mt-1">¥{it.zk_final_price}</p>
                      <p className="text-xs text-muted-foreground">佣金 {it.commission_rate}%</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* 打标进度 */}
      {progress && progress.status === 'running' && (
        <Card>
          <CardContent className="pt-4">
            <div className="flex justify-between text-sm mb-2">
              <span>打标进度：{progress.done} / {progress.total}</span>
              <span className="text-muted-foreground">{progress.current_title}</span>
            </div>
            <Progress value={progress.total > 0 ? (progress.done / progress.total) * 100 : 0} />
          </CardContent>
        </Card>
      )}

      {/* 候选品池 */}
      <div>
        <div className="flex justify-between items-center mb-3">
          <h2 className="text-lg font-semibold">候选品池（{pool.length} 件）</h2>
          <div className="flex gap-2">
            <Select value={filterCat} onValueChange={setFilterCat}>
              <SelectTrigger className="w-28"><SelectValue placeholder="全部品类" /></SelectTrigger>
              <SelectContent>
                <SelectItem value="">全部品类</SelectItem>
                {CATEGORIES.map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}
              </SelectContent>
            </Select>
            <Button variant="outline" onClick={handleTagAll}>一键打标</Button>
          </div>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
          {pool.map((item: PoolItem) => (
            <Card key={item.id}>
              <img src={item.image_url || ''} className="w-full aspect-square object-cover rounded-t-lg"
                onError={(e: React.SyntheticEvent<HTMLImageElement>) => (e.currentTarget.style.display = 'none')} />
              <CardContent className="p-3">
                <Badge variant="outline" className="mb-1">{item.category}</Badge>
                <p className="text-xs line-clamp-2 mb-1">{item.title}</p>
                <p className="font-bold">¥{item.price}</p>
                <div className="flex flex-wrap gap-1 mt-2">
                  {item.tags
                    ? Object.values(item.tags).flat().map((t: string) => (
                        <Badge key={t} variant="secondary" className="text-xs">{t}</Badge>
                      ))
                    : <span className="text-xs text-muted-foreground">未打标</span>}
                </div>
                <div className="flex gap-2 mt-3">
                  <Button variant="outline" size="sm" className="flex-1"
                    onClick={() => handleTagOne(item.id)}>打标</Button>
                  <Button variant="outline" size="sm" className="flex-1 text-destructive border-destructive"
                    onClick={() => handleDelete(item.id)}>删除</Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </div>
  )
}
