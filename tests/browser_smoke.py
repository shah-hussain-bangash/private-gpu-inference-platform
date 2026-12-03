"""Run the CPU demo against a real Chromium browser on a temporary database."""

import os
import socket
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import httpx
from playwright.sync_api import expect, sync_playwright


def wait_for_demo(origin: str, process: subprocess.Popen) -> None:
    deadline = monotonic() + 15
    with httpx.Client(trust_env=False, timeout=1) as client:
        while monotonic() < deadline and process.poll() is None:
            try:
                if client.get(origin + "/healthz").is_success:
                    return
            except httpx.TransportError:
                sleep(0.1)
    raise RuntimeError("CPU demo server failed to start")


def exercise_console(page, origin: str) -> None:
    page.goto(origin + "/ops/operations/#readiness-pane-launch")
    page.get_by_role("button", name="Use demo credentials").click()
    page.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.locator("#readiness-pane-launch")).to_be_visible()
    page.get_by_role("button", name="Find a view").click()
    page.get_by_role("searchbox").fill("VRAM")
    page.get_by_role("link", name="GPU fleet", exact=True).click()
    expect(page.locator("#readiness-pane-fleet")).to_be_visible()
    page.get_by_role("link", name="Capabilities", exact=True).click()
    expect(page.get_by_text("17 of 17 capabilities")).to_be_visible()


def exercise_rehearsal(page, origin: str) -> None:
    page.goto(origin + "/portfolio/")
    page.get_by_role("button", name="Start guided demo").click()
    expect(page.get_by_text("Rehearsal complete. The regression was blocked and stable was restored.")).to_be_visible(
        timeout=90_000,
    )
    expect(page.locator("#summary-regression")).to_have_text("11 / 12 · Blocked")
    expect(page.locator("#summary-restored")).to_have_text("stable")
    page.get_by_role("button", name="View audit trail").click()
    expect(page.get_by_text("Generation 4 · rollback")).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("link", name="Download run evidence").click()
    assert download.value.suggested_filename == "gpu-operations-rehearsal.json"


def main() -> None:
    with TemporaryDirectory() as directory, socket.create_server(("127.0.0.1", 0)) as listener:
        fd = listener.fileno()
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        env = {**os.environ, "PLATFORM_DEMO_OPERATIONS_DB": str(Path(directory) / "state.sqlite3")}
        with subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "rehearsal.operations_demo:create_app", "--factory", "--fd", str(fd)],
            pass_fds=(fd,), env=env,
        ) as process:
            try:
                wait_for_demo(origin, process)
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch()
                    try:
                        exercise_console(browser.new_page(), origin)
                        exercise_rehearsal(browser.new_page(), origin)
                    finally:
                        browser.close()
            finally:
                process.terminate()


if __name__ == "__main__":
    main()
