APP := gullybird
# Page 0 is the game. Page 1 is About.
# PHONE_CLOSE_ON_EXIT: leaving the game frees its app slot (FruitBasket 0.3.0 SDK and host; older ones ignore it).
# Start it again from FruitBasket's Installed.
APP_CFLAGS := -DPHONE_LIVE_PAGE=0 -DPHONE_LIVE_PAD=1 -DPHONE_TICK_S=0.0167 -DPHONE_CLOSE_ON_EXIT=1
export FRUITBASKET ?= FruitBasket
AUDIO := $(wildcard $(FRUITBASKET)/sdk/runtime/audio_proto.h)
ifneq ($(AUDIO),)
override B := build/audio
endif
include $(FRUITBASKET)/sdk/app.mk

ifneq ($(AUDIO),)
$(B)/$(APP).elf: $(B)/sounds.h
$(B)/sounds.h: sounds.py $(wildcard sounds/*.ogg)
	mkdir -p $(B)
	python3 sounds.py $@.new
	mv $@.new $@
endif

$(B)/screen.h $(B)/app_gen.h $(B)/pictures.h $(B)/app.json: $(FRUITBASKET)/apps/author.py art/icon.png art/coast.png art/sun.png $(wildcard art/gull_*.png)
$(B)/$(APP).elf: Makefile
$(B)/inc_gen.h: | $(B)/app.json

release:
	mkdir -p release
	cp $(B)/install-$(APP).elf release/

.PHONY: clean-release
clean: clean-release
clean-release:
	rm -rf release
