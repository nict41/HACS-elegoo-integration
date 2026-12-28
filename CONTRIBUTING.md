# Contribution guidelines

Contributions are welcome, including:

- Bug reports
- Discussion of the current code
- Fixes
- New features

This is a fork. Changes that would help everyone, such as support for a new
printer, are best sent to the [upstream project](https://github.com/danielcherubini/elegoo-homeassistant).
Changes to the CC2 camera or Canvas spool tracking belong here.

## Pull requests

Pull requests are the best way to propose changes to the codebase.

1. Fork the repo and create your branch from `main`.
2. If you've changed something, update the documentation.
3. Make sure your code lints (using `scripts/lint`).
4. Test your contribution.
5. Open the pull request.

## Reporting bugs

Report a bug by [opening an issue](https://github.com/nict41/HACS-elegoo-integration/issues/new/choose).

A good bug report has:

- A quick summary and/or background
- Steps to reproduce
  - Be specific.
  - Give sample code if you can.
- What you expected would happen
- What actually happens
- Anything you have already tried, and any idea of the cause

## Coding style

Use [ruff](https://github.com/astral-sh/ruff) to make sure the code follows the style.

## Testing your changes

See the **[Development Guide](DEVELOPMENT.md)** for detailed setup instructions.

### Quick start

```bash
make setup   # Install dependencies
make test    # Run tests
make start   # Start Home Assistant dev server
```

The dev server uses the included [`configuration.yaml`](./config/configuration.yaml) and will be available at http://localhost:8123.

### Dev Container (VS Code)

If you use VS Code with Docker, open the project and select "Reopen in Container" for a fully configured development environment.

## License

By contributing, you agree that your contributions will be licensed under the project's [MIT License](LICENSE).
