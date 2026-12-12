import { Suspense } from "react";

import InstrumentDetailClient from "./instrument-detail-client";

export default function InstrumentPage() {
  return (
    <Suspense
      fallback={
        <div className="p-10 text-sm text-slate-400">品种数据加载中…</div>
      }
    >
      <InstrumentDetailClient />
    </Suspense>
  );
}
