# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in GxP Signal, please report it privately. Do not file a public GitHub issue.

**Email: kevin@gxpsignal.com**

Include:

1. A description of the vulnerability
2. Steps to reproduce
3. The impact you assess
4. Any proposed mitigation

You can expect:

- An acknowledgment within 72 hours
- An assessment and remediation plan within 7 days for critical issues
- A coordinated disclosure timeline appropriate to the severity

## Supported Versions

The most recent minor release is supported with security patches. Older versions may receive backports for critical issues at the maintainer's discretion.

## Scope

In scope:

- The GxP Signal SDK code in this repository
- Reference data files distributed with the SDK
- Example scripts in the `examples/` directory
- Build and packaging configuration

Out of scope:

- Vulnerabilities in third-party dependencies (please report these to the upstream project)
- Vulnerabilities in customer-deployed configurations or infrastructure
- Vulnerabilities in the commercial distribution components (these are tracked privately)

## Disclosure Philosophy

GxP Signal supports coordinated disclosure. Researchers who report responsibly will be credited in the release notes when the fix is published, unless they prefer to remain anonymous.
