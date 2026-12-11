import {
  ArrowRight,
  LayoutDashboard,
  LineChart,
  MessageSquare,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";
import Link from "next/link";

const cards = [
  {
    href: "/dashboard",
    title: "今日看板",
    description: "指数、涨跌分布、领涨股和最新公告一屏掌握，盘中数据持续刷新。",
    icon: LayoutDashboard,
    accent: "from-slate-800 to-slate-950",
  },
  {
    href: "/chat",
    title: "AI 对话",
    description: "用自然语言查行情、筛股票、看榜单；回答流式输出，结果可点进 K 线。",
    icon: MessageSquare,
    accent: "from-blue-600 to-indigo-600",
  },
  {
    href: "/screener",
    title: "条件选股",
    description: "按估值、财务、行情条件筛选，支持排序、分页和保存问句。",
    icon: SlidersHorizontal,
    accent: "from-cyan-500 to-blue-600",
  },
  {
    href: "/market",
    title: "市场与榜单",
    description: "指数、涨跌家数、涨幅/成交额/换手率榜，日终与盘中口径可切换。",
    icon: LineChart,
    accent: "from-violet-500 to-indigo-600",
  },
];

export default function Home() {
  return (
    <main className="relative min-h-screen overflow-hidden">
      <div className="pointer-events-none absolute -left-32 top-10 h-80 w-80 rounded-full bg-blue-400/20 blur-3xl" />
      <div className="pointer-events-none absolute -right-20 bottom-0 h-96 w-96 rounded-full bg-indigo-400/20 blur-3xl" />

      <div className="relative mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-6 py-16">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-blue-200/70 bg-white/70 px-3 py-1.5 text-xs font-medium text-blue-700 shadow-sm backdrop-blur">
            <Sparkles size={14} />
            DeepSeek 驱动 · PostgreSQL 行情快照
          </div>
          <h1 className="mt-5 text-5xl font-semibold leading-[1.1] tracking-tight text-slate-900">
            A 股研究助手
          </h1>
          <p className="mt-5 max-w-xl text-lg leading-8 text-slate-600">
            用自然语言查行情、筛股票，再从结果进入个股页核对 K 线、财务和公告。
            当前已接入全市场快照、分钟 K 线和巨潮公告。
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-3 text-sm font-medium text-white shadow-lg shadow-blue-600/20 transition hover:brightness-105"
            >
              进入看板
              <ArrowRight size={16} />
            </Link>
            <Link
              href="/chat"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white/80 px-5 py-3 text-sm font-medium text-slate-700 shadow-sm backdrop-blur transition hover:bg-white"
            >
              开始对话
            </Link>
          </div>
        </div>

        <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {cards.map((card) => {
            const Icon = card.icon;
            return (
              <Link
                key={card.href}
                href={card.href}
                className="group rounded-2xl border border-slate-200/80 bg-white/80 p-5 shadow-sm backdrop-blur transition-all hover:-translate-y-0.5 hover:shadow-xl hover:shadow-slate-900/5"
              >
                <span
                  className={`flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br ${card.accent} text-white shadow-md`}
                >
                  <Icon size={18} />
                </span>
                <h2 className="mt-4 flex items-center gap-1 text-base font-semibold text-slate-900">
                  {card.title}
                  <ArrowRight
                    size={14}
                    className="opacity-0 transition group-hover:translate-x-0.5 group-hover:opacity-100"
                  />
                </h2>
                <p className="mt-2 text-sm leading-6 text-slate-500">
                  {card.description}
                </p>
              </Link>
            );
          })}
        </div>

        <p className="mt-10 text-xs text-slate-400">
          开发登录：任意 11 位手机号 + 验证码 123456
        </p>
      </div>
    </main>
  );
}
