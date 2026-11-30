import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { SiteFooter } from "../src/components/SiteFooter";

afterEach(() => cleanup());

describe("SiteFooter", () => {
  it("shows required project links and legal pages", () => {
    render(<SiteFooter cloudflareHosted={false} />);
    expect(screen.getByRole("link", { name: /github/i })).toHaveAttribute(
      "href",
      "https://github.com/astraquantlabs/Modmail-Python.bot"
    );
    expect(screen.getByRole("link", { name: /support server/i })).toHaveAttribute(
      "href",
      "https://discord.gg/P8jVhGmsnb"
    );
    expect(screen.getByRole("link", { name: /python web/i })).toHaveAttribute(
      "href",
      "https://python.discordserver.workers.dev/"
    );
    expect(screen.getByRole("link", { name: /rules/i })).toHaveAttribute("href", "/rules");
    expect(screen.getByRole("link", { name: /terms/i })).toHaveAttribute("href", "/terms");
    expect(screen.getByRole("link", { name: /legal/i })).toHaveAttribute("href", "/legal");
    expect(screen.getByText("AI helpers: ChatGPT (OpenAI) · Claude (Anthropic)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /privacy/i })).toHaveAttribute("href", "/legal/privacy");
  });

  it("places the Cloudflare credit last only for Cloudflare hosting", () => {
    const { rerender } = render(<SiteFooter cloudflareHosted={false} />);
    expect(screen.queryByText("Powered by Cloudflare")).not.toBeInTheDocument();

    rerender(<SiteFooter cloudflareHosted />);
    const attribution = screen.getByText("AI helpers: ChatGPT (OpenAI) · Claude (Anthropic)");
    const credit = screen.getByText("Powered by Cloudflare");
    expect(attribution.compareDocumentPosition(credit) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(credit).toBeInTheDocument();
    expect(credit).toHaveAttribute("data-footer-credit", "cloudflare");
    expect(credit.parentElement?.parentElement?.lastElementChild).toBe(credit.parentElement);
  });
});
