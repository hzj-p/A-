import { Suspense } from "react";

import StockDetailClient from "./stock-detail-client";

export default function StockPage() {
  return (
    <Suspense
      fallback={
        <div className="p-10 text-sm text-slate-400">个股数据加载中…</div>
      }
    >
      <StockDetailClient />
    </Suspense>
  );
}
