import { Calibration } from "@/pages/Calibration";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MotionPage } from "@/pages/MotionPage";
import { absolute, documentSchema, type Catalog } from "@/pages/motion";

const data: Catalog = {
  simulated: true,
  channels: { left_shoulder_pitch: null },
  entries: {
    left_shoulder_pitch: {
      official_id: "L_SHO_PIT",
      angles_deg: [45, 135, 225],
      directions: ["FW", "DW", "BW"],
      channel: null,
      mix: null,
      verified: false,
      min_pulse_us: null,
      neutral_pulse_us: null,
      max_pulse_us: null,
    },
  },
};

describe("Motion Studio", () => {
  it("edits a relative pose, saves a timeline and validates its JSON", () => {
    const client = new QueryClient({
      defaultOptions: { queries: { staleTime: Infinity } },
    });
    client.setQueryData(["motion"], data);
    render(
      <QueryClientProvider client={client}>
        <MotionPage />
      </QueryClientProvider>,
    );
    const slider = screen.getByLabelText("Joint angle");
    expect(slider).toHaveAttribute("min", "-90");
    expect(slider).toHaveAttribute("max", "90");
    fireEvent.click(screen.getByText("Set T-pose"));
    fireEvent.click(screen.getByText("+ Duplicate frame"));
    fireEvent.change(slider, { target: { value: "-30" } });
    fireEvent.click(screen.getByText("Save"));
    const motion = documentSchema.parse(
      JSON.parse(localStorage.getItem("xerxes.motions.v1")!)[0],
    );
    expect(motion.frames).toHaveLength(2);
    expect(absolute(motion.frames[0]!.pose, data)).toEqual({
      left_shoulder_pitch: 135,
    });
    expect(absolute(motion.frames[1]!.pose, data)).toEqual({
      left_shoulder_pitch: 105,
    });
    expect(() => absolute({ left_shoulder_pitch: 91 }, data)).toThrow();
    window.confirm = () => true;
    fireEvent.click(screen.getByText("Single-joint exercise"));
    fireEvent.click(screen.getByText("Save"));
    const exercise = documentSchema.parse(
      JSON.parse(localStorage.getItem("xerxes.motions.v1")!)[0],
    );
    expect(exercise.frames.map((f) => f.pose.left_shoulder_pitch)).toEqual([
      0, 10, 0,
    ]);
    expect(screen.getByText("Play on robot")).toBeDisabled();
    fireEvent.click(screen.getByText("Handstand"));
    expect(screen.getByText(/Webots .* 3D preview/)).toBeInTheDocument();
    expect(screen.queryByText("Send frame")).toBeNull();
    expect(screen.getByText("Play on robot")).toBeDisabled();
  });
});

it("preserves unsaved calibration edits across search and status filters", () => {
  const client = new QueryClient({
    defaultOptions: { queries: { staleTime: Infinity } },
  });
  client.setQueryData(["motion"], data);
  render(
    <QueryClientProvider client={client}>
      <Calibration />
    </QueryClientProvider>,
  );
  const field = "left_shoulder_pitch channel";
  fireEvent.change(screen.getByLabelText(field), { target: { value: "8" } });
  fireEvent.change(screen.getByLabelText("Find actuator"), {
    target: { value: "knee" },
  });
  expect(screen.queryByLabelText(field)).toBeNull();
  fireEvent.change(screen.getByLabelText("Find actuator"), {
    target: { value: "shoulder" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Edited" }));
  expect(screen.getByLabelText(field)).toHaveValue(8);
});
