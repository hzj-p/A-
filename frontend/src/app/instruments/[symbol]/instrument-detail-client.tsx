"use client";

import { ArrowLeft, ArrowUpRight } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import AppShell from "@/components/AppShell";
import KLineChart from "@/components/KLineChart";
import { apiGet } from "@/lib/api";
import {
  formatMoney,
  formatPct,
  formatPrice,
  pctColor,
} from "@/lib/format";
import type { InstrumentDetail, KlineResponse } from "@/lib/types";

const KIND_LABEL: Record<string, string> = {
  etf: "ETF",
  reit: "公募 REITs",
  bond: "可转债",
};

export default function InstrumentDetailClient() {
  const params = useParams<{ symbol: string }>();
  const symbol = decodeURIComponent(String(params.symbol));
  const [item, setItem] = useState<InstrumentDetail | null>(null);
  const [kline, setKline] = useState<KlineResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiGet<InstrumentDetail>(
      `/api/instruments/${encodeURIComponent(symbol)}`,
    )
      .then((data) => active && setItem(data))
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "品种加载失败");
        }
      });
    apiGet<KlineResponse>(
      `/api/instruments/${encodeURIComponent(symbol)}/kline?days=120`,
    )
      .then((data) => active && setKline(data))
      .catch(() => active && setKline(null));
    return () => {
      active = false;
    };
  }, [symbol]);

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl space-y-5">
        <Link
          href="/instruments"
          className="inline-flex items-center gap-1.5 text-sm text-slate-400 transition hover:text-slate-700"
        >
          <ArrowLeft size={14} />
          返回交易品种
        </Link>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}

        {item ? (
          <>
            <section className="rounded-3xl bg-gradient-to-br from-slate-900 to-blue-950 p-6 text-white shadow-xl shadow-slate-900/15">
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                  <div className="font-mono text-xs text-slate-400">
                    {item.symbol} · {KIND_LABEL[item.kind] ?? item.kind}
                  </div>
                  <h1 className="mt-1 text-3xl font-semibold tracking-tight">
                    {item.name}
                  </h1>
                  <div className="mt-2 text-xs text-slate-400">
                    数据日 {item.trade_date}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-4xl font-semibold tabular-nums">
                    {formatPrice(item.price)}
                  </div>
                  <div
                    className={`mt-1 text-sm font-medium tabular-nums ${pctColor(
                      item.pct_chg,
                    )}`}
                  >
                    {formatPct(item.pct_chg)}
                  </div>
                  <div className="mt-1 text-xs text-slate-400">
                    成交额 {formatMoney(item.amount)}
                  </div>
                </div>
              </div>
            </section>

            <section className="grid gap-3 sm:grid-cols-3">
              {item.kind === "etf" ? (
                <>
                  <Metric label="基金类型" value={item.fund_type ?? "—"} />
                  <Metric label="换手率" value={fmtPct(item.turnover_rate)} />
                  <Metric label="基金规模" value={formatMoney(item.total_mv)} />
                </>
              ) : null}
              {item.kind === "reit" ? (
                <>
                  <Metric label="资产类型" value={item.asset_type ?? "—"} />
                  <Metric label="交易所" value={item.exchange ?? "—"} />
                  <Metric
                    label="基金规模"
                    value={
                      item.fund_scale == null
                        ? "—"
                        : `${(item.fund_scale / 100000000).toFixed(2)}亿份`
                    }
                  />
                </>
              ) : null}
              {item.kind === "bond" ? (
                <>
                  <Metric
                    label="转股溢价"
                    value={fmtPct(item.conversion_premium_ratio)}
                  />
                  <Metric
                    label="转股价"
                    value={formatPrice(item.conversion_price)}
                  />
                  <Metric label="评级" value={item.rating ?? "—"} />
                  <Metric
                    label="发行规模"
                    value={formatMoney(item.issue_scale)}
                  />
                  <Metric label="到期日" value={item.expire_date ?? "—"} />
                  <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm">
                    <div className="text-xs text-slate-400">正股</div>
                    <div className="mt-1">
                      {item.underlying_symbol ? (
                        <Link
                          href={`/stocks/${item.underlying_symbol}`}
                          className="inline-flex items-center gap-1 text-sm font-medium text-blue-600 hover:underline"
                        >
                          {item.underlying_name ?? item.underlying_symbol}
                          <ArrowUpRight size={12} />
                        </Link>
                      ) : (
                        <span className="text-sm text-slate-500">—</span>
                      )}
                    </div>
                  </div>
                </>
              ) : null}
            </section>

            <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  日 K 线
                </h2>
                <span className="text-xs text-slate-400">
                  {kline?.bars.length ?? 0} 根 · {kline?.source ?? "—"}
                </span>
              </div>
              <div className="mt-3">
                {kline?.bars.length ? (
                  <KLineChart bars={kline.bars} height={360} period="1d" />
                ) : (
                  <div className="flex h-80 items-center justify-center text-sm text-slate-400">
                    K 线加载中…
                  </div>
                )}
              </div>
            </section>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}

function fmtPct(value: number | null | undefined) {
  return value == null ? "—" : `${value.toFixed(2)}%`;
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm">
      <div className="text-xs text-slate-400">{label}</div>
      <div className="mt-1 text-lg font-semibold text-slate-900">{value}</div>
    </div>
  );
}
