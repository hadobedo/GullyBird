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

The sounds need FFmpeg to build. On the console they need
[FruitBasket 0.2.8](https://github.com/hadobedo/FruitBasket/releases/tag/v0.2.8) or later.

[CI](.github/workflows/build.yml) builds pushes, pull requests and tags with the FruitBasket submodule as pinned. Every Monday, and when you start it by hand, it also builds against the [latest FruitBasket release](https://github.com/hadobedo/FruitBasket/releases/latest) and says which version and commit it used. Those builds are never released. A tag won't release if the pinned FruitBasket is older than its latest release. Update the submodule to that release, then tag again.

[GPL-3.0](LICENSE)
