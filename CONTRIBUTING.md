# Contributing to GxP Signal

Thank you for your interest in GxP Signal. This document describes how to report issues, propose changes, and engage with the project.

## Scope

This repository contains the open-source reference implementation of the GxP Signal pharma AI compliance SDK. The production classification taxonomy and reference data are part of the commercial distribution and are not accepted as community contributions.

Contributions are welcome to:

- Bug fixes in the open-source components (classifier engine, audit engine, quality validators, routing, scanning, pipeline, adapters, exports)
- Documentation improvements
- New examples or tutorials
- Performance and reliability improvements
- Tests that cover existing behavior

Contributions are NOT accepted to:

- The classification taxonomy keywords or disambiguation rules
- Reference data files (ICH, MedDRA, CTD)
- The proprietary feature roadmap

## Reporting Issues

Please file issues at https://github.com/kedwards0107/GxP_Signal/issues.

When reporting a bug, include:

1. The version of GxP Signal you are using
2. Your Python version and operating system
3. A minimal reproducible example
4. The expected behavior and the actual behavior
5. Any relevant log output or stack traces

For feature requests, please describe the use case rather than the proposed solution. Use cases inform the roadmap better than implementation suggestions.

## Pull Requests

Before submitting a pull request:

1. Open an issue to discuss the change
2. Fork the repository and create a feature branch
3. Add tests covering your change
4. Run the full test suite locally: `python -m pytest tests/`
5. Ensure code passes linting: `ruff check src/ tests/`
6. Submit the PR with a clear description of the change and rationale

Pull requests that change behavior without tests will not be merged.

## Response Time

This is a small project maintained by a single founder. Issue response time is typically within 48 hours for clear bug reports and within a week for feature discussion. There is no service level agreement for community contributions.

## Code of Conduct

Be professional. Disagreements about technical direction are welcome; personal attacks are not. Decisions about the open-source components rest with the project maintainer.

## Commercial Support

For organizations deploying GxP Signal in regulated workflows, commercial support and the production taxonomy are available. Contact kevin@gxpsignal.com or visit https://gxpsignal.com.
