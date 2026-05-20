"use client";
import { useAppStore } from "@/store/appStore";
import { ExplorePanel } from "./ExplorePanel";
import { RoutingPanel } from "./RoutingPanel";

export function Sidebar({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  const { isRoutingMode } = useAppStore();

  return (
    <aside className={`
      fixed inset-y-0 left-0 z-40 flex flex-col w-72 border-r border-border bg-background flex-shrink-0
      transform transition-transform duration-200 ease-in-out
      md:relative md:inset-y-auto md:left-auto md:z-auto md:translate-x-0
      ${isOpen ? "translate-x-0" : "-translate-x-full"}
    `}>
      <div className="flex items-center justify-between px-3 py-2 border-b border-border md:hidden">
        <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">Menu</span>
        <button
          onClick={onClose}
          className="p-1 rounded-md text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
          aria-label="Close menu"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="18" y1="6" x2="6" y2="18"/>
            <line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>

      <div className="flex-1 flex flex-col overflow-hidden">
        {isRoutingMode ? <RoutingPanel /> : <ExplorePanel />}
      </div>

      {isRoutingMode && (
        <div className="p-3 border-t border-border bg-muted/30">
          <button
            onClick={() => useAppStore.getState().setRouteData(null)}
            className="w-full text-[10px] font-bold uppercase text-muted-foreground hover:text-red-500 transition-colors"
          >
            Resetta Percorso
          </button>
        </div>
      )}
    </aside>
  );
}
