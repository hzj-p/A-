"use client";

import { Star } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import StockTable from "@/components/StockTable";
import { apiDelete, apiGet, apiPost, ApiError } from "@/lib/api";
import { formatPct, formatPrice, pctColor } from "@/lib/format";
import type { StockRow } from "@/lib/types";

interface WatchItem {
  symbol: string;
  name: string;
  latest_price: number | null;
  pct_chg: number | null;
  trade_date: string | null;
}

interface Watchlist {
  id: string;
  name: string;
  items: WatchItem[];
}

interface SavedQuery {
  id: string;
  name: string;
  dsl: Record<string, unknown>;
  created_at: string;
  last_run_at: string | null;
}

interface RunResult {
  name: string;
  total: number;
  rows: StockRow[];
}

export default function WatchlistPage() {
  const [watchlists, setWatchlists] = useState<Watchlist[]>([]);
  const [savedQueries, setSavedQueries] = useState<SavedQuery[]>([]);
  const [symbolInput, setSymbolInput] = useState("");
  const [needLogin, setNeedLogin] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<RunResult | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiGet<{ items: Watchlist[] }>("/api/watchlists"),
      apiGet<{ items: SavedQuery[] }>("/api/saved-queries"),
    ])
      .then(([watch, saved]) => {
        if (!active) return;
        setWatchlists(watch.items);
        setSavedQueries(saved.items);
        setNeedLogin(false);
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setNeedLogin(true);
        } else {
          setError(err instanceof Error ? err.message : "加载失败");
        }
      });
    return () => {
      active = false;
    };
  }, [reloadKey]);

  function refresh() {
    setReloadKey((value) => value + 1);
  }

  async function addItem() {
    const watchlist = watchlists[0];
    const symbol = symbolInput.trim().toUpperCase();
    if (!watchlist || !symbol) return;
    setError(null);
    setMessage(null);
    try {
      await apiPost(`/api/watchlists/${watchlist.id}/items`, { symbol });
      setSymbolInput("");
      setMessage(`已添加 ${symbol}`);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "添加失败");
    }
  }

  async function removeItem(watchlistId: string, symbol: string) {
    setError(null);
    try {
      await apiDelete(`/api/watchlists/${watchlistId}/items/${symbol}`);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "移除失败");
    }
  }

  async function runQuery(item: SavedQuery) {
    setError(null);
    setMessage(null);
    try {
      const result = await apiPost<{
        name: string;
        total: number;
        rows: StockRow[];
      }>(`/api/saved-queries/${item.id}/run`, { page: 1, page_size: 20 });
      setRunResult({
        name: result.name,
        total: result.total,
        rows: result.rows,
      });
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "重跑失败");
    }
  }

  async function deleteQuery(item: SavedQuery) {
    setError(null);
    try {
      await apiDelete(`/api/saved-queries/${item.id}`);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "删除失败");
    }
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="flex items-start gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-amber-400 to-orange-500 text-white shadow-lg shadow-amber-500/20">
            <Star size={20} />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              自选与保存问句
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              自选股按用户隔离；保存问句可重跑最新快照。
            </p>
          </div>
        </header>

        {needLogin ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
            <p className="text-sm text-slate-500">登录后才能使用自选和保存问句。</p>
            <Link
              href="/login"
              className="mt-4 inline-block rounded-lg bg-slate-900 px-4 py-2 text-sm text-white"
            >
              去登录
            </Link>
          </div>
        ) : null}

        {error ? (
          <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}
        {message ? (
          <div className="rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
            {message}
          </div>
        ) : null}

        {!needLogin ? (
          <>
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">自选股</h2>
                <span className="text-xs text-slate-400">
                  {watchlists[0]?.items.length ?? 0} 只
                </span>
              </div>

              <div className="flex flex-wrap gap-2">
                <input
                  value={symbolInput}
                  onChange={(event) => setSymbolInput(event.target.value)}
                  placeholder="输入代码，如 600519.SH"
                  className="w-56 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
                />
                <button
                  type="button"
                  onClick={() => void addItem()}
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm text-white"
                >
                  添加
                </button>
              </div>

              <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/90 shadow-sm backdrop-blur">
                <table className="min-w-full text-sm">
                  <thead className="bg-slate-50/80 text-left text-[11px] tracking-wide text-slate-500">
                    <tr>
                      <th className="px-4 py-3 font-medium">代码</th>
                      <th className="px-4 py-3 font-medium">名称</th>
                      <th className="px-4 py-3 text-right font-medium">最新价</th>
                      <th className="px-4 py-3 text-right font-medium">涨跌幅</th>
                      <th className="px-4 py-3 font-medium">操作</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(watchlists[0]?.items ?? []).map((item) => (
                      <tr key={item.symbol} className="hover:bg-slate-50">
                        <td className="px-4 py-3 font-mono text-xs text-slate-500">
                          {item.symbol}
                        </td>
                        <td className="px-4 py-3">
                          <Link
                            href={`/stocks/${item.symbol}`}
                            className="font-medium text-slate-900 hover:text-blue-600"
                          >
                            {item.name}
                          </Link>
                        </td>
                        <td className="px-4 py-3 text-right tabular-nums">
                          {formatPrice(item.latest_price)}
                        </td>
                        <td
                          className={`px-4 py-3 text-right tabular-nums ${pctColor(item.pct_chg)}`}
                        >
                          {formatPct(item.pct_chg)}
                        </td>
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() =>
                              watchlists[0] &&
                              void removeItem(watchlists[0].id, item.symbol)
                            }
                            className="text-xs text-slate-400 hover:text-red-600"
                          >
                            移除
                          </button>
                        </td>
                      </tr>
                    ))}
                    {(watchlists[0]?.items.length ?? 0) === 0 ? (
                      <tr>
                        <td colSpan={5} className="px-4 py-8 text-center text-slate-400">
                          还没有自选股
                        </td>
                      </tr>
                    ) : null}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">保存问句</h2>
                <span className="text-xs text-slate-400">{savedQueries.length} 条</span>
              </div>

              <div className="space-y-2">
                {savedQueries.map((item) => (
                  <div
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm backdrop-blur transition hover:shadow-md"
                  >
                    <div>
                      <div className="text-sm font-medium text-slate-900">
                        {item.name}
                      </div>
                      <div className="mt-0.5 text-xs text-slate-400">
                        最近重跑：{item.last_run_at ?? "未重跑"}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => void runQuery(item)}
                        className="rounded-md bg-slate-900 px-3 py-1.5 text-xs text-white"
                      >
                        重跑
                      </button>
                      <button
                        type="button"
                        onClick={() => void deleteQuery(item)}
                        className="rounded-md border border-slate-200 px-3 py-1.5 text-xs text-slate-500 hover:text-red-600"
                      >
                        删除
                      </button>
                    </div>
                  </div>
                ))}
                {savedQueries.length === 0 ? (
                  <div className="rounded-lg border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-400">
                    还没有保存问句，可以在选股页保存当前条件。
                  </div>
                ) : null}
              </div>
            </section>

            {runResult ? (
              <section className="space-y-2">
                <div className="text-sm text-slate-600">
                  {runResult.name}：命中 {runResult.total} 只
                </div>
                <StockTable rows={runResult.rows} />
              </section>
            ) : null}
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
