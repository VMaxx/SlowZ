# SlowZ

A Cura plugin that gradually slows the printer down as the print gets taller, which can help tall, thin prints that wobble near the top.

Based on the [Z Offset Setting plugin](https://github.com/fieldOfView/Cura-ZOffsetPlugin) by Aldo Hoeben (fieldOfView).

## The setting

The plugin adds a setting named ***Slow Z percentage*** to the **Speed** category of Cura's Custom print setup. To find it, type "Slow Z" in the search field at the top of the settings. To keep it visible in the settings list, right-click it and choose "Keep this setting visible".

![Option](./images/option.png)

- **0** (the default) turns the plugin off.
- **Any other value** is how much slower the top layer prints. For example, 30 means the top layer runs at 70% speed.
- The maximum is **90**, so speed never drops below 10%. Cura shows a warning above 50.

## How it works

When you save the G-code or send it to a printer, the plugin inserts an `M220 S<percent>` command at the start of every layer:

- The first layer (layer 0) runs at 100%.
- Speed drops in equal steps, one per layer, down to (100 − setting)% at the top layer.
- Raft layers run at 100%.
- After the end G-code, the plugin sends `M220 S100` so the next print starts at full speed.

Things to know:

- **The slowdown follows the layer count, not the height.** With adaptive layers or varying layer heights, the speed changes by layer, not evenly with Z.
- **The change happens only when you save or send the G-code.** Cura's preview and its print-time estimate do not include the slowdown.
- **M220 scales every move**, travel moves included, not just printing speed.

## Requirements

- Your printer's firmware must support `M220` (speed factor override). Marlin, RepRapFirmware and Klipper all do.
- Cura 4.x or 5.x (plugin SDK versions 5 to 8).

## Warning

The plugin sets the speed again at every layer, so if you change the speed on the printer during a print, your change only lasts until the next layer starts. The `M220 S100` at the end also overrides any speed you set.

## Changelog

### 1.1.0

Fixed:
- Cura could freeze while saving G-code if a layer's `;LAYER:` line was not at the very start of that layer's G-code (for example, after another post-processing script added lines before it).
- The reduced speed stayed active on the printer after the print ended and carried over into the next print. The plugin now sends `M220 S100` after the end G-code.
- Values of 100 or more produced `M220 S0` or a negative speed. The setting now has a hard maximum of 90.
- Raft layers printed faster than 100%.
- The top layer never reached the full slowdown, and fell further short when printing with a raft.
- Saving could fail with an error on machines where the setting was not available.
- Some G-code could be lost when layer 0 had been merged into the start G-code.

Changed:
- The slowdown now ramps from the first layer to the highest layer in the G-code, not to Cura's `LAYER_COUNT`.
- The setting's description in Cura now explains how the value is used.
- Removed debug messages that were logged as warnings.

### 1.0.0

- First release.
