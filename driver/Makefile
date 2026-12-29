# OpenGoodixSPI out-of-tree kernel module build

KERNEL_VERSION := $(shell uname -r)
KERNEL_DIR ?= /lib/modules/$(KERNEL_VERSION)/build
MODULE_NAME := opengoodixspi
MODULE_VERSION := 0.3.1

obj-m += $(MODULE_NAME).o

BUILD_ID ?= $(shell git rev-parse --short=12 HEAD 2>/dev/null || echo source-archive)
ccflags-y := -I$(src) -Wall -Wextra -DOPENGOODIX_BUILD_ID=\"$(BUILD_ID)\"

all: modules

modules:
	$(MAKE) -C $(KERNEL_DIR) M=$(CURDIR) modules

clean:
	$(MAKE) -C $(KERNEL_DIR) M=$(CURDIR) clean
	rm -f *.o *.ko *.mod.c modules.order Module.symvers

load: modules
	sudo rmmod $(MODULE_NAME) 2>/dev/null || true
	sudo insmod ./$(MODULE_NAME).ko

unload:
	sudo rmmod $(MODULE_NAME) 2>/dev/null || true

sign: modules
	@test -n "$(SIGNING_KEY)" -a -n "$(SIGNING_CERT)" || \
		(echo "Set SIGNING_KEY and SIGNING_CERT to your module signing key/certificate." >&2; exit 2)
	$(KERNEL_DIR)/scripts/sign-file sha256 $(SIGNING_KEY) $(SIGNING_CERT) $(MODULE_NAME).ko

dkms-install:
	sudo mkdir -p /usr/src/$(MODULE_NAME)-$(MODULE_VERSION)
	sudo cp -r . /usr/src/$(MODULE_NAME)-$(MODULE_VERSION)/
	sudo dkms add -m $(MODULE_NAME) -v $(MODULE_VERSION)
	sudo dkms build -m $(MODULE_NAME) -v $(MODULE_VERSION)
	sudo dkms install -m $(MODULE_NAME) -v $(MODULE_VERSION)

dkms-remove:
	sudo dkms remove -m $(MODULE_NAME) -v $(MODULE_VERSION) --all || true
	sudo rm -rf /usr/src/$(MODULE_NAME)-$(MODULE_VERSION)

.PHONY: all modules clean load unload sign dkms-install dkms-remove
