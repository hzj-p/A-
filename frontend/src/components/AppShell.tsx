"use client";

import {
  ArrowLeftRight,
  Bell,
  Boxes,
  Database,
  FileText,
  Flame,
  Layers,
  LayoutDashboard,
  LineChart,
  MessageSquare,
  ReceiptText,
  SlidersHorizontal,
  Sparkles,
  Star,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import QuotaBadge from "./QuotaBadge";

const NAV = [
  { href: "/dashboard", label: "看板", icon: LayoutDashboard },
  { href: "/chat", label: "AI 对话", icon: MessageSquare },
  { href: "/screener", label: "选股", icon: SlidersHorizontal },
  { href: "/market", label: "市场", icon: LineChart },
  { href: "/sectors", label: "板块", icon: Layers },
  { href: "/instruments", label: "品种", icon: Boxes },
  { href: "/compare", label: "对比", icon: ArrowLeftRight },
  { href: "/announcements", label: "公告", icon: FileText },
  { href: "/events", label: "事件", icon: Flame },
  { href: "/alerts", label: "提醒", icon: Bell },
  { href: "/data", label: "数据", icon: Database },
  { href: "/usage", label: "用量", icon: ReceiptText },
  { href: "/watchlist", label: "自选", icon: Star },
];

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-white/70 bg-white/75 backdrop-blur-xl">
        <Link href="/" className="flex items-center gap-3 px-5 py-6">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-600 text-white shadow-lg shadow-blue-600/25">
            <Sparkles size={20} />
          </span>
          <span>
            <span className="block text-base font-semibold tracking-tight text-slate-900">
              A股研究助手
            </span>
            <span className="mt-0.5 block text-[11px] text-slate-400">
              查行情 · 筛股票 · 看来源
            </span>
          </span>
        </Link>

        <nav className="flex-1 space-y-1 px-3 py-2">
          <p className="px-3 pb-2 text-[10px] font-medium uppercase tracking-[0.18em] text-slate-400">
            工作台
          </p>
          {NAV.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-all ${
                  active
                    ? "bg-gradient-to-r from-slate-900 to-slate-800 text-white shadow-md shadow-slate-900/10"
                    : "text-slate-600 hover:bg-white hover:text-slate-900 hover:shadow-sm"
                }`}
              >
                <Icon
                  size={17}
                  className={active ? "text-white" : "text-slate-400 group-hover:text-blue-600"}
                />
                <span className="font-medium">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-200/70 p-3">
          <QuotaBadge />
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-5 py-6 lg:px-10 lg:py-8">
        {children}
      </main>
    </div>
  );
}
