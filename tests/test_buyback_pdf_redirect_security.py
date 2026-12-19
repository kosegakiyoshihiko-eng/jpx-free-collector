import importlib.util
from pathlib import Path
from urllib.request import Request

spec = importlib.util.spec_from_file_location(
    "buyback_downloader", "scripts/download_buyback_candidate_pdfs.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

handler = mod.AllowlistedRedirectHandler()
request = Request("https://webapi.yanoshin.jp/webapi/tdnet/rd.php?https%3A%2F%2Fwww.release.tdnet.info%2Finbs%2Fabc.pdf")

# Redirect to the original TDnet PDF host is allowed.
allowed = handler.redirect_request(
    request, None, 302, "Found", {}, "https://www.release.tdnet.info/inbs/abc.pdf"
)
assert allowed.full_url == "https://www.release.tdnet.info/inbs/abc.pdf"

# Off-domain and non-HTTPS redirects must be rejected by the redirect handler,
# before urllib follows the Location header and makes a connection.
for target in (
    "https://attacker.example/collect",
    "http://www.release.tdnet.info/inbs/abc.pdf",
    "https://127.0.0.1/private",
):
    try:
        handler.redirect_request(request, None, 302, "Found", {}, target)
    except ValueError as exc:
        assert "blocked redirect before connection" in str(exc)
    else:
        raise AssertionError(f"unsafe redirect was accepted: {target}")

# URL parsing still rejects userinfo and non-allowlisted redirect targets.
for raw in (
    "http://www.release.tdnet.info/inbs/abc.pdf",
    "https://user:pass@www.release.tdnet.info/inbs/abc.pdf",
    "https://webapi.yanoshin.jp/webapi/tdnet/rd.php?https%3A%2F%2Fattacker.example%2Fx.pdf",
):
    try:
        mod.candidate_pdf_urls(raw)
    except ValueError:
        pass
    else:
        raise AssertionError(f"unsafe candidate URL was accepted: {raw}")

print("PASS: PDF redirect allowlist enforced before following; external, HTTP, loopback and credential URLs rejected")
