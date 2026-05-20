"use client";
import { useEffect, useState } from "react";
import { useAppStore } from "@/store/appStore";
import { MapView } from "./Map/MapView";
import { Sidebar } from "./Sidebar/Sidebar";
import { DetailPanel } from "./DetailPanel/DetailPanel";
import { Header } from "./Header";
import { MobileRoutingHUD } from "./MobileRoutingHUD";

export function AppShell() {
  const { fetchActivities, activeKind, isRoutingMode } = useAppStore();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    fetchActivities(activeKind);
  }, [activeKind]); // eslint-disable-line react-hooks/exhaustive-deps

  // Close sidebar when routing mode is deactivated
  useEffect(() => {
    if (!isRoutingMode) setSidebarOpen(false);
  }, [isRoutingMode]);

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-background text-foreground">
      <Header onToggleSidebar={() => setSidebarOpen((o) => !o)} />
      <div className="flex flex-1 overflow-hidden">
        {sidebarOpen && (
          <div
            className="fixed inset-0 z-30 bg-black/40 md:hidden"
            onClick={() => setSidebarOpen(false)}
          />
        )}
        <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />
        <main className="flex-1 relative overflow-hidden">
          <MapView />
        </main>
        <DetailPanel />
      </div>

      {/* Mobile-only routing HUD — visible when sidebar is closed in routing mode */}
      {isRoutingMode && !sidebarOpen && <MobileRoutingHUD />}
    </div>
  );
}
