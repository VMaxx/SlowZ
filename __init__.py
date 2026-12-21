# Copyright (c) 2020 Shane Bumpurs c/o fieldOfView
# The SlowZ plugin is released under the terms of the AGPLv3 or higher.

from . import SlowZ


def getMetaData():
    return {}

def register(app):
    return {"extension": SlowZ.SlowZ()}
