import hashlib
import json
import os
import shutil
import ssl
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

root = Path(__file__).resolve().parents[1]
bundle = (root / ".release-build/phase15a-trust/ca.pem").resolve()
firefox = next((root / ".release-build/phase15a-tools/playwright").glob("firefox-*/firefox/firefox.exe"))
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(firefox.parents[2])
nss = root / ".release-build/phase15a-trust/nss"
url = "https://localhost:9443"
expected = hashlib.sha256(b"piano-studio").hexdigest()
proof = {}
try:
    urllib.request.urlopen(url + "/api/health", timeout=5)
except urllib.error.URLError as error:
    assert isinstance(error.reason, ssl.SSLCertVerificationError), type(error.reason)
    proof["clientWithoutCARejected"] = True
else:
    raise AssertionError("Default client unexpectedly trusted the staging CA")
with urllib.request.urlopen(url + "/api/health", timeout=5,
                            context=ssl.create_default_context(cafile=str(bundle))) as response:
    assert json.load(response) == {"status": "ok"}
    proof["clientWithPrivateCA"] = True
with sync_playwright() as driver:
    with driver.firefox.launch(executable_path=str(firefox)) as browser:
        try:
            browser.new_page().goto(url, timeout=10000)
        except Error as error:
            assert "UNKNOWN_ISSUER" in str(error) or "BAD_CERT" in str(error), str(error)
            proof["browserWithoutCARejected"] = True
        else:
            raise AssertionError("Firefox unexpectedly trusted the staging CA")
    with tempfile.TemporaryDirectory(prefix="piano-phase15a-nss-") as profile:
        for filename in ("cert9.db", "key4.db"):
            shutil.copyfile(nss / filename, Path(profile) / filename)
        browser = driver.firefox.launch_persistent_context(
            profile, executable_path=str(firefox), firefox_user_prefs={"security.enterprise_roots.enabled": False}
        )
        page = browser.new_page()
        assert page.goto(url, timeout=15000).ok
        state = page.evaluate("""async () => ({
            origin: location.origin, secureContext: isSecureContext,
            webCryptoSHA256: Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',
                new TextEncoder().encode('piano-studio'))), x => x.toString(16).padStart(2, '0')).join('')
        })""")
        assert state == {"origin": url, "secureContext": True, "webCryptoSHA256": expected}, state
        proof.update(state, browserVersion=page.evaluate("navigator.userAgent"), browser="Firefox",
                     browserWithPrivateCA=True)
        browser.close()
(root / "tests/phase15a-firefox-trust.json").write_text(json.dumps(proof, indent=2), "utf-8")
