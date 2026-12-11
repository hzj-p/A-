"use client";

import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  FileText,
  Search,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import { apiGet } from "@/lib/api";
import { formatTime } from "@/lib/format";

interface AnnouncementItem {
  id: string;
  symbol: string;
  name: string;
  title: string;
  announce_time: string;
  source: string;
  source_url: string;
  category: string | null;
}

interface SearchResponse {
  total: number;
  page: number;
  page_size: number;
  items: AnnouncementItem[];
}

const PAGE_SIZE = 20;

export default function AnnouncementsPage() {
  const [q, setQ] = useState("");
  const [symbol, setSymbol] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [items, setItems] = useState<AnnouncementItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  function buildQuery(targetPage: number): string {
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (symbol.trim()) params.set("symbol", symbol.trim().toUpperCase());
    if (start) params.set("start", start);
    if (end) params.set("end", end);
    params.set("page", String(targetPage));
    params.set("page_size", String(PAGE_SIZE));
    return params.toString();
  }

  function apply(data: SearchResponse, targetPage: number) {
    setItems(data.items);
    setTotal(data.total);
    setPage(targetPage);
  }

  async function search(targetPage = 1) {
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<SearchResponse>(
        `/api/announcements/search?${buildQuery(targetPage)}`,
      );
      apply(data, targetPage);
    } catch (err) {
      setError(err instanceof Error ? err.message : "公告搜索失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    apiGet<SearchResponse>("/api/announcements/search?page=1&page_size=20")
      .then((data) => {
        if (active) {
          setItems(data.items);
          setTotal(data.total);
          setPage(1);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "公告加载失败");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="flex items-start gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-sky-500 to-cyan-600 text-white shadow-lg shadow-cyan-600/20">
            <FileText size={20} />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              公告搜索
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              按关键词、证券代码或日期范围检索公告，点击原文跳转巨潮。
            </p>
          </div>
        </header>

        <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void search(1);
            }}
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[1.5fr_1fr_1fr_1fr_auto] lg:items-end"
          >
            <label className="block">
              <span className="text-xs font-medium text-slate-500">关键词</span>
              <input
                value={q}
                onChange={(event) => setQ(event.target.value)}
                placeholder="回购、减持、业绩预告…"
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-500">证券代码</span>
              <input
                value={symbol}
                onChange={(event) => setSymbol(event.target.value)}
                placeholder="600519.SH"
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-500">开始日期</span>
              <input
                type="date"
                value={start}
                onChange={(event) => setStart(event.target.value)}
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-500">结束日期</span>
              <input
                type="date"
                value={end}
                onChange={(event) => setEnd(event.target.value)}
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              />
            </label>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-lg shadow-blue-600/20 transition hover:brightness-105 disabled:opacity-50"
            >
              <Search size={15} />
              {loading ? "搜索中…" : "搜索"}
            </button>
          </form>
        </section>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        <section className="space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>共 {total} 条</span>
            <div className="flex items-center gap-2">
              <span>
                第 {page} / {totalPages} 页
              </span>
              <button
                type="button"
                onClick={() => void search(page - 1)}
                disabled={page <= 1 || loading}
                className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 disabled:opacity-30"
              >
                <ChevronLeft size={14} />
              </button>
              <button
                type="button"
                onClick={() => void search(page + 1)}
                disabled={page >= totalPages || loading}
                className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 disabled:opacity-30"
              >
                <ChevronRight size={14} />
              </button>
            </div>
          </div>

          {loading ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
              加载中…
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
              没有找到相关公告
            </div>
          ) : (
            <div className="space-y-2">
              {items.map((item) => (
                <article
                  key={item.id}
                  className="rounded-2xl border border-slate-200/80 bg-white/90 p-4 shadow-sm backdrop-blur transition hover:shadow-md"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h2 className="text-sm font-medium leading-6 text-slate-900">
                        {item.title}
                      </h2>
                      <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                        <Link
                          href={`/stocks/${item.symbol}`}
                          className="font-mono text-blue-600 hover:underline"
                        >
                          {item.symbol}
                        </Link>
                        <span>{item.name}</span>
                        <span>{formatTime(item.announce_time)}</span>
                        <span className="rounded-full bg-slate-50 px-2 py-0.5">
                          {item.source}
                        </span>
                      </div>
                    </div>
                    <a
                      href={item.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-500 transition hover:border-blue-300 hover:text-blue-600"
                    >
                      原文
                      <ExternalLink size={12} />
                    </a>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
