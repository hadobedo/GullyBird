# Gully Bird

A little flappy-style game for the GTA VI phone on a jailbroken PS5. Tap **Cross (×)** to flap through the gaps between the towers. Stay out of the water!

<img src="docs/readme/gullybird.png" alt="A gull flying between pink towers over the water" width="260">

## Install

1. Install the latest [FruitBasket](https://github.com/hadobedo/FruitBasket/releases/latest).
2. Open **Get Apps** in FruitBasket and install **Gully Bird**.

For an offline install, send `install-gullybird.elf` from [Releases](https://github.com/hadobedo/GullyBird/releases/latest) to port 9021 on your PS5 once.

## Build

Needs the [PS5 payload SDK](https://github.com/ps5-payload-dev/sdk) and Python 3 with NumPy and Pillow.

```sh
git clone --recursive https://github.com/hadobedo/GullyBird
cd GullyBird
make release
```

The installer is in `release/install-gullybird.elf`.

The bundled SDK builds a silent game. Sound needs FFmpeg and the unreleased
[FruitBasket app-audio branch](https://github.com/hadobedo/FruitBasket/tree/app-audio)
both for the build and on the console. With that checkout next to GullyBird,
run `make FRUITBASKET=../FruitBasket`. The sound build goes in `build/audio/`.

[GPL-3.0](LICENSE)
