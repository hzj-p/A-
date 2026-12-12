"use client";

import { Bell, Plus, Power, Trash2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import AppShell from "@/components/AppShell";
import { apiDelete, apiGet, apiPatch, apiPost } from "@/lib/api";
import { formatTime } from "@/lib/format";
import type { PriceAlertItem } from "@/lib/types";

const CONDITIONS = [
  { value: "price_above", label: "价格 ≥" },
  { value: "price_below", label: "价格 ≤" },
  { value: "pct_chg_above", label: "涨幅 ≥" },
  { value: "pct_chg_below", label: "涨幅 ≤" },
] as const;

type ConditionValue = (typeof CONDITIONS)[number]["value"];

function conditionLabel(value: string): string {
  return CONDITIONS.find((item) => item.value === value)?.label ?? value;
}

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<PriceAlertItem[]>([]);
  const [symbol, setSymbol] = useState("");
  const [condition, setCondition] =
    useState<ConditionValue>("price_above");
  const [threshold, setThreshold] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [permission, setPermission] = useState<string>(
    typeof Notification === "undefined" ? "unsupported" : Notification.permission,
  );
  const initializedRef = useRef(false);
  const seenTriggeredRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    let active = true;
    apiGet<{ items: PriceAlertItem[] }>("/api/alerts")
      .then((data) => {
        if (!active) return;
        for (const item of data.items) {
          if (
            item.triggered_at &&
            !seenTriggeredRef.current.has(item.id)
          ) {
            seenTriggeredRef.current.add(item.id);
            if (
              initializedRef.current &&
              typeof Notification !== "undefined" &&
              Notification.permission === "granted"
            ) {
              new Notification(`提醒触发：${item.name}`, {
                body: `${conditionLabel(item.condition)} ${item.threshold}${
                  item.condition.startsWith("pct") ? "%" : " 元"
                }`,
                tag: `alert-${item.id}`,
              });
            }
          }
        }
        initializedRef.current = true;
        setAlerts(data.items);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "提醒加载失败");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [reloadKey]);

  useEffect(() => {
    const timer = window.setInterval(
      () => setReloadKey((value) => value + 1),
      30_000,
    );
    return () => window.clearInterval(timer);
  }, []);

  async function enableNotifications() {
    if (typeof Notification === "undefined") {
      setMessage("当前浏览器不支持通知");
      return;
    }
    const result = await Notification.requestPermission();
    setPermission(result);
    if (result === "granted") {
      setMessage("浏览器通知已开启");
    }
  }

  async function createAlert(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (!symbol.trim() || !threshold.trim()) return;
    try {
      await apiPost("/api/alerts", {
        symbol: symbol.trim().toUpperCase(),
        condition,
        threshold: Number(threshold),
      });
      setSymbol("");
      setThreshold("");
      setMessage("提醒已添加");
      setReloadKey((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "添加提醒失败");
    }
  }

  async function toggleAlert(item: PriceAlertItem) {
    setError(null);
    try {
      await apiPatch(`/api/alerts/${item.id}`, {
        enabled: !item.enabled,
      });
      setReloadKey((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "更新提醒失败");
    }
  }

  async function removeAlert(item: PriceAlertItem) {
    setError(null);
    try {
      await apiDelete(`/api/alerts/${item.id}`);
      setReloadKey((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "删除提醒失败");
    }
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <header className="flex items-start gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-amber-400 to-orange-500 text-white shadow-lg shadow-amber-500/20">
            <Bell size={20} />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              行情提醒
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              设置价格或涨跌幅阈值，分钟轮询 worker 会检查并记录触发时间。
            </p>
          </div>
        </header>

        <div className="flex items-center justify-between rounded-2xl border border-slate-200/80 bg-white/80 px-4 py-3 text-xs text-slate-500 shadow-sm">
          <span>
            页面每 30 秒检查一次触发状态；开启浏览器通知后，新触发会弹出提醒。
          </span>
          {permission === "granted" ? (
            <span className="text-emerald-600">通知已开启</span>
          ) : permission === "denied" ? (
            <span className="text-red-500">通知被浏览器拒绝</span>
          ) : (
            <button
              type="button"
              onClick={() => void enableNotifications()}
              className="rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-blue-600 transition hover:bg-blue-100"
            >
              开启浏览器通知
            </button>
          )}
        </div>

        <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-5 shadow-sm backdrop-blur">
          <form
            onSubmit={(event) => void createAlert(event)}
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[1.2fr_1fr_1fr_auto] lg:items-end"
          >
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
              <span className="text-xs font-medium text-slate-500">条件</span>
              <select
                value={condition}
                onChange={(event) =>
                  setCondition(event.target.value as ConditionValue)
                }
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400"
              >
                {CONDITIONS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="text-xs font-medium text-slate-500">阈值</span>
              <input
                value={threshold}
                onChange={(event) => setThreshold(event.target.value)}
                inputMode="decimal"
                placeholder="价格或百分比"
                className="mt-1.5 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
              />
            </label>

            <button
              type="submit"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-lg shadow-blue-600/20 transition hover:brightness-105"
            >
              <Plus size={15} />
              添加提醒
            </button>
          </form>
        </section>

        {error ? (
          <div className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
            {error}
          </div>
        ) : null}
        {message ? (
          <div className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
            {message}
          </div>
        ) : null}

        <section className="space-y-2">
          {loading ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
              加载中…
            </div>
          ) : alerts.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-10 text-center text-sm text-slate-400">
              还没有提醒，先添加一条
            </div>
          ) : (
            alerts.map((item) => {
              const triggered = Boolean(item.triggered_at);
              const status = triggered
                ? "已触发"
                : item.enabled
                  ? "监控中"
                  : "已暂停";
              const statusClass = triggered
                ? "bg-amber-50 text-amber-700"
                : item.enabled
                  ? "bg-emerald-50 text-emerald-700"
                  : "bg-slate-100 text-slate-500";
              return (
                <article
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/80 bg-white/90 px-4 py-3 shadow-sm backdrop-blur"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        href={`/stocks/${item.symbol}`}
                        className="text-sm font-medium text-slate-900 hover:text-blue-600"
                      >
                        {item.name}
                      </Link>
                      <span className="font-mono text-[10px] text-slate-400">
                        {item.symbol}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] ${statusClass}`}
                      >
                        {status}
                      </span>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {conditionLabel(item.condition)} {item.threshold}
                      {item.condition.startsWith("pct") ? "%" : " 元"}
                      {item.last_checked_at
                        ? ` · 最后检查 ${formatTime(item.last_checked_at)}`
                        : ""}
                      {item.triggered_at
                        ? ` · 触发于 ${formatTime(item.triggered_at)}`
                        : ""}
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => void toggleAlert(item)}
                      className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-500 transition hover:border-blue-300 hover:text-blue-600"
                      title={item.enabled ? "暂停" : "启用"}
                    >
                      <Power size={14} />
                    </button>
                    <button
                      type="button"
                      onClick={() => void removeAlert(item)}
                      className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-500 transition hover:border-red-300 hover:text-red-600"
                      title="删除"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </article>
              );
            })
          )}
        </section>
      </div>
    </AppShell>
  );
}
