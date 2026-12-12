"use client";

import { Activity, Database, Table2 } from "lucide-react";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import StockTable from "@/components/StockTable";
import { apiGet } from "@/lib/api";
import type { RankingResponse } from "@/lib/types";

interface DataStatus {
  database: string;
  database_url: string;
  tables: Record<string, number>;
  sources: string[];
  latest_quote_date: string | null;
  latest_snapshot_date: string | null;
  latest_intraday_date: string | null;
}

interface DataHealth {
  status: "ok" | "warning" | "error";
  generated_at: string;
  datasets: Array<{
    key: string;
    label: string;
    latest: string | null;
    age_days: number | null;
    threshold_days: number;
    rows: number;
    status: "ok" | "warning" | "error";
    core: boolean;
  }>;
  coverage: {
    trade_date: string;
    total: number;
    missing: Record<string, number>;
  } | null;
  jobs: Array<{
    id: string;
    dataset: string;
    status: string;
    rows: number;
    error: string | null;
    started_at: string | null;
    finished_at: string | null;
  }>;
}

const TABLE_LABELS: Record<string, string> = {
  securities: "证券主表",
  daily_quotes: "日线行情",
  daily_basic: "每日估值",
  financial_reports: "财务报告",
  announcements: "公告",
  index_quotes: "指数行情",
  minute_quotes: "分钟 K 线",
  intraday_snapshot: "盘中最新快照",
  stock_daily_snapshot: "日终选股快照",
  margin_details: "融资融券明细",
  northbound_flows: "沪深港通成交",
  northbound_holdings: "北向持股",
  dragon_tiger_details: "龙虎榜",
  block_trades: "大宗交易",
  shareholder_counts: "股东户数",
  dividend_plans: "分红送转",
  unlock_events: "限售解禁",
  pledge_snapshots: "股权质押",
  etf_snapshots: "ETF 行情",
  reit_snapshots: "REITs 行情",
  convertible_bond_snapshots: "可转债",
  industry_fund_flows: "行业资金流",
};

export default function DataPage() {
  const [status, setStatus] = useState<DataStatus | null>(null);
  const [health, setHealth] = useState<DataHealth | null>(null);
  const [ranking, setRanking] = useState<RankingResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<DataStatus>("/api/market/data-status")
      .then(setStatus)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "数据概况加载失败"),
      );
    apiGet<RankingResponse>("/api/market/rankings?limit=10")
      .then(setRanking)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "榜单加载失败"),
      );
    apiGet<DataHealth>("/api/health/data")
      .then(setHealth)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "数据健康检查失败"),
      );
  }, []);

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="flex items-start gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-slate-700 to-slate-900 text-white shadow-lg shadow-slate-900/20">
            <Database size={20} />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              数据
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              查看当前数据库里有哪些表、多少行、最新数据日期。
            </p>
          </div>
        </header>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Table2 size={16} className="text-slate-400" />
              数据库概况
            </h2>
            {status ? (
              <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-500">
                {status.database} · {status.database_url}
              </span>
            ) : null}
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {status
              ? Object.entries(status.tables).map(([table, count]) => (
                  <div
                    key={table}
                    className="group rounded-2xl border border-slate-200/80 bg-gradient-to-br from-white to-slate-50/80 p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
                  >
                    <div className="flex items-center justify-between">
                      <div className="text-xs font-medium text-slate-500">
                        {TABLE_LABELS[table] ?? table}
                      </div>
                      <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                        <Database size={13} />
                      </span>
                    </div>
                    <div className="mt-1 font-mono text-[10px] text-slate-400">
                      {table}
                    </div>
                    <div className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                      {count.toLocaleString("zh-CN")}
                    </div>
                  </div>
                ))
              : null}
          </div>

          {status ? (
            <div className="mt-4 flex flex-wrap gap-3 text-xs text-slate-500">
              <span>数据源：{status.sources.join(" / ") || "—"}</span>
              <span>最新日线：{status.latest_quote_date ?? "—"}</span>
              <span>最新快照：{status.latest_snapshot_date ?? "—"}</span>
              <span>最新盘中：{status.latest_intraday_date ?? "—"}</span>
            </div>
          ) : null}

          <p className="mt-4 rounded-lg bg-slate-50 p-3 text-xs leading-6 text-slate-500">
            数据库：PostgreSQL <code>astock</code>，位于本机 127.0.0.1:5432。
            命令行查看：<code>python -m app.etl.status</code>；
            接口：<code>GET /api/market/data-status</code>。
          </p>
        </section>

        <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Activity size={16} className="text-blue-600" />
              数据健康
            </h2>
            {health ? (
              <span
                className={`rounded-full px-3 py-1 text-xs font-medium ${
                  health.status === "ok"
                    ? "bg-emerald-50 text-emerald-600"
                    : health.status === "warning"
                      ? "bg-amber-50 text-amber-600"
                      : "bg-red-50 text-red-600"
                }`}
              >
                {health.status === "ok"
                  ? "正常"
                  : health.status === "warning"
                    ? "有延迟"
                    : "异常"}
              </span>
            ) : null}
          </div>

          {health ? (
            <>
              {health.coverage ? (
                <p className="mt-3 text-xs text-slate-500">
                  最新快照 {health.coverage.trade_date} ·{" "}
                  {health.coverage.total.toLocaleString("zh-CN")} 只 · 缺失
                  收盘价 {health.coverage.missing.close} · 行业{" "}
                  {health.coverage.missing.industry} · PE{" "}
                  {health.coverage.missing.pe_ttm}
                </p>
              ) : null}
              <div className="mt-4 overflow-x-auto">
                <table className="min-w-full text-xs">
                  <thead className="text-left text-slate-400">
                    <tr>
                      <th className="px-3 py-2 font-medium">数据集</th>
                      <th className="px-3 py-2 text-right font-medium">行数</th>
                      <th className="px-3 py-2 font-medium">最新日期</th>
                      <th className="px-3 py-2 text-right font-medium">延迟</th>
                      <th className="px-3 py-2 text-right font-medium">状态</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {health.datasets.map((item) => (
                      <tr key={item.key}>
                        <td className="px-3 py-2 text-slate-700">
                          {item.label}
                          {item.core ? (
                            <span className="ml-1 text-[10px] text-blue-500">
                              核心
                            </span>
                          ) : null}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-600">
                          {item.rows.toLocaleString("zh-CN")}
                        </td>
                        <td className="px-3 py-2 text-slate-500">
                          {item.latest ?? "—"}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-500">
                          {item.age_days == null ? "—" : `${item.age_days} 天`}
                        </td>
                        <td className="px-3 py-2 text-right">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] ${
                              item.status === "ok"
                                ? "bg-emerald-50 text-emerald-600"
                                : item.status === "warning"
                                  ? "bg-amber-50 text-amber-600"
                                  : "bg-red-50 text-red-600"
                            }`}
                          >
                            {item.status === "ok"
                              ? "正常"
                              : item.status === "warning"
                                ? "延迟"
                                : "异常"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 border-t border-slate-100 pt-3">
                <div className="mb-2 text-xs font-medium text-slate-500">
                  最近任务
                </div>
                <div className="space-y-1 text-xs">
                  {health.jobs.slice(0, 8).map((job) => (
                    <div
                      key={job.id}
                      className="flex items-center justify-between gap-3"
                    >
                      <span className="truncate text-slate-600">
                        {job.dataset}
                      </span>
                      <span
                        className={
                          job.status === "success"
                            ? "text-emerald-600"
                            : job.status === "running"
                              ? "text-blue-500"
                              : "text-red-600"
                        }
                      >
                        {job.status}
                      </span>
                      <span className="w-16 text-right text-slate-400">
                        {job.rows} 行
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <p className="mt-3 text-sm text-slate-400">健康检查加载中…</p>
          )}
        </section>

        <section className="space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">最新涨幅榜</h2>
            <span className="text-xs text-slate-400">
              {ranking ? `${ranking.trade_date} · ${ranking.quote_level}` : ""}
            </span>
          </div>
          {ranking ? (
            <StockTable rows={ranking.rows} />
          ) : (
            <div className="rounded-lg border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-400">
              加载中…
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
