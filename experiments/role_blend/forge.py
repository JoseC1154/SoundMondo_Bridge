# FILE: experiments/role_blend/forge.py
"""Offline test host for the existing checksum-pinned Bridge converter."""
from contextlib import contextmanager
from pathlib import Path



@contextmanager
def pinned(path, chromium=None):
    import bridge
    from playwright.sync_api import sync_playwright

    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 6_000_000:
        raise ValueError("Expected a local Forge v1.74 file")
    html = bridge.prepare_forge(path)
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=chromium)
        try:
            page = browser.new_page(service_workers="block", offline=True)
            # Only the synthetic frame URL resolves, fulfilled entirely from memory.
            url = "https://offline.invalid/forge"
            page.context.route("**/*", lambda r: r.fulfill(body=html, content_type="text/html; charset=utf-8",
                               headers={"Content-Security-Policy": bridge.FORGE_CSP})
                               if r.request.url == url else r.abort())
            page.set_content('<iframe sandbox="allow-scripts" src="'+url+'"></iframe>')

            def convert(raw):
                result = page.evaluate("""source => new Promise(resolve => {
                    const frame = document.querySelector('iframe').contentWindow;
                    const id = 'blend-' + performance.now();
                    function receive(e) {
                        if (e.source !== frame || e.data?.id !== id || e.data.type !== 'legacy-dpfm-result') return;
                        window.removeEventListener('message', receive);
                        clearTimeout(timer);
                        resolve(e.data.bytes instanceof ArrayBuffer && e.data.bytes.byteLength <= 72880 ?
                          Array.from(new Uint8Array(e.data.bytes)) : null);
                    }
                    const timer = setTimeout(()=>resolve(null),20000);
                    window.addEventListener('message', receive);
                    const bytes = new Uint8Array(source).buffer;
                    frame.postMessage({type:'legacy-dpfm',id,name:'Blend',bytes},'*',[bytes]);
                })""", list(raw))
                if not result:
                    raise ValueError("Pinned Forge rejected the source or did not respond")
                return bytes(result)

            yield convert
        finally:
            browser.close()
