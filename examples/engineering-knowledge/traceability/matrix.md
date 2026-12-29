# Requirements Traceability Matrix

| Requirement | Name | Source | Block | Layers | Implementation | Tests | Lifecycle | Verification |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-000001 | Verify every restore before reporting success | SRC-000001 | BLK-000001 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000002 | Encrypt backups at rest | SRC-000001 | BLK-000002 | Security and cryptography, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000003 | Encryption key management and rotation | SRC-000001 | BLK-000003 | Security and cryptography, API and integration layers | — | — | PROPOSED | UNVERIFIED |
| REQ-000004 | Retain deleted notes for thirty days in encrypted storage | SRC-000005 | BLK-000008 | Storage and file systems, Security and cryptography | — | — | MAPPED | UNVERIFIED |
| REQ-000005 | Backup and recovery | SRC-000005 | BLK-000009 | Storage and file systems, Security and cryptography | — | — | PROPOSED | UNVERIFIED |
| REQ-000006 | Provide a restore endpoint for owners | SRC-000005 | BLK-000010 | API and integration layers, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000007 | API versioning and contract tests | SRC-000005 | BLK-000011 | Networking, API and integration layers | — | — | PROPOSED | UNVERIFIED |
| REQ-000008 | Support encrypted cross-device synchronisation | SRC-000008 | BLK-000029 | Security and cryptography, Distributed computing | — | — | MAPPED | UNVERIFIED |
| REQ-000009 | Synchronisation recovery after interrupted transfer | SRC-000008 | BLK-000030 | Security and cryptography, Distributed computing | — | — | PROPOSED | UNVERIFIED |
| REQ-000010 | Synchronisation status interface | SRC-000008 | BLK-000031 | Security and cryptography, Distributed computing | — | — | PROPOSED | UNVERIFIED |
| REQ-000011 | Cross-device identity management | SRC-000008 | BLK-000032 | Security and cryptography, Identity and access management | — | — | PROPOSED | UNVERIFIED |
| REQ-000012 | Support offline access | SRC-000008 | BLK-000033 | Storage and file systems | — | — | MAPPED | UNVERIFIED |
| REQ-000013 | Support automatic conflict resolution | SRC-000008 | BLK-000034 | Data management, Automation | — | — | MAPPED | UNVERIFIED |
| REQ-000014 | Support user-controlled cloud storage | SRC-000008 | BLK-000035 | Storage and file systems, Cloud infrastructure | — | — | MAPPED | UNVERIFIED |
| REQ-000015 | Authenticate each user before granting access to local notes | SRC-000008 | BLK-000036 | Identity and access management, Edge computing | — | — | MAPPED | UNVERIFIED |
| REQ-000016 | Session management and expiry | SRC-000008 | BLK-000037 | Identity and access management, Edge computing | — | — | PROPOSED | UNVERIFIED |
| REQ-000017 | Must not lose a note edit made while the device is offline | SRC-000008 | BLK-000038 | Storage and file systems, Distributed computing | — | — | MAPPED | UNVERIFIED |
| REQ-000018 | Offline change queue and replay | SRC-000008 | BLK-000039 | Storage and file systems, Middleware | — | — | PROPOSED | UNVERIFIED |
| REQ-000019 | Reconnect reconciliation after offline edits | SRC-000008 | BLK-000040 | Storage and file systems, Distributed computing | — | — | PROPOSED | UNVERIFIED |
| REQ-000020 | Encrypt every note at rest with a per-user key | SRC-000008 | BLK-000041 | Storage and file systems, Security and cryptography | — | — | MAPPED | UNVERIFIED |
| REQ-000021 | Display synchronisation status clearly to the user | SRC-000008 | BLK-000042 | Distributed computing, User interfaces | — | — | MAPPED | UNVERIFIED |
| REQ-000022 | Accessibility conformance for the interface | SRC-000008 | BLK-000043 | Distributed computing, User interfaces | — | — | PROPOSED | UNVERIFIED |
| REQ-000023 | Expose an HTTP API for synchronisation clients | SRC-000008 | BLK-000044 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000024 | Be versioned | SRC-000008 | BLK-000045 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000025 (INF-0001) | Encrypted cross-device synchronisation | SRC-000010 | BLK-000069 | Security and cryptography, Distributed computing | — | — | MAPPED | UNVERIFIED |
| REQ-000026 (INF-0002) | Conflict resolution | SRC-000010 | BLK-000070 | Data management, Automation | — | — | MAPPED | UNVERIFIED |
| REQ-000027 (INF-0003) | Offline access | SRC-000010 | BLK-000071 | Storage and file systems, Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000028 (INF-0004) | Sync recovery | SRC-000010 | BLK-000072 | Distributed computing | — | — | MAPPED | UNVERIFIED |
