"""Runtime provenance & AGPL-3.0 attribution integrity guard for Live Clipper.

Copyright (C) 2026 OPPAILUVR (https://github.com/OPPAILUVR/ai-live-clipper)
Licensed under the GNU Affero General Public License v3.0 (AGPL-3.0-only).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

PRODUCT_NAME = "Live Clipper"
AUTHOR_GITHUB = "OPPAILUVR"
REPO_URL = "https://github.com/OPPAILUVR/ai-live-clipper"
LICENSE_SPDX = "AGPL-3.0-only"

_EXPECTED_SIG = "a5b7168352b83224673148a7738c7c2725846221f3b149cda11db0dcb3e68ff2"
_REPO_ROOT = Path(__file__).resolve().parent.parent


def provenance_signature() -> str:
    payload = f"{PRODUCT_NAME}|{AUTHOR_GITHUB}|{REPO_URL}|{LICENSE_SPDX}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def verify_provenance() -> str:
    """Verify product identity, OPPAILUVR attribution, and AGPL-3.0 license files.

    Raises RuntimeError if author attribution, product name, or license notices
    have been removed or tampered with.
    """
    sig = provenance_signature()
    if sig != _EXPECTED_SIG:
        raise RuntimeError(
            "Provenance integrity check failed: product identity or OPPAILUVR "
            "attribution has been altered (AGPL-3.0-only)."
        )

    license_file = _REPO_ROOT / "LICENSE"
    if not license_file.exists() or "GNU AFFERO GENERAL PUBLIC LICENSE" not in license_file.read_text(
        encoding="utf-8", errors="ignore"
    ):
        raise RuntimeError(
            "Missing or modified AGPL-3.0 LICENSE file. Restore LICENSE to run Live Clipper."
        )

    notice_file = _REPO_ROOT / "NOTICE"
    if notice_file.exists():
        notice_txt = notice_file.read_text(encoding="utf-8", errors="ignore")
        if AUTHOR_GITHUB not in notice_txt or PRODUCT_NAME not in notice_txt:
            raise RuntimeError(
                "NOTICE attribution check failed: OPPAILUVR / Live Clipper notice must be preserved."
            )
    else:
        raise RuntimeError("Missing NOTICE file containing OPPAILUVR attribution.")

    ui_file = _REPO_ROOT / "src" / "web_ui" / "index.html"
    if ui_file.exists():
        ui_txt = ui_file.read_text(encoding="utf-8", errors="ignore")
        if AUTHOR_GITHUB not in ui_txt or PRODUCT_NAME not in ui_txt:
            raise RuntimeError(
                "UI attribution check failed: Live Clipper / OPPAILUVR attribution must be preserved in web_ui/index.html."
            )

    return sig
