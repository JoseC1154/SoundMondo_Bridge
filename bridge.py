# SoundMondo Bridge | local server | source signature: smbridge-server-v2
"""Local SoundMondo Bridge. Python 3.10+, no dependencies."""
import argparse
from threading import BoundedSemaphore

from datetime import datetime, timezone
from functools import cache
import os
import secrets
import selectors
import signal
import stat
from socketserver import TCPServer
import subprocess
import sys
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from struct import unpack
from time import monotonic
from legacy_audition_candidate import guarded_candidate
from legacy_cj_trial import guarded_candidate as guarded_cj_candidate
from legacy_awm2_tutorial_trial import guarded_candidate as guarded_tutorial_candidate
from legacy_awm2_generic_trial import guarded_candidate as guarded_awm2_candidate, preflight as awm2_preflight, SIZES as AWM2_SIZES, source_size, forge_size, MAX_PARTS
from synth_intelligence.editor_snapshot import EDITOR_SIZES, inspect_editor
from synth_intelligence import recipe_export
from synth_intelligence import MODELS as PLANNER_MODELS
from synth_intelligence.brief import draft as plan_performance
from sound_designer import inspect as designer_inspect, edit as designer_edit, verify as designer_verify
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

_AUDIO_SLOT = BoundedSemaphore(1)
ROOT = Path(__file__).resolve().parent
API = "https://backend.soundmondo.yamahasynth.com/api/v1/"
FORGE = "https://raw.githubusercontent.com/YSFCforge/ysfc-forge/refs/heads/main/tools/ysfc_forge_sysex_converter_v1_74.html"
FORGE_SHA = "94176747b836a7ad9448898a2ae9e2a7bdc226310fe97db06e2a3a8c8180dcea"
MERGER = "https://raw.githubusercontent.com/YSFCforge/ysfc-forge/d0dcf02242970ebaa0e6efca09c5248ffe064c31/tools/ysfc_forge_library_builder_v15_93.html"
MERGER_SHA = "bc71361c42be314e6de521b77bcb5a4e8f890f732c847bca5f5072cbaa002086"
FORGE_CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
             "img-src data:; base-uri 'none'; form-action 'none'; sandbox allow-scripts")
MODELS = {"MONTAGE", "MODX", "MODXPLUS", "MMONTAGEM", "MMODXM"}
MAX = 5_000_000


_STATUS_LIMIT = 64 * 1024
_STATUS_TIMEOUT = 1.5


def _git_status():
    """Best-effort local checkout metadata. The repository must still be trusted."""
    if os.name != "posix":
        return None
    # Avoid the macOS developer-tools launcher, which can prompt to install Git.
    git = ("/Library/Developer/CommandLineTools/usr/bin/git" if sys.platform == "darwin"
           else "/usr/bin/git")
    args = [git, "--no-optional-locks", "-c", "core.fsmonitor=false",
            "-c", "core.hooksPath=/dev/null", "status", "--porcelain=v2",
            "--branch", "-z", "--no-ahead-behind", "--no-renames",
            "--untracked-files=normal", "--", ".", ":(exclude,glob)**/__pycache__/**"]
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": "/dev/null",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}
    deadline = monotonic() + _STATUS_TIMEOUT
    proc = subprocess.Popen(args, cwd=ROOT, env=env, shell=False, start_new_session=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, bufsize=0)
    try:
        data = bytearray()
        with selectors.DefaultSelector() as ready:
            ready.register(proc.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - monotonic()
                if remaining <= 0 or not ready.select(remaining):
                    return None
                chunk = os.read(proc.stdout.fileno(), min(8192, _STATUS_LIMIT + 1 - len(data)))
                if not chunk:
                    break
                if len(data) + len(chunk) > _STATUS_LIMIT:
                    return None
                data.extend(chunk)
        if proc.wait(timeout=max(0, deadline - monotonic())) or monotonic() > deadline:
            return None
        return bytes(data)
    finally:
        proc.stdout.close()
        if proc.returncode is None:
            # Also stop helpers holding the output pipe open on timeout.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait(timeout=0.1)


def startup_revision():
    """Read this checkout once. Never expose Git diagnostics, refs or filenames."""
    unknown = ("unknown", "unknown")
    try:
        if not (ROOT / ".git").exists():
            return unknown  # A ZIP unpacked inside a different repository.
        output = _git_status()
        if not output:
            return unknown
    except (OSError, subprocess.SubprocessError):
        return unknown

    # NUL records keep unusual filenames separate from the branch headers.
    records = output.split(b"\0")
    if len(records) < 3 or records.pop() != b"":
        return unknown
    oid = re.fullmatch(rb"# branch\.oid ([0-9a-f]{40}|[0-9a-f]{64})", records[0])
    if not oid or not oid[1].strip(b"0") or not re.fullmatch(rb"# branch\.head .+", records[1]):
        return unknown
    dirty = False
    for row in records[2:]:
        if not dirty and row.startswith((b"# branch.upstream ", b"# branch.ab ")):
            continue
        if not row.startswith((b"1 ", b"u ", b"? ")):
            return unknown
        dirty = True
    return oid[1][:12].decode("ascii"), "dirty" if dirty else "clean"


@cache
def startup_build(offline=False):
    started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    revision, state = ("unknown", "unknown") if offline else startup_revision()
    return {"revision": revision, "state": state, "started": started,
            "startupId": secrets.token_hex(8)}


def startup_label(build):
    revision = ("revision unknown" if build["revision"] == "unknown"
                else "{revision} ({state})".format(**build))
    return f"Local Bridge at startup · {revision} · {build['started']} · ID {build['startupId']}"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def get(url):
    req = Request(url, headers={"User-Agent":"SoundMondo-Bridge/0.1", "Accept":"*/*"})
    with build_opener(NoRedirect).open(req, timeout=12) as response:
        data = response.read(MAX + 1)
    if len(data) > MAX:
        raise ValueError("Source response exceeded the size limit.")
    return data

def ident(s):
    if not isinstance(s, str) or not re.fullmatch(r"[1-9][0-9]{0,11}", s):
        raise ValueError("Enter a numeric SoundMondo user or sound ID.")
    return s

def list_sounds(uid, page):
    result = json.loads(get(API + "voices/?" + urlencode({
        "user":uid,"private":"False","trashed":"False","page_size":20,"page":page})))
    rows = [dict(id=x["id"], name=x["name"], model=x["reface"], supported=x["reface"] in MODELS)
            for x in result["results"]
            if str(x.get("user_id")) == uid and x.get("private") is False and x.get("trashed") is False]
    return dict(sounds=rows, more=bool(result.get("next")))

def sysex(messages):
    if not isinstance(messages, list) or not 0 < len(messages) <= 10000:
        raise ValueError("No supported SysEx messages in this sound.")
    out = bytearray()
    for m in messages:
        if isinstance(m, dict):
            try:
                m = [m[str(i)] for i in range(len(m))]
            except KeyError as exc:
                raise ValueError("A SysEx message has missing bytes.") from exc
        if not isinstance(m, list) or len(m) < 3 or len(m) > 65536:
            raise ValueError("Invalid SysEx message.")
        if m[:2] != [240, 67] or m[-1] != 247 or any(type(v) is not int or not 0 <= v <= 127 for v in m[1:-1]):
            raise ValueError("Invalid Yamaha SysEx framing.")
        out.extend(m)
        if len(out) > MAX:
            raise ValueError("SysEx data exceeded the size limit.")
    return bytes(out)

def get_sound(uid, sid, page):
    if not any(str(row["id"]) == sid and row["supported"] for row in list_sounds(uid, page)["sounds"]):
        raise ValueError("That sound is not in this public list or its keyboard model is not supported.")
    row = json.loads(get(API + "voices/" + sid + "/"))
    if str(row.get("id")) != sid or row.get("user") != API + "users/" + uid + "/" or row.get("reface") not in MODELS:
        raise ValueError("Sound ownership or keyboard model did not match.")
    return sysex((row.get("data") or {}).get("sysex"))

def lookup_public_sound(sid):
    # Detail does not contain a verified public flag. Return nothing unless the
    # independently filtered public catalog confirms the exact ID and model.
    row = json.loads(get(API + "voices/" + sid + "/"))
    owner = row.get("user")
    match = re.fullmatch(re.escape(API) + r"users/([1-9][0-9]{0,11})/", owner or "")
    if str(row.get("id")) != sid or not match:
        raise ValueError("No matching public SoundMondo performance.")
    uid = match.group(1)
    for page in range(1, 11):
        result = list_sounds(uid, page)
        item = next((s for s in result["sounds"] if str(s["id"]) == sid and s["model"] == row.get("reface")), None)
        if item:
            return dict(sound=item, user=uid, page=page)
        if not result["more"]:
            break
    raise ValueError("Could not verify this performance on the first 10 public profile pages.")

INJECT = """<script>
window.addEventListener('message',e=>{
  if(e.source!==parent || !['convert','legacy-dpfm','attack-library'].includes(e.data?.type) || !(e.data.bytes instanceof ArrayBuffer)) return;
  const {id,name,bytes}=e.data;
  try {
    const raw=new Uint8Array(bytes), analysis=parseSoundmondo(raw);
    if(!analysis.bulk) throw Error('No Yamaha bulk dump found.');
    const item={name,raw,analysis,size:raw.length}, gate=exportAssessment(item);
    if(!gate.ok) throw Error(gate.reason || 'The converter blocked this sound.');
    const built=buildY2LForItem(item,gate);
    const out=Uint8Array.from(built);
    if(out.length<32 || String.fromCharCode(...out.slice(0,11))!=='YAMAHA-YSFC') throw Error('The converter did not return a valid library header.');
    if(e.data.type!=='convert') {
      const record=Uint8Array.from(firstDpfmBlob(built));
      if(e.data.type==='attack-library') {
        parent.postMessage({type:'attack-library-result',id,bytes:record.buffer,library:out.buffer},'*',[record.buffer,out.buffer]);
        return;
      }
      parent.postMessage({type:'legacy-dpfm-result',id,bytes:record.buffer},'*',[record.buffer]);
    } else parent.postMessage({type:'converted',id,bytes:out.buffer},'*',[out.buffer]);
  } catch(err){ parent.postMessage({type:e.data.type==='convert'?'converted':e.data.type+'-result',id,error:String(err.message||err)},'*'); }
});
</script>"""

def prepare_forge(path):
    return _forge(path.read_bytes() if path else get(FORGE))


def _forge(raw):
    if sha256(raw).hexdigest() != FORGE_SHA:
        raise ValueError("Converter checksum mismatch. Use the verified YSFC Forge v1.74 HTML.")
    # The isolated converter frame cannot use browser storage. Keep its settings in this frame only.
    html = raw.decode("utf-8").replace("localStorage.", "bridgeStorage.")
    html = html.replace("<script>", "<script>const bridgeStorage={getItem:()=>null,setItem:()=>{}};", 1)
    return html.replace("</body>", INJECT + "</body>", 1).encode()

def prepare_merger(path=None):
    return _merger(path.read_bytes() if path else get(MERGER))


def _merger(raw):
    if sha256(raw).hexdigest() != MERGER_SHA:
        raise ValueError("Library Builder checksum mismatch. Use the verified Forge v15.93 HTML.")
    html = raw.decode("utf-8").replace("localStorage.", "bridgeStorage.")
    html = html.replace("<script>", "<script>const bridgeStorage={getItem:()=>null,setItem:()=>{}};", 1)
    anchor = "  window.__libRefresh = refreshAll;"
    if html.count(anchor) != 1:
        raise ValueError("Library Builder integration anchor not found.")
    return html.replace(anchor, (ROOT/"merge_adapter.js").read_text() + "\n" + anchor, 1).encode()

def part_request(request):
    """Validate intent only. A reference is a label, never a file to open."""
    def label(value):
        return (type(value) is str and 1 <= len(value) <= 96
                and value.isprintable() and value.strip())

    scope = request["scope"]
    keys = {"brief", "model", "scope"}
    if scope == "modify":
        keys.update(("operation", "target", "reference"))
        target = request.get("target")
        if type(target) is not int or not 1 <= target <= 16:
            raise ValueError("Choose a Part from 1 to 16.")
        if request.get("operation") not in ("add", "replace", "refine"):
            raise ValueError("Choose add, replace or refine.")
        if not label(request.get("reference")):
            raise ValueError("Identify the existing Performance and revision.")
    if scope not in ("part", "modify") or set(request) != keys:
        raise ValueError("Unexpected scope or fields for this request.")
    if type(request["model"]) is not str or request["model"] not in PLANNER_MODELS:
        raise ValueError("Unsupported model.")
    if not label(request["brief"]):
        raise ValueError("Describe the Part in 1–96 printable characters.")
    return {"schema": "designer-request/1", "status": "requested", "request": request}


OFFLINE_CATALOG = "Offline mode. SoundMondo catalog unavailable. Use local files in Library."
OFFLINE_CSP = ("default-src 'self'; connect-src 'self'; script-src 'self' 'unsafe-inline'; "
               "style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; "
               "object-src 'none'; form-action 'self'; frame-ancestors 'none'")


def local_bytes(path, limit):
    """Open each component relative to its pinned parent. No symlinks or FIFO waits."""
    if (os.name != "posix" or not all(hasattr(os, key) for key in ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK"))
            or not {os.open, os.stat} <= os.supports_dir_fd or os.stat not in os.supports_follow_symlinks):
        raise ValueError("Safe local reads unavailable")
    if not path.name or ".." in path.parts or path.anchor == "//":
        raise ValueError("Invalid local path")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    parent = os.open(path.anchor or ".", flags | os.O_DIRECTORY)
    parts = path.parts[1:] if path.is_absolute() else path.parts
    try:
        for part in parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=parent)
            os.close(parent)
            parent = child
        if not stat.S_ISREG(os.stat(path.name, dir_fd=parent, follow_symlinks=False).st_mode):
            raise ValueError("Regular file required")
        fd = os.open(path.name, flags, dir_fd=parent)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
                raise ValueError("Invalid local file")
            with os.fdopen(fd, "rb", closefd=False) as f:
                data = f.read(limit + 1)
            if len(data) != info.st_size:
                raise ValueError("Local file changed")
            return data
        finally:
            os.close(fd)
    finally:
        os.close(parent)


def package_pair(path):
    """Unsigned consistency check only. Never surface caller-provided labels or revision."""
    if path is None:
        return "absent"
    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError("Duplicate key")
        return dict(items)
    try:
        doc = json.loads(local_bytes(path, 512).decode("utf-8"), object_pairs_hook=unique)
        expected = {"schema": "bridge-pair/1"}
        for name in ("bridge.py", "index.html"):
            expected[name] = sha256(local_bytes(ROOT / name, MAX)).hexdigest()
        if doc == expected:
            return "unsigned-match-" + sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()[:12]
    except (OSError, ValueError, RecursionError):
        pass
    return "unverified"


def numpy_ready():
    try:
        import numpy as np
        return bool(np.zeros(1).size == 1)
    except Exception:
        return False


class LoopbackServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer normally resolves a hostname even when bound to a numeric IP.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def configure(server, cfg):
    server.offline = cfg.offline
    server.merger_path = cfg.merger_html
    server.merger = None
    if cfg.offline or cfg.cache_dir is not None:
        for name, explicit, prepare in (("forge", cfg.forge_html, _forge),
                                        ("merger", cfg.merger_html, _merger)):
            path = explicit
            if path is None and cfg.cache_dir is not None:
                path = cfg.cache_dir / (name + ".html")
            if path is None:
                raise ValueError(f"Offline mode requires --{name}-html or --cache-dir.")
            try:
                setattr(server, name, prepare(local_bytes(path, MAX)))
            except (OSError, ValueError):
                raise ValueError(f"Cannot verify local {name}. Check the file, path and pinned version.") from None
        server.inputs = {"forge": "file" if cfg.forge_html else "cache",
                         "merger": "file" if cfg.merger_html else "cache"}
    else:
        server.forge = prepare_forge(cfg.forge_html)
        server.inputs = {"forge": "file" if cfg.forge_html else "upstream",
                         "merger": "file" if cfg.merger_html else "upstream"}
    server.package = package_pair(cfg.build_manifest)
    server.numpy = numpy_ready()
    server.build = startup_build(True) if cfg.offline else startup_build()


def capabilities(server):
    return {"offline": server.offline, "numpy": server.numpy, "package": server.package,
            "forge": "verified-" + server.inputs["forge"],
            "merger": "verified-" + server.inputs["merger"] if server.merger is not None else "not-loaded"}


def runtime_label(server):
    c = capabilities(server)
    mode = "Offline" if c["offline"] else "Network enabled"
    numpy = "available" if c["numpy"] else "unavailable"
    def engine(name):
        return {"verified-cache": "verified from cache", "verified-file": "verified from file",
                "verified-upstream": "verified from upstream", "not-loaded": "not loaded"}[c[name]]
    package = c["package"].replace("unsigned-match-", "matched at startup · ID ")
    return (f"{mode} · Forge {engine('forge')} · Merger {engine('merger')} · NumPy {numpy} · "
            f"Unsigned two-file manifest {package}")


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        # Check local authority before reading either JSON or binary records.
        # No files are persisted and no MIDI command is sent by this server.
        try:
            port = self.server.server_port
            host = self.headers.get("Host")
            if (host not in {f"127.0.0.1:{port}", f"localhost:{port}"}
                    or self.headers.get("Origin") != f"http://{host}"):
                self.send_error(403)
                return
            if self.path == "/api/audition":
                self.audition_request()
                return
            if self.path == "/api/designer-dusk":
                from experiments.dusk_web import handle
                handle(self)
                return
            if self.path == "/api/designer-op1":
                from experiments.ax_web import handle
                handle(self)
                return
            if self.path == "/api/esp-balance":
                self.esp_request()
                return
            if self.path in ("/api/layer-balance", "/api/layer-balance-export"):
                self.balance_request()
                return
            if self.path == "/api/attack-export":
                self.attack_export()
                return
            if self.path == "/api/editor-inspect":
                self.editor_request()
                return
            if self.path in {"/api/designer-plan", "/api/ep-plan", "/api/sound-sketch"}:
                self.plan_request()
                return
            if self.path in {"/api/designer-inspect","/api/designer-draft","/api/designer-verify"}:
                self.designer_request()
                return
            trials={
                "/api/experimental-ruben-audition":((23055,72880,17522),guarded_candidate),
                "/api/experimental-cj-audition":((23021,39788,17522),guarded_cj_candidate),
                "/api/experimental-tutorial-audition":((8682,14969,17522),guarded_tutorial_candidate),
                "/api/experimental-awm2-audition":(tuple((source_size(p),forge_size(p),AWM2_SIZES[2]) for p in range(1,MAX_PARTS+1)),guarded_awm2_candidate),
                "/api/experimental-awm2-check":(tuple((source_size(p),forge_size(p),0) for p in range(1,MAX_PARTS+1)),None),
            }
            if self.path not in trials:
                self.send_error(404)
                return
            if self.headers.get("Content-Type") != "application/octet-stream":
                raise ValueError("Expected local binary audition request")
            sizes, converter = trials[self.path]
            n = int(self.headers.get("Content-Length", "0"))
            allowed = sizes if self.path in {"/api/experimental-awm2-audition","/api/experimental-awm2-check"} else (sizes,)
            if n not in {12+sum(record_sizes) for record_sizes in allowed}:
                raise ValueError("Unexpected audition input length")
            body = self.rfile.read(n)
            if len(body) != n:
                raise ValueError("Incomplete audition request")
            lengths = unpack(">III", body[:12])
            if lengths not in allowed or n!=12+sum(lengths):
                raise ValueError("Unexpected audition record sizes")
            a, b, c = lengths
            if converter is None:
                result = awm2_preflight(body[12:12+a],body[12+a:12+a+b])
                self.reply(200,json.dumps(result).encode(),"application/json")
            else:
                result = converter(body[12:12+a],body[12+a:12+a+b],body[12+a+b:12+a+b+c])
                self.reply(200,result,"application/octet-stream")
        except ValueError as exc:
            self.reply(400,json.dumps({"error":str(exc)}).encode(),"application/json")
        except Exception:
            if self.path in {"/api/designer-plan", "/api/ep-plan", "/api/sound-sketch"}:
                self.reply(500,b'{"error":"Could not build a local plan."}',"application/json")
                return
            self.reply(500,b'{"error":"Experimental conversion failed; no MIDI data sent."}',"application/json")

    def audition_request(self):
        if any(len(self.headers.get_all(k, [])) != 1 for k in ("Host", "Origin")):
            self.send_error(403)
            return
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get_all("Content-Type") != ["application/octet-stream"]
                or "Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers
                or len(lengths) != 1 or not re.fullmatch("[1-9][0-9]{0,7}", lengths[0])
                or not 64 <= int(lengths[0]) <= 126 + 3 * 4194304):
            raise ValueError("Invalid audition request.")
        if not _AUDIO_SLOT.acquire(False):
            self.reply(429, b'{"error":"Another audition is running."}', "application/json")
            return
        try:
            try:
                from experiments.sound_match.web_audition import process
            except ImportError:
                self.reply(503, b'{"error":"Local audio analysis requires NumPy."}', "application/json")
                return
            data = self.bounded_body(int(lengths[0]))
            if data is not None:
                self.reply(200, process(data), "application/json")
        finally:
            _AUDIO_SLOT.release()

    def esp_request(self):
        from experiments.esp_balance import web
        if any(len(self.headers.get_all(k, [])) != 1 for k in ("Host","Origin")):
            self.send_error(403)
            return
        if self.headers.get_all("Content-Type") != ["application/octet-stream"]:
            self.reply(415, b'{"error":"Expected local library bytes."}', "application/json")
            return
        sizes = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers
                or len(sizes)!=1 or not re.fullmatch("[1-9][0-9]{0,5}",sizes[0])
                or not 116 < int(sizes[0]) <= web.MAX_BODY):
            raise ValueError("Invalid ESP review size or encoding.")
        body = self.bounded_body(int(sizes[0]))
        if body is None:
            return
        try:
            result = web.process(body)
        except (KeyError,IndexError,OverflowError):
            raise ValueError("Unsupported ESP layout.") from None
        if isinstance(result,bytes):
            self.reply(200,result,"application/octet-stream")
        else:
            self.reply(200,json.dumps(result).encode(),"application/json")

    def balance_request(self):
        from experiments.role_blend import review
        export = self.path == "/api/layer-balance-export"
        limit = review.MAX_EXPORT if export else review.MAX_SIZE
        if any(len(self.headers.get_all(k, [])) != 1 for k in ("Host", "Origin")):
            self.send_error(403)
            return
        if self.headers.get_all("Content-Type") != ["application/octet-stream"]:
            self.reply(415, b'{"error":"Expected a binary review."}', "application/json")
            return
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers
                or len(lengths) != 1 or not re.fullmatch("[1-9][0-9]{0,5}", lengths[0])
                or not 24 < int(lengths[0]) <= limit):
            raise ValueError("Invalid balance review size or encoding.")
        body = self.bounded_body(int(lengths[0]))
        if body is not None:
            self.reply(200, json.dumps(review.export_receipt(body) if export else review.process(body)).encode(), "application/json")

    def attack_export(self):
        if any(len(self.headers.get_all(k, [])) != 1 for k in ("Host", "Origin")):
            self.send_error(403)
            return
        if self.headers.get_all("Content-Type") != ["application/octet-stream"]:
            self.reply(415, b'{"error":"Expected binary request."}', "application/json")
            return
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers
                or len(lengths) != 1 or lengths[0] not in recipe_export.LENGTHS):
            raise ValueError("Unsupported recipe size or encoding.")
        body = self.bounded_body(int(lengths[0]))
        if body is None:
            return
        try:
            result = recipe_export.process(body)
        except (ValueError, IndexError, KeyError, OverflowError):
            raise ValueError("Source or conversion failed recipe checks.") from None
        if isinstance(result, bytes):
            self.reply(200, result, "application/octet-stream")
        else:
            self.reply(200, json.dumps(result).encode(), "application/json")

    def editor_request(self):
        if any(len(self.headers.get_all(k, [])) != 1 for k in ("Host", "Origin")):
            self.send_error(403)
            return
        if self.headers.get_all("Content-Type") != ["application/octet-stream"]:
            self.reply(415, b'{"error":"Expected binary capture."}', "application/json")
            return
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers
                or len(lengths) != 1 or lengths[0] not in {str(n) for n in EDITOR_SIZES}):
            raise ValueError("Unsupported snapshot size or encoding.")
        data = self.bounded_body(int(lengths[0]))
        if data is None:
            return
        result = dict(sha256=sha256(data).hexdigest(), report=inspect_editor(data))
        self.reply(200, json.dumps(result).encode(), "application/json")

    def bounded_body(self, size):
        # A single absolute budget also bounds clients trickling one byte at a time.
        deadline = monotonic() + 3
        previous_timeout = self.connection.gettimeout()
        body = bytearray()
        try:
            while len(body) < size:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError
                self.connection.settimeout(remaining)
                chunk = self.rfile.read1(size - len(body))
                if not chunk:
                    raise ValueError("Incomplete request.")
                body.extend(chunk)
        except TimeoutError:
            self.close_connection = True
            self.reply(408, b'{"error":"Request timed out."}', "application/json")
            return
        finally:
            self.connection.settimeout(previous_timeout)

        return bytes(body)

    def plan_request(self):
        """Read a bounded text brief only. draft() validates performance/1."""
        if any(len(self.headers.get_all(key, [])) != 1 for key in ("Host", "Origin")):
            self.send_error(403)
            return
        if self.headers.get_all("Content-Type") != ["application/json"]:
            self.reply(415, b'{"error":"Expected application/json."}', "application/json")
            return
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers
                or len(lengths) != 1 or not re.fullmatch("[1-9][0-9]{0,3}", lengths[0])
                or int(lengths[0]) > 1024):
            raise ValueError("Expected one unencoded JSON body of 1 to 1024 bytes.")
        size = int(lengths[0])
        body = self.bounded_body(size)
        if body is None:
            return

        def unique_object(pairs):
            obj = dict(pairs)
            if len(obj) != len(pairs):
                raise ValueError("Duplicate JSON key.")
            return obj

        try:
            request = json.loads(body.decode("utf-8"), object_pairs_hook=unique_object)
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            raise ValueError("Expected valid UTF-8 JSON.") from None
        if type(request) is not dict:
            raise ValueError("Expected a Designer request.")
        if self.path == "/api/sound-sketch":
            from synth_intelligence.guided_sound import guide
            plan = guide(request)
            plan["request_sha256"] = sha256(body).hexdigest()
        elif self.path == "/api/ep-plan":
            from synth_intelligence.timbre_plan import plan as listening_plan
            if set(request) != {"brief"}:
                raise ValueError("Expected a listening brief only.")
            sketch = listening_plan(request["brief"])
            # Return only explicit listening goals. No defaults, recipe or ticket.
            goals = [dict(choice=g["choice"], listen_for=g["listen_for"])
                     for g in sketch.get("goals", {}).values() if g["requested"]]
            plan = dict(schema="ep-listening/1", status=sketch["status"], goals=goals)
        elif request.get("scope", "performance") == "performance":
            # Preserve the original two-field API and its performance/1 result.
            request.pop("scope", None)
            if (set(request) != {"brief", "model"}
                    or any(type(value) is not str for value in request.values())):
                raise ValueError("Expected brief and model for a Performance.")
            plan = plan_performance(**request)
        else:
            plan = part_request(request)
        self.reply(200, json.dumps(plan).encode(), "application/json")

    def designer_request(self):
        if self.headers.get("Content-Type") != "application/octet-stream":
            raise ValueError("Expected a local binary Sound Designer request.")
        mode = self.path.rsplit("-",1)[1]
        allowed = {(source_size(p),forge_size(p),forge_size(p) if mode=="verify" else 0,p if mode!="inspect" else 0)
                   for p in range(1,MAX_PARTS+1)}
        length = int(self.headers.get("Content-Length","0"))
        if length not in {16+sum(sizes) for sizes in allowed}:
            raise ValueError("Unexpected Sound Designer input length.")
        body = self.rfile.read(length)
        if len(body)!=length:
            raise ValueError("Incomplete Sound Designer request.")
        lengths = unpack(">IIII",body[:16])
        if lengths not in allowed or 16+sum(lengths)!=length:
            raise ValueError("Unexpected Sound Designer record sizes.")
        records=[]; offset=16
        for size in lengths:
            records.append(body[offset:offset+size]); offset+=size
        original,forge,draft_forge,levels=records
        if mode=="draft":
            result=designer_edit(original,forge,levels)
            self.reply(200,result,"application/octet-stream")
        else:
            result=designer_inspect(original,forge) if mode=="inspect" else designer_verify(original,forge,draft_forge,levels)
            self.reply(200,json.dumps(result).encode(),"application/json")

    def do_GET(self):
        try:
            if self.headers.get("Host") not in {f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}:
                self.send_error(403)
                return
            p = urlsplit(self.path)
            q = parse_qs(p.query)
            offline = getattr(self.server, "offline", False)
            if offline and p.path in {"/api/sounds", "/api/sysex", "/api/performance"}:
                self.reply(503, json.dumps({"error": OFFLINE_CATALOG}).encode(), "application/json")
            elif p.path == "/":
                page = (ROOT/"index.html").read_bytes()
                if hasattr(self.server, "inputs"):
                    page = page.replace(b"<!-- bridge-runtime -->", runtime_label(self.server).encode())
                if offline:
                    page = page.replace(b' href="https://', b' data-disabled-link="https://')
                    page = page.replace(b"Enter the number from the end of a SoundMondo profile link.",
                                        OFFLINE_CATALOG.encode())
                self.reply(200, page, "text/html; charset=utf-8", OFFLINE_CSP if offline else None)
            elif p.path == "/api/capabilities":
                if len(self.headers.get_all("Host", [])) != 1:
                    self.send_error(403)
                    return
                if not hasattr(self.server, "inputs"):
                    self.send_error(503)
                    return
                self.reply(200, json.dumps(capabilities(self.server)).encode(), "application/json")
            elif p.path == "/api/build":
                if len(self.headers.get_all("Host", [])) != 1:
                    self.send_error(403)
                    return
                build = self.server.build if hasattr(self.server, "build") else startup_build()
                self.reply(200, json.dumps(build).encode(), "application/json")
            elif p.path == "/forge":
                self.reply(200,self.server.forge,"text/html; charset=utf-8",FORGE_CSP)
            elif p.path in {"/builder.js", "/midi_preview.js", "/attack_export.js", "/layer_balance.js", "/esp_balance.js", "/audition.js", "/reference.js", "/reference_worker.js", "/demonstrate.js", "/demo_capture.js", "/designer_guide.js", "/designer_lab.js", "/expression_plan.js", "/sample_layout.js", "/designer_hybrid.js"}:
                self.reply(200,(ROOT/p.path[1:]).read_bytes(),"text/javascript; charset=utf-8")
            elif p.path == "/designer_native.js":
                self.reply(200,(ROOT/"designer_native.js").read_bytes(),"text/javascript; charset=utf-8")
            elif p.path == "/designer_velvet.js":
                self.reply(200,(ROOT/"designer_velvet.js").read_bytes(),"text/javascript; charset=utf-8")
            elif p.path == "/designer_sources.js":
                self.reply(200,(ROOT/"designer_sources.js").read_bytes(),"text/javascript; charset=utf-8")
            elif p.path == "/designer_dusk.js":
                self.reply(200,(ROOT/"designer_dusk.js").read_bytes(),"text/javascript; charset=utf-8")
            elif p.path == "/designer_op1.js":
                self.reply(200,(ROOT/"designer_op1.js").read_bytes(),"text/javascript; charset=utf-8")
            elif p.path == "/forge-merge":
                try:
                    if self.server.merger is None:
                        if offline or hasattr(self.server, "inputs") and self.server.inputs["merger"] == "cache":
                            raise ValueError("Local engine unavailable")
                        self.server.merger = prepare_merger(self.server.merger_path)
                    self.reply(200,self.server.merger,"text/html; charset=utf-8",FORGE_CSP)
                except Exception:
                    self.send_error(503, "Verified Library Builder is unavailable.")
            elif p.path == "/api/performance":
                self.reply(200,json.dumps(lookup_public_sound(ident(q.get("sound",[""])[0]))).encode(),"application/json")
            elif p.path in {"/api/sounds","/api/sysex"}:
                uid = ident(q.get("user",[""])[0])
                page = int(ident(q.get("page",["1"])[0]))
                if page > 1000:
                    raise ValueError("Page is out of range.")
                if p.path.endswith("sounds"):
                    self.reply(200,json.dumps(list_sounds(uid,page)).encode(),"application/json")
                else:
                    self.reply(200,get_sound(uid,ident(q.get("sound",[""])[0]),page),"application/octet-stream")
            else:
                self.send_error(404)
        except ValueError as exc:
            self.reply(400,json.dumps({"error":str(exc)}).encode(),"application/json")
        except Exception:
            self.reply(502,b'{"error":"Could not read the public SoundMondo source. Try again in a moment."}',"application/json")

    def reply(self,code,body,mime,csp=None):
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        if getattr(self.server, "offline", False):
            self.send_header("X-DNS-Prefetch-Control", "off")
        if csp:
            self.send_header("Content-Security-Policy",csp)
        self.end_headers()
        self.wfile.write(body)

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--offline", action="store_true", help="Require local engines and disable the public catalog.")
    p.add_argument("--cache-dir", type=Path, help="Read pinned forge.html and merger.html locally, without fallback.")
    p.add_argument("--build-manifest", type=Path, help="Check an unsigned bridge-pair/1 manifest at startup.")
    p.add_argument("--forge-html",type=Path, help="Use an existing verified Forge v1.74 HTML file.")
    p.add_argument("--merger-html",type=Path, help="Use an existing verified Forge Library Builder v15.93 HTML file.")
    p.add_argument("--port",type=int,default=8765)
    cfg=p.parse_args(argv)
    with LoopbackServer(("127.0.0.1",cfg.port),Handler) as server:
        try:
            configure(server, cfg)
        except ValueError as exc:
            p.error(str(exc))
        label = startup_label(server.build)
        print(f"Open http://127.0.0.1:{server.server_port}\n{label}\n{runtime_label(server)}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
