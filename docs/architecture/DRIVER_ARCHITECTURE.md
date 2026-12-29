# Driver architecture and transport ABI

## Responsibility boundary

~~~text
ACPI device profile
    -> Linux SPI controller + reset GPIO + IRQ
    -> OpenGoodixSPI framed transport (/dev/opengoodixspi-<spi-device>)
    -> model-specific user-space Goodix protocol/session layer
    -> TLS and image acquisition
    -> native biometric backend
    -> libfprint / fprintd
~~~

The kernel module owns bus framing, IRQ-driven reads, reset resources, locking, bounded buffers and device lifetime. Device-specific initialization, TLS credentials/session handling, image processing and fingerprint policy belong in user space.

## Device profiles

Profiles are selected by ACPI ID. Each profile must specify settings actually verified for that hardware: SPI mode and CS polarity, maximum speed, reset resource mapping/polarity/timing, IRQ behaviour and protocol capability. Reset polarity is represented through the ACPI GPIO descriptor mapping, so a logical active value asserts reset for either physical polarity.

The profile registry is table-driven. GXFP51A0 currently enables active packet traffic. GXFP5187 and GXFP3287 have explicit passive profiles, but passive-profile binding is disabled by default and can be enabled with `enable_profile_only=1` for controlled discovery. Passive profiles do not call `spi_setup`, acquire GPIOs, request IRQs or exchange packets. They exist to validate profile matching and device-instance lifecycle without borrowing GXFP51A0 electrical settings. A profile becomes active only after its own bus, reset, IRQ and protocol behaviour is verified.

Each profile has a stable internal profile ID and ACPI match ID. The module creates one shared Linux device class during module initialization; probe creates a uniquely named character device and debugfs directory for each SPI instance. Creating a class per sensor would prevent a second device from binding. The per-instance sysfs directory publishes driver_serial, driver_version, build_id, profile_name and profile_id.

## Character-device ABI

### Write path

One write submits exactly one complete inner Goodix command packet:

~~~text
command:u8 | inner_length:LE16 | payload | checksum:u8
~~~

The driver validates inner length and checksum, builds the outer header, writes the four-byte header as one SPI message, waits approximately 2 ms, then writes the body as a second SPI message. This preserves the observed GXFP51A0 chip-select boundary and gap.

The caller must not include an outer header in the write buffer. Production/provisioning and firmware-upgrade command groups are rejected.

### Read path

The threaded IRQ handler reads response frames in kernel context. It drains additional frames while the level IRQ remains asserted (when the irqchip exposes its line state), queues them in arrival order and uses IRQ backpressure when the bounded queue fills. Each frame has its outer header validated before its announced body length is trusted.

The driver returns the complete outer frame in read() as a byte stream. A large frame may require multiple reads; concatenate returned bytes until the announced frame size (4 + body_length) has been consumed. poll() reports queued response frames. Nonblocking reads return EAGAIN when no frame is available.

For outer 0xA0 messages, the inner command length and checksum are validated. The 0x88 exception and checksum-plus-one rule for no-ACK command bytes are supported. Inbound outer 0xB0 frames are TLS records and are validated only at the outer transport layer. Outbound TLS-record transmission and TLS session setup are deferred.

Malformed headers are rejected before trusting their length. No speculative read based on a corrupt length is permitted.

### IOCTLs

- GOODIX_IOC_GET_STATE returns OFFLINE, PROFILE_ONLY, TRANSPORT_READY or ERROR. TRANSPORT_READY does not mean fingerprint authentication is ready.
- GOODIX_IOC_RESET performs only the selected profile hardware reset sequence. It does not send a Goodix soft-reset command or flash firmware.

## Identity metadata

The stable driver-line serial is OGS-000001. Driver version and release ID identify the software release; build_id identifies the Git source revision used at compilation. These values are available through module metadata and the per-device sysfs attributes. Sensor OTP serials are separate, device-specific identifiers. The kernel does not parse or expose them; the GXFP51A0-only user-space diagnostic reads the documented serial prefix after checking the active profile, and the kernel redacts OTP response bytes from debugfs.

## Concurrency and lifetime rules

- io_lock serializes physical SPI transactions.
- read_lock serializes frame buffering and partial reads.
- User reads release read_lock while waiting so reset and threaded IRQ reception can make progress.
- Repeated protocol/transport errors or queue-allocation failure pause the IRQ and move the transport to ERROR, preventing a level-triggered interrupt storm. The reset ioctl clears pending frames, applies hardware reset and re-enables IRQ delivery.
- Device removal marks the transport offline, wakes waiters, frees the IRQ and removes the device node before dropping the driver's reference. Open file descriptors keep the software context alive and fail with ENODEV after removal.
- Frame, command and transfer sizes are bounded.

## Deliberately absent

The kernel module does not contain model firmware blobs, automatic firmware upload, TLS secrets, image dumps, matcher code or PAM changes. These features require independent review and belong in later layers.
