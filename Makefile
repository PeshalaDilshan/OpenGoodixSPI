.PHONY: all modules clean load unload sign test

all modules:
	$(MAKE) -C driver modules

sign:
	$(MAKE) -C driver sign

clean:
	$(MAKE) -C driver clean

load: modules
	-sudo rmmod opengoodixspi
	sudo insmod driver/opengoodixspi.ko

unload:
	sudo rmmod opengoodixspi

test:
	python3 -m unittest discover -s tools/tests -v
