import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// react-joyride does not run in jsdom: keep what the component hands it.
const joyride = vi.hoisted(() => ({
  props: {} as { run: boolean; callback: (data: unknown) => void },
}));
vi.mock("react-joyride", async (importOriginal) => ({
  ...(await importOriginal<typeof import("react-joyride")>()),
  default: (props: typeof joyride.props) => {
    joyride.props = props;
    return null;
  },
}));

import { OnboardingTour } from "@/components/OnboardingTour";

const TARGETS = ["tour-steps", "tour-interests", "tour-styles"];

beforeEach(() => {
  localStorage.clear();
  document.body.innerHTML = TARGETS.map((id) => `<div id="${id}"></div>`).join("");
});
afterEach(() => {
  document.body.innerHTML = "";
});

const send = (data: object) => act(() => joyride.props.callback(data));

function open(step: number) {
  const view = render(<OnboardingTour step={step} />, {
    container: document.body.appendChild(document.createElement("div")),
  });
  return {
    running: () => joyride.props.run,
    goTo: (s: number) => view.rerender(<OnboardingTour step={s} />),
    unmount: view.unmount,
  };
}

/** The tour never opens again, on this visit or the next. */
function expectGone(tour: ReturnType<typeof open>) {
  expect(tour.running()).toBe(false);
  for (const step of [1, 2, 0]) {
    tour.goTo(step);
    expect(tour.running()).toBe(false);
  }
  tour.unmount();
  expect(open(1).running()).toBe(false);
}

describe("OnboardingTour", () => {
  it.each([0, 1, 2])("ends for good on 'Skip tour' from step %i", (step) => {
    const tour = open(step);
    expect(tour.running()).toBe(true);
    send({ action: "skip", status: "skipped", type: "tour:end" });
    expectGone(tour);
  });

  it.each(["button_close", "keyboard"])(
    "ends for good when a tip is closed (%s), even with more tips to come",
    (origin) => {
      const tour = open(0);
      send({ action: "close", origin, status: "running", type: "step:after" });
      expectGone(tour);
    },
  );

  it("still shows the tips on steps 2 and 3 after step 1's tour is finished", () => {
    const tour = open(0);
    send({ action: "next", status: "finished", type: "tour:end" });
    expect(tour.running()).toBe(false);
    tour.goTo(1);
    expect(tour.running()).toBe(true);
    send({ action: "next", status: "finished", type: "tour:end" });
    tour.goTo(2);
    expect(tour.running()).toBe(true);
    tour.goTo(0);
    expect(tour.running()).toBe(false);
  });
});
