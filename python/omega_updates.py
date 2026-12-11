"""Explicit read-only check of the public OMEGA main branch version."""
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler

URL = 'https://raw.githubusercontent.com/adrieltmj/CYBERFORGE-OMEGA/main/Cargo.toml'
LIMIT = 16384


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def version_tuple(value):
    if not isinstance(value,str):
        raise ValueError('unsupported version format')
    match=re.fullmatch(r'(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})(?:-rc\.(0|[1-9][0-9]{0,5}))?',value)
    if not match:
        raise ValueError('unsupported version format')
    major,minor,patch,rc=match.groups()
    return (int(major),int(minor),int(patch),int(rc is None),int(rc or 0))


def package_version(raw):
    if not isinstance(raw, bytes) or len(raw) > LIMIT:
        raise ValueError('manifest size exceeded')
    section = None
    versions = []
    for line in raw.decode('utf-8').splitlines():
        line = line.strip()
        if line.startswith('['):
            section = line
        if section == '[package]':
            match = re.fullmatch(r'version\s*=\s*"([^"\n]+)"\s*(?:#.*)?', line)
            if match:
                versions.append(match.group(1))
    if len(versions) != 1:
        raise ValueError('missing or ambiguous package version')
    version_tuple(versions[0])
    return versions[0]


def check_update(local):
    current = version_tuple(local)
    req = Request(URL, headers={'User-Agent':'OMEGA-version-check/1','Accept':'text/plain'})
    with build_opener(NoRedirect()).open(req, timeout=4) as response:
        remote = package_version(response.read(LIMIT+1))
    latest = version_tuple(remote)
    state = 'newer_version' if latest > current else 'same_version' if latest == current else 'older_version'
    return {'running_version':local,'main_version':remote,'status':state}
