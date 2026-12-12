APP := gullybird
# Page 0 is the game. Page 1 is About.
APP_CFLAGS := -DPHONE_LIVE_PAGE=0 -DPHONE_LIVE_PAD=1 -DPHONE_TICK_S=0.0167
include FruitBasket/sdk/app.mk

$(B)/screen.h $(B)/app_gen.h $(B)/pictures.h $(B)/app.json: FruitBasket/apps/author.py art/icon.png art/coast.png art/sun.png $(wildcard art/gull_*.png)
$(B)/$(APP).elf: Makefile
$(B)/inc_gen.h: | $(B)/app.json

release:
	mkdir -p release
	cp $(B)/install-$(APP).elf release/

.PHONY: clean-release
clean: clean-release
clean-release:
	rm -rf release
