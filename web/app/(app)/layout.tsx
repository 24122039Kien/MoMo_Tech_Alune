import type { ReactNode } from "react";

import { NotificationWatcher } from "@/components/NotificationBell";
import { SettingsRuntime } from "@/components/SettingsRuntime";
import { TabBar } from "@/components/TabBar";

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <div className="app-layout flex min-h-0 flex-1 flex-col">
      <SettingsRuntime />
      <NotificationWatcher />
      <main className="min-h-0 flex-1 overflow-y-auto">{children}</main>
      <TabBar />
    </div>
  );
}
