"""CL037 云端代理参数：`_init_driver()` 只在 127.0.0.1:7890 在听时加 --proxy-server。

钉子：
  · P1 在听 ⇒ Options 参数含 `--proxy-server=http://127.0.0.1:7890`（云主机 mihomo / Mac FlClash）
  · P2 不在听 ⇒ 参数里没有 `--proxy-server`（Mac 上 FlClash 未启动时保持直连语义，不指死端口）
  · P3 `_local_proxy_server_arg()` 真端口探测：临时监听套接字 ⇒ 返回参数；关闭后 ⇒ None

只用假 selenium 件记录 Options 参数，不起浏览器、不触网。
"""
import socket
import sys
import types

from conftest import import_collector


def _fake_selenium(monkeypatch, captured):
    """最小假 selenium：Chrome(...) 只记录 Options 不启浏览器；CDP 调用返回空。"""
    class FakeOptions:
        def __init__(self):
            self.args = []
            self.experimental = []
            self.binary_location = None

        def add_argument(self, a):
            self.args.append(a)

        def add_experimental_option(self, k, v):
            self.experimental.append((k, v))

    class FakeDriver:
        def execute_cdp_cmd(self, *a, **k):
            return {}

    def fake_chrome(service=None, options=None):
        captured.append(options)
        return FakeDriver()

    def mod(name):
        m = types.ModuleType(name)
        return m

    selenium = mod('selenium')
    webdriver = mod('selenium.webdriver')
    chrome = mod('selenium.webdriver.chrome')
    options_m = mod('selenium.webdriver.chrome.options')
    service_m = mod('selenium.webdriver.chrome.service')
    options_m.Options = FakeOptions
    service_m.Service = lambda path: types.SimpleNamespace(path=path)
    webdriver.Chrome = fake_chrome
    webdriver.chrome = chrome
    chrome.options = options_m
    chrome.service = service_m
    selenium.webdriver = webdriver

    for k, v in {
        'selenium': selenium,
        'selenium.webdriver': webdriver,
        'selenium.webdriver.chrome': chrome,
        'selenium.webdriver.chrome.options': options_m,
        'selenium.webdriver.chrome.service': service_m,
    }.items():
        monkeypatch.setitem(sys.modules, k, v)


def _collector(mod, monkeypatch):
    monkeypatch.setattr(mod.LLMRadarCollector, '_resolve_chromedriver',
                        classmethod(lambda cls: '/fake/chromedriver'))
    monkeypatch.setattr(mod.LLMRadarCollector, '_resolve_chrome_binary',
                        classmethod(lambda cls: None))
    c = mod.LLMRadarCollector()
    c.api_key = 'test-key'
    c._skip_push = True
    c._print_ok = lambda m: None
    c._print_err = lambda m: None
    c._print_info = lambda m: None
    c._print_warn = lambda m: None
    return c


def test_init_driver_adds_proxy_when_7890_listening(monkeypatch):
    mod = import_collector()
    captured = []
    _fake_selenium(monkeypatch, captured)
    monkeypatch.setattr(mod, '_local_proxy_server_arg',
                        lambda *a, **k: '--proxy-server=http://127.0.0.1:7890')
    c = _collector(mod, monkeypatch)

    assert c._init_driver() is not None
    assert captured, '必须真的走到 webdriver.Chrome'
    assert '--proxy-server=http://127.0.0.1:7890' in captured[0].args


def test_init_driver_omits_proxy_when_port_closed(monkeypatch):
    mod = import_collector()
    captured = []
    _fake_selenium(monkeypatch, captured)
    monkeypatch.setattr(mod, '_local_proxy_server_arg', lambda *a, **k: None)
    c = _collector(mod, monkeypatch)

    assert c._init_driver() is not None
    assert captured
    assert not any(a.startswith('--proxy-server') for a in captured[0].args), \
        '端口不在听时不得指向 7890（Mac FlClash 未启动场景）'


def test_local_proxy_server_arg_probes_real_port():
    mod = import_collector()
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(('127.0.0.1', 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    try:
        assert mod._local_proxy_server_arg(port=port) == f'--proxy-server=http://127.0.0.1:{port}'
    finally:
        srv.close()
    assert mod._local_proxy_server_arg(port=port, timeout=0.2) is None, '关闭后探测必须回 None（不抛）'
