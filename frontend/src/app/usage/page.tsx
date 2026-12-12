"use client";

import { Gauge, ReceiptText, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import { apiGet } from "@/lib/api";
import { formatTime } from "@/lib/format";
import type { MeResponse } from "@/lib/types";

interface LedgerItem {
  id: number;
  trace_id: string;
  model: string;
  tokens_in: number;
  tokens_out: number;
  credits: number;
  cost_usd: number;
  status: string;
  created_at: string;
}

export default function UsagePage() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [items, setItems] = useState<LedgerItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiGet<MeResponse>("/api/auth/me")
      .then((data) => active && setMe(data))
      .catch((err) =>
        active
          ? setError(err instanceof Error ? err.message : "用量加载失败")
          : undefined,
      );
    apiGet<{ items: LedgerItem[] }>("/api/usage/ledger?limit=50")
      .then((data) => active && setItems(data.items))
      .catch(() =>
        active ? setItems([]) : undefined,
      );
    return () => {
      active = false;
    };
  }, []);

  const usage = me?.usage;
  const daily = usage?.plan.daily_credits ?? 0;
  const dailyPct = daily
    ? Math.min(100, (usage!.daily_used / daily) * 100)
    : 0;

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="flex items-start gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-500 to-blue-600 text-white shadow-lg shadow-cyan-600/20">
            <ReceiptText size={20} />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              用量与额度
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              查看当前套餐、剩余积分和最近模型调用流水。
            </p>
          </div>
        </header>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        {usage ? (
          <>
            <section className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  当前套餐
                  <ShieldCheck size={15} className="text-emerald-500" />
                </div>
                <div className="mt-2 text-2xl font-semibold text-slate-900">
                  {usage.plan.name}
                </div>
                <div className="mt-1 text-xs text-slate-400">
                  每日 {usage.plan.daily_credits} 积分
                </div>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  今日剩余
                  <Gauge size={15} className="text-blue-500" />
                </div>
                <div className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                  {usage.daily_remaining}
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-blue-500 to-indigo-500"
                    style={{ width: `${dailyPct}%` }}
                  />
                </div>
                <div className="mt-1 text-[11px] text-slate-400">
                  已用 {usage.daily_used} / {usage.plan.daily_credits}
                </div>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm">
                <div className="text-xs text-slate-400">本月剩余</div>
                <div className="mt-2 text-2xl font-semibold tabular-nums text-slate-900">
                  {usage.monthly_remaining ?? "不限"}
                </div>
                <div className="mt-1 text-xs text-slate-400">
                  本月已用 {usage.monthly_used}
                </div>
                <div className="mt-2 text-[11px] text-slate-400">
                  月度重置 {usage.monthly_reset_on}
                </div>
              </div>
            </section>

            <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  最近调用流水
                </h2>
                <span className="text-xs text-slate-400">
                  {items.length} 条 · {me?.phone}
                </span>
              </div>
              <div className="mt-3 overflow-x-auto">
                <table className="min-w-full text-sm">
                  <thead className="text-left text-[11px] text-slate-400">
                    <tr>
                      <th className="px-3 py-2 font-medium">时间</th>
                      <th className="px-3 py-2 font-medium">模型</th>
                      <th className="px-3 py-2 text-right font-medium">输入</th>
                      <th className="px-3 py-2 text-right font-medium">输出</th>
                      <th className="px-3 py-2 text-right font-medium">积分</th>
                      <th className="px-3 py-2 text-right font-medium">成本</th>
                      <th className="px-3 py-2 text-right font-medium">状态</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((item) => (
                      <tr key={item.id} className="hover:bg-slate-50">
                        <td className="whitespace-nowrap px-3 py-2 text-xs text-slate-500">
                          {formatTime(item.created_at)}
                        </td>
                        <td className="px-3 py-2 text-xs text-slate-600">
                          {item.model}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-600">
                          {item.tokens_in}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-600">
                          {item.tokens_out}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-700">
                          {item.credits}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-500">
                          ${item.cost_usd.toFixed(6)}
                        </td>
                        <td className="px-3 py-2 text-right text-xs">
                          <span
                            className={
                              item.status === "success"
                                ? "text-emerald-600"
                                : "text-red-600"
                            }
                          >
                            {item.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {items.length === 0 ? (
                  <p className="py-8 text-center text-sm text-slate-400">
                    还没有调用记录
                  </p>
                ) : null}
              </div>
            </section>
          </>
        ) : (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
            用量加载中…
          </div>
        )}

        <p className="text-right text-xs text-slate-400">
          套餐和额度说明见{" "}
          <Link href="/data" className="text-blue-600 hover:underline">
            数据与用量
          </Link>
        </p>
      </div>
    </AppShell>
  );
}
