# Security Policy

## Supported versions

The project has no releases yet. Only the current state of the `main` branch is supported.

## Reporting a vulnerability

Do not report vulnerabilities through public issues, discussions, or pull requests.

1. If the repository's **Security** tab offers **Report a vulnerability**, use it. This is GitHub's private vulnerability reporting, and only the maintainers can see the report.
2. If that option is not available, open a public issue that asks for a private contact channel. Do not include any details of the vulnerability in that issue.

Include in your report:

- A description of the issue and its potential impact.
- Steps to reproduce, or a proof of concept.
- The affected commit or files.
- Any suggested fix or mitigation.

This is a volunteer research project, and there is no guaranteed response time. Reports are handled on a best-effort basis, and reporters are credited unless they ask not to be.

## Scope

In scope: code, scripts, and configuration in this repository.

Out of scope: vulnerabilities in third-party dependencies, models, or services. Report those to the upstream project. If such a vulnerability affects how this project uses the component, you are still welcome to tell us.

## Security considerations for users

These risks apply to this kind of project and will become relevant as functionality is added:

- **Untrusted model files.** Some model formats, especially pickle-based files (`.pt`, `.pth`, `.ckpt`, `.pkl`), can execute arbitrary code when loaded. Load models only from sources you trust, and verify checksums. Prefer ONNX or safetensors formats.
- **API keys.** Optional external AI providers may need API keys. Keep them in environment variables or untracked local files, and never commit them.
- **Data sent to external services.** Optional external providers send the text you give them to a third party. Local providers are the default.
- **Language model output.** Generated text is untrusted. It must not be executed, and it must be validated before being used in markup, file paths, or templates.
- **Synthetic voice misuse.** Do not use this project to impersonate real people or to deceive listeners.
