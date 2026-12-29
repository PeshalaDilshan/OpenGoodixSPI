## Summary

Describe the change and the problem it addresses.

## Scope

- [ ] Kernel transport
- [ ] Hardware profile
- [ ] Protocol tooling or tests
- [ ] Documentation or packaging
- [ ] CI / project maintenance

## Validation

- [ ] Python tests pass (make test)
- [ ] Python compile check passes (make lint-python)
- [ ] Kernel module builds against the stated kernel headers
- [ ] Hardware-tested (identify exact hardware and kernel below)
- [ ] Documentation updated

**Kernel / headers:**

**Hardware / ACPI ID:**

**Commands and results:**

## Safety and compatibility

- [ ] No firmware-update or provisioning command was added to automatic probe
- [ ] No OTP, TLS key, full hardware serial or raw biometric data is included
- [ ] Existing device ABI and supported profiles were considered

## Notes for reviewers

List known limitations, risks and follow-up work.
