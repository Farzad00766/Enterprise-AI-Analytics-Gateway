"""Explicit FP005 canonical Identity store over the bounded Audit contract.

This is an additive target-profile adapter. The historical FP004/Legacy path
remains the default in fp004_identity.py and still verifies the FP004 target.
"""

from eaag_persistence.fp004_identity import CanonicalIdentityStore
from eaag_persistence.fp005_target import FP005TargetVerifier


class FP005CanonicalIdentityStore(CanonicalIdentityStore):
    def __init__(self, engine, *, port):
        super().__init__(
            engine,
            port=port,
            target="fp005",
            verifier=FP005TargetVerifier(port),
            audit_contract="fp005-bounded",
        )
