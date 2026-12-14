import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "@/App";
import { useStudioStore } from "@/stores/studioStore";

describe("Xerxes Studio shell", () => {
  it("renders navigation shell, simulated badge, stop control, and theme toggle", () => {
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
      <MemoryRouter>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(screen.getByText("XERXES STUDIO")).toBeInTheDocument();
    expect(screen.getByText("SIMULATED TELEMETRY")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /stop/i })).toBeInTheDocument();
    expect(screen.getByText("Unavailable")).toBeInTheDocument();

    const themeBtn = screen.getByRole("button", { name: /toggle color theme/i });
    fireEvent.click(themeBtn);
    expect(useStudioStore.getState().theme).toBe("light");
  });
});
