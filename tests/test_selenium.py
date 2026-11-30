"""Test selenium check logic (not actual browser launch).
Skipped on CI - no Chrome/chromedriver available.
"""
import os, subprocess, re, pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("GITHUB_ACTIONS") == "true",
    reason="CI has no Chrome/chromedriver binaries")

class TestSeleniumCheck:
    def test_chrome_binary_exists(self):
        assert os.path.exists(
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

    def test_chrome_version_readable(self):
        r = subprocess.run(
            ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "--version"],
            capture_output=True, text=True, timeout=10)
        assert r.returncode == 0
        assert re.search(r"\d+\.\d+\.\d+\.\d+", r.stdout)

    def test_chromedriver_exists(self):
        import glob
        paths = glob.glob(os.path.expanduser("~/.wdm/**/chromedriver"), recursive=True)
        if not paths:
            # 新机 / CI 上没有 ~/.wdm 缓存属正常（当前布局是 .../chromedriver-<arch>/chromedriver）
            pytest.skip("本机无 ~/.wdm 驱动缓存")
        assert len(paths) > 0, "No chromedriver found in ~/.wdm/"
