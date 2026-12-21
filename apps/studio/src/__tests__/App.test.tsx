import {QueryClient, QueryClientProvider} from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi, afterEach } from "vitest";
import { AppRoutes } from "@/App";
import { useStudioStore } from "@/stores/studioStore";

describe("Xerxes Studio shell", () => {
  afterEach(() => { vi.unstubAllGlobals() });
  it("renders navigation shell, simulated badge, stop control, and theme toggle", async () => {
    let port: string | null = null;
    vi.stubGlobal("confirm", () => true);
    vi.stubGlobal("fetch", async (url: string, options?: RequestInit) => {
      if (options?.method === "PUT") port = JSON.parse(String(options.body)).port;
      const result = url.endsWith("devices")
        ? {devices:[{kind:"hid",port:"hid:abc",description:"Hiwonder"},{kind:"serial_port",port:"COM17",description:"USB adapter"}]}
        : {backend:port?"lsc24":"mock", physical:!!port, connected:!!port, port};
      return {ok:true, json: async () => result};
    });
    useStudioStore.setState({
      theme: "dark",
      connectionStatus: "connected",
      profile: "mock",
      backend: "mock",
      robotState: "DISARMED",
      simulated: true,
      calibrated: false,
      joints: [
        {
          name: "left_hip_pitch",
          group: "left_leg",
          index: 2,
          axis: "pitch",
          commanded_deg: 0,
          measured_deg: null,
          estimated_deg: 0.4,
          feedback_available: false,
          calibrated: false,
          limits_deg: null,
          servo_channel: null,
          simulated: true,
        },
      ],
    });

    render(
      <QueryClientProvider client={new QueryClient()}><MemoryRouter>
        <AppRoutes />
      </MemoryRouter></QueryClientProvider>,
    );

    expect(screen.getByText("XERXES STUDIO")).toBeInTheDocument();
    expect(screen.getByText("SIMULATED TELEMETRY")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /stop/i })).toBeInTheDocument();
    expect(screen.getByText("Unavailable")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Verified" }));
    expect(screen.getByText("No matching joints")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Pending" }));
    fireEvent.click(screen.getByRole("button", { name: /left hip pitch/i }));
    expect(screen.getByText("Joint Inspector")).toBeInTheDocument();
    await screen.findByText("LSC disconnected");
    fireEvent.click(screen.getByRole("link",{name:"Settings"}));
    expect(screen.queryByLabelText("LSC device")).toBeNull();
    fireEvent.click(screen.getByRole("link",{name:"Connection"}));
    await screen.findByText("Controller disconnected");
    expect(screen.queryByText("Mock")).toBeNull();
    expect(screen.getByLabelText("LSC device")).toHaveValue("hid:abc");
    fireEvent.click(screen.getByText("Connect LSC-24CH"));
    await screen.findByText("LSC-24CH / USB HID / 0483:5750");
    fireEvent.click(screen.getByText("Disconnect"));
    await screen.findByText("Controller disconnected");
    fireEvent.change(screen.getByLabelText("LSC device"), {target:{value:"COM17"}});
    fireEvent.click(screen.getByText("Connect LSC-24CH"));
    await screen.findByText("LSC-24CH / COM17 / 9600 baud");
    fireEvent.click(screen.getByText("Disconnect"));
    await screen.findByText("Controller disconnected");
    const themeBtn = screen.getByRole("button", { name: /toggle color theme/i });
    fireEvent.click(themeBtn);
    expect(useStudioStore.getState().theme).toBe("light");
  });
});
