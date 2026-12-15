import { create } from "zustand";
import type { EventEntry, ImuSample, JointSnapshot, LogEntry, RobotState } from "@/types/telemetry";

export type ThemeMode = "dark" | "light";
export type ConnectionStatus = "connected" | "connecting" | "disconnected";

interface StudioState {
  theme: ThemeMode;
  connectionStatus: ConnectionStatus;
  latencyMs: number | null;
  profile: string;
  backend: string;
  robotState: RobotState;
  armed: boolean;
  simulated: boolean;
  calibrated: boolean;
  telemetrySequence: number;
  joints: JointSnapshot[];
  imu: ImuSample | null;
  selectedJointName: string | null;
  logs: LogEntry[];
  events: EventEntry[];
  toggleTheme: () => void;
  setConnectionStatus: (status: ConnectionStatus) => void;
  setLatencyMs: (latencyMs: number | null) => void;
  setStatusMetadata: (meta: {
    profile: string;
    backend: string;
    robotState: RobotState;
    armed: boolean;
    simulated: boolean;
    calibrated: boolean;
  }) => void;
  applyTelemetry: (frame: {
    sequence: number;
    profile: string;
    backend: string;
    simulated: boolean;
    robot_state: RobotState;
    joints: JointSnapshot[];
    imu: ImuSample;
  }) => void;
  selectJoint: (name: string) => void;
  pushLog: (entry: LogEntry) => void;
  pushEvent: (entry: EventEntry) => void;
}

const MAX_LOGS = 120;
const MAX_EVENTS = 80;

export const useStudioStore = create<StudioState>((set) => ({
  theme: "dark",
  connectionStatus: "connecting",
  latencyMs: null,
  profile: "desktop",
  backend: "lsc24",
  robotState: "OFFLINE",
  armed: false,
  simulated: false,
  calibrated: false,
  telemetrySequence: 0,
  joints: [],
  imu: null,
  selectedJointName: "left_hip_pitch",
  logs: [],
  events: [],

  toggleTheme: () =>
    set((state) => {
      const next: ThemeMode = state.theme === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      return { theme: next };
    }),

  setConnectionStatus: (connectionStatus) => set({ connectionStatus }),
  setLatencyMs: (latencyMs) => set({ latencyMs }),

  setStatusMetadata: (meta) =>
    set({
      profile: meta.profile,
      backend: meta.backend,
      robotState: meta.robotState,
      armed: meta.armed,
      simulated: meta.simulated,
      calibrated: meta.calibrated,
    }),

  applyTelemetry: (frame) =>
    set((state) => ({
      telemetrySequence: frame.sequence,
      profile: frame.profile,
      backend: frame.backend,
      simulated: frame.simulated,
      robotState: frame.robot_state,
      armed: frame.robot_state === "ARMED" || frame.robot_state === "EXECUTING",
      joints: frame.joints,
      imu: frame.imu,
      selectedJointName:
        state.selectedJointName ?? (frame.joints[0] ? frame.joints[0].name : null),
    })),

  selectJoint: (selectedJointName) => set({ selectedJointName }),

  pushLog: (entry) =>
    set((state) => ({
      logs: [...state.logs.slice(-(MAX_LOGS - 1)), entry],
    })),

  pushEvent: (entry) =>
    set((state) => ({
      events: [...state.events.slice(-(MAX_EVENTS - 1)), entry],
    })),
}));
