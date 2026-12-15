import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { it, expect, vi } from "vitest";
import { Vision } from "@/pages/Vision";

it("only opens video on demand and releases the track on navigation", async () => {
  const stop = vi.fn();
  const track = { stop, addEventListener: vi.fn() };
  const getUserMedia = vi
    .fn()
    .mockResolvedValue({
      getTracks: () => [track],
      getVideoTracks: () => [track],
    });
  const before = Object.getOwnPropertyDescriptor(navigator, "mediaDevices");
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia },
  });
  const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(
    {} as CanvasRenderingContext2D,
  );
  try {
    const { unmount } = render(<Vision />);
    expect(getUserMedia).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Start camera"));
    await waitFor(() => expect(play).toHaveBeenCalled());
    expect(getUserMedia).toHaveBeenCalledWith({ video: true, audio: false });
    unmount();
    expect(stop).toHaveBeenCalledOnce();
  } finally {
    vi.restoreAllMocks();
    if (before) Object.defineProperty(navigator, "mediaDevices", before);
    else Reflect.deleteProperty(navigator, "mediaDevices");
  }
});
