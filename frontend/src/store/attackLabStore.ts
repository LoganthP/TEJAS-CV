import { create } from 'zustand';


interface AttackLabState {
  isRunnerActive: boolean;
  runnerMode: 'all-remaining' | 'rerun-all' | null;
  setRunnerActive: (active: boolean, mode: 'all-remaining' | 'rerun-all' | null) => void;
}

// Execution is scoped to this page. Only progress may survive navigation.
export const useAttackLabStore = create<AttackLabState>()((set) => ({
  isRunnerActive: false,
  runnerMode: null,
  setRunnerActive: (active, mode) => set({ isRunnerActive: active, runnerMode: mode }),
}));
