# Copyright (c) 2020 Shane Bumpurs c/o fieldOfView
# The SlowZ is released under the terms of the AGPLv3 or higher.

from collections import OrderedDict

from UM.Extension import Extension
from UM.Application import Application
from UM.Settings.SettingDefinition import SettingDefinition
from UM.Settings.DefinitionContainer import DefinitionContainer
from UM.Settings.ContainerRegistry import ContainerRegistry
from UM.Logger import Logger

LAYER_PREFIX = ";LAYER:"
MAX_PERCENTAGE = 90.0 # never slow below 10%; M220 S0 would stall the printer

class SlowZ(Extension):
    def __init__(self):
        super().__init__()

        self._application = Application.getInstance()

        self._i18n_catalog = None

        self._settings_dict = OrderedDict()
        self._settings_dict["slowz_percentage"] = {
            "label": "Slow Z percentage",
            "description": "How much slower the top layer prints. Speed ramps down by layer number from 100% at the first layer to (100 - this value)% at the top layer. Maximum 90.",
            "type": "float",
            "unit": "%",
            "default_value": 0,
            "minimum_value": "0",
            "maximum_value": "90",
            "maximum_value_warning": "50",
            "resolve": "",
            "settable_per_mesh": False,
            "settable_per_extruder": False,
            "settable_per_meshgroup": False
        }

        ContainerRegistry.getInstance().containerLoadComplete.connect(self._onContainerLoadComplete)

        self._application.getOutputDeviceManager().writeStarted.connect(self._filterGcode)


    def _onContainerLoadComplete(self, container_id):
        if not ContainerRegistry.getInstance().isLoaded(container_id):
            # skip containers that could not be loaded, or subsequent findContainers() will cause an infinite loop
            return

        try:
            container = ContainerRegistry.getInstance().findContainers(id = container_id)[0]
        except IndexError:
            # the container no longer exists
            return

        if not isinstance(container, DefinitionContainer):
            # skip containers that are not definitions
            return
        if container.getMetaDataEntry("type") == "extruder":
            # skip extruder definitions
            return

        speed_category = container.findDefinitions(key="speed")
        slowz_percentage = container.findDefinitions(key=list(self._settings_dict.keys())[0])
        if speed_category and not slowz_percentage:
            speed_category = speed_category[0]
            for setting_key, setting_dict in self._settings_dict.items():

                definition = SettingDefinition(setting_key, container, speed_category, self._i18n_catalog)
                definition.deserialize(setting_dict)

                # add the setting to the already existing speed category settingdefinition
                # private member access is naughty, but the alternative is to serialise, nix and deserialise the whole thing,
                # which breaks stuff
                # but if Aldo does it, I will too.
                speed_category._children.append(definition)
                container._definition_cache[setting_key] = definition
                container._updateRelations(definition)


    def _filterGcode(self, output_device):
        scene = self._application.getController().getScene()

        global_container_stack = self._application.getGlobalContainerStack()
        if not global_container_stack:
            return

        # get setting from Cura; None if the setting was never added to this machine's definition
        slowz_percentage = global_container_stack.getProperty("slowz_percentage", "value")
        if not slowz_percentage or slowz_percentage <= 0:
            return

        gcode_dict = getattr(scene, "gcode_dict", {})
        if not gcode_dict: # this also checks for an empty dict
            Logger.log("w", "Scene has no gcode to process")
            return

        dict_changed = False

        for plate_id in gcode_dict:
            gcode_list = gcode_dict[plate_id]
            if len(gcode_list) < 2:
                Logger.log("w", "G-Code %s does not contain any layers", plate_id)
                continue
            if ";SLOWZ\n" in gcode_list[0]:
                Logger.log("d", "G-Code %s has already been processed", plate_id)
                continue

            if processGcodeList(gcode_list, slowz_percentage):
                gcode_dict[plate_id] = gcode_list
                dict_changed = True
            else:
                Logger.log("w", "G-Code %s has no layer markers, SlowZ not applied", plate_id)

        if dict_changed:
            setattr(scene, "gcode_dict", gcode_dict)


def _layerNumber(line):
    try:
        return int(line[len(LAYER_PREFIX):].strip())
    except ValueError:
        return None


def processGcodeList(gcode_list, slowz_percentage):
    """Insert an M220 after every ;LAYER:n marker, ramping from 100% at layer 0
    down to (100 - slowz_percentage)% at the top layer. Raft layers (negative
    numbers) stay at 100%. Appends M220 S100 at the end so the reduced speed
    does not carry over into the next print. Modifies gcode_list in place.
    Returns False if no layers were found (gcode_list is then left untouched)."""
    percentage = min(max(float(slowz_percentage), 0.0), MAX_PERCENTAGE)

    # find the highest layer number actually present. LAYER_COUNT includes raft layers
    # and the top layer is LAYER_COUNT - 1, so it is not a reliable divisor.
    top_layer = None
    for chunk in gcode_list:
        for line in chunk.split("\n"):
            if line.startswith(LAYER_PREFIX):
                layer = _layerNumber(line)
                if layer is not None and (top_layer is None or layer > top_layer):
                    top_layer = layer
    if top_layer is None:
        return False

    if ";LAYER:0\n" in gcode_list[1]:
        # layer 0 somehow got appended to the start gcode chunk; move it into its own chunk
        chunks = gcode_list[1].split(";LAYER:0\n", 1)
        gcode_list[1] = chunks[0]
        gcode_list.insert(2, ";LAYER:0\n" + chunks[1])

    for i in range(len(gcode_list)):
        # build a new list rather than inserting into the one being iterated
        new_lines = []
        for line in gcode_list[i].split("\n"):
            new_lines.append(line)
            if line.startswith(LAYER_PREFIX):
                layer = _layerNumber(line)
                if layer is None:
                    continue
                fraction = min(max(layer / top_layer, 0.0), 1.0) if top_layer > 0 else 0.0
                speed_value = int(round(100 - percentage * fraction))
                new_lines.append("M220 S%d" % speed_value)
        gcode_list[i] = "\n".join(new_lines)

    # restore normal speed at the end; M220 persists in firmware across prints
    if not gcode_list[-1].endswith("\n"):
        gcode_list[-1] += "\n"
    gcode_list[-1] += "M220 S100 ;SlowZ reset\n"
    gcode_list[0] += ";SLOWZ\n"
    return True
