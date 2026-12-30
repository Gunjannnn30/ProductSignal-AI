import React from "react";
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { Badge, EmptyState, ErrorBanner, PageHeader } from "@/components/UI";
import { formatNum, formatPct } from "@/lib/api";

describe("UI Primitives & Formatting Helpers", () => {
  it("renders Badge with accessible label", () => {
    render(<Badge tone="teal">High Priority</Badge>);
    expect(screen.getByText("High Priority")).toBeInTheDocument();
  });

  it("renders EmptyState with description and action button", () => {
    const onClick = vi.fn();
    render(
      <EmptyState
        title="No feedback found"
        description="Upload a CSV to begin."
        action={<button onClick={onClick}>Import CSV</button>}
      />
    );
    expect(screen.getByText("No feedback found")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Import CSV"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("renders ErrorBanner alert and retry button", () => {
    const onRetry = vi.fn();
    render(<ErrorBanner message="Network error occurred" onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Network error occurred");
    fireEvent.click(screen.getByText("Retry"));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("renders PageHeader title and description", () => {
    render(<PageHeader title="Product Roadmap" description="Now Next Later board" />);
    expect(screen.getByRole("heading", { name: "Product Roadmap" })).toBeInTheDocument();
    expect(screen.getByText("Now Next Later board")).toBeInTheDocument();
  });

  it("formats unavailable metrics honestly", () => {
    expect(formatPct(null)).toBe("Unavailable");
    expect(formatPct(0.875)).toBe("87.5%");
    expect(formatNum(undefined, " ms")).toBe("Unavailable");
    expect(formatNum(12.3, " ms")).toBe("12.3 ms");
  });
});
