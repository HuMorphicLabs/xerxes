import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { StudioLayout } from "@/layouts/StudioLayout";
import { OverviewPage } from "@/pages/OverviewPage";
import { PlaceholderPage } from "@/pages/PlaceholderPage";
import { useStudioStore } from "@/stores/studioStore";
import { fetchRuntimeStatus, startTelemetrySockets } from "@/transport/client";

const queryClient = new QueryClient();

function RuntimeConnector() {
  const setStatusMetadata = useStudioStore((s) => s.setStatusMetadata);

  const { data } = useQuery({
    queryKey: ["runtime-status"],
    queryFn: fetchRuntimeStatus,
    refetchInterval: 5000,
    retry: 1,
  });

  useEffect(() => {
    if (data) {
      setStatusMetadata({
        profile: data.profile,
        backend: data.backend,
        robotState: data.robot_state,
        armed: data.armed,
        simulated: data.simulated,
        calibrated: data.calibrated,
      });
    }
  }, [data, setStatusMetadata]);

  useEffect(() => {
    const cleanup = startTelemetrySockets();
    return cleanup;
  }, []);

  return null;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<StudioLayout />}>
        <Route path="/" element={<OverviewPage />} />
        <Route
          path="/joints"
          element={
            <PlaceholderPage
              title="Joint Control"
              phase="Phase 2"
              description="Individual 22-DOF joint target sliders, limit enforcement, and commanded vs feedback overlays."
            />
          }
        />
        <Route
          path="/motion"
          element={
            <PlaceholderPage
              title="Motion Studio"
              phase="Phase 2"
              description="Keyframe timeline editor, pose library, and Webots/hardware trajectory preview."
            />
          }
        />
        <Route
          path="/locomotion"
          element={
            <PlaceholderPage
              title="Locomotion & Balance"
              phase="Future Phase"
              description="Bipedal gait parameter tuning, IMU feedback plots, and 100–200 Hz balance supervisor."
            />
          }
        />
        <Route
          path="/calibration"
          element={
            <PlaceholderPage
              title="Servo Calibration"
              phase="Hardware Phase"
              description="Guided LSC-24CH neutral pulse, direction, and mechanical limit verification workflow."
            />
          }
        />
        <Route
          path="/sensors"
          element={
            <PlaceholderPage
              title="Sensors & IMU"
              phase="Hardware Phase"
              description="ICM-20948 9-axis IMU telemetry, ADC joint feedback channels, and health checks."
            />
          }
        />
        <Route
          path="/simulation"
          element={
            <PlaceholderPage
              title="Webots Simulation"
              phase="Phase 2"
              description="Webots world launcher, sim-to-real sync status, and physics step monitoring."
            />
          }
        />
        <Route
          path="/perception"
          element={
            <PlaceholderPage
              title="Perception"
              phase="Future Phase"
              description="Camera streams and ONNX Runtime computer vision pipeline telemetry."
            />
          }
        />
        <Route
          path="/intelligence"
          element={
            <PlaceholderPage
              title="Intelligence"
              phase="Future Phase"
              description="Autonomous behavior tree state, task planner, and voice/vision context."
            />
          }
        />
        <Route
          path="/diagnostics"
          element={
            <PlaceholderPage
              title="Diagnostics"
              phase="Phase 2"
              description="CPU/memory load, loop jitter, serial latency, and HAL capability audit."
            />
          }
        />
        <Route
          path="/terminal"
          element={
            <PlaceholderPage
              title="Operator Terminal"
              phase="Phase 2"
              description="Integrated xterm.js runtime shell and structured diagnostic command runner."
            />
          }
        />
        <Route
          path="/settings"
          element={
            <PlaceholderPage
              title="Studio Settings"
              phase="Phase 2"
              description="Backend URL configuration, MessagePack binary toggle, and operator preferences."
            />
          }
        />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <RuntimeConnector />
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
