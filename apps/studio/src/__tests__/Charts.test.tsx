import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Throughput, Insights } from "@/pages/ActivityCharts";
import { useStudioStore } from "@/stores/studioStore";

afterEach(() => {
  vi.useRealTimers();
  useStudioStore.setState({ events: [], telemetrySequence: 0 });
});

it("counts received frames and retains the chart on pause", () => {
  vi.useFakeTimers();
  render(<Throughput />);
  act(() => {
    useStudioStore.setState({ telemetrySequence: 12 });
    useStudioStore.setState({ telemetrySequence: 18 });
    vi.advanceTimersByTime(1000);
  });
  fireEvent.click(screen.getByText("Pause chart"));
  act(() => vi.advanceTimersByTime(2000));
  expect(screen.getByLabelText("0 seconds ago, 2 frames")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Resume"));
  expect(screen.getByLabelText("0 seconds ago, 2 frames")).toBeInTheDocument();
});

it("filters and restores the runtime event list", () => {
  useStudioStore.setState({ events: ["info","warning"].map((severity, i) => ({
    sequence: i, timestamp_utc: new Date().toISOString(), category: "runtime", severity, message: "Event " + i
  })) });
  render(<Insights />);
  fireEvent.click(screen.getByRole("button", {name: /warning/}));
  expect(screen.queryByText("Event 0")).toBeNull();
  fireEvent.click(screen.getByText("Clear filters"));
  expect(screen.getByText("Event 0")).toBeInTheDocument();
});
