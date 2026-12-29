# Security policy

## Scope

OpenGoodixSPI is an experimental, out-of-tree Linux SPI transport driver. The current transport baseline is not a complete fingerprint-authentication implementation and is not certified for production security decisions.

## Reporting a vulnerability

Please do not publish exploitable vulnerabilities, raw sensor dumps, OTP contents, firmware images, TLS material or device-identifying serials in a public issue.

Use GitHub's private vulnerability reporting feature or create a private security advisory for this repository. Include the affected commit or release, kernel version, hardware profile, reproduction conditions and a sanitized log where possible.

Do not send secrets or full hardware serial numbers in ordinary support requests.

## Supported security baseline

Security fixes are developed against the latest development branch. Older release support is not guaranteed. Users should review changes and rebuild against their exact target kernel.

## Sensitive data handling

- Do not log OTP serial values, provisioning keys, TLS-PSK material or image payloads by default.
- Sanitize kernel logs, debugfs output and SPI traces before sharing them.
- Restrict access to the raw character device to trusted system services.
- Do not enable debug logging on multi-user systems unless access is controlled.
