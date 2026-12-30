# Hadi — Termux Bridge

A small, security-first project to explore a controlled communication bridge between ChatGPT-connected workflows and a Termux device.

## Status

Project bootstrap only. No device connection is established yet.

## Security principles

- Never store credentials, API keys, private keys, or personal data in this repository.
- Do not expose a public job queue or publish command output.
- Restrict device-side actions to explicitly approved, allowlisted operations.
- Keep execution disabled by default until authentication, request validation, replay protection, and output limits are implemented and tested.
- Preserve existing user files; make changes only in a separate working copy and with explicit approval.

## Planned architecture

A Termux-side worker may use outbound HTTPS to retrieve authenticated, short-lived, validated tasks from a private transport. This repository is for non-secret source code and documentation only. GitHub repository access by itself does not provide direct access to a running Termux process.
