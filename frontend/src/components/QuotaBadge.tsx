"use client";

import { LogOut, Zap } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { apiGet, apiPost } from "@/lib/api";
import type { MeResponse } from "@/lib/types";

export default function QuotaBadge() {
  const router = useRouter();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    const load = () => {
      apiGet<MeResponse>("/api/auth/me")
        .then((data) => {
          if (active) {
            setMe(data);
            setLoading(false);
          }
        })
        .catch(() => {
          if (active) {
            setMe(null);
            setLoading(false);
          }
        });
    };

    const timer = window.setTimeout(load, 0);
    const refresh = () => load();
    window.addEventListener("quota:refresh", refresh);
    return () => {
      active = false;
      window.clearTimeout(timer);
      window.removeEventListener("quota:refresh", refresh);
    };
  }, []);

  async function logout() {
    await apiPost("/api/auth/logout");
    setMe(null);
    router.push("/login");
  }

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-3 text-xs text-slate-400">
        额度加载中…
      </div>
    );
  }

  if (!me) {
    return (
      <Link
        href="/login"
        className="flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-3 py-2.5 text-sm font-medium text-white shadow-lg shadow-blue-600/20 transition hover:brightness-105"
      >
        <Zap size={15} />
        登录使用 AI 对话
      </Link>
    );
  }

  const { usage } = me;
  const percent =
    usage.plan.daily_credits > 0
      ? Math.max(
          0,
          Math.min(
            100,
            Math.round(
              (usage.daily_remaining / usage.plan.daily_credits) * 100,
            ),
          ),
        )
      : 0;

  return (
    <div className="rounded-2xl bg-gradient-to-br from-slate-900 to-slate-800 p-3.5 text-white shadow-lg shadow-slate-900/10">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-white/10 text-blue-200">
            <Zap size={14} />
          </span>
          <div>
            <div className="text-[11px] text-slate-400">当前账户</div>
            <div className="text-xs font-medium">{me.phone}</div>
          </div>
        </div>
        <button
          type="button"
          onClick={logout}
          className="rounded-lg p-1.5 text-slate-400 transition hover:bg-white/10 hover:text-white"
          title="退出登录"
        >
          <LogOut size={14} />
        </button>
      </div>

      <div className="mt-3 flex items-end justify-between text-xs">
        <span className="text-slate-300">今日剩余</span>
        <span className="text-lg font-semibold tabular-nums">
          {usage.daily_remaining}
          <span className="ml-1 text-[10px] font-normal text-slate-400">
            / {usage.plan.daily_credits} 积分
          </span>
        </span>
      </div>
      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-white/10">
        <div
          className="h-full rounded-full bg-gradient-to-r from-blue-400 to-cyan-300"
          style={{ width: `${percent}%` }}
        />
      </div>
      <div className="mt-2 text-[10px] text-slate-400">
        本月剩余 {usage.monthly_remaining ?? "不限"} · {usage.plan.name}
      </div>
    </div>
  );
}
