# Isolated identity security adapters

Identity Management owns maintained Argon2id and standard-library opaque-token adapters.
Allowed dependencies: product-owned Identity ports/domain, argon2-cffi and standard library.
No HTTP/provider framework, production composition, external network call or key store.
Synthetic operator/grant/audit adapters deny by default and cannot supply production evidence.
See [candidate security mechanics](../../docs/13-development/slice-03-security-mechanics.md).
