import {Cognition} from "@/features/cognition/Cognition";
import {Vision} from "@/pages/Vision";
import {Performance} from "@/pages/Performance";
import {ConnectionPanel} from "@/components/controls/ConnectionPanel";
import {BottomDock} from "@/components/controls/BottomDock";
import { Calibration } from "@/pages/Calibration";
import { Guide } from "@/pages/Guide";
import { MotionPage } from "@/pages/MotionPage";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { StudioLayout } from "@/layouts/StudioLayout";
import { OverviewPage } from "@/pages/OverviewPage";
import { PlaceholderPage } from "@/pages/PlaceholderPage";
import { useStudioStore } from "@/stores/studioStore";
import { fetchRuntimeStatus, startTelemetrySockets } from "@/transport/client";

const queryClient = new QueryClient();

function RuntimeConnector() {
  const backend=useStudioStore(s=>s.backend);
  useEffect(()=>{
    function refresh(){
      void queryClient.invalidateQueries({queryKey:["runtime-status"]});
      void queryClient.invalidateQueries({queryKey:["motion"]});
    }
    refresh();
    window.addEventListener("xerxes-connection",refresh);
    return ()=>window.removeEventListener("xerxes-connection",refresh);
  },[backend]);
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
        <Route path="/dashboard" element={<Navigate replace to="/" />} />
<Route path="/" element={<OverviewPage />} />
        <Route path="/joints" element={<Navigate replace to="/motion" />} />
        <Route path="/guide" element={<Guide />} />
        <Route path="/motion" element={<MotionPage />} />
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
        <Route path="/calibration" element={<Calibration />} />
        <Route path="/sensors" element={<Performance />} />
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
        <Route path="/perception" element={<Navigate replace to="/intelligence"/>}/>
        <Route path="/cognition/:section?" element={<Cognition/>}/>
        <Route path="/intelligence" element={<Vision/>}/>
        <Route path="/diagnostics" element={<BottomDock />} />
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
        <Route path="/connection" element={<ConnectionPanel />} />
        <Route path="/settings" element={<></>} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter basename={location.pathname.startsWith("/operator") ? "/operator" : "/"}>
        <RuntimeConnector />
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
