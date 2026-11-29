"""Property-based tests (Hypothesis): many generated inputs, one rule each.

The example tests elsewhere check inputs someone thought of. These check a
rule against hundreds of generated ones (odd unicode, shell and IPython
metacharacters, ``..``, look-alike hosts), which is how a filter that can
be bypassed is found. Most of them test a security defence: the inputs
come from an uploaded paper, the model's reply or a request.

When Hypothesis finds a failing input it shrinks it to the smallest one
and prints it, and saves it in .hypothesis/ so the next run tries it
first. Settings (deadline off, 200 examples) are in tests/conftest.py.
"""

import shlex
import string
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import pytest
from fastapi import HTTPException
from hypothesis import assume, given
from hypothesis import strategies as st
from starlette.requests import Request

from api.dependencies import require_same_origin
from api.routes.dashboard import _read_include
from api.security import LOOPBACK_HOSTS, host_allowed, hostname
from api.settings import STATIC_DIR
from notebook_builder.builder import pip_install_source, split_packages
from notebook_builder.verify import (
    LOCAL_HOSTS,
    VerifySettings,
    package_name,
    verify_allowed,
)
from sources.arxiv import (
    _ARXIV_ID,
    ARXIV_HOSTS,
    ArxivError,
    _safe_pdf_url,
    parse_arxiv_ref,
)
from util.files import save_unique
from util.log import mask_secret
from util.text_utils import sanitize_filename

pytestmark = pytest.mark.property

# Characters that would let a package spec run something in the install
# cell: shell operators, quotes and whitespace, and IPython's own
# expansion in "!" lines ($var and {expression}), which happens even
# inside shell quotes.
UNSAFE_IN_INSTALL = set(" \t\n\r;&|`$(){}'\"\\#")

# Text with plenty of the characters that matter here.
tricky_text = st.text(
    alphabet=st.one_of(
        st.sampled_from(sorted(UNSAFE_IN_INSTALL | set("./:@?%<>=!~*+[],"))),
        st.characters(codec="utf-8"),
    ),
    max_size=40,
)
new_ids = st.from_regex(r"\d{4}\.\d{4,5}(v\d{1,2})?", fullmatch=True)
old_ids = st.from_regex(
    r"[a-z]{2,8}(-[a-z]{2,5})?(\.[A-Z]{2})?/\d{7}(v\d)?", fullmatch=True
)
arxiv_ids = st.one_of(new_ids, old_ids)
host_names = st.from_regex(
    r"[a-z0-9]([a-z0-9-]{0,10}\.){0,3}[a-z]{2,6}", fullmatch=True
)


# ---- the install cell (packages the model asks for) ------------------------


@pytest.mark.security
@given(st.lists(st.one_of(tricky_text, st.integers(), st.none())))
def test_kept_package_specs_have_no_shell_or_ipython_syntax(packages):
    valid, dropped = split_packages(packages)
    for spec in valid:
        assert not UNSAFE_IN_INSTALL & set(spec), spec
        assert spec.isascii()
    # Every input is either kept or dropped, once.
    unique = list(dict.fromkeys(str(p).strip() for p in packages))
    assert sorted(valid + dropped) == sorted(unique)
    assert len(set(valid)) == len(valid)


@pytest.mark.security
@given(st.lists(tricky_text))
def test_install_line_is_exactly_pip_install_and_the_specs(packages):
    source = pip_install_source(packages)
    valid, _ = split_packages(packages)
    if source is None:
        assert valid == []
        return
    # The shell sees only "pip install -q" and one word per spec.
    assert shlex.split(source) == ["!pip", "install", "-q", *valid]
    assert "\n" not in source


@given(st.from_regex(r"[A-Za-z0-9][A-Za-z0-9._-]{0,20}", fullmatch=True))
def test_package_name_is_normalised_and_stable(name):
    normal = package_name(name)
    assert normal == normal.lower()
    assert package_name(normal) == normal
    assert "_" not in normal and ".." not in normal


# ---- arXiv references and the PDF download --------------------------------


@pytest.mark.security
@given(tricky_text)
def test_arxiv_ref_is_a_valid_id_or_refused(text):
    try:
        paper_id = parse_arxiv_ref(text)
    except ArxivError as exc:
        assert exc.status_code == 400
        return
    assert _ARXIV_ID.fullmatch(paper_id)
    # Safe to put in a URL path: no query, fragment, scheme or "..".
    assert not set(paper_id) & set("?#:@%\\ ") and ".." not in paper_id


@given(arxiv_ids)
def test_every_arxiv_form_gives_the_same_id(paper_id):
    for text in (
        paper_id,
        f"  arXiv:{paper_id} ",
        f"https://arxiv.org/abs/{paper_id}",
        f"https://www.arxiv.org/pdf/{paper_id}.pdf",
        f"arxiv.org/html/{paper_id}/",
    ):
        assert parse_arxiv_ref(text) == paper_id


@pytest.mark.security
@given(host_names, new_ids)
def test_links_on_other_hosts_are_refused(host, paper_id):
    assume(host not in ARXIV_HOSTS)
    for url in (
        f"https://{host}/abs/{paper_id}",
        # Look-alikes that contain "arxiv.org" but are another host.
        f"https://arxiv.org.{host}/abs/{paper_id}",
        f"https://{host}/arxiv.org/abs/{paper_id}",
        f"https://arxiv.org@{host}/abs/{paper_id}",
    ):
        with pytest.raises(ArxivError):
            parse_arxiv_ref(url)


@pytest.mark.security
@given(st.one_of(tricky_text, st.none(), st.integers()), new_ids)
def test_pdf_is_only_ever_downloaded_from_arxiv_over_https(url, paper_id):
    safe = urlparse(_safe_pdf_url(url, paper_id))
    assert safe.scheme == "https"
    assert safe.hostname in ARXIV_HOSTS


# ---- Host, Origin and the run check's localhost rule -----------------------


@pytest.mark.security
@given(st.one_of(tricky_text, host_names))
def test_wildcard_host_allows_only_real_subdomains(host):
    if host_allowed(host, frozenset({"*.example.com"})):
        assert hostname(host).endswith(".example.com")


@pytest.mark.security
@given(st.one_of(tricky_text, host_names))
def test_hostname_is_clean_or_empty(host):
    name = hostname(host)
    assert name == name.lower()
    assert not set(name) & set("/@?# ")
    if host_allowed(host, frozenset(LOOPBACK_HOSTS)):
        assert name in LOOPBACK_HOSTS


def _request(headers):
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/convert",
            "headers": [
                (k.lower().encode(), v.encode("latin-1"))
                for k, v in headers.items()
            ],
        }
    )


printable = st.text(string.printable.strip(), max_size=30)


@pytest.mark.security
@given(
    site=st.one_of(
        st.sampled_from(["cross-site", "same-site", "same-origin", "none"]),
        printable,
    ),
    origin=st.one_of(st.none(), printable, st.just("http://localhost:8000")),
)
def test_cross_site_requests_are_always_refused(site, origin):
    headers = {"host": "localhost:8000", "sec-fetch-site": site}
    if origin is not None:
        headers["origin"] = origin
    if site in ("same-origin", "none"):
        require_same_origin(_request(headers))
        return
    # Any other Sec-Fetch-Site is refused, whatever Origin claims.
    with pytest.raises(HTTPException) as caught:
        require_same_origin(_request(headers))
    assert caught.value.status_code == 403


@pytest.mark.security
@given(origin=printable, host=st.sampled_from(["localhost:8000", "a.b:1"]))
def test_origin_is_allowed_only_for_this_host(origin, host):
    headers = {"host": host, "origin": origin}
    try:
        require_same_origin(_request(headers))
    except HTTPException as exc:
        assert exc.status_code == 403
    else:
        assert urlparse(origin).netloc == host


@pytest.mark.security
@given(
    client=st.one_of(
        st.none(), st.sampled_from(sorted(LOCAL_HOSTS)), printable
    ),
    host_is_local=st.booleans(),
)
def test_run_check_only_for_local_clients(client, host_is_local):
    allowed = verify_allowed(
        client, VerifySettings(), host_is_local=host_is_local
    )
    assert allowed == (client in LOCAL_HOSTS and host_is_local)
    assert verify_allowed(
        client,
        VerifySettings(allow_remote=True),
        host_is_local=host_is_local,
    )


# ---- files and paths --------------------------------------------------------


@pytest.mark.security
@given(
    st.one_of(
        tricky_text,
        st.lists(
            st.sampled_from(["..", ".", "panels", "upload", "/", "etc"]),
            max_size=6,
        ).map("/".join),
    )
)
def test_page_includes_never_leave_the_static_folder(name):
    try:
        _read_include(name, STATIC_DIR)
    except (FileNotFoundError, ValueError, OSError):
        return
    path = (STATIC_DIR / name).resolve()
    assert path.is_relative_to(STATIC_DIR.resolve())


@pytest.mark.security
@given(tricky_text, st.sampled_from([".ipynb", ".pdf"]))
def test_sanitized_filenames_are_safe(name, extension):
    filename = sanitize_filename(name, extension)
    stem = filename.removesuffix(extension)
    assert filename.endswith(extension)
    assert stem and stem.isascii()
    assert not set(stem) & set("/\\:\"'\n\r\t;")
    assert not stem.startswith((".", " ")) and not stem.endswith((".", " "))
    assert len(stem) <= 50


@pytest.mark.security
@given(st.lists(tricky_text, min_size=1, max_size=4))
def test_saving_never_overwrites(names):
    with tempfile.TemporaryDirectory() as folder:
        directory = Path(folder)
        saved = []
        for index, name in enumerate(names * 2):
            filename = sanitize_filename(name, ".ipynb")
            path = save_unique(directory, filename, str(index))
            saved.append((path, str(index)))
        assert len({path for path, _ in saved}) == len(saved)
        for path, text in saved:
            assert path.parent == directory
            assert path.read_text() == text


# ---- API keys ---------------------------------------------------------------


@pytest.mark.security
@given(st.text(min_size=16, max_size=200))
def test_masked_long_key_shows_at_most_eight_characters(secret):
    masked = mask_secret(secret)
    assert secret not in masked
    assert masked == f"{secret[:4]}…{secret[-4:]} ({len(secret)} chars)"


@pytest.mark.security
@given(st.text(max_size=15))
def test_masked_short_key_shows_nothing(secret):
    expected = f"**** ({len(secret)} chars)" if secret else "<not set>"
    assert mask_secret(secret) == expected
