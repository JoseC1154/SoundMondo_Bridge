# FILE: experiments/esp_balance/cli.py
"""Private offline review and separate ESP-only experimental draft."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat

from experiments.role_blend.blend import _require, _unique
from .study import LIMIT, inspect, review, digest


def read(path,limit):
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        _require(stat.S_ISREG(os.fstat(fd).st_mode),"Expected regular file")
        data = stream.read(limit+1)
    _require(len(data)<=limit,"Oversize input")
    return data


@contextmanager
def directory(path):
    _require(path.anchor=="/" and ".." not in path.parts and path.suffix.lower()==".y2l",
             "Use an absolute new .Y2L path without traversal")
    flags = os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
    fd = os.open("/",flags)
    try:
        for component in path.parent.parts[1:]:
            child = os.open(component,flags,dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            _require(info.st_uid in (0,os.geteuid()) and
                     (not info.st_mode & 0o022 or info.st_mode & stat.S_ISVTX),
                     "Untrusted ancestor")
        info = os.fstat(fd)
        _require(info.st_uid==os.geteuid() and not info.st_mode & 0o077,
                 "Use a private directory owned by you (0700)")
        yield fd
    finally:
        os.close(fd)


def save(path,data):
    with directory(path) as parent:
        flags = os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW
        with os.fdopen(os.open(path.name,flags,0o600,dir_fd=parent),"w+b") as stream:
            fd = stream.fileno()
            os.fchmod(fd,0o600)
            _require(stream.write(data)==len(data),"Short write")
            stream.flush()
            os.fsync(fd)
            stream.seek(0)
            _require(stream.read(len(data)+1)==data,"Readback mismatch")
            with directory(path) as current:
                info = os.fstat(fd)
                _require(os.path.samestat(os.fstat(parent),os.fstat(current)) and
                         os.path.samestat(info,os.stat(path.name,dir_fd=current,follow_symlinks=False))
                         and info.st_nlink==1 and stat.S_IMODE(info.st_mode)==0o600,
                         "Output changed during write")


def roles(raw, items):
    _require(2<=len(items)<=8,"Supply one role:reduction per Part in order")
    groups = {}
    for i,item in enumerate(items,1):
        role,_,amount = item.partition(":")
        _require(amount in {str(n) for n in range(17)},"Use role:steps with 0–16 whole raw steps")
        group = groups.setdefault(role,dict(role=role,parts=[],reduce=int(amount)))
        _require(group["reduce"]==int(amount),"Use the same reduction within a role")
        group["parts"].append(i)
    return dict(schema="role-blend/2",authorized_playable_sha256=digest(raw),
                current_sha256=digest(raw),groups=list(groups.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("original",type=Path)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--intent",type=Path)
    choice.add_argument("--auditioned-layers",nargs="+",metavar="ROLE:STEPS",
                        help="Declare this authorized original already auditioned. Supply all Parts in order.")
    parser.add_argument("--experimental-esp-copy",type=Path)
    parser.add_argument("--acknowledge-reviewed-risks",metavar="REVIEW_SHA256")
    args = parser.parse_args()
    try:
        raw = read(args.original,LIMIT)
        if args.auditioned_layers:
            report,draft = review(raw,roles(raw,args.auditioned_layers))
        elif args.intent:
            request = read(args.intent,4096)
            intent = json.loads(request.decode("utf8"),object_pairs_hook=_unique)
            report,draft = review(raw,intent)
        else:
            report = inspect(raw)
        if args.experimental_esp_copy or args.acknowledge_reviewed_risks is not None:
            _require((args.intent or args.auditioned_layers) and args.experimental_esp_copy and
                     args.acknowledge_reviewed_risks==report["review_sha256"],
                     "Provide the intent, reviewed risk digest and new destination together")
            _require(read(args.original,LIMIT)==raw and (not args.intent or read(args.intent,4096)==request),"Input changed")
            save(args.experimental_esp_copy,draft)
            report["written"] = True
    except (ValueError,OSError,KeyError,IndexError,RecursionError) as exc:
        parser.error(str(exc) if isinstance(exc,ValueError) else "Check inputs and private unused destination")
    print(json.dumps(report,indent=2))
    return int(bool(report["blockers"]))


if __name__=="__main__":
    raise SystemExit(main())
