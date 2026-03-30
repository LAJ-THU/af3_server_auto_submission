"""
Batch-submit AlphaFold Server JSON jobs via browser automation (Playwright + CDP).

The script launches (or reuses) a real Chrome instance so that Google login works
without bot-detection issues, then uploads each JSON file through the
"Upload JSON" dialog and clicks "Submit job as draft".

Usage:
    python submit_af3_jobs.py                          # uses ./af3_json_inputs/
    python submit_af3_jobs.py --json-dir my_jsons/
    python submit_af3_jobs.py --cdp-port 9333

Requirements:
    pip install playwright
    python -m playwright install chromium
"""

import argparse
import glob
import os
import socket
import subprocess
import time

from playwright.sync_api import sync_playwright

# ── Defaults ──────────────────────────────────────────────────────────────────
SCRIPT_DIR       = os.path.dirname(os.path.abspath(__file__))
DEFAULT_JSON_DIR = os.path.join(SCRIPT_DIR, "af3_json_inputs")
CHROME_BIN       = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CHROME_PROFILE   = os.path.join(SCRIPT_DIR, ".chrome_af3_profile")
AF3_URL          = "https://alphafoldserver.com"
DELAY_BETWEEN_JOBS = 3   # seconds between submissions
# ─────────────────────────────────────────────────────────────────────────────


def parse_args():
    p = argparse.ArgumentParser(description="Batch-submit JSON jobs to AlphaFold Server.")
    p.add_argument("--json-dir", default=DEFAULT_JSON_DIR,
                   help="Directory containing JSON files to submit (default: af3_json_inputs/)")
    p.add_argument("--cdp-port", type=int, default=9222,
                   help="Chrome DevTools Protocol port (default: 9222)")
    return p.parse_args()


# ── CDP helpers ───────────────────────────────────────────────────────────────

def _cdp_available(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def _wait_for_cdp(port: int, timeout: int = 30) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _cdp_available(port):
            return
        time.sleep(0.5)
    raise RuntimeError(
        f"Chrome CDP port {port} not ready after {timeout}s. "
        "Make sure Chrome started correctly."
    )


# ── Chrome launcher ───────────────────────────────────────────────────────────

def ensure_chrome(cdp_port: int) -> None:
    """Launch Chrome with CDP if not already running; otherwise reuse it."""
    if _cdp_available(cdp_port):
        print("Chrome with CDP already running — connecting directly.")
        print("Press Enter to start submitting.")
    else:
        os.makedirs(CHROME_PROFILE, exist_ok=True)
        subprocess.Popen([
            CHROME_BIN,
            f"--remote-debugging-port={cdp_port}",
            f"--user-data-dir={CHROME_PROFILE}",
            "--no-first-run",
            "--no-default-browser-check",
            AF3_URL,
        ])
        _wait_for_cdp(cdp_port)
        print("=" * 60)
        print("Chrome opened. Please log in with your Google account.")
        print("Login is saved in .chrome_af3_profile for future runs.")
        print("Once the AlphaFold Server home page is visible, press Enter.")
        print("=" * 60)

    input("Press Enter when ready > ")


# ── Submission logic ──────────────────────────────────────────────────────────

def _dismiss_notices(page) -> None:
    """Close any informational banners without blocking."""
    page.evaluate("""
        document.querySelectorAll('button').forEach(b => {
            const t = b.textContent || '';
            if (t.includes('Ok, got it') || t.includes('Dismiss')) b.click();
        });
    """)
    time.sleep(0.5)


def _close_dialog_if_open(page) -> None:
    """Close any open dialog by clicking Cancel."""
    try:
        cancel_btn = page.locator("mat-dialog-container button:has-text('Cancel')").first
        if cancel_btn.is_visible(timeout=1_000):
            cancel_btn.click()
            time.sleep(0.5)
    except:
        pass


def _submit_one(page, json_path: str) -> None:
    """Upload one JSON file and click 'Submit job as draft'."""
    # 1. Go to AlphaFold Server
    page.goto(AF3_URL, wait_until="domcontentloaded", timeout=30_000)
    page.bring_to_front()
    time.sleep(1)
    
    _dismiss_notices(page)
    _close_dialog_if_open(page)  # Close any stuck dialog from previous attempt

    # 2. Click "Upload JSON" button to open dialog
    # The button has class "upload-json-button" and text contains "Upload JSON"
    upload_btn = page.locator("button.upload-json-button").first
    upload_btn.wait_for(state="visible", timeout=10_000)
    upload_btn.click()
    time.sleep(1)

    # 3. Set the file on the hidden file input inside the dialog
    # The file input is inside mat-dialog-container and accepts application/JSON
    file_input = page.locator("mat-dialog-container input[type=file]").first
    file_input.set_input_files(os.path.abspath(json_path))
    time.sleep(2)

    # 4. Click the submit button
    # After file upload, the button text becomes "Submit job as draft"
    submit_btn = page.locator("mat-dialog-container button.confirm").first
    submit_btn.wait_for(state="visible", timeout=10_000)
    
    if submit_btn.is_disabled():
        raise RuntimeError("Submit button is disabled - file upload may have failed")
    
    submit_btn.click()
    time.sleep(3)


def submit_all(json_dir: str, cdp_port: int) -> None:
    json_files = sorted(glob.glob(os.path.join(json_dir, "*.json")))
    if not json_files:
        print(f"No JSON files found in {json_dir}")
        return
    print(f"Found {len(json_files)} JSON files to submit.\n")

    ensure_chrome(cdp_port)

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
        context = browser.contexts[0]
        page    = context.pages[0] if context.pages else context.new_page()

        failed = []
        for i, json_path in enumerate(json_files, 1):
            fname = os.path.basename(json_path)
            print(f"[{i}/{len(json_files)}] {fname}")
            try:
                _submit_one(page, json_path)
                print("  ✓ submitted")
            except Exception as e:
                print(f"  ✗ failed: {e}")
                failed.append(fname)
                # Try to close an open dialog before moving on
                _close_dialog_if_open(page)
                time.sleep(1)

            if i < len(json_files):
                time.sleep(DELAY_BETWEEN_JOBS)

        print("\n" + "=" * 60)
        print(f"Done — {len(json_files) - len(failed)}/{len(json_files)} jobs submitted.")
        if failed:
            print("Failed files:")
            for f in failed:
                print(f"  • {f}")
        print("=" * 60)
        input("Press Enter to close the browser > ")
        browser.close()


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    args = parse_args()
    submit_all(args.json_dir, args.cdp_port)
